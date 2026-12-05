# Dependency Cycle Violations Between Modules in Spring Modulith

## 1. Why Is a Dependency Cycle an Architectural Error?

A Spring Boot application can be organized into packages such as `ordering`, `payment`, and `inventory`. Package structure helps separate responsibilities, yet if code across modules calls back and forth, boundaries become increasingly hard to change independently.

Suppose:

- The `ordering` module uses a service from `payment` to collect payment.
- The `payment` module in turn uses an API from `ordering` to check order status.

We have a **dependency cycle** between two application modules:

```mermaid
flowchart LR
    O["ordering"] -->|"calls PaymentService"| P["payment"]
    P -->|"calls OrderLookup"| O
```

This cycle can exist even when both Java types are `public`, both belong to published APIs, and the program compiles. The problem is not merely access visibility: **module dependencies no longer flow in a consistent direction**.

In Spring Modulith, `ApplicationModules.verify()` helps detect cycles between application modules when running architecture verification. This check is a core part of the `SPRING_MODULITH_VERIFICATION_TESTING` unit: protecting module boundaries and dependency rules, then complementing it with `@ApplicationModuleTest`, event testing, database testing, integration testing, and CI quality gates to prevent regressions.

Objectives after this lesson:

1. Identify **direct cycles** and **indirect cycles** on the module dependency graph.
2. Explain how `ApplicationModules.verify()` detects and reports violations.
3. Distinguish an **application module** dependency cycle from a **Spring bean** circular dependency at startup.
4. Break cycles by redistributing responsibilities, inverting dependencies via an interface, or communicating through events.
5. Write an architecture test and integrate it into CI; combine behavioral tests to confirm the fix remains functionally correct.

## 2. Reading Dependencies as a Directed Graph

In architecture verification, each **node** in the graph represents an application module; each **directed edge** `A → B` represents that a type belonging to module A has a detected static dependency on a type belonging to module B.

Example project structure:

```text
com.example.shop
├── ShopApplication.java
├── ordering
│   ├── OrderService.java
│   ├── OrderLookup.java
│   └── internal
│       └── OrderRepository.java
├── payment
│   ├── PaymentService.java
│   └── internal
│       └── PaymentGatewayClient.java
└── inventory
    ├── StockService.java
    └── internal
        └── StockRepository.java
```

With Spring Modulith's default detection strategy, direct subpackages under the application's root package are detected as application modules. In the example there are three modules: `ordering`, `payment`, and `inventory`. Projects can also configure a different detection strategy; therefore, actual evaluation must rely on the module model that Spring Modulith produces.

For example, if `ordering.OrderService` declares a constructor parameter of type `payment.PaymentService`, we have a direct edge `ordering → payment`. If `payment.PaymentService` uses `ordering.OrderLookup`, there is a reverse edge `payment → ordering`.

A **cycle** is a directed path along the edges starting from a module and returning to that same module. A cycle can be:

- **Direct, two modules:** `ordering → payment → ordering`.
- **Indirect, multiple modules:** `ordering → payment → inventory → ordering`.
- **Multiple simultaneous cycles:** two or more closed loops existing within the same graph.

A dependency graph without cycles is called a **directed acyclic graph** (DAG). Maintaining a DAG clarifies module usage direction and reduces the risk of cascading changes.

### A Three-Module Cycle Is Still a Violation

```mermaid
flowchart LR
    O["ordering"] --> P["payment"]
    P --> I["inventory"]
    I --> O
```

Here, no pair of modules necessarily calls each other directly in both directions, yet the path from `ordering` through `payment` and `inventory` still returns to `ordering`. Hence, merely checking "does B directly call back into A?" is insufficient.

## 3. An Example Creating a Cycle Even When Calling Only Public APIs

Suppose `payment` provides the public API `PaymentService`. In `ordering`:

```java
// com/example/shop/ordering/OrderService.java
package com.example.shop.ordering;

import com.example.shop.payment.PaymentService;

public class OrderService {

    private final PaymentService payment;

    public OrderService(PaymentService payment) {
        this.payment = payment;
    }

    public void submit(Long orderId) {
        payment.charge(orderId);
    }
}
```

The `payment` module in turn uses `ordering`'s public contract `OrderLookup`:

```java
// com/example/shop/ordering/OrderLookup.java
package com.example.shop.ordering;

public interface OrderLookup {
    boolean exists(Long orderId);
}
```

```java
// com/example/shop/payment/PaymentService.java
package com.example.shop.payment;

import com.example.shop.ordering.OrderLookup;

public class PaymentService {

    private final OrderLookup orders;

    public PaymentService(OrderLookup orders) {
        this.orders = orders;
    }

    public void charge(Long orderId) {
        if (!orders.exists(orderId)) {
            throw new IllegalArgumentException("Unknown order");
        }
        // Execute payment processing flow.
    }
}
```

Both referenced types reside in their target module's root package, meaning they belong to the **default API** in the example model. Even so, the static dependencies have directions:

1. `OrderService` uses `payment.PaymentService` ⇒ `ordering → payment`.
2. `PaymentService` uses `ordering.OrderLookup` ⇒ `payment → ordering`.
3. The two edges form the cycle `ordering → payment → ordering`.

**Having no internal API violation can still result in a cycle violation.** These rules complement each other: using a valid API only answers "which types may be referenced", not "whether the system-wide dependency directions form a loop".

Note: the simplified classes in the example illustrate type relationships and do not present full bean configuration, transactions, real payment handling, or business error management.

## 4. How Does `ApplicationModules.verify()` Check for Cycles?

Spring Modulith builds a model of application modules, detects static dependency relationships between Java types, and maps those relationships to inter-module edges. It leverages architecture analysis capabilities such as ArchUnit to verify constraints, including that **no cycles exist among application modules**.

The process can be pictured using a mental model:

```mermaid
flowchart TD
    A["Application module model"] --> B["Detect static dependencies between types"]
    B --> C["Map source/target types to owning modules"]
    C --> D["Directed dependency graph between modules"]
    D --> E{"Closed path exists?"}
    E -->|"Yes"| F["verify() reports cycle violation"]
    E -->|"No"| G["Passes cycle check"]
    G --> H["Continue or combine with other rules"]
```

The diagram explains the **verification principle**, without guaranteeing internal implementation order in a specific Spring Modulith version.

Dependencies can originate from constructors/fields, method signatures, invocations, inheritance, interfaces, or other static type references detected by the analyzer. An unused `import` is not by itself evidence of a dependency edge in bytecode. Conversely, using a fully qualified class name without an `import` can still create an edge.

When evaluating cycles, two things need to be identified:

- **Direct edges**: which class in the source module references which class in the target module?
- **Closed paths**: from that edge, is there a path through other modules back to the starting module?

With this distinction, we can detect indirect cycles too without confusing an "indirect path `A → B → C`" with a direct edge `A → C`.

## 5. Placing `verify()` in a JUnit Test

A minimal architecture test:

```java
// src/test/java/com/example/shop/ModuleArchitectureTests.java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesDependenciesAreAcyclic() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model from the application class; `modules.verify()` checks architectural rules. When a cycle is detected, the verification call throws an error and the JUnit test is marked **failed**. The test name highlights the acyclicity rule, yet **`verify()` does not check only cycles**: it also checks access to other modules' APIs and declared dependency restrictions.

Normally this verification can run **without starting a Spring application context or database**, since it is static architecture analysis. The requirement is that the project has the Spring Modulith dependencies, JUnit test suite, and compiled code according to an appropriate build configuration.

Example of how to read an error, **illustrating meaning rather than verbatim output**:

```text
Architecture verification failed:
  ordering -> payment
  payment  -> ordering
Reason: cyclic dependency among application modules
```

Actual output depends on the library version. When troubleshooting, focus on the **list of modules in the cycle**, the **type pairs forming each edge**, and the **reference locations in the code**, rather than relying on a fixed message string.

## 6. Do Not Confuse a Module Cycle with a Spring Bean Circular Dependency

The two errors can be related, yet they are **not identical**:

| Criterion | Application module cycle | Bean dependency cycle |
| --- | --- | --- |
| Unit of analysis | Modules and static reference relationships between Java types | Objects/beans and runtime creation/injection relationships |
| Example | `ordering → payment → ordering` from two type references | Bean A requires Bean B in constructor, Bean B requires Bean A |
| How it is detected | `ApplicationModules.verify()` | Spring context initialization and dependency injection mechanism |
| Needs context startup? | Normally no | Usually yes, to observe wiring errors |
| Can outcomes differ? | Yes | Yes |

An application can **start up successfully** even when application modules depend on each other in a cycle—for instance, two classes call each other's APIs without injecting each other in a constructor cycle. Conversely, beans within the **same module** can have a constructor cycle causing Spring context startup to fail, while the application module graph itself has no cycle.

Therefore, the `verify()` test and context startup tests address different categories of problems. Do not use "the application started up" as proof that module boundaries are valid.

## 7. How to Break a Cycle: Identify and Fix the Right Edge

When the cycle is `ordering → payment → ordering`, at least **one static dependency direction must be broken**. Yet a proper fix is not just deleting an `import`: responsibilities or contracts must be adjusted so the source code no longer references types in the direction being eliminated.

Remediation workflow:

1. **List the edges of the cycle**, e.g., `ordering.OrderService → payment.PaymentService` and `payment.PaymentService → ordering.OrderLookup`.
2. **Identify the business need** that causes each module to need the other.
3. **Choose the desired dependency direction**, such as `payment → ordering` if payment provides an adapter for a contract owned by the ordering flow.
4. **Replace the wrong dependency point** with an interface in the contract-owning module, an event, or an appropriate split of functionality.
5. **Re-run `verify()` and relevant behavioral tests**.

Do not move all classes into one shared package or open all dependency restrictions just to make the loop vanish from the diagram. The fix should preserve responsibility boundaries and make business sense.

### Approach 1 — Invert the Dependency Using a Port in the Module Owning the Need

Suppose `ordering` needs a payment action, while `payment` provides the payment mechanism. Define a **port** in `ordering`:

```java
// com/example/shop/ordering/PaymentPort.java
package com.example.shop.ordering;

public interface PaymentPort {
    void charge(Long orderId);
}
```

`OrderService` only knows `PaymentPort`, a type in its own module:

```java
// com/example/shop/ordering/OrderService.java
package com.example.shop.ordering;

public class OrderService {

    private final PaymentPort payments;

    public OrderService(PaymentPort payments) {
        this.payments = payments;
    }

    public void submit(Long orderId) {
        payments.charge(orderId);
    }
}
```

The `payment` module provides an adapter implementing the port:

```java
// com/example/shop/payment/internal/PaymentPortAdapter.java
package com.example.shop.payment.internal;

import com.example.shop.ordering.PaymentPort;
import org.springframework.stereotype.Component;

@Component
class PaymentPortAdapter implements PaymentPort {

    @Override
    public void charge(Long orderId) {
        // Call payment gateway via internal components of payment.
    }
}
```

Current static dependencies:

- `ordering.OrderService → ordering.PaymentPort` is an **intra-module** relationship.
- `payment.internal.PaymentPortAdapter → ordering.PaymentPort` is the edge **`payment → ordering`**.
- `ordering` no longer references any type belonging to `payment` in this example.

```mermaid
flowchart LR
    A["ordering.OrderService"] --> B["ordering.PaymentPort"]
    C["payment.internal.PaymentPortAdapter"] -->|"implements"| B
```

The module dependency direction is now only **`payment → ordering`**, with no cycle. At runtime, Spring can inject the adapter bean implementing `PaymentPort` into `OrderService`; **runtime business call direction** and **Java type reference direction** do not have to be the same. Choosing the port and runtime wiring must match the project's Spring configuration.

Note: the port must describe a stable need of the consuming module. If the adapter requires a `payment` type in the port's signature, or `OrderService` still imports a `payment` DTO, the `ordering → payment` edge may still remain and the cycle is not broken.

### Approach 2 — Communicate via Events, Removing the Reverse Direct Call

For business flows suited to event processing, `ordering` can **publish an event it owns**, while `payment` listens. Example of a public event type:

```java
// com/example/shop/ordering/OrderSubmitted.java
package com.example.shop.ordering;

public record OrderSubmitted(Long orderId) {
}
```

`ordering` publishes the event through Spring Framework's API, without needing to import types from `payment`:

```java
// com/example/shop/ordering/OrderService.java
package com.example.shop.ordering;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void submit(Long orderId) {
        // Save order and apply ordering business rules.
        events.publishEvent(new OrderSubmitted(orderId));
    }
}
```

`payment` receives the event via a listener:

```java
// com/example/shop/payment/internal/PaymentOnOrderSubmitted.java
package com.example.shop.payment.internal;

import com.example.shop.ordering.OrderSubmitted;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class PaymentOnOrderSubmitted {

    private final PaymentProcessor processor;

    PaymentOnOrderSubmitted(PaymentProcessor processor) {
        this.processor = processor;
    }

    @EventListener
    void on(OrderSubmitted event) {
        processor.charge(event.orderId());
    }
}
```

In this example, `PaymentProcessor` is a component inside `payment.internal` itself, not part of `ordering`'s API. Result at the inter-module static reference level: `payment → ordering` (because the listener uses `OrderSubmitted`), while `ordering` imports no type from `payment`. The reverse edge has been eliminated.

**Do not equate publishing an event with delivery guarantees or asynchrony.** A basic `@EventListener` illustrates Spring's event reception mechanism; execution timing, transactions, synchronous/asynchronous handling, retries, and delivery guarantees must be designed, configured, and tested separately. Spring Modulith provides event support and scenario testing mechanisms to use when appropriate.

If `ordering` later references a `payment` class elsewhere, the cycle can still return. Using events is only effective when **static reference edges** are genuinely organized along the chosen direction.

### When Should You Not Force an Interface or Event?

Not every cycle needs the two techniques above. Sometimes business responsibilities are simply misplaced—for example, `inventory` calling `ordering` just to ask for a pure product calculation. In that case, you can move the responsibility to the rightful owning module or extract a stable contract. Avoid creating a "common" module that dumps every type together just because multiple places use them; that easily turns into an unstructured code bucket without clear boundaries.

## 8. Can `allowedDependencies` Resolve a Cycle?

Spring Modulith allows restricting which modules or named interfaces a module may directly depend on:

```java
// com/example/shop/ordering/package-info.java
@ApplicationModule(allowedDependencies = "payment")
package com.example.shop.ordering;

import org.springframework.modulith.ApplicationModule;
```

This declaration states that `ordering` is permitted to depend on `payment` within the published scope; **it does not permit bypassing the acyclicity rule**.

If `payment` is also allowed to depend on `ordering` and actual code creates the cycle `ordering → payment → ordering`, `verify()` can still report a cycle violation. `allowedDependencies` answers "which target modules may the source module use", whereas cycle checking answers "do the overall dependency directions close into a loop".

| Scenario | Valid API? | Could `verify()` block it? |
| --- | --- | --- |
| `ordering → catalog` one-way, using public API | Yes | Not for cycles; other rules still apply. |
| `ordering → payment → ordering`, both sides using public API | Yes | **Yes, due to inter-module cycle.** |
| `ordering → catalog.internal.ProductRepository` | No, uses unpublished type | **Yes, due to crossing API boundary**, even without a cycle. |
| `ordering → payment` when `allowedDependencies = "catalog"` | API may be valid, but disallowed by list | **Yes, due to dependency restriction.** |
| `ordering` uses `ordering.internal.OrderRepository` | Intra-module relationship | Does not create an **inter-module** edge from this relationship alone. |

When modules use `@NamedInterface`, access to published APIs also does not automatically preclude cycles. Named interfaces restrict **which types may be used**; they do not change the fact that two modules can depend on each other cyclically.

## 9. Isolating Multi-Module Dependency Cycles

Suppose the verification report shows:

```text
ordering  -> payment
payment   -> inventory
inventory -> ordering
```

To fix it, first find the **Java types causing each edge**, then ask which edge goes against business responsibilities. For example:

| Edge | Concrete relationship | Analysis direction |
| --- | --- | --- |
| `ordering → payment` | `OrderService` uses `PaymentService` | Could be replaced with a port owned by `ordering` or an event. |
| `payment → inventory` | `PaymentService` uses `StockLookup` | Is this truly payment's responsibility, or should data be supplied via another contract? |
| `inventory → ordering` | `StockService` uses `OrderLookup` | Why does stock checking need to know about orders? Can the coordination direction be reversed? |

Do not handle a three-module cycle by only looking for two-way pairs. Any **properly reorganized single edge** that breaks the closed loop can resolve that cycle, though you must re-run `verify()` to detect any remaining cycles.

A useful manual reasoning algorithm:

1. Start from a module A.
2. Follow an outgoing edge from A and record the visited modules.
3. Continue following edges; if you encounter a module already on the **current path**, a cycle has been found.
4. Backtrack and traverse remaining branches since the graph may contain multiple cycles.

This is a way to read the graph during review. You do not need to write a cycle-finding algorithm yourself to use `ApplicationModules.verify()`.

## 10. Combining `@ApplicationModuleTest` and Behavioral Testing After Fixing

**Passing `verify()` does not prove business logic is correct.** When inverting a dependency via a port, you must confirm that Spring injects the right adapter, transactions are processed properly, and errors from the payment system are reflected accurately. When switching to events, you must confirm that events are published and listeners handle them as expected.

Testing layers complement each other:

| Testing layer | Question to answer | Appropriate tools |
| --- | --- | --- |
| Module architecture | Are there cycles, internal package accesses, or dependency rule violations? | `ApplicationModules.of(...).verify()` |
| Single-module behavior | Are logic, beans, and interactions within module scope correct? | `@ApplicationModuleTest`, unit tests |
| Events | Is `OrderSubmitted` published and handled properly, in the right transaction context? | Spring Modulith event and scenario tests |
| Database | Are saving orders, saving payments, rollbacks, and mappings correct? | Integration tests with an appropriate database |
| External systems | Do payment gateways, brokers, and related APIs operate according to contract? | Integration/contract tests; Testcontainers when appropriate |

Example strategy after refactoring to events:

- Run `ModuleArchitectureTests` to confirm the **graph is now acyclic**.
- Test within `ordering`'s scope to confirm `submit()` saves the order and publishes `OrderSubmitted` with the right data.
- Test `payment`'s scope or run an integration test to confirm the listener receives the event and calls the processor properly.
- Test transactions and payment failure cases: retries, duplicate events, idempotency, or compensating actions if required by the business.

Do not assume the system guarantees delivery, retries, or eventual consistency simply because calls were replaced with events. Those properties depend on actual processing mechanisms and configuration.

### Limitations of Static Detection

`verify()` analyzes detectable Java type relationships. It does not guarantee detection of every dynamic link such as HTTP calls via URL strings, reflection using class names in configuration, directly sharing database tables, or interacting via message brokers without inter-module type references. Architecture reviews, contract tests, and integration tests remain necessary to govern those forms of coupling.

## 11. Blocking New Cycles with a CI Quality Gate

Place `ModuleArchitectureTests` in `src/test/java` and run it in the standard test command:

```bash
# With Maven Wrapper
./mvnw test

# Or with Gradle Wrapper
./gradlew test
```

In the pull request workflow, configure the job containing the architecture test as a **required check**. When a developer adds a reverse edge that closes a cycle, `verify()` fails JUnit; the test command and CI job fail, thereby blocking merging into the protected branch.

```mermaid
flowchart LR
    PR["Pull request"] --> CI["CI: build and test"]
    CI --> V["ApplicationModules.verify()"]
    V -->|"Cycle detected"| STOP["Block merge"]
    V -->|"Pass"| T["Module, event, DB, and integration tests"]
    T -->|"Pass"| READY["Eligible to merge"]
    T -->|"Fail"| STOP
```

If CI does not run the test or the check is not required to pass for merging, regression prevention will be limited. Keep architecture verification in developers' regular feedback loops and CI; for major structural changes, also run related behavioral tests.

## 12. Exercise: Identifying and Breaking Cycles

Consider the four dependency diagrams below. Each arrow is **an actual static dependency edge between two distinct application modules**.

| Graph | Has a cycle? | Explanation |
| --- | --- | --- |
| `ordering → catalog`, `ordering → payment` | **No** | No path returns to `ordering`. |
| `ordering → payment`, `payment → ordering` | **Yes** | Two modules call each other back and forth. |
| `ordering → payment`, `payment → inventory`, `inventory → ordering` | **Yes** | Three-module cycle, even with no two-way pair. |
| `payment → ordering`, `inventory → ordering` | **No** | Both depend unidirectionally on `ordering`. |

**Hands-on scenario:** `ordering.OrderService` uses `payment.PaymentService`. `payment.PaymentService` in turn uses `ordering.OrderLookup`. Both API types reside in their module's root package.

1. **Which check should be run?** Put `ApplicationModules.of(ShopApplication.class).verify()` in a JUnit test.
2. **Why can the test fail even though both types are `public`?** Because a module cycle `ordering → payment → ordering` exists; this rule is independent of API access rights.
3. **Which fix preserves the `payment → ordering` direction?** Define a `PaymentPort` in `ordering` and have `payment`'s adapter implement the port while removing `ordering`'s references to `payment` types; or let `ordering` publish an event it owns and have `payment` listen, eliminating the reverse direct call.
4. **What should be tested after fixing?** Re-run `verify()`, `@ApplicationModuleTest` on the affected modules, event or adapter tests, transaction/database tests, and necessary integration tests.
5. **Can you "allow the cycle" by adding `allowedDependencies` on both modules?** No. Dependency permission configuration does not waive the acyclicity rule.

**Takeaway:** **Dependency cycles between modules** occur when the dependency graph has a path returning to the starting point, including indirect cycles across multiple modules. `ApplicationModules.verify()` helps detect those loops before code is merged. Fix the **dependency direction and business responsibilities**, then combine `@ApplicationModuleTest`, event testing, database testing, integration testing, and required CI checks to both protect Spring Modulith architecture and prevent behavioral regressions.
