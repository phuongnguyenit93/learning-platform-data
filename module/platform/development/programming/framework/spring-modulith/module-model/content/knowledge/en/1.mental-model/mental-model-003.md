# Provided API, Required API, and Internal Implementation

In the `SPRING_MODULITH_MODULE_MODEL` model, we use Spring Modulith to define business boundaries, public APIs, and dependencies between packages in a Spring Boot application. A modular monolith only stays modular when each module has a clear contract: what the module provides, what it needs from other modules, and which parts are private details that can change internally.

These three concepts answer three different questions:

- **Provided API:** Which data types, operations, or events does the module allow other modules to use?
- **Required API:** Which contracts provided by other modules does the module need to use to fulfill its responsibilities?
- **Internal implementation:** Which source code serves only to fulfill responsibilities inside the module and is not a contract for other modules?

These are three perspectives for designing and reading a module model. Spring Modulith does not define separate annotations named `@ProvidedApi` or `@RequiredApi`. Instead, the framework expresses boundaries through package structure, named interfaces, module metadata, and the dependency graph verified by `ApplicationModules`.

## 1. Viewing a Module as a Contract

Suppose a sales application has three business modules: `order`, `inventory`, and `fulfillment`.

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java       <- provided API
│   ├── OrderPlaced.java           <- event contract
│   └── internal
│       ├── OrderManagementImpl.java
│       └── OrderRepository.java
├── inventory
│   ├── InventoryReservation.java  <- provided API
│   └── internal
│       └── InventoryReservationImpl.java
└── fulfillment
    ├── FulfillmentService.java
    └── internal
        └── FulfillmentListener.java
```

Spring Modulith identifies application modules based on the package structure beneath the application's root package. In the example above, `order`, `inventory`, and `fulfillment` are separate modules. Subpackages such as `order.internal` still belong to the `order` module; they do not automatically become independent modules.

In the closed module model, `public` types located directly in the module's root package are exposed as the default API. Subpackages are internal unless a subpackage is explicitly exposed as a named interface. Thus, the package name `internal` helps readers understand intent, while module rules and Spring Modulith configuration actually define the architectural boundary.

```mermaid
flowchart LR
    F[fulfillment]
    O[order]
    I[inventory]
    F -->|requires OrderManagement| O
    F -->|requires InventoryReservation| I
    O -.->|publishes OrderPlaced event| F
```

The dependency arrow goes from the module using the API to the module providing the API. When `fulfillment` calls `OrderManagement`, `fulfillment` depends on `order`'s contract. The dependency direction does not reverse simply because `order` is where order creation logic executes.

## 2. Provided API: What the Module Commits to the Outside

The provided API is the set of types and operations that a module deliberately allows other modules to use. The API may consist of interfaces, classes, records, identifier types, result objects, commands, or business events. What matters is that they form a stable contract at the module boundary.

For example, the `order` module provides an operation to look up order details:

```java
package com.acme.shop.order;

public interface OrderManagement {

    OrderDetails findDetails(OrderId orderId);
}
```

Types appearing in signatures are also part of the contract, so they need to reside in the exposed API area:

```java
package com.acme.shop.order;

import java.util.UUID;

public record OrderId(UUID value) {}
```

```java
package com.acme.shop.order;

import java.math.BigDecimal;

public record OrderDetails(OrderId id, BigDecimal total) {}
```

Other modules can depend on `OrderManagement`, `OrderId`, and `OrderDetails`. They do not need to know whether orders are stored using JPA, JDBC, or another mechanism.

### Exposing an API via Packages

By the default convention of a closed module, `public` types located directly in the module's root package are treated as the API. For example, the `com.acme.shop.order` package is the default public surface of the `order` module.

If you need to expose an additional part of the API located in a subpackage, use `@NamedInterface` on that package's `package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.order.spi;
```

Then `order.spi` becomes a named interface named `spi`. Other modules can intentionally depend on this contract. This is useful when a module has multiple groups of contracts, such as a main API and an SPI for extension integrations.

Do not expose an entire internal package just to resolve an access error. Identify exactly which type needs to become a contract, place that type in the API package or a named interface, and keep the remaining details inside the module.

## 3. Required API: What the Module Needs from Other Modules

The required API consists of the external contracts that a module uses. It forms a dependency relationship from the consuming module to the providing module.

For example, `fulfillment` needs to know whether an order exists and needs to reserve stock in inventory. It can use two public APIs:

```java
package com.acme.shop.inventory;

import java.util.UUID;

public interface InventoryReservation {

    void reserveFor(UUID orderId);
}
```

```java
package com.acme.shop.fulfillment;

import com.acme.shop.inventory.InventoryReservation;
import com.acme.shop.order.OrderManagement;
import com.acme.shop.order.OrderId;
import org.springframework.stereotype.Service;

@Service
class FulfillmentService {

    private final OrderManagement orders;
    private final InventoryReservation inventory;

    FulfillmentService(
            OrderManagement orders,
            InventoryReservation inventory) {
        this.orders = orders;
        this.inventory = inventory;
    }

    void prepare(OrderId orderId) {
        var order = orders.findDetails(orderId);
        inventory.reserveFor(order.id().value());
    }
}
```

`fulfillment` should only know types belonging to the public contracts of `order` and `inventory`. In this example, the inventory API accepts a `UUID`, so the `inventory` module does not need to depend on the `order` module's own `OrderId` type.

Spring Modulith can verify inter-module dependencies and allows declaring the list of accepted dependencies via `@ApplicationModule`. For example, placing the annotation on `package-info.java` of the `fulfillment` module:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {"order", "inventory"}
)
package com.acme.shop.fulfillment;
```

This declaration expresses that `fulfillment` is allowed to depend on the two modules `order` and `inventory`. If the module is only allowed to use the `spi` named interface of `order`, you can restrict it more specifically:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "order::spi"
)
package com.acme.shop.fulfillment;
```

The `module::interface` syntax points to an exposed named interface of the target module. The module name and interface name must match the actual package structure and metadata.

The required API is not a duplicate of the provided API. It is the perspective from the consuming module: which contracts this module needs, for what business purpose, and which dependencies can be reduced. When reviewing a dependency, ask whether the consuming module truly needs to call the provider directly or only needs to react to a business event.

## 4. Internal Implementation: Details That Can Change

The internal implementation contains the code that fulfills the module's contracts: repositories, persistence entities, adapters, algorithms, mappers, internal services, and helper classes. Other modules should not call these types directly.

For example, the `order` module implements its API in a subpackage:

```java
package com.acme.shop.order.internal;

import com.acme.shop.order.OrderDetails;
import com.acme.shop.order.OrderId;
import com.acme.shop.order.OrderManagement;
import org.springframework.stereotype.Service;

@Service
class OrderManagementImpl implements OrderManagement {

    private final OrderRepository repository;

    OrderManagementImpl(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public OrderDetails findDetails(OrderId orderId) {
        // Read data and convert to a type belonging to the public API.
        return repository.findDetails(orderId);
    }
}
```

`OrderManagementImpl` and `OrderRepository` belong to the internals of `order`. The `fulfillment` module only needs to inject `OrderManagement`; Spring will locate the implementing bean in the application. The fact that Spring manages the bean does not mean the implementation package has become an architectural API for other modules.

In a closed module, a `public` class placed in an unexposed subpackage is still an internal detail according to Spring Modulith's module model. Java's `public` keyword governs language-level accessibility; it does not automatically promote a subpackage into the module API. If another module directly references an internal type, architectural verification can detect the violation.

To keep boundaries clear:

- Prefer package-private for classes used only within the package when it fits the implementation style.
- Do not return JPA entities, repositories, or internal persistence types across the public API.
- Convert internal data into DTOs, records, or value objects with business meaning before returning them externally.
- Place interfaces on the side of the module owning the contract; place implementing classes in an internal package.
- Avoid letting consuming modules access repositories or implementation services of providing modules.

When the database, query approach, or algorithm needs to change, a module can modify its internal parts without forcing calling modules to change, provided the public contract remains intact.

## 5. Using Events When a Module Only Needs to Know Something Happened

Not every relationship between modules requires a synchronous call. If `fulfillment` only needs to begin processing after an order is confirmed, the `order` module can publish an `OrderPlaced` event.

Events are public contracts, so place the event type in the publishing module's API package:

```java
package com.acme.shop.order;

public record OrderPlaced(OrderId orderId) {}
```

After confirming the order, `order`'s implementation publishes the event:

```java
package com.acme.shop.order.internal;

import com.acme.shop.order.OrderId;
import com.acme.shop.order.OrderPlaced;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderConfirmationService {

    private final ApplicationEventPublisher events;

    OrderConfirmationService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    void confirm(OrderId orderId) {
        // Persist confirmed order state.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

The `fulfillment` module registers an event handler:

```java
package com.acme.shop.fulfillment.internal;

import com.acme.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class FulfillmentListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Start the shipping preparation workflow for the confirmed order.
    }
}
```

In this arrangement, `order` simply publishes an event describing what happened; it does not need to know which module will handle the event. `fulfillment` depends on `order`'s event contract, while `order` does not need to import or call any service in `fulfillment`.

Choose a direct API call when the caller needs an immediate result to continue an operation. Choose an event when the publisher only needs to announce that a business event occurred and one or more other modules can react independently. Events do not automatically solve every issue regarding execution ordering, idempotency, or consistency; those requirements still need to be designed and tested within the business flow.

## 6. Verifying Boundaries with ApplicationModules

Spring Modulith provides `ApplicationModules` to discover the module model from the application class and verify architectural rules. You can place this check in the test suite:

```java
import com.acme.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When tests run, `verify()` checks the discovered module model, including dependency rules and invalid accesses across module boundaries. If a module references an internal type of another module or creates a prohibited dependency, the check reports an error so the team can address it during development.

`ApplicationModules` turns architectural conventions into repeatable checks. Still, passing verification does not prove that business boundaries are split optimally. The team still needs to evaluate whether each module has cohesive responsibilities, whether APIs express the right domain language, and whether dependencies flow in a sensible direction.

## 7. How to Decide Whether a Type Belongs to the API or Internal Implementation

When adding a class or interface, you can use the following table to determine its location:

| Question | Appropriate Location | Reason |
|---|---|---|
| Do other modules need to call this operation? | Module's root package | This is the default API of a closed module |
| Do other modules need a distinct group of contracts in a subpackage? | A package annotated with `@NamedInterface` | Selectively exposes part of the API |
| Does this type only serve internal storage, querying, or processing? | Internal subpackage | Creates no architectural dependency from other modules |
| Does this module need to use another module's contract? | Import that module's API or named interface | Expresses dependency in consumer → provider direction |
| Do other modules only need to react after an event? | Event type in the publishing module's API | Avoids making the publisher depend on listeners |

A short design workflow can be applied to each module:

1. Identify the business responsibility and module name.
2. List the operations, data, and events the module needs to provide.
3. Place contract types into the root package or an appropriate named interface.
4. List the APIs the module needs from other modules and declare `allowedDependencies` when you need to restrict dependency direction.
5. Put repositories, entities, and implementing classes into internal packages.
6. Run the `ApplicationModules.of(...).verify()` check in the test suite.
7. When an API changes, review all consuming modules and update contracts intentionally.

## 8. Common Misconceptions

**Assuming every `public` class is an API.** Java allows accessing a `public` class, but Spring Modulith also considers packages and module rules. A `public` class in an internal package does not thereby become a public contract.

**Putting repositories or entities in the API so other modules can use them quickly.** This exposes storage structure and couples consuming modules to implementation details. Provide business operations and data types suited to the contract instead.

**Exposing an entire internal package to fix a dependency error.** Every named interface should have a clear purpose. Broad exposure increases the number of types a module must keep compatible.

**Letting two modules call each other bidirectionally.** Cyclic dependencies make boundaries hard to reason about and hinder independent change. Revisit business ownership, API call direction, or use events to announce what occurred.

**Confusing a module API with a REST API.** This lesson discusses contracts between modules within the same Spring Boot application. A REST endpoint is a contract at the network communication boundary; it may be implemented by a module, but it is not synonymous with the package API that Spring Modulith verifies.

## Conclusion

A well-bounded module exposes few contracts, yet enough for other modules to collaborate. The provided API defines what the module commits to; the required API shows which contracts the module depends on; the internal implementation retains decisions that can change without spilling over into the rest of the application. Spring Modulith helps express these three facets through packages, `@NamedInterface`, `@ApplicationModule`, and `ApplicationModules` verification, helping a modular monolith maintain a clear structure as the system grows.
