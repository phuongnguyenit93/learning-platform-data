# Named Interface Is Not Recognized

A Named Interface is an API part that an application module explicitly exposes alongside its root package. When another module needs to use types in a subpackage, the team can annotate that package with `@NamedInterface` and declare a dependency in the form `module :: interface`. If Spring Modulith does not recognize the Named Interface, the dependency may be reported as internal package access or a nonexistent interface name.

When troubleshooting, determine whether the issue lies in package detection, annotation reading, module model construction, or consumer allowlist checking. An unrecognized Named Interface does not necessarily mean the annotation is wrong; sometimes the owning module has not been detected, the package lies outside the module, or a custom detection strategy overrides the default discovery mechanism.

## 1. Understand the Named Interface to be detected

In a default closed application module, the root package is the default API. Subpackages remain internal until explicitly exposed via a Named Interface.

Example:

```text
com.acme.shop
├── ShopApplication.java
├── order                         application module: order
│   ├── OrderManagement.java      default API
│   ├── spi                       Named Interface: spi
│   │   ├── package-info.java
│   │   └── OrderLookup.java
│   └── internal                  internal package
│       └── OrderRepository.java
└── shipping                      application module: shipping
    └── ShippingService.java
```

The `order` module exposes `order.spi` via a Named Interface named `spi`. The `shipping` module can use `OrderLookup` through the `order :: spi` contract, while `order.internal` remains protected.

A Named Interface does not create a new application module. It only exposes an additional API part belonging to the owning module. If `order.spi` is annotated with `@ApplicationModule`, that package can become a nested application module depending on discovery configuration, rather than a Named Interface of `order`.

## 2. Check the module's root package first

Before checking the annotation, confirm that the module owning the Named Interface appears in the module model and has the expected base package:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.forEach(System.out::println);
```

Locate the module with base package `com.acme.shop.order`. If the module does not appear, fix module detection first. `@NamedInterface` cannot expose a package when Spring Modulith does not yet know which application module that package belongs to.

By default, direct subpackages of the package containing the `@SpringBootApplication` class are treated as application modules. If the module lies outside the root package, check `@Modulithic(additionalPackages = …)` or `ApplicationModuleSourceFactory`. If the application uses `explicitly-annotated` or a custom `ApplicationModuleDetectionStrategy`, the module package must satisfy that strategy.

Do not confuse `spring.modulith.detection-strategy` with the Named Interface detection mechanism. That property selects which packages are module roots. Named Interfaces are detected inside each existing module.

## 3. Place `package-info.java` in the right directory and package

In Java, the most common approach is placing the annotation in `package-info.java` of the exact package to expose.

The path must match the package declaration:

```text
src/main/java/com/acme/shop/order/spi/package-info.java
```

Contents:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.order.spi;
```

Things to check:

- The filename is `package-info.java`, with the hyphen and right extension.
- The file lives in a source root compiled with the application, typically `src/main/java`.
- The package declaration is `com.acme.shop.order.spi`, matching the package containing the types intended for exposure.
- The annotation is placed before the package declaration.
- This package actually lies inside the base package of the `order` module.
- Types that consumers need to reference must have suitable Java visibility, usually `public`; the package annotation does not automatically change class modifiers.

If the file sits in `src/test/java`, the module metadata may only appear on the test classpath or fail to reflect the production contract the team intends to expose. Put API package metadata in the production source set.

## 4. Verify the right annotation is imported

Spring Modulith has two types named `NamedInterface` in two different packages:

| Type | Role |
| --- | --- |
| `org.springframework.modulith.NamedInterface` | Annotation used in `package-info.java` or attached to a type |
| `org.springframework.modulith.core.NamedInterface` | Class modeling a Named Interface in the module model |

When annotating a package or class, you must use the annotation `org.springframework.modulith.NamedInterface`. Accidentally importing the class in `.core` will not create the intended package annotation.

To avoid confusion in `package-info.java`, you can use the fully qualified name as in the example above. If using an import, verify the actual import in your IDE.

## 5. Name the interface clearly and match the allowlist

The Named Interface name is used in `allowedDependencies`. For example:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.order.spi;
```

Consumer declaration:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: spi"
)
package com.acme.shop.shipping;
```

`order` is the logical module name; `spi` is the Named Interface name. The two parts are separated by `::`. Names must match the module model exactly, including letter casing.

If `@NamedInterface` on a package omits a name, Spring Modulith uses the package's local name as the default name. For instance, `com.acme.shop.order.spi` defaults to `spi`. To avoid ambiguity, especially when a package has a generic name like `api`, `shared`, or `integration`, declare an explicit name.

A package or type can be assigned multiple interface names when it genuinely belongs to multiple contracts:

```java
@org.springframework.modulith.NamedInterface({"spi", "legacy-contract"})
package com.acme.shop.order.spi;
```

Consumers can then declare a dependency on any of the exposed names. Check the name list in the module model instead of guessing from package names.

## 6. Expose individual types when packages cannot be grouped yet

If shared types are scattered across legacy packages, you can annotate the type directly instead of moving all classes into a new package:

```java
package com.acme.shop.order.legacy;

@org.springframework.modulith.NamedInterface("spi")
public interface LegacyOrderLookup {

    OrderSummary findSummary(OrderId id);
}
```

`@NamedInterface` supports `PACKAGE` and `TYPE` targets. When placed on a type, the annotation assigns that type to the Named Interface. This is a good option when only a few types need exposure and the team cannot yet change the package structure.

With type-level annotations, pass an explicit interface name. If multiple types are annotated with the same name `spi`, they belong to the same `spi` Named Interface of the owning module.

## 7. Check `propagate` on type-level annotations

Since Spring Modulith 2.0, `@NamedInterface` has a `propagate` attribute, which defaults to `true`. When enabled, types appearing in public method signatures (parameters or return types) of the annotated type that reside in the same package space are also treated as part of that Named Interface.

Example:

```java
package com.acme.shop.order.legacy;

@org.springframework.modulith.NamedInterface("spi")
public interface LegacyOrderLookup {

    OrderSummary findSummary(OrderId id);
}
```

If `OrderSummary` and `OrderId` reside in the same package space, default propagation can include them in `spi` alongside `LegacyOrderLookup`. If related types lie outside that package space, do not assume the annotation will expose them automatically.

When you want to restrict the interface to only the annotated type, set `propagate = false`:

```java
@org.springframework.modulith.NamedInterface(
    value = "spi",
    propagate = false
)
public interface LegacyOrderLookup {

    OrderSummary findSummary(OrderId id);
}
```

When propagation is disabled, annotate or expose separately the DTO/value types that consumers need to reference. If a method signature returns a type outside the Named Interface, consumers may still encounter boundary errors even when the primary interface is recognized.

## 8. In Kotlin, use `@PackageInfo` on a metadata class

Kotlin does not support `package-info.java`. Spring Modulith allows representing package metadata with a class annotated with `@PackageInfo`:

```kotlin
package com.acme.shop.order.spi

import org.springframework.modulith.NamedInterface
import org.springframework.modulith.PackageInfo

@PackageInfo
@NamedInterface("spi")
class ModuleMetadata
```

Place the metadata class in the exact package to expose. `@PackageInfo` tells Spring Modulith that this class carries package metadata; `@NamedInterface` sets the interface name. Without `@PackageInfo`, the annotation on the class may be interpreted as assigning an interface to a single type rather than describing the package as intended.

## 9. Check nested packages and nested modules

A Named Interface is attached to a specific package. Do not assume that annotating a parent package exposes all deeper subpackages.

Example:

```text
order
└── spi
    ├── package-info.java       @NamedInterface("spi")
    ├── OrderLookup.java
    └── internal
        └── LookupImplementation.java
```

The `order.spi.internal` package is a separate package. Do not pull implementations into the contract merely because they sit under `spi`. If consumers genuinely need types in another subpackage, expose that specific package or type intentionally.

Additionally, if a subpackage is annotated with `@ApplicationModule`, Spring Modulith may recognize it as a nested application module. In that case, the package is no longer simply a Named Interface of the parent module. Inspect the module arrangement and base packages to confirm ownership before editing annotations.

## 10. Verify whether the module model recognized the Named Interface

There is no need to guess from source code; inspect the actual Named Interfaces built by Spring Modulith:

```java
package com.acme.shop;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class NamedInterfaceInspection {

    void inspect() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule order = modules.stream()
                .filter(module -> module.getBasePackage().getName()
                        .equals("com.acme.shop.order"))
                .findFirst()
                .orElseThrow();

        order.getNamedInterfaces().stream().forEach(namedInterface -> {
            System.out.println("Interface: " + namedInterface.getName());

            namedInterface.asJavaClasses()
                    .map(type -> type.getName())
                    .forEach(System.out::println);
        });
    }
}
```

The output shows the interfaces that the `order` module actually exposes and the list of classes within each interface. `getNamedInterfaces()` returns both the unnamed default interface of the root package and explicitly declared Named Interfaces.

You can write assertions to guard the contract:

In a test, after building `modules` as shown above, retrieve the `order` module and verify the Named Interface and types to expose:

```java
import static org.assertj.core.api.Assertions.assertThat;

var order = modules.getModuleByName("order").orElseThrow();
var spi = order.getNamedInterfaces().getByName("spi");

assertThat(spi).isPresent();
assertThat(order.isExposed(OrderLookup.class)).isTrue();
```

If `getByName("spi")` is empty, the problem lies in Named Interface detection or the declared name. If the interface exists yet `OrderLookup` is not exposed, check whether the type is in the right package or carries the annotation.

## 11. Check a custom `ApplicationModuleDetectionStrategy`

An `ApplicationModuleDetectionStrategy` can customize both module root detection and Named Interface detection via `detectNamedInterfaces(JavaPackage, ApplicationModuleInformation)`.

If a strategy overrides `detectNamedInterfaces()` using a builder like this:

This is the override method inside an `ApplicationModuleDetectionStrategy` implementation:

```java
import org.springframework.modulith.core.ApplicationModuleInformation;
import org.springframework.modulith.core.JavaPackage;
import org.springframework.modulith.core.NamedInterfaces;

@Override
public NamedInterfaces detectNamedInterfaces(
        JavaPackage basePackage,
        ApplicationModuleInformation information) {

    return NamedInterfaces.builder(basePackage)
            .recursive()
            .matching("api")
            .build();
}
```

then the custom algorithm selects packages named `api` according to the declared rule. A package annotated with `@NamedInterface("spi")` that does not match that selection may not appear in the results as expected.

If you do not need custom rules, keep the default mechanism so Spring Modulith reads `@NamedInterface` annotations. If a custom strategy is present, review the implementation of `detectNamedInterfaces()` and make sure it includes annotated packages/types in the resulting `NamedInterfaces`. Do not check only `getModuleBasePackages()`; that method selects module roots, not Named Interfaces.

`NamedInterfaces.Builder` supports selecting packages with `matching(…)`, `including(…)`, `recursive()`, and excluding with `excluding(…)`. Even when building the list manually, the builder still includes the root package's unnamed interface in the result because it is required for an application module.

## 12. Distinguish discovery errors from `allowedDependencies` errors

These two errors look similar on the surface, yet require different fixes:

| State | Cause | Resolution |
| --- | --- | --- |
| `getByName("spi")` cannot find the interface | Package/type annotation was not detected or custom strategy skipped it | Fix package metadata, source set, or `detectNamedInterfaces()` |
| Interface `spi` exists in the module model, yet consumer reports disallowed dependency | Consumer declared a wrong or incomplete allowlist | Fix `allowedDependencies` on the consumer's package |
| Consumer can use root API, but not `spi` | Allowlist permits only the base module or the interface name was not added | Declare `order :: spi` if the consumer needs this Named Interface |
| Consumer can use `spi`, yet still gets internal access error | The type actually resides outside the interface, in another package, or in a nested module | Check the target type's package and the class list in the Named Interface |

Example consumer allowed to use only `order.spi`:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "order :: spi"
)
package com.acme.shop.shipping;
```

If the consumer needs both `order`'s default API and all Named Interfaces, `order :: **` can be used. `order :: *` covers only explicitly declared Named Interfaces, excluding the root API package. Pick the narrowest allowlist that matches the contract the consumer needs.

If the consumer does not declare `allowedDependencies`, exposed APIs of target modules can be used under default rules. Therefore, a Named Interface that is detected yet still unusable usually indicates either that the consumer declared an allowlist or that the type actually sits outside the interface.

## 13. Do not use `OPEN` to mask Named Interface errors

Marking a module `OPEN` via `@ApplicationModule(type = Type.OPEN)` can grant broad access to subpackages. In an open module, types in subpackages are placed into the unnamed interface unless explicitly assigned to a Named Interface.

That may stop some references from reporting internal access, yet it does not prove the intended Named Interface was recognized. If a consumer needs `order :: spi`, verify that the `spi` interface exists rather than opening the entire module to bypass the error.

Open modules can be helpful during legacy migrations, but they weaken internal package protection. Use it as a deliberate migration decision, not as a default workaround for misconfigured annotations or allowlists.

## 14. Step-by-step diagnostic workflow

When a Named Interface is not recognized, proceed in order:

1. **Confirm the owning module:** build `ApplicationModules` and check the root module and base package.
2. **Confirm package location:** the package to expose must sit inside the owning module and not be recognized as a separate module.
3. **Inspect metadata:** for Java, check `package-info.java`; for Kotlin, check `@PackageInfo` on a metadata class.
4. **Inspect the annotation:** use `org.springframework.modulith.NamedInterface` targeting the right package or type.
5. **Check the name:** compare `value`/`name` with the names returned by `getNamedInterfaces()`; remember the default package name when no value is passed.
6. **Check propagation:** if annotating a type, inspect `propagate` and types in public signatures.
7. **Inspect any custom strategy:** verify `detectNamedInterfaces()` does not skip annotated packages.
8. **Check the consumer allowlist:** confirm `allowedDependencies` uses the right `module :: interface`.
9. **Run verification:** call `ApplicationModules.verify()` to confirm boundaries after fixing.

If you edited source files yet the model still displays stale metadata, verify the file is in a compiled source set and the build output reflects your changes. Then re-run the architecture test in the project's build environment to regenerate the model.

## 15. Common errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `spi` missing from `getNamedInterfaces()` | Missing or misplaced `package-info.java` | Place the file in the right package and source root |
| Annotation present in source, missing from model | Imported `core.NamedInterface` by mistake or class not compiled | Use `org.springframework.modulith.NamedInterface` annotation and check compiled sources |
| Interface name differs from expected | No name passed; framework uses local package name | Explicitly declare `@NamedInterface("spi")` |
| Subpackage not exposed | Only parent package annotated, or consumer uses a type in a deeper package | Annotate the right package/type to expose or configure appropriate custom detection |
| DTO in public signature still triggers internal access | `propagate` disabled or DTO outside package space | Enable propagation or expose the DTO separately |
| Type annotated, yet interface does not appear | Type annotation lacks a name or custom discovery skips the type | Assign an explicit name and inspect the strategy |
| `order :: spi` reported as nonexistent | Wrong logical module name or wrong interface name | Read actual names from the module model and update consumer allowlist |
| `@NamedInterface` creates no new API | Annotating module root or a package outside the module | Remember the root package is already the default API; select a subpackage within the module |
| References stop failing after module becomes `OPEN` | Internal access was relaxed across the whole module | Re-verify the Named Interface and consider closing the module once migration completes |

## 16. Summary

An unrecognized Named Interface typically stems from one of four cause groups: the owning module has not been detected properly, package metadata is misplaced or uses the wrong annotation, a custom `detectNamedInterfaces()` skips the package/type, or the interface name in the consumer's allowlist does not match the module model.

In Java, place `@NamedInterface` in `package-info.java` of the package to expose. In Kotlin, use `@PackageInfo` on a metadata class. For scattered types, attach the annotation directly to the type and inspect `propagate`, which defaults to `true` since Spring Modulith 2.0. Use `ApplicationModule.getNamedInterfaces()` to inspect the actual exposed names and types; then verify consumer `allowedDependencies` using the `module :: interface` syntax.

A Named Interface only exposes part of a module's API; it does not create a new module, open all internal packages, or replace module detection. When diagnosing, verify the owning module first, confirm metadata and interface names next, and only then adjust allowlists or run `ApplicationModules.verify()`.

## References

- [Spring Modulith 2.2 — Fundamentals: Named Interfaces](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — `NamedInterface` annotation](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/NamedInterface.html)
- [Spring Modulith API — `ApplicationModule.getNamedInterfaces()`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith API — `NamedInterfaces` and `NamedInterfaces.Builder`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/NamedInterfaces.html)
- [Spring Modulith API — `ApplicationModuleDetectionStrategy.detectNamedInterfaces()`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
