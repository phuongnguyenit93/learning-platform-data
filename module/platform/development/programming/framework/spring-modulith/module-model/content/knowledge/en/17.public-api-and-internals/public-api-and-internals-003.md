# References to Internal Classes Are Reported as Violations

In a modular monolith, a module may contain many `public` classes so that different packages within the same module can use them. However, Java's `public` modifier only determines accessibility at the language level; it does not mean the class has become an API that other modules are allowed to depend on.

With Spring Modulith's default closed application modules, the root package is the default API. Subpackages not exposed as a Named Interface are treated as internal implementation. Consequently, another module can compile successfully when importing a `public` class from an `internal` package, yet `ApplicationModules.verify()` still reports an architectural violation.

## 1. `public` Does Not Mean Module Public API

Suppose the application has two modules, `order` and `shipping`:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       ├── OrderRepository.java
│       └── OrderService.java
└── shipping
    └── ShippingService.java
```

`OrderManagement` resides in the root package `com.acme.shop.order`, so it belongs to the default API of the `order` module. `OrderRepository` and `OrderService` reside in the subpackage `order.internal`; they are implementation details of the module.

A class in a subpackage may need the `public` modifier so that a class in another package belonging to the same module can use it. Java does not treat a subpackage as the same package as its parent package. Therefore, package-private members in `com.acme.shop.order` do not automatically extend to `com.acme.shop.order.internal`.

```java
package com.acme.shop.order.internal;

public class OrderRepository {
    // Data access details of the order module.
}
```

The `public` modifier allows Java code outside the `order.internal` package to reference this class. However, in Spring Modulith's module model, the `order.internal` package remains an internal package because the `order` module has not exposed it.

## 2. How Does a Reference to an Internal Class Create a Violation?

Suppose `shipping` directly injects `order`'s repository:

```java
package com.acme.shop.shipping;

import com.acme.shop.order.internal.OrderRepository;
import org.springframework.stereotype.Service;

@Service
class ShippingService {

    private final OrderRepository orders;

    ShippingService(OrderRepository orders) {
        this.orders = orders;
    }
}
```

The code above compiles if `OrderRepository` is `public` and the Java dependency is on the classpath. However, the `shipping` module is referencing a type in an internal package of the `order` module.

Spring Modulith checks dependencies between modules and rejects a consuming module accessing types in an internal package of a providing module. The violation does not depend on whether the class is marked `public` or package-private; what matters is which package the type resides in and whether that package is exposed.

A reference to an internal class can appear in many places:

- A field or constructor parameter of a Spring bean.
- A parameter type or return type of a method.
- A generic type such as `List<OrderEntity>` or `Optional<InternalResult>`.
- A superclass or interface that a class in another module extends or implements.
- An annotation, record component, or public API signature that mentions an internal type.
- A direct import used in production code or tests belonging to another module.

Method calls are not the only thing that creates coupling. The mere appearance of an internal type in a signature that another module depends on exposes that module to the implementation details of the type's owning module.

## 3. `ApplicationModules.verify()` Detects Violations

Build the module model from the Spring Boot application class and run verification:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

During verification, Spring Modulith identifies the source module, target module, and the package containing the referenced type. If the source module accesses an internal package of a closed module, verification produces an architectural violation and the test fails.

You can retrieve the set of violations to inspect or handle before deciding to throw an exception:

```java
var violations = ApplicationModules.of(ShopApplication.class)
        .detectViolations();

violations.throwIfPresent();
```

The diagnostic typically indicates which module creates the reference and which type or package is being accessed. When reading the output, trace both the source type and the target type to find the exact signature or import causing the coupling.

`verify()` is an architectural check on the module model. It does not replace the Java compiler and does not prevent the compiler from emitting bytecode for that reference. Therefore, "the project compiles" does not prove that modules are using valid APIs.

## 4. Distinguishing Internal Access Errors from `allowedDependencies` Errors

These two rules are independent and can occur together:

| Rule | Question checked | Example violation |
| --- | --- | --- |
| API package boundary | Does the source module access a type in an internal package of the target module? | `shipping` imports `order.internal.OrderRepository` |
| `allowedDependencies` | Is the source module allowed to depend on the target module? | `shipping` calls `order.OrderManagement` but the allowlist does not include `order` |

Suppose `shipping` declares:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order"
)
package com.acme.shop.shipping;
```

This declaration allows dependencies on the default API of the `order` module. It does not open the `order.internal` package. If `ShippingService` still imports `OrderRepository`, verification continues to report an internal access violation.

Conversely, if `shipping` properly uses `OrderManagement` in the root package but is not yet permitted to depend on `order`, the error is in the allowlist. In that case, you need to decide whether the `shipping -> order` relationship matches the intended design before updating `allowedDependencies`.

## 5. Preferred Fix: Expose an API Based on Business Needs

If `shipping` needs to query order information, the `order` module should expose a contract describing that exact need:

```java
package com.acme.shop.order;

import java.util.Optional;

public interface OrderLookup {

    Optional<OrderSummary> findSummary(OrderId id);
}
```

The implementation remains in the internal package:

```java
package com.acme.shop.order.internal;

import com.acme.shop.order.OrderLookup;
import com.acme.shop.order.OrderId;
import com.acme.shop.order.OrderSummary;
import org.springframework.stereotype.Service;

import java.util.Optional;

@Service
class OrderLookupService implements OrderLookup {

    private final OrderRepository orders;

    OrderLookupService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public Optional<OrderSummary> findSummary(OrderId id) {
        return orders.findById(id).map(OrderSummary::from);
    }
}
```

The `shipping` module depends only on the public abstraction:

```java
package com.acme.shop.shipping;

import com.acme.shop.order.OrderLookup;
import org.springframework.stereotype.Service;

@Service
class ShippingService {

    private final OrderLookup orders;

    ShippingService(OrderLookup orders) {
        this.orders = orders;
    }
}
```

As a result, `order` still owns the repository and how data is queried. `shipping` only knows the `OrderLookup` contract and the `OrderSummary` DTO that the `order` module deliberately exposes. The owning module can change JPA, queries, or schemas without forcing consumers to know those details.

## 6. When Should You Use a Named Interface?

If a module has multiple API groups residing in subpackages, you can expose only the required package with `@NamedInterface` instead of moving every type into the root package.

For example, the `order` module has an integration package:

```text
order
├── OrderManagement.java
├── integration
│   ├── package-info.java
│   ├── OrderLookup.java
│   └── OrderSummary.java
└── internal
    └── OrderRepository.java
```

Annotate the `integration` package:

```java
@org.springframework.modulith.NamedInterface("integration")
package com.acme.shop.order.integration;
```

The `shipping` module only needs to depend on this Named Interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: integration"
)
package com.acme.shop.shipping;
```

The consumer is allowed to use types in the `order.integration` package, yet still cannot access `order.internal`. Named Interfaces make it clear when a module provides a specialized secondary contract.

Do not expose a package just because a consumer accidentally imported an internal class. Before creating a Named Interface, determine whether the type is genuinely a contract that needs long-term support or merely an implementation detail that should be replaced by a smaller API.

## 7. Use Application Events If Consumers Only Need to React

In some cases, another module does not need to call a repository or query directly. It only needs to know that a business fact has occurred. In that situation, the owning module can publish an event:

```java
package com.acme.shop.order.events;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(UUID orderId, Instant occurredAt) {
}
```

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.order.events;
```

The `shipping` module registers a listener for the event:

```java
package com.acme.shop.shipping;

import com.acme.shop.order.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShippingOrderEvents {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Prepare shipment using orderId.
    }
}
```

With this approach, `shipping` depends on the `order :: events` event contract, not on `order`'s internal repository or service. This is an appropriate choice when a consumer needs to react after a business operation completes and does not require a synchronous result from the publishing module.

## 8. Fixes That Do Not Properly Address the Boundary

Certain changes may allow the code to compile or reduce verification errors without improving the design:

| Approach | Why it is unsuitable |
| --- | --- |
| Making the internal class `public` | Java permits access, but the package remains internal to a closed module |
| Adding the module to `allowedDependencies` | The allowlist does not expose internal packages |
| Moving the repository into the root package just to make it importable | The repository can unintentionally become part of the public API |
| Marking the module `OPEN` so any consumer can access internals | Expands access across the entire module and weakens encapsulation; this is not the default fix for a bad reference |
| Creating a Named Interface for an entire internal package | Turns many implementation details into a public contract without a clear need |

If a module is marked `Type.OPEN`, Spring Modulith permits access to its subpackages during boundary verification. This can be useful when migrating a legacy codebase, but it weakens protection of internal packages. Use it deliberately and with a plan to close the module later.

## 9. How to Trace and Resolve a Violation

When `verify()` reports that a module references an internal class, follow this sequence:

1. Identify the source module and target module in the diagnostic.
2. Locate the source type referencing the target type, including references in constructors, fields, generics, or method signatures.
3. Confirm whether the target type resides in the root package, a Named Interface, or an internal package of the target module.
4. Ask whether the source module genuinely needs a business operation, query data, or only needs to receive an event.
5. Choose the appropriate root API package, Named Interface, or event contract.
6. If the module relationship is intentional, declare `allowedDependencies` on the consuming module.
7. Re-run `ApplicationModules.verify()` and related behavioral tests.

If an internal class is used by several other modules, do not rush to expose that entire class. Identify the specific responsibility consumers actually need and design a smaller contract. A narrow API is usually more stable than exposing a repository or implementation service to multiple modules.

## 10. Common Misconceptions

| Statement | Accurate understanding |
| --- | --- |
| A `public` class is always part of the module's public API. | Java visibility and module API boundaries are two distinct concepts. |
| A subpackage is part of its parent package. | Java treats each package as a separate namespace; package-private does not automatically extend to subpackages. |
| If importing an internal class compiles, the architecture is valid. | `ApplicationModules.verify()` checks package boundaries at the module level. |
| `allowedDependencies` grants access to every class in the target module. | It permits dependencies on the specified module/interface; internal packages remain protected. |
| Only method calls create violations. | Types in fields, constructors, generics, inheritance, or method signatures also create references. |
| Opening a module is a quick and safe fix. | `OPEN` relaxes the internal boundary of the whole module and should be considered a transitional step. |
| A Named Interface is just a package name. | It is a contract exposed by the module, requiring a clear purpose and consumers. |

## 11. Takeaways

References to internal classes are reported as violations by Spring Modulith when a source module references a type located in an unexposed subpackage of a closed module. The class may be `public` and the code may still compile, but that does not turn an internal package into a module API.

When encountering an error, identify the source type, target type, and the package owning the target. Replace references to internal repositories or services with a business API in the root package, a narrow Named Interface, or an event contract depending on the need. `allowedDependencies` only controls which modules are permitted to be used; it does not open internal packages. Finally, run `ApplicationModules.verify()` to confirm the boundary has been restored.

## References

- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Advanced Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
