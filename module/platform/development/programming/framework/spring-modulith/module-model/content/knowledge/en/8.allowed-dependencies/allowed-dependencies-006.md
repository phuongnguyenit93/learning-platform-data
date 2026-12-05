# Is Allowed Dependency an Allowlist or Documentation?

In Spring Modulith, `allowedDependencies` is a **verifiable allowlist**, not merely a documentation note. When a module declares this list, `ApplicationModules.verify()` inspects the module's actual dependencies and reports an error if code references a module or named interface that has not been permitted.

This declaration describes the outgoing dependency direction from the configured module. For example, `inventory` declaring permission to depend on `catalog` means code inside `inventory` can use `catalog`'s exposed API. It does not mean `catalog` is allowed to depend back on `inventory`. This allowlist controls dependencies on application modules recognized by Spring Modulith; external libraries or code outside any application module are not module names to be listed here.

This lesson belongs to the **Allowed dependencies** chapter of the Spring Modulith model. After completing it, you will be able to distinguish the responsibility of `allowedDependencies` from `@NamedInterface`, configure allowlists for Java or Kotlin modules, understand default values, and verify the rules using `ApplicationModules.verify()`.

## 1. What Does `allowedDependencies` Control?

Spring Modulith discovers application modules from the package structure. A module has a root package and may have sub-packages. By default, the root package is the API package; sub-packages are typically considered internal unless they are explicitly exposed using a named interface or the module is configured in open mode.

There are two distinct architectural questions:

1. **Which packages does the target module expose?** The target module answers with `@NamedInterface` (or the default root API package).
2. **Which modules/packages is the source module allowed to depend on?** The source module answers with `@ApplicationModule(allowedDependencies = ...)`.

For example, `pricing` exposes the `pricing.spi` package using `@NamedInterface("spi")`. The `checkout` module only needs to use the contract in `pricing.spi` and does not need to access `pricing`'s internal types.

| Mechanism | Where is it declared? | Role |
|---|---|---|
| `@NamedInterface("spi")` | Package exposed by the target module | Marks the package as a named interface that other modules can reference. |
| `@ApplicationModule(allowedDependencies = ...)` | Root package of the source module | Restricts which modules or named interfaces the source module is allowed to depend on. |
| `ApplicationModules.verify()` | Architecture test | Analyzes code and checks whether dependencies comply with the declarations. |

`allowedDependencies` does not turn an internal package into an API. This list only specifies where the source module is allowed to reach; the target module still must expose the needed package according to Spring Modulith rules.

## 2. Declaring an Allowlist

Suppose the application has the following modules:

```text
com.acme.shop
├── ShopApplication.java
├── checkout
│   ├── CheckoutService.java
│   └── package-info.java
├── catalog
│   ├── ProductCatalog.java
│   └── internal
│       └── JdbcProductRepository.java
└── pricing
    ├── PricingService.java
    ├── spi
    │   └── PricingPolicy.java
    └── internal
        └── DefaultPricingEngine.java
```

The `checkout` module needs to call `catalog`'s root API and the `PricingPolicy` contract in the `pricing.spi` named interface. It does not need to call `PricingService` or `DefaultPricingEngine` directly.

### With Java

Place the annotation on `package-info.java` of `checkout`'s root package:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "catalog",
        "pricing :: spi"
    }
)
package com.acme.shop.checkout;
```

This declaration allows code in `checkout` to depend on `catalog`'s root API package and `pricing`'s `spi` named interface. Other application modules not in the list must not be directly referenced by `checkout`, except for separately configured shared modules.

### With Kotlin

Kotlin does not have `package-info.java`, so metadata can be placed on a class in the module's root package:

```kotlin
package com.acme.shop.checkout

import org.springframework.modulith.ApplicationModule
import org.springframework.modulith.PackageInfo

@PackageInfo
@ApplicationModule(
    allowedDependencies = [
        "catalog",
        "pricing :: spi"
    ]
)
class ModuleMetadata
```

The `ModuleMetadata` class must reside in the root package `com.acme.shop.checkout`. `@PackageInfo` tells Spring Modulith that this class represents package metadata; `@ApplicationModule` declares the allowlist.

## 3. How to Read Each Entry in the List

Each element of `allowedDependencies` can specify a module name or a specific named interface of that module.

| Value | Allowed Scope |
|---|---|
| `"catalog"` | The root API package of the `catalog` module. |
| `"pricing :: spi"` | The named interface named `spi` of the `pricing` module. |
| `"pricing :: *"` | All declared named interfaces of `pricing`, excluding the root API package. |
| `"pricing :: **"` | The root API package and all declared named interfaces of `pricing`. |

The `::` separator divides the module name and the named interface name. The module name in the example is the logical module name recognized by Spring Modulith, not a class name or Spring bean name.

For example, if `checkout` declares:

```java
@org.springframework.modulith.ApplicationModule(allowedDependencies = "pricing :: spi")
package com.acme.shop.checkout;
```

then `checkout` is allowed to use types in `pricing.spi`. It is not allowed to reference `PricingService` in `pricing`'s root package just because that package belongs to the same module. If both the root API package and all named interfaces of `pricing` are needed, use `pricing :: **`.

`*` and `**` have different meanings. `*` covers only named interfaces; `**` covers both the root package and named interfaces. Choosing the right scope ensures the list accurately reflects the contracts the source module needs to use.

## 4. Default Value: Omitting the Attribute Differs from an Empty List

This is a common point of confusion when reading `@ApplicationModule`:

| Declaration | Meaning |
|---|---|
| `allowedDependencies` omitted | No allowlist restriction is applied from this attribute; the module is not restricted by this configuration. |
| `allowedDependencies = {}` in Java | Does not allow dependencies on any other application module. |
| `allowedDependencies = []` in Kotlin | Equivalent to an empty list: does not allow dependencies on any other application module. |
| `allowedDependencies = {"catalog"}` | Only allows dependencies on `catalog`'s root API package in the declared list. |

Therefore, do not add `allowedDependencies` with an empty array if the goal is to preserve default behavior. An empty list is a strict rule: the module must not have dependencies on other modules.

When an allowlist is declared, shared modules configured via `Modulith`/`Modulithic` are also allowed by Spring Modulith. Keep this in mind when interpreting verification results in projects that declare shared modules.

## 5. How Is This Allowlist Enforced?

The annotation stores the rule in the module's metadata. Violation detection happens when the application is analyzed and architecture rules are executed, typically in a test. Java example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

With Kotlin:

```kotlin
import org.junit.jupiter.api.Test
import org.springframework.modulith.core.ApplicationModules

class ModularityTests {

    @Test
    fun verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication::class.java).verify()
    }
}
```

When running `verify()`, Spring Modulith checks several structural rules, including:

- No dependency cycles at the application module level.
- Modules only reference exposed API packages; referencing internal packages of another module is caught by the corresponding rule.
- If a module declares `allowedDependencies`, its dependencies must be in the allowed list.

If there is a violation, `verify()` throws an exception so the test fails. As a result, code changes that introduce unintended dependencies can be caught during the build/CI pipeline, provided the architecture test is run in that pipeline.

This also shows the limitation of the allowlist: the annotation by itself does not block the compiler, does not configure dependency injection, and is not a runtime security mechanism. It describes the architectural rule; the Spring Modulith test performs the verification against the code.

## 6. Examples of Violations

Suppose `checkout` declares:

```kotlin
@PackageInfo
@ApplicationModule(allowedDependencies = ["catalog", "pricing :: spi"])
class ModuleMetadata
```

The following cases have different outcomes:

| Code in `checkout` | Expected Outcome | Reason |
|---|---|---|
| References `catalog.ProductCatalog` | Valid | `catalog` is in the allowlist and the type belongs to the root API package. |
| References `pricing.spi.PricingPolicy` | Valid | Named interface `pricing :: spi` has been allowed. |
| References `pricing.internal.DefaultPricingEngine` | Violation | The `pricing.internal` package is internal and not exposed. |
| References the root API package of the `shipping` module | Violation | `shipping` is not in the allowlist. |
| References another named interface of `pricing` | Violation | Only `pricing :: spi` is allowed; no wildcard covers the remaining interfaces. |

When encountering an error, identify the source module in the violation message, then inspect the target module, the package containing the referenced type, and the `allowedDependencies` value. If the code truly needs a new contract, decide whether that contract should be exposed as a named interface and add the appropriate entry to the allowlist.

## 7. Process for Designing an Allowlist

When a module needs to use another module, follow this order:

1. Identify the source module creating the reference, e.g., `checkout`.
2. Identify the exact type the source module needs to use and the package containing that type.
3. Check whether the target package is a root API package or an exposed named interface.
4. Declare the corresponding module or named interface in `allowedDependencies` of the source module.
5. Run `ApplicationModules.verify()` to confirm the entire structure obeys the rules.

Do not add an entire module to the allowlist just because an internal type is being referenced. First examine whether that type is actually a contract that should be exposed. If so, place the contract in an appropriate API package or named interface and then allow only the necessary scope.

## 8. Takeaways

`allowedDependencies` is an optional allowlist at the source module level. When declared, it restricts which modules or named interfaces the source module may depend on; `ApplicationModules.verify()` checks actual references against that rule. Omitting the attribute means no restriction from this allowlist, while declaring an empty list means no dependencies on other modules are permitted. `@NamedInterface` retains the role of exposing the target module's API, while `allowedDependencies` specifies which part of the API the source module is allowed to use.

## References

- [Spring Modulith – Fundamentals: Explicit Application Module Dependencies and Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith API – `ApplicationModule`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModule.html)
