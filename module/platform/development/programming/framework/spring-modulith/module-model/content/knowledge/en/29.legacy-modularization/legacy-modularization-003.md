# Splitting Technical Layers into Capability Modules

A legacy Spring Boot application is often organized by technical layers: all controllers live in `controller`, all services live in `service`, repositories live in `repository`, and entities live in `model`. This arrangement shows what technical role a class plays, but it does not reveal which classes jointly serve a single business capability. When changing a capability like ordering, a developer must trace through multiple technical packages and may inadvertently affect another capability.

With a modular monolith, you can shift from horizontal technical slicing to vertical slicing by business capability. Each capability becomes an application module containing the components needed to fulfill its responsibilities: incoming adapters, application services, domain models, and persistence adapters. Modules communicate through exposed APIs or application events, while implementation details stay inside the owning module.

## 1. Identifying the problems with technical-layer packages

Suppose an e-commerce application has this structure:

```text
com.acme.shop
├── ShopApplication.java
├── controller
│   ├── OrderController.java
│   ├── ProductController.java
│   └── CustomerController.java
├── service
│   ├── OrderService.java
│   ├── ProductService.java
│   └── CustomerService.java
├── repository
│   ├── OrderRepository.java
│   ├── ProductRepository.java
│   └── CustomerRepository.java
└── model
    ├── Order.java
    ├── Product.java
    └── Customer.java
```

This is a technical-layer organization. Classes belonging to the same capability are scattered across multiple packages. A single change to the ordering workflow may require editing a controller, service, repository, and model in four separate locations.

Common issues that emerge as the codebase grows:

- **Unclear ownership:** `Product` is used across multiple services, making it unclear which module owns changes to the product model.
- **Cross-dependencies creep in easily:** a service can call another capability's repository because all repositories sit in a shared package and are convenient to import.
- **Hard to constrain the API:** the `service` or `repository` package often mixes shared classes with purely internal classes.
- **Wide blast radius:** developers must understand multiple technical layers before completing a small business change.
- **Hard to verify boundaries:** the package tree does not directly show that `orders`, `catalog`, and `customers` are independent architectural units.

The problem is not having controllers, services, or repositories. Those components are still necessary. The problem is grouping them by technical kind rather than by the capability they jointly serve.

## 2. Slicing by business capability

A capability is a business responsibility with a relatively clear purpose and associated data. In the e-commerce example, the capabilities might be order management, product catalog, customers, and inventory.

After reorganization, the structure might look like:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   ├── domain
│   │   ├── Order.java
│   │   └── OrderLine.java
│   ├── web
│   │   └── OrderController.java
│   └── persistence
│       └── OrderRepository.java
├── catalog
│   ├── api
│   │   ├── package-info.java
│   │   ├── ProductCatalog.java
│   │   └── ProductDetails.java
│   ├── domain
│   │   └── Product.java
│   ├── web
│   │   └── ProductController.java
│   └── persistence
│       └── ProductRepository.java
├── customers
│   ├── CustomerManagement.java
│   ├── domain
│   │   └── Customer.java
│   └── persistence
│       └── CustomerRepository.java
└── inventory
    ├── InventoryManagement.java
    ├── domain
    └── persistence
```

Under the default detection strategy, Spring Modulith recognizes direct subpackages of the package containing `ShopApplication` as application modules. In the structure above, `orders`, `catalog`, `customers`, and `inventory` are the modules. The `web`, `domain`, and `persistence` packages are subpackages inside each module and do not automatically become independent modules.

Each module contains a vertical slice across technical layers. For instance, `orders` owns the controller receiving order requests, the application service orchestrating use cases, the domain model enforcing order rules, and the repository storing order data.

## 3. Mapping classes from legacy layers to capabilities

Before moving files, identify which capability each class serves. Do not rename packages merely by intuition.

| Legacy technical layer | Example class | Target capability |
|---|---|---|
| `controller` | `OrderController` | `orders.web` |
| `service` | `OrderService` | `orders` or `orders.application` |
| `repository` | `OrderRepository` | `orders.persistence` |
| `model` | `Order`, `OrderLine` | `orders.domain` |
| `controller` | `ProductController` | `catalog.web` |
| `service` | `ProductService` | `catalog` or `catalog.application` |
| `repository` | `ProductRepository` | `catalog.persistence` |
| `model` | `Product` | `catalog.domain` |

Shared classes require closer scrutiny. For example, `Money` might be a value object used by multiple capabilities, whereas `Customer` should not be placed into a `shared` package just because multiple modules need to read customer information. Identify the module that owns the data and provide an appropriate access contract.

When a legacy service handles multiple capabilities, split it by use case and business invariants. A `ShopService` that places orders, updates products, and calculates shipping fees is usually a sign of multiple responsibilities that need separation. Split classes by capability first, then decide the internal technical packages inside each module.

## 4. Defining capability boundaries before moving code

You can use the following questions to decide whether a group of classes belongs in the same module:

1. **Business goal:** which single business outcome do these classes jointly support?
2. **Data ownership:** which capability decides how this data is created, modified, and protected?
3. **Invariants:** which rules must always hold true when data changes, and which capability is responsible for enforcing them?
4. **Lifecycle:** are these objects typically created, updated, and completed within the same workflow?
5. **Domain language:** do these classes share the same terminology and concepts within a bounded context?
6. **Reason to change:** do these classes usually change together for the same business requirement?

Do not create a module simply because a group of classes shares a framework or technology. For example, `JpaRepository` is a persistence detail; it is not a business capability. Likewise, a `controllers` package is not a capability just because every endpoint resides there.

A capability does not have to contain every technical layer. A module that only provides a data-reading API may not need its own controller or repository. Keep the structure lean according to actual responsibilities, avoiding empty packages created solely to force every module into the same shape.

## 5. Migrating one capability slice at a time

You do not need to migrate the entire application in one go. Choose a capability with relatively clear boundaries, such as `catalog`, and move the related classes step by step.

### Step 1: Create the module's root package

Create `com.acme.shop.catalog` directly under the application's root package so Spring Modulith can detect it under the default strategy.

### Step 2: Move components belonging to the capability

Move `ProductController`, `ProductService`, `ProductRepository`, and `Product` into subpackages of `catalog`. Update package declarations and imports. Keep existing URLs, request/response contracts, and business behavior intact if the goal of this migration pass is code reorganization.

### Step 3: Create a module facade or API

If other modules need to look up products, expose a public contract such as `ProductCatalog`. This contract can live in the root package of `catalog` or in a dedicated named interface.

### Step 4: Migrate callers to the API

Find modules directly importing `ProductRepository`, `Product`, or `ProductService`. Switch them to call the appropriate public contract. If a caller only needs to check whether a product exists or retrieve its display name, do not let it access internal repositories and entities.

### Step 5: Verify and remove legacy paths

Run business tests, architecture tests, and check for remaining imports pointing to the legacy technical packages. Once no callers remain, delete transitional packages or facades that are no longer needed.

Repeat the process for `orders`, `customers`, `inventory`, and the remaining capabilities. Each small step isolates regressions and makes reviews easier.

## 6. Example module API instead of sharing a repository

Before modularization, `OrderService` might call `ProductRepository` directly:

```java
package com.acme.shop.service;

import java.util.Optional;

import com.acme.shop.model.Product;
import com.acme.shop.repository.ProductRepository;

class OrderService {

    private final ProductRepository products;

    OrderService(ProductRepository products) {
        this.products = products;
    }

    void placeOrder(String sku) {
        Product product = products.findBySku(sku).orElseThrow();
        // Continue creating the order.
    }
}
```

The caller knows how `catalog` persists products. Instead, the `catalog` module exposes a business contract:

```java
package com.acme.shop.catalog.api;

import java.util.Optional;

public interface ProductCatalog {

    Optional<ProductDetails> findBySku(String sku);
}
```

```java
package com.acme.shop.catalog.api;

public record ProductDetails(String sku, String displayName) {
}
```

The implementation lives inside the module:

```java
package com.acme.shop.catalog.internal;

import java.util.Optional;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.catalog.api.ProductDetails;
import com.acme.shop.catalog.domain.Product;
import com.acme.shop.catalog.persistence.ProductRepository;
import org.springframework.stereotype.Service;

@Service
class ProductCatalogImpl implements ProductCatalog {

    private final ProductRepository products;

    ProductCatalogImpl(ProductRepository products) {
        this.products = products;
    }

    @Override
    public Optional<ProductDetails> findBySku(String sku) {
        return products.findBySku(sku)
                .map(product -> new ProductDetails(
                        product.getSku(), product.getDisplayName()));
    }
}
```

The `orders` module depends only on `ProductCatalog` and the public DTO `ProductDetails`. It does not need to know about `ProductRepository`, the `Product` entity, or how the database is queried.

In this simplified example, `ProductDetails` needs to be defined in `catalog`'s API package and can be a Java record. The implementation and repository reside in internal packages; they must not be imported directly by other modules.

## 7. Using named interfaces and `allowedDependencies` to protect contracts

If you want to separate the API from the root package, place the contract in a named interface:

```java
// src/main/java/com/acme/shop/catalog/api/package-info.java
@org.springframework.modulith.NamedInterface("catalog-api")
package com.acme.shop.catalog.api;
```

Public types such as `ProductCatalog` and `ProductDetails` reside in `catalog.api`. The `orders` module declares that it is only allowed to depend on this contract:

```java
// src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog::catalog-api"
)
package com.acme.shop.orders;
```

Thus, `orders` is allowed to reference `catalog.api`, but cannot import `catalog.internal` or `catalog`'s persistence package. The name `catalog-api` must match the name in `@NamedInterface`; `catalog` is the default module identifier in this example.

If a module does not declare `allowedDependencies`, Spring Modulith still enforces API/internal access rules based on the module type. When an allowlist is declared, dependencies must match the listed modules or named interfaces. This makes explicit which modules are permitted to use which contracts.

## 8. Choosing synchronous communication or application events

After splitting by capability, modules still need to collaborate to complete business workflows. Choose the communication style according to the interaction's semantics:

| Need | Appropriate communication approach |
|---|---|
| A module needs an immediate answer to continue a use case | Call the public API/facade of the providing module |
| Another module needs to react after a business event occurs | Publisher emits an application event; listener handles it in the receiving module |
| A module needs to query or update another module's internal repository | Redesign the API or move data responsibility to the owning module |
| Multiple modules need a small, stable foundational value | Consider a shared module after clarifying ownership and scope |

For example, if `orders` needs to confirm a product exists and fetch its price at order placement time, it can call `ProductCatalog`. Once the order is recorded, `orders` publishes `OrderPlaced`; `inventory` listens to reserve stock. In the event case, the listener's static dependency points toward the module publishing the event contract, whereas the runtime event flow goes from publisher to listener.

Do not convert every synchronous call into an event just to reduce arrows in a graph. If a use case needs an immediate result, a synchronous API usually expresses intent more clearly. Events fit best when other modules react to a fact that has occurred and the publisher does not need to know the specific listeners.

## 9. Verifying modules after each migration step

After moving a capability, build the module model and run verification:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesCapabilityModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` helps detect:

- Dependency cycles between capability modules.
- Another module accessing a capability's internal package.
- Dependencies not included in declared `allowedDependencies`.

If verification fails, inspect `Violations` to identify the source module, target module, and types involved. A common post-migration error is a caller still importing the old repository or entity instead of using the new API. Fix the dependency at the caller and check whether the new contract provides enough data for the use case.

Alongside architecture tests, keep the necessary business tests and integration tests. Changing packages does not by itself prove behavior remains correct. You can use `@ApplicationModuleTest` to test a module in a scoped Spring context, especially when you want to verify that beans inside the capability are wired properly.

## 10. Handling shared classes and transitional dependencies

In a legacy codebase, some classes are used across multiple technical layers. Do not move all of them into `shared` just to make imports convenient.

| Class type | Recommended handling |
|---|---|
| Pure, stable value objects like `Money`, `EmailAddress` | Can live in a small shared kernel if multiple capabilities genuinely share the same semantics |
| An entity belonging to a capability like `Customer` | Keep ownership in the `customers` module; other modules use an API or event contract |
| Base controller/service containing shared technical logic | Consider a shared technical library, but do not let it orchestrate business logic across capabilities |
| A DTO serving a single use case | Keep near the module owning the use case; do not move to shared just because fields look similar |
| A repository accessing one capability's table | Keep inside the data-owning module; do not expose repositories as cross-module APIs |
| Generic utilities with no domain semantics | Share only if truly stable and creating no backward dependencies on capabilities |

During the transition, you can keep a compatibility facade in the old package so callers can migrate gradually. The facade should only delegate to the new module, with a clear scope and removal plan. Avoid maintaining two parallel business implementations, because data state and rules can diverge.

## 11. Common mistakes when moving from layers to capabilities

| Mistake | Consequence | Correction |
|---|---|---|
| Creating `controller`, `service`, `repository` modules | Remains horizontal technical slicing | Create capability modules such as `orders`, `catalog`, `inventory` |
| Moving packages while keeping all repositories public | Modules still depend on each other's persistence | Expose a facade or business API |
| Putting every shared class into `shared` | `shared` becomes a centralized hub causing tight coupling | Identify the owner and share only stable abstractions |
| Splitting modules one-to-one per entity | A single use case must orchestrate too many tiny modules | Group by capability, invariants, and data lifecycle |
| Putting all controllers in a separate module | Input adapters are separated from the use-case owning capability | Place controllers inside their respective modules, typically in a `web` package |
| Turning every call into an event | Business flows become hard to trace and lack synchronous results | Use APIs for immediate results; events for post-fact reactions |
| Using `OPEN` so all modules can import legacy code | Internal boundaries remain wide open | Deliberately expose contracts and keep modules `CLOSED` where appropriate |
| Moving all capabilities at once | Hard to isolate regressions and review changes | Migrate one vertical slice at a time, verifying after each step |
| Running only compilation after moving code | Fails to catch architectural dependency violations | Run architecture tests and relevant business tests |

## 12. Capability-by-capability migration workflow

A practical workflow can be carried out as follows:

1. **Map current code:** list controllers, services, repositories, entities, and callers for each capability.
2. **Identify business owners:** group classes by use case, invariants, data, and reason to change.
3. **Pick the first capability:** prioritize a group with relatively clear boundaries, few incoming dependencies, and existing tests.
4. **Create the module package:** create a direct subpackage under the application root package so Spring Modulith detects it.
5. **Move the vertical slice:** move related adapters, application logic, domain models, and persistence into the module.
6. **Expose required contracts:** use the root package or a named interface; do not expose repositories and implementations.
7. **Migrate callers:** replace imports of technical classes with API or event contracts.
8. **Check dependencies:** run `ApplicationModules.verify()` and review all violations.
9. **Check behavior:** run unit tests, integration tests, and appropriate module integration tests.
10. **Remove legacy layer packages:** delete transitional facades once no callers remain and update architecture documentation.
11. **Repeat:** proceed to the next capability, keeping the dependency graph acyclic.

You can use a simple tracking table during migration:

| Capability | Classes moved | API defined | Callers migrated | Verification |
|---|---|---|---|---|
| `catalog` | Controller, service, repository, domain | `ProductCatalog` | `orders` | PASS after resolving dependencies |
| `orders` | In progress | Incomplete | Legacy callers remain | Not run yet |
| `customers` | Not started | Not defined | Legacy callers remain | Not run yet |

The statuses in this table are illustrative examples; the project should track actual progress for each capability.

## 13. Checklist before completing a capability module

- [ ] Root package reflects a business capability with clear responsibilities.
- [ ] Related controllers, application services, domain models, and persistence reside in the owning module.
- [ ] The module has clear ownership over its data and business invariants.
- [ ] Subpackages such as `web`, `domain`, `persistence`, and `internal` are not misidentified as independent modules.
- [ ] Shared types are exposed via the API or a named interface.
- [ ] Consuming modules reference only permitted contracts.
- [ ] Internal repositories and entities are not directly imported from other modules.
- [ ] Synchronous communication and application events are chosen based on business needs.
- [ ] `ApplicationModules.of(...).verify()` passes.
- [ ] Relevant business tests and integration tests still confirm correct behavior.
- [ ] Legacy technical-layer packages have no remaining callers or have a clear removal plan.

Moving from technical layers to capability modules organizes code around business responsibilities. Each module owns a vertical slice, controls its own data and implementation, and exposes only the contracts needed by other modules. Migrating one capability at a time and verifying after each step allows a modular monolith to emerge gradually without changing the entire application in a single pass.

## References

- [Spring Modulith – Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith – Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith – Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
