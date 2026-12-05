# Splitting Modules When a Dependency Cycle Is Detected

The dependency graph between application modules must be directed and acyclic. When module A depends on B and B also depends on A, the two modules lose the ability to change and be tested independently. Spring Modulith detects this kind of dependency cycle when verifying the module model. A sustainable fix is to re-establish responsibilities and dependency directions within the business domain, then split or reorganize modules so each module has clear ownership.

Splitting modules does not mean dividing packages by class count or introducing an extra intermediate module merely to make verification pass. Before changing structure, understand why two parts of code need to call each other, which data belongs to whom, and which part actually orchestrates the workflow. This lesson shows how to read dependency cycles, pick split points, and verify the graph after refactoring.

## Objectives

After this lesson, you will be able to:

- Read a module dependency graph and identify a cycle such as `A → B → A`.
- Use Spring Modulith verification to detect cycles in the architecture.
- Distinguish dependency cycles caused by misplaced ownership, workflow orchestration, and poor module boundaries.
- Choose the right strategy among splitting a module, moving responsibilities, exposing an API, or using events.
- Keep newly created modules cohesive without introducing other cycles.
- Add architectural tests to prevent dependency cycles from returning.

## What Is a Module Dependency Graph?

Each application module is a node in the graph. A directed edge from module A to module B indicates that code in A depends on a type or API provided by B. In this lesson, the notation `A → B` means **A depends on B**.

A graph is acyclic if no directed path starts at a module and returns to that same module. For example:

```mermaid
flowchart LR
    Web[web] --> Orders[orders]
    Web --> Customers[customers]
    Orders --> Customers
```

The graph above is acyclic. `web` can call `orders` and `customers`; `orders` can use the API of `customers`. There is no directed path pointing back to `web` or `orders`.

Conversely, the following graph has a cycle:

```mermaid
flowchart LR
    Orders[orders] --> Inventory[inventory]
    Inventory --> Orders
```

`orders` invokes functionality in `inventory`, while `inventory` references a type or API from `orders`. The dependency cycle makes understanding, testing, and changing both modules harder because changes on one side can force changes on the other.

## Detecting Cycles with Spring Modulith

Spring Modulith builds the module model from the application's packages. Architectural verification is typically placed in a test that runs automatically in CI:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`verify()` checks the rules of the module model, including the requirement that the module dependency graph be acyclic. When a violation occurs, the message typically indicates the modules and dependencies involved. Use that information to trace back to the type creating the dependency edge; do not simply look at the two module names in the message and guess where to edit.

A dependency can arise for many reasons: importing a class, calling a service, referencing an interface, using an event type, or accessing another module's public API. What you need to find is the **actual architectural edge** created by references in source code. Renaming a class or adding an intermediate package does not make that edge disappear on its own.

Run verification against the application model and actual detection configuration of the project. If the test uses a different root package than the application or a different detection strategy from production, the result may not reflect the graph the team operates.

## Why Do Dependency Cycles Appear?

A cycle is usually a sign that responsibility boundaries or orchestration direction are unclear. Some common causes:

**Two modules co-own a piece of business logic.** For example, `orders` stores order state while `customers` contains logic that updates order state. Both modules need to access each other because responsibilities were split improperly.

**Modules directly call each other's implementations.** `orders` calls `InventoryRepository`, while `inventory` calls `OrderRepository`. The two modules know too much about each other's storage details instead of communicating through business contracts.

**Orchestration logic is scattered.** A workflow such as placing an order, reserving stock, and confirming payment is implemented partly in `orders`, partly in `inventory`, and partly in `payments`. Each module calls back into another module to continue the workflow.

**A module accumulates too many responsibilities.** A large module may contain capabilities with different lifecycles and owners. When splitting modules without following business boundaries, the resulting parts continue referencing each other.

**Shared types or events lack a clear owner.** Modules import models, enums, or events from another business module. If that module also depends back in reverse, a cycle forms.

## Analyzing a Cycle Before Splitting Modules

Before modifying packages, list the edges forming the cycle and locate the type responsible for each edge. For example:

| Edge | Trace to locate | Question to answer |
|---|---|---|
| `orders → inventory` | `OrderService` calls `InventoryService` | Does Orders need a business outcome or is it manipulating inventory directly? |
| `inventory → orders` | `InventoryService` calls `OrderRepository` | What order data does Inventory actually need and who owns that data? |

Next, classify each call:

- **Query:** a module needs to read information owned by another module.
- **Command:** a module asks another module to execute a business action.
- **Event notification:** a module announces that an event occurred so interested parties can react.
- **Orchestration:** a component coordinates the order of steps across multiple modules.
- **Internal data access:** a module accesses another module's repository, entity, or database table.

This classification helps pick the right fix. A synchronous query may call for a one-way API. A multi-step workflow may call for an orchestrating module. A notification that does not need a synchronous response may fit an event. Direct access to internal data usually requires revisiting data ownership.

Do not rush to create a new module simply because the graph has a cycle. First determine which module should own the behavior and data. Sometimes you only need to move a service or repository back to the right module; sometimes you need to extract a capability; and sometimes you should move orchestration into its own module.

## Refactoring Approaches to Break a Cycle

### Move Behavior Back to the Owning Module

If a module is executing logic belonging to another module, move that logic back to the owner of the data and business rules. The other module only calls the public API.

For example, if `orders` is calling `InventoryRepository` to decide stock quantities itself, move the checking and reservation rules into `inventory`. `orders` simply requests a business operation like `reserveStock`. Likewise, `inventory` should not call `OrderRepository` to modify order state; state updates should go through a well-defined contract or orchestration workflow.

Moving behavior to the right owner often simplifies the graph without increasing the module count.

### Create a Workflow Orchestration Module

When two modules need to participate in the same use case, orchestration can live in a separate application module. The orchestrating module depends on the business modules; the business modules do not depend back on the orchestrating module or on each other.

For example, the `fulfillment` workflow needs to create an order and reserve inventory:

```mermaid
flowchart TD
    Fulfillment[fulfillment] --> Orders[orders]
    Fulfillment --> Inventory[inventory]
```

`fulfillment` calls the APIs of `orders` and `inventory` in the order required by the use case. `orders` and `inventory` do not call each other directly. The graph can still execute the business workflow without a cycle.

An orchestrating module should contain cross-module workflow logic: call ordering, result handling, retry policies, or reactions when a step fails. It should not become a home for the domain logic of the other modules. Each business module still protects its own invariants and data.

### Use Events for One-Way Communication

If a module only needs to announce that a business event occurred, it can publish an event and let another module listen. For example, `orders` emits `OrderSubmitted`; `inventory` listens to create a stock reservation request.

```java
package com.acme.orders.events;

import java.util.UUID;

public record OrderSubmitted(UUID orderId) {}
```

Place the event in a named interface exposed by the `orders` module, such as the `com.acme.orders.events` package:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.orders.events;
```

The `orders` module publishes the event using Spring's `ApplicationEventPublisher`:

```java
publisher.publishEvent(new OrderSubmitted(orderId));
```

The `inventory` module handles the event:

```java
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderSubmitted {

    @ApplicationModuleListener
    void on(OrderSubmitted event) {
        // Create a stock reservation request inside the inventory module.
    }
}
```

In this example, `inventory` depends on the `orders::events` named interface to reference `OrderSubmitted`; `orders` does not need to reference `inventory`. The dependency direction remains one-way.

Events do not automatically solve every cycle. If `orders` imports an event owned by `inventory` while `inventory` imports an event owned by `orders`, two opposite edges still exist. For bidirectional exchange, consider a neutral event contract with a clear owner, or an orchestrating module. A contract module should contain only the necessary stable types and must not depend back on the modules using it.

Use events only when business semantics permit asynchronous processing or decoupling the publisher from the receiver. If the use case requires an immediate result within the same call, a one-way synchronous API or an orchestrating module may be easier to reason about.

### Extract an Independently Owned Capability

If one module contains two capabilities with distinct responsibilities and lifecycles, split the part with clear business boundaries into its own module. For example, `orders` contains both pricing policies and order lifecycle management. If pricing has its own rules, data, and API, it can be extracted into a `pricing` module.

```mermaid
flowchart TD
    Checkout[checkout] --> Orders[orders]
    Checkout --> Pricing[pricing]
    Orders --> Pricing
```

Here `orders` uses the pricing API of `pricing`, while `checkout` orchestrates the use case. `pricing` does not need to depend on `orders`. When splitting, move both the data and behavior belonging to the new capability, and expose the required API. If you only move some classes while leaving the new module calling back to the old module to complete the same rule, the cycle may simply change shape.

A new module needs a reason to exist: cohesive business responsibility, clear data ownership, and an explainable usage contract. A module containing only a few DTOs or an interface created solely to evade verification usually makes the architecture harder to understand.

### Extract a Shared Contract

When multiple modules need to exchange the same message type or stable value object, a neutral contract module can be created. Modules using the contract both depend on this module:

```mermaid
flowchart TD
    Orders[orders] --> Contracts[fulfillment-contracts]
    Inventory[inventory] --> Contracts
    Fulfillment[fulfillment] --> Contracts
```

The contract module must not depend back on `orders`, `inventory`, or `fulfillment`. It should contain small, stable types and avoid pulling in implementations. If the contract contains business logic or repositories of a specific module, it has become a disguised business module and can create new cycles.

Not every DTO needs its own module. Extract a contract only when multiple parties genuinely need the same model and its ownership is agreed upon.

## Complete Example: Breaking the `orders ↔ inventory` Loop

Suppose the application initially has two modules:

- `orders` creates orders and calls `InventoryService.reserve(…)`.
- `inventory` reserves stock but calls `OrderRepository.findById(…)` to read order details and calls `OrderService.markReserved(…)` to update status.

The graph has two opposite edges. First, determine which data and behavior belong to each module:

| Responsibility | Owning module |
|---|---|
| Creating orders, totals, order status | `orders` |
| Stock levels, reservation policy, reservation status | `inventory` |
| Sequence of order creation, reservation request, and reacting when results change | `fulfillment` or an event-driven workflow |

If the use case requires synchronous coordination, create `fulfillment` depending on the APIs of both modules. `orders` does not call `inventory`; `inventory` does not access `orders`'s repository. If the flow fits event-driven processing, `orders` can publish `OrderSubmitted` and `inventory` listens. When a result needs to be sent back, place the event contract in a neutral module or let the orchestrating module receive the result and invoke `orders`'s status-update API.

Graph after choosing an orchestrating module:

```mermaid
flowchart TD
    Fulfillment[fulfillment] --> Orders[orders]
    Fulfillment --> Inventory[inventory]
```

This split is complete only when `OrderRepository` and `OrderService` are no longer directly referenced by `inventory`, and `orders` no longer calls `InventoryService`. Re-check imports, constructor injections, event types, and API packages to confirm no reverse edges remain.

## How to Confirm New Modules Have Good Boundaries

After splitting modules, check both structure and semantics:

1. Each module has a clearly expressible business responsibility.
2. Data and invariants are managed by the owning module.
3. Other modules only use public APIs or exposed named interfaces.
4. Orchestrating modules manage cross-module workflows without taking ownership of domain logic.
5. Shared contract modules do not depend on modules consuming those contracts.
6. Events reflect business facts that happened; consumers do not need to call back into the publisher just to finish a transaction that belongs in an orchestrator.
7. Modules do not depend on each other's persistence details or `internal` packages.

If a new module merely turns one dependency edge into several others, or requires many exceptions in `allowedDependencies`, revisit the split. The goal is a graph that accurately reflects ownership and communication, not just a graph that passes a check.

## Verifying with Tests and Architecture Documentation

Keep the `ApplicationModules.of(Application.class).verify()` test in your architecture test suite and run it in CI. When a change adds a new edge that introduces a cycle, the test should fail right in the pull request.

Beyond automated checks, generate or update the module diagram after refactoring. The diagram should show modules, key named interfaces, and dependency directions. Read the diagram from a use-case perspective: which module orchestrates, which module owns data, and which module only reacts to events?

`allowedDependencies` can restrict which modules a module is permitted to depend on. This is a way to record architectural rules once the right dependency direction has been established. It does not break cycles on its own; if two modules still reference each other, source code and boundaries must change before adjusting the allowlist.

## Module-Splitting Patterns That Cause Problems

| Practice | Problem | Better approach |
|---|---|---|
| Splitting every subpackage into a module | Modules are too small, have many dependencies, and have unclear responsibilities | Split by business capability and ownership |
| Creating `common` to dump every shared type into it | `common` becomes a home for unowned logic | Extract only genuinely shared contracts or capabilities |
| Creating a `bridge` module just to import two cyclic modules | A bridge may merely hide dependencies without changing call direction | Put orchestration in the use-case owning module and remove reverse edges |
| Using bidirectional events where each side imports the other's event | The compile-time graph can still form a cycle | Use a neutral contract or an orchestrating module |
| Moving an interface to an API package while keeping the implementation depending back | The dependency edge still exists through the implementation type | Revisit dependency inversion and port placement |
| Loosening `allowedDependencies` to permit both directions | The rule no longer protects an acyclic graph | Change boundaries and keep dependencies one-way |

## Self-Assessment Exercise

An application has three modules: `orders`, `inventory`, and `payments`. The current graph is:

```text
orders    → inventory
inventory → orders
orders    → payments
payments  → orders
```

`orders` calls `inventory` to reserve stock and calls `payments` to collect payment. `inventory` accesses `OrderRepository` to read the shipping address. `payments` calls `OrderService` to update the order status after collecting payment.

Answer the following:

1. Which data and invariants belong to `orders`, `inventory`, and `payments`?
2. Why should `inventory` and `payments` not access `OrderRepository` or call `OrderService` to coordinate status themselves?
3. Which steps could a `checkout` or `fulfillment` module coordinate?
4. Which events could `orders` publish for other modules to react without creating reverse dependencies?
5. If payment results must be sent back to `orders`, should you use a neutral event contract or an orchestrating module? What determines the choice?
6. What will you inspect in `ApplicationModules.verify()` and the module diagram after refactoring?

One possible solution is for `orders` to own orders and publish business events; `inventory` to own reservations; `payments` to own payment transactions; and a `checkout` module to orchestrate the use case and receive step outcomes. If bidirectional events are used, events need a neutral contract or coordination through a third party to avoid importing event types in reverse. The final design must preserve clear data ownership and an acyclic dependency graph.

## Conclusion

A dependency cycle is a signal to re-examine business ownership, call direction, and where orchestration logic lives. Trace each edge, identify which module owns which data and behavior, and choose among moving responsibilities, introducing an orchestrating module, using one-way events, or extracting a clearly owned contract. Only when source code reflects the right new dependency directions does `ApplicationModules.verify()` serve as a trustworthy architectural guardrail.

## References

- [Spring Modulith Reference — Application Modules and Verification](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — `ApplicationModuleListener`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html)
