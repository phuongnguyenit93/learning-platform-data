# Designing an API Small Enough for a Meaningful Boundary

An application module only has a clear boundary when other modules know **just enough of what they need to use** without relying on internal implementation details. Therefore, the public API should be sufficient to complete callers' use cases, while not exposing repositories, entities, internal services, or operations that external callers have no business reason to invoke.

In Spring Modulith, package layout helps express this boundary: types located directly in the module's base package belong to the default API; subpackages are treated as internal unless deliberately exposed with `@NamedInterface`. Designing a small, cohesive API makes package conventions a meaningful boundary rather than merely a way to organize folders.

## 1. What Does a Small API Mean?

A small API does not mean an interface is only allowed to have one method or a module may only expose one class. A small API is an API that contains only the contracts consumers genuinely need in order to fulfill their own responsibilities.

A well-designed API typically has these characteristics:

- **Use-case driven:** methods express actions or queries with business meaning.
- **Cohesive:** methods and data types in the same contract serve a single clear capability.
- **Low implementation leakage:** consumers do not need to know how the module stores data, queries the database, or integrates frameworks.
- **Stable:** internal changes inside the module rarely affect consumers.
- **Clear ownership:** the module exposing the API is responsible for the semantics, behavior, and compatibility of that contract.

Evaluate an API with this question: if the internal implementation of the module is replaced, can consumers still function without modifying their code? If the answer is frequently no, the boundary is leaking too many details.

## 2. Starting from Consumer Needs

Suppose an e-commerce system has a `catalog` module and an `orders` module. When placing an order, `orders` needs to know whether a product exists and is eligible for sale. It does not need to query the product table, read JPA entities, or apply catalog's internal rules itself.

A package structure might look like this:

```text
com.example.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java          # Public API
│   ├── ProductSummary.java          # Public data
│   └── internal
│       ├── DefaultProductCatalog.java
│       ├── ProductEntity.java
│       └── ProductRepository.java
└── orders
    └── internal
        └── OrderService.java
```

The consumer only needs a contract describing product lookup capability:

```java
package com.example.shop.catalog;

import java.util.Optional;
import java.util.UUID;

public interface ProductCatalog {

    Optional<ProductSummary> findById(UUID productId);
}
```

The returned data type also belongs to the public contract:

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

`orders` receives enough information to build an order line. It does not receive `ProductEntity`, `ProductRepository`, or a persistence object containing unrelated internal fields.

## 3. Avoiding "Open the Whole Module" APIs

An overly broad API often starts by placing a catch-all service or persistence layer in the root package:

```java
// Example design that should not be exposed
public interface CatalogService {

    ProductEntity findEntity(UUID id);

    ProductRepository repository();

    void save(ProductEntity entity);

    void delete(UUID id);

    List<ProductEntity> findAllEntities();
}
```

Consumers can start depending on entities, repositories, and administrative operations they do not own. Later, `catalog` struggles to change its storage mechanism or business rules because multiple modules already rely on those details.

Instead, expose behaviors driven by real needs. For instance, `orders` needs to look up products to confirm orders, so `ProductCatalog` only needs to provide the appropriate query. If another consumer needs to check sellability, you can add a clearly named capability and contract, or extend the existing contract if both operations genuinely belong to the same responsibility.

Do not split every single method into its own interface just to make the API look small. A good API balances size and cohesion: operations serving the same capability can live in the same contract; capabilities with different lifecycles or consumers should be considered for separation.

## 4. Keeping Implementations in Subpackages

The API implementation should reside in an internal subpackage:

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

The repository and entity also belong to the internal part:

```java
package com.example.shop.catalog.internal;

import org.springframework.data.jpa.repository.JpaRepository;
import java.util.UUID;

interface ProductRepository extends JpaRepository<ProductEntity, UUID> {
}
```

`DefaultProductCatalog` can be a Spring bean via `@Service`, while remaining an internal implementation architecturally. The fact that Spring manages a bean does not make that class a public API of the application module.

The consumer references only the contract:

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

Through dependency injection, Spring supplies the corresponding implementation. The `orders` module does not need to know whether `catalog` uses JPA, JDBC, or another data source.

## 5. Exposing Just Enough Data Types

An API consists of more than interfaces or service classes. Every type appearing in method signatures becomes part of the contract that consumers must understand.

For example, if an API returns `ProductEntity`, consumers can become tied to:

- Table names and structures or persistence relationships.
- JPA annotations and lazy-loading rules.
- Internal fields serving only `catalog`.
- How the module manages entity state and updates.

Replace it with a DTO or value type designed for external use cases. A DTO should contain only the data consumers need; do not mechanically copy the entire entity.

Similarly, avoid making API signatures directly depend on framework types when consumers do not need to know about that framework. For instance, a module should generally return `Optional<ProductSummary>` or a business result type rather than returning `Page<Entity>`, `JpaRepository`, or a response type tightly coupled to the web layer.

For errors, choose a clear contract: meaningful business exceptions, a result type expressing failure cases, or a consistent application-wide handling convention. Do not force consumers to interpret persistence exceptions like `DataIntegrityViolationException` to make business decisions.

## 6. Using the Base Package or Named Interfaces Deliberately

Under Spring Modulith's default convention, types directly in the base package form the default API (unnamed interface). Subpackages are internal. Thus, a small API can be placed directly in the base package when a module has only one simple contract group.

If a module has multiple distinct API groups, use named interfaces for selective exposure:

```text
com.example.shop.catalog
├── package-info.java
├── ProductCatalog.java
├── query
│   ├── package-info.java
│   ├── ProductLookup.java
│   └── ProductSummary.java
├── administration
│   ├── package-info.java
│   ├── ProductAdministration.java
│   └── ProductUpdate.java
└── internal
    ├── ProductRepository.java
    └── DefaultProductCatalog.java
```

Declare the query API group:

```java
@org.springframework.modulith.NamedInterface("query")
package com.example.shop.catalog.query;
```

Declare the administration API group:

```java
@org.springframework.modulith.NamedInterface("administration")
package com.example.shop.catalog.administration;
```

A consumer can be permitted to depend only on the query group:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::query"
)
package com.example.shop.orders;
```

This makes it explicit that `orders` only needs the lookup contract. That module is not allowed to use the administration API without a corresponding reason and dependency permission.

You do not need to create a named interface for every package. Only expose an API group when there is a sufficiently clear distinction in consumer boundaries or responsibilities. Packages such as `internal`, `persistence`, and `adapter` should continue to stay private.

## 7. Good Boundaries Reduce the Impact of Changes

Consider several changes that can occur inside `catalog`:

| Internal change | Do consumers need to change? |
|---|---|
| Switching from JPA to JDBC | No, if the API and data semantics remain unchanged |
| Renaming `ProductEntity` | No, if the entity does not appear in the API |
| Replacing the repository with a client calling another service | No, if the public contract is maintained |
| Changing the `internal` package structure | No, if consumers do not import internal subpackages |
| Renaming or removing a public method | Likely yes, because that is a contract change |
| Removing a field from `ProductSummary` currently used by consumers | Likely yes, because the DTO is part of the API |

A small API does not make every change free. It limits how many changes can propagate to consumers and clarifies what the owning module commits to maintaining.

When a contract must change, consider compatibility: is adding a method or field compatible with existing consumers, does a new value need a default, and is a transition phase needed before removing the old API? In a modular monolith, you do not necessarily need HTTP-style versioning for every internal Java API, yet cross-module contract changes still need to be managed.

## 8. Verifying Boundaries with Spring Modulith

In Java, a `public` class in a subpackage can still be imported at the language level. Therefore, Java visibility alone is not enough to protect module boundaries. Spring Modulith can verify when another module accesses an internal subpackage.

Create an architecture test:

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

If `orders` imports `com.example.shop.catalog.internal.ProductRepository`, verification can report an error because `orders` is accessing an internal package of `catalog`. If `orders` only uses `ProductCatalog` in the base package or a permitted named interface, the dependency aligns with the modeled boundary.

You can add a test to confirm the public API contains the expected type:

```java
package com.example.shop;

import static org.junit.jupiter.api.Assertions.assertTrue;

import com.example.shop.catalog.query.ProductLookup;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class CatalogApiTests {

    @Test
    void productLookupIsPartOfCatalogQueryInterface() {
        var modules = ApplicationModules.of(ShopApplication.class);

        var catalog = modules.getModuleByType(ProductLookup.class)
                .orElseThrow();

        boolean exposed = catalog.getNamedInterfaces().stream()
                .anyMatch(namedInterface ->
                        namedInterface.isNamed()
                                && namedInterface.getName().equals("query")
                                && namedInterface.contains(ProductLookup.class));

        assertTrue(exposed);
    }
}
```

The second test checks that a specific type belongs to the expected named interface. It is useful when the API package is a critical part of the contract and the team wants to detect accidental moves or removed annotations.

## 9. Checklist for Designing a Small Enough API

Before exposing a type, check:

| Question | If the answer is "no" |
|---|---|
| Does a consumer outside the module genuinely need this type? | Keep the type in an internal subpackage |
| Does the type express a stable concept or use case? | Redesign the contract around business needs |
| Can consumers use the type without knowing internal persistence/frameworks? | Replace the entity or framework type with a suitable DTO/value type |
| Do methods in the same API share the same responsibility? | Split capability groups if they serve different goals |
| Can the implementation be replaced without changing consumers? | Reduce implementation leakage from API signatures |
| Are dependencies restricted to the exact named interfaces needed? | Narrow `allowedDependencies` |

Not every module needs named interfaces. A small module may only have a few types in its base package. A larger module may expose several distinct API groups. What matters is that consumers see only the contracts they need and that API groups have clear meaning.

## 10. Practical Workflow

When designing an API for an application module:

1. List the consumers and the use cases they need to accomplish.
2. Identify the minimal behaviors and data needed to fulfill those use cases.
3. Design interfaces, DTOs, or value types that express the business contract.
4. Place the API in the base package or a named interface; keep implementations in subpackages.
5. Update consumers to depend only on the exposed API.
6. Use `allowedDependencies` to restrict which modules and named interfaces consumers may use.
7. Run `ApplicationModules.verify()` and necessary contract tests.
8. When changing an API, assess consumer impact and plan an appropriate migration.

A boundary is meaningful when the API is small enough that the owning module can evolve its implementation independently, yet complete enough for consumers to get their work done. Spring Modulith helps turn that boundary into a verifiable rule; the quality of the boundary still comes from choosing the right contracts and business ownership.
