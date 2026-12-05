# An API Type Is Reported as Internal

A type can be declared `public` in Java and still be treated as internal by Spring Modulith. These two concepts check two different things: Java visibility determines whether code can reference a type at the language level; module visibility determines whether another application module is allowed to depend on that type.

By default convention, the root package of an application module is its API package. Subpackages such as `internal`, `service`, `persistence`, or `api` are all treated as internal until explicitly exposed using a named interface. Consequently, a `public` interface inside `com.acme.orders.api` can still be reported as internal if that package has not been annotated with `@NamedInterface`.

This lesson guides you through identifying the actual module base package, reading `ApplicationModules` output, distinguishing internal access errors from `allowedDependencies` errors, exposing APIs via the root package or named interfaces, and re-checking with verification.

## Objectives

After this lesson, you will be able to:

- Distinguish Java `public` from Spring Modulith API visibility.
- Explain why a type in a subpackage remains internal even when declared `public`.
- Identify the actual module base package from the application root and module detection.
- Distinguish root package APIs, named interfaces, nested modules, and internal packages.
- Expose additional packages using `@NamedInterface` or `@PackageInfo` type metadata.
- Check the effect of `allowedDependencies` and the `module :: interface` syntax.
- Distinguish architecture verification violations from IDE warnings or Spring bean wiring errors.
- Fix dependencies by moving contracts to the right API boundary and re-verifying.

## Java visibility and module visibility are two different layers

In Java, `public` allows a type to be referenced from another package if Java modules and the classpath permit. Spring Modulith applies an extra rule at the application module level to decide which packages are exposed to other modules.

Example:

```text
com.acme
├── Application.java
├── orders
│   ├── OrderManagement.java
│   └── api
│       └── OrderLookup.java
└── shipping
    └── ShippingService.java
```

Suppose `OrderLookup` is declared as follows:

```java
package com.acme.orders.api;

import java.util.UUID;

import com.acme.orders.OrderSummary;

public interface OrderLookup {
    OrderSummary findById(UUID orderId);
}
```

This type is `public` in Java. However, `com.acme.orders.api` is a subpackage of the `orders` module, so Spring Modulith treats it as internal by default. If `shipping` imports `OrderLookup`, module verification may report an internal package access violation.

In this structure, the default API is the package `com.acme.orders`, not every package with a suggestive name like `api`, `public`, or `service`.

```mermaid
flowchart TD
    Root[com.acme application root]
    Orders[com.acme.orders<br/>Module orders]
    OrdersApi[com.acme.orders.api<br/>Internal by default]
    OrdersInternal[com.acme.orders.internal<br/>Internal]
    Shipping[com.acme.shipping<br/>Module shipping]
    Root --> Orders
    Root --> Shipping
    Orders --> OrdersApi
    Orders --> OrdersInternal
    Shipping -. import OrderLookup .-> OrdersApi
```

The Java compiler accepts that import because the interface is `public`. Spring Modulith is the layer that checks module boundaries and rejects dependencies into an internal package.

## Identify the module base package before fixing

Do not start by adding `@NamedInterface` immediately. First, determine which package Spring Modulith regards as the module base package.

The application root is usually the package containing the `@SpringBootApplication` class. By default, each direct subpackage of the root is treated as an application module. For example, if `Application.java` resides in `com.acme`, the `orders` module has base package `com.acme.orders`.

Build the model and print the modules:

```java
import org.springframework.modulith.core.ApplicationModules;

var modules = ApplicationModules.of(Application.class);
modules.forEach(System.out::println);
```

The output shows each logical name, base package, and discovered Spring beans. It also indicates which beans are considered API and which are internal. Confirm:

- Whether the module's logical name matches the declared dependency.
- Whether the base package is the package you consider the root API.
- Which package the type reported as internal actually lives in.
- Whether that package is a root package, named interface, nested module, or ordinary subpackage.

If the application class sits in `com.acme.platform`, the module may be `com.acme.platform.orders` rather than `com.acme.orders`. Moving an interface into the wrong package `com.acme.orders` will not make it part of the API of a module detected at `com.acme.platform.orders`.

If you use `@Modulithic(additionalPackages = …)`, a custom `ApplicationModuleDetectionStrategy`, or `explicitly-annotated`, check that configuration as well. Module detection determines module scope before Spring Modulith evaluates the visibility of individual types.

## Read the exact error type

Not every dependency error means a type is internal. Read the verification message and identify which rule was violated:

| Clue in error | Meaning | What to check |
|---|---|---|
| Access to an internal type/package | Consumer references a type in an unexposed package | Check base package and named interfaces |
| Dependency not allowed / not explicitly allowed | Module specifies `allowedDependencies`, but the dependency is not declared | Check logical module name and named interface in the allowlist |
| Cyclic dependency | The module graph contains a cycle | Check dependencies in both directions and `OPEN` modules |
| Cannot resolve bean / no qualifying bean | Spring cannot find a bean to inject | Check component scan, bean registration, and runtime wiring |
| Class/package missing from module model | Module detection or package root does not cover the type | Check application root, strategy, and additional packages |

`ApplicationModules.verify()` checks the module graph, internal access, and explicit allowed dependencies. It does not replace Spring context startup for confirming that every bean is registered.

## Case 1: The needed type actually belongs in the root API package

If the type is a primary contract that the module intends to provide, the simplest option is to place the type in the module's base package.

Before fixing:

```text
com.acme.orders
├── service
│   └── OrderManagement.java
└── internal
    └── DefaultOrderManagement.java
```

After moving the contract to the root:

```text
com.acme.orders
├── OrderManagement.java
├── OrderSummary.java
└── internal
    └── DefaultOrderManagement.java
```

API:

```java
package com.acme.orders;

import java.util.UUID;

public interface OrderManagement {
    OrderSummary findOrder(UUID orderId);
}
```

The implementation remains in a subpackage:

```java
package com.acme.orders.internal;

import java.util.UUID;

import com.acme.orders.OrderManagement;
import com.acme.orders.OrderSummary;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderManagement implements OrderManagement {

    @Override
    public OrderSummary findOrder(UUID orderId) {
        // Access repository and map internal data to the API result.
        return null;
    }
}
```

The consumer depends only on the interface:

```java
package com.acme.shipping;

import com.acme.orders.OrderManagement;
import org.springframework.stereotype.Service;

@Service
class ShippingService {

    private final OrderManagement orders;

    ShippingService(OrderManagement orders) {
        this.orders = orders;
    }
}
```

Do not inject `DefaultOrderManagement` from the `internal` package. Spring can instantiate the implementation bean and inject it through the exposed interface. The consumer does not need to know the concrete implementation class.

## Case 2: The type belongs to an additional API package

If you want to keep types in subpackages to organize contracts by group, expose that package with a named interface.

Example structure:

```text
com.acme.orders
├── OrderManagement.java
├── events
│   ├── package-info.java
│   └── OrderCompleted.java
└── internal
    └── DefaultOrderManagement.java
```

In `com.acme.orders.events/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.orders.events;
```

Event type:

```java
package com.acme.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderCompleted(UUID orderId, Instant completedAt) {}
```

The `events` package is now a named interface named `events`. Other modules can reference types in that package.

### Using type metadata when there is no `package-info.java`

In Kotlin or when using a type instead of package-info, place `@PackageInfo` and `@NamedInterface` on a class inside the package to expose:

```kotlin
package com.acme.orders.events

import org.springframework.modulith.NamedInterface
import org.springframework.modulith.PackageInfo

@PackageInfo
@NamedInterface("events")
class EventsMetadata
```

`@PackageInfo` marks the type as an alternative package metadata source. `@NamedInterface("events")` is the annotation that exposes the package as an API. Do not place `@PackageInfo` directly before a package declaration in Java; this annotation targets `TYPE`.

### Declaring dependencies on a named interface

If a consumer module uses `allowedDependencies`, declare the exact module identifier and named interface name:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.acme.notifications;
```

The consumer is now allowed to reference `com.acme.orders.events`. It is not automatically allowed to reference the root API `com.acme.orders` solely because `orders :: events` was declared.

## Case 3: Confusing a named interface with a nested application module

A subpackage annotated with `@ApplicationModule` can become a nested application module. That creates a new module boundary rather than exposing an additional package of the parent module.

Distinguish them:

| Annotation | Meaning |
|---|---|
| `@NamedInterface("api")` | Exposes a subpackage as an API package of the parent module |
| `@ApplicationModule` on a subpackage | Creates a nested application module with its own boundary |
| `@PackageInfo` | Marks a type as a source of package metadata; does not expose an API by itself |
| `@ApplicationModule(type = OPEN)` on the parent module | Widens access to subpackages during legacy migration |

If the goal is simply to let the `shipping` module use `OrderLookup` in `orders.api`, use `@NamedInterface("api")`. Only create a nested module when the subpackage truly has its own module responsibility and lifecycle.

## Case 4: `allowedDependencies` restricts the API being used

A type may reside in the right API package, yet the consumer is still rejected because `allowedDependencies` does not yet allow that module or named interface.

For example, the consumer allows only `orders::events`:

```java
@ApplicationModule(
    allowedDependencies = "orders :: events"
)
package com.acme.shipping;
```

If `ShippingService` imports `com.acme.orders.OrderManagement` from the root package, the error is that the dependency is not allowed under the current declaration. This is not an error caused by the type being in an internal package.

Common declaration forms:

| Declaration | Allowed scope |
|---|---|
| `"orders"` | Dependency on the `orders` module via its exposed API |
| `"orders :: events"` | Only the `events` named interface |
| `"orders :: *"` | All declared named interfaces, excluding the base package |
| `"orders :: **"` | Base package and all declared named interfaces |

Choose the smallest scope matching the contract the consumer needs. If the consumer needs both the root API and named interfaces, declare `orders` or `orders :: **` according to the dependency policy your team wants to enforce.

## Case 5: The module is OPEN or CLOSED

A `CLOSED` module is the default mode. Only the base package and exposed named interfaces may be referenced by other modules.

An `OPEN` module allows other modules to access internal types in general; types in subpackages are placed into an unnamed interface, except types already assigned to another named interface. This mode is useful when modularizing a legacy codebase incrementally.

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.orders;
```

If a module is already `OPEN` yet a type is still reported as internal, re-check the module model, actual package, and dependency kind in the message. The type may lie outside the module base package, belong to a separate nested module, or be restricted by a dependency declaration.

Do not open an entire module just to hide a single API error. `OPEN` relaxes internal access and weakens several architectural checks; use it as a time-bounded transitional state.

## Verify with `ApplicationModules.verify()`

After fixing packages or metadata, run model verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void verifiesModuleApiAccess() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

If you need to inspect violations before throwing an exception:

```java
var violations = ApplicationModules.of(Application.class)
    .detectViolations();

violations.getMessages().forEach(System.err::println);
violations.throwIfPresent();
```

When checking manually, print the model first:

```java
var modules = ApplicationModules.of(Application.class);
modules.forEach(System.out::println);
```

Confirm that the module base packages and API beans display properly. Only then inspect the violation to see which package the consumer is accessing.

## Step-by-step diagnostic workflow

When an API type is reported as internal, follow these steps in order:

1. **Read the full violation.** Record the consumer module, the target module, and the reported fully qualified class name.
2. **Check the type's Java package.** Determine whether the type is in the root package or a subpackage.
3. **Print the module model.** Use `ApplicationModules.of(Application.class)` to confirm the base package and logical module name.
4. **Check detection.** Verify whether the application root, `additionalPackages`, `explicitly-annotated`, or a custom strategy detects the right modules.
5. **Choose the API boundary.** If the type is a primary API, move it to the base package; if it is an additional API, declare a named interface.
6. **Check metadata annotations.** For Java, verify `package-info.java` is in the right package; for Kotlin, use `@PackageInfo` on the metadata type alongside `@NamedInterface`.
7. **Check the dependency allowlist.** Ensure `allowedDependencies` permits the exact module and interface used by the consumer.
8. **Check nested/open modules.** Confirm the package has not accidentally become a nested module and that `OPEN`/`CLOSED` matches intent.
9. **Re-run model verification.** Use `verify()` or `detectViolations().throwIfPresent()`.
10. **Check runtime wiring separately.** If the interface is valid yet Spring cannot inject the bean, use a module integration test to check bean registration and component scanning.

```mermaid
flowchart TD
    Error[API type reported as internal]
    Package[Check package and module base package]
    Root{Type in root package?}
    Named[Annotate package with NamedInterface]
    Allow{Allowed by allowedDependencies?}
    Config[Fix module identifier / named interface allowlist]
    Verify[Run ApplicationModules.verify]
    Runtime[Check Spring bean wiring if errors remain]
    Done[Valid boundary]
    Error --> Package --> Root
    Root -->|Yes| Allow
    Root -->|No, primary API needed| Move[Move contract to root package]
    Root -->|No, additional API needed| Named
    Move --> Allow
    Named --> Allow
    Allow -->|No| Config --> Verify
    Allow -->|Yes| Verify
    Verify -->|Pass| Runtime
    Runtime --> Done
```

## Combined example: exposing `OrderLookup`

Initially, the `shipping` module imports directly:

```java
import com.acme.orders.persistence.OrderRepository;
```

This is a dependency on a persistence implementation. Replace it with a query contract:

```java
package com.acme.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderLookup {
    Optional<OrderSummary> findById(UUID orderId);
}
```

The returned DTO also resides in the API package:

```java
package com.acme.orders;

import java.util.UUID;

public record OrderSummary(UUID id, String status) {}
```

Implementation inside the module:

```java
package com.acme.orders.internal;

import java.util.Optional;
import java.util.UUID;

import com.acme.orders.OrderLookup;
import com.acme.orders.OrderSummary;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderLookup implements OrderLookup {

    @Override
    public Optional<OrderSummary> findById(UUID orderId) {
        // Repository is accessed internally and mapped to the public DTO.
        return Optional.empty();
    }
}
```

Consumer:

```java
package com.acme.shipping;

import com.acme.orders.OrderLookup;
import org.springframework.stereotype.Service;

@Service
class ShippingService {
    private final OrderLookup orders;

    ShippingService(OrderLookup orders) {
        this.orders = orders;
    }
}
```

If `shipping` declares explicit dependencies:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shipping;
```

Now the consumer depends only on the `OrderLookup` contract and `OrderSummary`. The repository and persistence entities remain owned by the `orders` module.

## Common mistakes

| Mistake | Why it happens | How to fix |
|---|---|---|
| Changed class to `public`, yet still reported as internal | Java visibility does not expose a package to other modules | Move type to root or use a named interface |
| Placed type in a package named `api` without `@NamedInterface` | Package names do not automatically create API boundaries | Annotate the package with `@NamedInterface` |
| Placed `@NamedInterface` on a different package than the type | Metadata does not apply to the package containing the type | Put the annotation in the right `package-info.java` or type metadata of that package |
| Used `@PackageInfo` directly on a package declaration | `@PackageInfo` targets `TYPE` | Use `@NamedInterface` in `package-info.java`, or `@PackageInfo` on a metadata class |
| Used `@ApplicationModule` for a package meant to expose an API | The package may become a nested module | Use `@NamedInterface` if you only want an additional API package |
| Consumer uses implementation class instead of interface | Dependency still points into an internal package | Inject the interface from the API package |
| `allowedDependencies` only permits `orders :: events`, yet consumer uses root API | Allowlist opens only the named interface listed | Permit `orders` or `orders :: **` as needed |
| API resides outside the module base package | Module detection is selecting a different root | Check application root and detection strategy |
| IDE warns internal while model tests pass | IDE may use a different model/cache/configuration or a different warning type | Print the module model and run verification with the same application class and configuration |

## Checklist before concluding the API is exposed

- [ ] The type is in the module's base package or a package exposed via a named interface.
- [ ] The module base package is confirmed from `ApplicationModules` output.
- [ ] Package metadata is located in the exact package containing the type.
- [ ] `@PackageInfo` is used only on type metadata, not directly on a package declaration.
- [ ] Subpackages are not mistakenly annotated as nested application modules.
- [ ] Consumers import exposed interfaces/DTOs instead of internal implementations, repositories, or entities.
- [ ] `allowedDependencies` permits the exact module and named interface.
- [ ] `ApplicationModules.verify()` passes.
- [ ] If injection errors remain, a Spring runtime test confirms the implementation bean is registered and implements the right API.

## Self-assessment exercise

An application has an `orders` module with this structure:

```text
com.acme.orders
├── OrderManagement.java
├── api
│   └── OrderLookup.java
└── internal
    └── JpaOrderRepository.java
```

`OrderLookup` is `public`, yet the `shipping` module imports this type and `ApplicationModules.verify()` reports internal package access. `shipping` also declares `allowedDependencies = "orders :: events"`.

Answer:

1. Why is `public interface OrderLookup` still considered internal?
2. What ways exist to expose `com.acme.orders.api`?
3. If you want to keep `OrderLookup` in the `api` package, which annotation is needed and where should it be placed?
4. Why does `allowedDependencies = "orders :: events"` still disallow the consumer from using `OrderLookup`?
5. How do you confirm the module base package and named interface were detected properly?

One solution is to annotate `com.acme.orders.api` with `@NamedInterface("api")`, then declare `allowedDependencies = "orders :: api"` on `shipping`. If `OrderLookup` is the primary API, you can move it up to `com.acme.orders` and allow the `orders` dependency. Afterward, print `ApplicationModules`, check the named interfaces, and run `verify()` to confirm the boundary.

## Conclusion

A `public` type is not necessarily an application module API. Spring Modulith treats the base package as the default API; subpackages are internal unless exposed with a named interface. When errors occur, identify the module base package, check package metadata, distinguish internal access from `allowedDependencies`, and choose between moving the contract to the root or exposing a named interface. Use `ApplicationModules` to inspect the model and `verify()` to confirm changes. Keep implementations, repositories, and entities inside the owning module so consumers depend only on stable contracts.

## References

- [Spring Modulith Reference — Fundamentals: Advanced Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `NamedInterface`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith API — `PackageInfo`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/PackageInfo.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
