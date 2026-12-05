# Module Base Package and Sub-packages

A Spring Boot application typically has dozens of packages: `order`, `order.internal`, `order.internal.persistence`, `inventory`, `inventory.events`, and so on. Looking only at package names makes it easy to mistakenly assume each package is an independent module, or think every `public` class can be used by other modules. **Spring Modulith uses the _module base package_ as the starting point of a module boundary; regular sub-packages belong to the same module and are treated as internal.**

This lesson belongs to the **Module Model** chapter in **SPRING_MODULITH_VERIFICATION_TESTING**. Mastering the relationship between base packages and sub-packages helps you verify architecture with `ApplicationModules`, design allowed dependencies, choose the right `@ApplicationModuleTest` scope, and protect source code with CI quality gates. Subsequent sections on event, database, and integration testing all require knowing which components belong to which module.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the application root package, a module's **base package**, and a module's **sub-packages**.
2. Explain why `order.internal.persistence` still belongs to the `order` module under default configuration.
3. Identify the default exposed API and internal parts of an application module.
4. Use `@NamedInterface` when you genuinely want to expose an API inside a sub-package.
5. Use `ApplicationModules.of(...).verify()` to detect cross-boundary references.
6. Organize packages so module, event, and data-access tests do not pull in invalid dependencies.

## 2. Three Package Levels to Distinguish

Suppose an ordering application has its main Spring Boot class in `com.example.store`:

```text
src/main/java/
└── com/example/store/
    ├── StoreApplication.java
    ├── order/
    │   ├── OrderFacade.java
    │   ├── OrderId.java
    │   ├── internal/
    │   │   ├── DefaultOrderFacade.java
    │   │   ├── domain/
    │   │   │   └── Order.java
    │   │   └── persistence/
    │   │       └── OrderRepository.java
    │   └── events/
    │       └── OrderPlaced.java
    ├── inventory/
    │   ├── InventoryQuery.java
    │   └── internal/
    │       ├── DefaultInventoryQuery.java
    │       └── InventoryRepository.java
    └── notification/
        ├── NotificationOperations.java
        └── internal/
            └── EmailNotificationSender.java
```

With the **default** module detection strategy, the hierarchy diagram is:

```mermaid
flowchart TB
    APP["Application root package<br/>com.example.store"]
    ORDER["Module base package<br/>com.example.store.order"]
    INV["Module base package<br/>com.example.store.inventory"]
    NOTI["Module base package<br/>com.example.store.notification"]
    OI["Sub-packages of order<br/>internal, internal.domain,<br/>internal.persistence, events"]
    II["Sub-packages of inventory<br/>internal"]
    NI["Sub-packages of notification<br/>internal"]
    APP --> ORDER
    APP --> INV
    APP --> NOTI
    ORDER --> OI
    INV --> II
    NOTI --> NI
```

| Level | Example | Meaning |
| --- | --- | --- |
| Application root package (*application root*) | `com.example.store` | Starting point when Spring Modulith searches for modules |
| Module base package | `com.example.store.order` | Starting boundary and default name of the `order` module |
| Module sub-package | `com.example.store.order.internal` | Still belongs to `order`; typically the internal part |
| Multi-level sub-package | `com.example.store.order.internal.persistence` | Still belongs to `order`; does not automatically become a new module |
| Peer module | `com.example.store.inventory` | Independent module alongside `order` |

**Key point:** Spring Modulith selects **direct sub-packages** under the package containing the application class as application modules by default. Therefore, `order`, `inventory`, and `notification` are three peer modules, whereas `order.internal` and `order.events` do not automatically turn into peer modules.

### Distinguish Source Root and Package Root

`src/main/java` is a source directory configured by Maven/Gradle; it is **not** a Java package. `com.example.store` is the package name declared in source files:

```java
package com.example.store;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {
}
```

If `StoreApplication` is placed in `com.example.store.bootstrap`, then when using `ApplicationModules.of(StoreApplication.class)`, the default starting point will be `bootstrap`. Sibling packages like `com.example.store.order` do not lie under that root. The location of the application class can directly affect module discovery results.

## 3. The Base Package Defines the Source Region Owned by a Module

An `ApplicationModule` does not represent just a single package; it manages a **package region** starting from the base package. For `order`, that region includes:

```text
com.example.store.order.OrderFacade                    -> order
com.example.store.order.OrderId                        -> order
com.example.store.order.internal.DefaultOrderFacade    -> order
com.example.store.order.internal.domain.Order          -> order
com.example.store.order.internal.persistence.OrderRepository -> order
com.example.store.order.events.OrderPlaced             -> order

com.example.store.inventory.InventoryQuery             -> inventory
```

Whether a class carries `@Service`, `@Entity`, `@Repository`, or no annotation **does not decide** which module it belongs to. The package containing the Java type is the primary information used to map that type into a module region under the chosen detection strategy.

This also means:

- `order.internal.domain.Order` still belongs to `order`, even when it is not a Spring bean.
- `order.internal.persistence.OrderRepository` still belongs to `order`, even though Spring Data generates its implementation at runtime.
- `order.events.OrderPlaced` still belongs to `order`, even though it is published to listeners in other modules.
- `inventory.internal.DefaultInventoryQuery` belongs to `inventory`, because it resides under `inventory`'s base package.

> **Note on package names:** `com.example.store.ordering` is not a sub-package of `com.example.store.order`. Determining parent/child relationships is based on dot-separated package name segments, not arbitrary string prefix matching.

### Modeling from ApplicationModules

A small test can confirm which base packages are recognized:

```java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ModulePackageModelTest {

    @Test
    void findsModulesAndTheirBasePackages() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        ApplicationModule order = modules.getModuleByName("order")
                .orElseThrow();

        assertEquals("com.example.store.order",
                order.getBasePackage().getName());
        assertTrue(modules.getModuleByName("inventory").isPresent());
        assertTrue(modules.getModuleByName("notification").isPresent());
    }

    @Test
    void mapsChildPackageToOwningModule() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        ApplicationModule owner = modules.getModuleForPackage(
                "com.example.store.order.internal.persistence"
        ).orElseThrow();

        assertEquals("com.example.store.order",
                owner.getBasePackage().getName());
    }
}
```

`getBasePackage()` returns the `JavaPackage` representation serving as the module's root; `getModuleForPackage(...)` helps look up the module owning a specific package. The assertions assume the project has the package structure shown in the diagram above.

## 4. The Base Package Is the Default Location for Exposing APIs

For **closed** application modules by default, Spring Modulith distinguishes:

1. **Default exposed API:** `public` Java types in the **base package**.
2. **Internal part:** types located in **sub-packages**, except groups intentionally declared as *named interfaces*.
3. **Additionally exposed API:** `public` types in sub-packages marked with an appropriate `@NamedInterface`.

For example, the `inventory` module exposes a query contract:

```java
// com/example/store/inventory/InventoryQuery.java
package com.example.store.inventory;

public interface InventoryQuery {
    boolean isAvailable(String sku);
}
```

The implementation of the same module is placed in a sub-package:

```java
// com/example/store/inventory/internal/DefaultInventoryQuery.java
package com.example.store.inventory.internal;

import com.example.store.inventory.InventoryQuery;
import org.springframework.stereotype.Service;

@Service
class DefaultInventoryQuery implements InventoryQuery {

    @Override
    public boolean isAvailable(String sku) {
        // Simple example; a real version would read stock data.
        return true;
    }
}
```

The `order` module calls the **contract** `InventoryQuery`:

```java
// com/example/store/order/internal/DefaultOrderFacade.java
package com.example.store.order.internal;

import com.example.store.inventory.InventoryQuery;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderFacade {

    private final InventoryQuery inventory;

    DefaultOrderFacade(InventoryQuery inventory) {
        this.inventory = inventory;
    }

    void checkBeforeOrdering(String sku) {
        if (!inventory.isAvailable(sku)) {
            throw new IllegalStateException("Product is out of stock");
        }
    }
}
```

Module-level dependency diagram:

```mermaid
flowchart LR
    ORDER["order<br/>Base: com.example.store.order"]
    INV["inventory<br/>Base: com.example.store.inventory"]
    ORDER -->|"InventoryQuery (API)"| INV
```

`DefaultOrderFacade` belongs to `order.internal`, yet its outgoing relationship creates **the edge `order → inventory`**. During analysis, Spring Modulith can recognize this reference as a dependency between the two modules.

### A Sub-package Is Not Exposed Merely by the `public` Keyword

Consider another class:

```java
// com/example/store/inventory/internal/InventoryRepository.java
package com.example.store.inventory.internal;

public interface InventoryRepository {
    int countAvailable(String sku);
}
```

In Java, the `public` keyword may allow the `order` module to import `InventoryRepository`. But in Spring Modulith's default closed model, `inventory.internal` **does not belong to the exposed API** of `inventory`. If `order` depends directly on `InventoryRepository`, `ApplicationModules.verify()` can report an internal type access violation.

| Java Type | Location | Java `public` | Module API by Default? |
| --- | --- | --- | --- |
| `inventory.InventoryQuery` | Base package | Yes | Yes |
| `inventory.internal.InventoryRepository` | Sub-package | Yes | No |
| `inventory.internal.DefaultInventoryQuery` | Sub-package | No | No |
| `order.OrderId` | Base package | Yes | Yes |
| `order.events.OrderPlaced` | Sub-package | Yes | No, until exposed via a named interface |

**Practical rule:** place interfaces or DTOs needed across modules in the base package, while keeping domain models, repositories, adapters, transactional services, and infrastructure details in sub-packages. The goal is for other modules to depend on **stable contracts**, rather than implementations that may change.

### Java package-private Is Not the Same as Spring Modulith Internal

Java access modifiers still apply as usual: a *package-private* class in `order` is only accessible by another class in the exact `order` package, **not** automatically accessible from `order.internal`. Java sub-packages are **different packages** regarding Java visibility.

Meanwhile, Spring Modulith's "internal" is a **boundary rule between application modules**. Two classes in different sub-packages of the same module can call each other if Java allows it; they are not treated as a cross-module dependency merely because they reside in two different packages.

## 5. Sub-package Names Do Not Automatically Grant Exposure

The following organization is very common:

```text
com.example.store.order/
├── api/
│   └── OrderOverview.java
├── domain/
│   └── Order.java
├── application/
│   └── OrderService.java
└── infrastructure/
    └── OrderJpaRepository.java
```

Under default Spring Modulith rules, **all four of these sub-packages lie within `order`'s internal region**. A package named `api` has no special meaning unless configured as an exposed interface.

There are two common ways to expose `OrderOverview`:

- **Option A:** move the `public OrderOverview` type up to the base package `com.example.store.order`.
- **Option B:** keep it in `com.example.store.order.api` and declare a *named interface* for this package.

The choice depends on the size of the API and how business contracts are grouped. For small APIs, placing them directly in the base package is usually straightforward. For multiple distinct API groups, named interfaces enable finer-grained management.

## 6. Exposing a Sub-package with @NamedInterface

Suppose the `order` module wants to expose the `OrderPlaced` event for `notification` or `billing` to handle. We keep the event in `order.events`:

```java
// com/example/store/order/events/OrderPlaced.java
package com.example.store.order.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId, String customerId) {
}
```

Declare this package as a named interface:

```java
// com/example/store/order/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.store.order.events;
```

From that point on, `order :: events` is a **named interface** belonging to the `order` module. It does not create a new module named `events`; the module owning `OrderPlaced` remains `order`.

If `notification` only needs events from `order`, you can allow just this named interface:

```java
// com/example/store/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: events"
)
package com.example.store.notification;
```

If `notification` also needs the API in `order`'s base package, declare both:

```java
// com/example/store/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"order", "order :: events"}
)
package com.example.store.notification;
```

The two `package-info.java` snippets for `notification` above illustrate **two alternative options**; in an actual project, keep only one version according to real needs.

| Allowed Declaration | Can Reference |
| --- | --- |
| `"order"` | Default API located in the `order` base package |
| `"order :: events"` | API belonging to the `events` named interface of `order` |
| `{"order", "order :: events"}` | Both API groups above |

Note that the two conditions are **independent**: the source module must be permitted to depend on the target API per `allowedDependencies` (if declared), and the target type must belong to a valid exposed API part. Merely adding `order` to `allowedDependencies` does not automatically grant access to `order.internal`.

### When an Event Is Published but the Type Is Not Yet Exposed

Spring can publish an event object at runtime, yet if a listener in another module **declares a parameter of the event type** like `OrderPlaced`, the listener's source code creates a static dependency on that type. When the type sits in `order.events`, validly referencing it under default boundary rules requires exposing the package via a named interface.

Example listener in the `notification` module:

```java
// com/example/store/notification/internal/OrderNotificationListener.java
package com.example.store.notification.internal;

import com.example.store.order.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    @EventListener
    void handle(OrderPlaced event) {
        // Sending a notification is an example; error handling, retries, and transactions
        // belong to separate event/integration tests.
    }
}
```

**A named interface solves type dependency permission**; it does not guarantee that the event listener is registered, that the event is published at the right time, or that the transaction succeeds. Those runtime properties require separate tests.

## 7. @ApplicationModule and allowedDependencies Restrict from the Calling Module Side

If the `order` module may only call `inventory`'s API, declare:

```java
// com/example/store/order/package-info.java
@org.springframework.modulith.ApplicationModule(
    displayName = "Order Management",
    allowedDependencies = "inventory"
)
package com.example.store.order;
```

This declaration sits at **the base package of `order`**, expressing rules for **outgoing dependencies from the `order` module**.

| Reference from `order` | Valid? | Explanation |
| --- | --- | --- |
| `inventory.InventoryQuery` | Yes | Module `inventory` is allowed; the type is in the base package API |
| `inventory.internal.InventoryRepository` | No | Accesses an internal type even though the target module is in the list |
| `notification.NotificationOperations` | No | Module `notification` is not permitted in `allowedDependencies` |
| `order.internal.domain.Order` | Yes if Java permits | Internal interaction within the same module, not a cross-boundary edge |

Declaring `@ApplicationModule` is not required for direct sub-packages to be recognized as modules under the default strategy. It is used when you want to describe or constrain a module more explicitly.

## 8. Verifying Package Boundaries with ApplicationModules.verify()

With default closed modules, the essential structural verification check is:

```java
package com.example.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureVerificationTest {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`verify()` analyzes relationships between Java types and checks them against the module model. Problem groups to watch for include:

1. **Accessing internal types from another module:** `order` imports `inventory.internal.InventoryRepository`.
2. **Not complying with the allowed dependencies list:** `order` calls `notification.NotificationOperations` while `allowedDependencies` only allows `inventory`.
3. **Cyclic dependencies between modules:** `order → inventory → order` prevents maintaining a clear dependency direction.

Intentionally violating example for the first case, assuming `InventoryRepository` is declared `public` so the code still compiles:

```java
// com/example/store/order/internal/BadOrderService.java
package com.example.store.order.internal;

import com.example.store.inventory.internal.InventoryRepository;

// Illustrates WRONG boundary: order directly accesses inventory's internal repository.
class BadOrderService {
    private final InventoryRepository inventoryRepository;

    BadOrderService(InventoryRepository inventoryRepository) {
        this.inventoryRepository = inventoryRepository;
    }
}
```

**How to fix:** replace the reference to the internal repository with a method on the `inventory.InventoryQuery` contract or an intentional API of the `inventory` module. Moving `InventoryRepository` into the base package just to make the test green would leak infrastructure details and weaken encapsulation.

### Internal Dependencies and Inter-Module Dependencies Are Two Different Things

```mermaid
flowchart LR
    subgraph O["Module order"]
        OA["order.OrderFacade"]
        OI["order.internal.DefaultOrderFacade"]
        OD["order.internal.domain.Order"]
        OI --> OA
        OI --> OD
    end
    subgraph I["Module inventory"]
        IA["inventory.InventoryQuery"]
        II["inventory.internal.InventoryRepository"]
    end
    OI -->|"allowed: API"| IA
    OI -.->|"invalid: internal"| II
```

Edges inside the `order` module do not cause a *cross-module* violation just because they traverse a sub-package. Only edges from `order` to `inventory` need to be checked against the exposed API and `allowedDependencies`.

> `verify()` is **code-based architectural verification**. It does not replace tests confirming business processing results, transactions, database migrations, or event delivery. Dependencies that appear only dynamically via reflection are also not necessarily fully visible to static analysis.

## 9. Organizing Packages to Keep @ApplicationModuleTest and Integration Tests Maintainable

Package boundaries directly affect what is considered a module when writing integration tests. For example, with `order`:

```text
src/main/java/com/example/store/order/
├── OrderFacade.java                       # Public contract
├── OrderId.java                           # Public return value
└── internal/
    ├── DefaultOrderFacade.java            # Internal Spring service
    ├── domain/Order.java                   # Business domain
    └── persistence/OrderRepository.java   # Internal repository

src/test/java/com/example/store/order/
└── OrderModuleIntegrationTest.java
```

A module integration test can start in a package belonging to `order`:

```java
package com.example.store.order;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleIntegrationTest {

    @Test
    void startsOrderModuleContext() {
        // Add business assertions once required data and beans are available.
    }
}
```

`@ApplicationModuleTest` relies on the module model to determine which part of the application to bootstrap. Depending on the bootstrap mode, if `order` needs beans from `inventory`, the test may need to mock dependency ports or be configured to load additional permitted modules. Either way, placing APIs in the base package and hiding repositories in sub-packages keeps test scope and responsibilities clear.

### Connection to Database Testing

When `order`'s repository resides in `order.internal.persistence`, it remains part of the `order` module. Module database tests can work through `OrderFacade` to inspect data state changes, while the `inventory` module must not access this repository directly.

**Avoid a design pitfall:** "To make integration testing convenient, let another module call the JPA repository directly." That creates cross-boundary coupling; prefer testing through the API of the module owning the data and using appropriate test fixtures.

### Connection to Event Testing

The event `order.events.OrderPlaced` is still owned by `order`, even though the listener belongs to `notification`. Event tests need to verify that the event is published and processed properly; declaring `@NamedInterface("events")` gives the listener code a valid architectural dependency on the event type.

Do not confuse two questions:

| Question | Tool/Property to Check |
| --- | --- |
| "Is the listener allowed to reference the `OrderPlaced` type?" | `ApplicationModules.verify()` and named interfaces |
| "Does the listener actually receive the event and handle transactions/retries properly?" | `@ApplicationModuleTest`, Spring Test, and appropriate event/integration checks |

### Adding Verification to CI

Create the `ArchitectureVerificationTest` test in the project's standard test suite. When the pipeline runs `mvn test` or `./gradlew test` depending on the build tool, the test invokes `verify()` and fails on invalid dependencies. If CI separates unit tests from integration tests, ensure the architectural test is in the **mandatory pre-merge** group.

You can add a step to export module structure documentation in the pipeline, yet documentation is for observation; **it is the verification running in CI** that acts as the guardrail blocking boundary-breaking changes.

## 10. Special Cases That Change How Sub-packages Are Interpreted

The rules above apply to **closed modules under the default detection strategy**. Spring Modulith has special mechanisms:

| Mechanism | What Changes? | What to Remember? |
| --- | --- | --- |
| `@NamedInterface` | One or more sub-packages are exposed as a named API | Still belongs to the parent module; does not create a new module |
| Open module (`Type.OPEN`) | Relaxes access restriction rules for the module's internals | Suits certain migration phases, but weakens encapsulation |
| Nested application module | A sub-package region is declared as a nested module | Does not arise automatically from every sub-package |
| Explicit detection strategy | Module base packages are chosen based on explicit declarations | Cannot infer all modules solely from direct sub-packages |
| Custom `ApplicationModuleDetectionStrategy` | The project actively selects which `JavaPackage`s act as base packages | Must query the actual model to identify the owning module |
| Multiple application roots | Modules can be discovered under additional root packages | Must inspect starting-point configuration rather than assuming a single root |

For example, an open module can be declared at its base package:

```java
// com/example/store/order/package-info.java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.example.store.order;
```

Opening a module must be an **intentional architectural decision**. Do not use it merely as a quick workaround for an internal access error in `verify()`: doing so blurs contracts between modules and widens the blast radius of regression-prone changes.

### When a Sub-package Becomes a Nested Module

In projects configured with nested application modules, `order.fulfillment` can be treated as a nested module with its own boundary, depending on the Spring Modulith version and declaration. In that case, a type in `order.fulfillment.internal` should not be guessed by the rule "always belongs to the outermost module `order`".

**Reliable validation method:** build `ApplicationModules` in code and look up the module owning the package or type. The project's configured model is the authoritative source for dependency analysis rather than relying purely on folder diagrams.

## 11. Practice Scenario

Given the application:

```text
com.acme.travel
├── TravelApplication.java
├── booking/
│   ├── BookingOperations.java
│   ├── api/
│   │   └── BookingSummary.java
│   └── internal/
│       ├── BookingService.java
│       └── persistence/
│           └── BookingRepository.java
├── payment/
│   ├── PaymentGateway.java
│   └── internal/
│       └── PaymentGatewayAdapter.java
└── email/
    ├── EmailOperations.java
    └── internal/
        └── SmtpSender.java
```

Assume default detection is used, the named types in the diagram are `public`, modules are closed, and there are no named interfaces yet.

**Questions**

1. How many application modules are there? What is the base package of each module?
2. Which module does `booking.internal.persistence.BookingRepository` belong to? Can `payment` import it directly?
3. Is `booking.api.BookingSummary` already exposed to the `email` module? Name two valid ways to expose it.
4. `booking.internal.BookingService` calls `payment.PaymentGateway`. What is the direction of the dependency edge between the modules?
5. If `booking` only declares `allowedDependencies = "payment"`, can it call `email.EmailOperations`?
6. If you want a listener in `email` to receive the `BookingConfirmed` event from `booking.events`, how should the API package be organized?

**Suggested Answers**

1. Three modules: `booking` at `com.acme.travel.booking`; `payment` at `com.acme.travel.payment`; `email` at `com.acme.travel.email`.
2. `BookingRepository` belongs to `booking`. `payment` cannot access it from outside because it is an internal type, regardless of whether Java allows importing it.
3. Not yet. You can move `BookingSummary` up to the `booking` base package, or mark `booking.api` as a named interface and declare a dependency on that named interface if `allowedDependencies` restrictions exist.
4. `booking → payment`, because the source of the reference belongs to `booking` and the target type belongs to `payment`.
5. No. The rule restricts permitted target modules from `booking`, and `email` is not in the list.
6. Create `booking.events.BookingConfirmed` as a `public` type and annotate `booking.events` with `@NamedInterface("events")`; if `email` declares dependency restrictions, allow `booking :: events`.

**Extension test:** Move `PaymentGatewayAdapter` from `payment.internal` to `payment.internal.adapters.stripe`. Does the number of application modules under default detection change? **No**: this is still a sub-package belonging to the `payment` base package.

## 12. Checklist When Reviewing Package Changes

- Identify the package containing the application class and the base packages actually discovered.
- Ensure each base package corresponds to a clear business responsibility.
- Place contracts intended for cross-module use in the base package or an intentional named interface.
- Keep internal domain models, JPA repositories, adapters, and implementations in appropriate sub-packages.
- Do not assume every `public` class or package named `api` or `events` is automatically a module's public API.
- Check dependency directions between modules and `allowedDependencies` when changing code.
- Run `ApplicationModules.of(...).verify()` in CI to catch internal access, cyclic dependencies, or unlisted dependencies.
- Use `@ApplicationModuleTest` and additional database/event tests to confirm module runtime behavior.

**Remember:** **The base package establishes the ownership boundary of an application module; sub-packages are typically where internal implementation lives.** `public` types in the base package form the default API, while APIs placed in sub-packages must be intentionally exposed with named interfaces. When this structure is preserved, `ApplicationModules.verify()` can protect boundaries right from development time and in CI.

## References

- [Spring Modulith Reference — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith API — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
