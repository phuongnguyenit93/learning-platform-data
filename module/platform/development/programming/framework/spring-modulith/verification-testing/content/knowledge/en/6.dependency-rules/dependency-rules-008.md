# Dependency Cycles and Their Impact on Change

A **dependency cycle** occurs when you can start at an application module, follow dependency edges through one or more modules, and eventually return to the starting module. For example, `orders → inventory → pricing → orders` is a cycle. Modules inside a cycle are hard to change independently because a contract change in one place can trigger cascading effects elsewhere and circle back to the original module.

In Spring Modulith, checking for dependency cycles belongs to the **Dependency rules** group of the `SPRING_MODULITH_VERIFICATION_TESTING` module. The module's goal is verifying architectural boundaries with `ApplicationModules` and dependency rules, practicing `@ApplicationModuleTest`, event testing, database testing, and integration testing, combined with CI quality gates to prevent invalid dependencies and regressions. This lesson dives into **what a dependency cycle between application modules means, its impact when modifying code, how to break cycles, and how to automatically prevent cycles from reappearing**.

## 1. Recap: What Does a Dependency Edge Between Two Modules Mean?

In a Spring Boot application split into application modules, the notation **A → B** means source code/bytecode in A references types or members owned by B. For instance, A uses a type from B in a constructor, field, parameter, return type, `extends`/`implements`, or calls a method on a class belonging to B.

```mermaid
flowchart LR
    A["Module A (consumer)"] -->|"uses type/API"| B["Module B (provider)"]
```

A single directed edge **does not by itself create a cycle**. If only `orders → inventory` exists, the `inventory` module does not thereby depend back on `orders`. To form a cycle, there must be a directed path from `inventory` back to `orders`.

Distinguish three concepts:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Direct dependency** | `orders → inventory` | Java code references exist from `orders` to `inventory` |
| **Transitive dependency path** | `orders → inventory → pricing` | Changes in `pricing` can indirectly affect `orders` via `inventory` |
| **Dependency cycle** | `orders → inventory → pricing → orders` | Following dependency directions from `orders` leads back to `orders` |

A transitive path **does not mean** `orders` directly imported a type from `pricing`. However, indirect dependency makes the blast radius of a change potentially wider than individual direct edges.

## 2. Two-Module Cycles and Multi-Module Cycles

### 2.1. Direct Cycle: A ↔ B

```mermaid
flowchart LR
    O[orders] --> I[inventory]
    I --> O
```

Example:

- `orders` uses `inventory.StockLookup` to check stock availability.
- `inventory` in turn uses `orders.OrderSummary` to build post-sale inventory reports.

The two Java references create the edges `orders → inventory` and `inventory → orders`. This is a **direct cycle**, even if Spring can still instantiate the involved beans.

### 2.2. Indirect Cycle: A → B → C → A

```mermaid
flowchart LR
    O[orders] -->|StockLookup| I[inventory]
    I -->|PriceCatalog| P[pricing]
    P -->|OrderTag| O
```

Each pair of modules may have **only a one-way dependency**, yet the overall graph still contains a cycle. If you only check pairs to look for `A ↔ B`, you will miss three-module cycles. Therefore, you must check **the entire directed dependency graph**.

An application can also contain multiple overlapping cycles, such as `A → B → A` and `B → C → B`. Never assume fixing one import in one spot resolves all cycles.

## 3. Concrete Java Example: The `orders → inventory → pricing → orders` Cycle

Suppose a Spring Boot application uses the default layout:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── OrderTag.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   ├── StockLookup.java
│   └── InventoryValuation.java
└── pricing
    ├── PriceCatalog.java
    └── DiscountCalculator.java
```

Under default module detection, `orders`, `inventory`, and `pricing` are three application modules. Under the typical closed-module setup, types in each module's root package form its default API, while sub-packages like `orders.internal` are unexposed internals.

### 3.1. `orders` Needs `inventory`

```java
// com/example/shop/inventory/StockLookup.java
package com.example.shop.inventory;

public interface StockLookup {
    boolean inStock(String sku, int quantity);
}
```

```java
// com/example/shop/orders/OrderService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockLookup;
import org.springframework.stereotype.Service;

@Service
public class OrderService {
    private final StockLookup stockLookup;

    public OrderService(StockLookup stockLookup) {
        this.stockLookup = stockLookup;
    }

    public boolean canPlaceOrder(String sku, int quantity) {
        return stockLookup.inStock(sku, quantity);
    }
}
```

`OrderService` receives `StockLookup` from the `inventory` module. The dependency direction is **`orders → inventory`**.

### 3.2. `inventory` Uses `pricing` to Value Stock

```java
// com/example/shop/pricing/PriceCatalog.java
package com.example.shop.pricing;

import java.math.BigDecimal;

public interface PriceCatalog {
    BigDecimal unitPrice(String sku);
}
```

```java
// com/example/shop/inventory/InventoryValuation.java
package com.example.shop.inventory;

import com.example.shop.pricing.PriceCatalog;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class InventoryValuation {
    private final PriceCatalog prices;

    public InventoryValuation(PriceCatalog prices) {
        this.prices = prices;
    }

    public BigDecimal valueOf(String sku, int quantity) {
        return prices.unitPrice(sku).multiply(BigDecimal.valueOf(quantity));
    }
}
```

`InventoryValuation` references `PriceCatalog`, creating **`inventory → pricing`**. Up to this point, the graph still **has no cycle**.

### 3.3. `pricing` Depends Back on `orders`

```java
// com/example/shop/orders/OrderTag.java
package com.example.shop.orders;

public enum OrderTag {
    STANDARD, VIP
}
```

```java
// com/example/shop/pricing/DiscountCalculator.java
package com.example.shop.pricing;

import com.example.shop.orders.OrderTag;
import java.math.BigDecimal;

public class DiscountCalculator {
    public BigDecimal apply(BigDecimal subtotal, OrderTag tag) {
        return tag == OrderTag.VIP
                ? subtotal.multiply(new BigDecimal("0.90"))
                : subtotal;
    }
}
```

Simply **the `OrderTag` parameter** and comparison against `OrderTag.VIP` in the `pricing` module creates **`pricing → orders`**. Together, the three edges form the cycle **`orders → inventory → pricing → orders`**.

This example illustrates Java relationships. The `StockLookup` and `PriceCatalog` interfaces need implementing beans for an integration context to run, yet **the existence of the architectural cycle does not depend on whether the context starts up successfully**.

## 4. Why Do Dependency Cycles Make Change Difficult?

### 4.1. Contract Changes Ripple Across Multiple Modules

Suppose the pricing team needs to expand `OrderTag` from `STANDARD` and `VIP` into multiple discount tiers. Because `OrderTag` currently belongs to `orders`, `pricing.DiscountCalculator` must care about this change. If `pricing` modifies pricing rules and valuation methods, `inventory.InventoryValuation` may need updates as well. Then `orders`, which consumes inventory functionality, may need to retest business flows relying on results from `inventory`.

```mermaid
flowchart LR
    O["orders<br/>changes OrderTag"] -->|"affects type consumer"| P["pricing<br/>updates DiscountCalculator"]
    P -->|"affects API consumer"| I["inventory<br/>retests valuation"]
    I -->|"affects API consumer"| O
```

This is a **risk propagation path**, not a claim that every change forces edits across all three modules. If contracts are backward-compatible and stably designed, consumers may not need code edits. The downside is that a cycle introduces mutual impact potential and makes isolated work harder to guarantee.

### 4.2. Loss of Independent Module Comprehension and Testing

To understand `orders`'s behavior, a developer must understand `inventory`; to understand `inventory`, they must understand `pricing`; and `pricing` circles back to using types from `orders`. The reading and verification surface grows larger.

In integration tests, a module's direct or transitive dependency set can drag in many other modules. A cycle signals blurred boundaries, causing isolated test contexts to easily require unexpected mocks, bean wiring, or test data.

### 4.3. Seemingly Local Changes Become Architectural Changes

For example, a developer wants to move the `OrderTag` enum into `orders.internal` to "clean up the API". Since `pricing` still imports that enum, the change exposes an **internal API** violation. Or a developer adds `@Import` pointing to the opposite module's configuration and inadvertently adds a reverse edge. The issue arises immediately in the Java structure, before any business logic executes.

### 4.4. Distinguish Three Kinds of Cycles

| Cycle kind | Example | How to confirm |
| --- | --- | --- |
| **Application-module dependency cycle** | `orders → inventory → pricing → orders` | Module graph analysis via `ApplicationModules.verify()` |
| **Spring bean dependency cycle** | Bean `OrderService` injects `InventoryService`, which injects `OrderService` back | Spring context bootstrap/integration test |
| **Call recursion or runtime deadlock** | `a()` calls `b()` and `b()` calls `a()` without a base case; two transactions cross-lock | Unit/integration tests, logs, runtime flow analysis |

They **can be related, yet are not identical**. An application-module cycle can arise purely from enums and interfaces with zero bean injection cycles. Conversely, a bean cycle inside **the same application module** does not necessarily create a dependency cycle **between modules**. Nor does a module cycle automatically cause infinite recursion or deadlock.

## 5. Verifying Cycles with `ApplicationModules.verify()`

A JUnit test can run within the project's test suite:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With modules properly detected by Spring Modulith, `verify()` checks the default architectural rules, including **the application module graph is acyclic**, **no accessing another module's internal packages outside published APIs**, and **respecting `allowedDependencies` when declared**.

In the `orders → inventory → pricing → orders` example, verification should be expected to **fail due to a cycle**. There is no need to start three services, insert test data, or wait for sales features to run in order to identify the architectural cycle.

When a failure occurs, read the full **cycle path** reported by the analyzer and trace the exact class/method producing each edge. Do not arbitrarily tweak business calls: a cycle can stem from a field, annotation, return type, `extends`, `implements`, or a `Class` reference in metadata.

### Distinguishing `verify()` from Spring Context Tests

`ApplicationModules.verify()` checks structural constraints. In contrast, `@ApplicationModuleTest` boots a module-scoped Spring context to verify **wiring and runtime behavior**.

```java
// src/test/java/com/example/shop/orders/OrdersModuleTests.java
package com.example.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class OrdersModuleTests {

    @Test
    void startsWithItsDirectDependencies() {
        // Add assertions for beans and real business flows of orders.
    }
}
```

`DIRECT_DEPENDENCIES` widens the test scope to direct dependency modules recognized by the model; `STANDALONE` is narrower, while `ALL_DEPENDENCIES` adds transitive dependencies. Do not switch `STANDALONE` to `ALL_DEPENDENCIES` as a way to "fix" an architectural cycle. Passing a Spring context test **does not mean** the application module graph is cycle-free; you must run the dedicated structural verification test.

## 6. Breaking Cycles by Assigning Proper Contract Ownership

In the initial example, `pricing` depended on `orders.OrderTag`. Ask: **whose responsibility is the discount tier?** If it is actually a customer loyalty tier, it may belong in a `customers` module exposing `CustomerTier`, rather than an enum owned by `orders`.

### 6.1. Extract Stable Concepts to the Right Owning Module

```java
// com/example/shop/customers/CustomerTier.java
package com.example.shop.customers;

public enum CustomerTier {
    STANDARD, VIP
}
```

`pricing` uses the type exposed by `customers`:

```java
// com/example/shop/pricing/DiscountCalculator.java
package com.example.shop.pricing;

import com.example.shop.customers.CustomerTier;
import java.math.BigDecimal;

public class DiscountCalculator {
    public BigDecimal apply(BigDecimal subtotal, CustomerTier tier) {
        return tier == CustomerTier.VIP
                ? subtotal.multiply(new BigDecimal("0.90"))
                : subtotal;
    }
}
```

After removing **all remaining references** from `pricing` to `orders`, the example graph becomes:

```mermaid
flowchart LR
    O[orders] --> I[inventory]
    I --> P[pricing]
    P --> C[customers]
```

There is no longer a directed path from `customers` or `pricing` back to `orders`, so **the cycle is broken**. This change makes sense if `CustomerTier` genuinely belongs to `customers`'s responsibility, is published as a stable contract, and introduces no other reverse edges.

**Do not create a `common` module just to dump every DTO/enum caught in a cycle.** An "everything shared" module easily becomes a dumping ground of unclear responsibilities, eroding cohesion. Pick the module owning the concept by domain responsibility; if it is a shared contract, clarify who has authority to change it and which consumers depend on it.

### 6.2. Translating Data at the Boundary

Another approach is for `orders` to keep `OrderTag` for order business logic, while `pricing` accepts only **the input it actually needs**, such as a `DiscountContext` in `pricing`'s API:

```java
// com/example/shop/pricing/DiscountContext.java
package com.example.shop.pricing;

public record DiscountContext(boolean eligibleForVipDiscount) {}
```

```java
// com/example/shop/pricing/DiscountCalculator.java
package com.example.shop.pricing;

import java.math.BigDecimal;

public class DiscountCalculator {
    public BigDecimal apply(BigDecimal subtotal, DiscountContext context) {
        return context.eligibleForVipDiscount()
                ? subtotal.multiply(new BigDecimal("0.90"))
                : subtotal;
    }
}
```

Consumers can translate customer or order state into `DiscountContext` before calling `pricing`'s API. Once `pricing` itself **no longer imports `orders.OrderTag`**, the `pricing → orders` edge is eliminated.

The advantage here is that `pricing` owns its input contract, reducing blast radius when order enums or models change. The trade-off is clarifying who computes `eligibleForVipDiscount` and avoiding duplicating critical rules across modules. A focused DTO owned by the right contract module is usually better than duplicating large domain models.

## 7. Breaking Cycles with Events: Getting Type Dependency Direction Right

A common cause of cycles is **the event-publishing module simultaneously calling the receiving module directly**, while the receiving module imports the publisher's event type.

Suppose `orders` publishes `OrderPlaced`, defined by `orders` itself, and `inventory` listens to it:

```java
// com/example/shop/orders/OrderPlaced.java
package com.example.shop.orders;

public record OrderPlaced(String orderId, String sku, int quantity) {}
```

```java
// com/example/shop/inventory/internal/OrderPlacedHandler.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedHandler {

    @EventListener
    void on(OrderPlaced event) {
        // Process inventory according to a defined event protocol.
    }
}
```

The listener has a parameter of type `orders.OrderPlaced`, creating **`inventory → orders`**. If `orders` simultaneously injects `inventory.StockLookup`, the system also has **`orders → inventory`**, forming a cycle.

**Events do not automatically eliminate all dependencies.** Spring delivers the message from `orders` to `inventory` at runtime, yet the listener still must know **the `OrderPlaced` type** and thus has a source-code dependency in the direction `inventory → orders`.

### Two Design Directions, Chosen by Business Semantics

**Approach A — Primarily event-driven communication:** `orders` publishes `OrderPlaced` and does not directly call `inventory` types in this workflow. Then `inventory → orders` can be the sole dependency direction between the two modules. In exchange, `inventory`'s reaction happens via events, requiring clear decisions on timing, failure handling, and consistency. Do not apply this arbitrarily if business rules require confirming stock *before* accepting an order.

**Approach B — Primarily one-way synchronous communication:** `orders` uses `inventory.StockReservation` APIs to reserve items. `inventory` can publish `StockReserved` **owned by `inventory`**, and `orders` listens to advance order status; both the API caller and the listener depend in the direction **`orders → inventory`**. The `inventory` module never needs to import any type in `orders`:

```java
// com/example/shop/inventory/StockReserved.java
package com.example.shop.inventory;

public record StockReserved(String reservationId, String sku, int quantity) {}
```

```java
// com/example/shop/orders/internal/StockReservedHandler.java
package com.example.shop.orders.internal;

import com.example.shop.inventory.StockReserved;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class StockReservedHandler {

    @EventListener
    void on(StockReserved event) {
        // Update order status from the stock-reserved event.
    }
}
```

Approach B fits when `inventory` owns the reservation event; you still need to ensure identifier contracts (`reservationId`, `sku`), idempotency, and appropriate transactional behavior. **Not every cycle should be fixed with events.** If two modules depend on each other due to split responsibilities, fixing model ownership is often simpler.

## 8. Where Can Dependency Cycles Arise?

Direct service calls are not the only source of cycles. Inspect all Java type references:

| Mechanism in A | Example A → B | What if B already depends on A? |
| --- | --- | --- |
| Field or constructor type | `private final BService service;` | Can close a cycle |
| Parameter / return type | `BResult handle(BCommand command)` | Can close a cycle |
| Inheritance / implementation | `class AImpl implements BPort` | Can close a cycle |
| Static method call | `BUtils.calculate(...)` | Can close a cycle |
| Annotation containing class literal | `@Import(BConfiguration.class)` | Can close a cycle |
| Event listener with parameter type from B | `void on(BEvent event)` | Can close a cycle |
| Bean name or reflection via string | `getBean("bService")`; `Class.forName("...")` | Can cause runtime coupling yet may not be recognized as a type edge |

Cycles at the **behavioral level** can also exist via databases, HTTP, topics, or configuration paths that static Java dependency analysis cannot fully deduce. `ApplicationModules.verify()` checks structural relationships within its detection scope; it does not replace data-flow and runtime integration analysis.

## 9. Do `allowedDependencies` and Named Interfaces Prevent Cycles?

Example declaration for `orders`:

```java
// com/example/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.orders;
```

And for `inventory`:

```java
// com/example/shop/inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "pricing"
)
package com.example.shop.inventory;
```

These declarations specify **which modules may be referenced**, yet **create no actual edges** without Java references. More importantly, they **do not legitimize cycles**. Even if every edge in a cycle appears in its caller's `allowedDependencies`, `verify()` still enforces the **acyclic** rule.

If module B exposes types via `@NamedInterface`, A can use syntax like `allowedDependencies = "inventory::api"` to narrow the permitted API slice. Exposing a named interface protects internal details, but **does not automatically break a cycle** if B still references A back. You must fix **the direction of actual references** so the graph becomes acyclic.

Once a cycle is broken, you can declare explicit limits:

```java
// com/example/shop/pricing/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "customers"
)
package com.example.shop.pricing;
```

Following the `pricing → customers` refactoring example, this list prevents `pricing` from accidentally reintroducing a reference to `orders` and recreating the cycle. Check `pricing`'s other real dependencies before applying the allowlist so you do not block intentionally designed edges.

## 10. Impact on Tests, Databases, and Transactions

### 10.1. Testing Changes Along Module Boundaries

Once cycles are removed, you can layer your tests:

1. **Static verification:** `ApplicationModules.verify()` to catch invalid edges, cycles, and internal access.
2. **Unit tests:** test `pricing` calculations, `orders` order states, and `inventory` stock math in small functional units.
3. **`@ApplicationModuleTest`:** verify wiring, public services, and events within defined module/dependency scopes.
4. **Integration tests:** verify scenarios requiring databases, transactions, migrations, brokers, or multi-module collaboration; confirm real business paths.

A module test can specify its scope explicitly:

```java
// src/test/java/com/example/shop/inventory/InventoryModuleTests.java
package com.example.shop.inventory;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class InventoryModuleTests {

    @Test
    void startsWithDirectDependencies() {
        // Add assertions for inventory contract and bean wiring.
    }
}
```

Do not conclude a cycle is gone just because `@ApplicationModuleTest` boots cleanly; run `verify()` separately. Conversely, `verify()` passing does not prove transactions, repositories, test databases, or listeners work properly at runtime.

### 10.2. Databases and Events Can Create Hard-to-See Coupling

Suppose `orders` and `inventory` both query the `inventory_stock` table using SQL strings. Schema changes can break both modules even when Java imports between them never change. Or `orders` publishes events by string topic name and `inventory` subscribes to that name: the system has a runtime messaging contract that Java type analysis will not necessarily capture completely.

Once source-code cycles are untangled, still **identify the data-owning module** and **interaction contracts**. If `inventory` owns the stock table, consider letting other modules use a published API rather than reaching into `inventory`'s internal schema. For events, verify at minimum payload, producer/consumer, idempotency, retries, commit timing, and failure reactions.

Breaking cycles in the Java graph is an essential architectural condition, yet **not sufficient on its own to eliminate all operational dependencies**.

## 11. Analyzing Change Impact Using the Graph

The dependency graph uses the **consumer → provider** direction. Thus, if **provider B**'s API changes, to find modules *at risk* of being affected, follow **incoming edges backward** from B to its consumers.

Example graph after refactoring:

```mermaid
flowchart LR
    O[orders] --> I[inventory]
    I --> P[pricing]
    P --> C[customers]
```

If `customers.CustomerTier` changes, `pricing` is a direct consumer; `inventory` and `orders` are indirect consumers along the dependency path. **This is the priority evaluation scope**, not a guarantee that all of them will have to change code.

In a cyclic graph, traversing backward from any module in the cycle can loop back to the starting module. That reflects a mutually coupled cluster of modules with no clean boundary cut.

When reviewing a pull request that modifies a public API:

- Identify the module owning the modified type/contract.
- Find modules directly referencing it.
- Check whether indirect consumers are affected by behavioral changes or forwarded contracts.
- Check whether any new edge introduces a path back to the originating module.
- Add appropriate tests at the change site and genuinely impacted consumers.

If a change stays inside the **internal implementation** of a closed module and consumers adhere to the API, ideally far fewer places need changes. That is the payoff of module boundaries and stable contracts.

## 12. CI Quality Gates to Prevent Cycles from Returning

An illustrative verification sequence for pull requests:

```text
Changes in pull request
    ↓
Compile application and test code
    ↓
ModularityTests: ApplicationModules.verify()
    ├── No dependency cycles?
    ├── No access to internal packages?
    └── Adheres to allowedDependencies?
    ↓
Unit tests / @ApplicationModuleTest
    ↓
Critical integration tests for DB, events, transactions
    ↓
Merge only when all required gates PASS
```

In a Maven project, the JUnit test `ModularityTests` can run with the standard test command, for example:

```bash
mvn test
```

In a Gradle project:

```bash
./gradlew test
```

These two commands are only **examples of running tests**; adjust them to your project's build tool and configuration. Ensure CI **does not skip tests**, and that `ModularityTests` is actually picked up by the test runner. A `verify()` test that never executes cannot guard PRs against new dependency cycles.

For the quality gate to remain valuable, keep the architectural test after refactoring. Deleting `verify()` just to get a green pipeline invites cycles back as soon as someone adds a cross-module parameter, annotation, or call.

## 13. Workflow When Tests Report a Dependency Cycle

When `ApplicationModules.verify()` fails due to a cycle:

1. **Read the cycle path:** e.g., `orders → inventory → pricing → orders`. Pay attention to each edge's direction.
2. **Locate every Java reference creating an edge:** fields, constructors, method signatures, interfaces, static calls, annotations, or event types; distinguish from string-based runtime lookups.
3. **Identify misplaced responsibility:** why does `pricing` need `orders.OrderTag`? Does `OrderTag` belong to orders, or is it a customer/pricing concept?
4. **Pick the edge to eliminate:** replace the contract, move type ownership, translate DTOs at the boundary, or redesign collaboration per business semantics.
5. **Fix all remaining references:** deleting an import while leaving a field or annotation keeps the edge intact; never replace a Java import with reflection to "dodge" verification.
6. **Re-run `verify()`**, then run relevant behavioral and DB/event tests if collaboration changed.
7. **Keep the test in CI** and add `allowedDependencies` restrictions on modules whose dependency direction needs protection.

Prefer fixes that **alter business semantics the least** while removing the cycle. For instance, moving an enum to its rightful owning module and translating data at the boundary is usually simpler than rewriting an entire synchronous flow into an asynchronous one.

## 14. Self-Check Exercises

### Exercise 1 — Identifying a Cycle

Given the graph:

```text
orders -> inventory
inventory -> pricing
pricing -> customers
customers -> orders
```

**Question:** Is there a dependency cycle? If so, write out the full path.

**Answer:** Yes: `orders → inventory → pricing → customers → orders`. No two modules need to depend directly on each other back-and-forth to form a cycle.

### Exercise 2 — Acyclic Dependency Paths

```text
orders -> inventory
orders -> payments
inventory -> pricing
payments -> pricing
```

**Question:** Is there a cycle? If `pricing` changes a shared API, who should be reviewed?

**Answer:** No cycle; there is no directed path returning to any starting module. `inventory` and `payments` are direct consumers of `pricing`; `orders` is an indirect consumer along both paths. Assess the actual impact of the API change on consumers rather than assuming all of them must modify code.

### Exercise 3 — Do Events Automatically Remove Cycles?

`orders` takes `inventory.StockLookup` in its constructor. `inventory` registers an `@EventListener` with a parameter of type `orders.OrderPlaced`.

**Question:** Does the graph have a cycle? If the listener method is simply made asynchronous, does the cycle vanish?

**Answer:** Yes: the constructor creates `orders → inventory`, and the event listener parameter creates `inventory → orders`. Making the listener asynchronous only affects runtime timing; `OrderPlaced` still belongs to `orders`, so the static dependency edge **does not change**. Breaking the cycle requires changing type reference direction or collaboration design.

### Exercise 4 — Is Adding `allowedDependencies` Enough?

Module `orders` depends on `inventory`, `inventory` depends on `pricing`, and `pricing` depends on `orders`. All three modules declare `allowedDependencies` permitting the next module in the cycle.

**Question:** Does `verify()` consider that cycle valid because every edge is listed?

**Answer:** No. `allowedDependencies` checks **which individual edges are permitted**, while the **acyclic** rule checks the shape of **the entire graph**. Permitting each edge does not eliminate the cycle.

### Exercise 5 — Distinguishing Module Cycles from Bean Cycles

Two Spring beans `AService` and `BService` inject each other, yet both classes live inside the same `orders` application module; neither class references another module.

**Question:** Does this automatically create a dependency cycle between application modules?

**Answer:** No. This is a potential **bean dependency cycle inside `orders`**, to be handled via design and Spring context tests, not a cycle **between application modules**. Conversely, a Java-type cycle across three modules can exist even with zero bean cycles.

## 15. Takeaways for Review and Refactoring

A dependency cycle is not just "two classes calling each other". It is **a closed directed path in the application module graph**. Cycles make contract changes, impact analysis, isolated testing, and boundary enforcement harder to predict.

In Spring Modulith, the reliable approach is to **establish proper contract ownership, remove backward dependency edges, and guard the architecture with `ApplicationModules.verify()`**. Then use `@ApplicationModuleTest` and integration tests to verify wiring, events, databases, and business behavior. CI quality gates must run these tests consistently so resolved cycles do not sneak back in.

## References

- [Spring Modulith — Fundamentals: Application Modules, APIs and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [ArchUnit User Guide — Dependencies and Architecture Rules](https://www.archunit.org/userguide/html/000_Index.html)
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
