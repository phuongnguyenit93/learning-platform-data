# From Packages to Modules in Spring Modulith

## 1. Packages are the starting point, modules are architectural boundaries

In Java, a **package** is a mechanism for naming and organizing classes, interfaces, and records. When writing a Spring Boot application, we typically create packages to group related files. However, simply placing classes into different packages **is not enough** for a system to have a modular architecture.

A **business module** (application module) requires additional properties that package names do not guarantee on their own:

- **Clear responsibility:** the module manages one capability or a cohesive set of business rules.
- **Ownership:** the module owns its logic and data; other modules do not arbitrarily manipulate internal details.
- **Public contract:** other modules know how to interact via published APIs or events.
- **Dependency rules:** dependency directions are controlled, avoiding cycles and direct access to internal classes.
- **Verifiability:** boundary violations must be detected by tooling and tests rather than relying solely on team conventions.

**Spring Modulith** helps represent these boundaries directly inside a single Spring Boot application. It identifies application modules from the package structure, supports declaring APIs, verifies dependency relationships, enables module testing, and supports inter-module communication via application events. This forms the foundation for the `SPRING_MODULITH_APPLICATION_EVENTS` learning scope: organizing publishers, listeners, post-commit processing, the Event Publication Registry, retries, and observing reliable event delivery.

> Spring Modulith does not turn every Java package into an independent process or microservice. Modules in a modular monolith still typically run in the same JVM and are deployed as a single application. Boundaries are enforced at the level of source code architecture and interaction contracts.

## 2. The problem with splitting packages only by technical layers

Suppose you have an e-commerce application consisting of **ordering**, **inventory**, and **billing** capabilities. A common initial structure looks like this:

```text
com.example.shop
├── ShopApplication.java
├── controller
│   ├── OrderController.java
│   └── PaymentController.java
├── service
│   ├── OrderService.java
│   ├── InventoryService.java
│   └── PaymentService.java
├── repository
│   ├── OrderRepository.java
│   ├── StockRepository.java
│   └── PaymentRepository.java
└── entity
    ├── Order.java
    ├── Stock.java
    └── Payment.java
```

This arrangement is easy to understand in a small project, but as the system grows, the `service`, `repository`, and `entity` packages become collections of unrelated business logic. For example, `OrderService` might directly import `StockRepository`, update `Stock`, and call `PaymentService`. When modifying inventory rules, developers struggle to determine which parts must change and which parts must not be touched.

The main weakness is that **the package structure does not reflect business ownership**. A package name tells you which technical layer a class belongs to, but does not indicate which business capability owns it or what it is allowed to depend on.

```mermaid
flowchart LR
    subgraph T["Layer-based packages"]
        C[controller] --> S[service]
        S --> R[repository]
        R --> E[entity]
    end
    N["Orders, Inventory, Billing features"] -.-> C
    N -.-> S
    N -.-> R
    N -.-> E
```

Common consequences include cascading changes, tests needing to initialize too many components, and other modules directly using internal repositories simply because they live in the same application.

## 3. Moving to packages by business capability

The first step is not adding annotations, but **identifying business boundaries**. In the example above, you can divide the application into three application modules:

| Module | Primary responsibility | What it should not own |
| --- | --- | --- |
| `orders` | Creating, confirming, canceling orders, and order status | Deducting stock using the inventory repository |
| `inventory` | Managing stock levels, reserving, and releasing items | Directly updating order status |
| `billing` | Processing payment requests, storing payment status | Directly modifying stock or order entities |

Once responsibilities are defined, the project structure can be reorganized as follows:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── Orders.java                     // Public API for order operations
│   ├── PlaceOrderCommand.java          // API input data type
│   ├── events
│   │   ├── package-info.java           // Exposes named interface: events
│   │   └── OrderPlaced.java            // Event contract
│   └── internal
│       ├── OrderService.java           // Business implementation
│       ├── OrderRepository.java        // Private data access for orders
│       └── OrderEntity.java
├── inventory
│   ├── package-info.java              // Declares allowed dependencies
│   └── internal
│       ├── OrderPlacedListener.java
│       └── StockRepository.java
└── billing
    └── internal
        ├── PaymentService.java
        └── PaymentRepository.java
```

Here, each module groups multiple technical layers of the **same business capability**. `OrderService` and `OrderRepository` both belong to `orders`; `StockRepository` belongs to `inventory`. Changing the folder structure is an important preparatory step, but actually preserving boundaries still requires specifying what constitutes the API and verifying dependency directions.

### 3.1. How Spring Modulith detects application modules

Under the default module detection strategy, Spring Modulith treats **direct subpackages** beneath the Spring Boot application's root package as application modules. In the example, `orders`, `inventory`, and `billing` are three modules; `orders.internal` and `orders.events` are packages **inside** the `orders` module, not two independent modules.

```text
com.example.shop                 <- root application package
  ├─ orders                      <- application module
  │    ├─ events                 <- subpackage belonging to orders
  │    └─ internal               <- subpackage belonging to orders
  ├─ inventory                   <- application module
  └─ billing                     <- application module
```

The detection mechanism can be customized in advanced cases, but the default model is an easy-to-control starting point. **A module can contain multiple packages**, and subpackages of a module do not automatically become new modules.

## 4. From public packages to module APIs

Package organization must be paired with deciding **which modules are allowed to see which classes**.

In the default model, public types located directly in the module's root package—such as `com.example.shop.orders.Orders`—belong to the exposed API of `orders`. Types located in subpackages such as `com.example.shop.orders.internal.OrderRepository` are considered **module internals** by default when Spring Modulith verifies the architecture.

| Location | Architectural meaning | What should other modules do? |
| --- | --- | --- |
| `orders.Orders` | Public API of the orders capability | Can invoke via this contract |
| `orders.PlaceOrderCommand` | API input data type | Can use when calling `Orders` |
| `orders.internal.OrderService` | Implementation detail | Do not import or call directly |
| `orders.internal.OrderRepository` | Persistence detail | Do not access directly |
| `orders.events.OrderPlaced` | Public only if this package is exposed as a named interface | Can listen to once properly exposed |

Note: `public` in Java is a language-level access modifier and **does not mean** a class is part of the Spring Modulith architectural API. A `public` class placed in `orders.internal` can still be flagged by `ApplicationModules.verify()` as an invalid dependency from another module.

### 4.1. Exposing an API for synchronous commands

The orders module can provide an interface in its root package:

```java
// orders/Orders.java
package com.example.shop.orders;

import java.util.UUID;

public interface Orders {
    UUID placeOrder(PlaceOrderCommand command);
}
```

Define the input data belonging to the API:

```java
// orders/PlaceOrderCommand.java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrderCommand(UUID productId, int quantity) {}
```

`orders.internal.OrderService` can implement `Orders`. Another module that needs an immediate order placement result can depend on `Orders` without needing to know how `OrderService` or `OrderRepository` is implemented.

### 4.2. Exposing events via a named interface

If event contracts are placed in the `orders.events` subpackage, Spring Modulith treats that package as internal by default. To allow other modules to use it legitimately, you can create a **named interface** using the `@NamedInterface` annotation at the package level:

```java
// orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
```

Next, define the event as a stable business record:

```java
// orders/events/OrderPlaced.java
package com.example.shop.orders.events;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

This creates a contract named `orders::events`. A consuming module can be restricted to depend only on that event API group:

```java
// inventory/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.example.shop.inventory;
```

When declared this way, `inventory` is permitted to depend on the `events` named interface of `orders`; accessing `orders.internal.OrderRepository` or another API outside the allowed list will violate the declared constraint. This is how architectural intent becomes a testable rule.

**Distinction:** `@NamedInterface` exposes a set of types so other modules can depend on them legitimately; it does not itself implement event delivery, force listeners to run asynchronously, or provide event delivery guarantees.

## 5. When module boundaries lead to communication via application events

When a user creates an order, `orders` determines that the order has been recorded. `inventory` and `billing` may need to react to this change. If `orders` calls the repositories of the other two modules directly, the newly designed boundaries break down.

Instead, `orders` publishes `OrderPlaced` so other modules can subscribe and handle it independently:

```mermaid
flowchart TD
    C["Application / Controller"] --> O["orders: Orders API"]
    O --> D["orders.internal: save order"]
    D --> P["Publish OrderPlaced"]
    P --> I["inventory: listener reserves stock"]
    P --> B["billing: listener creates payment request"]
```

Simplified code inside the `orders` module:

```java
// orders/internal/OrderService.java (illustrative excerpt)
package com.example.shop.orders.internal;

import com.example.shop.orders.Orders;
import com.example.shop.orders.PlaceOrderCommand;
import com.example.shop.orders.events.OrderPlaced;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService implements Orders {
    private final OrderRepository repository;
    private final ApplicationEventPublisher events;

    OrderService(OrderRepository repository, ApplicationEventPublisher events) {
        this.repository = repository;
        this.events = events;
    }

    @Override
    @Transactional
    public UUID placeOrder(PlaceOrderCommand command) {
        UUID orderId = repository.create(command.productId(), command.quantity());
        events.publishEvent(new OrderPlaced(orderId));
        return orderId;
    }
}
```

In this example, `OrderRepository` is a hypothetical internal component with a `create(...)` method; the purpose of the snippet is to illustrate the order of saving the order and publishing the event within a transaction. To run in practice, you need an actual repository implementation, input validation, and the associated business rules.

The `inventory` module handles the event through the published contract:

```java
// inventory/internal/OrderPlacedListener.java
package com.example.shop.inventory.internal;

import com.example.shop.orders.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    @ApplicationModuleListener
    void reserveStock(OrderPlaced event) {
        // Invoke internal inventory logic with event.orderId().
    }
}
```

Spring Modulith's `@ApplicationModuleListener` is a convenient choice for transactional event listeners: it combines post-commit execution, asynchronous processing, and a dedicated transaction for handling the event. A real transaction and an appropriate transaction manager are required for the example to exhibit the expected post-commit behavior. A call to `ApplicationEventPublisher.publishEvent(...)` **does not by itself guarantee** that every listener runs after commit; a standard `@EventListener` operates synchronously by default unless configured otherwise.

After adopting events, `orders` no longer needs to know which modules are handling `OrderPlaced`. However, consuming modules still depend on the **semantics and structure of the event contract**. Changing `orderId`, altering the meaning of "order placed," or shifting when the event is published can all impact listeners.

## 6. Not every interaction should become an event

Events are suitable when a module needs to announce **what happened**, and other modules can react independently. For operations that require an immediate return value, a module's public API can be clearer and more appropriate.

| Scenario | Typically suitable interaction | Reason |
| --- | --- | --- |
| Checking whether a product is still available for sale before accepting an order | Synchronous call via module API | Needs the result immediately to make a business decision |
| Order is created; notification module needs to send an email | Publish `OrderPlaced` and handle in a listener | Sending email should not make `orders` directly depend on the notification module |
| Order is committed; inventory needs to update reservation state | Post-commit event with a clear consistency design | Inventory can react independently of the order-writing transaction |
| Must confirm stock reservation succeeded before confirming the order | Synchronous API or multi-step workflow with a pending state | Post-commit processing cannot directly roll back an already committed order |

Events should not be used merely to avoid a method call. You need to clearly define requirements around response timing, data consistency, processing order, and failure recovery.

## 7. Turning module rules into automated checks

A package-based design is only sustainable when invalid dependencies are caught early. Spring Modulith provides `ApplicationModules` to build the module model and verify fundamental rules:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void modulesRespectTheirBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With the example structure, this check can detect issues such as `inventory` directly importing `orders.internal.OrderRepository`, dependencies not listed in `allowedDependencies`, or dependency cycles between modules. Tests should be included in regular source code checks so boundaries do not erode as features are added.

However, `verify()` checks **architecture and dependencies**; it does not automatically verify that business logic is correct, that listeners always succeed, or that data across tables is truly independent. That is why module tests (`@ApplicationModuleTest`), transaction tests, and failure tests are needed in subsequent lessons.

### 7.1. Step-by-step migration workflow

When refactoring an existing Spring Boot project, you can roll out changes incrementally in this order:

1. **Map the business domain:** list capabilities and identify the module that owns each rule, data table, and key behavior.
2. **Group classes by business capability:** move related controllers, services, repositories, and entities into the appropriate `orders`, `inventory`, and `billing` packages; keep required APIs in the root package.
3. **Encapsulate internal details:** place implementations and repositories in `internal`; replace cross-module imports with public business interfaces when synchronous calls are needed.
4. **Publish event contracts:** select genuinely useful business events, define compact payloads, and use `@NamedInterface` if contracts reside in a subpackage.
5. **Restrict dependencies and verify:** add `@ApplicationModule(allowedDependencies = ...)` where appropriate and run `ApplicationModules.verify()` to uncover invalid dependencies.
6. **Add behavior and event tests:** verify event publishing, post-commit listeners, rollback scenarios, and error handling.
7. **Operate the event flow:** configure an appropriate publication persistence mechanism, retry policy, and monitoring for incomplete events.

Moving packages requires updating imports, bean wiring, and functional tests. You can start with a single business flow that has clear boundaries and expand from there, rather than moving every package in the system at once.

## 8. Good boundaries are not enough: you must design event reliability

When processing within the same application, a committed transaction in `orders` does not automatically guarantee that the `inventory` listener completes. For example, the listener might fail because the inventory database temporarily loses connectivity. Spring Modulith provides the **Event Publication Registry** to track publications intended for transactional event listeners when integrated with a suitable persistence mechanism. The registry helps identify completed versus incomplete publications, forming the basis for reprocessing according to configuration and application policies.

```mermaid
sequenceDiagram
    participant O as orders
    participant R as Publication Registry
    participant I as inventory
    O->>O: Save order and publish OrderPlaced
    O->>R: Record publication within transaction
    O-->>O: Commit
    R-->>I: Trigger listener after commit
    alt Success
        I-->>R: Mark completed
    else Failure
        Note over R,I: Keep incomplete record for reprocessing
    end
```

The diagram illustrates the mechanism when the registry is configured. **Do not assume** that merely using `@ApplicationModuleListener` automatically gives you durable storage or automatic retries in every version and environment. Storage state, republishing behavior, retry schedules, and monitoring must all be explicitly designed and tested.

Listeners should be **idempotent**: if `OrderPlaced(orderId)` is redelivered, stock must not be reserved twice. One approach is to use `orderId` as a business key combined with a unique constraint or a table tracking processed events. You should monitor the count of incomplete publications, retry counts, and processing latency to detect operational issues.

## 9. Evaluating the outcome: from folder structure to true modules

Treat the following questions as a checklist for evaluating a refactoring effort:

| Question | Sign of a well-organized module |
| --- | --- |
| What business capability does the module own? | Its distinct responsibility can be described in business terms |
| Which classes can other modules use? | Clear API or named interface exists; implementation stays internal |
| Are dependency relationships controlled? | Automated architectural checks pass via `ApplicationModules.verify()` |
| Does the publishing module need to know each recipient? | Independent reactions use appropriate application event contracts |
| Does changing a repository affect other modules? | Other modules do not use internal repositories |
| How are failed events handled? | Recording mechanism, retry strategy, deduplication, and monitoring are in place |

**Conclusion:** Moving from packages to modules means moving from **arranging classes** to **defining responsibilities, ownership, and interaction contracts**. Spring Modulith turns these boundaries into a structure that can be analyzed and verified. When modules need to coordinate, application events help reduce direct dependencies; post-commit transactions, the Event Publication Registry, retries, and testing help make that communication flow reliably operable.
