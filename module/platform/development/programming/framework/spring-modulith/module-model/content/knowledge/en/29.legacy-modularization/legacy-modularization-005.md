# Defining Named Interfaces for Shared Areas

When bringing an existing system into Spring Modulith, there are often packages already used by multiple modules. They may contain contracts, shared data types, SPIs, or abstractions shared across multiple business flows. If you close every subpackage as internal right from the start, many existing consumers will violate module boundaries. If you open the entire module, all implementation details become accessible to other modules.

A Named Interface lets you selectively expose a package area or a group of types from a module. This allows the team to keep most of the legacy structure intact, clearly define which shared area is a supported contract, and gradually narrow remaining references to internal implementations.

## 1. The shared-area problem in legacy codebases

Suppose an e-commerce application already has an `order` module, while several other modules are using types in the `order.shared` subpackage:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   ├── shared
│   │   ├── OrderReference.java
│   │   ├── OrderNumber.java
│   │   └── OrderStatusView.java
│   └── internal
│       ├── OrderRepository.java
│       └── OrderService.java
├── shipping
│   └── ShippingService.java
└── reporting
    └── OrderReportService.java
```

In legacy code, `shipping` and `reporting` may already import classes from `order.shared` directly. Some classes in that package are stable data contracts, whereas `order.internal` contains repositories and implementing services private to the `order` module.

With a closed application module, the root package `order` is the default API. Subpackages such as `order.shared` and `order.internal` are internal until exposed. Therefore, a reference from `shipping` to `order.shared.OrderReference` can be flagged as a violation by `ApplicationModules.verify()` even though the class is `public` and the code compiles.

The team needs a way to distinguish two groups of types:

- Shared types that the `order` module actively supports as a contract.
- Remaining types that only serve `order`'s implementation and must not be depended upon by consumers.

Named Interfaces solve this exact public boundary problem.

## 2. A Named Interface is an additional contract of a module

Every application module has its root package as the default API. When needing to expose an additional subpackage, a module can declare a Named Interface. A Named Interface is a group of types that a module actively permits other modules to reference.

For example, `order` can expose the `order.shared` package under the interface name `shared`. Consumers then depend on `order :: shared`.

```text
order
├── OrderManagement.java          Module default API
├── shared                        Named Interface: shared
│   ├── OrderReference.java
│   ├── OrderNumber.java
│   └── OrderStatusView.java
└── internal                      internal package
    ├── OrderRepository.java
    └── OrderService.java

shipping ------> order :: shared
reporting -----> order :: shared
```

A Named Interface does not create a new application module and does not change package ownership. `shared` still belongs to the `order` module; the name `shared` simply identifies a portion of the API exposed by the `order` module.

## 3. Exposing an entire shared package with `package-info.java`

If the types to be shared are already grouped in a dedicated package, the simplest approach is placing `@NamedInterface` in that package's `package-info.java`.

Create `src/main/java/com/acme/shop/order/shared/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("shared")
package com.acme.shop.order.shared;
```

Types in the `com.acme.shop.order.shared` package now belong to the Named Interface named `shared`. You can omit the value to default to the package name, but declaring an explicit name keeps the contract less coupled to package naming.

Consumers continue importing types from the current package:

```java
package com.acme.shop.shipping;

import com.acme.shop.order.shared.OrderReference;
import com.acme.shop.order.shared.OrderStatusView;
import org.springframework.stereotype.Service;

@Service
class ShippingService {

    void prepareShipment(OrderReference order, OrderStatusView status) {
        // Use the contract exposed by the order module.
    }
}
```

If the classes already reside in this package, adding a package annotation requires no change to their fully qualified names. This is a small transitional step, ideal when the team wants to establish boundaries first before refactoring more deeply.

Keep in `shared` only the types consumers genuinely need. Do not include repositories, internal JPA entities, implementing services, or private helpers in a Named Interface just because many places currently import them.

## 4. Attaching Named Interface per type when packages cannot be consolidated yet

In a long-lived codebase, shared types may be scattered across multiple packages. Moving all of them at once could cause sweeping changes to imports, serialization, reflection, or integration clients.

Spring Modulith allows placing `@NamedInterface` directly on a type to assign it to a Named Interface:

```java
package com.acme.shop.order.legacy;

import org.springframework.modulith.NamedInterface;

import java.util.UUID;

@NamedInterface("shared")
public record OrderReference(UUID value) {
}
```

Another type can be placed into the same interface:

```java
package com.acme.shop.order.contract;

import org.springframework.modulith.NamedInterface;

@NamedInterface("shared")
public record OrderNumber(String value) {
}
```

Thus, `OrderReference` and `OrderNumber` belong to the same Named Interface `shared` even though they live in two different packages inside the `order` module. This is useful when selecting a small set of types from a legacy structure before being able to move them into a single package.

`@NamedInterface` supports both `PACKAGE` and `TYPE` targets. On a package, the annotation exposes the package as an API area; on a type, the annotation assigns the selected type to the Named Interface. Multiple interface names can be specified for a type if it genuinely belongs to multiple contracts.

## 5. Understanding `propagate` when annotating types

Since Spring Modulith 2.0, `@NamedInterface` has a `propagate` attribute. The default value is `true`: types appearing in public method signatures (parameters and return types) of the annotated type, if they reside in the same package space, are also considered part of the Named Interface.

For example:

```java
package com.acme.shop.order.legacy;

import org.springframework.modulith.NamedInterface;

@NamedInterface("shared")
public interface LegacyOrderLookup {

    OrderStatusView findStatus(OrderReference reference);
}
```

If `OrderStatusView` and `OrderReference` reside in the same package space, default propagation may include them in the `shared` Named Interface because they appear in the public signature of `LegacyOrderLookup`.

Propagation helps avoid annotating every DTO or value type directly used in a contract. However, with legacy code, inspect which types get pulled in so you do not inadvertently widen the API too broadly.

If you want to expose only the annotated type and manually control related types, you can disable propagation:

```java
@NamedInterface(value = "shared", propagate = false)
public interface LegacyOrderLookup {

    OrderStatusView findStatus(OrderReference reference);
}
```

In that case, related types must be explicitly assigned to the Named Interface if consumers need to reference them directly. Choose `propagate = false` when you need to tightly constrain the exposed set of types and can maintain an explicit contract list.

## 6. Restricting dependencies on the consumer side

Once the `order` module exposes the `shared` Named Interface, consuming modules can declare that they are only allowed to depend on that interface.

In `src/main/java/com/acme/shop/shipping/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: shared"
)
package com.acme.shop.shipping;
```

For `reporting`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: shared"
)
package com.acme.shop.reporting;
```

The `order :: shared` declaration consists of the logical module name `order`, the `::` separator, and the Named Interface name `shared`. It allows the consumer to reference types in this Named Interface. It does not allow the consumer to reference `order.internal`, nor does it automatically allow the default API in the `order` root package.

If a consumer needs both the default API and the `shared` Named Interface, declare both dependencies:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "order",
        "order :: shared"
    }
)
package com.acme.shop.shipping;
```

Do not add broader dependencies than the consumer needs. The allowlist serves as living documentation showing which module uses which contract.

## 7. Distinguishing `*` and `**` in the allowlist

When a module has multiple Named Interfaces, wildcards can be used to declare dependency scope:

| Declaration | Meaning |
| --- | --- |
| `order :: shared` | Only the Named Interface named `shared` |
| `order :: *` | All explicitly declared Named Interfaces of `order`, excluding the root package API |
| `order :: **` | The root package API and all declared Named Interfaces of `order` |
| `order` | The root package API of `order` |

For example:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: *"
)
package com.acme.shop.reporting;
```

This declaration is useful if `reporting` needs all Named Interfaces of `order` without needing the default root-package API. With `order :: **`, the consumer is permitted to use both the default API and every exposed Named Interface.

For modularization goals, start with specific interface names. Wildcards make allowlists easier to maintain when many interfaces exist, but they also automatically permit consumers to use any newly added interfaces later on.

## 8. When a module does not declare `allowedDependencies`

`allowedDependencies` is optional. If a consuming module does not declare an allowlist, Spring Modulith allows it to access the default API package and exposed Named Interfaces of target modules, while still rejecting internal packages of closed modules.

This means adding `@NamedInterface` still takes effect even before consumers declare `allowedDependencies`: the exposed package becomes a valid API region. Allowlists add tighter control by specifying exactly which modules/interfaces each consumer may use.

During legacy migration, the team can proceed in two phases:

1. Mark Named Interfaces to clarify permitted access areas and run verification to find references to internal packages.
2. Once the dependency graph is understood, add `allowedDependencies` on consumers to move from boundary checks to explicit per-module/interface control.

## 9. Choosing the right ownership for shared areas

A package having multiple consumers does not automatically mean it belongs in a `common` module. Before placing a Named Interface, determine who owns the business semantics and who is responsible for maintaining the contract.

| Scenario | Organization to consider |
| --- | --- |
| Types describing a concept owned by `order` that multiple modules need to reference | Keep inside the `order` module and expose via `order :: shared` or a more descriptive interface name |
| Types acting as an integration contract that `order` provides to consumers | Place in `order.spi`, `order.integration`, or an appropriate contract package and expose via Named Interface |
| Genuinely shared technical types not owned by any specific capability | Consider extracting a `shared` application module with its own API and responsibilities |
| A `common` package containing unrelated utilities | Re-split by ownership or capability before exposing; avoid turning it into a dumping ground |

If the shared area is extracted into its own application module, that module already has its root package as the default API. A Named Interface is only needed if the `shared` module further wants to split its API into smaller contracts, such as `shared :: identifiers` and `shared :: money`.

Do not choose the `order` module as the owner just because the package currently sits under `order`. If the types do not carry domain meaning belonging to `order`, settle ownership before exposing them to avoid locking in a backwards dependency long-term.

## 10. Distinguishing Named Interfaces from `sharedModules`

These two concepts have similar names but solve two different problems:

| Mechanism | Purpose |
| --- | --- |
| `@NamedInterface("shared")` | Exposes part of an application module's API so other modules are allowed to reference it |
| `@Modulithic(sharedModules = "shared")` | Marks a shared application module to always be included in `@ApplicationModuleTest` bootstrapping and counted as an allowed dependency |

A Named Interface does not automatically load its module into every integration test. Conversely, `sharedModules` does not expose every internal package of a module as an API. A module marked as shared must still honor API package, Named Interface, and internal package boundaries.

If you need both to expose a small contract and always load its owning module in tests, both mechanisms can be used together, but each must be configured for its intended purpose.

## 11. Migration roadmap for shared areas in legacy systems

To reduce risk when introducing Named Interfaces into an existing codebase, migrate step by step:

1. **List consumers:** find modules importing or referencing types in the shared package.
2. **Determine ownership:** decide which module owns the semantics and lifecycle of those types.
3. **Classify types:** separate stable contracts from repositories, internal entities, helpers, and implementation details.
4. **Choose exposure mechanism:** use package-level annotations if types already sit in one package; use type-level annotations if selecting scattered types.
5. **Name interfaces carefully:** pick role-descriptive names such as `shared`, `spi`, `contracts`, `identifiers`, or `events`; avoid vague names when a module has multiple contracts.
6. **Update consumers:** declare `allowedDependencies` like `order :: shared` when using allowlists and keep imports restricted to exposed types.
7. **Run verification:** use `ApplicationModules.verify()` to find remaining references to internal packages or dependencies outside the allowlist.
8. **Narrow legacy scope:** move implementations into `internal`, drop temporary facades, and remove Named Interfaces that no longer have consumers.

The team can expose an interface before moving types to reduce simultaneous changes. When package moves are required, consider keeping a compatibility facade or adapter during a transition period, then removing it once consumers have updated.

## 12. Verifying Named Interfaces with `ApplicationModules.verify()`

Create an architecture test to verify the module arrangement:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesNamedInterfaceBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When a consumer uses types in `order.shared`, verification accepts the reference if the package or type is exposed via a Named Interface and the dependency is allowed under the consumer's configuration. If a consumer references `order.internal.OrderRepository`, verification still fails.

If a module declares `allowedDependencies = "order :: shared"` yet imports `OrderManagement` from the root package, that reference exceeds the permitted interface. Conversely, if a module only needs `order.shared`, adding `order :: **` may make the allowlist broader than necessary.

Read diagnostics along two dimensions:

- Does the target package/type belong to an exposed Named Interface?
- Is the source module allowed to use that module/interface according to its allowlist?

These two conditions are independent. An exposed package does not mean every consumer can use it if the consumer declares a narrower allowlist.

## 13. Common mistakes

| Practice | Problem | Remedy |
| --- | --- | --- |
| Putting `@NamedInterface` on a module's root package just to name the default API | The root package is already the module's default API | Create Named Interfaces only for additional packages or distinct type groups |
| Annotating an entire `common` package without classifying types | Contracts and implementations are mixed into a bloated API | Select only the packages/types that genuinely need sharing |
| Adding only `allowedDependencies` without exposing the package | An allowlist does not turn an internal package into an API | Add a Named Interface on the owning module |
| Exposing a package but forgetting to update allowlists | Consumers with explicit allowlists are still barred from using the new interface | Add the exact `module :: interface` to consumers |
| Using `order :: **` for every consumer | Consumers gain access to both the root API and every Named Interface | Use specific interface names if only one area is needed |
| Placing `@NamedInterface` on a type with default propagation without checking related types | Types in public signatures within the same package space may get pulled into the interface | Check propagation scope or use `propagate = false` for tight control |
| Treating a Named Interface as an application module | An interface is only an API slice inside an owning module | Use a separate root package if a new module is actually needed |
| Confusing `sharedModules` with Named Interface | One configures test bootstrapping, the other configures API boundaries | Use each mechanism for its proper purpose |

## 14. Takeaways

A Named Interface is a way to selectively expose an additional package or group of types of an application module. For shared areas already grouped in a package, place `@NamedInterface("shared")` in `package-info.java`. For legacy code that cannot be moved yet, attach `@NamedInterface("shared")` directly to the types to expose; note that `propagate` defaults to `true` since Spring Modulith 2.0 and may pull related types from public signatures into the same interface.

On the consumer side, use `allowedDependencies = "order :: shared"` to permit dependencies only on the required contract. `*` covers declared Named Interfaces, while `**` covers both the root-package API and Named Interfaces. A Named Interface does not create a new module, does not open internal packages, and does not alter Spring component scanning.

During legacy modularization, determine ownership first, separate contracts from implementations, expose shared areas through small interfaces, update consumers, and run `ApplicationModules.verify()`. Once the structure stabilizes, continue narrowing internal packages and removing legacy dependencies that are no longer needed.

## References

- [Spring Modulith 2.2 — Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `NamedInterface` annotation](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith API — `ApplicationModule` and `allowedDependencies`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
