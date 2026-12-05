# Establishing Package Conventions Before Enabling Verification

This lesson belongs to the **Module detection** chapter of the **SPRING_MODULITH_MODULE_MODEL** module. Spring Modulith helps model application modules within a Spring Boot application, thereby clarifying business boundaries, public APIs, and inter-package dependencies. Before enabling architectural verification, the team needs to agree on package conventions so that the model discovered by the tool reflects the intended structure.

If package conventions are unclear, verification results may point out many issues at once: technical layer packages recognized as modules, other modules accessing internal packages, or dependencies running counter to business direction. Agreeing on conventions upfront helps the team understand which boundaries they are protecting and resolve errors systematically.

## 1. Why Establish Conventions Before Verification?

Spring Modulith discovers application modules based on the application's root package and the package structure beneath it. Under the default strategy, direct sub-packages of the application base package are top-level modules.

This means the package structure already encodes architectural information. For example, if the root package is `com.acme.shop`, direct sub-packages `order`, `inventory`, and `payment` can become modules. If the team places `controller`, `service`, and `repository` at that level, the discovered model will reflect technical layers rather than business capabilities.

Verification can detect rule violations, yet it cannot decide the right capability split on its own. The team should agree upfront on:

- Which package is the application base package.
- Which direct sub-packages represent modules.
- Which business responsibility each module owns.
- Which part is the public API and which part is internal.
- Which modules or named interfaces a module is allowed to depend on.
- Which rules will be checked automatically.

When these decisions are clear, verification becomes an enforcement tool for the team's conventions rather than a hard-to-interpret list of errors.

## 2. Choosing the Application Base Package

Place the class with `@SpringBootApplication` in the root package encompassing the application's capabilities.

For example:

~~~java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
~~~

In this example, `com.acme.shop` is the application base package. When building the model:

~~~java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
~~~

Spring Modulith uses the application class as the starting point to discover modules. Therefore, agree on the application class's location and avoid moving it arbitrarily once packages are organized.

Changing the package of the `@SpringBootApplication` class can affect Spring Boot's default component scanning scope as well as the module discovery scope. When changing the root package, verify both bean discovery and the architectural model.

## 3. Placing Direct Sub-packages by Capability

Beneath the application base package, use direct sub-packages for primary business capabilities.

For example:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
├── inventory
├── customer
├── payment
└── shipping
~~~

Under the default strategy, the packages `order`, `inventory`, `customer`, `payment`, and `shipping` are application module candidates.

Choose names based on the responsibility each module owns:

| Package Name | Example Responsibility |
|---|---|
| `order` | Order lifecycle, confirmation, and cancellation. |
| `inventory` | Stock levels, availability, and reservations. |
| `customer` | Customer profiles and contact details. |
| `payment` | Payment requests, confirmation, and refunds. |
| `shipping` | Delivery scheduling and shipment tracking. |

Package names are a team convention, not reserved keywords of Spring Modulith. However, names should be consistent, concise, and express capability so readers can infer responsibility without opening every class.

## 4. Do Not Place Technical Layers at the Module Level

Avoid organizing top-level packages by framework or technical role if the goal is capability-based module detection.

Confusing structure:

~~~text
com.acme.shop
├── ShopApplication.java
├── controller
├── service
├── repository
├── entity
└── config
~~~

With the default strategy, the direct sub-packages `controller`, `service`, `repository`, `entity`, and `config` can be recognized as modules. This structure causes module boundaries to follow technical layers instead of business domains.

Capability-based structure:

~~~text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       ├── web
│       ├── application
│       ├── domain
│       └── persistence
├── inventory
│   ├── StockAvailability.java
│   └── internal
│       ├── web
│       ├── domain
│       └── persistence
└── payment
    ├── PaymentUseCases.java
    └── internal
        ├── web
        ├── application
        └── integration
~~~

Technical layers can still exist, yet they sit inside the module owning that capability. A change to the ordering flow then happens primarily inside the `order` branch, and implementation details are not lumped together with other modules merely because they both use JPA or HTTP.

There is no need to create every sub-package up front. Only add `web`, `application`, `domain`, or `persistence` when a module's size and responsibilities call for them.

## 5. Agreeing on Public API and Internal Package Conventions

Once module base packages are identified, agree on how contracts are exposed.

By default convention:

- A module's root package is its default API (unnamed interface).
- Sub-packages of a module belong to its internal part.
- A sub-package only becomes part of the public API when explicitly annotated with `@NamedInterface`.

For example:

~~~text
com.acme.shop.inventory
├── StockAvailability.java
├── reservation
│   ├── package-info.java
│   └── StockReservation.java
└── internal
    ├── persistence
    └── policy
~~~

Contracts in the root package can be used by other modules via the default API:

~~~java
package com.acme.shop.inventory;

public interface StockAvailability {

    boolean hasAvailableStock(String productCode, int quantity);
}
~~~

If you want to expose the reservation capability in a sub-package, declare it in `package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("reservation")
package com.acme.shop.inventory.reservation;
~~~

The team should agree that repositories, entities, mappers, and adapters belong in internal packages unless there is a clear architectural reason to expose them. Do not let a class having the `public` modifier imply that every other module is allowed to depend on it.

## 6. Setting Package Naming and Internal Structure Conventions

A concise set of conventions keeps the codebase consistent:

| Scope | Recommended Convention | Example |
|---|---|---|
| Application base package | Root domain name of the application | `com.acme.shop` |
| Module base package | Lowercase capability name | `com.acme.shop.order` |
| Internal package | Role name within the capability | `order.internal.persistence` |
| Named interface | Exposed capability name | `inventory::availability` |
| Package metadata | Use `package-info.java` in packages needing declarations | `order/package-info.java` |

These are naming conventions for the team to adopt; not all of them are framework syntax constraints.

Several additional principles:

- Use lowercase for package names following Java conventions.
- Avoid vague names such as `misc`, `stuff`, `common2`, or `utils` lacking a clear responsibility.
- Avoid creating a module merely because a technical layer needs grouping.
- Do not split one capability into multiple direct sub-packages if they share the same business ownership and have no reason to become separate modules.
- Organize packages according to a consistent rule across capabilities.
- Keep Java packages and corresponding directory structures aligned for easy navigation and review.

## 7. Agreeing on Dependency Rules Between Modules

Once modules are recognized, the team needs to decide valid dependency directions. For example, order may use inventory's availability API and customer's API:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"inventory::availability", "customer"}
)
package com.acme.shop.order;
~~~

In this example, `inventory::availability` is a named interface exposed by inventory; `customer` is the default API of the customer module.

Declare dependencies on the root package of the consuming module. Module and named interface names must match the agreed structure and metadata.

Before enabling verification, align on these questions:

- Which module owns which data and business rules?
- Which module may call which module's API?
- Are any dependencies flowing against the direction of responsibility?
- Are there dependency cycles between modules?
- Are consumers importing a provider's internal packages?
- Should any contract become a named interface to narrow the API surface?

Do not add every module to the allowed dependencies list just to make checks pass. Every dependency should have an explainable business or architectural reason.

## 8. Documenting Conventions with Package Metadata When Needed

Spring Modulith lets you declare module metadata in `package-info.java`. For example, the order module can declare its allowed dependencies:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory::availability",
        "customer"
    }
)
package com.acme.shop.order;
~~~

A package providing a named interface can declare:

~~~java
@org.springframework.modulith.NamedInterface("availability")
package com.acme.shop.inventory.availability;
~~~

These declarations keep architectural intent close to the packages they describe. During reviews, the team can immediately see what a module exposes and what it is permitted to depend on.

There is no need to annotate every package. Use metadata where clear boundaries, named interfaces, or dependency rules need to be expressed.

## 9. Preparation Roadmap Before Enabling Verification

A practical sequence helps avoid enabling checks before the team agrees on the model:

1. **Lock the application root package.** Identify the `@SpringBootApplication` class and application base package.
2. **List capabilities.** Write down expected top-level modules such as order, inventory, customer, and payment.
3. **Audit the current package tree.** Locate technical layer packages sitting directly beneath the root package and plan how to refactor them.
4. **Confirm ownership.** Determine which module owns the rules and data for each capability.
5. **Define API surfaces.** Identify root package types and which sub-packages should be exposed via named interfaces.
6. **Confirm dependency directions.** Document valid relationships and their rationale.
7. **Migrate cross-package imports.** Prioritize dependencies on internal entities, repositories, or services.
8. **Add required metadata.** Place `@ApplicationModule` and `@NamedInterface` on the appropriate packages.
9. **Enable checks in tests.** Add an `ApplicationModules.verify()` test and resolve meaningful violations.
10. **Integrate into CI.** Run verification with the test suite so future changes continue adhering to conventions.

If a legacy codebase still has many internal dependencies, you can proceed module by module. The key is having a plan to resolve existing dependencies and avoiding letting a transitional state become a permanent convention.

## 10. Enabling Verification Once Conventions Are Clear

Once the structure and rules are agreed upon, add an architectural test:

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

This test asks Spring Modulith to construct the model and verify the architectural rules it supports, such as internal package dependencies, disallowed dependencies, and cyclic dependencies.

When the test fails, classify the issue before fixing:

- **Wrong detection:** top-level packages do not represent the intended modules.
- **Wrong API surface:** a consumer accesses an internal sub-package.
- **Wrong dependency:** a module uses a module or named interface that is not allowed.
- **Wrong architectural direction:** modules have cyclic dependencies or unclear ownership.

Do not handle every error by opening up modules or relaxing dependencies. Fix conventions or contracts when the current model does not yet reflect design intent.

## 11. Team Package Convention Checklist

Before putting verification into CI, have answers for each item:

- [ ] The `@SpringBootApplication` class resides in the agreed root package.
- [ ] Direct sub-packages are organized by capability, not by technical layer.
- [ ] Each application module has a clear responsibility and owner.
- [ ] The module root package holds the default API.
- [ ] Sub-packages are kept internal unless explicitly marked as a named interface.
- [ ] Named interface names describe the exposed capability.
- [ ] Allowed dependencies have clear reasons and directions.
- [ ] No unresolved dependency cycles remain.
- [ ] Dependencies on internal entities, repositories, or services have been reviewed.
- [ ] Architectural tests run cleanly in test environments and CI.

This checklist is a team discussion tool. It does not replace Spring Modulith output or domain reviews, yet it helps ensure developers apply a consistent set of conventions.

## Key Takeaways

Before enabling verification, align on the application base package, top-level capability packages, public APIs, internal parts, and dependency directions between modules. With the default strategy, direct sub-packages of the application root package become application modules; therefore, package names and locations determine the model Spring Modulith discovers.

Once conventions are clear, use `@NamedInterface` and `@ApplicationModule` to record necessary contracts, then run `ApplicationModules.verify()` in tests and CI. Verification then becomes a safeguard for an architecture the team has intentionally designed.
