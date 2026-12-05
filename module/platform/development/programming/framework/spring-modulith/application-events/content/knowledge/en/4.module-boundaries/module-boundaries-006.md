# Accessible Packages

> **Chapter:** Module boundaries  
> **Learning module scope:** `SPRING_MODULITH_APPLICATION_EVENTS` — organizing communication between Spring Modulith modules using application events to reduce direct coupling and protect business boundaries. The content focuses on determining **which packages and data types are allowed to be used from other modules**, so that event contracts are exposed in the right place, listeners are written validly, and dependencies are verified at the architectural level.

## 1. Why must accessible packages be defined?

Suppose an e-commerce application has three application modules: `orders`, `billing`, and `notifications`. The `orders` module owns order confirmation logic; `billing` creates invoices after confirmation; `notifications` sends notifications.

An apparently convenient approach is letting Billing use Orders's repository directly:

```java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.internal.OrderRepository;

class InvoiceService {

    private final OrderRepository orderRepository;

    InvoiceService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    // Billing directly reads Orders's persistence model.
}
```

Even if `OrderRepository` is a `public interface` and Java allows the import, this is still a **dependency on internal implementation details** of Orders. A single schema, entity name, or storage change in Orders can force Billing to change along with it.

Spring Modulith helps define and verify a clear architectural contract:

- Other modules may use the **public API** that the module owner intentionally exposes.
- Classes located in **internal packages** are used to implement that module; external modules must not depend on them directly.
- When an additional sub-package needs to be exposed, the owning module can define a **named interface**.
- Consuming modules can further restrict **which specific modules or named interfaces they are allowed to depend on**.

In the Application Events module, this rule is especially important: `OrderConfirmed` is an **inter-module communication contract**, whereas `OrderRepository`, internal entities, and implementation services are not contracts consumers may arbitrarily use.

## 2. Three layers to distinguish: Java, module boundaries, and dependency allowlists

"Can import" and "is allowed to depend on" are not synonymous.

| Control layer | Mechanism | Question answered |
|---|---|---|
| **Java language** | `public`, `protected`, package-private, `private` | Does the compiler allow referencing a type/method? |
| **Spring Modulith module API** | Public base package, named interfaces, internal subpackages | Under application boundaries, may another module reference that type? |
| **Explicit allowed dependencies** | `@ApplicationModule(allowedDependencies = ...)` | Is the consuming module permitted to depend on **that target module/named interface**? |

For example: `com.acme.shop.orders.internal.OrderRepository` might be `public` so sub-packages within Orders can use it together. Java does not necessarily forbid Billing from importing it. However, if Orders is a **closed application module** and the `internal` package is not exported via a named interface, `ApplicationModules.verify()` will report a module boundary violation.

On the other hand, even when `OrderConfirmed` has been properly exposed, a module with a restricted `allowedDependencies` list must also **permit a dependency on the API containing that type**. Both conditions must be satisfied.

These are rules about **source code dependencies**. They do not replace security rules, user authorization, or runtime data protection.

## 3. How does Spring Modulith recognize application modules by package?

In the default configuration, Spring Modulith treats **direct sub-packages** under the package containing the Spring Boot application class as application modules.

Example bootstrap class:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {}
```

An illustrative directory structure:

```text
src/main/java/
└── com/acme/shop/
    ├── ShopApplication.java
    ├── orders/                        <-- Application module: orders
    │   ├── OrderManagement.java       <-- API at base package
    │   ├── internal/
    │   │   ├── OrderService.java
    │   │   └── OrderRepository.java
    │   └── events/
    │       ├── package-info.java
    │       └── OrderConfirmed.java
    ├── billing/                       <-- Application module: billing
    │   ├── package-info.java
    │   └── internal/
    │       └── OrderConfirmedListener.java
    └── notifications/                 <-- Application module: notifications
        └── internal/
            └── ConfirmationListener.java
```

With the layout above:

- `com.acme.shop.orders` is the **base package** of the Orders module.
- `com.acme.shop.orders.internal` and `com.acme.shop.orders.events` are **sub-packages** of the Orders module, not automatically independent application modules.
- `com.acme.shop.billing` and `com.acme.shop.notifications` are two sibling modules with separate boundaries.
- `com.acme.shop` holds the bootstrap class; by default it is not the `orders`, `billing`, or `notifications` module.

Note: this is the **default detection strategy**. Projects may customize module detection, use nested modules, or apply other conventions; in such cases, conclusions must rely on the actual `ApplicationModules` model rather than just looking at the directory tree.

### 3.1. The base package is the default API

For a typical **closed application module**, **public types** located directly in the base package are considered APIs for other modules to use. For example:

```java
package com.acme.shop.orders;

import java.util.UUID;

public interface OrderManagement {

    boolean isConfirmed(UUID orderId);
}
```

The Billing module can call this API if the dependency contract allows it:

```java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.OrderManagement;

class BillingPolicy {

    private final OrderManagement orders;

    BillingPolicy(OrderManagement orders) {
        this.orders = orders;
    }

    boolean canInvoice(java.util.UUID orderId) {
        return orders.isConfirmed(orderId);
    }
}
```

Exposing `OrderManagement` in the base package is an **architectural decision**. Do not place every bean in the base package out of convenience: public classes that accidentally appear there become part of the API that Spring Modulith treats as exposed.

### 3.2. Sub-packages are internal, even when classes are declared `public`

By default, types located in `orders.internal`, `orders.persistence`, `orders.service`, or **any other sub-package** are not considered part of the API merely because the package name sounds public.

```java
package com.acme.shop.orders.internal;

public interface OrderRepository {
    // Repository serving only Orders's implementation.
}
```

Other code inside the Orders module may need to see `OrderRepository`, so this type has to be `public`. That does not grant Billing permission to depend directly on the repository. Spring Modulith will detect the violation during architectural verification.

The package name `internal` is an easy-to-understand convention, yet **not a special Java keyword**; an `orders.data` package is also internal by default unless exposed via an appropriate mechanism.

## 4. Named interface: intentionally exposing a sub-package

Base package APIs work well when there are only a few public types. In larger systems, you may want to place event contracts in `orders.events` and synchronous APIs in `orders`.

In that case, declare a **named interface** so Spring Modulith knows `orders.events` is a package accessible from other modules.

### 4.1. Declaring `@NamedInterface` using `package-info.java`

Create the file:

```text
src/main/java/com/acme/shop/orders/events/package-info.java
```

Contents:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

As a result, public types exposed in the `orders.events` package belong to the named interface with logical name `events` of the `orders` module.

Example event contract:

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

The Billing module can now import `com.acme.shop.orders.events.OrderConfirmed` **through the exposed contract**, while still having no access to `orders.internal.OrderRepository` under normal module rules.

### 4.2. The difference between a package named `api` and an actual API

Naming a sub-package `orders.api` **is not enough to automatically allow other modules to access it** under the default strategy. If you want to use `orders.api`, declare a named interface:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.orders.api;
```

Similarly, `orders.events` does not automatically become public just because it contains `OrderConfirmed`. The rule to remember is: **the base package is public by default; sub-packages must be explicitly exported when you want to share them**.

> Note: Spring Modulith also supports additional ways to recognize named interfaces, such as annotating a metadata type with `@PackageInfo` or using a custom detection strategy. Examples in this lesson use `package-info.java` because it aligns closely with Java conventions and is easy to check and apply.

### 4.3. When should multiple named interfaces be created?

Contracts can be separated by purpose:

```text
orders/
├── OrderManagement.java           # Synchronous API at base package
├── events/
│   ├── package-info.java          # @NamedInterface("events")
│   ├── OrderConfirmed.java
│   └── OrderCancelled.java
├── spi/
│   ├── package-info.java          # @NamedInterface("spi")
│   └── OrderFraudCheck.java
└── internal/
    ├── OrderService.java
    └── OrderRepository.java
```

In this design, a module can be permitted to receive only **events** without having permission to call other APIs or SPIs. That is especially useful when you want event consumers to have minimal dependencies.

There is no need to create a named interface for every small package. Only export a group of types that the module genuinely commits to as a **stable contract** for the rest of the modules.

## 5. `allowedDependencies`: restricting what a consuming module may depend on

Orders exposing `orders.events` means that package **can** be used across module boundaries. However, Billing can proactively apply a stricter policy: **Billing is only allowed to depend on Orders's event contract**.

Place metadata in `billing/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.billing;
```

Here:

- `orders` is the **logical name** of the target application module in the default model.
- `events` is the named interface name declared on `orders.events`.
- `::` combines **module ID** and **named interface**.
- The rule is declared **on the consuming module Billing**, not on the publisher Orders.

This allows Billing to reference `orders.events.OrderConfirmed`, while disallowing Billing from referencing `orders.OrderManagement` even though it sits in Orders's default API. If Billing needs both the base package API and events, both must be allowed:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = { "orders", "orders::events" }
)
package com.acme.shop.billing;
```

### 5.1. Common syntax patterns

| Declaration in the consuming module | Permitted access to module `orders` |
|---|---|
| `allowedDependencies` not configured | Does not restrict **target modules** via an allowlist; must still obey API/named interface boundaries |
| `"orders"` | Only the default API in Orders's base package |
| `"orders::events"` | Only the `events` named interface of Orders |
| `{ "orders", "orders::events" }` | Base package API and `events` named interface |
| `"orders::*"` | Explicitly declared named interfaces of Orders; **excludes** the base package API |
| `"orders::**"` | Base package API and all declared named interfaces of Orders |
| `allowedDependencies = {}` | Disallows dependencies on other application modules via this allowlist; code outside module scope may still be used under general rules |

**Be careful with wildcards:** `*` and `**` have different semantics; neither turns unexported internal packages into APIs in a closed module.

If a module's logical name is customized (such as via `@ApplicationModule(id = "...")` or a custom naming strategy), `allowedDependencies` strings must reference **the exact name in the module model**, rather than guessing from folder names.

### 5.2. `allowedDependencies` cannot grant access to internal packages

The following is **invalid** under closed-module boundaries:

```java
// billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders"
)
package com.acme.shop.billing;
```

```java
// billing/internal/WrongBillingService.java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.internal.OrderRepository; // Boundary violation.
```

`"orders"` only permits Billing to depend on Orders's **default API**. It is not a "free pass" to call every class inside the Orders module.

## 6. Complete example: Orders publishes an event, Billing listens to the public contract

The goal is organizing communication via application events so Billing reacts after an order is confirmed, without directly depending on Orders's internal services or repositories.

### 6.1. Desired structure and relationships

```mermaid
flowchart LR
    subgraph O["Module orders"]
        P["internal.OrderService"]
        E["events.OrderConfirmed\n@NamedInterface(events)"]
        R["internal.OrderRepository"]
        P --> R
        P --> E
    end
    subgraph B["Module billing"]
        L["internal.OrderConfirmedListener"]
        I["internal.InvoiceService"]
        L --> I
    end
    E -->|"allowedDependencies: orders::events"| L
```

The arrows show **code/contract dependency relationships**; they do not assert that the listener runs synchronously or that the event has been persisted durably.

### 6.2. Publisher in Orders's implementation

```java
package com.acme.shop.orders.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(
            OrderRepository orders,
            ApplicationEventPublisher publisher,
            Clock clock
    ) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm(); // Check invariants and transition to valid state.

        publisher.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock)
        ));
    }
}
```

Assume `Order` is a managed entity and `Order.confirm()` only permits valid state transitions. In a real application, clarify repeated confirmations: if no new business event occurred, do not arbitrarily emit a new `OrderConfirmed`.

Orders is allowed to use both `orders.internal` and `orders.events` because they are **within the same module**. Public exposure restrictions between modules do not prevent internal code inside the same module from collaborating.

### 6.3. Billing may reference only the event contract

```java
// src/main/java/com/acme/shop/billing/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.acme.shop.billing;
```

```java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.events.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderConfirmedListener {

    private final InvoiceService invoices;

    OrderConfirmedListener(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        invoices.createIfAbsent(event.orderId(), event.eventId());
    }
}
```

This code only needs to know `OrderConfirmed`. Billing manages its own repository, transactions, and invoicing rules; Orders does not inject Billing's `InvoiceService`.

`@ApplicationModuleListener` is a Spring Modulith convenience combining a transaction-bound listener, asynchronous execution, and a fresh transaction for the listener. Proper async configuration is needed, such as `@EnableAsync` with a resource-bounded executor. This is a **choice about execution timing and transactions**, separate from the rule of "which packages are allowed to be imported".

### 6.4. Post-commit processing outcome and reliability

```mermaid
sequenceDiagram
    participant C as Client
    participant O as Orders
    participant T as Source transaction
    participant B as Billing listener
    participant DB as Billing DB
    C->>O: confirm(orderId)
    O->>T: Update Order state and publish OrderConfirmed
    T-->>O: Commit succeeded
    O-->>B: Event via orders::events contract
    B->>DB: Create invoice (separate transaction)
    DB-->>B: Commit invoice
    O-->>C: Request result
```

The diagram shows the logical relationship; response timing and when the async listener actually completes may vary by configuration.

Exporting the package allows **consumers to see the event type**, yet **does not guarantee** the event is redelivered on failure. If durability is required, the application must configure the **Event Publication Registry** with an appropriate publication store and recovery/retry policy. Listeners must be **idempotent**, for example having a unique constraint on `orderId` when each order may have at most one invoice. All delivery, post-commit, and observability mechanisms must be tested separately.

## 7. Verifying boundaries with `ApplicationModules.verify()`

Spring Modulith provides an application module model extracted from source code. Boundary verification does not require running the full application with all business setups; you can write an architectural test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTests {

    @Test
    void enforcesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

In the default configuration, this check detects key categories of issues:

1. **Cyclic dependencies between application modules**, such as Orders depending on Billing while Billing also depends on Orders.
2. **Unauthorized access to an internal package** of a closed module, even when the class is declared `public`.
3. **Dependencies outside the `allowedDependencies` list** when a module has declared an allowlist.

Example of an invalid change:

```java
package com.acme.shop.billing.internal;

import com.acme.shop.orders.internal.OrderRepository;

class BadInvoiceService {

    private final OrderRepository orders;

    BadInvoiceService(OrderRepository orders) {
        this.orders = orders;
    }
}
```

The `BadInvoiceService` class is valid Java if `OrderRepository` is public, yet **violates Spring Modulith rules**. An architectural test like the one above will report the violation; there is no need to wait until a business flow hits a runtime failure.

### 7.1. Verify both publisher and consumer sides

With the Orders/Billing example, verify in both directions:

| Place to check | What to verify |
|---|---|
| Orders | `OrderConfirmed` sits in a package exposed via `@NamedInterface("events")` |
| Billing | `allowedDependencies` permits exactly `orders::events` |
| Billing | Does not import `orders.internal.*`, or internal entities/repositories/services of Orders |
| Orders | Does not directly call `billing.internal.InvoiceService` just to trigger a reaction |
| Whole application | No module dependency cycles introduced by new changes |
| Listener | Receives the right event type and executes correct business logic within its own module |

**Limitations:** `verify()` checks architectural dependencies in code recognized by the tool; it does not replace testing transactions, event delivery, databases, or tracing. Dynamic access via reflection, string-based class names, or SQL hitting another module's tables directly also require separate governance rules.

## 8. Open modules and their impact on accessible packages

By default, an application module is **closed**: only types exposed from the base package and named interfaces may be referenced by external modules.

Spring Modulith supports **open application modules** for legacy migration scenarios, where many internal packages are already deeply depended upon by other modules:

```java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.orders;
```

Under open module semantics, referencing internal types from other modules is essentially allowed during verification; many types in sub-packages become part of the unnamed interface, except types already belonging to explicitly declared named interfaces.

This is an aid for **gradual migration** of legacy architecture, not a default way to design good boundaries:

| Closed module | Open module |
|---|---|
| Clearly separates API from internals | Relaxes access restrictions to internals |
| Catches external modules importing internal types | Permits many unseparated dependencies |
| Good for stabilized module models | Suitable while migrating legacy systems |
| Reduces risk of sprawling dependencies | Risks prolonging coupling without a narrowing plan |

In a new event-driven system, prefer **closed modules + small APIs + named interfaces**. If you must use an open module, document which dependencies need replacement and gradually return the module to closed status.

## 9. Event contracts are APIs: payload choices must respect boundaries

When an event is shared via a named interface, **every type appearing in its public signature** must also be valid for consumers to use and must not leak internal details.

### 9.1. Violation example from leaking entities

Suppose Orders has an internal entity:

```java
package com.acme.shop.orders.internal;

public class OrderEntity {
    // Internal JPA mapping of Orders.
}
```

Do not design the public contract like this:

```java
package com.acme.shop.orders.events;

import com.acme.shop.orders.internal.OrderEntity;

public record OrderConfirmed(OrderEntity order) {}
```

Even though `OrderConfirmed` sits in a named interface, its payload contains an internal `OrderEntity`. Consumers are forced to know unexposed details, creating coupling to JPA mappings, lazy loading, serialization, and mutations in the source module.

A more appropriate contract:

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

If Billing needs more data at the time an order is confirmed, you can expose an **immutable value object or snapshot** within the allowed API. Weigh data sensitivity, event size, versioning, and handling of older persisted publications.

### 9.2. Do not use events to bypass ownership rules

Billing merely receiving `OrderConfirmed` **does not grant it authority** to update the Orders table directly. Billing can write invoices under Billing's ownership, call an exposed Orders API if allowed, or publish its own event such as `InvoiceIssued`.

Each module remains responsible for its own **data and state invariants**. Events only reduce direct coupling to target services and convey explicit business facts.

## 10. Separating import permissions from execution permissions

An accessible package does not mean:

- Anyone has permission to call an API from a **user security** perspective.
- Calling the API at any time is valid under **business rules**.
- A listener can open transactions, send emails, or write data without considering **reliability**.
- Events are distributed to another process; `ApplicationEventPublisher` is primarily an event mechanism **within the same Spring application**.
- A consuming module's dependency on an exposed API automatically fits every architectural pattern.

For example: Billing being allowed to import `OrderConfirmed` means Billing receives the right **event contract**. It still must handle errors, rollbacks, retries, and idempotency under Billing's responsibility. With `@ApplicationModuleListener`, reactions typically run after the publisher commits, in a separate transaction, and may arrive with delay; **eventual consistency** must be modeled.

## 11. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "If a class is `public`, other modules can use it" | Java may allow the import, yet Spring Modulith can flag it as referencing an internal package |
| "Only packages named `internal` are restricted" | Every unexported sub-package is internal under closed-module conventions |
| "Naming it `orders.api` makes it public automatically" | A named interface must be declared or detected via corresponding configuration |
| "`@NamedInterface` opens the entire module" | It exposes only the selected interface slice; other internal packages remain restricted |
| "`allowedDependencies = "orders"` permits calling internal repositories" | Only permits depending on Orders's default API |
| "`orders::events` implicitly permits `orders.OrderManagement`" | A specific named interface does not automatically include the base package API |
| "`orders::*` includes the default API" | `*` covers only declared named interfaces; `**` includes the default API as well |
| "`ApplicationModules.verify()` makes the Java compiler reject bad imports" | Architectural checks execute during verify/test runs; Java may still compile |
| "Once using events, dependency governance is unnecessary" | Consumers still depend on event types and payload semantics |
| "Exporting an event guarantees reliable delivery" | Reliability requires transactions, registry/retries, idempotency, and dedicated tests |
| "Open modules are the easiest way to ignore boundaries" | Opening a module weakens control and should have a plan to narrow back during migration |

## 12. Workflow for designing accessible packages for a module

When adding an interaction between Orders and Billing, you can follow this workflow:

1. **Determine business ownership:** Orders decides when an order is confirmed; Billing decides how invoices are created.
2. **Determine communication type:** if Billing needs to know a fact occurred, use `OrderConfirmed`; if an immediate answer is needed, consider an exposed synchronous API.
3. **Design the contract:** choose data types, semantics, IDs, and required snapshots; avoid internal entities/repositories.
4. **Choose public placement:** put small contracts in the base package or in a sub-package exported via `@NamedInterface`.
5. **Declare consumer permissions:** use `allowedDependencies` if you want to restrict the consuming module to specific APIs.
6. **Write publisher/listener:** the publisher owns the source event; the listener owns the receiving module's actions and data.
7. **Verify:** run `ApplicationModules.verify()`, and add tests for the publisher, post-commit listener, and retries/idempotency based on criticality.
8. **Document the contract:** document which module publishes, who receives, what data is shared, and the error-handling policy.

This workflow helps modules evolve more independently and reduces the risk of accidentally coupling to each other's implementations.

## 13. Hands-on exercise: fixing a boundary-violating dependency

**Context:** a Spring Boot + Spring Modulith project has three modules:

```text
com.acme.shop
├── orders
│   ├── OrderManagement.java
│   ├── events
│   │   └── OrderConfirmed.java
│   └── internal
│       ├── OrderEntity.java
│       └── OrderRepository.java
├── billing
│   ├── package-info.java
│   └── internal
│       └── BillingService.java
└── notifications
    └── internal
        └── NotificationService.java
```

Currently `BillingService` injects `orders.internal.OrderRepository` to fetch confirmed orders itself; `Notifications` also reads `OrderEntity` directly.

**Implementation requirements:**

1. Write `orders.events/package-info.java` with `@NamedInterface("events")`.
2. Define `OrderConfirmed(eventId, orderId, occurredAt)` as a `public record` in the `orders.events` package.
3. Have Orders publish the event after transitioning to a valid confirmed state inside a transaction.
4. Restrict Billing to depend only on `orders::events` using `@ApplicationModule(allowedDependencies = "orders::events")`.
5. Create a Billing listener receiving `OrderConfirmed` without importing Orders's repository/entity.
6. Switch Notifications to receive the exposed event contract and remove internal entity imports.
7. Write a test calling `ApplicationModules.of(ShopApplication.class).verify()`.
8. Write integration tests verifying the listener does not react when the Orders transaction rolls back; when commit succeeds, Billing creates an invoice and reprocessing the event does not create duplicates.

**Acceptance criteria:**

| Criterion | How to verify |
|---|---|
| `orders.internal` is not imported by external modules | Code inspection and `ApplicationModules.verify()` |
| Event lives inside an exposed named interface | Check `orders.events/package-info.java` and the module model |
| Billing depends only on `orders::events` | Check module metadata and architecture test |
| Orders does not directly call Billing implementations | Check Orders imports/injections |
| Listener reacts properly after commit | Integration test with real transaction commit/rollback |
| Retries do not create duplicate invoices | Idempotency test and unique constraint |

**Deliberate failure test:** After tests pass, add an `import com.acme.shop.orders.internal.OrderRepository;` in the Billing module and re-run `ModuleBoundaryTests`. The architecture test must detect the violation. Remove the invalid import, re-run, and confirm a valid pass.

### Self-check questions

1. Why can a `public class` still be treated as internal by Spring Modulith?
2. How are the base package and sub-packages of a closed application module treated differently?
3. Why does the `orders.events` package need `@NamedInterface` even though `OrderConfirmed` is `public`?
4. How does `allowedDependencies = "orders::events"` differ from `allowedDependencies = "orders"`?
5. How do `orders::*` and `orders::**` differ?
6. Why does putting an internal `OrderEntity` into a public event's payload weaken module boundaries?
7. What can `ApplicationModules.verify()` verify, and which tests does it not replace?
8. How should a team migrating a legacy system with open modules plan to close boundaries?

## 14. Takeaways

In **Spring Modulith**, a standard application module exposes its API in its **base package**. **Sub-packages** of a closed module are internal details unless exported using **`@NamedInterface`**. Consuming modules can use **`@ApplicationModule(allowedDependencies = ...)`** to further restrict which contracts they may reference, and **`ApplicationModules.verify()`** verifies those rules at the architectural level.

With **application events**, place event contracts in an exposed package, keep implementation repositories/entities internal, and let each module manage its own data. Package rules solve **dependency boundaries**; post-commit processing, the Event Publication Registry, retries, idempotency, and observability solve the **timing and reliability** aspects of inter-module communication.

### References

- [Spring Modulith — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): default module base package, internal subpackages, named interfaces, explicit dependencies, and open modules.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): checking cyclic dependencies, internal package access, and `allowedDependencies` via `ApplicationModules.verify()`.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): application events, transactional listeners, `@ApplicationModuleListener`, and the event publication registry.
