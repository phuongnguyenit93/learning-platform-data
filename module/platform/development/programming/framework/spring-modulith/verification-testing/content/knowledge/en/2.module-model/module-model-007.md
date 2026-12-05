# Module Dependencies and Dependency Direction

In a modular monolith Spring Boot application, multiple modules run together in a single process. That **does not mean every module should import or directly call every class of another module**. When the ordering module needs to check inventory availability, for example, the design must answer: which module depends on which, in what direction does that dependency point, and does it cause two modules to form a cycle?

Spring Modulith builds the `ApplicationModules` model from package structure and reference relationships between Java types. This model lets you observe **module dependencies** as a directed graph and use `verify()` to check architectural boundaries.

This lesson belongs to the **Module Model** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Understanding dependency direction correctly helps restrict `allowedDependencies`, place APIs in the right modules, write `@ApplicationModuleTest`, test events and data with proper responsibilities, and establish CI quality gates to prevent invalid dependencies and regressions.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain an edge `A → B` on the module graph and derive it from a concrete Java reference.
2. Distinguish architectural dependency relationships from runtime execution flows of requests, events, or data.
3. Identify direct dependencies, indirect dependencies, and cycles across two or more modules.
4. Distinguish a reference to a **public API** from a reference into an **internal package** of another module.
5. Use `@ApplicationModule(allowedDependencies = ...)` and named interfaces to restrict valid dependencies.
6. Write an `ApplicationModules.of(...).verify()` test as an architectural guardrail in CI.
7. Analyze the impact of the dependency graph on module-level integration testing.

## 2. What Does a Dependency Between Modules Mean?

Suppose Spring Modulith detects three application modules: `orders`, `inventory`, and `shipping`.

**Working definition:** an edge **`A → B`** exists when code belonging to module `A` references a Java type belonging to module `B` in a way recognized by the structural analysis mechanism.

| Aspect | Meaning of `orders → inventory` |
| --- | --- |
| Source module | `orders`, where the type declaring the reference lives |
| Target module | `inventory`, which owns the referenced type |
| Arrow direction | From **the consumer** to **the provider of the type/contract** |
| Observable cause in code | A class in `orders` injects `inventory.InventoryQuery` |
| What the arrow does **not** assert | That `inventory` must run first, that every request always calls `inventory`, or that `inventory` knows about `orders` |

Important reading rule:

> **`A → B` means A depends on B. To change B's contract, you must consider consumers such as A.** The arrow does not signify ownership of B by A.

The module dependency graph is a *directed graph*. Two modules running together in the Spring context do not automatically create an edge; it is the references between the relevant Java types that form the relationship.

### Modules Differ from Java Packages and Maven/Gradle Modules

`ApplicationModules` models **application modules** discovered by Spring Modulith, typically from direct sub-packages under the application package. A single module can contain multiple Java packages and does not need to be a separate Gradle or Maven project.

Therefore, importing from `orders.internal` to `orders.OrderOperations` is usually an **internal relationship within the same application module**. Importing from `orders.internal` to `inventory.InventoryQuery`, however, is a **cross-application-module boundary** relationship.

## 3. Building the Graph from a Realistic Package Structure

Suppose an order management application has the following structure:

```text
src/main/java/
└── com/acme/shop/
    ├── ShopApplication.java
    ├── orders/
    │   ├── OrderOperations.java
    │   ├── OrderId.java
    │   ├── events/
    │   │   ├── package-info.java
    │   │   └── OrderSubmitted.java
    │   └── internal/
    │       ├── DefaultOrderOperations.java
    │       └── OrderRepository.java
    ├── inventory/
    │   ├── InventoryQuery.java
    │   └── internal/
    │       └── DefaultInventoryQuery.java
    └── shipping/
        ├── ShippingOperations.java
        └── internal/
            └── OrderSubmittedListener.java
```

Startup class:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Under the default detection strategy, the three direct sub-packages `orders`, `inventory`, and `shipping` form three application modules. The packages `orders.internal`, `orders.events`, `inventory.internal`, and `shipping.internal` belong to their corresponding parent modules by default.

### Step 1: Identify the Module Owning Each Type

| Type | Package | Owning Module |
| --- | --- | --- |
| `DefaultOrderOperations` | `com.acme.shop.orders.internal` | `orders` |
| `OrderOperations` | `com.acme.shop.orders` | `orders` |
| `InventoryQuery` | `com.acme.shop.inventory` | `inventory` |
| `OrderSubmitted` | `com.acme.shop.orders.events` | `orders` |
| `OrderSubmittedListener` | `com.acme.shop.shipping.internal` | `shipping` |

### Step 2: Find References Between Types

The `inventory` module provides a stock-checking contract:

```java
// com/acme/shop/inventory/InventoryQuery.java
package com.acme.shop.inventory;

public interface InventoryQuery {
    boolean isAvailable(String sku, int quantity);
}
```

The `orders` module provides an order placement contract and a public identifier type:

```java
// com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

public interface OrderOperations {
    OrderId submit(String sku, int quantity);
}
```

```java
// com/acme/shop/orders/OrderId.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderId(UUID value) {
}
```

The implementation of `orders` uses `InventoryQuery`:

```java
// com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.inventory.InventoryQuery;
import com.acme.shop.orders.OrderId;
import com.acme.shop.orders.OrderOperations;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final InventoryQuery inventory;

    DefaultOrderOperations(InventoryQuery inventory) {
        this.inventory = inventory;
    }

    @Override
    public OrderId submit(String sku, int quantity) {
        if (!inventory.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        // Illustrates dependency direction; order saving and transactions are omitted.
        return new OrderId(UUID.randomUUID());
    }
}
```

`DefaultOrderOperations`'s constructor references an interface **belonging to the `inventory` module**. The result is the edge:

```mermaid
flowchart LR
    O["orders<br/>DefaultOrderOperations"] -->|"InventoryQuery"| I["inventory<br/>API: InventoryQuery"]
```

The direction here is **`orders → inventory`**. Do not flip it to `inventory → orders` just because in business terms inventory "serves orders"; the side declaring the Java dependency is the source.

### Step 3: Aggregate at the Module Level

Suppose the `shipping` module listens to the order-submitted event exposed by `orders`. `OrderSubmittedListener` has an `OrderSubmitted` parameter, adding the edge `shipping → orders`.

```mermaid
flowchart LR
    S["shipping"] -->|"OrderSubmitted"| O["orders"]
    O -->|"InventoryQuery"| I["inventory"]
```

The graph has three vertices, two edges, and **no cycles**. Each edge is a dependency aggregated from concrete type references; even if `shipping` has multiple listeners using types from `orders`, conceptually there is still a `shipping → orders` relationship.

## 4. Which References Can Create a Dependency?

It is not only `@Autowired` or constructor injection that creates dependencies. With code/bytecode-based architectural analysis (Spring Modulith uses ArchUnit), static Java type relationships can be inspected from many places.

| Reference Form in Source Module | Example | Derived Module Direction |
| --- | --- | --- |
| Field or constructor parameter type | `private final InventoryQuery inventory;` | `orders → inventory` |
| Method parameter or return type | `InventorySnapshot getSnapshot();` | Module declaring method → module owning `InventorySnapshot` |
| Inheritance or interface implementation | `class X implements ExternalContract` | Module containing `X` → module containing `ExternalContract` |
| Instantiating objects or calling methods on another type | `new ExternalDto(...)` | Module containing calling code → module owning that type |
| Annotations or related type declarations | Referencing a type in another module in Java metadata | Can create a statically analyzed relationship depending on reference form |
| References between types in the same module | `orders.internal.Service → orders.OrderId` | Does **not** generate a cross-module edge |

What must be checked is **which module owns the target type**, and then whether the relationship crosses a boundary. Variable names, method names, or business intent do not determine edge direction on their own.

Static analysis has limits. For example, a class looked up by string name, reflection, or runtime configuration may not show up as an ordinary Java type edge. Therefore, `verify()` is strong at guarding recognized code dependencies, but does not replace integration tests for observing real runtime behavior.

## 5. Distinguishing Dependency Graph and Runtime Call Flow

These are two diagrams with different meanings:

| Perspective | Question | Example |
| --- | --- | --- |
| **Dependency graph** | "Which module's code must know about which module's types?" | `orders → inventory` because it injects `InventoryQuery` |
| **Call flow** | "When an operation runs, which component actually calls which?" | Upon submitting an order, `DefaultOrderOperations` may call `InventoryQuery.isAvailable(...)` |
| **Event flow** | "Who emits the event and who receives it?" | `orders` emits `OrderSubmitted`; `shipping` handles it |
| **Data flow** | "Which steps does data travel through?" | Order data → event payload → shipping logic |

The two perspectives may align in direction for synchronous calls, yet with events they often differ.

### Event Flow: Publisher and Consumer

The `orders` module defines the event:

```java
// com/acme/shop/orders/events/OrderSubmitted.java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(UUID orderId, String sku) {
}
```

Declare the event package as an exposed API:

```java
// com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

In code belonging to `orders`, we can publish the event via `ApplicationEventPublisher`. Abbreviated example:

```java
// An internal method inside the orders module.
import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.context.ApplicationEventPublisher;

void publishOrderSubmitted(
        ApplicationEventPublisher publisher,
        java.util.UUID orderId,
        String sku
) {
    publisher.publishEvent(new OrderSubmitted(orderId, sku));
}
```

The `shipping` module declares the listener:

```java
// com/acme/shop/shipping/internal/OrderSubmittedListener.java
package com.acme.shop.shipping.internal;

import com.acme.shop.orders.events.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderSubmittedListener {

    @EventListener
    void on(OrderSubmitted event) {
        // Illustrates reacting to an event; shipping logic lives in shipping.
        System.out.println("Preparing to ship order " + event.orderId());
    }
}
```

At runtime, the event travels from `orders` to consumer `shipping`:

```mermaid
flowchart LR
    O["orders<br/>publish OrderSubmitted"] -->|"Runtime event"| S["shipping<br/>@EventListener"]
```

Yet in the **code dependency graph**, the listener in `shipping` **imports the event type owned by `orders`**:

```mermaid
flowchart LR
    S["shipping<br/>listener depends on type OrderSubmitted"] -->|"Java dependency"| O["orders<br/>API: orders :: events"]
```

**The same use case can have two opposite-pointing arrows**, because one diagram depicts *publishing and receiving events*, while the other depicts *Java type references*. Calling `publishEvent(...)` in `orders` does not force `orders` to import `OrderSubmittedListener` or know that the `shipping` module exists.

Designing events this way keeps the event-emitting module decoupled from handling modules. However, if `orders` also imports `ShippingOperations`, it creates an additional edge `orders → shipping`, which combined with `shipping → orders` can form a cycle.

> **Lesson on direction:** do not invert edges on a dependency graph to match data flow or event flow. Always trace back to **the Java types referenced in source code**.

## 6. Direct, Indirect, and Cyclic Dependencies

Given the graph:

```mermaid
flowchart LR
    A["shipping"] --> B["orders"]
    B --> C["inventory"]
```

- **Direct dependencies:** `shipping → orders`, `orders → inventory`.
- **Indirect impact potential:** changing `inventory`'s public API can affect `orders`, leading to a business impact on `shipping`; however, **do not conclude** that `shipping` has a direct import from `inventory`.
- **Dependency path:** `shipping → orders → inventory` is a path in the graph.

When adding the edge `inventory → shipping`, we get:

```mermaid
flowchart LR
    S["shipping"] --> O["orders"]
    O --> I["inventory"]
    I --> S
```

This is a **three-module cycle**. Direct two-module cycles can also happen, such as `orders → inventory → orders`.

Why are cycles a problem?

1. Changing an API easily ripples back into the originating module, reducing the ability to edit modules independently.
2. Business responsibilities become hard to pinpoint: the "depending" module is simultaneously the "depended-upon" module.
3. Writing isolated tests gets harder when a module has to load or mock a dependency chain looping back to itself.
4. Exposed boundaries lose their layering value, even though the Java classes still compile.

A core rule of `ApplicationModules.verify()` is **not allowing application modules to form cyclic dependencies**. Having an edge point to a valid public API does not automatically make the whole cycle valid.

## 7. How Is Proper Dependency Direction Designed?

There is no absolute rule saying "which module must always come before which" across all business domains. However, there are decision-making patterns that help keep the graph clear.

### 7.1. The Orchestrating Module Depends on the Providing Module's Contract

If `orders` orchestrates order creation and needs to query stock, the reasonable direction can be **`orders → inventory`** via `InventoryQuery`. `inventory` does not need to import `OrderOperations` merely because it processes data serving the ordering flow.

### 7.2. Separate Stable Contracts from Implementation Details

Another module should not reference `inventory.internal.InventoryRepository`. Let the module owning the data provide an appropriate API, such as `inventory.InventoryQuery`, and keep JPA, query, and storage details inside internal packages.

### 7.3. Use Events to Keep the Emitting Module Unaware of Consumers

If `shipping` only needs to react when an order is confirmed, `orders` can publish `OrderSubmitted` and keep the event type in its API. The listener in `shipping` will depend on `orders`'s event contract. This avoids having `orders` call back into the shipping service just to notify it, though it does **not** mean every way of using events eliminates cycles automatically.

### 7.4. Do Not Use "shared" as a Default Escape Hatch

Moving key classes into a `shared` or `common` module just to clear cycle errors can leave APIs without clear ownership. Determine which module truly owns the contract, or split business responsibilities intentionally.

### 7.5. Evaluate Impact Before Reversing Direction

| Scenario | Direction to Consider | Risk If Reversed |
| --- | --- | --- |
| `orders` checks stock | `orders → inventory` | `inventory` depending back on `orders` easily creates a cycle |
| `shipping` receives order event | `shipping → orders :: events` in code | Making `orders` import `shipping`'s listener ties publisher to consumer |
| A module needs to read data from another module | Consumer → owning module's query API | Consumer directly imports internal repository or entity |
| A module invokes a callback belonging to another | Check contract placement and dependency direction | Callbacks sometimes accidentally create a second reverse edge |
| Multiple modules need the same data type | Place contract in domain-owning module or intentional contract module | Sharing persistence entities leaks implementation |

## 8. allowedDependencies Controls **Outgoing Edges** of a Module

`ApplicationModules` can detect relationships already present in code. When you want to stipulate **which edges are allowed to exist**, declare `allowedDependencies` on **the base package of the source module**:

```java
// com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.acme.shop.orders;
```

This means the `orders` module is permitted to depend on the **default API** of the `inventory` module. The rule is **not** placed on `inventory` to describe `orders`'s outgoing permissions.

For the `shipping` module needing only events from `orders`:

```java
// com/acme/shop/shipping/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.acme.shop.shipping;
```

Here `orders :: events` references the **`events` named interface** of `orders`, published via `@NamedInterface("events")`.

### Dependency Permission Matrix

| Source Module | Target Type | Valid in Example Config? | Reason |
| --- | --- | --- | --- |
| `orders` | `inventory.InventoryQuery` | Yes | `inventory` is allowed; type is in default API |
| `orders` | `inventory.internal.DefaultInventoryQuery` | No | Internal type of `inventory` |
| `orders` | `shipping.ShippingOperations` | No | `shipping` is outside `orders`'s `allowedDependencies` |
| `shipping` | `orders.events.OrderSubmitted` | Yes | Type belongs to `orders :: events` and is allowed |
| `shipping` | `orders.OrderOperations` | No | Only `orders :: events` is allowed, not `orders`'s default API |
| `shipping` | `orders.internal.OrderRepository` | No | Type belongs to `orders`'s internals |
| `orders` | `orders.internal.OrderRepository` | Yes if Java allows | Same module, not a cross-boundary edge |

**Both conditions must hold simultaneously:** the source module is permitted to depend on the **target interface**, and the target type belongs to an **exposed API** of that module. Allowing a module name does not automatically grant access to every `public` class in that module's sub-packages.

If the source module does not declare `allowedDependencies`, this explicit restriction list does not apply; rules about internal APIs and cyclic dependencies still matter.

### Distinguishing allowedDependencies from Module Discovery

`allowedDependencies` **does not create** dependency edges and does not create new modules. Declaring `allowedDependencies = "inventory"` only expresses permission; the edge `orders → inventory` still arises from a concrete Java reference.

Likewise, having permission to depend on `inventory` does not automatically cause `inventory`'s Spring beans to be bootstrapped in every test mode. Spring Test context scope is controlled separately by test configuration.

## 9. Testing Dependency Direction with JUnit

To verify architecture, start with a test independent of a full Spring context:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ModuleArchitectureTest {

    private final ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void discoversExpectedModules() {
        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("inventory").isPresent());
        assertTrue(modules.getModuleByName("shipping").isPresent());
    }

    @Test
    void enforcesAllowedDependencyDirections() {
        modules.verify();
    }
}
```

`verify()` checks Spring Modulith's core structural rules, including:

1. **Cyclic dependencies** between application modules.
2. **Access to internal types** of an application module from another module under the default closed model.
3. **Relationships missing from `allowedDependencies`**, if the source module declares this restriction.

This check is based on code structure analysis; it does not run a real order-creation flow and does not need to boot the full Spring Boot context just to verify the dependency graph.

### How to Intentionally Trigger Failures to Understand Output

**Scenario A — dependency direction outside the allowed list:** add a `ShippingOperations` field or constructor parameter to a class in `orders`, while `orders` only allows `inventory`. The new `orders → shipping` relationship violates `allowedDependencies`.

**Scenario B — dependency on internals:** make `DefaultOrderOperations` import a `public` type from `inventory.internal`. Java may compile, yet `verify()` will treat it as an API boundary violation.

**Scenario C — dependency cycle:** temporarily remove the list restriction to test an example, then have `inventory` use `shipping`'s API. Combined with `shipping → orders → inventory`, there is a cycle; `verify()` will report the cyclic violation in the graph.

After each scenario, **restore the valid design**: remove the invalid reference, define an appropriate API, or reorganize responsibilities instead of opening entire modules. Do not mechanically append to `allowedDependencies` whenever a new edge appears; first confirm that the edge direction is genuinely intended by design.

## 10. Relationship to @ApplicationModuleTest and Runtime Testing

The dependency model indicates which **direct or indirect** dependencies a module has; this helps when choosing bootstrap scope for module integration tests.

```java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleIntegrationTest {

    @Test
    void moduleContextLoads() {
        // Once fixtures and beans are complete, add business checks.
    }
}
```

With `orders → inventory`, the `orders` module test may need to provide a mock of `InventoryQuery` or widen the bootstrap scope to include real beans from dependent modules, depending on `@ApplicationModuleTest` configuration. **An architectural dependency edge does not guarantee Spring automatically loads every dependent module in every test mode.**

| Check Type | Question It Answers |
| --- | --- |
| `ApplicationModules.verify()` | "Do dependencies in code point in the right direction, go through valid APIs, and avoid cycles?" |
| `@ApplicationModuleTest` | "Does the target module behave properly inside the configured Spring Test context?" |
| Event testing | "Is the event actually emitted, received by the listener, and handled correctly?" |
| Database testing | "Are transactions, repositories, and the owning module's data updated properly?" |
| Integration / cross-module testing | "Does a business flow spanning multiple modules run accurately according to contracts?" |

For example, `verify()` can confirm that `shipping` is allowed to reference `orders :: events`. Yet only runtime testing confirms that `OrderSubmitted` is published in the right situation, the listener is actually invoked, and transactions and retries behave as expected.

An architecture with edges pointing in the right direction **can still have business bugs**. Conversely, a passing integration test **does not prove every import between modules complies with the design**.

## 11. Bringing Dependency Graph Verification into the CI Quality Gate

`ModuleArchitectureTest` should belong to the mandatory test suite before merging code. The workflow can look like this:

```mermaid
flowchart TD
    A["Source code change"] --> B["Compile + run JUnit"]
    B --> C{"ApplicationModules.verify() passes?"}
    C -->|"No"| D["Fail quality gate<br/>Fix API, dependency direction, or cycle"]
    C -->|"Yes"| E["Run required integration/event/DB tests"]
    E --> F{"Required tests pass?"}
    F -->|"No"| G["Block merge and fix behavior"]
    F -->|"Yes"| H["Allow merge per project workflow"]
```

Example run commands based on the project's build tool:

```bash
# Maven project:
./mvnw test

# Or Gradle project:
./gradlew test
```

On Windows, use the corresponding wrappers `mvnw.cmd` or `gradlew.bat`. These commands are **CI implementation examples**, not executed within the scope of this article.

If a project splits tests into multiple groups, make sure `ModuleArchitectureTest` is actually picked up by the CI runner and a failing `verify()` test fails the job. Merely printing the module diagram without failing on errors means the quality gate does not yet protect dependency direction.

## 12. Diagnosing Invalid Dependency Directions

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Unexpected `inventory → orders` edge appears | A class in `inventory` imports a type from `orders` | Find the source type; confirm whether `inventory` truly needs to know `orders` |
| `verify()` reports internal access | Target is a type in an unexposed sub-package | Switch the consumer to the target module's API or expose the right named interface |
| `verify()` reports outside `allowedDependencies` | Source module references an unlisted module/interface | Review the design decision before adding permission |
| `verify()` reports a cycle | There is a path A → … → A in the graph | Identify the unnecessary reverse edge, extract orchestration, or use events in the right direction |
| An event flows `orders → shipping` yet the graph shows `shipping → orders` | Confusing event flow with type dependency | Check which module the listener imports the event type from |
| `@ApplicationModuleTest` lacks a bean from a dependent module | Bootstrap mode or test fixtures do not supply the needed dependency | Adjust test scope or mock the required API |
| Expected module is not detected | Application root or detection strategy does not cover that package | Inspect `ApplicationModules.of(...)`, packages, and discovery config |

### A Consistent Error-Reading Workflow

When you receive an architectural violation message, go step by step:

1. Identify the **source type**, package path, and module owning the source type.
2. Identify the **target type**, its owning module, and the API/interface containing the target type.
3. Draw the **source → target** edge in the right direction.
4. Check whether the source module has `allowedDependencies` and whether it allows the right API.
5. Check whether the target type is exposed under module rules or belongs to an internal package.
6. Check whether the new edge creates a path looping back to the source module.
7. Fix the design, then re-run `verify()` and relevant behavior tests.

This workflow avoids knee-jerk reactions like granting unlimited permissions or exposing entire repositories, which weaken the initial boundaries.

## 13. Hands-On Exercise: Reading the Graph, Finding Wrong Directions

Suppose a payments application has four modules:

```text
com.acme.payments
├── PaymentsApplication.java
├── checkout/
│   ├── CheckoutOperations.java
│   └── internal/CheckoutService.java
├── pricing/
│   ├── PriceQuote.java
│   └── internal/PricingCalculator.java
├── ledger/
│   ├── LedgerOperations.java
│   ├── events/
│   │   ├── package-info.java  (@NamedInterface("events"))
│   │   └── EntryRecorded.java
│   └── internal/LedgerRepository.java
└── reporting/
    └── internal/EntryRecordedListener.java
```

Declared static references:

- `checkout.internal.CheckoutService` injects `pricing.PriceQuote` and `ledger.LedgerOperations`.
- `reporting.internal.EntryRecordedListener` has a method taking `ledger.events.EntryRecorded`.
- `pricing.internal.PricingCalculator` only uses types inside the `pricing` module.
- `ledger` does not reference any type belonging to other modules yet.

Assume the configuration:

```java
// com/acme/payments/checkout/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {"pricing", "ledger"}
)
package com.acme.payments.checkout;
```

```java
// com/acme/payments/reporting/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "ledger :: events"
)
package com.acme.payments.reporting;
```

**Questions:**

1. List the derived direct dependency edges. Write them with the correct `A → B` direction.
2. Are there any cyclic dependencies in the initial setup?
3. If `reporting` imports `ledger.internal.LedgerRepository` (assuming Java allows it), which rule does it violate?
4. If `ledger` begins injecting `checkout.CheckoutOperations`, what problem appears in the graph?
5. If `reporting` only has `ledger :: events` yet calls `ledger.LedgerOperations`, what happens?
6. The `EntryRecorded` event is published from `ledger` to `reporting` at runtime. Does the dependency graph flip to `ledger → reporting` because of that?
7. Name one minimal automated test that prevents all structural errors above in CI.

**Suggested Answers:**

1. `checkout → pricing`, `checkout → ledger`, and `reporting → ledger`.
2. No. The stated edges do not form any path back to a source module.
3. Accessing an **internal type of the `ledger` module**; `reporting` having access to `ledger :: events` does not permit using the repository.
4. A cycle **`checkout → ledger → checkout`** appears. Even though `checkout.CheckoutOperations` is a public API, a cycle between two modules is still a structural violation.
5. `reporting` depends on the default `ledger` API outside its declared `allowedDependencies`; review the contract rather than blindly adding permission just to turn the test green.
6. **No.** The event flow may go from publisher to consumer at runtime, yet the listener still references `EntryRecorded` owned by `ledger`; the static edge is `reporting → ledger`.
7. A JUnit test calling `ApplicationModules.of(PaymentsApplication.class).verify()` executed in CI's mandatory test suite.

### Advanced Exercise

Add an `audit` module that only listens to `ledger :: events`, then draw the new graph. It will have the edge **`audit → ledger`**; without reverse references or other cycles, increasing the number of consumers does not introduce a dependency cycle.

Next, intentionally give `EntryRecorded` a field of type `reporting.internal.ReportRow`. Deduce why the event contract itself in `ledger` can now pull in a `ledger → reporting` dependency, even though `ledger` has never injected `reporting`'s listener. A better fix is keeping event payloads made of value types independent of consumers.

## 14. Checklist When Reviewing Module Dependencies

- [ ] Identify **the modules owning the source and target types**, then draw the edge.
- [ ] Consistently read `A → B` as **A depends on B**.
- [ ] Distinguish the static dependency graph from runtime call flow, event flow, and data flow.
- [ ] Do not confuse references between sub-packages **in the same module** with cross-module dependencies.
- [ ] Cross-module edges go only to valid public APIs or named interfaces.
- [ ] The source module's `allowedDependencies` matches the edges genuinely required.
- [ ] The graph forms no direct or indirect cycles.
- [ ] Consumers do not directly import another module's internal repositories, entities, or services.
- [ ] A JUnit test calling `ApplicationModules.of(...).verify()` runs in the CI quality gate.
- [ ] Supplementary `@ApplicationModuleTest`, event, database, and integration tests confirm runtime behavior.

**Remember:** a module dependency is **a directed relationship from the module containing the reference to the module owning the referenced type**. Architectural decisions must check **edge direction**, **exposed target API**, **`allowedDependencies` restrictions**, and **cycles in the graph**. When `verify()` runs in CI, these rules become an automatic guardrail against invalid dependencies and structural regressions.

## References

- [Spring Modulith Reference — Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
