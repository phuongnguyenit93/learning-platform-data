# Exposing a Type via a Named Interface

An application module often contains many Java types for internal implementation, while only a few types need to be used by other modules. Spring Modulith allows exposing a specific contract with `@NamedInterface`. In Java, this annotation can be placed directly on a type; as a result, you can expose a single interface or class without exposing every type in its package.

This is useful when you want other modules to depend on a stable contract while implementations, mappers, and supporting types remain internal. The example below uses the `catalog` module providing a `ProductLookup` type to the `orders` module.

## 1. Named Interfaces Define the Exposed API Surface

Under the default convention, the root package of an application module is its unnamed interface (default API). Subpackages are normally treated as internal. If you want to allow other modules to reference an additional package or set of types, you can declare a named interface.

`@NamedInterface` can be used in two ways:

| Declaration approach | Exposed scope |
|---|---|
| Placed on `package-info.java` | Types belonging to the annotated package become members of that named interface |
| Placed directly on a type | The annotated type becomes a member of the named interface; other types in the package are not automatically exposed this way |

A named interface can consist of multiple types annotated with the same name. When only a single contract needs to be exposed, placing the annotation directly on the type keeps the API scope clearer and smaller.

Starting with Spring Modulith 2.0, `@NamedInterface` has a `propagate` attribute, which defaults to `true`. When enabled, types appearing in parameters or return types of public methods within the same package space can also be included in the named interface. If you need to keep the boundary strictly on the annotated type, you can set `propagate = false`; check whether this attribute is available in your project's Spring Modulith version before using it.

## 2. Package Layout for the Example

The e-commerce application has the following simplified structure:

```text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── ProductManagement.java
│   ├── api
│   │   ├── ProductLookup.java       // @NamedInterface("product-lookup")
│   │   └── ProductLookupMapper.java // internal
│   └── internal
│       └── ProductLookupImpl.java
└── orders
    ├── package-info.java           // allowedDependencies
    └── OrderApplicationService.java
```

In this example:

- `catalog` is the module providing product information.
- `catalog.api.ProductLookup` is the only contract exposed via the `product-lookup` named interface.
- `ProductLookupMapper` and `ProductLookupImpl` are internal details.
- `orders` only needs to look up product information through `ProductLookup`.

Placing the exposed type in the `api` subpackage separates the contract from both the root package and the implementation packages. The `api` package does not need a `package-info.java` if you annotate the specific type you want to expose directly.

## 3. Annotating the Type to Expose Directly

Create the interface in `catalog.api` and place `@NamedInterface` on the interface itself:

```java
package com.acme.shop.catalog.api;

import java.util.Optional;

import org.springframework.modulith.NamedInterface;

@NamedInterface("product-lookup")
public interface ProductLookup {

    Optional<String> findDisplayName(String sku);
}
```

`product-lookup` is the logical name of the named interface. This name is used in the dependency configuration of the consuming module. It does not have to match the `api` package name or the `ProductLookup` type name.

The implementation resides in the internal package and does not need to be exposed:

```java
package com.acme.shop.catalog.internal;

import java.util.Optional;

import com.acme.shop.catalog.api.ProductLookup;
import org.springframework.stereotype.Component;

@Component
class ProductLookupImpl implements ProductLookup {

    @Override
    public Optional<String> findDisplayName(String sku) {
        // Look up the product via the internal repository and return its display name.
        return Optional.empty();
    }
}
```

`ProductLookupImpl` can be package-private because Spring component scan and dependency injection can manage the implementation within the same application. The `orders` module only needs to know the public interface. The example returns `Optional<String>` so the contract does not inadvertently pull an internal DTO into the API.

If the contract needs to return a DTO, that DTO must also be an appropriately exposed type. You can annotate multiple types with the same `@NamedInterface("product-lookup")` name to group them into one named interface, or place them in a package annotated at the package level.

With Spring Modulith 2.0 or later, you can disable automatic expansion of the named interface to related types by writing explicitly:

```java
@NamedInterface(value = "product-lookup", propagate = false)
public interface ProductLookup {
    // Only this type is assigned to the named interface by this annotation.
}
```

If you keep `propagate = true`, review the public signatures of the contract to see which related DTOs or types are included in the named interface along with it.

## 4. Restricting the Consuming Module to the Named Interface

To allow the `orders` module to depend only on the `product-lookup` named interface of `catalog`, declare `allowedDependencies` on the root package of `orders`:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog :: product-lookup"
)
package com.acme.shop.orders;
```

The `::` operator joins the module name with the named interface name. With this configuration, `orders` is allowed to reference types belonging to the `product-lookup` named interface of `catalog`. Types in internal packages such as `catalog.internal` or other types in `catalog.api` that are not part of the named interface are not permitted to be accessed.

The consuming module uses the contract like a normal dependency:

```java
package com.acme.shop.orders;

import java.util.Optional;

import com.acme.shop.catalog.api.ProductLookup;
import org.springframework.stereotype.Service;

@Service
class OrderApplicationService {

    private final ProductLookup productLookup;

    OrderApplicationService(ProductLookup productLookup) {
        this.productLookup = productLookup;
    }

    Optional<String> productName(String sku) {
        return productLookup.findDisplayName(sku);
    }
}
```

The `orders` module knows the `ProductLookup` contract and how to call it. It does not need to know how `ProductLookupImpl` is created, which repository is used, or whether data is fetched from a cache or a database.

## 5. Verifying Boundaries with ApplicationModules

Include architectural verification in tests to protect the named interface from accidental changes:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesNamedInterfaceDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When `orders` uses `ProductLookup`, the relationship matches `allowedDependencies` and the check succeeds. If a type in `orders` starts referencing `catalog.internal.ProductLookupImpl` or another type outside the permitted named interface, `verify()` reports an architectural violation.

To see the rule in action, you can temporarily replace the import in `OrderApplicationService` with an internal implementation type declared `public`. The code compiles, yet Spring Modulith verification still detects that the `orders` module is accessing an unexposed part. After testing, restore the dependency to `ProductLookup`.

`verify()` checks structure and access permissions between modules. It does not replace integration tests that verify Spring creates the `ProductLookup` bean properly, nor does it verify that product lookups return accurate business data.

## 6. When to Use Type-Level vs. Package-Level NamedInterface?

| Need | Appropriate declaration |
|---|---|
| Expose only a single interface or class | Place `@NamedInterface("...")` directly on the type |
| Expose a group of types sharing a role | Place the same `@NamedInterface("...")` name on each type |
| Expose the entire API in a package | Place `@NamedInterface("...")` in `package-info.java` |
| Allow another module to depend on one specific named interface | Use `allowedDependencies = "module :: interface"` |
| Allow another module to depend on all declared named interfaces | Use `allowedDependencies = "module :: *"` |
| Allow both the root package and all named interfaces of a module | Use `allowedDependencies = "module :: **"` |

When annotating a package via `package-info.java`, every exposed type in that package becomes a member of the named interface. This works well when the package is designed as a contract containing multiple related types. If the package also contains mappers, helpers, or implementations that other modules should not use, consider annotating only the specific types to expose or splitting out a separate contract package.

If `allowedDependencies` is not explicitly declared on the consuming module, Spring Modulith applies the default rule permitting dependencies on the root package and exposed named interfaces of the target module. When you need strict control over which module may use which contract, declare `allowedDependencies` to make the intent explicit.

## 7. Common Mistakes

- **Annotating an entire package when only one type is needed:** all types in the package get exposed, making the API surface wider than intended.
- **Placing the annotation in the wrong package:** the named interface must belong to a package inside the exact application module providing the API.
- **Confusing the package name with the named interface name:** the name used in `allowedDependencies` must match the name declared in `@NamedInterface`.
- **Declaring a named interface while forgetting to restrict dependencies:** if the consuming module must adhere to a specific contract, declare `allowedDependencies` accordingly.
- **Putting implementations into the API:** consuming modules should depend on a stable abstraction, not on an implementation class or internal repository.
- **Assuming `public` types are automatically module APIs:** Java accessibility and access permissions between application modules are two separate layers; `verify()` checks module rules.
- **Assuming `verify()` proves beans work at runtime:** integration tests are needed to confirm context setup, wiring, and actual behavior.

## 8. Checklist for Exposing a Type

- [ ] The type to expose has been confirmed as a stable contract, not an implementation.
- [ ] `@NamedInterface("...")` is placed directly on the intended type.
- [ ] The named interface name is documented for consistent use in dependency declarations.
- [ ] Types appearing in the contract's public signatures also belong to the permitted API.
- [ ] The consuming module declares `allowedDependencies = "module :: interface"` when dependency restriction is needed.
- [ ] The consuming module imports only exposed types and does not reference internal implementations.
- [ ] `ApplicationModules.of(...).verify()` is run in architecture tests.
- [ ] Integration tests confirm the implementation bean is configured and works as expected when needed.

Exposing a type via a named interface lets the providing module precisely control the contract other modules are permitted to use. When combining type-level `@NamedInterface` with `allowedDependencies`, API boundaries are expressed directly in code and can be verified automatically.

## References

- [Spring Modulith – Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [NamedInterface annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [ApplicationModule annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
