# Shared Packages and the Risk of Creating Implicit Dependencies

When multiple application modules need the same data type or utility, the usual reflex is to create a `common`, `shared`, or `utils` package and move everything that looks shared into it. This approach avoids some duplicate code, yet if the shared package becomes a home for every concept and rule of the application, it can turn into a large dependency hub that few people control.

In a modular monolith, shared code still needs clear ownership, APIs, and dependency direction. Spring Modulith treats module-level packages as verifiable architectural units. Therefore, a `shared` package placed directly under the application root package usually becomes an actual application module; it is not a neutral zone that modules can use arbitrarily.

## 1. Shared packages usually start from a reasonable need

Suppose a sales application has `order`, `inventory`, `customer`, and `shipping` modules. Several types or utilities appear to be needed by multiple modules:

- `Money` to represent monetary amounts and currency calculations.
- `Address` to describe shipping or billing addresses.
- `DateTimeUtils` to format dates and times.
- `OrderStatus` to represent order status.
- `CustomerRepository` to access customer data.
- `OrderMapper` to transform order data.

If all of them are put into a `common` package, the structure might look like this:

```text
com.acme.shop
├── order
├── inventory
├── customer
├── shipping
└── common
    ├── Money.java
    ├── Address.java
    ├── OrderStatus.java
    ├── CustomerRepository.java
    ├── OrderMapper.java
    └── DateTimeUtils.java
```

This list mixes many kinds of responsibilities. `Money` can be a genuinely shared value concept. `OrderStatus`, however, describes the order lifecycle owned by `order`. `CustomerRepository` is a data-access detail of `customer`. `OrderMapper` serves a specific workflow of `order`. They do not become the same kind of contract simply because multiple classes can import them.

A shared package is useful when it genuinely holds a stable concept with the same meaning across consumers. It becomes risky when the sole criterion for putting a class there is "more than one module currently needs it."

## 2. `common` at the root package level can become an application module

Suppose the application class resides in `com.acme.shop`. With default module detection, direct subpackages such as `order`, `inventory`, `customer`, `shipping`, and `common` are recognized as application modules.

```text
com.acme.shop
├── ShopApplication.java
├── order
├── inventory
├── customer
├── shipping
└── common
    ├── Money.java
    └── DateTimeUtils.java
```

In that structure, `com.acme.shop.common` is the root package of the `common` module. Other modules depend on `common` when importing types exposed in its API package or Named Interfaces. This relationship is a real dependency in the architectural model and must be designed like any other dependency.

This differs from a subpackage located inside a module:

```text
com.acme.shop
└── order
    ├── OrderManagement.java
    └── internal
        └── common
            └── OrderCalculationSupport.java
```

`com.acme.shop.order.internal.common` still belongs to the `order` module; it is not an independent `common` module. That package can be used to subdivide implementation inside `order`, but other modules cannot treat it as a shared API.

Therefore, before creating a `common` package, determine which level in the package tree it sits at and which module Spring Modulith will assign it to. The name `common` has no special meaning to the framework; package placement and module configuration determine the boundaries.

## 3. Why does a shared module easily become a centralized dependency hub?

When multiple modules depend on a `common` module, the dependency graph can become:

```text
order --------\
inventory -----+----> common
customer -----/
shipping -----/
reporting ----/
```

This illustrates modules sharing a single shared module. `common` has high fan-in: many other modules depend on it. High fan-in by itself is not an error, yet if `common`'s API changes frequently or holds business concepts without a single owner, a change in one place can affect many modules.

Several risks commonly appear:

- **Ripple-effect changes:** modifying a shared type can force multiple modules to update at the same time.
- **Semantic coupling:** modules must agree on the meaning of a type, even when each module has different business needs.
- **Unclear ownership:** it is unclear which module decides the meaning, rules, and lifecycle of the type.
- **Circular dependencies:** when `common` starts calling back into APIs of `order` or `customer`, the dependency graph can form cycles.
- **Implementation detail leakage:** repositories, entities, or internal mappers get exposed simply because another module wants to reuse them.
- **Delayed changes:** the team hesitates to modify shared APIs because the full impact on consumers is hard to predict.

The biggest risk is not merely that multiple modules import the same class. It is that modules are forced to share a model or policy that is no longer under each module's own control.

## 4. Implicit dependencies often hide inside seemingly neutral types

A type with a generic-sounding name can still carry semantics specific to one capability. For example, `OrderStatus` is placed in `common` so `shipping`, `billing`, and `reporting` can all use it:

```java
package com.acme.shop.common;

public enum OrderStatus {
    CREATED,
    PAID,
    READY_TO_SHIP,
    SHIPPED,
    CANCELLED
}
```

At first, this enum looks convenient. But when `order` changes the order lifecycle, other modules have to keep up with the status list. `shipping` may care only whether an order is ready for shipment; `billing` cares whether payment was collected; `reporting` may need status categorization for reports. A shared enum forces every consumer to depend on the same lifecycle model.

This is an implicit semantic dependency. Just looking at the `OrderStatus` import, a reader might not realize the consuming module is depending on `order`'s business policy.

A clearer choice is letting `order` own `OrderStatus` and expose it through an appropriate API. If a consumer only needs to know whether an order is confirmed for shipment, `order` can provide a contract tailored to that need, such as an `OrderReadyForShipment` event. The `shipping` module reacts to the event without needing to understand the entire order lifecycle.

Similarly, do not put `CustomerRepository` into `common` just because `order` needs to look up customer information. A repository is a persistence detail belonging to `customer`. The `customer` module should expose a query API or appropriate contract so other modules obtain only the information they are permitted to use.

## 5. Distinguishing technical shared code from business shared concepts

Not everything shared carries the same risk. Classify by semantics and ownership:

| Category | Example | Usually appropriate organization |
| --- | --- | --- |
| Pure technical utilities | Conversion functions, string normalization, formatters carrying no business rules | Small technical library or shared module with a narrow API |
| Value concepts with identical semantics | `Money` with unified currency and rounding rules | Small shared kernel if modules genuinely share the same model |
| Concepts belonging to one capability | `OrderStatus`, `StockReservation`, `CustomerProfile` | Let the owning module expose the required API or event |
| Implementation details | Repositories, JPA entities, internal mappers, adapters | Keep inside the owning module; do not put in a shared API |
| Data exchanged between modules | `OrderPlaced`, `CustomerAddressChanged` | API contract or Named Interface owned by the publishing module |

Some small technical functions can be duplicated in two places at lower cost than introducing a shared dependency. Conversely, complex monetary calculation rules should not be copied arbitrarily if modules must genuinely follow the same policy. The decision should rest on semantic alignment, rate of change, and ownership, not solely on how often code appears.

## 6. A shared kernel needs a small scope and clear ownership

In domain design, a shared kernel is a small part of the model that multiple bounded contexts agree to share. It can fit concepts that genuinely share the same meaning and rules across modules.

For example, if `order`, `billing`, and `shipping` all need the same `Money` type, you can design a `shared` module exposing only the `money` package:

```text
com.acme.shop
├── order
├── billing
├── shipping
└── shared
    └── money
        ├── Money.java
        └── package-info.java
```

`Money` should encapsulate the rules genuinely shared, such as amount representation, currency, and controlled arithmetic operations. If `billing` has tax policies or `order` has its own pricing policies, those policies remain in their respective modules; they should not be placed into `Money` merely because both work with money.

A Named Interface lets the `shared` module expose the exact package needed:

```java
@org.springframework.modulith.NamedInterface("money")
package com.acme.shop.shared.money;
```

Consuming modules can explicitly declare a dependency on this interface:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "shared :: money"
)
package com.acme.shop.order;
```

If `order` also needs to depend on other modules, the `allowedDependencies` list must completely enumerate the allowed modules or Named Interfaces. Once an allowlist is declared, dependencies not in the list are treated as violations.

A shared kernel should contain only the small subset that parties genuinely co-own. There must be conventions for changes, testing, and coordination when the shared contract evolves. If one module constantly has to adjust the shared kernel for its own specific needs, that is a sign to revisit boundaries and ownership.

## 7. Exposing narrow APIs instead of opening the entire shared package

A `shared` module should not become a place where any module can import any class. The root package of a closed module is the default API; unexposed subpackages remain internal. Named Interfaces help open only the needed contracts.

For example, the `shared` module can have two groups:

```text
shared
├── money
│   ├── Money.java
│   └── package-info.java       // Named Interface: money
├── identifiers
│   ├── EntityId.java
│   └── package-info.java       // Named Interface: identifiers
└── internal
    └── CurrencyMetadataLoader.java
```

If `order` only needs `Money`, it can declare:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "shared :: money"
)
package com.acme.shop.order;
```

This makes dependency intent explicit right in the structure and annotations. `order` needs no access to `shared.internal` or the `identifiers` Named Interface if there is no need.

Do not expose a subpackage just to make verification errors disappear. Before opening a Named Interface, identify the consumers, use cases, and compatibility responsibilities of that contract.

## 8. Keeping dependency direction one-way

A shared module should be independent of specific capabilities. If `common` depends on `order`, while `order` also depends on `common`, you create a cycle:

```text
order --------> common
  ^               |
  |               |
  +---------------+
```

In practice, cycles can emerge indirectly through multiple modules. For example, `order -> shared -> customer -> order`. In that situation, a change in one module can force multiple other modules to change simultaneously, reducing decoupling.

A helpful rule is that business modules can depend on a small, stable shared kernel, but the shared kernel should not depend back on business modules. If the shared part needs to invoke a business process, let the business module own that process and expose an appropriate API. If two modules need to exchange a fact, application events can be used to reduce direct call dependencies.

Spring Modulith can check dependency cycles and module rules. For example, an architecture test:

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

Combined with `allowedDependencies`, the team can define which module is allowed to use which API. Verification should run in the test suite or CI to catch new dependencies exceeding the agreed rules.

## 9. When should you create a shared module?

Before placing a type into `common` or `shared`, consider the following questions:

1. Do the modules genuinely interpret this type with the exact same business meaning?
2. Does an existing module already own this concept and can it expose an appropriate API?
3. Is this type more stable than the modules using it?
4. Can a small Named Interface be exposed instead of opening the entire package?
5. Can the shared module remain independent, without depending back on specific capabilities?
6. Who is responsible for changes, compatibility, and testing of this contract?

If the answers about ownership or semantics are still ambiguous, keep the type in the module that owns it and expose the needed contract. If it is just a small technical function, consider duplicating it rather than creating another module with high fan-in. If modules genuinely share the same stable concept, a small shared kernel with clear APIs may be an appropriate choice.

## 10. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| The name `common` turns a package into a special shared zone. | Spring Modulith relies on package placement and configuration; `common` at the direct child level can be a regular application module. |
| A class used by two modules should be moved into shared. | Ownership and semantics must be checked; being used in two places does not mean the same business contract. |
| The more APIs a shared module has, the more convenient it is. | A broad API increases fan-in and the blast radius of changes. |
| Putting repositories or entities into common improves reuse. | It leaks implementation details and creates dependencies on the storage model of the data-owning module. |
| `allowedDependencies` is merely documentation. | When verifying the model, the allowlist is used to detect dependencies outside the allowed list. |
| A Named Interface makes an internal package a global API. | It exposes a specific package of a module; consumers still must depend on that specific module/interface. |
| A shared kernel can contain anything imported by multiple modules. | A shared kernel should be small, stable, semantically aligned, and have clear change ownership. |

## 11. Takeaways

Shared packages address reuse needs, yet they can also become dependency hubs that obscure business ownership. A `common` package at the module level is an application module with its own APIs and dependencies; its name does not automatically make the types inside neutral or safe for every module to use.

Let each capability own its business concepts, expose APIs or events when other modules genuinely need them, and create shared kernels only for small concepts sharing the same semantics. Use Named Interfaces to expose narrow contracts, `allowedDependencies` to express allowed dependencies, and `ApplicationModules.verify()` to verify boundaries. That way, shared code supports the modular monolith without turning into a hard-to-change web of implicit dependencies.

## References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
