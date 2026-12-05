# API in the Root Package and Implementation in Sub-packages

When organizing a Spring Modulith application module, package placement clearly shows which part is the public contract and which part is implementation detail. By default convention, **the module's root package (base package) is the public API**, while sub-packages are considered internal. You can rely on this convention so that other modules depend only on the types that the owning module intentionally exposes.

For example, the `catalog` module provides product lookup functionality to the `orders` module. `catalog` should place the interface allowed for external use in its root package; the service implementation, repository, and entity are placed in internal sub-packages.

## 1. Package structure expressing API boundaries

Suppose a Spring Boot application has the following structure:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java          # Public API
│   ├── ProductSummary.java          # Return data type
│   └── internal
│       ├── DefaultProductCatalog.java
│       ├── ProductRepository.java
│       └── ProductEntity.java
└── orders
    └── internal
        └── OrderService.java
```

In this structure:

- `com.example.shop.catalog` is the root package of the `catalog` module. Types placed directly here form the default API that other modules can use.
- `com.example.shop.catalog.internal` is a sub-package. It contains the implementation of `catalog` and is treated as internal under the default convention.
- `com.example.shop.orders` is another module. Its source code should call `ProductCatalog` instead of depending on `DefaultProductCatalog`, `ProductRepository`, or `ProductEntity`.

This boundary lets readers recognize the module's contract directly from the source code structure. When changing how data is stored or how processing algorithms work, the team can modify classes in `internal` without forcing calling modules to change as well.

## 2. Placing public interfaces in the root package

Design the API around the business functionality the module wants to provide. For example, the `catalog` module exposes an interface to look up product information:

```java
package com.example.shop.catalog;

import java.util.Optional;
import java.util.UUID;

public interface ProductCatalog {

    Optional<ProductSummary> findById(UUID productId);
}
```

The return data type is also part of the public contract, so it should be placed in the root package:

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

These two types tell other modules what functionality `catalog` supports and what data it returns. They do not expose how the module queries the database or stores products.

## 3. Placing implementations in internal sub-packages

The implementation of the interface can reside in the `internal` package:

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

`DefaultProductCatalog` is a Spring bean registered via `@Service`, yet it still belongs to the internal package of the `catalog` module. `ProductRepository` and `ProductEntity` can also be placed in this package or other internal sub-packages.

The important point is that **a bean can be managed by Spring at runtime while still being an internal implementation architecturally**. Annotating a class with `@Service` does not automatically make that class part of the application module's public API.

## 4. Other modules depend only on the public API

The `orders` module uses the interface in `catalog`'s root package:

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

        // Continue order processing with the product information.
    }
}
```

Spring injects the bean implementing `ProductCatalog` into `OrderService`. The `orders` code only knows about the public interface and data type. It does not need to know that the concrete bean is `DefaultProductCatalog` or which repository supplies the data.

When `catalog` switches from JPA to another persistence mechanism, as long as the `ProductCatalog` contract is preserved, the `orders` module does not have to depend on that internal change.

## 5. Why should implementations not be placed in the root package?

If both the API and implementation are placed in the root package, all of those types sit in the module's default API area. Consumers of the module might start depending on classes that were created purely for implementation purposes.

For example, when `ProductRepository` or `DefaultProductCatalog` sits in `com.example.shop.catalog`, another module could import them directly. Then changing the repository, persistence framework, or how the service is instantiated can easily ripple into calling modules.

Placing implementations in sub-packages establishes a clear distinction:

| Component | Recommended location | Reason |
|---|---|---|
| Public business interface | Root package, e.g., `catalog` | Serves as the contract for other modules |
| Public DTO or return type | Root package, e.g., `catalog` | Part of the API contract |
| Service implementing the interface | Sub-package, e.g., `catalog.internal` | Processing details of the owning module |
| Repositories and persistence adapters | Internal sub-package | Prevents other modules from depending on storage details |
| Entities and persistence data types | Internal sub-package | Keeps the persistence model inside the module |

Not every type needs to be made public. Put only the types that the module genuinely commits to supporting for callers into the root package. In particular, avoid letting JPA entities, repositories, or framework-dependent types become cross-module contracts when callers only need a simple business API.

## 6. Spring Modulith verifies sub-package access

In Java, a `public` class in a sub-package can still be imported at the language level. Java treats `com.example.shop.catalog` and `com.example.shop.catalog.internal` as two different packages, yet the `public` keyword still allows classes in other packages to access public classes. Therefore, relying on Java visibility alone is not enough to express full architectural rules.

Spring Modulith treats sub-packages as internal by default and can detect when another module accesses them when verifying the model:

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

If `orders` imports `com.example.shop.catalog.internal.ProductRepository`, the architecture verification can report an error for accessing an internal package of the `catalog` module. In that case, adjust the caller to use the public API or revise the boundary design if there is a clear business reason.

## 7. When a sub-package needs to be exposed

Sometimes a module needs to provide multiple API groups and wants to organize them in separate sub-packages. Spring Modulith supports `@NamedInterface` to selectively expose a sub-package.

For example, the `catalog` module wants to expose an API group named `api`:

```java
@org.springframework.modulith.NamedInterface("api")
package com.example.shop.catalog.api;
```

Then `catalog.api` becomes a named interface of the module. Other modules can be configured to depend on `catalog::api` if needed. Other sub-packages remain internal unless exposed through the corresponding mechanism.

A named interface is an option when APIs need to be grouped separately or when a module has multiple public contracts. For small modules, placing interfaces in the root package is usually simpler and easier to understand. Whichever option you choose, expose only the contract that the module intends to maintain.

## 8. Practical rule of thumb

When organizing packages for each application module, start with a clear root package. Place business interfaces and public data types there. Put service implementations, repositories, adapters, entities, and technical details in internal sub-packages. Other modules should import only types in the public API or declared named interfaces.

Then use `ApplicationModules.of(ShopApplication.class).verify()` in your architecture tests to catch unauthorized access to sub-packages and other dependency violations. The package structure then becomes part of an automatically verifiable architectural contract, helping modules evolve more independently while keeping business boundaries clear.
