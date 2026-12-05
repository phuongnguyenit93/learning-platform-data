# Trade-offs Between Modularization, Rate of Change, and Complexity

Modularization helps a Spring Boot application evolve long-term by dividing the system into parts with clear responsibilities and boundaries. However, every boundary carries a cost: the team must design APIs, manage dependencies, coordinate when contracts change, and verify the architecture. Therefore, adding more modules does not automatically make an application easier to maintain or help the team move faster.

Within the scope of **SPRING_MODULITH_MODULE_MODEL**, we use Spring Modulith's module model to identify business boundaries, public APIs, and dependencies between packages in a Spring Boot application. Tools such as `ApplicationModules`, `Named Interface`, dependency rules, and architectural verification help turn those boundaries into checkable conventions. The goal is to choose a level of modularization that lowers overall cost of change, rather than merely making the directory structure look tidy.

## 1. Three Factors Always Interact with One Another

### Modularization Creates Boundaries and Additional Responsibility

A good module groups parts that jointly serve a business capability while limiting how much other modules know about internal implementation details. For example, the `orders` module owns rules for creating and managing orders; the `inventory` module owns rules for reserving and releasing stock.

A boundary is helpful when it clarifies:

- Which business area is responsible for a rule or piece of data.
- Which types and operations other modules are permitted to use.
- Which dependencies are valid and how dependency direction is organized.
- Which changes can be made inside one module without forcing other modules to change alongside it.

In return, the team must maintain public contracts, handle contract changes deliberately, write boundary tests, and address cases where a business flow spans multiple modules. If a boundary does not reflect an actual responsibility, that cost becomes unnecessary ceremony.

### Rate of Change Depends on Blast Radius

Speed is not merely the number of lines of code edited in a single task. A fast change in one package that forces many other packages to update can slow the entire team down. Conversely, a module with a stable API lets the team modify internal implementations with minimal impact on the rest of the application.

Modularization usually improves speed when:

- Most changes related to a business capability fit inside a single module.
- The public API changes less often than the internal implementation.
- The team can test modules separately and detect dependency violations early.
- Different teams or owners can work in parallel without constantly editing the same code area.

It can slow things down when a change frequently has to cross too many APIs, when public contracts change constantly, or when a business workflow is sliced across modules lacking clear boundaries.

### Complexity Does Not Disappear; It Moves

Calling another service directly is usually easy to read and trace through an execution flow. Yet calling directly into another module's repository or internal classes couples the source code to that module's implementation details.

Business events can reduce direct coupling: a module publishes an event without needing to know every recipient. However, when processed asynchronously, the system must additionally account for execution timing, transactions, retries, idempotency, observability, and eventual consistency during intermediate states. Events are not cheaper than direct calls; they suit a different kind of dependency.

## 2. Choosing the Right Module Size

Both extremes have problems:

| Approach | Common Benefits | Costs and Risks |
|---|---|---|
| Few modules, each large | Fewer contracts to manage, simple call flows, easy to make changes across a broad area | Responsibilities easily bloat, internal coupling is hard to spot, unrelated changes all hit the same module |
| Many small modules | Scope of responsibility can be clear, easy to isolate certain rules and tests | Many APIs and dependencies to manage, long call chains, even simple changes may require editing multiple modules |

There is no fixed number of classes or packages that defines a properly sized module. Group parts with **high business cohesion** and limit dependencies between groups. Parts that frequently change together, jointly enforce a set of rules, and share responsibility for a set of data usually have good reason to live close together.

A module may be too large if several loosely related business capabilities all depend on it, independent changes constantly cause conflicts, or a team cannot understand and test the part it owns without booting nearly the entire system. A module may be too small if almost every change requires modifying both it and a neighboring module simultaneously, the API between them merely forwards data, or the modules lack independent business responsibility.

Only split a module when there is a concrete operational or business reason, such as distinct responsibilities and ownership, different change lifecycles, rules requiring separate protection, or a stable contract that can be defined. Do not split merely because a package has many classes.

## 3. Package Boundaries in Spring Modulith

Spring Modulith models application modules based on the application's package structure. Under the default convention, direct subpackages of the application's root package are identified as modules. A module's root package is the baseline API surface; subpackages are normally treated as internal implementation unless explicitly exposed via a named interface.

For example, a sales application can be organized as follows:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── package-info.java
│   ├── OrderManagement.java
│   └── internal
│       ├── OrderRepository.java
│       └── OrderPolicy.java
└── inventory
    ├── package-info.java
    ├── api
    │   ├── package-info.java
    │   └── InventoryOperations.java
    └── internal
        └── InventoryRepository.java
```

`orders` and `inventory` are two modules at the same level. The `OrderManagement` class can serve as `orders`'s public entry point; repositories and policies inside the `internal` package are details other modules should not use directly. The `inventory` module deliberately exposes the `InventoryOperations` contract via the `api` named interface.

Declare the named interface in `inventory/api/package-info.java`:

```java
@NamedInterface("api")
package com.acme.shop.inventory.api;

import org.springframework.modulith.NamedInterface;
```

The `orders` module can restrict dependencies to that named interface in `orders/package-info.java`:

```java
@ApplicationModule(allowedDependencies = "inventory::api")
package com.acme.shop.orders;

import org.springframework.modulith.ApplicationModule;
```

This declaration expresses an architectural decision: `orders` is allowed to use `inventory`'s `api` contract. It should not directly access `InventoryRepository` or other internal classes. Consequently, `inventory` can change how it stores or calculates stock without forcing `orders` to know about that implementation.

A named interface should only be created when a group of contracts needs separate exposure. If every small package becomes a named interface, the team ends up managing too many API surfaces and loses the point of encapsulation.

## 4. Choosing Direct Calls or Business Events

Suppose the order creation workflow needs to interact with inventory. There are two common communication styles, with different characteristics.

**Direct calls through a public API** fit when the caller needs an immediate result to decide the next step. For example, `orders` calls `InventoryOperations.reserve(...)` to know whether the stock reservation request is accepted. The execution flow is easy to trace and can sit within the same transactional boundary if the application design permits. In return, `orders` has a direct dependency on `inventory`'s contract and must handle cases where that module rejects or throws an error.

**Business events** fit when the publisher does not need to know every recipient or when work can happen afterward. For example, after an order is confirmed, the application can publish `OrderConfirmed` for notification or analytics modules to handle. The `orders` module does not need to call each of those modules. If recipients run asynchronously, error handling, retries, duplicate prevention, and tracking incomplete events must be explicitly designed.

Do not turn a decision requiring an immediate result into an asynchronous event just to reduce dependency arrows. For instance, if confirming an order strictly requires knowing whether stock has been reserved, the workflow must have an appropriate orchestration and consistency mechanism. Simply publishing an event does not solve that requirement.

## 5. Verifying Boundaries Instead of Relying Only on Convention

Boundaries only have value when maintained in code. Spring Modulith provides `ApplicationModules` to discover the module model and check architectural rules. You can add a check to the application's test suite:

```java
import org.springframework.modulith.core.ApplicationModules;
import org.junit.jupiter.api.Test;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check helps catch issues such as dependency cycles between modules or accesses crossing API boundaries permitted by the model. It turns architectural rules into something runnable repeatedly during development and integration.

Structural verification does not replace business testing. A module can strictly follow package rules and still have an awkward API, a flawed coordination workflow, or unclear data ownership. Therefore, combine architectural verification with module behavior tests and integration tests for business flows spanning multiple modules.

## 6. Decision-Making Process When Designing or Refactoring

When considering splitting, merging, or changing boundaries, follow these steps:

1. **Start from business capabilities.** Identify which part is responsible for a given set of rules, data, and business decisions. Avoid splitting by technical layers like `controller`, `service`, and `repository` if that scatters a single capability across the application.
2. **Inspect real changes.** Observe which parts are commonly modified together, where conflicts arise, and which changes regularly force multiple teams to coordinate. These are signals to re-evaluate boundaries.
3. **Define the minimal contract.** Choose the operations and data types other modules genuinely need. Keep repositories, internal entities, and implementation rules inside when they are not part of the contract.
4. **Choose communication mechanisms based on business requirements.** Use API calls when a direct result is needed; use events when announcing an occurrence and letting recipients process independently. Evaluate transactions and data consistency before choosing asynchronous processing.
5. **Encode rules and test.** Use `ApplicationModules` to verify the model, declare `allowedDependencies` or `Named Interface` when API restrictions are needed, and test critical behaviors in each module.
6. **Re-evaluate after major changes.** If a contract continuously changes alongside its consumer, the two parts may have been split prematurely. If a module accumulates multiple responsibilities and multiple teams have to edit the same area, it may need splitting by business capability.

Useful signals to track include the number of modules touched by a business change, how often public contracts must be modified, the number of circular dependencies, instances of internal package access, and the time required to test a module. Do not optimize a single metric in isolation: reducing dependency counts while making business workflows harder to understand is not an improvement.

## 7. Misconceptions to Avoid

- **“The more modules, the better.”** Module count does not measure boundary quality. Small modules that always change together may only increase coordination overhead.
- **“Within the same application, any package can be used.”** Running in the same process does not mean internal details should become APIs. Direct dependencies on internal packages reduce the ability to change independently.
- **“Using events automatically reduces complexity.”** Events reduce direct coupling between publishers and recipients, yet can add complexity around transactions, execution timing, retries, and consistency.
- **“Architectural checks are enough.”** `ApplicationModules.verify()` helps protect dependency structure; it does not prove that the domain model or APIs are designed well.
- **“Splitting modules is preparation for moving to microservices.”** A modular monolith can be a long-term target architecture. Only consider splitting processes when needs for independent deployment, scaling, reliability, or ownership are clear enough to offset distributed operational costs.

## Conclusion

The right level of modularization is one that gives everyday business changes a clear scope, reasonably stable contracts, and verifiable dependencies while keeping the overall execution flow understandable to the team. Spring Modulith supports enforcing those decisions right inside a Spring Boot application. Start from business responsibilities and real change patterns, then use `ApplicationModules`, `Named Interface`, and dependency rules to protect useful boundaries. When the cost of maintaining a boundary outweighs the benefit it brings, consider simplifying or merging it back.
