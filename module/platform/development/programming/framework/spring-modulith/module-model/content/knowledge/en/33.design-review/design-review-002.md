# Reviewing APIs, Internal Packages, and Named Interfaces

A good modular design must answer three questions: which contracts are other modules allowed to use, which parts serve only internal implementation, and whether every declared dependency is intentional. In Spring Modulith, packages are the foundation for representing these boundaries. Therefore, a design review must examine packages, API signatures, shared data types, and dependencies between modules.

This lesson guides you through reviewing a modular monolith across three areas: the default API in the root package, internal packages, and Named Interfaces. You will map dependencies, detect internal type leakage, evaluate Named Interfaces, and use `ApplicationModules.verify()` to verify architectural rules.

## 1. Start with a Module Map

Suppose the sales application has `orders`, `inventory`, `customers`, and `shipping` modules:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderService.java
│   ├── api
│   │   └── OrderLookup.java
│   ├── events
│   │   └── OrderCompleted.java
│   └── internal
│       ├── OrderEntity.java
│       └── OrderRepository.java
├── inventory
│   ├── Inventory.java
│   ├── api
│   │   └── StockAvailability.java
│   └── internal
│       └── StockRepository.java
├── customers
│   ├── CustomerLookup.java
│   └── internal
│       └── CustomerEntity.java
└── shipping
    └── ShippingService.java
```

With Spring Modulith's default structure, a module's root package is its default exposed API. Subpackages are internal, except those intentionally exposed using `@NamedInterface`. For example, `com.acme.shop.inventory.Inventory` is in `inventory`'s root package, while `com.acme.shop.inventory.internal.StockRepository` belongs to the internal implementation.

Before reviewing individual classes, draw a module map at the module level. An arrow `A → B` indicates that module `A`'s source code depends on module `B`'s API:

```mermaid
flowchart LR
    orders[orders] --> inventory[inventory]
    shipping[shipping] --> orders
    shipping --> customers[customers]
```

A module map helps the review team see dependency directions and spot bidirectional relationships early. Only then should you dive into the Java packages and types that create each edge.

## 2. Classify Packages into API and Internal

Examine each package from the consumer's perspective:

| Package | Default Classification | Review Question |
|---|---|---|
| `com.acme.shop.orders` | Default public API of `orders` | Are the types here stable contracts that other modules need to use? |
| `com.acme.shop.orders.api` | Internal if not yet annotated | Does this package need to be explicitly exposed via a Named Interface? |
| `com.acme.shop.orders.events` | Internal if not yet annotated | Do event contracts need to be referenced by consumers in other modules? |
| `com.acme.shop.orders.internal` | Internal | Are any consumers importing entities or repositories from here? |

A Java class with the `public` modifier does not automatically become the module's public API. For example, `public class StockRepository` in `inventory.internal` still belongs to an internal package in Spring Modulith's model. Java modifiers govern language-level accessibility; Spring Modulith's package boundaries govern what other modules are permitted to depend on.

During review, do not look solely at class modifiers. Check the package containing the class and the package the consumer actually imports. If a consumer accesses `inventory.internal`, that is a sign of boundary violation, even though the code still compiles before running architecture tests.

## 3. Evaluate Public API Quality

A public API should describe the business capability the consumer needs while keeping implementation details inside the owning module. Review the full signature of every public type and method:

- Return types and element types inside `List`, `Optional`, `Map`, or other generics.
- Parameter types and commands that the consumer must construct.
- Declared exceptions or error types that the consumer must handle.
- Parent interfaces, generic bounds, and inherited public types.
- Whether DTOs contain only necessary data or inadvertently expose entities/persistence models.

A bad example is an API returning an internal entity:

```java
package com.acme.shop.orders;

import java.util.Optional;
import java.util.UUID;

import com.acme.shop.orders.internal.OrderEntity;

public interface OrderLookup {

    Optional<OrderEntity> findById(UUID orderId);
}
```

The consumer must know `OrderEntity` to read the result. If the entity changes due to database mapping, JPA relationships, or storage layout, the consumer can break even though the order lookup business capability has not changed.

A better design returns a DTO belonging to the public API:

```java
package com.acme.shop.orders;

import java.util.UUID;

public record OrderSummary(
        UUID orderId,
        String status,
        String shippingAddress
) {}
```

```java
package com.acme.shop.orders;

import java.util.Optional;
import java.util.UUID;

public interface OrderLookup {

    Optional<OrderSummary> findById(UUID orderId);
}
```

The implementation inside `orders` is responsible for reading the entity and converting it into `OrderSummary`. Consumers depend only on the business contract without needing to know about repositories or persistence structure.

A good API should also avoid exposing too many operations merely because the current implementation happens to have those methods. Keep the API surface small, focused on the use cases consumers genuinely need, and maintainable over time.

## 4. When Should You Create a Named Interface?

The root package is already the default API. A Named Interface is useful when a module has multiple contract groups and wants to expose each group with a clear name. For example, `orders` can provide separate synchronous APIs and event contracts:

```java
@org.springframework.modulith.NamedInterface("api")
package com.acme.shop.orders.api;
```

```java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

Each declaration goes into its respective `package-info.java` file. The `orders.api` package holds contracts that consumers call directly; `orders.events` holds event types that listeners in other modules need to reference.

An `inventory` module can expose a stock check API:

```java
package com.acme.shop.inventory.api;

public interface StockAvailability {

    boolean isAvailable(String productId, int quantity);
}
```

The consumer `orders` can declare that it only allows dependencies on the named interface `inventory::api`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory::api"
)
package com.acme.shop.orders;
```

The name `inventory::api` consists of the target module name and the Named Interface name. This declaration makes clear which contract of `inventory` `orders` is permitted to use. It does not allow `orders` to access `inventory.internal`.

### Choosing the Granularity of Named Interfaces

Do not create a Named Interface for every subpackage. Create one only when there is a meaningful contract group with clear consumers:

| Contract Group | Example Name | When Appropriate |
|---|---|---|
| Synchronous API | `api` | Consumers call business services or interfaces |
| Event contract | `events` | Other modules listen to events published by the owning module |
| Integration port/SPI | `spi` or `ports` | Adapters or other modules implement an exposed abstraction |
| Dedicated admin API | Name reflecting the function | Only when there are specific consumers and responsibility boundaries |

A Named Interface should reflect the purpose of the contract, not generic technical names like `common`, `misc`, or `utils`. If different consumer groups require different contracts, split interfaces according to actual needs to restrict dependencies.

## 5. Review Consumer Dependencies

After identifying APIs, check the consuming modules. For example, `orders` uses `inventory::api` and `customers`'s exposed root package:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory::api",
        "customers"
    }
)
package com.acme.shop.orders;
```

When a module declares `allowedDependencies`, its dependencies must be within the allowed list. The review should confirm each entry has a business rationale and that the consumer uses only the exposed API portion.

| Consumer | Declared Dependency | Type/Package Used | Evaluation |
|---|---|---|---|
| `orders` | `inventory::api` | `inventory.api.StockAvailability` | Valid if the package is annotated with Named Interface `api` |
| `orders` | `customers` | `customers.CustomerLookup` | Valid if the type is in the exposed root package |
| `shipping` | `orders::api` | `orders.api.OrderLookup` | Valid if Named Interface `api` is exposed |
| `shipping` | `orders::api` | `orders.internal.OrderEntity` | Violation because the referenced type belongs to an internal package |

Do not add the entire module to the allowlist just to make verification pass. If a consumer only needs one Named Interface, declare that exact interface. This helps reviewers clearly see the integration surface a module depends on.

## 6. Review Event Contracts and Dependency Direction

Events are public contracts when listeners in other modules need to reference the event type. Suppose `orders` owns the `OrderCompleted` event and `inventory` listens to it:

```java
package com.acme.shop.orders.events;

import java.time.Instant;
import java.util.UUID;

public record OrderCompleted(UUID orderId, Instant completedAt) {}
```

The listener in `inventory` references the event:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.events.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderCompleted {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory process by orderId.
    }
}
```

When the event package is annotated with `@NamedInterface("events")`, the `inventory` module can restrict its dependency:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "orders::events"
)
package com.acme.shop.inventory;
```

The runtime flow is `orders` publishes the event and `inventory` processes it. The architectural dependency is `inventory → orders::events`, because the listener imports the event type belonging to `orders`. The publisher does not need to import `inventory`'s listener or service.

During review, verify that the event represents a business fact that has occurred, that the payload contains only necessary data, and that it does not carry internal entities or objects. If a consumer needs to query or invoke a synchronous capability, an event may not be the right contract; consider an API or port.

## 7. Detect Signs of Internal Leakage

The following cases should be flagged during a design review:

| Sign | Risk | Remediation |
|---|---|---|
| Consumer imports `*.internal.*` | Crosses package boundary | Switch to an API or Named Interface |
| API returns JPA entity | Exposes persistence model | Convert to a business DTO |
| Public method accepts internal command | Consumer must know implementation types | Move the contract command to the public API |
| Named Interface contains repository or adapter | Exposes implementation details | Separate contract from implementation |
| Named Interface named `common` holds unrelated contract types | API surface too broad, hard to manage | Split by purpose and consumer |
| Allowlist permits the whole module when only one interface is needed | Consumer granted broader access than needed | Use `module::namedInterface` |
| Two modules expose mutually dependent types | Risk of cycles and coupling | Re-examine contract ownership or use events/ports |

A type inside an `internal` package can still be declared `public` so classes within the application can access it in Java. That is no reason to expose that package. If a consumer is using that type, identify the minimal business contract the consumer needs and move that contract to the owning module.

## 8. Verify the Design Review with ApplicationModules

After reviewing packages and dependencies, use `ApplicationModules` to verify the actual model:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleDesign() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
        modules.verify();
    }
}
```

`modules.forEach(System.out::println)` lets reviewers inspect detected modules, base packages, beans, and visibility. `verify()` checks core rules such as dependency cycles, API access, and `allowedDependencies`.

If verification fails, read the source module, target module, and the involved package/type. A package access error usually indicates a consumer is using an internal package; a dependency allowlist error indicates an undeclared relationship; a cycle error requires reviewing the entire dependency path.

Verification does not replace human judgment on the business quality of an API. Tests can pass while an API remains too broad, a DTO exposes unnecessary fields, or a Named Interface name is unclear. Therefore, combine automated checks with contract and consumer reviews.

## 9. Reviewer Checklist

Use the following checklist in a design review session:

| Item | Question | Output to Record |
|---|---|---|
| Module ownership | Does every API and event contract have a clear owning module? | Owning module name |
| Default API | Does the root package contain only types that should be public? | List of public types |
| Internal packages | Are repositories, entities, adapters, and helpers kept internal? | Packages to close |
| API signatures | Do return types, parameters, generics, and exceptions leak internal types? | Signatures to fix |
| Named Interfaces | Does each interface have a specific purpose and consumer? | Interface name and consumers |
| Allowed dependencies | Does the allowlist restrict strictly to needed modules/interfaces? | Approved dependencies |
| Event contracts | Are event types stable, self-contained, and owned by the publisher? | Event owner and listeners |
| Dependency direction | Do edges flow logically without forming cycles? | Reviewed module graph |
| Automated verification | Does `ApplicationModules.verify()` run in CI? | Verification result |
| Migration impact | Are there legacy consumers that need to move off internal APIs? | Owner and migration plan |

## 10. Record Review Findings and Decisions

Each finding should include a specific location, severity level, and next action. You can record findings using this template:

| Finding | Severity | Evidence | Decision |
|---|---|---|---|
| `shipping` imports `orders.internal.OrderEntity` | Blocker | Import and return type in `ShippingService` | Replace with `orders::api.OrderSummary` |
| `orders` depends on all of `inventory` but only uses stock contract | Improvement | `package-info.java` permits `inventory` | Split `inventory::api` and narrow allowlist |
| `inventory` listens to `OrderCompleted` | Accepted | Listener only references `orders::events` | Keep one-way dependency `inventory → orders::events` |
| `customers` exposes DTO with persistence-only fields | Change required | `CustomerDetails` contains internal columns | Create DTO containing only data consumers need |

Classification can use three levels:

- **Blocker:** boundary violation, internal type leakage, or dependency cycle that must be fixed before accepting the design.
- **Change required:** unclear purpose for an API or Named Interface that needs adjustment before merging or completing the review.
- **Accepted:** intentional dependency with a clear contract confirmed valid by verification.

Do not mark a finding as accepted just because `ApplicationModules.verify()` passes. Reviewers must still confirm that the consumer needs that exact contract and that packages are exposed at minimal scope.

## 11. Design Review Exercise

Consider the following design:

```text
orders
  ├── public: OrderService
  └── internal: OrderEntity, OrderRepository

inventory
  ├── api: StockAvailability
  └── internal: StockRepository

shipping
  └── ShippingService
```

Recorded relationships:

1. `orders` calls `inventory.api.StockAvailability`.
2. `shipping` imports `orders.internal.OrderEntity`.
3. `inventory` listens to `orders.events.OrderCompleted`.
4. `orders` declares `allowedDependencies = "inventory"` even though it only uses `inventory::api`.

Review each relationship:

| Relationship | Evaluation | Proposed Action |
|---|---|---|
| `orders` uses `inventory::api` | Valid if the package is annotated as a Named Interface | Keep API and narrow allowlist to `inventory::api` |
| `shipping` uses `orders.internal.OrderEntity` | Boundary violation | Create public DTO/API in `orders` and migrate consumer |
| `inventory` listens to `orders::events` | Valid if event package is exposed and payload is stable | Keep one-way dependency from listener to event owner |
| `orders` allows all of `inventory` | Broader than currently needed | Switch allowlist to the required named interface |

Then carry out these steps:

1. Write or update `package-info.java` to annotate `inventory.api` and `orders.events` with `@NamedInterface`.
2. Replace `OrderEntity` in `shipping`'s contract with a public DTO belonging to `orders`.
3. Narrow `allowedDependencies` of `orders` and `inventory` to the named interfaces actually used.
4. Print the module model and run `ApplicationModules.verify()`.
5. Record remaining findings, assigned owners, and criteria for review acceptance.

## 12. Self-Check Questions

| Question | Expected Answer |
|---|---|
| Does a `public` class in an `internal` package automatically become an API? | No. Visibility in the module model depends on packages and Named Interface declarations. |
| When is the root package sufficient? | When the module has a small, clear API surface and does not need separate contract groups. |
| When should you create a Named Interface? | When there is a contract group with a clear purpose and specific consumers that needs to be exposed separately. |
| What does `inventory::api` represent? | The Named Interface `api` of the `inventory` module. |
| Why should APIs not return internal JPA entities? | It couples consumers to persistence details and hinders refactoring. |
| Does `verify()` replace a design review? | No. It checks automated rules, while reviewers evaluate contract semantics and scope. |

After this lesson, you should be able to classify packages, detect internal leakage, decide when to use Named Interfaces, review allowlists, and document evidence-based review findings. The goal is for every inter-module dependency to pass through a contract with a clear owner, scope, and rationale.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API — `NamedInterface`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith API — `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
