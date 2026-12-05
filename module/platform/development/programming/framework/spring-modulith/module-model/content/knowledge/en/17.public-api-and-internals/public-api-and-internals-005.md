# Exposing Interfaces in the API and Keeping Implementations Internal

An application module needs to expose enough of a contract for other modules to use while keeping implementation details within its own ownership. In Spring Modulith, the module's root package is considered its default API; subpackages are considered internal. If you need to expose an additional package, you can annotate that package with `@NamedInterface`.

This design allows other modules to depend on a stable business interface without knowing how services are implemented, how data is persisted, or which adapters are used. This lesson walks through how to organize APIs and implementations, how to expose named interfaces, how to restrict dependencies, and how to verify boundaries.

## Objectives

After this lesson, you will be able to:

- Distinguish an application module's public API from its internal implementation.
- Organize packages so that interfaces reside in the API and implementations reside in the `internal` package.
- Explain the roles of Java visibility and Spring Modulith architecture verification.
- Expose an additional package with `@NamedInterface`.
- Restrict dependencies to a specific named interface using `@ApplicationModule`.
- Avoid leaking a module's repositories, entities, or infrastructure details through its API.
- Use `ApplicationModules.verify()` to detect other modules accessing internal implementations.

## API and Implementation in an Application Module

An application module typically has three parts:

- **Provided API:** Spring beans and application events that the module exposes for other modules to use.
- **Internal implementation:** implementation components not intended for access by other modules.
- **Required API:** APIs or events provided by other modules that the current module uses.

For example, the `orders` module provides order creation functionality. Other modules need to know how to request creating an order and receive the result, without needing to know which repository `orders` uses or how it stores state.

```text
com.acme
├── Application.java
├── orders
│   ├── OrderManagement.java          # Public API
│   └── internal
│       ├── DefaultOrderManagement.java
│       └── OrderRepository.java
└── shipping
    └── ShippingService.java
```

According to Spring Modulith's default convention:

- `com.acme.orders` is the API package of the `orders` module.
- `com.acme.orders.internal` and other subpackages are internal to the module.
- The `shipping` module is permitted to depend on types in the `orders` root package.
- The `shipping` module is not permitted to depend on types in `orders.internal`.

This rule is enforced during module model verification. It helps the team preserve boundaries as the codebase grows and multiple developers contribute.

## Placing the Interface in the API Package

Place the interface describing the business capability provided by the module in the root package. For example:

```java
package com.acme.orders;

import java.util.UUID;

public interface OrderManagement {

    UUID placeOrder(CreateOrderCommand command);
}
```

`CreateOrderCommand` is a public data type of the contract, for example:

```java
package com.acme.orders;

import java.util.UUID;

public record CreateOrderCommand(UUID customerId) {}
```

`OrderManagement` describes the action the caller needs to perform. It does not contain order persistence logic and does not depend on a specific implementation.

The implementation resides in the internal package:

```java
package com.acme.orders.internal;

import java.util.UUID;

import com.acme.orders.CreateOrderCommand;
import com.acme.orders.OrderManagement;
import org.springframework.stereotype.Service;

@Service
public class DefaultOrderManagement implements OrderManagement {

    private final OrderRepository repository;

    DefaultOrderManagement(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public UUID placeOrder(CreateOrderCommand command) {
        // Validate business rules and persist the order.
        return repository.save(Order.create(command)).getId();
    }
}
```

Types such as `OrderRepository` and `Order` can also reside in the `internal` package. They serve the implementation of `orders`, not the contract that other modules need to know about.

The `shipping` module depends only on the interface:

```java
package com.acme.shipping;

import com.acme.orders.CreateOrderCommand;
import com.acme.orders.OrderManagement;
import org.springframework.stereotype.Service;

@Service
class ShippingService {

    private final OrderManagement orderManagement;

    ShippingService(OrderManagement orderManagement) {
        this.orderManagement = orderManagement;
    }

    void createOrder(CreateOrderCommand command) {
        orderManagement.placeOrder(command);
    }
}
```

Spring injects the bean implementing `OrderManagement` into `ShippingService`. The caller only knows the public contract; replacing `DefaultOrderManagement` with another implementation does not force `shipping` to change, as long as the contract remains compatible.

In this example, `CreateOrderCommand` is also part of the contract. Every data type appearing in API signatures must be treated as part of the public contract. If a command contains a JPA entity or a type that exists only in `internal`, the module using the API gets pulled into implementation details. Use DTOs, commands, queries, or value objects with stable semantics that belong to the API scope.

## The `internal` Package Is Not a Java Compiler Barrier

Java distinguishes `public`, `protected`, package-private, and `private`. However, a subpackage such as `com.acme.orders.internal` is a separate Java package from `com.acme.orders`. A `public` class in a subpackage can be imported by code in another package at the language level.

This is often necessary when an internal implementation must be referenced by Spring or by another type within the module. Therefore, simply naming a package `internal` is not enough to prevent other modules from using it.

Spring Modulith adds architectural verification: types in subpackages are not treated as the default public API. If `shipping` imports `com.acme.orders.internal.DefaultOrderManagement`, `ApplicationModules.verify()` reports a dependency violation into an internal implementation.

Java visibility still has value. Use package-private or `private` whenever possible to reduce accessibility right at the language level. For types that must be `public`, rely on module rules and architecture tests to preserve the boundary.

Spring Modulith verifies structure and dependencies in the module model; it does not replace runtime authorization systems, does not block reflection access, and does not automatically turn packages into Java modules. Do not treat `internal` as a security mechanism.

## When You Need to Expose Interfaces in a Subpackage

A module may need to expose multiple API groups, such as a core business API and an SPI for extensions. Instead of putting every type into the root package, create a separate package and annotate it with `@NamedInterface`.

Example structure:

```text
com.acme.orders
├── OrderManagement.java
├── spi
│   ├── package-info.java
│   └── OrderFulfillmentPolicy.java
└── internal
    ├── DefaultOrderManagement.java
    └── JpaOrderRepository.java
```

File `com.acme.orders.spi/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.orders.spi;
```

The interface exposed in this package:

```java
package com.acme.orders.spi;

public interface OrderFulfillmentPolicy {

    boolean canFulfill(OrderRequest request);
}
```

Once the `spi` package is marked as a named interface, code in other modules can reference types in that package. The `internal` package remains closed under the default rule.

A named interface is a named architectural contract, not a special kind of Java interface. `@NamedInterface` marks a package or type so Spring Modulith includes the corresponding types in the exposed API surface. The name `spi` helps readers understand the purpose of the API group and allows other modules to declare precise dependencies.

## Restricting Dependencies to the Exact Named Interface

A consuming module can explicitly declare which modules and named interfaces it is allowed to use with `@ApplicationModule`. For example, `shipping` only needs the SPI of `orders`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: spi"
)
package com.acme.shipping;
```

When declaring this specific dependency, `shipping` is allowed to reference types belonging to `orders::spi`. Under this configuration, it is not allowed to reference `OrderManagement` in the root package or types in `orders.internal`. If a module needs both the root API and the `spi` named interface, declare both dependencies, for example `allowedDependencies = { "orders", "orders :: spi" }`.

Spring Modulith also supports the following notations:

- `orders :: *`: permits all explicitly declared named interfaces of `orders`, excluding the root package.
- `orders :: **`: permits the root package and all exposed named interfaces of `orders`.

Use wildcards only when a module genuinely needs that entire API surface. Declaring specific dependencies makes it clear during reviews which contracts a module depends on and reduces the risk of accidentally using a new API without an architectural decision.

If a module does not declare `allowedDependencies`, the default exposed API packages can be referenced according to Spring Modulith rules. When a project wants tighter control, declare dependencies explicitly and verify them with `verify()`.

## Distinguishing Public API from Implementation Details

An interface should only be exposed when it expresses a capability the module commits to providing. Do not move all existing classes into the API just because another module wants to use them.

| Should expose | Should keep internal |
|---|---|
| Interfaces describing use cases or capabilities | Services implementing use cases |
| Stable commands, queries, results, and value objects | JPA entities and repositories |
| Business events other modules need to listen to | Event handlers and listener implementations |
| SPIs that the module allows other modules to extend | Adapters, clients, and infrastructure configuration |
| Exceptions belonging to the business contract | Technical exceptions from persistence or HTTP clients |

For example, `OrderManagement.placeOrder(CreateOrderCommand)` is a contract with business meaning. `JpaOrderRepository.save(OrderEntity)` is a storage detail. If the API accepts `OrderEntity` or returns a repository object, callers become coupled to how `orders` implements persistence.

Inspect indirect signatures as well. An API might not mention an internal class in a method name yet still expose it through generic types, superclasses, annotations, or exceptions. Public types should reside in the API package or a deliberately exposed named interface.

## Verifying Boundaries with Spring Modulith

Create an architecture test to verify the module arrangement:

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

This test helps catch other modules accessing internal types, disallowed dependencies, and other architectural violations. Run it in CI so import or package changes do not accidentally widen the API.

When you need to inspect the model detected by Spring Modulith, you can print the modules to the log in a test:

```java
var modules = ApplicationModules.of(Application.class);
modules.forEach(System.out::println);
```

The printed output helps identify module base packages, Spring beans, and component visibility. Use it to confirm that `OrderManagement` is recognized as API while `DefaultOrderManagement` and repositories reside in internals.

Architecture tests must use the proper application class and the application's detection configuration. If a module is opened via `@ApplicationModule(type = Type.OPEN)`, types in subpackages may be treated as accessible from other modules. The open mechanism primarily assists legacy codebases during migration; for modules with well-defined boundaries, keep the closed model and expose each needed package via a named interface.

## Workflow for Designing APIs and Internals

When creating or refactoring a module, follow this sequence:

1. Identify the capabilities the module provides and the use cases other modules need to invoke.
2. Define interfaces or events expressing the business contract in the root package.
3. Place implementations, repositories, adapters, and configuration in subpackages such as `internal`, `persistence`, or `integration`.
4. Review API signatures to avoid leaking entities, repositories, and infrastructure types.
5. If there are additional API groups, create dedicated packages and annotate them with `@NamedInterface` using names that clearly express their purpose.
6. In consuming modules, declare `allowedDependencies` targeting the exact modules or named interfaces needed when the project requires explicit dependencies.
7. Run `ApplicationModules.verify()` and review the module arrangement in CI.
8. When changing an API, assess compatibility impact on modules using that contract.

## Common Mistakes

| Design mistake | Consequence | Resolution |
|---|---|---|
| Moving repositories or entities to the root package | Other modules become coupled to persistence | Expose a business interface and stable DTOs |
| Leaving implementations in the root package | Implementations unintentionally become part of the default API | Move implementations into a subpackage |
| Letting other modules import an `internal` class because it is `public` | Dependencies cross the architectural boundary | Use only exposed APIs and enable `verify()` in CI |
| Creating `spi` but forgetting `@NamedInterface` | The subpackage is still treated as internal | Annotate the package with `package-info.java` |
| Declaring `orders :: **` when only one SPI is needed | The consuming module is allowed to use more APIs than needed | Declare `orders :: spi` or specific dependencies |
| Returning an internal type from an API | Implementation leaks indirectly through the signature | Move the result type to the API or a named interface |
| Opening the module with `Type.OPEN` to bypass access errors | Subpackages may become broadly accessible | Expose only the needed package with a named interface |

## Self-Check Exercise

The `billing` module provides invoice calculation functionality. Currently, the `orders` module imports `billing.internal.JpaInvoiceRepository` to query invoices and `billing.internal.InvoiceEntity` to display data. The team wants to move toward a clear API while still supporting a reporting module that extends fee calculation logic.

Redesign the structure:

1. Which interface should reside in the `billing` root package for `orders` to request invoice calculation?
2. Which types should stay in `billing.internal`?
3. If the reporting module needs to provide a fee calculation strategy to `billing`, which package should hold the SPI and what annotation is needed?
4. Which named interface do `billing` and `reporting` need to depend on so neither imports the other's implementations?
5. How would you write `allowedDependencies` to allow only the modules that need the exact contract?
6. Which test will catch it if `orders` continues importing `JpaInvoiceRepository`?

One design approach is to expose `InvoiceManagement` in the `billing` root package, keep `JpaInvoiceRepository` and `InvoiceEntity` in `billing.internal`, and create a `billing.spi` package with `@NamedInterface("spi")` if the module needs an extension point. Both the API and SPI should use stable commands, results, or value objects. After configuring dependencies, `ApplicationModules.verify()` should catch any reference from `orders` to the internal repository.

## Conclusion

The public API defines what a module commits to providing; internal packages contain how the module fulfills that commitment. Place stable interfaces and contracts in the root package or a named interface, keep implementation services and infrastructure details in subpackages, and use `ApplicationModules.verify()` to enforce dependencies. Clear boundaries allow a module to evolve its implementation without forcing consuming modules to change alongside it.

## References

- [Spring Modulith Reference — Fundamentals: Simple and Advanced Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.named-interfaces)
- [Spring Modulith API — `NamedInterface`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
