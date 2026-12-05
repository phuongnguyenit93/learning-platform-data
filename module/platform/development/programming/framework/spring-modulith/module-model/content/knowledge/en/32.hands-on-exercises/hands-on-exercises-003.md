# Setting Up an API Package and an Internal Package

In this hands-on exercise, you will organize a `catalog` application module into two distinct regions: an API package that other modules are allowed to use, and an internal package that only serves internal implementation inside `catalog`. Then, the `orders` module will call the public API, while an architecture test verifies that it cannot reference internal repositories or implementation types.

The goal is not merely sorting classes into two folders. You will use `@NamedInterface` to expose a subpackage, `allowedDependencies` to restrict consuming modules to the exact contract, and `ApplicationModules.verify()` to turn that boundary into an automatically verifiable rule.

## 1. Expected Outcomes

Upon completion, the structure must satisfy these conditions:

- `catalog.api` is a named interface named `catalog-api`.
- `catalog.internal` and its subpackages remain internal implementation details.
- `orders` is only allowed to depend on `catalog :: catalog-api`.
- `orders` calls `ProductCatalog`, not `ProductStore` or `ProductRecord`.
- `ApplicationModules.verify()` passes when code uses only the public API.
- When intentionally importing a type from `catalog.internal`, the architecture test detects a violation.

Suggested duration: 45–60 minutes. This exercise uses Java and Spring Modulith's default package structure.

## 2. Preparing the Project Structure

Assume a Spring Boot application with root package `com.acme.shop` and startup class `ShopApplication`. Under the default detection strategy, `catalog` and `orders` are two application modules because they are direct subpackages of the root package.

Create the following structure:

```text
src/main/java/com/acme/shop
├── ShopApplication.java
├── catalog
│   ├── package-info.java
│   ├── api
│   │   ├── package-info.java
│   │   ├── ProductCatalog.java
│   │   └── ProductView.java
│   └── internal
│       ├── ProductCatalogService.java
│       └── persistence
│           ├── ProductStore.java
│           ├── ProductRecord.java
│           └── InMemoryProductStore.java
└── orders
    ├── package-info.java
    └── OrderApplicationService.java

src/test/java/com/acme/shop
└── ModuleStructureTests.java
```

If the project already has other packages, keep them in their respective owning modules. In this exercise, focus on `catalog` and `orders` to make dependency relationships easy to observe.

Ensure the project has `spring-modulith-core` on the compile classpath and JUnit 5 in test scope. If you want to extend the exercise to `@ApplicationModuleTest`, add `spring-modulith-starter-test` in test scope. If the project already uses the Spring Modulith BOM, do not declare individual versions for each artifact.

## 3. Creating the API Package for catalog

The API package contains types that other modules are permitted to reference. Create `catalog/api/package-info.java`:

```java
@org.springframework.modulith.NamedInterface("catalog-api")
package com.acme.shop.catalog.api;
```

`@NamedInterface("catalog-api")` places the types in the `catalog.api` package into a named interface named `catalog-api`. This name will be used in the consuming module's `allowedDependencies`. It does not have to match the `api` package name.

Create the `ProductCatalog.java` contract:

```java
package com.acme.shop.catalog.api;

import java.util.Optional;

public interface ProductCatalog {

    Optional<ProductView> findBySku(String sku);
}
```

Create the public DTO `ProductView.java`:

```java
package com.acme.shop.catalog.api;

import java.math.BigDecimal;

public record ProductView(
        String sku,
        String displayName,
        BigDecimal price) {
}
```

`ProductCatalog` expresses the business capability provided by `catalog`. `ProductView` is the data returned through the contract. Both types reside in the same named interface, so consuming modules can use both the interface and the data types appearing in its signature.

Keep the API package small and stable. Do not place repositories, persistence entities, internal mappers, or implementations into this package simply because they have the `public` modifier.

## 4. Marking the Root Package and Internal Package

The `catalog` module defaults to type `CLOSED`. You can state this intent explicitly in `catalog/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.acme.shop.catalog;
```

`CLOSED` means other modules may only access the module's API: its root package and exposed named interfaces. Subpackages not marked as named interfaces are internal. In this example, `catalog.internal` has no `@NamedInterface`, so types inside it cannot be used by other modules.

You do not need to create a `package-info.java` for `catalog.internal` to declare it internal. By default, unexposed subpackages are already internal. The important thing is not marking that package with `@NamedInterface`.

Create an internal storage abstraction in `catalog/internal/persistence/ProductStore.java`:

```java
package com.acme.shop.catalog.internal.persistence;

import java.util.Optional;

public interface ProductStore {

    Optional<ProductRecord> findBySku(String sku);
}
```

Create the internal record `ProductRecord.java`:

```java
package com.acme.shop.catalog.internal.persistence;

import java.math.BigDecimal;

public record ProductRecord(
        String sku,
        String name,
        BigDecimal price) {
}
```

These two types have the `public` modifier because they are used across subpackages within the same module. The `public` modifier only governs Java-level visibility; it does not turn the `catalog.internal.persistence` package into an application module API.

Create a simple implementation `InMemoryProductStore.java`:

```java
package com.acme.shop.catalog.internal.persistence;

import java.math.BigDecimal;
import java.util.Map;
import java.util.Optional;

import org.springframework.stereotype.Repository;

@Repository
class InMemoryProductStore implements ProductStore {

    private final Map<String, ProductRecord> products = Map.of(
            "BK-001", new ProductRecord(
                    "BK-001", "Spring Modulith Handbook", new BigDecimal("29.90")),
            "BK-002", new ProductRecord(
                    "BK-002", "Modular Design Notes", new BigDecimal("19.50")));

    @Override
    public Optional<ProductRecord> findBySku(String sku) {
        return Optional.ofNullable(products.get(sku));
    }
}
```

This implementation is just a simple test fixture to keep the focus on package boundaries. In a real application, the module can swap it for a JPA repository, a JDBC adapter, or another data source without changing the `ProductCatalog` contract.

## 5. Wiring the Internal Implementation to the API

Create `catalog/internal/ProductCatalogService.java`:

```java
package com.acme.shop.catalog.internal;

import java.util.Optional;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.catalog.api.ProductView;
import com.acme.shop.catalog.internal.persistence.ProductRecord;
import com.acme.shop.catalog.internal.persistence.ProductStore;
import org.springframework.stereotype.Service;

@Service
class ProductCatalogService implements ProductCatalog {

    private final ProductStore products;

    ProductCatalogService(ProductStore products) {
        this.products = products;
    }

    @Override
    public Optional<ProductView> findBySku(String sku) {
        return products.findBySku(sku)
                .map(this::toView);
    }

    private ProductView toView(ProductRecord product) {
        return new ProductView(
                product.sku(),
                product.name(),
                product.price());
    }
}
```

`ProductCatalogService` is the internal implementation of the API. It can use `ProductStore` and `ProductRecord` because those types belong to the same `catalog` module. Other modules only see `ProductCatalog` and `ProductView` through the named interface.

Spring component scanning can still discover `@Service` and `@Repository` in subpackages of the root application. A package being internal in Spring Modulith does not mean Spring cannot instantiate beans from that package. Keep two concepts separate:

- Spring Modulith determines whether other modules are allowed to depend on a type.
- The Spring container determines which beans are discovered and managed in the application context.

## 6. Restricting orders to the Named Interface

The `orders` module needs to look up products, but may only use `catalog-api`. Create `orders/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog :: catalog-api"
)
package com.acme.shop.orders;
```

The selector consists of the module identifier `catalog`, the separator `::`, and the named interface name `catalog-api`. Because an allowlist is declared, the `orders` module may only depend on that named interface in `catalog` and other dependencies permitted by Spring Modulith under general rules, such as configured shared modules.

Create `orders/OrderApplicationService.java`:

```java
package com.acme.shop.orders;

import java.util.Optional;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.catalog.api.ProductView;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final ProductCatalog products;

    public OrderApplicationService(ProductCatalog products) {
        this.products = products;
    }

    public Optional<ProductView> findProduct(String sku) {
        return products.findBySku(sku);
    }
}
```

`orders` does not know how `ProductCatalogService` is implemented, whether data is stored via JPA or in memory, or what fields `ProductRecord` has. It depends solely on the public contract that the `catalog` capability commits to providing.

## 7. Running Architecture Verification

Create `src/test/java/com/acme/shop/ModuleStructureTests.java`:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void verifiesApiAndInternalPackages() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When the code references only `catalog.api`, verification should succeed. Spring Modulith checks the core rules:

- There are no dependency cycles between application modules.
- Other modules reference only the exposed API of `catalog`.
- Dependencies of `orders` comply with `allowedDependencies`.

If the test fails, read all `Violations`. Inspect the source module, target module, source type, and target type before editing code. Do not open a module to `OPEN` just to make the test pass, as doing so grants broad access to internal packages.

## 8. Intentionally Creating a Violating Dependency

After verifying the valid case, intentionally make a change to observe the protected boundary in action.

In `OrderApplicationService`, add an import and a constructor dependency referencing the internal repository. For example, the temporarily modified class:

```java
package com.acme.shop.orders;

import java.util.Optional;

import com.acme.shop.catalog.api.ProductCatalog;
import com.acme.shop.catalog.api.ProductView;
import com.acme.shop.catalog.internal.persistence.ProductStore;
import org.springframework.stereotype.Service;

@Service
public class OrderApplicationService {

    private final ProductCatalog products;
    private final ProductStore internalStore;

    public OrderApplicationService(
            ProductCatalog products,
            ProductStore internalStore) {
        this.products = products;
        this.internalStore = internalStore;
    }

    public Optional<ProductView> findProduct(String sku) {
        return products.findBySku(sku);
    }
}
```

Because the interface is declared `public`, the code compiles and Spring can inject the bean if the implementation is registered. However, Spring Modulith detects that `orders` is accessing the internal package `catalog.internal.persistence`, and that this dependency is also not in the `catalog :: catalog-api` allowlist.

The expected result is that `ApplicationModules.verify()` throws `Violations`, with a message pointing out the non-exposed type or disallowed dependency. The exact wording depends on the version and any concurrent violations detected.

After observing the output, remove the violating import and field. Re-run the architecture test to confirm the valid state is restored.

Key takeaway: the Java compiler checks class and member visibility; Spring Modulith checks visibility at the application module level. A type can be `public` in Java while still remaining internal to a module.

## 9. Distinguishing API Packages from Internal Packages

| Characteristic | `catalog.api` | `catalog.internal` |
|---|---|---|
| Has `@NamedInterface` | Yes, named `catalog-api` | No |
| Other modules allowed to reference | Yes, if the dependency is permitted | No |
| Contains business contracts | Yes | Should not |
| Contains repositories and persistence details | No | Yes |
| Free to change implementation | Constrained by the public contract | Can change internally without breaking module behavior |
| Managed as Spring beans | Possible | Possible |

You do not need to put every `public` class in the API package. An implementation can be package-private if collaborating classes sit in the same Java package; types needed across different packages within the same module may require the `public` modifier. Even then, internal packages remain protected from other modules by Spring Modulith.

## 10. Extending the Exercise

After finishing the main part, try the following modifications:

1. **Create a second named interface:** add `catalog.spi` with `@NamedInterface("catalog-spi")`, then place a separate integration contract in it.
2. **Narrow the allowlist:** keep `orders` restricted to `catalog :: catalog-api`; try importing a type from `catalog.spi` and observe verification failing.
3. **Try wildcards:** change the allowlist to `catalog :: *` to permit all named interfaces of `catalog`, then compare with `catalog :: **`, which also includes the base package API.
4. **Move the implementation:** move `ProductCatalogService` to another package inside `catalog`, keep `ProductCatalog` unchanged, and confirm the `orders` module needs no changes.
5. **Swap persistence:** replace `InMemoryProductStore` with another adapter without changing the public API. Verify that callers still depend only on `ProductCatalog`.

Before each change, predict the expected result and then re-run the architecture test. Record which changes affect module dependencies and which only affect internal implementation.

## 11. Common Troubleshooting Table

| Symptom | Cause | Resolution |
|---|---|---|
| `orders` cannot import `ProductCatalog` | API package not marked as a named interface or wrong package name | Check `catalog/api/package-info.java` and package declaration |
| `verify()` reports disallowed dependency | `allowedDependencies` missing or wrong module/interface name | Use exact `catalog :: catalog-api` |
| `verify()` reports non-exposed type access | Caller imports a type from `catalog.internal` | Switch caller to the API or add an intentional named interface |
| Internal import compiles but architecture test fails | Java `public` does not equal module API | Keep the internal package and fix the caller's dependency |
| Spring fails to create `ProductCatalogService` | Component scan or bean configuration does not cover the package | Check the Spring Boot root package and component scan; do not turn internal into API to fix bean scanning |
| Named interface exposes too many types | API package also contains helpers or implementations | Move implementation details into an internal package |
| Renaming a named interface breaks tests | Selector in `allowedDependencies` still uses the old name | Update consuming module metadata and re-test |

## 12. Completion Criteria

- [ ] `catalog.api` is annotated with `@NamedInterface("catalog-api")`.
- [ ] `ProductCatalog` and `ProductView` reside in the API package.
- [ ] `ProductStore`, `ProductRecord`, and the implementation reside in the internal package.
- [ ] `orders` declares `allowedDependencies = "catalog :: catalog-api"`.
- [ ] `OrderApplicationService` only imports types from `catalog.api`.
- [ ] The architecture test passes when dependencies are valid.
- [ ] Tried importing `ProductStore` from `orders` and observed `Violations`.
- [ ] Removed the violating dependency and verified that verification passes again.
- [ ] Can explain the difference between Java visibility and module visibility.

## References

- [Spring Modulith – Fundamentals: Named Interfaces and Explicit Dependencies](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [NamedInterface annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [ApplicationModule annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
