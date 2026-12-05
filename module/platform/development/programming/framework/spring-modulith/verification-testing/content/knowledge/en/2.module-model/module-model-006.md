# Internal Packages and Accessible Packages

When developing a modular Spring Boot application, classes typically run inside the same process and project, and can still `import` one another under Java's `public` rules. However, **successful compilation does not prove a dependency is architecturally valid**. If the `orders` module directly accesses `catalog`'s repository, changes to `catalog`'s storage structure can break `orders`, even though the two modules have distinct responsibilities.

Spring Modulith solves this problem by distinguishing **APIs allowed to be used from outside the module** from **internal implementation**. It also lets each module explicitly declare **which modules or named interfaces it is permitted to depend on**. These rules are verified using `ApplicationModules.verify()`.

This lesson belongs to the **Module Model** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Understanding access boundaries is the foundation for practicing `@ApplicationModuleTest`, event and database testing, and establishing CI quality gates to prevent invalid dependencies and regressions.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Identify which class belongs to which module, which classes are API, and which are internal.
2. Distinguish Java access permissions from access permissions enforced by Spring Modulith boundaries.
3. Explain why sub-packages are considered internal by default, even when classes inside them are declared `public`.
4. Declare `@NamedInterface` when you want to intentionally expose a sub-package.
5. Use `@ApplicationModule(allowedDependencies = ...)` to restrict which modules a module may depend on.
6. Verify valid access, unlisted dependencies, and cycles with an architectural test in CI.
7. Keep event, database, and integration tests going through module contracts instead of directly accessing implementation details.

## 2. Running Example: catalog, orders, and shipping

Suppose a retail application places its main Spring Boot class in `com.acme.shop`, with three business modules underneath:

```text
src/main/java/
└── com/acme/shop/
    ├── ShopApplication.java
    ├── catalog/
    │   ├── StockAvailability.java
    │   ├── ProductView.java
    │   └── internal/
    │       ├── DefaultStockAvailability.java
    │       └── persistence/
    │           ├── StockEntity.java
    │           └── StockRepository.java
    ├── orders/
    │   ├── OrderId.java
    │   ├── OrderOperations.java
    │   ├── events/
    │   │   ├── package-info.java
    │   │   └── OrderSubmitted.java
    │   └── internal/
    │       ├── DefaultOrderOperations.java
    │       └── OrderRepository.java
    └── shipping/
        ├── ShippingOperations.java
        └── internal/
            └── OrderSubmittedListener.java
```

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

With Spring Modulith's **default detection strategy**:

- `com.acme.shop.catalog` is the base package of the `catalog` module.
- `com.acme.shop.orders` is the base package of the `orders` module.
- `com.acme.shop.shipping` is the base package of the `shipping` module.
- Deeper packages like `catalog.internal.persistence` or `orders.events` **still belong to their parent module** and do not automatically become separate modules.

```mermaid
flowchart TB
    APP["Application root<br/>com.acme.shop"]
    C["Module catalog"]
    O["Module orders"]
    S["Module shipping"]
    CI["catalog.internal<br/>catalog.internal.persistence"]
    OI["orders.internal<br/>orders.events"]
    SI["shipping.internal"]
    APP --> C
    APP --> O
    APP --> S
    C --> CI
    O --> OI
    S --> SI
```

The arrows above **only represent package structure**, not dependency relationships between modules.

### Ownership Scope: Inside and Outside a Module

| Type | Owning Module | Location | Typical Role |
| --- | --- | --- | --- |
| `catalog.StockAvailability` | `catalog` | Base package | API contract |
| `catalog.ProductView` | `catalog` | Base package | Public DTO |
| `catalog.internal.DefaultStockAvailability` | `catalog` | Sub-package | Implementation |
| `catalog.internal.persistence.StockRepository` | `catalog` | Multi-level sub-package | Internal repository |
| `orders.OrderOperations` | `orders` | Base package | API contract |
| `orders.events.OrderSubmitted` | `orders` | Sub-package | Event, exposable via named interface |
| `shipping.internal.OrderSubmittedListener` | `shipping` | Sub-package | Internal event listener |

"Internal" in this model does not mean the class cannot be `public`. It means **other modules are not allowed to depend directly on this type** under the default closed module rules.

## 3. Two Layers of Access Control

There are two layers of rules to check:

| Layer | Enforced By | Question |
| --- | --- | --- |
| **Java language** | Compiler and Java access control | "Can a type/method be referenced from this package?" |
| **Spring Modulith architecture** | `ApplicationModules` model and verification | "Is a module allowed to depend on a type belonging to another module?" |

For example:

```java
// com/acme/shop/catalog/internal/persistence/StockRepository.java
package com.acme.shop.catalog.internal.persistence;

public interface StockRepository {
    long countAvailable(String sku);
}
```

A class in `orders` can `import` this interface under **Java rules**, because `StockRepository` is declared `public`. However, because the interface resides in `catalog.internal.persistence`, it is **internal to the `catalog` module**. Spring Modulith treats a direct reference from `orders` to this type as a boundary violation of a closed module.

Conversely, a class without the `public` modifier in `catalog.internal` cannot be accessed by a class in `catalog.internal.persistence` merely because both belong to the same application module. Those are **two different Java packages**; Java's package-private access rules still apply.

### Is the Package Name `internal` Mandatory?

**No.** Names like `internal`, `domain`, `application`, `persistence`, and `adapter` are just common organizational conventions. Under the default closed model, **every sub-package** of a module is treated as internal unless explicitly exposed appropriately. For instance, `catalog.jpa` or `catalog.services` are still internal packages.

Likewise, naming a sub-package `catalog.api` **does not automatically make it a public API** of the module.

## 4. Default Public API: `public` Types in the Base Package

In a closed application module under standard detection, `public` types in the **base package** form the default public API. This is the right place for stable contracts used across modules:

```java
// com/acme/shop/catalog/StockAvailability.java
package com.acme.shop.catalog;

public interface StockAvailability {
    boolean canReserve(String sku, int quantity);
}
```

The `catalog` module can implement this contract in a sub-package:

```java
// com/acme/shop/catalog/internal/DefaultStockAvailability.java
package com.acme.shop.catalog.internal;

import com.acme.shop.catalog.StockAvailability;
import org.springframework.stereotype.Service;

@Service
class DefaultStockAvailability implements StockAvailability {

    @Override
    public boolean canReserve(String sku, int quantity) {
        // Abbreviated example; a real system would read consistent stock data.
        return quantity > 0;
    }
}
```

Another module only needs to know `StockAvailability`, without importing `DefaultStockAvailability` or `StockRepository`. This rule lets you change query/storage technology inside `catalog` with minimal impact on consuming modules.

### Which Types Should Go into the Public API?

| Type Category | Where Is It Typically Placed? | Why? |
| --- | --- | --- |
| Cross-module business interfaces | Base package | Controlled contract evolution |
| Public result DTOs/records | Base package or named interface | Avoids leaking internal entities |
| Events for other modules to listen to | Base package or `events` named interface | Consumers can reference valid event types |
| Implementing Spring services | Sub-package such as `internal` | Other modules depend only on the contract |
| JPA entities, repositories, adapters | Sub-package | Implementation details subject to change |
| Internal-only helpers, mappers, rules | Sub-package | Avoids unnecessary API surface |

This is a **design guideline**, not a requirement that every interface or record be public. Types used only within the module should remain internal to minimize the dependency surface.

## 5. Example of a Valid Dependency Through the API

The `orders` module has an order placement API:

```java
// com/acme/shop/orders/OrderId.java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderId(UUID value) {
}
```

```java
// com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

public interface OrderOperations {
    OrderId submit(String sku, int quantity);
}
```

The internal implementation of `orders` uses the API exposed by `catalog`:

```java
// com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.StockAvailability;
import com.acme.shop.orders.OrderId;
import com.acme.shop.orders.OrderOperations;
import org.springframework.stereotype.Service;
import java.util.UUID;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final StockAvailability stock;

    DefaultOrderOperations(StockAvailability stock) {
        this.stock = stock;
    }

    @Override
    public OrderId submit(String sku, int quantity) {
        if (!stock.canReserve(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock");
        }

        // Illustrates module boundaries: order saving or stock deduction is omitted.
        return new OrderId(UUID.randomUUID());
    }
}
```

Spring Modulith derives the dependency edge between the two modules:

```mermaid
flowchart LR
    O["orders<br/>DefaultOrderOperations"]
    C["catalog<br/>StockAvailability"]
    O -->|"calls exposed API"| C
```

This is a directed dependency **`orders → catalog`**. Inside the `orders` module, `DefaultOrderOperations` can reference internal classes of `orders` without creating a cross-module edge; only references to `catalog` are evaluated against `catalog`'s boundaries.

## 6. Violation Example: Accessing Another Module's Internal Package

The following is an **intentionally architecturally wrong example**, assuming `StockRepository` is `public` so Java allows importing it:

```java
// com/acme/shop/orders/internal/BadOrderService.java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.internal.persistence.StockRepository;

class BadOrderService {

    private final StockRepository stockRepository;

    BadOrderService(StockRepository stockRepository) {
        this.stockRepository = stockRepository;
    }
}
```

Because `StockRepository` belongs to `catalog.internal.persistence`, `ApplicationModules.verify()` detects that `orders` is depending on an **unexposed** part of `catalog`.

**Proper fix:** keep `StockRepository` inside `catalog` and add the required operation to `StockAvailability` or a dedicated API contract. The `orders` module uses that contract; storage remains `catalog`'s responsibility.

If you simply move `StockRepository` to the base package to make the test pass, you can accidentally turn persistence details into a long-term API, increasing coupling and regression surface.

## 7. Accessible Packages: Exposing Part of a Sub-package

Sometimes a module needs to divide its API into clear groups. For example, the `orders` module wants to make events in `orders.events` public while keeping `orders.internal` internal. In that case, use a **named interface**.

```java
// com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Place the `public` event in that package:

```java
// com/acme/shop/orders/events/OrderSubmitted.java
package com.acme.shop.orders.events;

import java.util.UUID;

public record OrderSubmitted(UUID orderId, String sku) {
}
```

`@NamedInterface("events")` declares **a named exposed API group** of the `orders` module. The package `orders.events` **still belongs to `orders`**; it does not become an independent application module.

Later, `orders` can publish the event via `ApplicationEventPublisher`; the `shipping` module listens via `OrderSubmitted`. To express API consumption permissions accurately, `shipping` can declare:

```java
// com/acme/shop/shipping/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: events"
)
package com.acme.shop.shipping;
```

And the listener:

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
        // Illustrative example; shipping logic will be implemented separately.
        System.out.println("Preparing to ship order " + event.orderId());
    }
}
```

Now `shipping` is allowed to reference `orders`'s **`events` named interface**, yet still cannot import `orders.internal.OrderRepository`.

### A Sub-package Named `api` Can Still Be Internal

```text
com.acme.shop.catalog
├── StockAvailability.java         # Default API
├── api
│   └── CatalogPriceView.java       # Not yet module public API
└── internal
    └── StockRepository.java        # Internal
```

To expose `catalog.api` under the name `read-model`, declare:

```java
// com/acme/shop/catalog/api/package-info.java
@org.springframework.modulith.NamedInterface("read-model")
package com.acme.shop.catalog.api;
```

Other modules can then reference this API group if dependency rules permit it, for example with `catalog :: read-model` in `allowedDependencies`. The name used is **`read-model`**, not implicitly the package name `api`.

## 8. allowedDependencies: Which Modules Can the Source Module Depend On?

`@NamedInterface` answers the question: "**Which API part does the target module expose?**". `allowedDependencies` answers a different question: "**Which modules or named interfaces is the source module allowed to depend on?**".

For example, on the base package of the `orders` module:

```java
// com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

This states:

- `orders` may depend on the **default API** of the `catalog` module.
- If `orders` also references `shipping`'s API, that relationship violates the allowed list.
- `orders` **cannot** import types from `catalog.internal` merely because it is allowed to depend on `catalog`.
- Internal references between types within the same `orders` module are not outgoing dependencies that need to be listed.

For the `shipping` module above, `allowedDependencies = "orders :: events"` permits the `events` named interface. If `shipping` needs both `orders`'s default API and the events group, it can declare:

```java
// Alternative option for shipping's package-info.java.
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {"orders", "orders :: events"}
)
package com.acme.shop.shipping;
```

The two `shipping/package-info.java` examples are **mutually exclusive alternatives**. In a project, keep the single declaration that reflects actual needs.

### Access Decision Matrix

Assuming the same structure and annotations as the examples above:

| Source Module | Referenced Type | Architectural Outcome | Why? |
| --- | --- | --- | --- |
| `orders` | `catalog.StockAvailability` | **Valid** | Type is in default API; `catalog` is allowed |
| `orders` | `catalog.internal.persistence.StockRepository` | **Violation** | Internal type of `catalog` |
| `orders` | `shipping.ShippingOperations` | **Violation** | `shipping` is not in `orders`'s `allowedDependencies` |
| `shipping` | `orders.events.OrderSubmitted` | **Valid** | Type belongs to `orders :: events`, exposed and allowed |
| `shipping` | `orders.OrderOperations` | **Violation** if only `orders :: events` is allowed | No permission to use `orders`'s default API |
| `shipping` | `orders.internal.OrderRepository` | **Violation** | Internal type; allowing a module does not open internal access |
| `orders` | `orders.internal.OrderRepository` | **Potentially valid** | Same module; subject to Java access rules |

**Important:** the restriction rule is placed on **the calling module**. If you want `shipping` to use only `orders`'s events, declare it on `shipping`'s package, rather than putting that restriction on `orders` and expecting it to control every consumer.

### What If allowedDependencies Is Not Declared?

The default model does not have an explicit target module restriction list from this annotation. However, that **does not mean** you are free to import any class: API/internal boundaries and no-cycle rules between modules are still verified.

For projects desiring strict boundaries, intentionally declare `allowedDependencies` on key modules rather than letting unreviewed dependencies emerge.

## 9. Valid Dependency Graphs and Cyclic Dependencies

The running example has two relationships:

1. `orders → catalog` because the order service uses the stock API.
2. `shipping → orders` because the listener uses the event named interface.

```mermaid
flowchart LR
    S["shipping"] -->|"orders :: events"| O["orders"]
    O -->|"catalog (default API)"| C["catalog"]
```

This graph is **acyclic**. If `catalog` imports an API from `shipping`, the cycle `shipping → orders → catalog → shipping` appears. Having every edge go through public API types **does not make a cycle valid** under default model verification rules.

In particular, named interfaces **do not remove module dependency edges**. They only specify **the valid API region for an existing edge**. Design clear dependency directions and avoid letting a service-providing module know too much about its consumers.

## 10. Verifying Rules with ApplicationModules.verify()

Place the test in `src/test/java/com/acme/shop/ModuleArchitectureTest.java`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ModuleArchitectureTest {

    @Test
    void discoversExpectedModules() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("catalog").isPresent());
        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("shipping").isPresent());
    }

    @Test
    void respectsModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model from the application class and active detection rules. `verify()` checks structure, typically including:

1. **No cyclic dependencies between application modules.**
2. **No referencing internal components of another module** under the default closed module model.
3. **No dependencies outside `allowedDependencies`** if the source module declares them.

When violations exist, `verify()` fails the test while providing details to trace the offending types and relationships. This is a **code structure analysis** test and does not need to boot the full Spring context like `@SpringBootTest`.

### A Small Hands-On Walkthrough

1. Run the architectural test when `orders` only injects `catalog.StockAvailability`: the design is valid if other rules also hold.
2. Replace that reference with `catalog.internal.persistence.StockRepository`, assuming the Java type is declared `public`: the test must report invalid internal access.
3. Switch back to `StockAvailability` and add a reference from `orders` to `shipping.ShippingOperations`: the test reports a dependency outside `allowedDependencies`.
4. Remove the invalid reference, then add a class in `catalog` using `shipping`'s API: inspect the graph to identify the cyclic dependency risk.
5. Re-run the architectural test after each change to see each rule protect against a different error category.

If an example fails to compile due to Java modifiers, resolve the Java error first. `verify()` can only analyze classes that have been compiled/loaded into the configured analysis scope.

## 11. Right Solutions When Encountering Invalid Internal Access

| Symptom | Preferred Fix | Why? |
| --- | --- | --- |
| Another module needs to read `catalog`'s data | Add a query to `catalog.StockAvailability` or an appropriate query API | Protects internal repositories, entities, and schemas |
| A consumer needs an event type in `orders.events` | Annotate the package with `@NamedInterface("events")` | Exposes the exact contract group |
| A consumer needs a group of DTOs in `catalog.api` | Declare an appropriate named interface or move DTOs to the base package | Avoids exposing the entire implementation package |
| `orders` calls a module missing from `allowedDependencies` | Review dependency direction, then adjust design or allowed list | Avoids legitimizing unintended coupling |
| Two modules depend on each other | Reallocate responsibilities, use contracts or events in the right direction | Restores a clear directed graph |
| A public API contains an internal entity type in its signature | Replace with a public DTO/record or ID | Consumers do not need to know persistence types |

Do not fix violations by moving every class from `internal` to the base package, or attaching `@NamedInterface` to all internal packages. Those changes might turn the test green, yet render architectural boundaries meaningless.

### What Is an Open Application Module?

Spring Modulith allows explicitly declaring an **open module** to relax internal encapsulation rules:

```java
// com/acme/shop/catalog/package-info.java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.shop.catalog;
```

An open module can be helpful when gradually migrating a legacy codebase toward a modular architecture, yet it **reduces protection of internal types**. In this learning example, if `orders` needs a capability from `catalog`, the default solution should be **redesigning the API**, not opening the whole module to silence errors.

> The rules described above assume **closed modules with the default detection strategy**. If a project uses nested modules, explicit detection, or a custom strategy, inspect the actual `ApplicationModules` model rather than inferring solely from folder names.

## 12. From Access Boundaries to @ApplicationModuleTest

`ApplicationModules.verify()` answers "**does the source code comply with the architecture?**". `@ApplicationModuleTest` answers a different question: "**does this module work properly inside an appropriate Spring Test context?**".

Example integration test placed in the `orders` module package:

```java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleIntegrationTest {

    @Test
    void loadsOrdersModule() {
        // Add assertions and test data once beans are implemented.
    }
}
```

An integration test for `orders` may need to mock the stock API `StockAvailability` or configure bootstrapping additional dependent modules to provide real beans. The context loading scope depends on how `@ApplicationModuleTest` is configured; architectural tests and integration tests serve **two complementary purposes**.

### Connection to Database Testing

`orders`'s repository should belong to the internal package `orders.internal` and be tested via the `orders.OrderOperations` API. The `shipping` module should not directly use `orders.internal.OrderRepository` just to query order status. If `shipping` truly needs that information, provide a public contract or an event carrying appropriate data.

### Connection to Event Testing

`orders.events.OrderSubmitted` can be a public contract for `shipping` to listen to. `verify()` confirms valid **event type** referencing; event testing must verify publishing, listener invocation, transactions, and expected error handling. Declaring a named interface **does not automatically enable** event delivery mechanics.

| Question | Appropriate Check |
| --- | --- |
| Can `shipping` import `orders.events.OrderSubmitted`? | `@NamedInterface`, `allowedDependencies`, and `verify()` |
| Does the listener receive the event when an order is created? | Spring Test / `@ApplicationModuleTest` asserting the event or side effect |
| Is order data persisted consistently? | Repository, transaction, and database integration tests |
| Is a change creating an invalid dependency blocked before merge? | Running `verify()` in a CI quality gate |

## 13. Bringing Verification into the CI Quality Gate

You do not necessarily need to build a custom tool. Simply include `ModuleArchitectureTest` in the project's mandatory test suite:

```text
Developer changes code
       |
       v
Compile and run tests
       |
       +--> ModuleArchitectureTest (verify)
       |           |
       |           +--> PASS: respects architectural boundaries
       |           |
       |           +--> FAIL: internal / allowedDependencies / cycle
       |
       +--> ApplicationModuleTest / integration tests
       |
       v
Allow merge when all mandatory checks PASS
```

Example test commands depending on the chosen build tool:

```bash
# With Maven Wrapper:
./mvnw test

# Or with Gradle Wrapper:
./gradlew test
```

In a Windows environment, you can use the corresponding wrappers `mvnw.cmd` or `gradlew.bat`. Run the command from the appropriate project directory and ensure it is configured to include architectural tests.

**Do not run `verify()` manually just once.** Placing the test in CI ensures future code changes cannot silently leak internal classes or introduce new dependency directions.

## 14. Practice Exercise: Classifying Valid Access and Violations

Consider the application:

```text
com.example.ticket
├── TicketApplication.java
├── booking/
│   ├── BookingOperations.java
│   ├── BookingId.java
│   ├── events/
│   │   ├── package-info.java  (@NamedInterface("events"))
│   │   └── BookingConfirmed.java
│   └── internal/
│       ├── BookingService.java
│       └── BookingRepository.java
├── payment/
│   ├── PaymentOperations.java
│   └── internal/
│       └── PaymentAdapter.java
└── notification/
    ├── NotificationOperations.java
    └── internal/
        └── BookingConfirmedListener.java
```

Assume:

```java
// com/example/ticket/booking/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "payment"
)
package com.example.ticket.booking;
```

```java
// com/example/ticket/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "booking :: events"
)
package com.example.ticket.notification;
```

Modules are **default closed modules**, and every necessary type in the example is declared `public`, unless explicitly stated otherwise.

**Tasks:**

1. `booking.internal.BookingService` references `payment.PaymentOperations`: is it valid?
2. `booking.internal.BookingService` references `payment.internal.PaymentAdapter`: is it valid?
3. `notification.internal.BookingConfirmedListener` references `booking.events.BookingConfirmed`: is it valid?
4. `notification.internal.BookingConfirmedListener` references `booking.BookingOperations`: is it valid, if only `booking :: events` is allowed?
5. `payment.internal.PaymentAdapter` references `booking.internal.BookingRepository`: is it valid if `payment` does not declare `allowedDependencies`?
6. If a dependency `payment → booking` via public API is also added, what problem does combining it with `booking → payment` cause?
7. Which scenarios strictly require behavior testing alongside `verify()`?

**Answers and Reasoning:**

1. **Valid**, provided no other rule is violated: `payment` is listed and `PaymentOperations` is in the default API.
2. **Violation**: `PaymentAdapter` is in an internal sub-package of `payment`; module dependency permission does not grant access to internal types.
3. **Valid**, because `BookingConfirmed` is exposed via `booking :: events` and `notification` is allowed to use this group.
4. **Violation**: `BookingOperations` belongs to `booking`'s default API, whereas `notification` only has permission for the `events` named interface.
5. **Violation**: lacking `allowedDependencies` does not mean you can access another module's internal repository.
6. **Cyclic dependency** between `booking` and `payment`; the dependency direction or contracts must be fixed.
7. Event publishing, callbacks/listeners, transactions, retries, database queries/writes, and business outcomes require runtime testing with `@ApplicationModuleTest` or corresponding integration tests.

### Extension Exercise

Add package `booking.api` containing type `BookingSummary` and have `notification` reference it. Perform two changes sequentially:

1. Without declaring a named interface: predict the internal access error.
2. Declare `@NamedInterface("read-model")` on `booking.api` and add `"booking :: read-model"` to `notification`'s `allowedDependencies`: predict the verification result and explain why `booking.internal.BookingRepository` still remains unexposed.

## 15. Checklist When Reviewing Access Boundaries

- [ ] Correctly identify the module owning each type based on base packages and sub-packages.
- [ ] Distinguish Java `public` from an application module's public API.
- [ ] Do not allow other modules to directly import internal services, repositories, entities, or adapters.
- [ ] Expose only genuinely needed API groups via the base package or `@NamedInterface`.
- [ ] Declare `allowedDependencies` on the **consuming module** when dependency direction constraints are needed.
- [ ] Check that the target type both belongs to an exposed API and falls within allowed dependencies.
- [ ] Do not introduce dependency cycles when adding synchronous interfaces or event listeners.
- [ ] Put `ApplicationModules.of(...).verify()` in the mandatory CI test suite.
- [ ] Supplement with `@ApplicationModuleTest` and DB/event tests to confirm runtime behavior.

**Remember:** An **internal** sub-package still belongs to its application module, yet other modules **cannot freely access it** merely because classes inside are declared `public`. The base package provides the default API; named interfaces intentionally expose part of a sub-package; `allowedDependencies` restricts which APIs the source module may use. Combining those rules with `ApplicationModules.verify()` turns module boundaries into **automatically checkable rules**.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith API — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — NamedInterface](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
