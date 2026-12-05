# Reducing Direct Dependencies on Internals

In a long-standing Spring Boot application, packages often grow based on immediate needs. One module may directly call services, repositories, or entities buried inside another module because those classes already exist and are declared public. While this gets features shipped quickly, over time it couples modules to each other's implementation details. When one team changes a repository or data structure, unrelated modules end up having to change as well.

Spring Modulith helps identify and control those relationships. To modernize an application incrementally, locate dependencies reaching into internal packages, determine the business contract each consumer truly needs, and migrate consumers one by one to the owning module's root package or exposed named interfaces. After each step, re-verify the architecture to ensure boundaries improve while business behavior remains stable.

## 1. Why do direct dependencies on internals hurt maintainability?

Suppose an application has two modules, `orders` and `billing`:

~~~text
com.example
├── orders
│   ├── api
│   │   └── OrderManagement.java
│   └── internal
│       ├── OrderService.java
│       ├── OrderRepository.java
│       └── OrderEntity.java
└── billing
    └── InvoiceService.java
~~~

If `InvoiceService` directly imports `OrderRepository` or `OrderEntity`, the `billing` module depends on how `orders` stores and processes its data. A change such as replacing JPA with another persistence mechanism could force `billing` to change even though invoicing business logic did not change.

Common issues when internal dependencies spread:

- **Ripple changes:** modifying an implementation class forces multiple modules to edit and re-release.
- **Blurred business boundaries:** consumers run repository queries themselves or duplicate rules that belong to the owning module.
- **Harder testing:** consumer tests must set up persistence details or mock internal classes.
- **Cyclic dependencies:** two modules directly call each other's services and gradually become impossible to evolve independently.
- **Harder upgrades:** the development team cannot refactor the providing module because they do not know how many consumers rely on its implementation.

A Java class declared `public` can be imported from another package under Java language rules. That only tells you the compiler permits the reference; it does not mean the class is a public contract of the application module.

## 2. Identifying dependency points into internals

Start by searching for cross-module references. You can use your IDE's Find Usages feature or search imports across the source code. For example, if the `billing` module references the `orders` module, look for imports like:

~~~java
import com.example.orders.internal.*;
~~~

Do not check import statements alone. A consumer can depend on an internal type via:

- Method parameter types or return types.
- Field injection or constructor injection.
- Generic types, superclasses, or implemented interfaces.
- Annotations or configurations referencing an internal class.
- Entities or repositories used in direct queries.

Build a list by consumer and provider to pinpoint where changes are needed:

| Consumer | Current dependency | Actual business need |
|---|---|---|
| billing | orders.internal.OrderRepository | Retrieve order information for invoicing |
| shipping | inventory.internal.StockRepository | Check available stock quantity for delivery |
| notifications | orders.internal.OrderEntity | Receive completed order information |

This table helps separate the business need from how the consumer currently satisfies it. For example, `shipping` needs to know whether stock is available; it does not inherently need to know which repository queries the inventory table.

## 3. Returning contracts to the owning module

Let the module providing the capability define an API describing the business operation consumers need. For example, the `inventory` module provides an interface:

~~~java
package com.example.inventory.api;

public interface StockAvailability {

    boolean isAvailable(String sku, int quantity);
}
~~~

Mark the `api` package as a named interface in `package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("api")
package com.example.inventory.api;
~~~

The implementation and repository remain internal to the module:

~~~java
package com.example.inventory.internal;

import com.example.inventory.api.StockAvailability;
import org.springframework.stereotype.Service;

@Service
class StockAvailabilityService implements StockAvailability {

    private final StockRepository repository;

    StockAvailabilityService(StockRepository repository) {
        this.repository = repository;
    }

    @Override
    public boolean isAvailable(String sku, int quantity) {
        return repository.availableQuantity(sku) >= quantity;
    }
}
~~~

The `shipping` module only needs to inject the contract:

~~~java
package com.example.shipping;

import com.example.inventory.api.StockAvailability;
import org.springframework.stereotype.Service;

@Service
public class ShippingService {

    private final StockAvailability stock;

    public ShippingService(StockAvailability stock) {
        this.stock = stock;
    }

    public void prepare(String sku, int quantity) {
        if (!stock.isAvailable(sku, quantity)) {
            throw new IllegalStateException("Insufficient stock for shipping");
        }

        // Continue shipping preparation workflow.
    }
}
~~~

Spring still finds the bean implementing `StockAvailability` and injects it into the constructor. The consumer does not need to know which repository the implementation uses, how data is queried, or whether caching is involved. The `inventory` module can change those details without forcing `shipping` to change, as long as the API contract holds.

If the API is small and does not require a separate package group, you can place the interface directly in the root package `com.example.inventory`. The root package is the module's default API. A named interface is ideal when you want to expose a named group of contracts and constrain dependencies by group.

## 4. Constraining dependencies with `allowedDependencies`

Once clear APIs are in place, declare that the consuming module is only allowed to depend on the named interface it needs. In `package-info.java` of the `shipping` module:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory::api"
)
package com.example.shipping;
~~~

The `inventory::api` syntax specifies both the target module and the permitted named interface. If `shipping` references another unexposed package in `inventory`, architecture verification detects a violation.

If a consumer only uses the default API in the root package, you can restrict by module name:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "inventory"
)
package com.example.shipping;
~~~

When declaring `allowedDependencies`, list only the modules the consumer actually needs. Avoid adding an overly broad list just to make tests pass. This list serves as executable documentation of the relationships a module is permitted to maintain.

## 5. Migrating consumers incrementally without rewriting the whole system

With a legacy system, avoid trying to move every class at once. You can follow an incremental roadmap:

1. **Pick a small-scoped dependency.** Start with one consumer and one clear business operation.
2. **Determine the business owner.** Decide which module owns those rules and data.
3. **Design a minimal contract.** Include only the operations and data the consumer needs in the API, without copying entire repositories or entities.
4. **Create an adapter or facade in the provider.** The adapter calls the existing implementation and converts results into public API types.
5. **Switch the consumer to the new contract.** Update imports and constructor injection while preserving business outcomes.
6. **Verify behavior and architecture.** Run relevant functional tests alongside architecture tests.
7. **Remove old access paths.** Once no consumers remain, delete or narrow the legacy internal API where appropriate.

During the transition, you can keep a compatibility facade so legacy consumers migrate gradually. The facade should delegate to the current implementation and centralize translation at a single boundary. Avoid letting the facade become a second API housing heavy business logic or continuing to expose repositories and entities.

For instance, if multiple consumers use `orders`'s repository, you can create `OrderLookup` in the API package returning a stable read model. Migrate consumers one by one to `OrderLookup`, and only then change or remove direct repository accesses. Migrating consumer by consumer keeps each change small, easy to review, and independently reversible.

## 6. Preventing internal types from leaking through the API

Creating a public interface that still returns an internal entity leaves consumers coupled to implementation details. The following example does not establish a clean boundary:

~~~java
package com.example.orders.api;

import com.example.orders.internal.OrderEntity;
import java.util.UUID;

public interface OrderLookup {

    OrderEntity findById(UUID id);
}
~~~

Instead, define a result type suited to the contract:

~~~java
package com.example.orders.api;

import java.math.BigDecimal;
import java.util.UUID;

public record OrderSummary(
        UUID id,
        String customerReference,
        BigDecimal total
) {}
~~~

~~~java
package com.example.orders.api;

import java.util.Optional;
import java.util.UUID;

public interface OrderLookup {

    Optional<OrderSummary> findSummary(UUID orderId);
}
~~~

The implementation in `orders.internal` maps the entity to `OrderSummary`. The consumer receives only the necessary data and cannot access lazy associations or invoke persistence methods on the entity.

When designing contracts, watch out for these types:

- **Entities and persistence models:** do not return JPA entities or Hibernate proxies across module boundaries.
- **Repositories:** do not expose repositories just to let consumers decide how to query data.
- **Exceptions:** use domain-meaningful errors in the API when consumers need to handle them; do not let consumers depend on persistence library exceptions.
- **Mutable collections:** return immutable structures or copies so consumers cannot mutate internal state.
- **Overly broad DTOs:** include only the data needed for the use case; avoid creating an object mirroring every field of an entity.

A good API describes what the module provides. It does not describe database tables, repositories, or how the provider implements the feature.

## 7. Resolving cyclic dependencies when extracting internals

Sometimes a consumer accesses internals because two modules have been sharing logic back and forth. For example:

- `orders` calls `billing` to calculate payment status.
- `billing` in turn calls `orders` to fetch order information.

This is a sign to revisit business ownership and dependency direction. Several resolution options exist:

- Move the rule to the module owning that data or domain concept, and provide a one-way API.
- Create a small contract in the module that truly owns the shared concept.
- Use application events when a module only needs to announce that something happened without needing a synchronous result from the consumer.
- Use an adapter at the boundary when integrating a legacy system or model with different terminology and structure.

Avoid creating a `common` or `shared` module and dumping every widely used type into it. An overly broad shared module easily becomes a dependency magnet and undermines business boundaries. Only extract a shared contract when ownership and responsibilities are clear and stable.

## 8. Verifying step by step with Spring Modulith

Create an architecture test in the test source set:

~~~java
package com.example;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleDependencies() {
        ApplicationModules.of(Application.class).verify();
    }
}
~~~

This test catches invalid dependencies such as internal package accesses, cyclic dependencies, and `allowedDependencies` violations. Include the test in the test suite so every pull request modifying module structure is checked.

During the migration, you can follow this checklist table:

| Stage | What to verify |
|---|---|
| Before refactoring | Documented consumers and the internal types currently referenced |
| After creating the API | Contract accurately models the use case and does not leak entities/repositories |
| After migrating consumers | Consumers import only the root package or exposed named interfaces |
| After restricting dependencies | `allowedDependencies` accurately reflects permitted relationships |
| Before finishing | Architecture tests pass and legacy internal access paths are removed or have a clear transition plan |

If you need to inspect verification results for conditional handling, `ApplicationModules` also provides `detectViolations()` and the `Violations` object. For regular checks in JUnit, calling `verify()` is usually simplest because the test fails immediately upon any violation.

## 9. Example migration roadmap for the inventory module

Suppose `shipping` accesses `inventory`'s `StockRepository` to check stock. The change can be split into independent steps:

**Before migration**

~~~java
class ShippingService {

    private final StockRepository repository;

    ShippingService(StockRepository repository) {
        this.repository = repository;
    }

    boolean canShip(String sku, int quantity) {
        return repository.availableQuantity(sku) >= quantity;
    }
}
~~~

**After migration**

~~~java
class ShippingService {

    private final StockAvailability stock;

    ShippingService(StockAvailability stock) {
        this.stock = stock;
    }

    boolean canShip(String sku, int quantity) {
        return stock.isAvailable(sku, quantity);
    }
}
~~~

The `inventory` module owns how shippable quantity is computed. `shipping` simply consumes the result through the contract. This also lets `inventory` add rules for reservations, damaged goods, or per-warehouse stock without forcing consumer changes as long as the contract still meets the need.

## 10. Practice exercise

1. Pick a legacy module currently importing a repository or service directly from another module's `internal` package.
2. Record the consumer, provider, referenced type, and actual business use case.
3. Create an interface or contract type in the provider's root package or named interface.
4. Move the legacy implementation behind the contract, keeping business logic inside the owning module.
5. Migrate one consumer to constructor injection via the public API.
6. If needed, declare `allowedDependencies` to restrict the consumer to the exact module or named interface.
7. Run architecture tests and relevant business tests.
8. Migrate remaining consumers incrementally, then remove unused internal accesses.

After the exercise, you should be able to explain why a `public` Java type can still be an internal detail of an application module, how to design a minimal contract for consumers, and how to migrate legacy code without rewriting the entire application at once.

## References

- [Application Modules – Spring Modulith Reference](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Verifying Application Module Structure – Spring Modulith Reference](https://docs.spring.io/spring-modulith/reference/verification.html)
- [NamedInterface API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
