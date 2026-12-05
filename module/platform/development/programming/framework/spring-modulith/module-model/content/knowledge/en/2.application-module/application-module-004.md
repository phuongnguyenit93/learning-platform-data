# Internal Package and the Purpose of Hiding Implementation

This lesson belongs to the **Application Module** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps identify business boundaries, public APIs, and dependencies between packages in a Spring Boot application. An important part of that model is distinguishing **the interface a module provides** from **internal packages containing how that interface is implemented**.

An internal package helps an application module retain control over its internal details. Other modules only need to know the public contract to use the functionality; they do not need to know how the module stores data, calls external systems, or organizes supporting classes.

## 1. Where does the internal package sit in an application module?

Suppose the retail application has the root package `com.acme.shop`. Underneath the root package is the `order` module:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderUseCases.java
│   ├── OrderDetails.java
│   └── internal
│       ├── DefaultOrderUseCases.java
│       ├── OrderRepository.java
│       ├── OrderEntity.java
│       └── OrderMapper.java
└── shipping
    └── ShippingPlanner.java
~~~

In Spring Modulith's default model:

- The module's root package, here `com.acme.shop.order`, forms the default interface (unnamed interface) that other modules can use.
- Sub-packages such as `order.internal`, `order.persistence`, or `order.adapter` are internal parts of the module.
- A sub-package only becomes a public interface when explicitly declared, for example with `@NamedInterface`.

Therefore, the rule does not depend on whether a package is named exactly `internal`. The name `internal` is a human-readable convention for the development team; Spring Modulith treats sub-packages as internal according to the module structure, unless they are intentionally exposed.

This differs from merely creating a directory named `internal`. Spring Modulith builds its model from Java packages and architectural declarations, so packages and `package-info.java` are the elements that matter.

## 2. Why hide the implementation?

Suppose the `order` module provides order lookup functionality. The `shipping` module needs to know the order ID and order status to plan delivery. It does not need to know which JPA entity stores the order or which repository queries it.

If the `shipping` module depends directly on `OrderEntity`, `OrderRepository`, or `OrderMapper`, the storage details of orders become a dependency of the shipping module. When the team changes the storage mechanism, switches ORMs, or extracts an adapter, modules relying on those details may have to be modified as well.

Hiding the implementation creates a more stable boundary:

- **Reduces coupling:** consuming modules depend on the required contract, not on implementation classes.
- **Enables internal change:** the team can replace repositories, mappers, entities, or algorithms without forcing other modules to change, as long as the public contract is preserved.
- **Protects the business model:** the module owns its data and rules, limiting direct manipulation of internal structures from elsewhere.
- **Clarifies responsibilities:** readers can tell what functionality the module provides apart from how the module fulfills that functionality.
- **Reduces dependency surface:** other modules need to know fewer types, making the architecture easier to understand and verify.

The goal is not to hide every class from everyone. The goal is for the module to retain the right to change its implementation without propagating changes across the entire application.

## 3. Designing the API in the root package, placing implementation in sub-packages

A common organization places public contracts in the module's root package, while implementation and data-access classes reside in sub-packages.

For example, the API of the order module:

~~~java
package com.acme.shop.order;

import java.util.UUID;

public interface OrderUseCases {

    OrderDetails findById(UUID orderId);
}
~~~

The return type also belongs to the public API:

~~~java
package com.acme.shop.order;

import java.util.UUID;

public record OrderDetails(UUID id, String status) {
}
~~~

The implementation resides in the `internal` package:

~~~java
package com.acme.shop.order.internal;

import com.acme.shop.order.OrderDetails;
import com.acme.shop.order.OrderUseCases;
import org.springframework.stereotype.Component;

import java.util.UUID;

@Component
class DefaultOrderUseCases implements OrderUseCases {

    private final OrderRepository repository;

    DefaultOrderUseCases(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public OrderDetails findById(UUID orderId) {
        OrderEntity entity = repository.findById(orderId);
        return new OrderDetails(entity.id(), entity.status());
    }
}
~~~

Types serving only the implementation can live in the same internal package and use package-private visibility:

~~~java
package com.acme.shop.order.internal;

import java.util.UUID;

interface OrderRepository {

    OrderEntity findById(UUID orderId);
}

record OrderEntity(UUID id, String status) {
}
~~~

The example above illustrates responsibility separation; the actual repository implementation may use Spring Data JPA, JDBC, or another adapter. Regardless of the choice, the shipping module still only needs to know `OrderUseCases` and `OrderDetails`.

The `shipping` module uses the public contract:

~~~java
package com.acme.shop.shipping;

import com.acme.shop.order.OrderDetails;
import com.acme.shop.order.OrderUseCases;

import java.util.UUID;

class ShippingPlanner {

    private final OrderUseCases orders;

    ShippingPlanner(OrderUseCases orders) {
        this.orders = orders;
    }

    OrderDetails orderForShipping(UUID orderId) {
        return orders.findById(orderId);
    }
}
~~~

Looking at the imports in `ShippingPlanner`, we can see that the shipping module depends only on the order module's API. It does not need to import any class from `com.acme.shop.order.internal`.

## 4. What happens when another module accesses an internal package?

Suppose a class in the shipping module tries to use the order repository directly:

~~~java
import com.acme.shop.order.internal.OrderRepository;
~~~

This is a sign of a module boundary violation. The shipping module is depending on an implementation detail owned by the order module.

There are two layers of protection to distinguish:

1. **Java language:** if the internal type has package-private visibility, code in another package cannot access it directly. If the type is declared `public`, the Java compiler may still allow the import.
2. **Spring Modulith architectural rules:** even when an internal type is accessible at the Java level, Spring Modulith still models the sub-package as internal and can detect another module depending on that package during architectural verification.

Therefore, using `public` or `private` modifiers alone is not enough to express full module boundaries. Java controls accessibility at the language level; Spring Modulith checks dependency relationships at the application architecture level.

## 5. Verifying internal package boundaries

You can create an architectural test to verify the module structure:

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

When run, `verify()` checks the application module model, including dependencies that violate internal boundaries and declared dependency rules. If the `shipping` module directly references a type in `order.internal`, architectural verification can report an error.

This test should be placed in the test suite run regularly and on CI. That way, an accidental change creating a dependency on an internal package is caught when the change is tested, rather than surfacing as a problem only when another team refactors the module.

When an error occurs, review the actual need of the consuming module:

- If it needs a business behavior, expose that behavior on an appropriate public contract.
- If it needs result data, provide a stable data type in the module's API.
- If multiple modules need a specialized contract, consider creating a named interface.
- If the dependency is unnecessary, remove the direct reference and let the owning module handle its own details.

## 6. When should a sub-package be exposed?

Not every sub-package must stay closed forever. There are cases where a module needs to expose a group of specialized contracts without putting everything into the root package. Spring Modulith supports named interfaces to express that intent.

For example, the order module provides an integration contract for other modules:

~~~java
@org.springframework.modulith.NamedInterface("integration")
package com.acme.shop.order.integration;
~~~

Types placed in the `com.acme.shop.order.integration` package now belong to the named interface called `integration`. Other modules can depend on this interface according to declared rules.

On the consuming module side, if you want to restrict allowed dependencies, you can declare it on that module's root package:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"order::integration"}
)
package com.acme.shop.shipping;
~~~

The syntax `order::integration` refers to the `integration` named interface of the `order` module. The module name and interface name must match the application's actual model.

Expose a sub-package when it genuinely serves as a contract for consumers, has stable semantics, and has clear ownership. Do not mark a package as a named interface just to make a dependency error disappear. Exposing it increases the API surface that the module must maintain.

## 7. An internal package is not a security boundary or separate process

It is important to understand the limits of this mechanism:

- An internal package is a package-level architectural convention and boundary; it is not a security sandbox.
- Spring Modulith does not automatically prevent all reflection access or runtime operations.
- Modules can still run together inside one Spring Boot process and share a deployment environment.
- `verify()` checks the rules represented by the architectural model; it does not replace business analysis or good API design.

Thus, internal packages help control dependencies in source code and preserve implementation ownership for modules. If the system requires security isolation or independent deployment, those are different architectural requirements that must be addressed with appropriate mechanisms.

## Key takeaways

In Spring Modulith, an application module's root package is the default interface; sub-packages are internal unless intentionally exposed via a named interface. Placing repositories, entities, mappers, and implementation classes in internal packages helps a module maintain control over its internal details, while other modules depend only on stable contracts.

The name `internal` helps readers recognize the intent, but the real boundary comes from the package model and verification via `ApplicationModules.verify()`. When designing a module, ask yourself: which behaviors do other modules truly need to invoke, which data do they need to receive, and which parts should remain implementation details owned by the module?
