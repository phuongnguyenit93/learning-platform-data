# `additionalPackages` as Additional Root Packages

Normally, Spring Modulith discovers application modules in the direct sub-packages of the package containing the Spring Boot application class. For applications whose code is organized across multiple namespaces, a single root package may not cover all the modules that need to be verified. `@Modulithic(additionalPackages = ...)` lets you declare additional root packages for Spring Modulith to run module detection on.

The key point is that `additionalPackages` declares **additional root packages for finding modules**. Under the default strategy, the direct sub-packages of each new root become application modules. An added root package does not automatically become a module itself.

## 1. When Is `additionalPackages` Needed?

Suppose an e-commerce application has its main class in `com.acme.shop`, while some modules are placed in other namespaces for code organization or shared internal library reasons:

```text
com.acme.shop
├── ShopApplication.java
├── orders
└── catalog

com.acme.shared
├── identity
└── pricing

com.acme.fulfillment
└── shipping
```

If only the package of `ShopApplication` is used, Spring Modulith looks for modules under `com.acme.shop` according to the configured detection strategy. The packages `identity`, `pricing`, and `shipping` lie outside that root, so they are not included in the model based solely on the application class's package location.

By adding `com.acme.shared` and `com.acme.fulfillment`, you instruct Spring Modulith to detect modules under those roots as well:

```text
Default root package: com.acme.shop
  ├── orders       → module orders
  └── catalog      → module catalog

Additional root: com.acme.shared
  ├── identity     → module identity
  └── pricing      → module pricing

Additional root: com.acme.fulfillment
  └── shipping     → module shipping
```

In this way, a single `ApplicationModules` model can include modules discovered from multiple root packages.

## 2. Declaring `additionalPackages` on the Application Class

Place `@Modulithic` on the Spring Boot application class and pass the additional packages as fully qualified package names:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@SpringBootApplication
@Modulithic(
        additionalPackages = {
                "com.acme.shared",
                "com.acme.fulfillment"
        }
)
public class ShopApplication {
}
```

`additionalPackages` has type `String[]`, so you can declare one or more root packages. If no additional roots are needed, the default value is an empty array and Spring Modulith only uses the package of the annotated class as the root.

The strings in this configuration must be actual package names, written in full and spelled accurately. They are starting points for module discovery, not module names and not a list of individual child modules.

## 3. Understanding the Boundary Between Root Package and Module

With the default detection strategy, Spring Modulith treats direct sub-packages of each root package as modules. For example:

```text
com.acme.shared                 ← additional root package
├── identity                    ← application module
│   ├── IdentityService.java
│   └── internal
└── pricing                     ← application module
    ├── Price.java
    └── internal
```

In this example, `com.acme.shared` is the root package to scan; `com.acme.shared.identity` and `com.acme.shared.pricing` are the modules. If you only add `com.acme.shared.identity` to `additionalPackages`, the default strategy will look for direct sub-packages under `identity`. It does not treat `identity` itself as a module merely because that package appears in the root list.

If a package needs to be treated as a module without the default root/child convention, consider the explicit detection strategy or an appropriate `ApplicationModuleDetectionStrategy`. `additionalPackages` expands the input roots for discovery; it does not change how the active strategy identifies modules.

## 4. Distinguishing Module Discovery from Spring Component Scanning

`additionalPackages` adjusts the Spring Modulith module model. It does not automatically expand Spring Boot's component scan scope.

By default, `@SpringBootApplication` scans components starting from the application class's package and its sub-packages. If an additional module lies outside that namespace and contains `@Component`, `@Service`, or `@Configuration` classes that need to become beans, configure component scanning separately:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@SpringBootApplication(scanBasePackages = {
        "com.acme.shop",
        "com.acme.shared",
        "com.acme.fulfillment"
})
@Modulithic(additionalPackages = {
        "com.acme.shared",
        "com.acme.fulfillment"
})
public class ShopApplication {
}
```

The two attributes handle two distinct concerns:

| Configuration | Effect |
|---|---|
| `@Modulithic(additionalPackages = ...)` | Adds root packages for discovering and verifying application modules |
| `@SpringBootApplication(scanBasePackages = ...)` | Adds packages for Spring component scanning to discover beans |

Similarly, persistence entity scanning and repository scanning may require separate configuration depending on how the application organizes JPA. Do not assume that adding a root to the Modulith model means every Spring scanning mechanism automatically picks up that package.

## 5. Avoiding Module Name Conflicts Across Roots

When there are multiple root packages, two roots may contain child modules with the same name:

```text
com.acme.shop
└── catalog

com.acme.partner
└── catalog
```

If default local module names are used, both modules can end up named `catalog`. When you need to distinguish them in dependency declarations, configure `useFullyQualifiedModuleNames = true` on `@Modulithic`:

```java
@SpringBootApplication
@Modulithic(
        additionalPackages = "com.acme.partner",
        useFullyQualifiedModuleNames = true
)
public class ShopApplication {
}
```

In that case, default module names are represented by their full package names, such as `com.acme.shop.catalog` and `com.acme.partner.catalog`. This approach is especially useful when `additionalPackages` brings independent namespaces into the same Modulith and local module names might collide.

If a module already declares an explicit identifier via `@ApplicationModule(id = "...")`, use that identifier in module reference configurations. `useFullyQualifiedModuleNames` adjusts the default names derived from packages.

## 6. Inspecting Discovered Modules

After configuring additional roots, construct the model from the application class as usual:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

modules.forEach(module -> System.out.printf(
        "module=%s, basePackage=%s%n",
        module.getDisplayName(),
        module.getBasePackage().getName()));
```

Sample output:

```text
module=orders, basePackage=com.acme.shop.orders
module=catalog, basePackage=com.acme.shop.catalog
module=identity, basePackage=com.acme.shared.identity
module=pricing, basePackage=com.acme.shared.pricing
module=shipping, basePackage=com.acme.fulfillment.shipping
```

Actual display names and ordering depend on application metadata; what you should check is that the expected base packages are present in the model. You can place architectural verification into a test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void verifiesModulesFromAllConfiguredRoots() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks architectural rules across the discovered module model, including dependency cycles, API access, and `allowedDependencies`. If a root is missed or a child module is not recognized, check the package names in `additionalPackages` and the active detection strategy.

## 7. `additionalPackages` vs. `sharedModules`

Both attributes live on `@Modulithic` but serve different purposes:

| Attribute | Purpose |
|---|---|
| `additionalPackages` | Adds root packages for discovering application modules |
| `sharedModules` | Marks already discovered modules as shared modules; they are always included in module integration test bootstrapping |

`additionalPackages` affects which modules appear in the model. `sharedModules` selects modules by name to be present in the bootstrap of module integration tests. Marking a module as shared does not replace module discovery and does not turn an arbitrary package into a new root.

Example combining both attributes:

```java
@SpringBootApplication
@Modulithic(
        additionalPackages = "com.acme.shared",
        sharedModules = { "identity" }
)
public class ShopApplication {
}
```

In this configuration, `com.acme.shared` is an additional root for discovering child modules; the module named `identity` is marked as shared for module integration test bootstrapping. Names in `sharedModules` must match the module names the application uses, including the fully qualified naming rule if `useFullyQualifiedModuleNames` is enabled.

## 8. Common Mistakes

- **Adding a child module name instead of a root package:** `additionalPackages` needs the package containing the child modules to be discovered.
- **Thinking the additional root is itself a module:** under the default strategy, the direct sub-packages are the modules.
- **Overlooking the application class's namespace:** the package of the class annotated with `@Modulithic` remains the default root; `additionalPackages` only adds other roots.
- **Confusing Modulith discovery with component scanning:** beans outside component scan coverage may not be created even if the module appears in the model.
- **Forgetting to configure JPA scanning:** entities and repositories outside the default package may need separate persistence configuration.
- **Leaving duplicate local module names:** use `useFullyQualifiedModuleNames` or explicit identifiers when multiple roots contain child modules with the same name.
- **Using `sharedModules` instead of `additionalPackages`:** shared modules must be discovered first; `sharedModules` does not declare root packages.
- **Misspelling or specifying a non-existent root package:** the model may miss expected modules; verify base packages after creating `ApplicationModules`.

## 9. Checklist for Configuring Multiple Root Packages

- [ ] The Spring Boot application class's package is identified as the default root.
- [ ] Each additional namespace package is declared in `additionalPackages`.
- [ ] Confirmed that modules sit in the expected locations for the detection strategy under each root.
- [ ] Checked for module name conflicts across roots.
- [ ] Enabled `useFullyQualifiedModuleNames` or assigned distinct identifiers if names need to be disambiguated.
- [ ] Configured component scanning for beans located outside the default scope.
- [ ] Reviewed entity scanning and repository scanning if persistence exists outside the default root.
- [ ] Executed `ApplicationModules.of(...).verify()` to verify structure and dependency rules.

`additionalPackages` enables Spring Modulith to model an application whose modules span multiple namespaces. By clearly distinguishing root packages, child modules, component scanning, and shared modules, you can expand the scope of architectural verification while keeping the exact semantics of each configuration intact.

## References

- [Spring Modulith – Fundamentals: Customizing the Application Modules Arrangement](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Modulithic annotation API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/Modulithic.html)
- [AnnotationModulithMetadata API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/AnnotationModulithMetadata.html)
- [Spring Boot – Using the @SpringBootApplication Annotation](https://docs.spring.io/spring-boot/reference/using/using-the-springbootapplication-annotation.html)
