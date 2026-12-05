# How Does a Module Without `allowedDependencies` Behave?

When a Spring Modulith module does not declare `allowedDependencies`, that module is not restricted to an explicit list of modules it is allowed to depend on. Code inside the module can reference public APIs exposed by other application modules. However, this does not open access to internal packages: module encapsulation rules still apply, and `ApplicationModules.verify()` still checks for dependency cycles.

The key distinction is between **not declaring an allowlist** and **declaring an empty allowlist**. These two cases behave completely differently.

After this lesson, you will be able to:

- Describe the default behavior when `allowedDependencies` is not declared.
- Distinguish the default behavior from `allowedDependencies = {}`.
- Identify which packages of another module can be referenced.
- Verify the behavior with `ApplicationModules.verify()`.

## 1. Default Behavior: No Allowlist Restriction on Dependent Modules

Spring Modulith can discover application modules from the package structure. For example, with the application class in package `com.acme.shop`, direct sub-packages like `com.acme.shop.catalog` and `com.acme.shop.checkout` can be detected as two modules.

If the `checkout` module does not declare `allowedDependencies`, Spring Modulith does not apply an allowlist to restrict target modules. `checkout` can depend on public APIs of `catalog`, `payment`, or other application modules without listing each name in `allowedDependencies`.

This can be represented by the following structure:

```text
com.acme.shop
├── ShopApplication.java
├── catalog
│   ├── ProductCatalog.java          # API in the root package
│   ├── spi
│   │   ├── package-info.java        # @NamedInterface("spi")
│   │   └── CatalogEvents.java
│   └── internal
│       └── ProductRepository.java   # Internal details
└── checkout
    └── CheckoutService.java
```

The `checkout` module can use `ProductCatalog` in `catalog`'s root package and types exposed via the named interface `catalog.spi`. It still cannot access `ProductRepository` in the `catalog.internal` package when `catalog` is a closed module.

```mermaid
flowchart TD
    checkout["checkout module"]
    subgraph catalog["catalog module · CLOSED"]
        api["Root package · API"]
        spi["Named interface spi"]
        internal["internal package"]
    end
    checkout -->|"Allowed: public API"| api
    checkout -->|"Allowed: named interface"| spi
    checkout -.->|"Blocked: internal"| internal
```

Therefore, omitting `allowedDependencies` means not restricting **target modules** with an allowlist. It does not mean every package and every class in other modules becomes a public API.

## 2. Two Ways of Not Declaring `allowedDependencies`

There are two common situations.

**No `package-info.java` declaring `@ApplicationModule`:** the module is recognized by Spring Modulith according to the configured module detection rules. Because there is no explicit dependency list, there is no allowlist restricting target modules.

**Having `@ApplicationModule`, but omitting the `allowedDependencies` attribute:** the behavior regarding the dependency list remains unrestricted. For example:

```java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.checkout;
```

In this case, the annotation declares metadata for the `checkout` module, but does not provide an allowlist. The `type` attribute is also unspecified, so the module keeps the default type `CLOSED`.

You can explicitly write the module type if you want to make the closed-module intent easier to read:

```java
@org.springframework.modulith.ApplicationModule(
        type = org.springframework.modulith.ApplicationModule.Type.CLOSED
)
package com.acme.shop.checkout;
```

Explicitly writing `type = CLOSED` does not create an allowlist and does not change the behavior of `allowedDependencies`. These two attributes control two different aspects: `type` governs access to the module's internal packages; `allowedDependencies` governs which modules are allowed as dependency targets.

## 3. Distinguishing from an Empty Allowlist

When you want to restrict a module so it cannot depend on any other application module, declare an empty array:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = {}
)
package com.acme.shop.checkout;
```

This is an explicit rule: `checkout` is not allowed to depend on other application modules, except for shared modules configured at the application level. In this example, assuming `catalog` is not a shared module, when `ApplicationModules.verify()` detects a reference from `checkout` to `catalog`'s API, a dependency violation will be reported.

The following table compares three common configurations:

| Configuration | Target module list | Access to internal packages of closed modules |
|---|---|---|
| No `@ApplicationModule` or `allowedDependencies` omitted | Not restricted by allowlist | Not allowed |
| `allowedDependencies = {}` | No other application modules allowed (except shared modules) | Not allowed |
| `allowedDependencies = "catalog"` | Allows `catalog` module (plus shared modules) | Not allowed |

The third example allows `checkout` to depend on the `catalog` module through the APIs that module exposes. If only one named interface is needed, you can declare it more precisely:

```java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog::spi"
)
package com.acme.shop.checkout;
```

With this declaration, the `checkout` module is allowed to depend on the `spi` named interface of `catalog`. Modules configured as shared modules at the application level are also allowed by Spring Modulith under the shared module mechanism.

Note: `allowedDependencies` is an array attribute of type `String[]`. You can use single-string syntax when there is only one element, or `{ ... }` when there are multiple elements. Omitting the attribute completely and passing an empty array are two different configurations. This allowlist controls dependencies on detected application modules; code outside any application module is not an entry in that list.

## 4. Rules That Still Apply Without an Allowlist

Omitting `allowedDependencies` only skips restricting target modules via an allowlist. Other core architectural rules are still verified.

**Depend only through public APIs.** For a default `CLOSED` module, the root package is treated as the module's API. Sub-packages to be exposed additionally must be marked with `@NamedInterface`. Internal packages must not be referenced by other modules.

**No cycles between modules.** Dependency relationships at the application module level must form a directed acyclic graph. For example, if `checkout` depends on `catalog`, then `catalog` must not simultaneously depend back on `checkout`.

**The `OPEN` module type is a separate choice.** A module marked `type = OPEN` allows other modules to access internal types according to open module rules. This is a decision about module encapsulation, not a consequence of omitting `allowedDependencies`.

The following diagram shows the independent layers of control:

```mermaid
flowchart TD
    ref["Reference from module A to module B"] --> cycle{"Creates module cycle?"}
    cycle -->|"Yes"| reject1["Violation: cycle"]
    cycle -->|"No"| allowlist{"Has explicit allowlist?"}
    allowlist -->|"Yes"| listed{"Module B or interface listed?"}
    listed -->|"No"| reject2["Violation: disallowed dependency"]
    listed -->|"Yes"| visibility{"Is type/package exposed?"}
    allowlist -->|"No"| visibility
    visibility -->|"No"| reject3["Violation: internal access"]
    visibility -->|"Yes"| pass["Valid dependency"]
```

## 5. Verification Example with `ApplicationModules.verify()`

Suppose `checkout` uses the public API of `catalog`:

```java
package com.acme.shop.catalog;

public record Product(String sku) {}

public interface ProductCatalog {

    Product findBySku(String sku);
}
```

```java
package com.acme.shop.checkout;

import com.acme.shop.catalog.ProductCatalog;
import org.springframework.stereotype.Service;

@Service
class CheckoutService {

    private final ProductCatalog productCatalog;

    CheckoutService(ProductCatalog productCatalog) {
        this.productCatalog = productCatalog;
    }

    void checkProduct(String sku) {
        productCatalog.findBySku(sku);
    }
}
```

If `checkout` does not declare `allowedDependencies`, the dependency on `ProductCatalog` is valid with respect to the allowlist. To verify the entire application structure, create a test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

When `checkout`'s metadata is changed to `allowedDependencies = {}`, the exact same dependency on `ProductCatalog` will violate the allowlist. If `CheckoutService` references a type in `catalog.internal`, that reference still violates the closed module boundary even without an allowlist.

`verify()` is an architectural verification step executed when running tests. The Java compiler can still compile certain references to language-public packages even though they violate module conventions; therefore, Spring Modulith verification should be included in the project's automated test suite to catch violations early.

## 6. When Should You Declare `allowedDependencies`?

In the early stages of a project or when migrating a legacy application to a modular monolith, leaving out the allowlist can help the team discover and model existing modules first. Modules still need to keep clear APIs and avoid accessing each other's internal packages.

Once business boundaries stabilize, declaring `allowedDependencies` helps document architectural intent directly in the module owning the dependency. That way, any new dependency outside the list is caught during verification instead of silently becoming part of the application structure.

You can adopt it step by step:

1. Identify existing modules and API packages.
2. Move shared contracts into the root package or named interfaces.
3. Run `ApplicationModules.verify()` to find current dependencies and violations.
4. Select the modules that truly need to communicate and declare the corresponding allowlist.
5. Keep the architecture test in CI to catch changes that deviate from the rules.

Do not add an overly broad allowlist just to make the test pass. Every entry in the list represents an accepted dependency relationship and should have a clear business reason.

## 7. Takeaways

When `allowedDependencies` is not declared, Spring Modulith does not restrict target modules with an allowlist; the module can depend on the public APIs of other modules. Internal packages of `CLOSED` modules remain protected and dependency cycles are still rejected. `allowedDependencies = {}` means the opposite: explicitly declaring that the module is not allowed to depend on any other application module, except configured shared modules. Use `ApplicationModules.verify()` to turn these rules into automatically runnable architecture checks.

## References

- [Spring Modulith Fundamentals – Explicit Application Module Dependencies and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [ApplicationModule API – `allowedDependencies` attribute](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
