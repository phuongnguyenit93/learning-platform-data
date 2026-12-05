# Identifying Valid Dependencies Between Modules

A Spring Modulith application may have `ordering`, `inventory`, `billing`, and `notification` modules with tidy packages, yet its architecture remains hard to maintain if you do not know **which module is permitted to depend on which module, for what purpose, and through which surface**. Just because a Java `public` class can be imported does not prove that reference is valid for the business. Conversely, an event flowing from `ordering` to `billing` does not mean `ordering`'s source code should depend on `billing`'s handler classes.

The lesson **"Identifying Valid Dependencies Between Modules"** belongs to the **Module Design** chapter in **SPRING_MODULITH_VERIFICATION_TESTING**. We will identify and document permitted dependency relationships in the form **source module → target module → published interface → business reason**, then verify them with `ApplicationModules.verify()`. These architectural rules combine with `@ApplicationModuleTest`, event, database, and integration tests, plus CI quality gates to stop invalid dependencies from reappearing.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **source-code dependencies**, **runtime call flows**, **event flows**, and **data/infrastructure dependencies**.
2. Identify the **source (caller)**, **target (callee)**, and **exact access path** of a relationship.
3. Classify valid relationships by **business ownership**, **API surface**, **dependency direction**, **cycles**, and **coupling**.
4. Declare `@NamedInterface` and `@ApplicationModule(allowedDependencies = ...)` for permitted relationships.
5. Use `ApplicationModules.verify()` as an architecture test and recognize issues the tool cannot detect on its own.
6. Build a dependency matrix, module/event/database/integration test scenarios, and CI quality gates.

## 2. What Is a Dependency in a Modular Monolith?

In a multi-module application, a **dependency** means one part of a source module needs to know about, use, or rely on something provided by a target module. Separate the kinds of relationships instead of collapsing them all into one arrow on a diagram.

| Relationship type | Example | Design implication |
| --- | --- | --- |
| **Type / source-code dependency** | `ordering` imports `inventory.api.InventoryReservations` | Compiler and architectural verification observe a dependency between modules |
| **Synchronous method call** | `ordering` calls `inventory.reserve(...)` | Source needs an immediate result; must define errors, transactions, and timeouts |
| **Event** | `ordering` publishes `OrderPlaced`; `billing` listens | Runtime event flow runs one way; public event type creates a source dependency from listener |
| **Shared data** | `billing` queries `ordering`'s `orders` table directly | Can create hidden coupling without importing a single Java class |
| **Infrastructure / config declaration** | Consumer relies on producer's topic, table name, REST endpoint, or JSON schema | Contract may sit outside the Java type model analyzed by `verify()` |
| **Transitive dependency** | `ordering → inventory → supplier` | Caller can be affected by failures or latency in transitive components, yet must never import their internals directly |

In Spring Modulith, `ApplicationModules` focuses on **structure and relationships among application modules** at the source/type level and declared architectural rules. Dependencies over databases, event brokers, HTTP, or reflection may require additional tooling and integration tests; never claim every runtime dependency is caught by `verify()`.

### 2.1. Source-Code Dependency Direction Differs from Message Flow

Look at an order event:

```mermaid
flowchart LR
    O["ordering<br/>OrderPlaced"] -->|"emits event at runtime"| B["billing<br/>OrderPlacedListener"]
```

In source code, `billing`'s listener references `ordering.events.OrderPlaced`. Therefore, the **type dependency edge** is:

```text
billing ──(imports OrderPlaced)──> ordering::events
```

**There is no reason** for `ordering` to import `billing.internal.OrderPlacedListener` merely because it publishes the event. Drawing arrows carelessly can trick designers into introducing a cycle `ordering → billing → ordering`.

### 2.2. Having Dependencies Does Not Mean Broken Design

A modular monolith does not require modules to be completely isolated. `ordering` must work with inventory and product catalogs to create orders. The real questions are:

- Does it depend on a **public business contract** or **implementation details**?
- Does the target module **own the requested decision**?
- Does the caller require a **synchronous** outcome?
- Does the relationship form a **cycle** or grant write/read access to the wrong place?
- Is the contract explicit enough to **test** and **swap implementations**?

A relationship like `ordering → inventory::reservations` can be valid, whereas `ordering → inventory.internal.StockRepository` violates encapsulation and ownership.

## 3. Identifying a Dependency Edge Precisely

Before declaring `allowedDependencies`, describe each edge as a meaningful record:

| Attribute | Question to answer | Example |
| --- | --- | --- |
| **Source** | Which module's code needs the capability? | `ordering` |
| **Target** | Which module owns the capability? | `inventory` |
| **Published interface** | Which exposed surface holds the contract? | `inventory::reservations` |
| **Reason** | Which use case requires this dependency? | Reserve stock before confirming an order |
| **Interaction** | Synchronous call, event, or query? | Synchronous call `reserve(...)` |
| **Contract** | Which input/output types and business errors? | `ReserveStock`, `ReservationReceipt`, `InsufficientStock` |
| **Data ownership** | Who updates and protects the data? | Only `inventory` updates stock/reservations |
| **Failure semantics** | When target fails, what does source do? | Reject or move order to pending per policy |
| **Verification** | Which tests guard this edge? | `verify()`, module tests, database/concurrency tests |

Never write merely "`ordering` calls `inventory`", as that fails to distinguish **calling an intentional interface** from **reading an internal repository**.

### 3.1. "Who Uses What" Matrix Before Creating Packages

Suppose the e-commerce application assigns these responsibilities:

- `catalog` owns product status and product lookup data;
- `inventory` owns reserving, releasing, and receiving stock;
- `ordering` owns creating/canceling orders and order state;
- `billing` owns payment collection and refunds;
- `notification` owns notification content and delivery channels.

Proposed table:

| Source | Target / interface | Valid rationale | Must not depend on |
| --- | --- | --- | --- |
| `ordering` | `catalog::queries` | Fetch product snapshot needed to lock in order lines | `catalog.internal.ProductEntity` |
| `ordering` | `inventory::reservations` | Request stock reservation and receive outcome | `inventory.internal.StockRepository` |
| `billing` | `ordering::events` | Learn an order was accepted to initiate billing | `ordering.internal.OrderService` |
| `notification` | `ordering::events` | Send notification when an order is confirmed | `ordering.internal.OrderRepository` |
| `ordering` | `billing.internal.PaymentService` | **Invalid under this design** | Internal dependency / cycle risk |
| `inventory` | `ordering.internal.OrderEntity` | **Invalid under this design** | Inventory does not own order data |

The matrix is a **target policy** agreed with the business, not something inferred blindly from current packages. Some systems require synchronous payment coordination before confirming an order; in that case, design a `billing::payments` contract and update the policy instead of blindly labeling `ordering → billing` "forbidden in every system".

## 4. Criteria for Deciding Whether a Dependency Is Valid

Evaluate against ordered criteria; if one condition fails, do not simply open access so the code compiles.

### 4.1. Is There a Concrete Business Reason?

`ordering` needs `inventory.reserve(...)` because reserving stock is a precondition for confirming an order. By contrast, `ordering` importing `inventory.StockUtil` simply to reuse a helper is not enough to justify an architectural dependency. Check who owns the helper, why it would be exposed, and whether it binds to inventory internals.

A dependency justified only by "that class was already there" usually signals accidental coupling.

### 4.2. Does the Target Module Own the Decision and Data?

`inventory` must protect the invariant **never reserve over available stock** itself. `ordering` must not read `StockEntity`, subtract `available`, and call `StockRepository.save(...)`: doing so seizes decision authority from the target module.

For queries, callers may receive a public DTO; for state-changing commands, callers should send **intent** and receive a **business outcome**.

### 4.3. Is the Target Type Exposed Through an API?

For default `CLOSED` application modules:

- Accessible Java types in the module's **root package** belong to the default API surface.
- A sub-package is part of the public interface only when explicitly published, e.g., via `@NamedInterface`.
- Types under `internal` do not become APIs simply by carrying Java `public`.

**`public` in Java is language visibility; a module API is an architectural policy.** When a caller imports an internal class and Java compiles it, `ApplicationModules.verify()` can catch the invalid dependency while checking closed modules.

### 4.4. Is the Caller Permitted to Depend on That Target?

A source module can declare `allowedDependencies` to restrict the list of modules or named interfaces it may reference. A published API **does not mean** every caller may use it if the caller has a narrow dependency policy.

Both sides must check out: **the target publishes properly** and **the source is permitted to use that interface**.

### 4.5. Does the New Edge Introduce a Cycle?

For example:

```text
ordering → inventory → catalog → ordering
```

Even when every edge references a public interface, a cycle still causes cascading changes and obscures orchestration direction. In the model verified by Spring Modulith, cyclic dependencies between application modules are a classic violation. When a cycle appears, revisit decision ownership, event directions, and whether contracts can be separated in the owning module.

### 4.6. Does the Contract Hide Implementation Mechanics?

Even `ordering → inventory::reservations` can be poor if the interface returns `StockJpaEntity` or `EntityManager`. While structural checks might treat it as targeting a published API, **contract review** must still guard against persistence leaks, infrastructure exceptions, transactions, and data stability issues.

## 5. Naming Dependencies in Spring Modulith

In the examples below, each application module is a direct sub-package of `com.example.shop`:

```text
com.example.shop/
├── ShopApplication.java
├── catalog/
│   ├── queries/
│   │   ├── package-info.java
│   │   ├── ProductQueries.java
│   │   └── ProductSnapshot.java
│   └── internal/ProductRepository.java
├── inventory/
│   ├── reservations/
│   │   ├── package-info.java
│   │   ├── InventoryReservations.java
│   │   └── ReserveStock.java
│   └── internal/StockRepository.java
├── ordering/
│   ├── package-info.java
│   ├── events/
│   │   ├── package-info.java
│   │   └── OrderPlaced.java
│   └── internal/PlaceOrderService.java
├── billing/
│   ├── package-info.java
│   └── internal/OrderPlacedListener.java
└── notification/
    ├── package-info.java
    └── internal/OrderPlacedListener.java
```

Names like `catalog`, `inventory`, `ordering`, `billing`, and `notification` are **module identifiers** in this illustrative model. Actual identifiers depend on how Spring Modulith detects and configures modules; if your project overrides module IDs, use the exact ID from the model rather than guessing from a Java class name.

### 5.1. What Does `module::namedInterface` Mean?

Notation:

```text
inventory::reservations
       |         |
       |         +-- named interface published by inventory
       +------------ target application module identifier
```

This is **not** the FQCN `com.example.shop.inventory.reservations`, nor Java import syntax. It is a **logical identifier** used in Spring Modulith's dependency policy.

A bare module name such as `"ordering"` denotes a dependency on that module's default root-package API when allowing the root API surface is intended. To restrict access to one published sub-package, use `"ordering::events"` once the `events` named interface exists.

### 5.2. Publishing Interfaces on Target Modules

In `inventory/reservations/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("reservations")
package com.example.shop.inventory.reservations;
```

In `catalog/queries/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("queries")
package com.example.shop.catalog.queries;
```

In `ordering/events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
```

A module can expose multiple named interfaces for **different consumer groups and purposes**. Avoid exposing the whole `internal` package just to let a broken import pass. If a type truly belongs across modules, turn it into an **intentional contract** with an owner and protecting tests.

### 5.3. Bounding Source Modules with `allowedDependencies`

In `ordering/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog::queries",
        "inventory::reservations"
    }
)
package com.example.shop.ordering;
```

In `billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering::events"
)
package com.example.shop.billing;
```

In `notification/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "ordering::events"
)
package com.example.shop.notification;
```

This list is solely a **proposed policy for the example application**. If `billing` also uses a payment API in another module, declare those valid, necessary relationships rather than hiding imports to turn tests green.

**Note:** If a module omits a narrow `allowedDependencies`, it still does not gain free access to internals of closed modules. The target module's API exposure rule acts as an independent boundary.

## 6. Anchoring Dependencies in Business Contracts

Suppose `ordering` must check the catalog and reserve stock before creating an order.

### 6.1. Product Query API Owned by `catalog`

```java
// catalog/queries/ProductSnapshot.java
package com.example.shop.catalog.queries;

import java.math.BigDecimal;

public record ProductSnapshot(
    String sku,
    String name,
    BigDecimal unitPrice,
    boolean sellable
) {}
```

```java
// catalog/queries/ProductQueries.java
package com.example.shop.catalog.queries;

import java.util.Optional;

public interface ProductQueries {
    Optional<ProductSnapshot> findBySku(String sku);
}
```

`catalog` owns how products are queried and their status interpreted. Returning `ProductSnapshot` keeps `ordering` unaware of `ProductEntity` or internal `JpaRepository` types. This is a **read API**; a real ordering system must separately decide how prices are locked and how concurrent price updates are handled.

### 6.2. Reservation API Owned by `inventory`

```java
// inventory/reservations/ReserveStock.java
package com.example.shop.inventory.reservations;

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
package com.example.shop.inventory.reservations;

import java.util.UUID;

public record ReservationReceipt(UUID id) {}
```

```java
// inventory/reservations/InventoryReservations.java
package com.example.shop.inventory.reservations;

public interface InventoryReservations {
    ReservationReceipt reserve(ReserveStock command);
}
```

The `inventory` module must define out-of-stock errors, reservation expiration, idempotency keys for retries, and transaction rules. Never let callers execute `load → subtract → save` themselves, as that creates behavioral coupling and shifts invariants to the wrong owner.

### 6.3. Callers Use Only Permitted APIs

```java
// ordering/internal/PlaceOrderService.java
package com.example.shop.ordering.internal;

import com.example.shop.catalog.queries.ProductQueries;
import com.example.shop.inventory.reservations.InventoryReservations;
import com.example.shop.inventory.reservations.ReserveStock;
import org.springframework.stereotype.Service;

@Service
class PlaceOrderService {
    private final ProductQueries catalog;
    private final InventoryReservations inventory;

    PlaceOrderService(
        ProductQueries catalog,
        InventoryReservations inventory
    ) {
        this.catalog = catalog;
        this.inventory = inventory;
    }

    void placeOrder(String sku, int quantity) {
        var product = catalog.findBySku(sku)
            .orElseThrow(() -> new IllegalArgumentException("SKU does not exist"));
        if (!product.sellable()) {
            throw new IllegalStateException("Product is not for sale");
        }

        var reservation = inventory.reserve(new ReserveStock(sku, quantity));

        // Save order with locked-in price and reservation.id() inside ordering.
        // Publish OrderPlaced when the order truly reaches the committed state.
    }
}
```

This is a **dependency-edge illustration**, not a standalone runnable use case: a real implementation needs repositories, pricing semantics, transactions, error handling, duplicate-request protection, and timed event publishing. The architectural point is that the class inside `ordering` imports only types from the two published named interfaces.

## 7. Drawing a Valid Dependency Graph and Detecting Cycles

From the matrix and illustrative code, we obtain the source-code dependency graph:

```mermaid
flowchart LR
    O["ordering"] -->|"queries"| C["catalog"]
    O -->|"reservations"| I["inventory"]
    B["billing"] -->|"events"| O
    N["notification"] -->|"events"| O
```

This is a **directed graph**. In the example, there is no edge from `inventory` back to `ordering`, nor from `ordering` to `billing` or `notification`; hence the graph has no cycles across these edges.

### 7.1. How Does a Cycle Appear?

Suppose a developer wants `inventory` to check order status and adds:

```text
ordering  → inventory
inventory → ordering
```

Even if `inventory` uses a public interface of `ordering`, a bidirectional cycle still exists. Before rushing to allow it, determine the business reason: **does inventory genuinely need order status to protect reservation rules**, or should `ordering` call `releaseReservation(...)` when canceling an order?

Possible fixes include:

- Moving the decision to the **owning module**: `ordering` decides cancellation; `inventory` decides releasing reservations upon command.
- Communicating via **public events** when results are not needed immediately; avoid having the producer import listeners.
- Placing a contract in the right responsible module if two sides share one business concept.
- Reviewing module boundaries when two parts continuously need each other's internal state.

**Never** create a new `common` module solely to hide a cycle without clear rule ownership; the cycle merely turns into hidden coupling.

### 7.2. Direct vs. Transitive Dependencies

If `ordering → inventory` and `inventory → supplier`, the fact that `ordering` feels runtime failures from `supplier` **does not mean** `ordering` should import `supplier.internal.*` directly. `InventoryReservations` must define how it behaves when supply cannot be met, while `supplier` details stay behind `inventory`.

During integration tests, you may need to start transitive dependencies; that differs from granting callers source-code access to every transitive module's API.

## 8. Automated Verification with `ApplicationModules.verify()`

Encode the dependency policy as a JUnit 5 test:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void modulesOnlyUseAllowedDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` constructs the module model from the application. `verify()` enforces the architectural rules supported by Spring Modulith, typically:

1. **No cyclic dependencies** between application modules.
2. **No references into internals** of other closed modules.
3. **No dependencies outside `allowedDependencies`** declared by the source module.

Exact verification scope also depends on library version, configuration, and additional classpath rules. Never interpret a green `verify()` as proof that the entire business flow, security, or data integrity is correct.

### 8.1. Practice Scenario Table

Given `ordering` is restricted to `"catalog::queries"` and `"inventory::reservations"`:

| Actual reference | Expected architectural result | Cause |
| --- | --- | --- |
| `ordering` uses `catalog.queries.ProductQueries` | **Valid** | Published interface, within allowed dependencies |
| `ordering` uses `inventory.reservations.InventoryReservations` | **Valid** | Reservation interface is permitted |
| `ordering` uses `inventory.internal.StockRepository` | **Violation** | Target is internal, not part of a named interface |
| `ordering` uses `catalog.events.PriceChanged` | **Violation in this configuration** | Source only allows `catalog::queries`, not `catalog::events` |
| `billing` uses `ordering.events.OrderPlaced` | **Valid** | `billing` permits `ordering::events` |
| `billing` uses `ordering.internal.OrderRepository` | **Violation** | Reference to internals |
| `inventory` imports a public type of `ordering` creating a cycle with `ordering → inventory` | **Cycle violation** | Public APIs do not make cyclic dependencies valid |

Note: these outcomes are **boundary expectations** for the described model; compiling and running Java examples also require proper classes, beans, and build dependencies.

### 8.2. Introducing a Violation to Test Architecture Verification

Do not add merely an unused `import` statement, as it may not emit a reliable bytecode dependency. Add a real field or constructor reference:

```java
// ordering/internal/BadOrderingDependency.java
package com.example.shop.ordering.internal;

import com.example.shop.inventory.internal.StockRepository;

class BadOrderingDependency {
    private final StockRepository stocks;

    BadOrderingDependency(StockRepository stocks) {
        this.stocks = stocks;
    }
}
```

Assuming `StockRepository` is Java-accessible, the architecture test must flag the `ordering → inventory.internal` edge. The fix is **not** switching `inventory` to `OPEN` or adding `inventory.internal` as a named interface. Replace the dependency field with `InventoryReservations` and move the business operation into a method on that contract.

### 8.3. `verify()` Does Not Replace Business-Reason Reviews

Suppose `catalog` exposes a `JpaRepository` in its root package and `ordering` is allowed to use the root API. Some structural checks may not reject it because the type sits on the public surface, yet the design still leaks persistence and grants misplaced write power. Contract reviews are still needed to avoid APIs like `getEntityManager()`, `saveEntity(...)`, or DTOs containing internal entities.

Additionally, `verify()` does not automatically detect a service querying another module's table via raw SQL strings or an HTTP client calling the wrong endpoint without an explicit type dependency. Such boundaries need conventions, integration tests, and data/infrastructure access controls.

## 9. Module Tests to Prove Dependencies Work at Runtime

A structurally valid edge can still fail if Spring cannot wire a bean, transactions fail, or contract semantics are wrong. `@ApplicationModuleTest` tests behavior within module scope and appropriate dependencies.

### 9.1. Testing `ordering` with Direct Dependencies

```java
// src/test/java/com/example/shop/ordering/OrderingModuleTests.java
package com.example.shop.ordering;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.ApplicationModuleTest.BootstrapMode;

@ApplicationModuleTest(mode = BootstrapMode.DIRECT_DEPENDENCIES)
class OrderingModuleTests {

    @Test
    void orderUsesCatalogAndInventoryContracts() {
        // Arrange: fixtures for catalog, inventory, and ordering.
        // Act: invoke the order-placement use case via ordering's public API.
        // Assert: price, reservation, order status, and errors match the contract.
    }
}
```

`DIRECT_DEPENDENCIES` is used when the tested module must start alongside its direct dependency modules. This is a **configuration skeleton**, not yet a complete behavioral test since fixtures and assertions are needed. With `STANDALONE`, supply test doubles for external collaborators when isolating. With `ALL_DEPENDENCIES`, scope can include transitive dependencies; pick the mode to fit test goals, never to legitimize a bad production dependency.

### 9.2. Testing Contracts at Both Ends

For the `ordering → inventory::reservations` edge, each side has distinct concerns:

- **Producer (`inventory`)**: when stock is sufficient, `reserve` produces a valid receipt; when insufficient, the API rejects with the documented error; data is never corrupted.
- **Consumer (`ordering`)**: reservation outcome governs order acceptance; out-of-stock errors do not create "placed" orders; timeouts or retries follow policy.

When an API changes method names, payloads, or error semantics, consumer tests catch cross-module breakage. For critical contracts, add integration tests running both modules together rather than mocking everything.

## 10. Data and Event Tests to Guard Hidden Dependencies

### 10.1. Database Dependencies

A module might avoid importing `inventory.StockRepository` yet still execute raw SQL directly against the `stock` table:

```sql
-- Anti-pattern example: ordering directly alters data owned by inventory.
UPDATE stock
SET available = available - :qty
WHERE sku = :sku;
```

`ApplicationModules.verify()` will not necessarily catch this hidden dependency because the link lives inside a SQL string or infrastructure access. Guard against it through schema/table ownership conventions, query reviews, and integration tests; in high-control environments, enforce database permissions.

Test stock `1` against two concurrent `reserve(1)` requests: at most one succeeds and stock never turns negative. For multi-step transactions, verify consistent rollbacks. Having a public interface does not automatically protect data invariants.

### 10.2. Event Dependencies

Event types are contracts that must be clearly specified:

```java
// ordering/events/OrderPlaced.java
package com.example.shop.ordering.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

The `billing` module can register a listener using `OrderPlaced`. In the Spring Modulith model, `billing` depends on `ordering::events` at the type level; **there is no need** for `ordering` to import `billing`'s listener.

Tests must confirm events reflect truly accepted orders under transaction semantics, listeners process payloads properly without charging twice upon replay, and handler failures have suitable retry/recovery mechanisms. `@NamedInterface` only controls type-reference surface; it does not guarantee exactly-once publication or delivery.

### 10.3. Dependencies via HTTP, Message Brokers, and Schemas

When two components communicate over HTTP or a broker, contracts may take the form of URIs, event types, JSON schemas, message versions, or retry semantics. Document these relationships in the dependency matrix **even though** `verify()` does not directly see a cross-module Java import.

Test serialization contracts, network errors, payload compatibility, authorization, and duplicate messages. Notably, putting an HTTP client inside an `internal` package does not eliminate the runtime dependency on an external API.

## 11. Reading Verification Errors to Fix Root Causes

When `verify()` fails, do not start by expanding `allowedDependencies`. Diagnose first:

| Error category | Question to ask | Preferred fix |
| --- | --- | --- |
| **Internal access** | Does the caller genuinely need that implementation type? | Expose a business-meaningful interface/DTO; caller removes `internal` import |
| **Outside `allowedDependencies`** | Is this a valid new business requirement or an ad-hoc dependency? | If valid, update policy with review; otherwise remove dependency |
| **Module cycle** | Which module truly owns the decision? Is event direction inverted? | Fix collaboration direction, split contracts/flows, or revisit boundaries |
| **Test context fails to start** | Missing beans/test infrastructure or wrong bootstrap scope? | Configure test at the right scope; never widen production APIs arbitrarily |
| **Contract test fails** | Did the API change semantics without updating consumers? | Fix contract/migration or implementation; add compatibility tests |
| **Integration / event test fails** | Broken transactions, retries, data, or idempotency? | Fix behavior in owning module and interaction policy |

### 11.1. When Is Editing `allowedDependencies` Warranted?

Suppose a new use case requires `ordering` to reference `billing::paymentRequests`. Check:

1. Does `billing` truly own this payment command?
2. Is an immediate synchronous outcome needed to decide order state?
3. Is `billing::paymentRequests` published with stable types and errors?
4. Does adding this edge create a cycle with the existing `billing → ordering::events` edge?
5. Is there an alternative orchestration or event design that avoids a cycle?

If you add `ordering → billing` while `billing → ordering` already exists, **the cycle is not fixed by merely editing the dependency list**. Fix the design. `allowedDependencies` expresses approved reference permissions; it does not legitimize cyclic dependencies.

### 11.2. Avoiding "Permanent Exceptions"

Marking a module `OPEN` can help when migrating a legacy codebase full of cross-imports, provided you inventory existing violations and set criteria to return to `CLOSED`. Turning `internal` into a named interface to silence red tests usually promotes implementation details into unintended APIs. Never let every module access every interface just to resolve one local error.

## 12. CI Quality Gates for Dependency Policies

Policies are truly protected only when code changes must pass automated verification:

```text
Pull request
   |
   +-- Compile / JUnit
   |       |
   |       +-- ApplicationModules.verify()
   |               ├── No cyclic dependencies
   |               ├── No internal package imports
   |               └── No exceeding allowedDependencies
   |
   +-- @ApplicationModuleTest / contract tests
   |       └── APIs and inter-module interactions work properly
   |
   +-- Database / transaction / concurrency tests
   |       └── Data-owning modules preserve invariants
   |
   +-- Event / integration tests
           └── Payloads, retries, idempotency, and error handling are sound
   |
   +-- Mandatory gates pass -> eligible for review/merge
```

With Maven, `./mvnw -B test` can run JUnit and architecture tests when properly configured; Gradle projects use their matching test task. Ensure `ModularityTests` is genuinely discovered by the test runner, never skipped, and fails the job on verify violations. Tests needing databases or brokers may sit in separate stages, provided clear merge rules define when they are mandatory.

### 12.1. Practical Metrics of Improvement

Do not track only "green tests"; evaluate across development cycles:

- Does an internal change inside `inventory` force edits in `ordering`?
- Are more modules accumulating direct dependencies on one central module without clear justification?
- Are new `internal` imports, ownership-crossing SQL queries, or events carrying internal entities appearing?
- Are public contracts easy to understand with consumer tests covering failure paths?
- When an incident occurs, can you pinpoint the invariant owner and missing test?

A graph with fewer edges is not automatically better. One edge with a clear business rationale and a well-guarded contract is worth far more than hidden coupling through databases or shared helpers.

## 13. Practice Exercise: Approving or Rejecting Proposed Dependencies

A ticket management app consists of `booking`, `seating`, `payment`, and `notification`. Initially:

```text
booking      → seating::reservations
payment      → booking::events
notification → booking::events
```

The team proposes:

1. `booking` calls `seating.internal.SeatRepository` directly to reserve seats for high speed.
2. `booking` uses `seating::reservations.reserve(...)` and receives a seat-reservation receipt ID.
3. `payment` imports `booking.events.BookingConfirmed` to initiate collection.
4. `booking` imports `payment.internal.PaymentService` to check whether funds were captured.
5. `notification` asks for venue information inside the `BookingConfirmed` event.
6. `seating` runs direct SQL updating the `booking` table to mark seats confirmed.

### 13.1. Analyzing Each Proposal

| Proposal | Assessment | Rationale or correction |
| --- | --- | --- |
| (1) Call internal repository | **Reject** | Violates closed module; `seating` must protect the no-double-selling invariant |
| (2) Call named interface | **Approve if contract is sound** | Matches owner; requires concurrency and error tests |
| (3) Listener imports event | **Approve if declared** | Source dependency `payment → booking::events` is valid |
| (4) Call `payment.internal` | **Reject current design** | Leaks internals; adding `booking → payment` risks forming a cycle |
| (5) Add event field | **Evaluate contract** | Verify real need, versioning, and consumer tests; never pass internal entities |
| (6) SQL bypassing owner | **Reject** | `seating` must not write tables/states owned by `booking` |

When designing how `booking` learns payment status, consider a clearly owned read model, events from `payment`, or a public payment-query API **without introducing a source-code cycle**. Using reverse events requires careful analysis of type dependencies and workflow states.

### 13.2. Self-Implementation Exercise

1. Draw the **source-code dependency** graph from the initial three edges, clearly distinguishing it from runtime event direction.
2. Write `@NamedInterface("reservations")` for `seating` and `@NamedInterface("events")` for `booking`.
3. Declare `allowedDependencies` on `booking`, `payment`, and `notification` matching approved edges.
4. Write `ApplicationModules.of(TicketsApplication.class).verify()` in JUnit.
5. Intentionally add a field of type `seating.internal.SeatRepository` inside `booking` and observe the architecture test fail; fix it using the public interface.
6. Propose an `@ApplicationModuleTest` for seat reservation, a concurrency test with two requests for one seat, a publish/consume test for `BookingConfirmed`, and an integration test for duplicate payment handling.

**Reference check:** A sound graph has `booking` depending on `seating::reservations`, and consumers `payment` and `notification` depending on `booking::events`; `booking` does not import payment listeners, and `seating` does not write booking data. Use events only when semantics allow; holding a seat typically requires an explicit response before confirming a ticket.

## 14. Checklist Before Adding or Approving a Dependency

- [ ] **source → target → named interface** is precisely identified.
- [ ] A clear use case and business rationale exist for the relationship.
- [ ] Target owns the requested rules, data, and decision.
- [ ] Referenced types live in the root-package API or a published named interface.
- [ ] Caller is restricted to that corresponding target slice in `allowedDependencies`.
- [ ] No direct imports of another module's entities, repositories, or `internal` services.
- [ ] No cyclic dependencies are introduced; runtime event direction is distinguished from type imports.
- [ ] Contract defines necessary data, errors, transactions, retries, and idempotency.
- [ ] No hidden dependencies exist via SQL, brokers, HTTP, or schemas outside verification scope.
- [ ] `ApplicationModules.verify()` runs in CI and fails on architectural violations.
- [ ] `@ApplicationModuleTest`/contract tests guard both producer and consumer behavior.
- [ ] Database, concurrency, event, and integration tests cover critical invariants and side effects.
- [ ] Any `OPEN` exceptions or temporary edges document rationale and exit criteria.
- [ ] When adding a new edge, the team evaluated cascading-change risks and cycle risks.

**Remember:** A valid dependency between modules is not "what code can import what code", but **permission to use a business contract intentionally published by its owning module**. Identify each edge by source, target, interface, and rationale; express it via `@NamedInterface` and `allowedDependencies`; use `ApplicationModules.verify()` to block structural violations; and use behavioral, data, and event tests to protect the real meaning of that relationship.
