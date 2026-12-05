# Long Cycles Across Three or More Modules

In a modular monolith, every application module should depend along intentional directions. A dependency cycle occurs when you can follow dependencies from a module, through one or more other modules, and return to the starting module. A cycle can consist of just two modules, or it can span three, four, or more modules before closing the loop.

Long cycles are often hard to spot when reading each module individually. `order` might only know `inventory`, `inventory` might only know `catalog`, `catalog` might only know `pricing`, and `pricing` might reference back to `order`. Each individual relationship seems reasonable, yet the whole graph forms a loop. When that happens, the modules are no longer independent along the designed dependency direction.

In `SPRING_MODULITH_MODULE_MODEL`, understanding long cycles helps identify indirect coupling, pinpoint the edge to remove, and keep the module graph acyclic. This lesson focuses on cycles spanning at least three modules, how Spring Modulith detects them, and how to refactor to break the loop.

## 1. What Is a Dependency Cycle?

Dependencies between application modules are represented as a directed graph. If code in module `A` references a type belonging to module `B`, we represent this as the edge `A → B`: `A` uses `B`.

A cycle exists when you start at a module, follow the direction of edges, and return to that module. For example:

```mermaid
flowchart LR
    A["module A"] --> B["module B"]
    B --> C["module C"]
    C --> A
```

The path `A → B → C → A` is a cycle consisting of three modules. A cycle does not require every module to depend directly on all other modules; it only requires a directed path that returns to the starting point.

A chain like `A → B → C` is not a cycle if there is no edge or path from `C` back to `A`. That chain is simply a one-way dependency path.

## 2. A Long Cycle Across Four Modules

Consider an example in a sales system:

- `order` needs to check inventory before creating an order.
- `inventory` needs product information from `catalog`.
- `catalog` needs pricing policy from `pricing`.
- `pricing` in turn queries order context back from `order`.

Dependency graph:

```mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Inventory --> Catalog["catalog"]
    Catalog --> Pricing["pricing"]
    Pricing --> Order
```

The cycle is:

```text
order → inventory → catalog → pricing → order
```

This cycle spans four different modules. No pair of modules necessarily has a direct bidirectional reference; the loop only emerges when the relationships are combined.

### Example References Creating Each Edge

The `order` module uses the inventory API:

```java
package com.example.shop.order.internal;

import com.example.shop.inventory.InventoryAvailability;

class PlaceOrderService {

    private final InventoryAvailability inventory;

    PlaceOrderService(InventoryAvailability inventory) {
        this.inventory = inventory;
    }
}
```

The `inventory` module uses the product catalog API:

```java
package com.example.shop.inventory.internal;

import com.example.shop.catalog.ProductCatalog;

class InventoryPolicy {

    private final ProductCatalog catalog;

    InventoryPolicy(ProductCatalog catalog) {
        this.catalog = catalog;
    }
}
```

The `catalog` module uses the pricing policy:

```java
package com.example.shop.catalog.internal;

import com.example.shop.pricing.PricePolicy;

class ProductCatalogService {

    private final PricePolicy pricePolicy;

    ProductCatalogService(PricePolicy pricePolicy) {
        this.pricePolicy = pricePolicy;
    }
}
```

The `pricing` module references back to the order context contract:

```java
package com.example.shop.pricing.internal;

import com.example.shop.order.OrderContextProvider;

class DefaultPricePolicy implements PricePolicy {

    private final OrderContextProvider orderContextProvider;

    DefaultPricePolicy(OrderContextProvider orderContextProvider) {
        this.orderContextProvider = orderContextProvider;
    }
}
```

These snippets illustrate the type references that create edges between modules. When analyzing a real codebase, trace the imported types and the packages that own them to identify the exact edges.

## 3. Why Are Long Cycles Hard to Detect?

With a two-module cycle, the reverse dependency relationship is usually easy to see when inspecting two packages. With a long cycle, each module may only know the next module:

```mermaid
flowchart TD
    A["order"] --> B["inventory"]
    B --> C["catalog"]
    C --> D["pricing"]
    D --> A
```

A developer working on `order` might only see the dependency on `inventory`. A developer working on `inventory` might only see the dependency on `catalog`. Without looking at the entire graph, the final edge `pricing → order` can be overlooked.

Long cycles often emerge when:

- A module calls back to the module that initiated the business flow.
- A module uses a data type or service from another module merely to fetch extra context.
- Modules share business responsibilities without clearly establishing which module owns the shared concept.
- An orchestrating service is placed inside a module that does not own that workflow.
- Changes across multiple refactorings introduce new dependencies without evaluating the entire graph.

## 4. Module Cycles Differ from Spring Bean Cycles

Do not confuse a dependency cycle at the application module level with a circular bean dependency at the Spring container level.

| Aspect | Application module cycle | Circular bean dependency |
|---|---|---|
| Subject | Modules / packages | Spring beans |
| Relationship | Module A references a type owned by B | Bean A needs bean B and vice versa |
| Scope | Application-wide architecture graph | Object graph created and wired by Spring |
| Example | `order → inventory → catalog → order` | `OrderService ↔ InventoryService` |
| Detection mechanism | `ApplicationModules.verify()` | Spring ApplicationContext startup and bean creation |

A module cycle can exist even if no beans are created or injected in a cycle. For example, a DTO type in `pricing` referencing a type owned by `order` is already enough to create an architectural edge, even when no two Spring services inject each other.

Conversely, a circular bean dependency can happen within a single module without creating a cycle between application modules. Therefore, both levels should be checked when issues arise.

## 5. Impact of Cycles Across Multiple Modules

Cycles weaken module independence and make changes harder to predict.

**Hard to change independently.** Changing a contract in one module can force other modules in the loop to change as well. A module can no longer be easily refactored without examining the remaining modules.

**Business responsibilities become intertwined.** If `pricing` needs to query `order` to determine prices while `order` depends on capabilities along the `inventory`, `catalog`, `pricing` chain, ownership boundaries for pricing decisions and order context may be unclear.

**Hard to test in isolation.** Modules in the loop tend to require more collaborators or test fixtures. Unit tests may have to set up a large portion of the graph to simulate behavior that looks local.

**Hard to extract modules or deploy independently in the future.** A cycle indicates that modules depend on each other in multiple directions. Extracting a module out of the application will require resolving those cyclic contracts.

**Increased risk of cascading changes.** A small change on the final edge can affect the compilation or architectural rules of the module at the start of the chain.

## 6. How Does Spring Modulith Detect Cycles?

Spring Modulith builds the application module model from package structure and references between Java types. The `ApplicationModules.verify()` method checks architectural rules, including verifying that modules do not form dependency cycles.

Example architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesAcyclicModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

If the model contains a cycle, verification reports an architectural violation. The error output can indicate the modules or dependencies involved so the team can trace the closed path. Exact formatting depends on the Spring Modulith version and the kind of violation detected.

It is important to run the check across all application modules. Checking `order` or `inventory` alone is not enough to catch a loop closed across multiple modules.

## 7. How to Trace a Long Cycle

When `verify()` reports a dependency cycle, analyze the path systematically instead of randomly changing imports.

1. **Record the modules in the message.** Identify the starting module, intermediate modules, and the module returning to the start.
2. **Draw the directed graph.** For each edge `A → B`, note the exact type or contract in `B` that `A` is using.
3. **Distinguish direct edges from transitive paths.** A module may only depend directly on the next module and still participate in a long cycle.
4. **Identify the least sensible reverse edge.** Ask which module knows too much about another module's responsibilities.
5. **Identify the contract owner.** Does the referenced data type or capability belong to the right business module?
6. **Choose how to invert or remove the edge.** Move the contract, pass data via API, split responsibilities, or use events where appropriate.
7. **Re-run application-wide verification.** Confirm the cycle is gone and no new cycle was introduced.

For example, with the loop `order → inventory → catalog → pricing → order`, examine whether `pricing` really needs to query `OrderContextProvider`. Perhaps `order` should supply the context data via a request to `pricing`'s API, rather than `pricing` calling back to `order`.

## 8. Breaking a Cycle: Invert the Dependency via API

A common approach is for the module initiating the workflow to pass the needed data to the capability-providing module, instead of letting the provider query back.

Before refactoring:

```text
order → inventory → catalog → pricing → order
```

Suppose `pricing` needs `OrderContextProvider` only to know the customer, order type, and effective pricing timestamp. Instead of querying back, define a request belonging to `pricing`'s API:

```java
package com.example.shop.pricing;

public record PricingRequest(
        String customerId,
        String orderType,
        java.time.Instant requestedAt) {
}

public interface PriceCalculator {

    Money calculate(PricingRequest request);
}
```

The `order` module builds the request from the data it owns and calls the `PriceCalculator` API:

```java
package com.example.shop.order.internal;

import com.example.shop.pricing.PriceCalculator;
import com.example.shop.pricing.PricingRequest;

class PlaceOrderService {

    private final PriceCalculator priceCalculator;

    PlaceOrderService(PriceCalculator priceCalculator) {
        this.priceCalculator = priceCalculator;
    }

    Money calculateOrderPrice(Order order) {
        var request = new PricingRequest(
                order.customerId(),
                order.type(),
                order.createdAt());

        return priceCalculator.calculate(request);
    }
}
```

`pricing` only processes input data according to its own contract; it no longer needs to import types from `order`. The `pricing → order` edge is eliminated. In this example, `order` may gain a direct dependency on `pricing`; what matters is that the graph no longer has a path returning from `pricing` to `order`.

This is a form of dependency inversion: the module owning the business flow gathers the context and passes data to the module providing the capability.

## 9. Breaking a Cycle: Move the Contract to the Right Owning Module

Sometimes two modules need the same concept, yet that concept does not belong exclusively to any single module in the loop. You can place the contract in a module with clear ownership and have the parties depend one-way on that module.

For example, if `order`, `catalog`, and `pricing` all need a `CustomerSegment` concept, determine which module truly owns customer segmentation. If it is an independent responsibility, you can create a `customer-segmentation` module:

```mermaid
flowchart TD
    Order["order"] --> Segment["customer-segmentation"]
    Catalog["catalog"] --> Segment
    Pricing["pricing"] --> Segment
```

The graph turns into edges pointing toward the contract-owning module. The `customer-segmentation` module should not depend back on its consumers.

Do not create a `common` package or `shared` module just to pass types through without a business owner. A shared module lacking clear responsibility easily becomes a dumping ground and creates new coupling.

## 10. Breaking a Cycle: Use Events in the Right Direction

When a module needs to announce that a business event has occurred, it can publish an event and let another module listen. The event-publishing module does not need to call the listener directly.

For example, `pricing` publishes an event when a price policy is recalculated:

```java
package com.example.shop.pricing;

public record PricePolicyRecalculated(
        String policyId,
        java.time.Instant occurredAt) {
}
```

The `pricing` module publishes the event using Spring's event publication mechanism; the `order` module can listen and update a projection or trigger the next action:

```java
package com.example.shop.order.internal;

import com.example.shop.pricing.PricePolicyRecalculated;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PricePolicyListener {

    @ApplicationModuleListener
    void on(PricePolicyRecalculated event) {
        // Update data supporting orders.
    }
}
```

In this direction, `pricing` owns the event type and publishes the event; `order` depends on `pricing`'s event contract. The publisher does not need to reference the listener back. That can remove a reverse edge if that edge previously existed only so the publishing module could call the receiving module directly.

Events do not automatically break every cycle. The listener still needs to reference the event type, so the listener module has a dependency on the event-owning module. If the event type is placed in the module creating the reverse edge, the cycle may remain. Place the event in the module that owns the event and re-check the graph after switching communication.

## 11. Changes That Do Not Break a Cycle on Their Own

Some configurations change how APIs are exposed or how dependencies are checked, but do not eliminate edges in the graph:

| Change | Why does it not break the cycle? |
|---|---|
| Marking a module `OPEN` | Broadens accessible packages; references between modules still exist. |
| Adding `@NamedInterface` | Exposes a subpackage; does not remove references from the source module to the target module. |
| Loosening `allowedDependencies` | Permits a dependency; does not change direction or remove the edge. |
| Moving the implementation to an `internal` package | Changing package location does not remove the reference if another module still imports that type. |
| Using `@Lazy` on beans | Delays bean initialization; does not change module dependencies in code. |
| Creating an interface but placing it in the reverse-depending module | The contract type still belongs to that module, so the architectural edge remains. |

To break a cycle, you must change contract ownership or communication direction so that at least one edge in the loop ceases to exist.

## 12. Re-verifying After Refactoring

After removing an edge, run verification across all modules:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesAcyclicModuleDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Then, verify runtime behavior as well:

- Run unit tests of the modified modules.
- Verify the Spring context can instantiate beans and inject dependencies.
- Test business flows spanning the involved modules.
- If switching to events, test event publication, listeners, and idempotent/safe replay handling according to the application's design.

A passing `verify()` indicates that the module model no longer violates the cycle rules checked by Spring Modulith. It does not replace business tests or Spring wiring tests.

## 13. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| A long cycle is just many chained dependencies | It is only a cycle when a directed path returns to the starting module. |
| A cycle requires a pair of mutually dependent modules | A loop can pass through three or more modules without any direct bidirectional pair. |
| A module cycle equals a circular bean dependency | One is the package/module graph; the other is the runtime Spring bean graph. |
| Checking each module individually is enough | Cycles only surface when examining paths across the entire module graph. |
| `OPEN` or `@NamedInterface` fixes a cycle | They change exposure scope, not remove dependency edges. |
| Using events guarantees the cycle is gone | Events only help if the event contract and dependency direction are placed properly; consumers still reference the event type. |
| A `shared` module is always a good way to break a loop | Only extract contracts when the new module has clear business responsibility and ownership. |
| A passing `verify()` means every runtime flow is correct | Unit tests, context tests, and business flow tests are still needed. |

## 14. Checklist for Resolving Multi-Module Cycles

- [ ] Run `ApplicationModules.of(...).verify()` across the whole application.
- [ ] Record the cycle and the order of modules in the loop.
- [ ] Identify the types or contracts creating each edge.
- [ ] Distinguish direct dependencies from transitive dependency paths.
- [ ] Identify the reverse edge that does not align with business ownership.
- [ ] Consider passing data through an API instead of querying back.
- [ ] Move shared contracts to the module that genuinely owns the concept.
- [ ] Use events when asynchronous communication fits and place the event contract in the right module.
- [ ] Do not use `OPEN`, `@NamedInterface`, `@Lazy`, or a broad allowlist to mask a cycle.
- [ ] Re-run `verify()` and Spring context tests.
- [ ] Test the business flows crossing the modified modules.

## 15. Conclusion

Long cycles across three or more modules occur when directed dependencies form a path returning to the starting module, such as `order → inventory → catalog → pricing → order`. Each individual edge may look reasonable, but together they create cyclic coupling that reduces the ability to change and test independently.

Spring Modulith helps detect cycles via `ApplicationModules.verify()`. To resolve them, trace each edge, identify misplaced contract ownership, and change the direction of communication: pass data through APIs, move contracts to their rightful owning module, or use events with the proper dependency direction. Exposure settings like `OPEN` or `@NamedInterface` do not remove edges on their own. After refactoring, re-run architectural verification and runtime tests to confirm the graph is acyclic.

## References

- [Spring Modulith — Fundamentals: Application Module Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — `ApplicationModules` API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
