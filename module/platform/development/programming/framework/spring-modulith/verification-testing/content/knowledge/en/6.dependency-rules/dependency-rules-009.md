# Direct Cycles and Multi-Module Cycles

A system can obey dependency rules for **each pair of modules** in isolation and still form a **dependency cycle** when all edges are combined. Direct cycles are easy to spot because two modules depend back and forth on each other: `A → B → A`. Multi-module cycles are subtler: `A → B → C → A`, where no pair of modules necessarily references each other bidirectionally.

This lesson belongs to the **Dependency rules** chapter of `SPRING_MODULITH_VERIFICATION_TESTING`. In this course, we practice using `ApplicationModules` to verify boundaries, combining inter-application-module dependency rules with `@ApplicationModuleTest`, event testing, database testing, and integration testing, then setting up CI quality gates to prevent invalid dependencies and regressions. This lesson focuses on distinguishing **direct cycles** from **multi-module cycles**, identifying them on a directed graph, and breaking cycles without distorting business semantics.

## 1. Lock In Edge Direction Before Searching for Cycles

Suppose the `orders` application module declares a field of type `inventory.StockAvailability`:

```java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;

class OrderPlacementService {
    private final StockAvailability stock;

    OrderPlacementService(StockAvailability stock) {
        this.stock = stock;
    }
}
```

Code in `orders` **knows a type owned by `inventory`**, so we draw **`orders → inventory`**. The arrow direction is **consumer → provider**, not the direction of returned data or control flow when Spring invokes a bean.

```mermaid
flowchart LR
    O["orders: consumer"] -->|"StockAvailability type"| I["inventory: type owner"]
```

When reading a graph, distinguish:

| Term | Example | Meaning |
| --- | --- | --- |
| **Direct edge** | `A → B` | Code in A references a type/member belonging to B |
| **Path** | `A → B → C` | Following directed edges from A to C |
| **Cycle** | `A → B → C → A` | A closed path returning to the starting point |
| **Directed Acyclic Graph (DAG)** | `A → B`, `A → C`, `B → C` | No directed path returns to any starting module |

Do not confuse a transitive path with a direct edge: from `A → B → C` you **cannot conclude** A imports a type defined by C. Yet A can still suffer indirect impact if C's contract forces B to change.

In a standard Spring Modulith setup, direct sub-packages under the application package are typically recognized as application modules. Java types in one module create relationships to another via fields, constructors, parameter/return types, inheritance, calls, type-bearing annotations, etc. A configuration string `"BService"` or resource path is not necessarily analyzed as a Java type edge; that boundary must be verified separately.

## 2. Direct Cycles: Two Modules Depending on Each Other

Consider two modules `orders` and `inventory`:

```mermaid
flowchart LR
    O[orders] -->|"uses StockAvailability"| I[inventory]
    I -->|"uses OrderReference"| O
```

The first edge is `orders → inventory`. The second edge is `inventory → orders`. Since the path **`orders → inventory → orders`** exists, this is a **direct cycle between two modules**.

### 2.1. Java Example Creating the First Edge

The `inventory` module exposes a stock availability contract:

```java
// inventory/StockAvailability.java
package com.example.shop.inventory;

public interface StockAvailability {
    boolean available(String sku, int requestedQuantity);
}
```

The `orders` module uses this contract:

```java
// orders/OrderPlacementService.java
package com.example.shop.orders;

import com.example.shop.inventory.StockAvailability;

public class OrderPlacementService {

    private final StockAvailability stock;

    public OrderPlacementService(StockAvailability stock) {
        this.stock = stock;
    }

    public boolean canPlace(String sku, int quantity) {
        return stock.available(sku, quantity);
    }
}
```

`orders` references `StockAvailability` in a field and constructor, hence **`orders → inventory`**. Whether Spring registers this class as a bean or not does not alter the type relationship.

### 2.2. Java Example Creating the Reverse Edge

The `orders` module also defines an identifier type:

```java
// orders/OrderReference.java
package com.example.shop.orders;

public record OrderReference(String value) {}
```

Suppose `inventory` accepts that type when reserving stock:

```java
// inventory/InventoryReservation.java
package com.example.shop.inventory;

import com.example.shop.orders.OrderReference;

public class InventoryReservation {

    public void reserve(String sku, int quantity, OrderReference order) {
        // Illustrative example: persistence implementation omitted.
    }
}
```

`InventoryReservation.reserve(...)` takes a parameter of type `OrderReference` belonging to `orders`. Thus **`inventory → orders`** exists. The two edges form a cycle **even if `reserve(...)` has never been called** and even if no beans inject each other.

### 2.3. Why Direct Cycles Easily Slip Past Code Review

Each individual change can look reasonable: `orders` checks stock, while `inventory` wants to store a reference to the order. However, when both modules own part of each other's contracts, every API change risks forcing edits on the other side. Reviewing a single PR file by file may not reveal the pre-existing reverse edge.

**Quick detection rule:** whenever you see `A → B`, check B for **any** Java reference back to A. A single `B → A` edge is enough to create a two-module cycle, regardless of whether that reference sits in a constructor, annotation, listener, or `implements`.

## 3. Breaking a Direct Cycle: Translating Data at the Boundary

In the example above, `inventory` does not necessarily need to know **the `orders.OrderReference` type**. It only needs a reference identifier to link the reservation business flow. The `inventory` module can own its own input contract:

```java
// inventory/ReservationRequest.java
package com.example.shop.inventory;

public record ReservationRequest(
        String sku, int quantity, String externalReference) {}
```

```java
// inventory/InventoryReservation.java
package com.example.shop.inventory;

public class InventoryReservation {

    public void reserve(ReservationRequest request) {
        // Check and record reservation in inventory.
    }
}
```

On the `orders` side, convert `OrderReference` into a value for `inventory`'s API:

```java
// Example inside orders
var request = new com.example.shop.inventory.ReservationRequest(
        sku, quantity, orderReference.value());
inventoryReservation.reserve(request);
```

Now `orders` still depends on `inventory`, yet `inventory` **no longer needs to import any type from `orders`** in the example. The graph becomes:

```mermaid
flowchart LR
    O[orders] -->|"ReservationRequest, InventoryReservation"| I[inventory]
```

The crucial condition is that **no other reverse reference remains** inside `inventory`. Removing a single import will not break the cycle if the module still accepts an `orders` type through another method, annotation, or event listener.

This fix keeps boundaries clear: `inventory` owns the reservation request contract, and `orders` translates values at the call site. There is no need to create a `common` module for every data type; assign contracts to the module matching domain responsibility.

## 4. Multi-Module Cycles: One-Way Pairs Forming a Closed Loop

A **three-module** cycle can arise when:

- `checkout → shipping`: checkout needs a shipping quote.
- `shipping → notifications`: shipping uses the notification service.
- `notifications → checkout`: notifications handles an event type owned by checkout.

```mermaid
flowchart LR
    C[checkout] -->|"ShippingQuote"| S[shipping]
    S -->|"DeliveryNoticeSender"| N[notifications]
    N -->|"CheckoutCompleted"| C
```

None of the three pairs above has to contain **two directly opposing edges**. Yet following the arrows from `checkout` loops back to `checkout`, so **the overall graph contains a cycle**.

### 4.1. Edge `checkout → shipping`

```java
// shipping/ShippingQuote.java
package com.example.shop.shipping;

import java.math.BigDecimal;

public interface ShippingQuote {
    BigDecimal costFor(String postalCode);
}
```

```java
// checkout/CheckoutPlanner.java
package com.example.shop.checkout;

import com.example.shop.shipping.ShippingQuote;
import java.math.BigDecimal;

public class CheckoutPlanner {

    private final ShippingQuote quote;

    public CheckoutPlanner(ShippingQuote quote) {
        this.quote = quote;
    }

    public BigDecimal shippingCost(String postalCode) {
        return quote.costFor(postalCode);
    }
}
```

`CheckoutPlanner`'s constructor creates **`checkout → shipping`**.

### 4.2. Edge `shipping → notifications`

```java
// notifications/DeliveryNoticeSender.java
package com.example.shop.notifications;

public interface DeliveryNoticeSender {
    void send(String shipmentId);
}
```

```java
// shipping/ShippingDispatch.java
package com.example.shop.shipping;

import com.example.shop.notifications.DeliveryNoticeSender;

public class ShippingDispatch {

    private final DeliveryNoticeSender notices;

    public ShippingDispatch(DeliveryNoticeSender notices) {
        this.notices = notices;
    }

    public void dispatched(String shipmentId) {
        notices.send(shipmentId);
    }
}
```

This is **`shipping → notifications`**. There is no direct reference from `notifications` back to `shipping` in these two snippets.

### 4.3. Edge `notifications → checkout`

```java
// checkout/CheckoutCompleted.java
package com.example.shop.checkout;

public record CheckoutCompleted(String checkoutId) {}
```

```java
// notifications/CheckoutCompletedListener.java
package com.example.shop.notifications;

import com.example.shop.checkout.CheckoutCompleted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class CheckoutCompletedListener {

    @EventListener
    void on(CheckoutCompleted event) {
        // Send confirmation notification per event contract.
    }
}
```

The `CheckoutCompleted` parameter is a type belonging to `checkout`, so the listener creates **`notifications → checkout`**. The fact that the runtime event flows *from* checkout *to* notifications does not invert the **source-code dependency** edge.

The three classes above close into a cycle without needing a dependency injection cycle. When running architectural verification, evaluate **the entire module graph**, not just the `checkout/shipping`, `shipping/notifications`, and `notifications/checkout` pairs separately.

## 5. Four-Module Cycles and Multiple Overlapping Cycles

Larger cycles can pass through four or more modules:

```mermaid
flowchart LR
    A[orders] --> B[inventory]
    B --> C[pricing]
    C --> D[customer-profile]
    D --> A
```

The closed path is `orders → inventory → pricing → customer-profile → orders`. Checking only `A ↔ B` will miss it.

Another graph can contain **multiple cycles**:

```mermaid
flowchart LR
    A[A] --> B[B]
    B --> C[C]
    C --> A
    B --> D[D]
    D --> B
    E[E] --> A
```

Here both `A → B → C → A` and `B → D → B` exist. Module `E` depends on A yet **does not belong to a cycle itself**, because there is no path returning to E.

Key distinction: **undirected connectivity** is not enough to form a cycle; there must be a path **following the arrow directions** back to the starting point. If the diagram only has `E → A → B → C` with no edge returning to E, E is not in a cycle.

## 6. Comparing Direct Cycles vs. Multi-Module Cycles

| Criterion | Direct cycle | Multi-module cycle |
| --- | --- | --- |
| Smallest common loop | `A → B → A` | `A → B → C → A`, can be longer |
| Requires a bidirectional pair? | Yes, between A and B | **No** |
| Visual identification | Check both `A → B` and `B → A` | Trace entire directed paths |
| Single-class review risk | Missing the reverse reference in the other module | Missing edges in the third/fourth module |
| How to break | Remove at least one direction `A → B` or `B → A` | Remove or reverse at least one edge on every involved cycle path |
| Appropriate verification | Inspect full application-module graph | Inspect full application-module graph |

"Removing an edge" here is a graph-level condition: ensure **no alternative cycle path remains**. In a graph with multiple cycles, fixing one edge of the first cycle will not necessarily eliminate the second cycle.

## 7. When Does a Diagram Look Like a Cycle When None Exists?

### 7.1. Two Paths Converging on One Provider

```mermaid
flowchart LR
    A[checkout] --> B[shipping]
    A --> C[pricing]
    B --> C
```

There are two paths from `checkout` to `pricing`: directly and through `shipping`. Yet **there is no path from pricing back to checkout or shipping**, so this is a **DAG** (Directed Acyclic Graph).

### 7.2. Runtime Call Return Order Is Not a Static Edge

`checkout` calls `shipping`'s API; `shipping` returns a result. The returned data flow **is not** an edge `shipping → checkout`. For a reverse edge to exist, `shipping`'s code must reference a type/member of `checkout` (or another dependency mechanism recognized by the analyzer).

### 7.3. A Listener Receiving an Event Does Not Prove the Publisher Depends on the Receiver

If `notifications` has a listener taking `checkout.CheckoutCompleted`, that is **`notifications → checkout`**. Do not draw `checkout → notifications` simply because events travel in that direction. Check whether `checkout`'s code actually uses any type owned by `notifications`.

### 7.4. Bean Cycles Differ from Application-Module Cycles

Two beans `AService` and `BService` in **the same module** injecting each other can break Spring wiring, yet do not create **a cycle between two application modules**. Conversely, a Java cycle `checkout → shipping → notifications → checkout` can arise solely from interfaces and event parameters while a Spring context still initializes in a specific setup.

Use **`ApplicationModules.verify()`** for module architecture; use **Spring context tests** to verify bean wiring, and behavioral tests to verify recursion, events, or runtime transactions.

## 8. How to Detect Cycles from a Directed Graph

Two mental models are useful alongside built-in tools:

### 8.1. Path Traversal and Back-Edge Detection

Starting from module A, follow edges `A → B`, `B → C`, ... If you revisit a module already on **the current traversal path**, a cycle exists.

The DFS algorithm model typically uses three states:

| State | Meaning |
| --- | --- |
| **Unvisited** | Module has not been explored yet |
| **Visiting** | Module is currently on the active DFS stack |
| **Completed** | All outgoing edges from the module have been explored |

If DFS reaches a module in the **Visiting** state, that is a *back edge* confirming a cycle. For example, when the active path is `checkout → shipping → notifications` and we see `notifications → checkout`, `checkout` is still on the stack: a cycle is found.

**Note:** encountering an already-visited module *from another branch* is not enough to conclude a cycle. You must distinguish the "Visiting" state from "Completed".

### 8.2. Strongly Connected Components (SCC)

A **strongly connected component** is a group of modules in which every module can reach every other module in the same group. If an SCC contains **two or more** modules, at least one cycle definitely exists among them.

In the example:

```text
A -> B -> C -> A
B -> D -> B
E -> A
```

The set `{A, B, C, D}` forms one SCC because they can all reach one another along directed paths; `E` does not belong to that group because no path leads from A/B/C/D back to E. Viewing SCCs identifies **clusters of mutually coupled modules**, not just a single loop.

In Spring Modulith work, **there is no need to implement DFS/Tarjan manually just for standard verification**. `ApplicationModules.verify()` already checks the module graph for cycles; understanding DFS/SCC mainly helps read failure reports and plan refactorings accurately.

## 9. Breaking Multi-Module Cycles Without Creating Another Cycle

Returning to the three modules:

```text
checkout -> shipping -> notifications -> checkout
```

One option is for `shipping` **not to call `notifications`'s API directly**. Instead, `shipping` publishes an event it owns itself, and `notifications` listens for that event:

```java
// shipping/ShipmentDispatched.java
package com.example.shop.shipping;

public record ShipmentDispatched(String shipmentId) {}
```

```java
// shipping/ShippingDispatch.java
package com.example.shop.shipping;

import org.springframework.context.ApplicationEventPublisher;

public class ShippingDispatch {

    private final ApplicationEventPublisher events;

    public ShippingDispatch(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void dispatched(String shipmentId) {
        events.publishEvent(new ShipmentDispatched(shipmentId));
    }
}
```

```java
// notifications/ShipmentDispatchedListener.java
package com.example.shop.notifications;

import com.example.shop.shipping.ShipmentDispatched;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
public class ShipmentDispatchedListener {

    @EventListener
    void on(ShipmentDispatched event) {
        // Notify about dispatched shipment.
    }
}
```

After this change, **shipping no longer depends on notifications** to send shipment notices. `notifications` references `shipping`'s event type; the new Java direction is **`notifications → shipping`**.

Assuming `notifications` still consumes `checkout.CheckoutCompleted`, the graph becomes:

```mermaid
flowchart LR
    C[checkout] --> S[shipping]
    N[notifications] -->|"ShipmentDispatched"| S
    N -->|"CheckoutCompleted"| C
```

No directed path leads back to `notifications`, so **no cycle remains in the illustrated graph**. Crucially, `shipping`'s usage of `notifications.DeliveryNoticeSender` was truly removed; if old code remains, the `shipping → notifications` edge stays and the cycle has not vanished.

**Trade-off:** using events alters runtime coordination; the publisher may no longer receive notification outcomes synchronously at the call site. Design timing, listener error handling, idempotency, retries, transactions, and delivery guarantees according to business requirements. Do not convert every synchronous call into an event just to get a green architecture test.

## 10. Non-Event Resolution Strategies

| Strategy | Example | When appropriate |
| --- | --- | --- |
| **Return contract to proper owner** | `inventory` defines `ReservationRequest` instead of taking `orders.OrderReference` | B only needs input data, not A's domain model |
| **Translate DTOs at boundary** | A converts `OrderReference` into `String externalReference` or B's DTO | Want to avoid sending internal domain types across boundaries |
| **Invert via public interface** | B exposes an extension point, A implements B's interface | B needs extensibility without importing A's concrete classes |
| **Publisher-owned events** | `shipping.ShipmentDispatched`, listened to by `notifications` | Asynchronous contracts fit business semantics |
| **Split module with proper ownership** | Move customer verification policy to an `identity` module | Two modules cycle due to misplaced concept ownership |

All techniques aim to **change actual dependency edges**, not hide edges:

- Replacing an `import` with `Class.forName("...")` hides type dependencies from static analysis while keeping runtime coupling.
- Dumping all DTOs into `common` without ownership boundaries turns `common` into a centralized coupling magnet.
- Switching to DI via an interface **does not eliminate the edge** if the interface still belongs to the module the caller already depended on. Check **which module owns the interface**.

## 11. Verifying Cycles with `ApplicationModules.verify()`

A JUnit test can execute Spring Modulith architectural verification:

```java
// src/test/java/com/example/shop/ModularityTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the application module model from the application structure and module detection configuration. `verify()` checks applicable architectural rules, including:

1. **No cycles** between application modules.
2. **No accessing internals** of other modules outside published APIs.
3. **Adherence to `allowedDependencies`** if modules declare dependency restrictions.

With an `orders → inventory → orders` or `checkout → shipping → notifications → checkout` cycle, expect the test to **fail** when those relationships are recognized by the analyzer. Because this is a **structural** check, there is no need to execute a long business flow for the cycle to manifest at runtime.

When `verify()` fails, **read the violation message and exact edge chain**. A single run can report cycles alongside internal package accesses or `allowedDependencies` violations. Do not rely on assumed exception names or formatting details: presentation can vary across versions.

### 11.1. Example of Allowed-Dependencies Constraints

If `checkout` may only use `shipping`'s API, declare it in its root package:

```java
// checkout/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "shipping"
)
package com.example.shop.checkout;
```

`allowedDependencies = "shipping"` is an **allow policy**, not a generator of a `checkout → shipping` edge. The actual edge appears when `checkout` code uses `ShippingQuote` or another type from shipping. More importantly, **even if every edge in a cycle is listed as allowed, the cycle still violates the acyclicity rule**.

If you need to restrict B's API surface, use `@NamedInterface` on the package B wishes to expose and declare `shipping::interfaceName`. Exposing a named interface controls API surface area, yet does not automatically break an existing cycle.

### 11.2. Additional Cases to Check

Recognized dependencies are based on Java types/bytecode, whereas **reflection**, string-based configuration, bean names, SQL, or topic names can create runtime coupling not fully deduced by the analyzer. If a `verify()` test passes, it means **the executed rules found no violations within their analysis scope**, not that every integration flow is free of operational loops.

At the same time, never treat asynchronous event publication as an "invisible" dependency. A listener with a parameter of another module's event type still creates an explicit Java reference and can close a cycle.

## 12. What Else Does `@ApplicationModuleTest` Check?

`@ApplicationModuleTest` bootstraps a module-scoped Spring context to verify bean wiring and behavior. Example for `checkout` after breaking the cycle:

```java
// src/test/java/com/example/shop/checkout/CheckoutModuleTests.java
package com.example.shop.checkout;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest(
    mode = ApplicationModuleTest.BootstrapMode.DIRECT_DEPENDENCIES
)
class CheckoutModuleTests {

    @Test
    void startsWithDirectModuleDependencies() {
        // Add assertions for checkout business logic and Spring wiring.
    }
}
```

Typically, `STANDALONE` focuses on the tested module, `DIRECT_DEPENDENCIES` adds direct dependencies, and `ALL_DEPENDENCIES` includes transitive dependencies per the module model. They serve **scoped integration testing**, and do not replace `ApplicationModules.verify()` for proving acyclicity.

Three things to distinguish:

- **A test context booting cleanly** does not prove all architectural edges are valid. Some Java type cycles do not create bean cycles.
- **Architecture tests passing** does not prove listeners actually receive events, beans are wired properly, or repositories persist data as expected.
- **Testing with `ALL_DEPENDENCIES`** is not a "fix" for a module cycle; needing too many modules to test a small feature may signal boundaries need review.

When shifting from synchronous calls to events to break a cycle, add integration tests covering event publication/consumption, transaction timing, listener errors, and duplicate handling. If modules interact via a database, test repositories, migrations, and data ownership; coupling cycles through SQL/shared schemas do not necessarily appear in the Java type graph.

## 13. CI Quality Gates: Blocking Both Direct and Multi-Module Cycles

A simple pipeline can use JUnit architecture tests as a quality gate:

```text
Pull request
    |
    v
Compile source/test classes
    |
    v
ModularityTests -> ApplicationModules.verify()
    |-- 2-module cycle?
    |-- 3+-module cycle?
    |-- internal API access?
    '-- wrong allowedDependencies?
    |
    v
Unit tests -> @ApplicationModuleTest -> relevant integration tests
    |
    v
Merge when all required steps PASS
```

For the gate to be meaningful, jobs must actually run the tests rather than skipping them via `skipTests` or partial suite filters. When a developer adds one small import forming the final `C → A` edge and closing `A → B → C → A`, the architecture test must run on that PR to catch it early.

For the three-module example in Section 4, a clear set of test expectations:

| Code state | Key edges | Cycle verification expectation |
| --- | --- | --- |
| Initial | `checkout → shipping → notifications → checkout` | **FAIL** |
| Removing `@EventListener` only while keeping `CheckoutCompleted` parameter in notifications | `notifications → checkout` remains | **May still FAIL** |
| Removing all `shipping → notifications` references, switching to `shipping.ShipmentDispatched` event | `checkout → shipping`; `notifications → shipping` and `notifications → checkout` | **No cycle in the illustrated subgraph** |
| Re-adding `shipping → notifications` in another configuration | Cycle loop is re-established | **FAIL** |

Note: these PASS/FAIL expectations apply **specifically to the illustrated cycle**. A real project may have other architectural violations; removing one cycle alone cannot guarantee the entire `verify()` run passes.

## 14. Investigation Workflow When a Cycle Is Reported

When a change causes the architecture test to fail:

1. **Record the complete cycle path**, e.g., `checkout → shipping → notifications → checkout`. Do not stop at the first two modules.
2. **Locate the source of each edge**: class, field, parameter, return type, annotation carrying `SomeType.class`, `implements`, static call, or event listener.
3. **Classify the cycle**: direct two-module, three-module, or overlapping cycles. With multiple cycles, examine the entire cluster of involved modules.
4. **Question contract ownership**: who owns the data, events, and interfaces? Is one module needlessly referencing another's details?
5. **Choose a cut point aligned with business semantics**: translate DTOs at boundaries, move type ownership, remove backward dependencies, or adjust collaboration via APIs/events.
6. **Find every remaining reference** along the edge being removed. Deleting one import line is insufficient if the class keeps other references.
7. **Re-run `verify()`**, then run unit/module/integration tests in affected modules. Keep the architecture test in CI so the cycle cannot return.

You do not necessarily pick the easiest edge to delete. Pick the edge that **most violates responsibility boundaries**; that way the post-fix architecture stays resilient as business requirements evolve.

## 15. Exercises: Distinguishing Direct and Indirect Cycles

### Exercise 1 — Two Modules

```text
orders -> inventory
inventory -> orders
```

**Question:** Is there a cycle? Which kind?

**Answer:** Yes, a **direct cycle** `orders → inventory → orders`. Two edges suffice.

### Exercise 2 — Three Modules Without Any Bidirectional Pair

```text
checkout -> shipping
shipping -> notifications
notifications -> checkout
```

**Question:** Is there a cycle even though no pair depends directly on each other back-and-forth?

**Answer:** Yes, a **three-module cycle** `checkout → shipping → notifications → checkout`. You must inspect the full directed graph.

### Exercise 3 — Transitive Path Without a Cycle

```text
checkout -> shipping
checkout -> pricing
shipping -> pricing
```

**Question:** Is there a cycle?

**Answer:** No. `pricing` has no dependency path leading back to `checkout` or `shipping`. It is a DAG.

### Exercise 4 — Multiple Cycles Sharing One Module

```text
A -> B
B -> C
C -> A
B -> D
D -> B
E -> A
```

**Question:** How many obvious cycles exist? Is E part of a cycle?

**Answer:** There are at least two cycles: `A → B → C → A` and `B → D → B`. E **is not in a cycle** under the given edges because no path returns from A/B/C/D to E. Modules `A, B, C, D` form a strongly connected cluster.

### Exercise 5 — What Effect Does Changing the Event Type Have?

`checkout` calls `shipping`'s API; `shipping` calls `notifications.DeliveryNoticeSender`; `notifications` handles `checkout.CheckoutCompleted`. A developer replaces the `shipping → notifications` call with `shipping` publishing `shipping.ShipmentDispatched` and `notifications` listening to the new event type.

**Question:** After removing all old references, does the original cycle remain?

**Answer:** No, given the stated edges. `checkout → shipping`, `notifications → checkout`, and `notifications → shipping` do not form a closed loop. Still, test event publishing/consumption and runtime failure modes.

### Exercise 6 — Test Boundaries

Two Spring beans inside the **same** `orders` module inject each other. There are no Java code edges between `orders` and any other application module.

**Question:** Is that a cycle between application modules?

**Answer:** No. That is an internal bean cycle issue (which may affect startup), not an inter-application-module dependency cycle. Test the Spring context and fix the bean design separately.

## 16. Summary

A **direct cycle** is a closed loop through two modules, such as `A → B → A`. A **multi-module cycle** involves three or more modules along the loop, such as `A → B → C → A`; it can exist even with no bidirectional pair. Both violate the **acyclic** rule of the Spring Modulith application module model.

To detect accurately, use **the directed graph of the entire application**, not merely pairwise import checks. To fix sustainably, identify which module owns the contract, remove or reverse misplaced references, and prove the closed loop is gone. Finally, keep `ApplicationModules.verify()` in CI and complement it with `@ApplicationModuleTest` alongside event, database, and integration tests whenever inter-module collaboration changes.

## References

- [Spring Modulith — Fundamentals: Application Modules, Named Interfaces, and Allowed Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [ArchUnit User Guide — Dependencies and Architecture Rules](https://www.archunit.org/userguide/html/000_Index.html)
- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html)
