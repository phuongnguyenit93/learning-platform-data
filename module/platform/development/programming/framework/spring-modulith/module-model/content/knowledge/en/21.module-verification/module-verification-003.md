# Access Other Modules Only Through APIs

In a modular monolith, application modules can run within the same Spring Boot application, yet each module still needs to retain ownership over its data and implementation. When the `orders` module needs functionality from `catalog`, it should use the contract that `catalog` exposes instead of importing that module's internal repositories, entities, or services.

Spring Modulith models this rule using package arrangement. By default, types located directly in a module's base package form the default API; sub-packages are internal, except for packages intentionally exposed via `@NamedInterface`. `ApplicationModules.verify()` can detect when a module accesses an internal sub-package of another module.

## 1. Package Structure Defines the API and Internal Parts

Suppose an e-commerce application has the structure:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java          # Default API
│   ├── ProductSummary.java          # Public data type
│   └── internal
│       ├── DefaultProductCatalog.java
│       ├── ProductEntity.java
│       └── ProductRepository.java
└── orders
    └── internal
        └── OrderService.java
```

The direct sub-packages `catalog` and `orders` are application modules. Inside the `catalog` module:

- `com.example.shop.catalog` is the base package and provides the default API.
- `com.example.shop.catalog.internal` is an internal sub-package.
- Other modules may depend on public types in the base package.
- Other modules may not access types in `internal` under the default closed module rules.

This boundary does not depend on whether a class is marked `public` or `@Service`. It is determined by the package model and the architectural rules checked by Spring Modulith.

## 2. Expose the Contract Consumers Actually Need

The `catalog` module should expose a business-oriented contract, such as the ability to look up product information:

```java
package com.example.shop.catalog;

import java.util.Optional;
import java.util.UUID;

public interface ProductCatalog {

    Optional<ProductSummary> findById(UUID productId);
}
```

The returned data type is also part of the public contract:

```java
package com.example.shop.catalog;

import java.math.BigDecimal;
import java.util.UUID;

public record ProductSummary(
        UUID id,
        String name,
        BigDecimal price) {
}
```

These two types tell the `orders` module what functionality is supported and what data is available to use. They do not leak JPA entities, repositories, or how `catalog` queries data.

The implementation stays in a sub-package:

```java
package com.example.shop.catalog.internal;

import com.example.shop.catalog.ProductCatalog;
import com.example.shop.catalog.ProductSummary;
import org.springframework.stereotype.Service;

import java.util.Optional;
import java.util.UUID;

@Service
class DefaultProductCatalog implements ProductCatalog {

    private final ProductRepository repository;

    DefaultProductCatalog(ProductRepository repository) {
        this.repository = repository;
    }

    @Override
    public Optional<ProductSummary> findById(UUID productId) {
        return repository.findById(productId)
                .map(product -> new ProductSummary(
                        product.getId(),
                        product.getName(),
                        product.getPrice()));
    }
}
```

Spring can manage `DefaultProductCatalog` as a bean, yet that class remains an internal implementation architecturally. Consumers do not need to know which concrete implementation is injected.

## 3. Accessing Internal Implementations Is a Boundary Violation

The following example shows a dependency that should not exist:

```java
package com.example.shop.orders.internal;

import com.example.shop.catalog.internal.ProductRepository;
import org.springframework.stereotype.Service;

@Service
class OrderService {

    private final ProductRepository products;

    OrderService(ProductRepository products) {
        this.products = products;
    }
}
```

`ProductRepository` belongs to `catalog.internal`. `orders` is depending on how `catalog` stores products instead of depending on catalog's business contract.

If `ProductRepository` is a `public` type, the Java compiler may allow the import. However, Spring Modulith treats this as accessing an internal sub-package and can report a violation when running `ApplicationModules.verify()`.

The consumer should depend on the API:

```java
package com.example.shop.orders.internal;

import com.example.shop.catalog.ProductCatalog;
import org.springframework.stereotype.Service;

import java.util.UUID;

@Service
class OrderService {

    private final ProductCatalog productCatalog;

    OrderService(ProductCatalog productCatalog) {
        this.productCatalog = productCatalog;
    }

    void validateProduct(UUID productId) {
        var product = productCatalog.findById(productId)
                .orElseThrow(() ->
                        new IllegalArgumentException("Product not found"));

        // Use public data to continue processing the order.
    }
}
```

When `catalog` replaces JPA with JDBC or another adapter, `orders` does not need to change as long as the `ProductCatalog` contract keeps its meaning.

## 4. Java Visibility Does Not Replace Module Rules

Java and Spring Modulith control two different dimensions:

| Mechanism | What does it control? |
|---|---|
| `public`, `protected`, package-private, `private` | Accessibility of types and members at the Java language level |
| Base package and sub-packages | Default API boundary and internal part of an application module |
| `@NamedInterface` | Selectively exposing a sub-package as a module API |
| `allowedDependencies` | Which modules or named interfaces a source module is allowed to depend on |
| `ApplicationModules.verify()` | Checking module rules against the actual detected dependencies |

A `public` class in `catalog.internal` can still be considered internal by Spring Modulith. Conversely, a package-private class still cannot be accessed in Java from another package just because the module exposed that package. To use an API across modules, a type must have suitable Java visibility and reside in an API area recognized by Spring Modulith.

Therefore, using `public` alone is not enough to expose an architectural API. Place types in the right package and use verification to protect boundaries.

## 5. Exposing Sub-Packages with Named Interfaces When Needed

If a module has multiple API groups, you do not need to put every type into the base package. Spring Modulith allows exposing a sub-package with `@NamedInterface`.

For example, the `catalog` module has a query API group:

```text
com.example.shop.catalog
├── ProductCatalog.java
├── query
│   ├── package-info.java
│   ├── ProductLookup.java
│   └── ProductSummary.java
└── internal
    ├── ProductRepository.java
    └── DefaultProductCatalog.java
```

Contents of `query/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("query")
package com.example.shop.catalog.query;
```

Other modules can use types in `catalog.query` because this package has been exposed with a name. Other packages such as `catalog.internal` remain internal unless opened with a corresponding declaration.

Named interfaces help the owning module organize APIs into meaningful groups. Only expose contracts that consumers actually need; do not annotate `internal`, `persistence`, or `adapter` as named interfaces merely to make an existing dependency pass checks.

## 6. Combining APIs with allowedDependencies

The API answers the question: **which types of this module may other modules reference?** `allowedDependencies` answers the question: **which modules or named interfaces may the current module depend on?** These two rules complement each other.

For example, the `orders` module only needs the query API of `catalog`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::query"
)
package com.example.shop.orders;
```

This declaration restricts `orders`'s dependency to the `query` named interface of `catalog`. If `orders` is only allowed to use the API in `catalog`'s base package, you can declare the module name `catalog`.

A few points to distinguish:

- If `allowedDependencies` is not declared, the module is not restricted by this allow-list; API/internal access rules still apply.
- If `allowedDependencies = {}` is declared, the module is not allowed to depend on any other application module.
- `allowedDependencies = "catalog"` does not turn `catalog.internal` into an API.
- `allowedDependencies = "catalog::query"` allows the `query` API group, but does not open other internal sub-packages.

Therefore, a broad allow-list cannot replace API design. A module can be allowed to depend on `catalog` and still violate boundaries if it directly imports types from `catalog.internal`.

## 7. Events Must Also Use Public Contracts

Communicating via events does not remove the API requirement. An event type is owned by the publishing module and needs to be exposed in the base package or a named interface so other modules can reference it.

For example, the `orders` module publishes an event:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderCompleted(UUID orderId) {
}
```

The `inventory` module listens to the event:

```java
package com.example.shop.inventory.internal;

import com.example.shop.orders.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryEventHandler {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory after the order completes.
    }
}
```

`inventory` depends on `orders`'s `OrderCompleted` event contract. It does not need to access `orders`'s internal implementation. The dependency direction created by the listener must still match `allowedDependencies` and the module graph.

## 8. Enforcing API-Only Access with verify()

Spring Modulith provides `ApplicationModules.verify()` to check structure and dependencies between application modules. You can place the check in test sources:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When the test runs, Spring Modulith analyzes dependencies between modules and checks rules such as:

- No access to internal sub-packages of another closed module.
- Only depending on modules or named interfaces permitted by the allow-list, if the module declares restrictions.
- No dependency cycles between modules according to verification rules.

If `orders` imports `catalog.internal.ProductRepository`, verification can fail even though the Java compiler accepts that class. Replace the import with a public API, or re-evaluate business ownership if the consumer genuinely needs a capability not yet provided by catalog.

## 9. Open Modules Are Exceptions That Need Control

`@ApplicationModule(type = Type.OPEN)` relaxes internal package access rules: types in sub-packages are placed into the unnamed interface, unless a type or package is assigned to a separate named interface. Open modules are also excluded from the cycle detection algorithm.

Open modules can be helpful when migrating a legacy codebase where many modules access one another across sub-packages. However, it reduces boundary protection. For new modules or modules that already have clear APIs, keep the default `CLOSED` setting and expose only the contracts needed.

Do not mark a module as `OPEN` just to bypass an internal access error. Treat a verification failure as a signal to identify a missing API or a dependency pointing in the wrong direction.

## 10. Workflow for Applying This in a Project

When a module needs functionality from another module, follow this order:

1. Identify the module that owns the needed behavior or data.
2. Design an interface, DTO, or event type expressing the business contract.
3. Place the contract in the owning module's base package or a named interface.
4. Keep implementing services, repositories, entities, and adapters in internal sub-packages.
5. Update consumers to import only types belonging to the public API.
6. Declare a sufficiently narrow `allowedDependencies` list if you want to restrict dependency directions.
7. Run `ApplicationModules.of(ShopApplication.class).verify()` in architectural tests.
8. When verification fails, trace the source type and target type, then fix the contract or dependency direction instead of arbitrarily opening internal packages.

A boundary is meaningful when consumers only know the contracts they need, the owning module remains free to change its implementation, and those rules are verified automatically. Spring Modulith helps catch unintended cross-module accesses so a modular monolith preserves its business boundaries as the codebase grows.
