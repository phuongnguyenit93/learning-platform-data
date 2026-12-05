# Organizing Packages by Capability Instead of Technical Layer

This lesson belongs to the **Package arrangement** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps organize a Spring Boot application into application modules with clear business boundaries, public APIs, and dependency relationships. How packages are organized determines whether those boundaries are easy to recognize and verify.

The core principle of this lesson is: **organize top-level packages by business capability, then organize technical layers inside each capability**. That way, source code is grouped by what the system does rather than collecting every controller, service, or repository of the entire application into shared technical areas.

## 1. Two ways of organizing packages

Consider a sales application with order management, inventory, customer, and payment functions.

An organization by technical layer typically looks like this:

~~~text
com.acme.shop
├── ShopApplication.java
├── controller
│   ├── OrderController.java
│   ├── InventoryController.java
│   └── CustomerController.java
├── service
│   ├── OrderService.java
│   ├── InventoryService.java
│   └── CustomerService.java
├── repository
│   ├── OrderRepository.java
│   ├── InventoryRepository.java
│   └── CustomerRepository.java
└── entity
    ├── OrderEntity.java
    ├── InventoryEntity.java
    └── CustomerEntity.java
~~~

This approach shows which technical layer a class belongs to, but understanding a capability requires traversing multiple packages. When changing the order placement workflow, a developer may have to locate the controller in `controller`, the service in `service`, the repository in `repository`, and the entity in `entity`.

An organization by capability groups components related to the same business capability:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   ├── OrderSummary.java
│   └── internal
│       ├── web
│       │   └── OrderController.java
│       ├── application
│       │   └── PlaceOrderHandler.java
│       ├── domain
│       │   ├── Order.java
│       │   └── OrderPolicy.java
│       └── persistence
│           └── JpaOrderRepository.java
├── inventory
│   ├── StockAvailability.java
│   └── internal
│       ├── web
│       ├── domain
│       └── persistence
├── customer
│   ├── CustomerProfile.java
│   └── internal
│       ├── web
│       ├── domain
│       └── persistence
└── payment
    ├── PaymentUseCases.java
    └── internal
        ├── web
        ├── domain
        └── integration
~~~

Here, **order**, **inventory**, **customer**, and **payment** are top-level business areas. Each area can have its own controllers, application services, domain objects, and repositories. Readers can find almost all source code related to a capability within the same package branch.

The two organizations do not necessarily exclude every element of each other. A capability can still divide its internals into web, application, domain, and persistence packages. The difference is that technical layers are placed inside capability boundaries rather than becoming top-level packages shared across the entire application.

## 2. What is a capability and how should boundaries be chosen?

A capability is a business ability or responsibility that the application needs to fulfill. It describes what the system does for the business, rather than describing what technology the code is written with.

In the sales example:

- **order** is responsible for accepting orders, applying ordering rules, and tracking the order lifecycle.
- **inventory** is responsible for sellable stock quantities, stock reservations, and inventory updates.
- **customer** manages customer profiles and customer information.
- **payment** is responsible for initiating, confirming, and tracking payments.

A capability should have a clear enough scope for the team to explain its responsibility while having ownership over the associated rules and data. If a package groups unrelated features simply because they all use REST or JPA, that is usually a sign of organizing by technical layer.

Do not create a capability solely from the name of a database table or a class. For example, a **repository** package is not a capability because it describes how data is accessed. An **order** package can be a capability if it genuinely owns order workflows and business rules.

Capability boundaries are design decisions based on the business domain and how the system changes. Spring Modulith helps represent and verify the chosen structure; the tool does not automatically deduce the right business boundaries from package names.

## 3. Organizing capabilities to fit the application module model

Spring Modulith typically identifies application modules from the direct sub-packages of the application's root package. If the class with **@SpringBootApplication** resides in the **com.acme.shop** package, packages such as **com.acme.shop.order** and **com.acme.shop.inventory** are top-level modules discovered under the default convention.

This establishes a direct link between capability organization and the architectural model:

- The application root package is the starting point for discovery.
- Each capability package directly beneath it can become an application module.
- The root package of each module is the default interface that other modules are allowed to use.
- Sub-packages inside a module are internal, unless intentionally exposed via a named interface.

Therefore, a structure like **com.acme.shop.order.internal.persistence** keeps persistence inside the order module. Other modules should call functionality exposed by **order**, rather than directly referencing a repository in the persistence package.

For example, the default API of the order module can provide a contract:

~~~java
package com.acme.shop.order;

import java.util.UUID;

public interface OrderManagement {

    OrderSummary findOrder(UUID orderId);
}
~~~

The result type belongs to the same API:

~~~java
package com.acme.shop.order;

import java.util.UUID;

public record OrderSummary(UUID id, String status) {
}
~~~

The implementation can reside in sub-packages:

~~~java
package com.acme.shop.order.internal.application;

import com.acme.shop.order.OrderManagement;
import com.acme.shop.order.OrderSummary;
import org.springframework.stereotype.Component;

import java.util.UUID;

@Component
class DefaultOrderManagement implements OrderManagement {

    private final LoadOrder loadOrder;

    DefaultOrderManagement(LoadOrder loadOrder) {
        this.loadOrder = loadOrder;
    }

    @Override
    public OrderSummary findOrder(UUID orderId) {
        var order = loadOrder.byId(orderId);
        return new OrderSummary(order.id(), order.status());
    }
}
~~~

This example illustrates structure and dependency direction. In a real application, implementation classes, adapters, and Spring configuration must be arranged so that component scanning and dependency injection work properly.

## 4. Placing technical layers inside a capability

Organizing by capability does not mean discarding all technical layering. When a capability is large enough, sub-packages can be divided by technical role so that the source code is easy to navigate.

A common division:

| Sub-package | Responsibility |
|---|---|
| **web** | Controllers, request/response models, and HTTP adapters of the capability. |
| **application** | Use cases, handlers, and business workflow orchestration. |
| **domain** | Business entities, value objects, domain services, and business rules. |
| **persistence** | Storage adapters, repository implementations, and data mapping. |
| **integration** | Adapters connecting external systems or integration protocols. |

Example:

~~~text
com.acme.shop.order
├── OrderManagement.java
├── OrderSummary.java
└── internal
    ├── web
    │   ├── OrderController.java
    │   └── CreateOrderRequest.java
    ├── application
    │   ├── PlaceOrderHandler.java
    │   └── LoadOrder.java
    ├── domain
    │   ├── Order.java
    │   └── OrderPolicy.java
    └── persistence
        ├── JpaOrderRepository.java
        └── OrderEntity.java
~~~

This structure preserves technical searchability inside the capability while avoiding placing an order class next to a payment class merely because both are repositories.

There is no need to create every sub-package up front. A small capability may only need a few classes in its root package and one internal package. Only add web, domain, persistence, or integration when actual scale and responsibilities make splitting them worthwhile. Too many empty or overly deep packages increase navigation overhead without creating meaningful boundaries.

## 5. Dependencies should run between capabilities

When capabilities are organized into application modules, the dependencies between them become easier to see. For example, the order placement flow may need to check stock availability and customer details:

~~~text
             ┌────────────┐
             │  customer  │
             └─────▲──────┘
                   │
┌─────────┐   ┌────┴────┐   ┌───────────┐
│ payment │◄──│  order  │──►│ inventory │
└─────────┘   └─────────┘   └───────────┘
~~~

The diagram illustrates only one possible dependency setup in the example. The actual dependency direction must come from the contracts provided by capabilities and the architectural rules chosen by the team.

For instance, the **order** module can use an API exposed by **inventory**:

~~~java
package com.acme.shop.inventory;

public interface StockAvailability {

    boolean hasAvailableStock(String productCode, int quantity);
}
~~~

In its use case implementation, order depends on that contract:

~~~java
package com.acme.shop.order.internal.application;

import com.acme.shop.inventory.StockAvailability;

class PlaceOrderHandler {

    private final StockAvailability stockAvailability;

    PlaceOrderHandler(StockAvailability stockAvailability) {
        this.stockAvailability = stockAvailability;
    }

    boolean canPlace(String productCode, int quantity) {
        return stockAvailability.hasAvailableStock(productCode, quantity);
    }
}
~~~

The order module knows the stock-checking contract, but does not need to know which database tables or repositories inventory uses. Organizing packages by capability helps keep those details inside the module that owns them.

When capabilities depend on each other, avoid creating dependency cycles. If **order** needs to call **inventory** and **inventory** also needs to access **order**'s internal repository directly, reconsider business ownership and coordination contracts. An appropriate API, a business event, or an adjustment of responsibilities can be used to make the dependency direction clear.

## 6. Signs that an application is over-organized by technical layer

Some common signs:

- Modifying one capability requires finding and changing classes across many different top-level packages.
- The **service** package contains classes from many unrelated business areas and becomes a dumping ground for all logic.
- The **repository** package allows multiple business areas to access each other's data directly.
- Controller classes know too much about entities and repositories of other capabilities.
- It is impossible to answer clearly which package owns a business rule or a group of data.
- A change in one capability frequently triggers cascading edits across multiple shared technical packages.

These signs do not prove that every package must be converted immediately. Check whether that dispersion increases coupling and makes responsibility boundaries hard to maintain. For a small application, a simple structure can still work well; what matters is keeping dependency direction and ownership clear as the system grows.

## 7. Avoiding pitfalls when moving to capability-first

**Creating an overly large capability.** A **business** or **core** package containing most of the application creates no useful boundary. Split by capabilities that have distinct responsibilities and rules.

**Creating a capability per class or per table.** An **orderRepository** or **customerEntity** package merely renames technical layers into another structure. A capability must represent a business responsibility.

**Letting the common package become a place to share everything.** When modules all put entities, services, and helpers into a **common** package, ownership blurs and cross-dependencies grow. Only share contracts or concepts that are genuinely stable, with clear ownership and purpose.

**Exposing too many sub-packages.** Internal packages should stay hidden by default. Only create a named interface when a group of contracts needs to be used stably by other modules.

**Putting all technical configuration into one business module.** Shared application-level configurations may need an appropriate application-level location. However, adapters and configuration rules specific to a capability should live near that capability so ownership is not fragmented.

**Nesting packages too deeply.** More folder levels do not automatically produce a better architecture. Choose the smallest structure that clearly expresses responsibilities, APIs, and internals.

## 8. Incremental migration from technical layer to capability

For an existing codebase, you can migrate gradually to reduce risk:

1. **List the capabilities.** Identify business areas such as order, inventory, customer, and payment based on actual responsibilities.
2. **Pick one capability to start.** Favor an area with relatively clear boundaries and few cross-dependencies.
3. **Group classes by ownership.** Move controllers, use cases, domain objects, and repository implementations into the same capability branch.
4. **Define the public API.** Keep contracts that other capabilities need to use in the root package or an appropriate named interface.
5. **Hide implementation details.** Move repositories, entities, and adapters into an internal sub-package; update places that reference them directly.
6. **Check dependency directions.** Eliminate cross-capability access into internal packages and resolve dependency cycles.
7. **Repeat with the next capability.** Keep changes small for easier review and issue detection.

After each step, ensure the application still compiles and existing tests still pass. Once module structure is clear, you can add an architectural test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

Adding this check to CI helps detect dependencies that distort module boundaries when new changes arrive. It helps enforce the architectural rules the team chose, though it does not replace evaluating whether capabilities accurately reflect the business domain.

## Takeaways

Organizing packages by capability aligns source code structure with the business capabilities of the application. In Spring Modulith, capability packages directly under the root package can become application modules; technical layers such as web, application, domain, and persistence are organized inside each module to keep implementation details close to where they are owned.

Start from the question **“What business capabilities does the application need to perform?”**, then define public APIs and dependencies between capabilities. When a business change occurs mainly within one package branch with clear ownership, that structure provides stronger support for a modular monolith.
