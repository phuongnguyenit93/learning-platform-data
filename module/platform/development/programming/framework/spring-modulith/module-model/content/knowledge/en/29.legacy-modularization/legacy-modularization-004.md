# Moving APIs to the Root Package Step by Step

When applying Spring Modulith to a legacy Spring Boot application, many modules may be directly calling services, repositories, or classes buried deep inside each other's packages. If you immediately close every module and only allow access to root packages, `ApplicationModules.verify()` may report dozens of violations. Fixing everything in one go is usually too risky because those classes are actively used by multiple business flows.

Spring Modulith supports `ApplicationModule.Type.OPEN` to bring a legacy module into the model during the transition phase. An open module temporarily allows other modules to keep accessing types in subpackages. The team can promote the contracts that need to be exposed to the root package one by one, migrate consumers to the new contracts, keep implementations in subpackages, and finally close the module to enable full boundary checks.

This lesson walks through that roadmap step by step, from surveying current dependencies to transitioning a module from `OPEN` to `CLOSED`.

## Objectives

After this lesson, you will be able to:

- Explain why a legacy module may need a transitional phase in the `OPEN` state.
- Enable `@ApplicationModule(type = Type.OPEN)` on a module being modularized.
- Identify external types that depend on the module's subpackages.
- Move required facades, interfaces, and contract data types to the root package.
- Incrementally migrate consumers to the new API without moving the entire implementation.
- Keep implementing services, repositories, and adapters in subpackages.
- Close the module with `Type.CLOSED` once external dependencies go through exposed APIs.
- Understand the limitations of verification while a module remains open and avoid keeping the transitional state indefinitely.

## The root package as the default API

Suppose the application class resides in `com.acme`. By default convention, each direct subpackage is an application module:

```text
com.acme
├── Application.java
├── orders
│   ├── OrderManagement.java
│   └── internal
│       └── JpaOrderRepository.java
└── shipping
    └── ShippingService.java
```

In this example:

- `com.acme.orders` is the base package of the `orders` module.
- The root package `com.acme.orders` is the default API that other modules are allowed to reference. This is the root of the `orders` module, not the application root `com.acme`.
- Subpackages such as `com.acme.orders.internal` are internal implementation details.
- `com.acme.shipping` is a module consuming `orders`'s API.

A type in a subpackage may need to be declared `public` so other classes within the same module can use it. The Java compiler does not know that such a type is internal under Spring Modulith's rules. Spring Modulith adds architectural verification to prevent other modules from depending on internal types when the module is closed.

For example, `ShippingService` should not import `JpaOrderRepository` or an internal service of `orders`. It should depend on a business contract exposed in the root package, such as `OrderLookup` or `OrderManagement`.

## Why migrate step by step?

A legacy application often has a package history that does not follow module boundaries. Consumers may be using:

- Implementing services in `service` or `impl` packages.
- Repositories or entities in `persistence` packages.
- Helpers in `common` or `internal` packages.
- DTOs placed alongside HTTP or database adapters.
- Classes with technical names that multiple modules treat as implicit APIs.

Closing the module immediately turns all those references into architectural errors at once. Each reference needs to be understood in business terms before deciding which types to expose in the API, where to move responsibilities, or whether to replace calls with events.

The migration roadmap should have clear milestones:

1. Bring the legacy module into the model and temporarily open it so every consumer does not have to be modified at once.
2. List the types inside the module that external callers currently use.
3. Choose stable business contracts and place them in the root package.
4. Migrate consumers one by one to the new contracts.
5. Verify that no external dependencies into subpackages remain.
6. Close the module and let verification enforce boundaries.

This is a process of evolving contracts and dependencies step by step. You can keep existing implementations intact while migrating consumers, as long as the new API becomes the controlled entry point.

## Step 1: Bring the legacy module into the model as OPEN

Place `@ApplicationModule(type = Type.OPEN)` in `package-info.java` of the module's root package:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.OPEN
)
package com.acme.orders;
```

For Kotlin or cases using a metadata type instead of `package-info.java`:

```kotlin
package com.acme.orders

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(type = ApplicationModule.Type.OPEN)
class ModuleMetadata
```

An `OPEN` module allows other modules to access its internal types. Types in subpackages are also included in the unnamed named interface, except for types explicitly assigned to another named interface.

This lets you bring a legacy module into the model without moving every API immediately. The team can run other checks and start tracking module dependencies while preparing the migration.

**Important limitation:** an `OPEN` module does not enforce internal boundaries like a `CLOSED` module. According to the `ApplicationModule.Type` API, an open module is also excluded from the dependency cycle detection algorithm. Therefore, a passing `verify()` run during this phase does not prove the module is properly encapsulated. Treat `OPEN` as a transitional state with a planned end date.

## Step 2: List dependencies entering subpackages

Before moving types, you need to understand what other modules are using and why. Example legacy structure:

```text
com.acme.orders
├── service
│   └── DefaultOrderService.java
├── persistence
│   ├── OrderRepository.java
│   └── OrderEntity.java
├── pricing
│   └── PricingPolicy.java
└── web
    └── OrderResponseMapper.java
```

Other modules may be directly importing many types from these packages. Categorize each reference before deciding on the API:

| Type currently used | Consumer need | Recommended handling |
|---|---|---|
| `DefaultOrderService` | Create or cancel orders | Expose a use-case interface such as `OrderManagement` |
| `OrderRepository` | Read order data | Expose a business query API, keep the repository internal |
| `OrderEntity` | Display order status | Return a DTO or stable read model |
| `PricingPolicy` | Extend pricing rules | Determine whether this is an API, SPI, or internal logic |
| `OrderResponseMapper` | Convert entity to HTTP response | Move the mapper to the adapter-owning module or expose required data instead of the mapper |

Look for both direct and indirect dependencies:

- Imports of types from subpackages.
- Constructor injection or field injection of internal classes.
- Generic types, superclasses, interfaces, and method signatures leaking internal types.
- Event listeners or configuration properties depending on the legacy module.
- Test fixtures directly using repositories or entities from another module.

Not every type currently being imported should be moved as-is to the API. A repository, entity, or mapper may only be used externally because no proper contract existed previously.

## Step 3: Move facades or business interfaces to the root package

Create contracts in the root package representing the capabilities the module commits to providing. For example:

```java
package com.acme.orders;

import java.util.UUID;

public interface OrderManagement {

    UUID placeOrder(PlaceOrderCommand command);

    void cancelOrder(UUID orderId);
}
```

Commands, results, or value objects appearing in API signatures also belong to the public contract. Place them in the root package or an intentionally exposed named interface:

```java
package com.acme.orders;

import java.util.UUID;

public record PlaceOrderCommand(UUID customerId) {}
```

The legacy implementation can remain in its subpackage and implement the new interface:

```java
package com.acme.orders.service;

import java.util.UUID;

import com.acme.orders.OrderManagement;
import com.acme.orders.PlaceOrderCommand;
import com.acme.orders.persistence.OrderEntity;
import com.acme.orders.persistence.OrderRepository;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderService implements OrderManagement {

    private final OrderRepository repository;

    DefaultOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public UUID placeOrder(PlaceOrderCommand command) {
        // Retain and reuse appropriate legacy logic.
        return repository.save(OrderEntity.from(command)).getId();
    }

    @Override
    public void cancelOrder(UUID orderId) {
        // Orchestrate existing order cancellation logic.
    }
}
```

The facade or interface in the root package becomes the public entry point. The implementation can be refactored later, piece by piece, without consumers needing to know the concrete class.

### Do not move implementations to the root package

The goal is to move contracts to the root package, not to move every service, repository, and adapter there. The root package should contain the types the module actively commits to providing:

- Interfaces describing use cases or capabilities.
- Commands, queries, and result DTOs required for the contract.
- Stable value objects meaningful to consumers.
- Event types published by the module.

The following components should normally stay in subpackages:

- Services implementing interfaces.
- Repositories and persistence adapters.
- JPA entities and database mappers.
- HTTP controllers, clients, and integration adapters.
- Helpers or utilities serving only the implementation.

If the API needs to expose an additional group of types located in a subpackage, consider `@NamedInterface` with a clear name and purpose. Do not open an entire package just because one type needs to be used.

## Step 4: Migrate consumers one by one to the new API

Before migration, a consumer might inject a concrete implementation:

```java
package com.acme.shipping;

import com.acme.orders.service.DefaultOrderService;
import org.springframework.stereotype.Service;

@Service
class ShippingService {

    private final DefaultOrderService orders;

    ShippingService(DefaultOrderService orders) {
        this.orders = orders;
    }
}
```

Once the root-package API exists, replace the dependency with the interface:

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

The consumer no longer depends on the `service` package or the implementation class. Spring still injects the `DefaultOrderService` bean because that bean implements `OrderManagement`.

Migrating consumer by consumer keeps pull requests small and easy to review. For each consumer:

1. Identify the use cases genuinely needed from the legacy module.
2. Add or adjust methods in the public interface.
3. Replace implementation imports with root-package API imports.
4. Remove direct references to internal repositories, entities, or mappers.
5. Update tests to verify through the public contract.
6. Run model tests and relevant runtime tests per project workflow.

If a consumer needs multiple data operations, design an appropriate query API or read model. Do not expose a repository just to avoid writing a facade.

## Step 5: Handle types that cannot be migrated immediately

Not every legacy dependency can be replaced by a root API right away. Several cases require specific choices:

**An extension point that is truly an API.** If a module allows other modules to supply policies or adapters, place the SPI in a dedicated package and mark it with `@NamedInterface("spi")`. Consumers declare the dependency `orders :: spi`.

**An event is a communication contract.** Place event types in an `events` package and expose a named interface. The producer does not need to know which modules listen.

**A type used only for reading data.** Replace the entity or repository with a query service returning DTOs/read models. Consumers do not need to know how persistence is organized.

**A dependency needing more time to transition.** Keep the module `OPEN` for a bounded period, noting remaining consumers and owners. Do not create broad exclusions or turn all subpackages into permanent APIs just to make the pipeline green.

Example declaring a named interface for an SPI:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.orders.spi;
```

The consumer can restrict its dependency:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders :: spi"
)
package com.acme.shipping;
```

A named interface is a deliberate exposure choice. It differs from leaving a module `OPEN`, where subpackages are broadly placed into the unnamed interface.

## Step 6: Track progress while the module is OPEN

While a module is open, Spring Modulith cannot yet block all references to subpackages. Therefore, the team must track migration progress using other evidence:

- Search for imports from external modules into subpackages of the open module.
- Review diffs to ensure no new internal dependencies are introduced.
- Use IntelliJ IDEA or Spring Tools to inspect the module structure and violating references against the model.
- Maintain a list of migrated consumers and remaining consumers.
- Write tests for facades to ensure the new API preserves legacy behavior.
- Set a target date to close the module and do not extend `OPEN` status without a reviewed reason.

A simple tracking table:

| Consumer | Legacy dependency | New API | Status |
|---|---|---|---|
| `shipping` | `orders.service.DefaultOrderService` | `orders.OrderManagement` | Migrated |
| `billing` | `orders.persistence.OrderRepository` | `orders.OrderLookup` | Migrated |
| `reporting` | `orders.persistence.OrderEntity` | `orders.OrderSummary` | In progress |

Once consumers finish migrating, the list of subpackages still referenced externally must be empty, except for explicitly exposed named interfaces.

## Step 7: Close the module and enable boundary verification

When consumers no longer depend on implementation subpackages, switch the module back to `CLOSED`:

```java
@org.springframework.modulith.ApplicationModule(
    type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.acme.orders;
```

`CLOSED` is the default module type; the team can also omit the `type` attribute if no other metadata is needed. Declaring it explicitly helps readers clearly see that the module has finished its open phase.

Once closed, the root package is the default API. Subpackages can only be accessed by other modules if explicitly exposed via a named interface. Any remaining dependencies on `service`, `persistence`, or `internal` will be caught when running:

```java
@Test
void verifiesModuleBoundaries() {
    ApplicationModules.of(Application.class).verify();
}
```

If a consuming module declares `allowedDependencies`, allow the `orders` module using its logical identifier:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders"
)
package com.acme.shipping;
```

This declaration allows the consumer to use the API in `orders`'s root package. If the consumer only needs a specific named interface, use the `orders :: spi` syntax instead of broadening the dependency unnecessarily.

If the test fails, do not automatically reopen the module. Inspect each dependency and decide whether to promote a contract to the root, expose an intentional named interface, or move the responsibility to the owning module.

Once the module is closed, verification can also check cycles involving the module under closed-module rules. This restores the level of architectural protection relaxed during the `OPEN` phase.

## Example before-and-after roadmap

**Before migration:**

```text
com.acme.orders
├── service
│   └── DefaultOrderService.java
├── persistence
│   ├── OrderRepository.java
│   └── OrderEntity.java
└── web
    └── OrderResponseMapper.java

com.acme.shipping
└── ShippingService.java  ---> orders.service.DefaultOrderService
```

**During transition:**

```text
com.acme.orders                 [OPEN]
├── OrderManagement.java        # New public contract
├── PlaceOrderCommand.java      # Contract data
├── service
│   └── DefaultOrderService.java # Legacy implementation
├── persistence
│   ├── OrderRepository.java
│   └── OrderEntity.java
└── web
    └── OrderResponseMapper.java

com.acme.shipping
└── ShippingService.java  ---> orders.OrderManagement
```

**After completion:**

```text
com.acme.orders                 [CLOSED]
├── OrderManagement.java        # Public API
├── PlaceOrderCommand.java      # Public API
└── internal
    ├── DefaultOrderService.java
    ├── JpaOrderRepository.java
    └── OrderEntity.java

com.acme.shipping
└── ShippingService.java  ---> orders.OrderManagement
```

Implementations can be moved or renamed after consumers depend on the interface. It is not necessary to refactor every internal class at the same time as switching the API.

## Common mistakes

| Practice | Risk | Remedy |
|---|---|---|
| Closing all modules from the start | Dozens of violations appear and are hard to triage | Scoped opening of legacy modules, then migrating one consumer at a time |
| Keeping `Type.OPEN` indefinitely | Internal packages remain accessible and cycle detection coverage stays reduced | Record owners, progress, and criteria for switching to `CLOSED` |
| Moving every class to the root package | The API bloats and implementations are exposed | Move only facades, contracts, and needed DTOs to the root |
| Moving the repository directly to the root to silence errors | Consumers remain coupled to persistence | Expose a query/use-case API and keep the repository internal |
| Changing imports while still returning internal entities from the API | Boundaries still leak via method signatures | Use DTOs/value objects belonging to the public contract |
| Marking all subpackages as named interfaces | Internal code stays exposed long-term | Expose only necessary packages and name interfaces by purpose |
| Assuming `verify()` during OPEN proves the module is sealed | Open modules do not enforce internal checks like closed modules | Use a migration checklist and close the module for final verification |
| Moving implementations and consumers in one giant change | Hard to review and hard to isolate regressions | Create facades first, migrate consumers by group, refactor implementations later |

## Checklist for completing a module migration

Before switching a module from `OPEN` to `CLOSED`, confirm:

- [ ] The module's base package is clearly identified.
- [ ] APIs required by consumers live in the root package.
- [ ] DTOs, commands, results, and events in API signatures do not leak internal entities or repositories.
- [ ] Consumers no longer import implementations from subpackages.
- [ ] Any subpackages still accessed externally are exposed as intentional named interfaces.
- [ ] Facade tests confirm that required business behavior is preserved.
- [ ] `ApplicationModules.verify()` passes after the module is closed.
- [ ] No dependency cycles remain hidden by `OPEN` status.
- [ ] The `Type.OPEN` annotation has been removed or changed to `Type.CLOSED`.
- [ ] Module documentation and dependency lists are updated.

## Self-assessment exercise

The `billing` module is currently `OPEN`. The `orders`, `reporting`, and `support` modules respectively import `billing.service.InvoiceService`, `billing.persistence.InvoiceRepository`, and `billing.persistence.InvoiceEntity`.

The team wants to transition `billing` to `CLOSED` without rewriting the entire implementation in one shot.

Propose:

1. Which contracts should be moved to the root package to replace the three current dependencies?
2. Why should `InvoiceRepository` and `InvoiceEntity` not be exposed as part of the default API?
3. How can `InvoiceService` remain an internal implementation while creating an `InvoiceManagement` facade?
4. Which consumer should be migrated first and which tests need updating?
5. What evidence confirms it is safe to change `Type.OPEN` to `Type.CLOSED`?

One approach is to expose `InvoiceManagement` for use cases, `InvoiceLookup` for queries, and `InvoiceSummary` as a read model in the root package. `InvoiceService` and `InvoiceRepository` stay in subpackages; the facade implementation delegates to the internal service and repository. Migrate `orders`, `reporting`, and `support` one by one to the new contracts, verify that no external imports into subpackages remain, then close `billing` and run `ApplicationModules.verify()`.

## Conclusion

Moving APIs to the root package is a contract transition process, not a bulk class-moving exercise. For legacy modules, `Type.OPEN` lets you start modeling without blocking all legacy dependencies right away; the team uses that phase to build facades, migrate consumers step by step, and keep implementations inside subpackages. Once no external references to internal packages remain, switch the module to `CLOSED` and let `ApplicationModules.verify()` enforce full boundaries. Set a deadline for the open state, since it relaxes internal checks and affects cycle detection.

## References

- [Spring Modulith Reference — Open Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html#modules.advanced.open)
- [Spring Modulith Reference — Application Modules and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `ApplicationModule.Type`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.Type.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [JetBrains — Migrating to a Modular Monolith using Spring Modulith](https://blog.jetbrains.com/idea/2026/02/migrating-to-modular-monolith-using-spring-modulith-and-intellij-idea/)
