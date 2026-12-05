# Why Should the Module Graph Be a Directed Acyclic Graph?

A Spring Modulith application can consist of multiple business modules running together inside a single Spring Boot application. Each module owns a specific set of responsibilities and can use the public API of another module. When these relationships are represented as a directed graph, we get the module graph.

The module graph should be a directed acyclic graph (DAG)—that is, a directed graph containing no cycles. This means a module can depend directly or indirectly on other modules, but you cannot follow dependency edges and return to the starting module. Keeping the graph acyclic makes module boundaries easy to understand, allows modules to change independently, and enables Spring Modulith to verify them automatically.

## 1. Reading the Module Graph in the Right Direction

In the module graph:

- Each node represents an application module.
- A directed edge `A → B` means module `A` depends on module `B`.
- Edges are inferred from relationships in the source code, such as a referenced API type, a constructor parameter, or an event type.

For example, `orders` uses the API of `inventory`:

```mermaid
flowchart LR
    orders[orders] --> inventory[inventory]
    orders --> customers[customers]
```

Here, `orders` needs `inventory` and `customers`; the two modules being used do not need to know that `orders` exists. The graph can have multiple branches or multiple independent nodes. A DAG does not require every module to be connected to every other module; it only requires that no directed path returns to the starting node.

The direction of an edge represents the dependency relationship in the source code, not necessarily the direction of data or the runtime processing flow. For example, if `orders` publishes an event and `inventory` listens to that event, the runtime processing flow goes from the publisher to the listener. However, the listener references the event type owned by `orders`, so the architectural edge is `inventory → orders`.

## 2. What Is a Dependency Cycle?

A cycle occurs when you can start at a module, follow one or more dependency edges, and return to that same module. A cycle can be direct between two modules or indirect across multiple modules.

**Direct cycle:**

```mermaid
flowchart LR
    orders[orders] --> inventory[inventory]
    inventory --> orders
```

`orders` uses the API of `inventory`, while `inventory` also references the API of `orders`. Both modules know details about each other and can no longer be reasoned about individually along a clear dependency direction.

**Indirect cycle:**

```mermaid
flowchart LR
    orders[orders] --> inventory[inventory]
    inventory --> shipping[shipping]
    shipping --> orders
```

In this example, `orders` does not depend directly on `shipping`, yet the path `orders → inventory → shipping → orders` still exists. Therefore, checking individual pairs of modules in isolation is not enough; the entire graph must be checked.

## 3. Why Do Cycles Weaken Module Boundaries?

**Modules become hard to change independently.** If `orders` changes a contract used by `inventory`, the development team may have to change `inventory`. Because `inventory` in turn provides a contract that `orders` uses, further modifications can ripple back and affect `orders`. A small change can easily propagate across multiple modules.

**Responsibility ownership becomes ambiguous.** When two modules need deep knowledge of each other, a piece of business logic or a contract is often placed in the wrong location. For example, `orders` both manages order state and directly orchestrates inventory details, while `inventory` needs to query the internal state of an order. A cycle can be a sign that two modules lack a proper contract or that responsibilities are mixed together.

**Dependency order becomes difficult to determine.** With an acyclic graph, you can sort nodes in topological order: a depended-on module can be examined before the module that uses it. When a cycle exists, no topological ordering exists for the whole graph. This makes architectural analysis, responsibility layering, and test organization harder.

**Testing and reuse become harder.** A module can be difficult to test in isolation because multiple related modules must be set up together. Extracting a module into another library or service is also harder because contracts depend on each other mutually.

**Cycles can lead to bean initialization issues.** If architectural dependencies are implemented with bidirectional constructor injection, Spring may fail to initialize the beans because each bean requires the other before its constructor completes. However, a module graph cycle and a circular bean dependency are two different concepts: the module graph can have a cycle even without a runtime bean cycle, and a bean cycle can also occur within a single module.

## 4. A DAG Makes the Architecture Orderable and Layered

With a DAG, modules can be sorted in topological order. If `orders → inventory`, `orders → customers`, and `shipping → inventory`, foundational modules such as `inventory` and `customers` can be examined before the modules that use them.

```mermaid
flowchart BT
    inventory[inventory]
    customers[customers]
    orders[orders]
    shipping[shipping]
    inventory --> orders
    customers --> orders
    inventory --> shipping
```

Topological order is not a mandatory deployment configuration for a Spring Boot application. Its value lies in helping the team see dependency layers and decide where contracts should live. Lower-layer modules provide stable APIs; upper-layer modules use those APIs without forcing the lower layer to know about them in return.

A graph with multiple independent branches is still a DAG. The `billing` and `reporting` modules may have no dependencies on each other, as long as there is no dependency path returning to a starting node.

## 5. Checking for a DAG with Spring Modulith

Spring Modulith provides `ApplicationModules` to build the module model from the application class's package and `verify()` to check architectural rules. Create a test like the following:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

During verification, Spring Modulith inspects dependencies between modules and detects cycles in the module graph. If a cycle exists or a dependency violates another boundary, the test fails and reports the violations for the development team to address.

This test should be run in CI. A change can introduce a cycle without causing any Java class to fail compilation; architectural verification helps catch module-level issues before changes are integrated.

`allowedDependencies` can restrict which modules are allowed to depend on which other modules. This declaration helps express dependency policy, but it is not a valid way to hide a cycle. Adding a broad allow-list just to make the check pass leaves the bidirectional relationship intact and keeps the boundaries hard to maintain.

## 6. How to Read and Resolve Cycle Errors

When `verify()` reports a cycle, read the reported path and identify where each edge comes from. An edge can originate from:

- A constructor, field, or setter referencing a type from another module.
- A `@Bean` configuration method with parameters belonging to another module.
- A listener referencing an event type owned by another module.
- A class or interface placed in a package that does not match its business ownership.

For example, if the path is `orders → inventory → shipping → orders`, locate the exact source code references producing those three edges. Then determine which contract needs to be moved or changed. Do not look only at the last edge; removing one edge might eliminate the cycle, but it can also mask a design with unclear ownership.

## 7. Refactoring Strategies to Eliminate Cycles

**Move the contract to the module with the right business ownership.** If `inventory` needs information about an order, identify exactly which information belongs in the public contract of `orders`. Create a stable API or DTO in the public part and avoid letting `inventory` access internal entities or repositories.

**Use events for one-way notifications.** If `orders` needs to notify that an order has completed so `inventory` can react, `orders` can publish `OrderCompleted`. The listener in `inventory` references the event type of `orders`, creating the edge `inventory → orders`; the publisher does not need to depend back on the listener. This works well when the consumer reacts to something that has already happened and the publisher does not need to synchronously call a consumer service.

**Extract a genuinely shared contract.** If two modules need the same stable concept and that concept does not belong exclusively to either module's responsibility, consider a small contract module. Both modules then depend on the contract module instead of depending on each other. Only create such a module when it has clear business meaning; avoid turning it into a dumping ground for every shared class.

**Lift orchestration to an appropriate application module.** If a use case needs to call both `orders` and `inventory`, you can place the orchestration in a higher-level application service. The orchestrating service depends on the required APIs; the business modules do not need to call each other mutually.

**Invert dependencies through an abstraction when appropriate.** If a module needs a capability implemented by another module, place the port or interface where the contract rightfully belongs, and have the implementation depend on that abstraction. Carefully examine interface ownership so that dependency inversion genuinely removes the reverse edge in the module graph.

## 8. Things Not to Confuse

| Concept | Meaning | Equivalent to a DAG? |
|---|---|---|
| No circular bean dependency | Spring does not encounter a bean initialization cycle | No. The module graph can still have cycles through types or event contracts |
| No bidirectional service calls | Services do not directly call each other | No. Dependencies can form through interfaces, configuration, or listeners |
| Using events instead of direct calls | Publisher emits notifications and listeners react | Not automatically. Listeners still depend on event types; multiple event contracts can form a cycle |
| Having `allowedDependencies` | Restricts permitted dependencies | No. An allow-list does not make an actual cycle disappear |
| Module graph is a DAG | No directed cycles in the entire graph | Yes. This is a property of the whole graph |

## 9. Self-Check Exercise

Consider the following three graphs. Identify which graphs are DAGs and explain why.

**Graph A:**

```mermaid
flowchart LR
    orders[orders] --> inventory[inventory]
    orders --> customers[customers]
    shipping[shipping] --> inventory
```

**Graph B:**

```mermaid
flowchart LR
    orders[orders] --> inventory[inventory]
    inventory --> shipping[shipping]
    shipping --> orders
```

**Graph C:**

```mermaid
flowchart LR
    orders[orders] --> inventory[inventory]
    billing[billing] --> customers[customers]
```

Expected results:

| Graph | Is a DAG? | Explanation |
|---|---|---|
| A | Yes | All edges go in one direction, with no path returning to a starting node |
| B | No | Contains the cycle `orders → inventory → shipping → orders` |
| C | Yes | Two independent branches and no cycles |

Next, intentionally introduce a dependency cycle on a test branch, run `ApplicationModules.of(ShopApplication.class).verify()` to observe the error, and then refactor using one of the approaches above. Re-run the check to confirm that the module graph has become a DAG and that the public APIs still reflect proper business ownership.
