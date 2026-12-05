# ApplicationModuleSource Identifies Structural Sources

When calling `ApplicationModules.of(ShopApplication.class)`, Spring Modulith must answer a question before checking dependencies: **which package regions are actually selected to form application modules?** In the default layout, the answer is straightforward: direct sub-packages of the application package. However, a large system can have packages outside that tree, explicitly annotated modules, or multiple build units contributing to the application.

`ApplicationModuleSource` is the link representing **the source forming an `ApplicationModule`**: it pairs a `JavaPackage` chosen as the module root with its corresponding module identifier. The related mechanism, `ApplicationModuleSourceFactory`, allows bringing in additional module sources from packages outside the default scope. Thus, the model used for `ApplicationModules.verify()` can accurately reflect the boundaries the development team intends to protect.

This lesson belongs to the **Module Model** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Accurately identifying structural sources must happen before applying dependency rules, `@ApplicationModuleTest`, and event, database, and integration tests. If a module lies outside the analysis model, CI quality gates may miss relationships that ought to be verified.

## 1. Objectives

After this lesson, you will be able to:

1. Explain how `ApplicationModuleSource` differs from `JavaPackage`, `ApplicationModuleDetectionStrategy`, and `ApplicationModule`.
2. Trace the flow from **application root package** to **module base package**, `ApplicationModuleSource`, and the `ApplicationModules` collection.
3. Distinguish **roots to scan** (`getRootPackages()`) from **directly contributed module roots** (`getModuleBasePackages()`).
4. Write an `ApplicationModuleSourceFactory` and register it via `META-INF/spring.factories` for packages outside the application root.
5. Understand the role of **module identifiers** and module name collision scenarios across multiple root packages.
6. Verify that expected modules are discovered, then run `verify()` in CI.
7. Recognize the boundary between discovering modules for architectural verification and loading Spring beans at runtime.

## 2. Distinguishing Five Easily Confused Concepts

| Concept | Responsibility | Example |
| --- | --- | --- |
| **Application root package** | Starting point for scanning to find modules | `com.acme.shop` |
| `JavaPackage` | Model of a Java package and related analyzed types | `com.acme.shop.orders` |
| `ApplicationModuleDetectionStrategy` | Chooses which `JavaPackage`s become module base packages | Picks direct sub-packages |
| `ApplicationModuleSource` | Carries the source info of one module: base package and module identifier | Source for `orders` from `com.acme.shop.orders` |
| `ApplicationModule` | Built module model for inspecting API, internals, beans, and dependencies | The `orders` module |
| `ApplicationModules` | Collection of recognized modules, supporting queries and verification | `orders`, `catalog`, `shipping` |

**An `ApplicationModuleSource` is not a `.java` source file, not a Spring bean, and not an `ApplicationContext` object.** The word *source* here denotes the **architectural data source** to build a module: the selected package and how the module is named.

`ApplicationModuleSource` was introduced in **Spring Modulith 1.3**. APIs relating to named interfaces, nested modules, and contributions from external packages can vary across version lines; consult the API documentation for the exact version your project uses.

### Flow from Source Code to Module Model

```mermaid
flowchart TD
    A["Application class or root package"]
    B["JavaPackage representing analyzed packages"]
    C["ApplicationModuleDetectionStrategy<br/>selects module base packages"]
    D["ApplicationModuleSource<br/>base package + module identifier"]
    E["ApplicationModule"]
    F["ApplicationModules"]
    G["Queries, verify(), docs, module testing"]
    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    X["ApplicationModuleSourceFactory<br/>external sources"] --> D
```

The diagram is a conceptual model, not the exact internal framework call order. What matters is that **discovering module sources happens before dependency edges between modules can be verified**.

## 3. Default Case: One Application Root Package

Suppose the structure is:

```text
src/main/java/
└── com/acme/shop/
    ├── ShopApplication.java
    ├── orders/
    │   ├── OrderOperations.java
    │   └── internal/DefaultOrderOperations.java
    └── catalog/
        ├── CatalogQuery.java
        └── internal/DefaultCatalogQuery.java
```

Application class:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Inspecting the model:

```java
package com.acme.shop;

import org.springframework.modulith.core.ApplicationModules;

public class InspectModules {

    public static void main(String[] args) {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);
    }
}
```

With default module detection:

1. Spring Modulith starts at `com.acme.shop`, the package containing `ShopApplication`.
2. The default strategy selects **direct sub-packages** `com.acme.shop.orders` and `com.acme.shop.catalog`.
3. Each selected package becomes the source to construct an application module with an appropriate identifier.
4. The resulting model contains two logical modules: `orders` and `catalog`.

| Package | Role During Discovery |
| --- | --- |
| `com.acme.shop` | Application root where discovery begins |
| `com.acme.shop.orders` | Selected module base package |
| `com.acme.shop.catalog` | Selected module base package |
| `com.acme.shop.orders.internal` | Internal sub-package of `orders`; does not become a separate module |
| `com.acme.shop.catalog.internal` | Internal sub-package of `catalog`; does not become a separate module |

If a type in `orders` references `catalog.CatalogQuery`, the model can record a dependency `orders → catalog`. But if `orders` references `catalog.internal.DefaultCatalogQuery`, boundary verification under default closed modules detects a violation.

**Core takeaway:** `ApplicationModuleSource` helps determine **which nodes exist in the module graph and their names**. Dependency edges are analyzed from relationships between Java types belonging to the discovered modules.

## 4. What Information Does ApplicationModuleSource Hold?

According to the Java API, `org.springframework.modulith.core.ApplicationModuleSource` describes the source of an `ApplicationModule`, essentially consisting of:

- **Module base package** as a `JavaPackage`: where the module starts and the source code region it represents.
- **Module identifier** as an `ApplicationModuleIdentifier`: the logical name used to reference the module in the model.
- **How named interfaces are derived** from module information and the corresponding detection strategy, in versions supporting that API.

For example, scanning from `com.acme` and selecting `com.acme.foo.bar`: the module identifier can be the relative name segment `foo.bar`. The logical name is **the result of the identification rule**, not necessarily always equal to only the last segment of the Java package.

| Information | Example | Effect |
| --- | --- | --- |
| Base package | `com.acme.foo.bar` | Which types are considered part of the module |
| Identifier | `foo.bar` | Module reference name in queries and dependency rules |
| Named interfaces | `events`, `spi` if configured | Which API portions can be used by other modules |

### Do Not Use ApplicationModuleSource as a Business Operation API

In the Spring Modulith API, the static method `ApplicationModuleSource.from(JavaPackage, ApplicationModuleDetectionStrategy, boolean)` is used to produce a **stream of module sources** per detection strategy. Some internal methods of the class, such as `getModuleBasePackage()` and `getIdentifier()`, have **package-private** visibility per the current Javadoc and are not meant to be called directly by application code outside the framework package.

To **read discovered results** in application code or JUnit, use the public APIs of `ApplicationModules` and `ApplicationModule`, such as `getModuleByName(...)`, `getModuleForPackage(...)`, and `getBasePackage()`.

## 5. Detection Strategies Decide Which Sources Are Created

`ApplicationModuleDetectionStrategy` takes a `JavaPackage` representing the root to analyze and selects which packages become **module base packages**.

| Strategy | High-Level Outcome |
| --- | --- |
| Default (direct subpackages) | Each direct sub-package under the root is a module |
| `explicitly-annotated` | Selects packages explicitly marked appropriately with `@ApplicationModule` or jMolecules `@Module` |
| Custom `ApplicationModuleDetectionStrategy` | Selects base packages according to the system's own conventions |

To detect only explicitly declared packages, configure:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

And annotate the package that should become a module:

```java
// com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.orders;
```

A custom strategy can be declared as:

```java
package com.acme.architecture;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;
import java.util.stream.Stream;

public class BusinessPackageDetection
        implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
                .filter(pkg -> !pkg.getLocalName().equals("generated"));
    }
}
```

Configuration:

```properties
spring.modulith.detection-strategy=com.acme.architecture.BusinessPackageDetection
```

This example selects direct sub-packages while skipping `generated`. Weigh this carefully, because types outside the module model may not be checked by boundary rules alongside the discovered modules.

**Role distinction:** the detection strategy decides *which packages to select*, whereas `ApplicationModuleSource` carries *the selected package and how to identify it* to build an `ApplicationModule`.

## 6. Why Contribute Sources from External Packages?

Suppose the application contains:

```text
com.acme.shop
├── ShopApplication.java
├── orders
└── catalog

com.vendor.fulfillment
└── shipping
    ├── package-info.java
    └── ShippingPort.java

com.vendor.risk
└── RiskGateway.java

com.acme.architecture
└── ExternalModuleSources.java
```

With default detection from `com.acme.shop`, only `orders` and `catalog` are recognized. The two packages `com.vendor.fulfillment.shipping` and `com.vendor.risk` **do not lie under this root**.

However, suppose the development team still considers `shipping` and `risk` to be application modules of the same system and wants to:

- Analyze dependencies from `orders` to the APIs of `shipping` or `risk`.
- Enforce rules forbidding imports of `internal` classes from those two external modules.
- Check for cyclic dependencies if an external module references an internal module back.
- Include all relevant modules in architecture documentation and tests.

Since Spring Modulith **1.3**, **`ApplicationModuleSourceFactory`** can be used to contribute module sources from other packages or other build units without placing all code under a single root package.

## 7. Two Ways to Contribute Modules with ApplicationModuleSourceFactory

`ApplicationModuleSourceFactory` is a Spring Modulith **SPI** (*service provider interface*). It has two declaration approaches:

| API on Factory | Returned Information | How Spring Modulith Uses It |
| --- | --- | --- |
| `getRootPackages()` | List of **root packages to scan** | Applies `ApplicationModuleDetectionStrategy` to find modules underneath |
| `getModuleBasePackages()` | List of **directly specified module base packages** | Creates a module source directly from each listed package |
| `getApplicationModuleDetectionStrategy()` | Optional strategy for root packages provided by the factory | If `null` is returned, uses the default strategy |

The two lists play distinct roles:

```text
getRootPackages() -> com.vendor.fulfillment
    |
    +-- apply detection strategy
            |
            +-- com.vendor.fulfillment.shipping  -> module shipping

getModuleBasePackages() -> com.vendor.risk  -> module risk
```

**`getRootPackages()` does not declare that the root package itself is a module**: it is a starting point for scanning. **`getModuleBasePackages()` does not automatically scan every sub-package into a module**: it only contributes the listed base packages directly as module sources.

### 7.1. Complete Factory Example

In the example above, we want to discover the `shipping` module via annotation while directly specifying the `risk` module. The helper package file sits **outside** `com.acme.shop` so it is not accidentally treated as a business module by the default strategy:

```java
// com/acme/architecture/ExternalModuleSources.java
package com.acme.architecture;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.ApplicationModuleSourceFactory;
import java.util.List;

public final class ExternalModuleSources
        implements ApplicationModuleSourceFactory {

    @Override
    public List<String> getRootPackages() {
        // Scan to find explicitly declared modules.
        return List.of("com.vendor.fulfillment");
    }

    @Override
    public ApplicationModuleDetectionStrategy
            getApplicationModuleDetectionStrategy() {
        return ApplicationModuleDetectionStrategy.explicitlyAnnotated();
    }

    @Override
    public List<String> getModuleBasePackages() {
        // Contribute a base package directly as a module.
        return List.of("com.vendor.risk");
    }
}
```

For `shipping` to be selected by the explicit strategy, add the annotation to its package:

```java
// com/vendor/fulfillment/shipping/package-info.java
@org.springframework.modulith.ApplicationModule
package com.vendor.fulfillment.shipping;
```

Exposed contract in the `shipping` base package:

```java
// com/vendor/fulfillment/shipping/ShippingPort.java
package com.vendor.fulfillment.shipping;

public interface ShippingPort {
    void schedule(String orderId);
}
```

`risk` is declared directly via `getModuleBasePackages()`, so in this case it **does not require `@ApplicationModule` just to be discovered**:

```java
// com/vendor/risk/RiskGateway.java
package com.vendor.risk;

public interface RiskGateway {
    boolean allow(String orderId);
}
```

Both mechanisms can coexist in one factory. If only one is needed, you do not need to override the other method since the interface provides default empty lists.

### 7.2. Registering the Factory via META-INF/spring.factories

Declaring the Java class alone is not enough; Spring Modulith needs to locate the SPI implementation when analyzing modules. Add the resource file:

```text
src/main/resources/
└── META-INF/
    └── spring.factories
```

Contents:

```properties
org.springframework.modulith.core.ApplicationModuleSourceFactory=com.acme.architecture.ExternalModuleSources
```

Notes:

- The key must be exactly **`org.springframework.modulith.core.ApplicationModuleSourceFactory`**.
- The value is the fully qualified class name of the factory; the class must be on the **classpath** and instantiable.
- If the factory is only needed in tests/documentation, the implementation and `spring.factories` can live in test sources/resources. If runtime Spring Modulith components also need to see the module sources, place them on the appropriate runtime classpath.
- When multiple factories exist across multiple build units, check for duplicate packages and duplicate module identifiers.

### 7.3. What Happens After Registration?

Overall model after registration:

```mermaid
flowchart TB
    APP["Main root: com.acme.shop"]
    ORD["orders"]
    CAT["catalog"]
    FAC["ExternalModuleSources via spring.factories"]
    EXTROOT["External root: com.vendor.fulfillment"]
    SHIPPING["shipping<br/>found by explicitlyAnnotated"]
    RISK["com.vendor.risk<br/>direct module"]
    APP --> ORD
    APP --> CAT
    FAC -->|"getRootPackages"| EXTROOT
    EXTROOT --> SHIPPING
    FAC -->|"getModuleBasePackages"| RISK
```

After importing sources from the main root and the factory, `ApplicationModules` can contain `orders`, `catalog`, `shipping`, and `risk`. This is **the set of architectural nodes**; dependency edges between those nodes appear only when Java types reference each other.

## 8. Module Identifiers with Multiple Root Packages

When selecting a base package, Spring Modulith needs to assign a **module identifier** so developers can query the module and declare `allowedDependencies`. Under relative identification, starting from `com.acme` and picking `com.acme.foo.bar` can yield the name `foo.bar`.

If there are multiple different root packages:

```text
com.acme.shop.orders
com.vendor.fulfillment.orders
```

defaulting to the short name `orders` in both places can cause identifier collisions. Spring Modulith supports a mode using **fully qualified package names for modules**, for example:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@SpringBootApplication
@Modulithic(useFullyQualifiedModuleNames = true)
public class ShopApplication {
}
```

When this mode is enabled, the default identifier can be the full Java package name; strings used in `getModuleByName(...)`, `allowedDependencies`, and architecture documentation must stay consistent with the actual identifiers.

**Do not guess module names from the last segment** once multiple roots or explicit names are in use. Print the model with `modules.forEach(System.out::println)` and read each module's logical name.

### Difference from @Modulithic(additionalPackages)

Besides factories, Spring Modulith can be configured with **known additional root packages**:

```java
@org.springframework.modulith.Modulithic(
    additionalPackages = "com.vendor.fulfillment"
)
@org.springframework.boot.autoconfigure.SpringBootApplication
public class ShopApplication {
}
```

`additionalPackages` is a concise option when the application itself already knows which packages to scan. `ApplicationModuleSourceFactory` is useful when a **separate build unit/plugin wants to contribute module sources itself** or needs to specify base packages and its own detection strategy directly.

The two `ShopApplication` annotation snippets above illustrate **two different configuration approaches**; in real applications, choose or combine them as needed and avoid contributing duplicate modules.

## 9. Verifying Recognized Sources in ApplicationModules

Registering `spring.factories` is only configuration. You should write a test verifying **discovery results**:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ModuleDiscoveryTest {

    @Test
    void includesModulesFromDefaultAndExternalSources() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("catalog").isPresent());

        assertTrue(modules.getModuleForPackage(
                "com.vendor.fulfillment.shipping").isPresent());
        assertTrue(modules.getModuleForPackage(
                "com.vendor.risk").isPresent());
    }

    @Test
    void verifiesBoundariesOfDiscoveredModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The example assumes `useFullyQualifiedModuleNames = true` is **not** enabled, classes in the packages are on the classpath, and the factory is registered. Checking by package for additional modules avoids depending on logical names if naming rules change later.

Print the model during exploration:

```java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

modules.forEach(System.out::println);
```

Things to check:

1. Are all expected modules present?
2. Does each module's base package match the code region managed by the team?
3. Do logical names collide, get shortened, or switch to full names?
4. Are sub-packages like `shipping.internal` kept internal?
5. Do cross-module dependencies go through valid APIs without forming cycles?

**Only when module sources are recognized accurately does `verify()` have the proper model to protect the relevant relationships.**

## 10. How Does ApplicationModuleSource Relate to verify()?

`ApplicationModuleSource` determines which modules appear in the model. `verify()` checks **relationships between those recognized modules**, typically including:

- No cyclic dependencies between application modules.
- No references to internal types of another module under the default closed module model.
- Compliance with `@ApplicationModule(allowedDependencies = ...)` if the source module declares restrictions.

For example, `orders` depends on the API `com.vendor.fulfillment.shipping.ShippingPort`. If `shipping`'s source is properly contributed, Spring Modulith can derive the edge `orders → shipping` and enforce API boundaries.

```mermaid
flowchart LR
    ORD["orders"] -->|"ShippingPort"| SHIP["shipping<br/>contributed by factory"]
    ORD -->|"RiskGateway"| RISK["risk<br/>direct module base package"]
```

If `shipping` does not appear as an application module, rules specific to **the boundary between `orders` and `shipping`** cannot be enforced the way they are when both modules are fully modeled. This does not mean `verify()` stops checking code altogether, but rather that **incomplete modeling scope leaves gaps in verification coverage**.

### Restrict Dependencies from the Source Module

If `orders` genuinely needs `shipping`'s API, you can describe the relationship in `orders/package-info.java` after confirming module names:

```java
// com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {"catalog", "shipping", "risk"}
)
package com.acme.shop.orders;
```

The example's names are valid only when the external modules are recognized with short identifiers `shipping` and `risk`. When full names are enabled or identifiers differ from expectations, adjust the values to match the model.

**`allowedDependencies` does not create external modules and does not make dependency edges appear.** It only sets limits on edges formed by recognized Java references.

## 11. Connection to @ApplicationModuleTest and Integration Testing

`@ApplicationModuleTest` uses the module model to choose the Spring Test context scope, depending on the configured bootstrap mode. Therefore, if an application module is missing from structural sources, determining which components belong to the module and its dependencies may not reflect the design.

Example test in the `orders` module:

```java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleTest {

    @Test
    void moduleContextStarts() {
        // Add business, data, or event assertions according to actual requirements.
    }
}
```

Distinguish three concerns:

| Concern | Primary Mechanism |
| --- | --- |
| Which packages/modules **exist in the model**? | Source detection, `ApplicationModuleSourceFactory`, `ApplicationModules` |
| Does source code **respect architectural boundaries**? | `ApplicationModules.verify()` |
| Does the Spring context **load the right beans** and run business logic properly? | `@ApplicationModuleTest` and integration tests |

Specifically, **contributing a package to `ApplicationModules` does not mean Spring Boot will automatically component-scan beans in that external package**. If `com.vendor.fulfillment.shipping` lies outside `@SpringBootApplication`'s default scan scope, runtime tests may need separate bean scan/import configuration.

Likewise, discovering a module source does not prove event listeners will receive events, transactions will commit, or JPA repositories will work properly with the database. Those scenarios must have dedicated event, data, and integration tests.

## 12. When Should You Use Which Mechanism?

| Scenario | Usually Suitable Mechanism | Reason |
| --- | --- | --- |
| Modules live under the same application root following direct conventions | Default detection | Minimal configuration, easy to read |
| Only recognize annotated packages | `explicitly-annotated` | Intentional module selection |
| Select modules by custom package conventions | `ApplicationModuleDetectionStrategy` | Customizes base package selection |
| A few fixed additional root packages known to the application | `@Modulithic(additionalPackages = ...)` | Concise configuration from the application |
| Build units or plugins supply external roots/packages themselves | `ApplicationModuleSourceFactory` | Contributes sources independently of the main application class |
| Allow other modules to use an API in a sub-package | `@NamedInterface` | Exposes a contract without adding a new module |
| Specify which APIs a module may use | `allowedDependencies` | Constrains outgoing module edges |

Do not use `ApplicationModuleSourceFactory` merely to expose `orders.events` as an API. If `orders.events` is a sub-package of the `orders` module and only holds shared events, **named interface** is the appropriate mechanism; creating an additional module source for it alters the architectural structure in a different way.

## 13. Common Mistakes When Contributing Module Sources

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| External module missing from `ApplicationModules` | Factory not properly registered in `spring.factories` or not on classpath | Check resources path, SPI key, and class name |
| `getRootPackages()` does not yield expected modules | Strategy picks wrong packages or required annotation is missing | Check `getApplicationModuleDetectionStrategy()` and `package-info.java` |
| Listed `getModuleBasePackages()` expecting automatic sub-package scanning | Confused direct module bases with roots to scan | Use `getRootPackages()` with a detection strategy when scanning is needed |
| Two modules share the same logical name | Multiple root packages contain similarly named packages/modules | Inspect identifiers; consider `useFullyQualifiedModuleNames` |
| `verify()` reports no errors between two expected regions | One region is not modeled as a module or excluded by configuration | Confirm nodes with `getModuleForPackage(...)` before verifying |
| Module test lacks Spring beans outside root | Module source affects the model, does not widen component scan automatically | Add appropriate scan/import configuration or test fixtures |
| After adding sources, architectural tests report many new errors | Existing relationships are now recognized as cross-module | Fix APIs, internal packages, dependency direction, or `allowedDependencies` |

### Systematic Diagnostic Workflow

1. Print `ApplicationModules` and inspect which modules exist.
2. Check **root packages**, **detection strategy**, and **module base packages** in the expected configuration.
3. If using a factory, confirm `META-INF/spring.factories` is packaged properly on the classpath.
4. Check module logical names and possible identifier collisions.
5. Call `getModuleForPackage(...)` on packages you intend to protect.
6. Run `verify()` and locate errors in access permissions, allowed lists, or cycles.
7. Run `@ApplicationModuleTest`, event, and DB tests to confirm real runtime behavior.

This order distinguishes **source discovery issues** from **architectural errors in the discovered model**. When a source is missing, editing `allowedDependencies` is usually not the right fix.

## 14. Practice Exercise: Predicting ApplicationModuleSources

Given the structure:

```text
com.example.market
├── MarketApplication.java
├── checkout
│   └── CheckoutOperations.java
└── catalog
    └── CatalogQuery.java

com.example.plugins
├── analytics
│   ├── package-info.java  (@ApplicationModule)
│   └── AnalyticsOperations.java
└── reports
    └── ReportService.java

com.example.legacy
└── LegacyGateway.java
```

And the factory:

```java
package com.example.architecture;

import java.util.List;
import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.ApplicationModuleSourceFactory;

public final class MarketModuleSources
        implements ApplicationModuleSourceFactory {

    @Override
    public List<String> getRootPackages() {
        return List.of("com.example.plugins");
    }

    @Override
    public ApplicationModuleDetectionStrategy getApplicationModuleDetectionStrategy() {
        return ApplicationModuleDetectionStrategy.explicitlyAnnotated();
    }

    @Override
    public List<String> getModuleBasePackages() {
        return List.of("com.example.legacy");
    }
}
```

Assume the factory is properly registered in `META-INF/spring.factories`, all types above are present on the classpath, the project uses default detection for the main application root, and fully qualified module names are not enabled.

**Questions:**

1. Which package is the main application root? What are the two default modules?
2. Which package does `getRootPackages()` return, and which strategy applies there?
3. Inside `com.example.plugins`, why is `analytics` detected while `reports` is not selected?
4. Which module does `getModuleBasePackages()` contribute directly?
5. How many total modules are in the expected model?
6. If `spring.factories` is deleted while keeping the factory class, how does the result change?
7. If `checkout` imports `com.example.legacy.internal.LegacyRepository` and that class is declared `public`, which rule must `verify()` check?
8. If Spring Test fails to load a bean in `com.example.plugins.analytics`, is contributing the module source enough to resolve it?

**Answers and Explanations:**

1. The main root is `com.example.market`; the two default modules are `checkout` and `catalog`.
2. The factory returns `com.example.plugins`, scanned using `ApplicationModuleDetectionStrategy.explicitlyAnnotated()`.
3. `analytics` has `@ApplicationModule` in `package-info.java`. `reports` has no explicit declaration, so that strategy does not select it.
4. `com.example.legacy` is selected directly as a base package without needing to be derived from the `plugins` root.
5. Four modules: `checkout`, `catalog`, `analytics`, and `legacy`, assuming no other configuration or sources.
6. When the factory is not discovered, contributions outside the main root are no longer added through that factory. By assumption, only `checkout` and `catalog` remain.
7. `checkout` is accessing an **internal type of the `legacy` module** under a closed model; Java `public` does not make that type a module public API.
8. Not enough. Module sources serve the architectural model; the Spring Test context may need separate bean scanning/import configuration to load components outside the main package.

**Advanced exercise:** add a `com.example.plugins.checkout` module with `@ApplicationModule`. Check whether its logical name collides with `com.example.market.checkout`, then test `@Modulithic(useFullyQualifiedModuleNames = true)` and adjust identifier assertions in JUnit.

## 15. Checklist When Bringing Module Sources into CI

- [ ] Application root package is accurately identified.
- [ ] Detection strategy selects the right module base packages.
- [ ] For packages outside the root, `additionalPackages` is chosen or an `ApplicationModuleSourceFactory` is appropriately registered.
- [ ] `getRootPackages()` is distinguished from `getModuleBasePackages()`.
- [ ] `spring.factories`, the factory class, and external-root types are on the required classpath.
- [ ] No module identifier collisions; module names are used consistently in `allowedDependencies`.
- [ ] JUnit tests confirm key modules exist via `getModuleByName(...)` or `getModuleForPackage(...)`.
- [ ] `ApplicationModules.of(...).verify()` runs in the CI quality gate.
- [ ] For modules outside the root, Spring context tests verify bean loading independently from structural verification.
- [ ] Event, database, and integration tests continue verifying business behavior, transactions, and module collaboration.

**Remember:** `ApplicationModuleSource` represents **the source package and identifier used to construct an application module**. `ApplicationModuleDetectionStrategy` selects which packages serve as sources; `ApplicationModuleSourceFactory` allows contributing additional external roots or base packages. Only once all relevant modules appear in `ApplicationModules` does `verify()` have the foundation to thoroughly verify boundaries and dependency directions according to the system design.

## References

- [Spring Modulith Reference — Fundamentals: Application Modules and Additional Sources](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — ApplicationModuleSource](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleSource.html)
- [Spring Modulith API — ApplicationModuleSourceFactory](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleSourceFactory.html)
- [Spring Modulith API — ApplicationModuleDetectionStrategy](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDetectionStrategy.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
