# Evaluating Graphs with Cycles or Unnecessary Dependencies

The module graph helps the team see how application modules depend on one another. During a design review, the goal is not merely to count arrows, but to determine which relationships serve a real business need, which create dependency cycles, and which dependency permissions have been declared but are no longer needed.

Spring Modulith builds the graph from packages, types, and module metadata. Each edge should be read alongside its dependency type and the source/target types that create it. A graph with cycles usually reflects intertwined responsibilities or two modules calling each other directly. Meanwhile, an unused `allowedDependencies` entry is redundant access permission; it does not create an edge in the graph by itself, but it widens the scope of dependencies a module could introduce in the future.

## 1. Goals of the Design Review Session

In this review, the team will examine a modular monolith with `orders`, `payments`, `catalog`, `pricing`, and `checkout` modules. After reading the graph, the team needs to:

- Identify module cycles and the edges forming those cycles.
- Distinguish synchronous dependencies from event listener relationships.
- Trace each edge back to the types and source code creating the dependency.
- Distinguish actual dependencies from `allowedDependencies` entries that only grant permission.
- Identify which direct dependencies must be kept even when a transitive path exists.
- Propose refactorings to place orchestration in the right location and reduce coupling.
- Verify the graph after changes using `ApplicationModules.verify()`.

The review output should be a concrete decision for each edge: keep, reverse direction, change contract, move responsibility, or remove an unused dependency permission.

## 2. Conventions for Reading the Module Graph

In a module dependency graph, arrows point from the source module to the target module that the source depends on. For example:

```text
orders ─────> catalog
```

means code in `orders` references a type belonging to the API exposed by `catalog`. The arrow does not represent the order of method calls within a request, nor does it necessarily indicate the direction in which business data flows.

Common dependency types:

| Type | Meaning During Review |
|---|---|
| `USES_COMPONENT` | Source module uses a component of the target module; typically a dependency requiring the target module at bootstrap |
| `EVENT_LISTENER` | Source module listens to an event exposed by the target module; static dependency direction goes from the listener to the module owning the event contract |
| `ENTITY` | Source module references an entity belonging to the target module |
| `DEFAULT` | Dependency detected but not classified into a more specialized category |

Do not just read the module names at both ends. The same pair of modules can have multiple dependency records with different types. Read `DependencyType`, source type, and target type to know exactly which code creates that edge.

## 3. Scenario Under Review

Suppose the sales application has the following production graph:

```mermaid
flowchart LR
    orders -->|USES_COMPONENT| payments
    payments -->|USES_COMPONENT| orders
    orders -->|USES_COMPONENT| catalog
    catalog -->|USES_COMPONENT| pricing
    checkout -->|USES_COMPONENT| orders
    checkout -->|USES_COMPONENT| payments
```

This is a simplified graph focusing on the relationships under review. There is a direct cycle between `orders` and `payments`:

```text
orders ─────> payments
   ▲             │
   └─────────────┘
```

Suppose the source code currently has these responsibilities:

| Module | Current Responsibility |
|---|---|
| `orders` | Creates orders; calls `PaymentAuthorization` to request payment; provides `OrderLookup` for other modules |
| `payments` | Performs authorization; calls `OrderLookup` to read order status before processing |
| `catalog` | Provides `ProductCatalog` to the ordering module |
| `pricing` | Provides pricing rules to `catalog` |
| `checkout` | Orchestrates the checkout use case by calling `orders` and `payments` |

Both edges `orders -> payments` and `payments -> orders` are `USES_COMPONENT`. Each module requires a component from the other to fulfill its responsibility. This is a true cycle in the dependency model, not merely two opposite event flows.

In addition, suppose `orders`'s package metadata declares:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {
                "catalog :: catalog-api",
                "payments :: payment-api",
                "pricing",
                "customers"
        }
)
package com.acme.shop.orders;
```

In the current code, `orders` only uses `catalog.api` and `payments.api`. No types from `pricing` or `customers` are referenced directly. The last two entries are leftover dependency permissions from an older design. They do not create edges in the graph without a source-level dependency, yet they keep the allowlist broader than necessary.

## 4. Verify the Graph Before Proposing Changes

First, build the module model from the right application class:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

To inspect the modules Spring Modulith detects:

```java
modules.forEach(System.out::println);
```

This list confirms module names and base packages before reading the graph. If a module is missing or misidentified, fix discovery before drawing conclusions about dependencies.

After confirming the module model, run verification:

```java
modules.verify();
```

If there is a cycle, `verify()` reports `Violations`. Read the entire message to find the involved modules and dependencies. Do not stop at the first line because a single change can uncover multiple violations at once.

## 5. Trace Each Edge Back to Source Code

When reviewing an edge, you need to know which types create the dependency. You can query direct dependencies of a module:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule orders = modules.getModuleByName("orders")
        .orElseThrow();

orders.getDirectDependencies(modules).forEach(dependency ->
        System.out.printf(
                "%s -> %s | %s | %s -> %s%n",
                orders.getDisplayName(),
                dependency.getTargetModule().getDisplayName(),
                dependency.getDependencyType(),
                dependency.getSourceType().getName(),
                dependency.getTargetType().getName()));
```

Key information:

- `getTargetModule()` indicates the target module.
- `getDependencyType()` indicates the dependency type.
- `getSourceType()` indicates the type in the source module creating the relationship.
- `getTargetType()` indicates the type referenced in the target module.

For example, the `orders -> payments` edge may be created by `OrderApplicationService` referencing `PaymentAuthorization`. The reverse edge `payments -> orders` may be created by `PaymentService` referencing `OrderLookup`. Knowing both types lets reviewers open the exact classes and determine whether both calls are truly necessary or whether a responsibility is placed in the wrong module.

Prefer `getDirectDependencies(...)` when analyzing a specific edge. Transitive dependencies help understand blast radius, but they do not show which types the source module directly references.

## 6. Distinguish Real Cycles from Event Listener Dependencies

A common review mistake is seeing two modules exchange events and immediately concluding they have a cycle like two modules calling each other's components. Read the dependency type first.

For example, `payments` listens to `OrderPlaced` exposed by `orders`:

```text
Dependency graph: payments ──EVENT_LISTENER──> orders

Runtime event flow: orders ──publish OrderPlaced──> payments listener
```

The static dependency arrow points from the listener to the module owning the event contract. The runtime event flow goes from the publisher to the listener. The two directions have different meanings.

During review, separate the questions:

1. Is the edge `EVENT_LISTENER` or `USES_COMPONENT`?
2. Does the listener module also call services or components of the publisher?
3. Is there a reverse synchronous dependency creating a cycle in bootstrap dependencies?
4. Is the event contract in the publisher module's exposed API?

Do not lump every edge into a single generic relationship. Use the dependency type reported by Spring Modulith to diagnose the exact issue. If a cycle is caused by two `USES_COMPONENT` edges as in the `orders` and `payments` scenario, renaming methods or changing event listeners will not remove the cycle by itself; actual dependencies must change.

## 7. Evaluate Each Edge in the Cycle

For `orders -> payments`, reviewers should ask:

- Does `orders` need the authorization result immediately to decide the use case?
- Can checkout orchestration be moved to the `checkout` module?
- Is `PaymentAuthorization` a stable public contract of `payments`?
- Is `orders` referencing an API, or using internal implementation/payment entities?

For `payments -> orders`, ask:

- Why does `payments` need to call `OrderLookup`?
- Does `payments` really need the full order aggregate, or just a snapshot containing `orderId`, amount, and currency?
- Can that data be passed via command/API from the orchestrating module?
- Is `payments` taking on part of `orders`'s responsibility?

The goal is to put each decision back with the right owner. `orders` owns order state and rules; `payments` owns authorization and payment state; `checkout` can orchestrate cross-module use cases.

## 8. Refactor the Cycle Using an Orchestration Module

In this scenario, `checkout` is already the place orchestrating the use case. Both cross-calls from `orders` and `payments` can be moved up to `checkout`:

**Before refactoring:**

```mermaid
flowchart LR
    orders --> payments
    payments --> orders
    checkout --> orders
    checkout --> payments
```

**After refactoring:**

```mermaid
flowchart TD
    checkout --> orders
    checkout --> payments
    orders --> catalog
    catalog --> pricing
```

`checkout` calls the public APIs of `orders` and `payments`. The `orders` module no longer calls `PaymentAuthorization`; the `payments` module no longer calls `OrderLookup`. Instead, the orchestrator fetches order data from `orders`'s API, passes the required information to `payments`'s API, and coordinates the outcome according to the use case.

Example facades for the two modules:

```java
// orders.api
public interface OrderCommands {

    OrderCheckoutData prepareForCheckout(UUID orderId);

    void markPaymentAuthorized(UUID orderId, String authorizationId);
}
```

```java
// payments.api
public interface PaymentAuthorization {

    AuthorizationResult authorize(
            UUID orderId,
            BigDecimal amount,
            Currency currency);
}
```

The orchestrator depends on both contracts:

```java
@Service
class CheckoutService {

    private final OrderCommands orders;
    private final PaymentAuthorization payments;

    CheckoutService(
            OrderCommands orders,
            PaymentAuthorization payments) {
        this.orders = orders;
        this.payments = payments;
    }

    void checkout(UUID orderId) {
        OrderCheckoutData data = orders.prepareForCheckout(orderId);

        AuthorizationResult result = payments.authorize(
                orderId, data.amount(), data.currency());

        if (result.authorized()) {
            orders.markPaymentAuthorized(orderId, result.authorizationId());
        }
    }
}
```

This is an illustrative example of dependency direction and orchestration responsibility. In a real application, you must define transaction boundaries, idempotency, timeouts, retries, and checkout state when payment fails. Never assume a single database transaction can safely span every module and external payment system.

After refactoring, the graph only has edges going from the orchestrator to capability modules. Business modules do not call back up to the orchestrator or directly call each other to complete the same workflow.

## 9. When Should You Use Events Instead of Synchronous Orchestration?

Not every process needs an orchestrator calling synchronous APIs. If another module only needs to react after a business action has occurred, application events can express the relationship more appropriately.

For example, `orders` publishes `OrderPlaced` and `inventory` listens to reserve stock:

```java
// orders public event contract
public record OrderPlaced(
        UUID orderId,
        List<OrderLineData> lines) {
}
```

```java
// inventory listener
@ApplicationModuleListener
void on(OrderPlaced event) {
    inventory.reserve(event.orderId(), event.lines());
}
```

In this case, the publisher does not need to know specific listeners. Events fit when listeners react to a fact that has already happened and the publisher does not need a processing result immediately within the same call.

If the process needs the authorization result to decide the next step before returning to the user, a synchronous API or orchestrator may be more suitable. If the process can continue asynchronously, model waiting states, retries, and duplicate handling.

Events do not automatically eliminate all dependencies. Listeners still depend on the event contract exposed by the publisher. When two modules publish events back and forth, inspect the entire graph and the bootstrap semantics of the dependency types, rather than assuming events always remove architectural relationships.

## 10. Evaluate Redundant Dependencies and Overly Broad Allowlists

Returning to `orders`'s metadata:

```java
@ApplicationModule(
        allowedDependencies = {
                "catalog :: catalog-api",
                "payments :: payment-api",
                "pricing",
                "customers"
        }
)
package com.acme.shop.orders;
```

If code only references `catalog.api` and `payments.api`, the two entries `pricing` and `customers` do not represent current source-level dependencies. They are granted permissions that are unused.

You can narrow the allowlist:

```java
@ApplicationModule(
        allowedDependencies = {
                "catalog :: catalog-api",
                "payments :: payment-api"
        }
)
package com.acme.shop.orders;
```

Benefits of removing old entries:

- Reduces the modules `orders` can accidentally depend on in future changes.
- Clarifies the architectural contracts the module actually needs.
- Helps reviewers notice new dependencies when a module starts using another API.
- Reduces drift between dependency policy and actual source code.

`allowedDependencies` is an allowlist, not a command that creates dependencies. Adding `"pricing"` to the allowlist does not automatically create an `orders -> pricing` edge. Conversely, removing an entry from the allowlist while source code still references `pricing` causes verification to report an unpermitted dependency.

## 11. Do Not Confuse Transitive Dependencies with Redundant Dependencies

Suppose the graph has:

```text
orders ─────> catalog ─────> pricing
```

This does not mean `orders` is free to import types from `pricing`. If `OrderApplicationService` directly references `PricingPolicy` belonging to `pricing`, `orders` has a direct dependency on `pricing` and needs a permitted contract. Do not rely on the fact that `catalog` already depends on `pricing` to hide coupling.

Distinguish three cases:

| Case | Evaluation |
|---|---|
| `orders` directly imports types from `pricing` | Direct dependency; must be reviewed and permitted through an appropriate API |
| `orders` only calls `catalog` and `catalog` calls `pricing` | `orders -> pricing` is transitive; no need to add directly if source does not reference `pricing` |
| `orders` has `allowedDependencies` for `pricing` but uses no types from it | Redundant dependency permission; consider removing the entry |

A direct edge does not become redundant just because another path exists in the graph. If source code directly uses the target module's API, that edge reflects real coupling and must be reviewed as an independent contract.

## 12. Inspect Multiple Dependency Records Between the Same Module Pair

A module may reference multiple types from a target module. For example, `orders` uses `ProductCatalog`, `ProductView`, and an event type from `catalog`. When viewing an overview graph, relationships may be collapsed into a single line between two modules; detailed dependency records reveal each source/target type and relationship type.

During review, group dependency records by module pair and ask:

- Are any types only used because an old API has not been removed yet?
- Are multiple internal types referenced instead of a stable facade?
- Do these types serve the same use case and belong together in one named interface?
- Are there `ENTITY` dependencies indicating the consuming module knows too much about the owner's persistence model?

Do not delete a type just because the graph has many records. Check each caller and replace with the smallest contract that meets real needs.

## 13. Systematic Graph Review Process

Conduct the review in sequence:

1. **Confirm the module model:** verify modules are detected accurately and no root packages are missing.
2. **Run verification:** record cycles, unpermitted dependencies, and internal accesses.
3. **Mark cycles:** trace paths returning to the source module; note each edge and dependency type.
4. **Trace source/target:** use direct dependency records to identify the classes creating the edge.
5. **Classify the reason:** synchronous use case, event listener, entity reference, shared contract, or legacy dependency.
6. **Evaluate permissions:** compare actual source dependencies against the source module's `allowedDependencies`.
7. **Choose refactoring:** move orchestration, narrow APIs, use events where appropriate, or remove unneeded dependencies.
8. **Update metadata:** adjust the allowlist to match actually used contracts.
9. **Regenerate the graph:** compare before and after, confirming cycles are gone and needed edges remain.
10. **Run relevant tests:** architecture tests, module integration tests, and business tests for changed use cases.

## 14. Decision Table for Each Dependency

| Review Question | If Yes | Action to Take |
|---|---|---|
| Does the source module directly reference the target module's API? | Real dependency exists | Keep the edge and verify API/allowlist accuracy |
| Dependency exists only in the allowlist, with no source references? | Unused dependency permission | Remove entry unless an approved plan exists |
| Do two modules call each other's components? | May form a cycle | Move orchestration up to a coordinator module or adjust ownership |
| Does the module only need to react after an event? | No synchronous result needed from publisher | Consider application events and idempotent handlers |
| Does the consumer access internal entities/repositories? | Coupling exceeds contract | Expose appropriate facade/DTO and keep persistence internal |
| Does a direct edge overlap with a transitive path? | Not enough to conclude redundancy | Check source code; if direct type references exist, the direct edge is still required |
| Do multiple types create dependencies between the same two modules? | API may be too broad or cover multiple independent use cases | Review each type, group contracts when semantics align |

## 15. Pre-Approval Design Checklist

- [ ] Module graph is generated from the right root package and strategy.
- [ ] Arrow direction is understood as dependency from source to target.
- [ ] Every cycle has been identified with a concrete list of edges.
- [ ] `USES_COMPONENT`, `EVENT_LISTENER`, `ENTITY`, and `DEFAULT` are distinguished.
- [ ] Every significant dependency has been traced to source type and target type.
- [ ] No two capability modules call each other's components without clear architectural justification.
- [ ] Cross-module orchestration is placed in an appropriate process owner.
- [ ] Events are only used when asynchronous semantics fit the use case.
- [ ] `allowedDependencies` contains only necessary and approved permissions.
- [ ] Direct dependencies are not removed solely because another transitive path exists.
- [ ] Modules do not reference repositories, entities, or internal implementations of other modules.
- [ ] `ApplicationModules.verify()` passes after refactoring.
- [ ] Post-change graph accurately reflects new contracts and responsibilities.
- [ ] Business tests confirm workflow behavior has not changed unexpectedly.

A good module graph does not necessarily have the fewest edges. It must accurately represent the contracts modules actually use, avoid cycles that blur ownership, and avoid granting outdated dependency permissions. A design review is high quality when every edge can be explained by a business need and has an owner accountable for that contract.

## References

- [Spring Modulith – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith – Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [DependencyType API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
