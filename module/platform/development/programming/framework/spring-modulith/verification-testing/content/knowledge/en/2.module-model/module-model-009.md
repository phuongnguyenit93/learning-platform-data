# Scanning Packages in a Multi-Module Project

A large Spring Boot application is often divided into multiple **Gradle subprojects** or **Maven modules** to manage source code, dependencies, and builds. For example, ordering lives in the `orders` project, product data in `catalog`, shipping in `shipping`, and the Spring Boot startup class in `app`. When adopting Spring Modulith, an important question arises: **does `ApplicationModules` automatically recognize application modules located across different build projects?**

The answer depends on **the root package, the module detection strategy, and which classes are present on the analysis classpath**. A Maven/Gradle module boundary does not automatically become a Spring Modulith boundary. Conversely, multiple application modules can still live inside the same Maven/Gradle module if packages are organized appropriately.

This lesson belongs to the **Module Model** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. The goal is to set up the right analysis scope before using `ApplicationModules.verify()` to check dependencies, and then combine it with `@ApplicationModuleTest`, event testing, database testing, and CI quality gates.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **build modules** (Maven/Gradle), **Java packages**, and **application modules** (Spring Modulith).
2. Infer which modules are discovered from the application class's package, even when sources span multiple Gradle/Maven projects.
3. Explain why a class on the classpath can still sit **outside the application root package** and not yet be recognized as a module.
4. Use `@Modulithic(additionalPackages = ...)` when you need to analyze an additional package region.
5. Know when to consider `ApplicationModuleSourceFactory` or an explicit detection strategy.
6. Write tests confirming that modules are recognized and verifying architectural dependencies with `verify()`.
7. Distinguish **module discovery** from **component scan**, **JPA entity scan**, and `@ApplicationModuleTest` scope.
8. Place these checks into CI to avoid missing modules or introducing unintended dependencies.

## 2. Three Organizational Layers Not to Conflate

| Organizational Layer | Determined By | Function | Example |
| --- | --- | --- | --- |
| **Build module** | Maven reactor or Gradle multi-project | Compilation, packaging, inter-project dependency management | `:app`, `:orders`, `:catalog` |
| **Java package** | `package ...;` declaration in source | Naming, grouping types, applying Java access control | `com.acme.shop.orders.internal` |
| **Application module** | Spring Modulith and detection strategy | Architectural boundaries, public APIs, internal packages, dependencies | `orders`, `catalog`, `shipping` |

Several valid arrangements exist:

- **One build module, multiple application modules:** a single `app` project containing `orders`, `catalog`, and `shipping` packages.
- **Multiple build modules, multiple application modules:** three separate Gradle subprojects holding Java packages belonging to three different application modules.
- **One build module holding multiple application modules plus helpers:** a `business` subproject containing both `orders` and `catalog` packages; `business` does not automatically appear as an application module.
- **One application module spanning multiple artifacts:** package-wise, multiple classes can contribute to the same module region, though classpath, duplicate classes, and build dependency direction must be managed carefully.

**Practical rule:** to know which modules Spring Modulith recognizes, inspect **actual Java packages and `ApplicationModules` output**, rather than inferring solely from artifact names like `orders.jar` or Gradle project `:orders`.

## 3. Example: Multiple Gradle Subprojects Sharing One Root Package

Suppose the repository has the structure:

```text
shop/
├── settings.gradle.kts
├── build.gradle.kts
├── app/
│   └── src/main/java/com/acme/shop/
│       └── ShopApplication.java
├── catalog/
│   └── src/main/java/com/acme/shop/catalog/
│       ├── CatalogQuery.java
│       └── internal/DefaultCatalogQuery.java
├── orders/
│   └── src/main/java/com/acme/shop/orders/
│       ├── OrderOperations.java
│       ├── events/
│       │   ├── package-info.java
│       │   └── OrderPlaced.java
│       └── internal/DefaultOrderOperations.java
└── shipping/
    └── src/main/java/com/acme/shop/shipping/
        ├── ShippingOperations.java
        └── internal/OrderPlacedListener.java
```

The example's `settings.gradle.kts`:

```kotlin
rootProject.name = "shop"

include(":app", ":catalog", ":orders", ":shipping")
```

Startup class inside the `app` build module:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
}
```

Key observation: even though `ShopApplication` resides in **the `app` build project directory**, its Java package is `com.acme.shop`. Therefore, when using:

```java
ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);
```

Spring Modulith can recognize application modules under `com.acme.shop`, provided the relevant classes are placed on the analysis **classpath** and selected by the detection strategy.

With default configuration, the following three direct sub-packages are base package candidates:

| Package | Gradle Subproject Holding Source | Application Module |
| --- | --- | --- |
| `com.acme.shop.catalog` | `:catalog` | `catalog` |
| `com.acme.shop.orders` | `:orders` | `orders` |
| `com.acme.shop.shipping` | `:shipping` | `shipping` |
| `com.acme.shop.orders.internal` | `:orders` | Still belongs to `orders` |
| `com.acme.shop.orders.events` | `:orders` | Still belongs to `orders` |

Spring Modulith does not require each application module to live in its own Gradle subproject. The default detection mechanism looks at **direct sub-packages under the application root**, regardless of which source directory or JAR on the classpath the `.class` files originate from.

### Two Structural Layers of the Same Application

```mermaid
flowchart TB
    subgraph BUILD["Gradle multi-project (build layer)"]
        APP[":app"]
        ORD[":orders"]
        CAT[":catalog"]
        SHIP[":shipping"]
    end
    subgraph MOD["Spring Modulith (architecture layer)"]
        ROOT["com.acme.shop<br/>application root"]
        MORD["orders"]
        MCAT["catalog"]
        MSHIP["shipping"]
        ROOT --> MORD
        ROOT --> MCAT
        ROOT --> MSHIP
    end
    APP -.->|"contains ShopApplication"| ROOT
    ORD -.->|"contains orders package"| MORD
    CAT -.->|"contains catalog package"| MCAT
    SHIP -.->|"contains shipping package"| MSHIP
```

The dashed lines represent **source code location inside build projects**. They are not runtime dependencies or application-module dependency edges.

## 4. Gradle/Maven Dependencies and Spring Modulith Dependencies

To compile the example, the `app` project can declare dependencies on the business projects:

```kotlin
// app/build.gradle.kts (dependencies excerpt)
dependencies {
    implementation(project(":catalog"))
    implementation(project(":orders"))
    implementation(project(":shipping"))
}
```

If `orders` calls a public interface of `catalog`:

```kotlin
// orders/build.gradle.kts (dependencies excerpt)
dependencies {
    implementation(project(":catalog"))
}
```

If `shipping` listens to an event exposed by `orders`:

```kotlin
// shipping/build.gradle.kts (dependencies excerpt)
dependencies {
    implementation(project(":orders"))
}
```

These `build.gradle.kts` snippets only illustrate **relationships between projects**; an actual build requires Java/Spring plugins, repositories, dependency versions, and project-specific libraries.

At the Spring Modulith application layer, the two edges from business code can be:

```mermaid
flowchart LR
    S["shipping"] -->|"OrderPlaced"| O["orders"]
    O -->|"CatalogQuery"| C["catalog"]
```

Explanation:

- `app` needs the JARs/classes of `orders`, `catalog`, and `shipping` to run and test, yet **build dependencies from `:app` to those projects do not automatically mean there are three application-module edges from a module named `app`**.
- `orders → catalog` appears only when code in the `orders` module actually references a type belonging to `catalog`.
- `shipping → orders` appears only when `shipping` code references `OrderPlaced` or another API of `orders`.
- A Gradle project can declare a dependency on a JAR without using any type in the corresponding module; having the JAR on the classpath **is not enough** to derive a concrete architectural dependency edge.

**Special note on cycles:** Gradle/Maven may already forbid cyclic dependencies between build projects. However, a cycle between **application modules** can still arise when multiple logical modules reside in the same build project, so `ApplicationModules.verify()` remains essential.

## 5. How Does Spring Modulith Scan Classes?

There are two crucial conditions for a code region to be modeled:

1. **Classes can be analyzed:** the corresponding code has been compiled and is present on the classpath used by the test or model-building tool.
2. **Packages fall within the detection scope:** the class's package lies under an appropriate application root, or is added via module source configuration; then the detection strategy selects the right base package.

We can depict the process conceptually:

```mermaid
flowchart TD
    A["Test classpath<br/>classes from multiple projects/JARs"]
    B["Application root package<br/>com.acme.shop"]
    C["Discover selected packages<br/>per module strategy"]
    D["ApplicationModules<br/>catalog, orders, shipping"]
    E["Analyze relationships between Java types"]
    F["verify(): cycles, internal, allowedDependencies"]
    A --> C
    B --> C
    C --> D
    D --> E
    E --> F
```

**Classpath is a necessary condition, not a sufficient one.** A class `com.vendor.payment.Gateway` can already be on `app`'s classpath and still not appear as an application module if the analysis root is only `com.acme.shop`.

Similarly, having the directory `catalog/src/main/java/com/acme/shop/catalog` in the repository does not guarantee a test in `app` sees that class. If `app` has not declared a dependency on `:catalog`, or the test task does not include `catalog`'s compiled output on its classpath, the analysis scope will be incomplete.

### Do Not Confuse Architecture-Scanning Classpath with Spring Component Scan

| Mechanism | What Is It For? | Determined By |
| --- | --- | --- |
| **Spring Modulith module discovery** | Identifies application modules and architectural boundaries | Root packages, detection strategy, classpath, additional module sources |
| **Spring component scan** | Finds beans to instantiate in the `ApplicationContext` | `@ComponentScan` and corresponding Spring configuration |
| **Spring Data repository scan** | Creates repository beans in Spring Data | Repository scanning config and application scope |
| **JPA entity scan** | Identifies managed entities | JPA/entity scanning configuration |
| **Gradle/Maven dependency resolution** | Selects artifacts and compiled classes placed on the classpath | Build files and dependency configuration |

Configuring `@ComponentScan(basePackages = ...)` so Spring loads beans from an external package **does not automatically declare a new application module to Spring Modulith**. Conversely, declaring additional packages for Spring Modulith **does not automatically alter bean scan, JPA entity scan, or repository scan configuration**.

## 6. Java Code Example Creating Cross-Module Dependencies

In the `catalog` project:

```java
// catalog/src/main/java/com/acme/shop/catalog/CatalogQuery.java
package com.acme.shop.catalog;

public interface CatalogQuery {
    boolean available(String sku, int quantity);
}
```

In the `orders` project:

```java
// orders/src/main/java/com/acme/shop/orders/OrderOperations.java
package com.acme.shop.orders;

public interface OrderOperations {
    void place(String sku, int quantity);
}
```

```java
// orders/src/main/java/com/acme/shop/orders/internal/DefaultOrderOperations.java
package com.acme.shop.orders.internal;

import com.acme.shop.catalog.CatalogQuery;
import com.acme.shop.orders.OrderOperations;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderOperations implements OrderOperations {

    private final CatalogQuery catalog;

    DefaultOrderOperations(CatalogQuery catalog) {
        this.catalog = catalog;
    }

    @Override
    public void place(String sku, int quantity) {
        if (!catalog.available(sku, quantity)) {
            throw new IllegalStateException("Out of stock");
        }
        // Order saving logic omitted to focus on boundaries.
    }
}
```

In the `shipping` project, suppose a listener references `orders`'s exposed event:

```java
// orders/src/main/java/com/acme/shop/orders/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.shop.orders.events;
```

```java
// orders/src/main/java/com/acme/shop/orders/events/OrderPlaced.java
package com.acme.shop.orders.events;

public record OrderPlaced(String orderId) {
}
```

```java
// shipping/src/main/java/com/acme/shop/shipping/internal/OrderPlacedListener.java
package com.acme.shop.shipping.internal;

import com.acme.shop.orders.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderPlacedListener {

    @EventListener
    void handle(OrderPlaced event) {
        // Example: schedule delivery when the order is created.
    }
}
```

The module graph derived from these references **does not depend on subproject directory names**:

- `DefaultOrderOperations` belongs to `com.acme.shop.orders.internal`, hence belongs to the `orders` module.
- `CatalogQuery` belongs to `catalog`; the reference from `orders` creates the edge `orders → catalog`.
- `OrderPlacedListener` belongs to `shipping`; the `OrderPlaced` parameter owned by `orders` creates the edge `shipping → orders`.
- The event flows from publisher `orders` to listener `shipping` at runtime, yet in code, the listener in `shipping` depends on `orders`'s event type.

## 7. When a Subproject's Package Lies Outside the Application Root

Adjust the layout slightly:

```text
shop/
├── app/src/main/java/com/acme/shop/ShopApplication.java
├── orders/src/main/java/com/acme/shop/orders/...
└── external-shipping/
    └── src/main/java/com/vendor/fulfillment/
        └── shipping/
            ├── ShippingPort.java
            └── internal/ShippingAdapter.java
```

Suppose `app` declares:

```kotlin
dependencies {
    implementation(project(":orders"))
    implementation(project(":external-shipping"))
}
```

This puts `external-shipping`'s classes onto the classpath. However, the Java package `com.vendor.fulfillment.shipping` lies **outside** the `com.acme.shop` root. Under default detection from `ShopApplication` alone, it **does not automatically become an application module**.

If you want Spring Modulith to verify boundaries of the external region, declare an additional application root:

```java
package com.acme.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.modulith.Modulithic;

@SpringBootApplication
@Modulithic(additionalPackages = "com.vendor.fulfillment")
public class ShopApplication {
}
```

Here, `com.vendor.fulfillment` is an **additional detection root**; with the default strategy, its direct sub-package `com.vendor.fulfillment.shipping` can become the `shipping` application module.

**Do not confuse:** declaring an additional root `com.vendor.fulfillment` differs from specifying `com.vendor.fulfillment.shipping` directly as a module's base package. If the root is misconfigured, the default strategy may look for sub-packages **under** `shipping` instead of picking `shipping` as the intended module.

### Multiple Roots Do Not Guarantee Unique Module Names

Suppose the application already has:

```text
com.acme.shop.shipping
com.vendor.fulfillment.shipping
```

If both are selected as modules and both carry the short identifier `shipping`, there is a risk of name collision. Inspect the exact identifiers derived by Spring Modulith and configure appropriate names. In multi-root models, Spring Modulith supports opting into fully qualified module names:

```java
@org.springframework.modulith.Modulithic(
        additionalPackages = "com.vendor.fulfillment",
        useFullyQualifiedModuleNames = true
)
@org.springframework.boot.autoconfigure.SpringBootApplication
public class ShopApplication {
}
```

The snippet above is an **alternative configuration option** for `ShopApplication`; do not create two application classes with the same name. When using full names, module strings in `getModuleByName(...)` and `allowedDependencies` must match the actual identifiers.

## 8. When Do You Need ApplicationModuleSourceFactory?

`@Modulithic(additionalPackages = ...)` works well when the main application class knows the roots to detect in advance. In a multi-artifact system, sometimes a build unit or plugin wants to **contribute its own packages** to the model without forcing `app` to update annotations whenever a new plugin is added.

Spring Modulith supports `ApplicationModuleSourceFactory` to contribute:

- **Additional root packages** where the detection strategy should be applied.
- **Specific module base packages** selected directly.
- A custom detection strategy for roots supplied by the factory, when needed.

Factories are advertised via the `META-INF/spring.factories` mechanism with the key `org.springframework.modulith.core.ApplicationModuleSourceFactory`. This mechanism is useful when multiple build units independently contribute structural sources.

### Comparing Three Options

| Need | Suitable Mechanism | What to Watch For |
| --- | --- | --- |
| All code lives under `com.acme.shop` | Default detection from `ShopApplication` | Ensure subprojects are on the classpath |
| Code outside root; application knows the roots | `@Modulithic(additionalPackages = ...)` | Supplies **roots to scan** |
| Artifact/plugin contributes its own roots or base packages | `ApplicationModuleSourceFactory` | Factory and resources must be on the classpath |
| Detect only annotated packages | `spring.modulith.detection-strategy=explicitly-annotated` | Requires matching `@ApplicationModule` annotations |
| Sub-package only needs to be exposed as an API | `@NamedInterface` | Does not create a new application module |

**Do not use `ApplicationModuleSourceFactory` solely to publish event types in `orders.events`.** That is part of the `orders` module's API; a named interface is more appropriate.

## 9. Be Careful Choosing Detection Strategies in Multi-Project Builds

A multi-project repository may contain several technical packages under the same root:

```text
com.acme.shop
├── ShopApplication
├── orders
├── catalog
├── shipping
├── generated
└── bootstrap
```

With the default strategy, direct sub-packages with matching classes can become module candidates, including `generated` or `bootstrap` if placed under the root like that. This may differ from the intention of "only three business modules".

You can consider:

1. **Reorganizing packages** so bootstrap classes, generated code, or shared configuration align with their actual role and scope.
2. Using the **explicit detection** strategy if the team wants to annotate application modules deliberately.
3. Customizing `ApplicationModuleDetectionStrategy` when complex, well-controlled detection rules are required.

Example of explicit declaration on a module's base package:

```java
// orders/src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.orders;
```

Combined with configuration:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

When changing strategies, **re-run the module discovery tests**. If a module is no longer recognized, boundary rules meant to govern it may silently be skipped.

### One Subproject Can Contain Two Application Modules

For example:

```text
business/src/main/java/com/acme/shop/
├── orders/...
└── invoicing/...
```

The two packages `orders` and `invoicing` can still be **two distinct application modules** despite residing in the same `:business` Gradle project. Therefore, check logic at **the package level**, rather than assuming "one Gradle project = one Spring Modulith module".

## 10. Verifying Package Scan Results with JUnit

In the example of three Gradle subprojects sharing root `com.acme.shop`, create a test in the `app` project:

```text
app/src/test/java/com/acme/shop/ArchitectureModelTest.java
```

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ArchitectureModelTest {

    private final ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    @Test
    void discoversModulesAcrossBuildProjects() {
        assertTrue(modules.getModuleByName("catalog").isPresent());
        assertTrue(modules.getModuleByName("orders").isPresent());
        assertTrue(modules.getModuleByName("shipping").isPresent());
    }

    @Test
    void recognizesOwningModuleOfNestedPackage() {
        assertTrue(modules.getModuleForPackage(
                "com.acme.shop.orders.internal").isPresent());
    }

    @Test
    void rejectsInvalidCrossModuleDependencies() {
        modules.verify();
    }
}
```

Here, `discoversModulesAcrossBuildProjects()` protects **completeness of the model**, while `rejectsInvalidCrossModuleDependencies()` protects **the quality of relationships between discovered modules**.

If you only run `verify()` and omit assertions on the expected set of modules, a configuration change causing a module to disappear from scope can leave verification covering less of the system. Thus, asserting that expected modules exist is a valuable addition to the quality gate.

### Checking Modules Outside the Root

If `com.vendor.fulfillment` was added to detection roots, check by package rather than guessing the logical name:

```java
@Test
void includesExternalShippingModule() {
    ApplicationModules modules =
            ApplicationModules.of(ShopApplication.class);

    assertTrue(modules.getModuleForPackage(
            "com.vendor.fulfillment.shipping").isPresent());
}
```

This test snippet illustrates **an additional method** inside an appropriate test class, not a standalone complete Java file. It passes only if the external package's classes are on the classpath and the additional root is configured accurately.

## 11. From Module Discovery to Protecting Dependency Direction

Suppose `orders` is allowed to depend on `catalog`'s default API, while `shipping` may only reference `orders`'s event named interface. You can declare:

```java
// orders/src/main/java/com/acme/shop/orders/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "catalog"
)
package com.acme.shop.orders;
```

```java
// shipping/src/main/java/com/acme/shop/shipping/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders :: events"
)
package com.acme.shop.shipping;
```

`ApplicationModules.verify()` uses the model to check structural rule groups, including:

| Violation Type | Example in Multi-Project | Reason |
| --- | --- | --- |
| Accessing internal package | `orders` imports `catalog.internal.DefaultCatalogQuery` | Target type belongs to `catalog`'s internals |
| Dependency outside `allowedDependencies` | `orders` imports `shipping.ShippingOperations` | `orders` is only allowed to depend on `catalog` |
| Wrong named interface usage | `shipping` imports `orders.OrderOperations` despite only having `orders :: events` | Source module is not allowed to use `orders`'s default API |
| Cycle between application modules | `orders → catalog → orders` | Cyclic dependency in the architectural model |

**A build module compiling does not guarantee its imports are architecturally valid.** In some cases, Gradle/Maven itself blocks cycles between projects early. In other cases, `verify()` still detects package/module-level violations that the build tool does not distinguish.

### Where Are Dependencies Discovered From?

Spring Modulith performs structural analysis based on Java types, such as a constructor in `orders` accepting `CatalogQuery` from `catalog`. It does not automatically create an `orders → catalog` edge merely because `orders/build.gradle.kts` depends on `:catalog`. Build dependencies make types available to the compiler; **actual references in code** provide the data for analyzing module dependency direction.

Conversely, a dependency appearing only dynamically via reflection, string class names, or runtime configuration may not be fully captured by static type relationships. Therefore, integration tests are still needed to confirm actual runtime flows.

## 12. Role of @ApplicationModuleTest in a Multi-Module Project

Architectural verification and module-level integration testing address two different questions.

```java
package com.acme.shop.orders;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrdersModuleIntegrationTest {

    @Test
    void loadsOrdersModuleContext() {
        // Add business test cases once beans, fixtures, and data are ready.
    }
}
```

In a multi-project build, integration tests for `orders` can live in a source set with sufficient application bootstrap info, such as `app/src/test/java/com/acme/shop/orders`, or organize dedicated test fixtures per build conventions. **The test's source set location and the test's Java package are two distinct factors.**

`@ApplicationModuleTest` uses the module model to determine the module scope to boot. If `orders` depends on `catalog.CatalogQuery`, depending on bootstrap mode and bean creation, the test may need to mock that contract or load additional dependent modules. Discovering both modules in `ApplicationModules` **does not guarantee all dependent beans are automatically present in a scoped test context**.

### Event and Database Testing

| Concern | What to Check? | How Does It Relate to Package Scanning? |
| --- | --- | --- |
| **Event architecture** | Listeners reference only events in public APIs / named interfaces | Consumers and publishers must be recognized under the right modules |
| **Event behavior** | Events are emitted, listeners invoked, errors/retries handled properly | Spring context must load listener and publisher, independent of module discovery |
| **Data** | Transactions, repositories, entity mappings, and queries work properly | May require JPA/repository scan configuration beyond defaults |
| **Integration testing** | Modules collaborate properly per business logic | Classpath and test bootstrap must include necessary parts |

For example, adding `com.vendor.fulfillment.shipping` to Spring Modulith's root list enables **architectural boundary analysis** for the external module. Yet if Spring Boot does not component-scan beans in that package, `@ApplicationModuleTest` or integration tests can still miss beans. In that case, adjust Spring context/scan configuration for runtime needs.

## 13. CI Quality Gates in Multi-Project Builds

A CI job should check at least two things:

1. **The expected set of application modules is completely discovered** across relevant Gradle/Maven projects.
2. **All modeled dependencies comply with architectural rules** via `verify()`.

Example CI flow:

```mermaid
flowchart TD
    A["Check out multi-project source"]
    B["Resolve dependencies + compile relevant projects"]
    C["Run ArchitectureModelTest in :app"]
    D{"All expected modules?"}
    E{"verify() passes?"}
    F["Run module / event / DB tests"]
    G["Quality gate PASS"]
    H["Quality gate FAIL"]
    A --> B --> C --> D
    D -->|"No"| H
    D -->|"Yes"| E
    E -->|"No"| H
    E -->|"Yes"| F
    F -->|"Pass"| G
    F -->|"Fail"| H
```

Illustrative Gradle commands from the root directory:

```bash
# Run the application's tests - where ArchitectureModelTest resides:
./gradlew :app:test

# Or run tests across all subprojects when CI requires it:
./gradlew test
```

With Maven multi-module builds, the principle is equivalent: tests must run in the module containing `ShopApplication` with the full dependencies/classpath, or across the whole reactor with required modules. Exact Maven commands depend on how the aggregator and test lifecycle are organized.

> **Note:** the commands above are examples for projects with configured builds. Gradle, Maven, and integration tests are not executed while authoring this lesson.

If `app` lacks `:shipping`'s compiled classes on its test classpath, an architectural test may fail to recognize `shipping`. Having a `getModuleByName("shipping")` assertion causes CI to catch this early.

## 14. Common Mistakes

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| `:catalog` exists in the repository yet `ApplicationModules` misses `catalog` | `app` lacks `catalog`'s compiled output/JAR on the classpath, or the package lies outside the root | Check build dependencies and Java packages |
| Module in `com.vendor.shipping` does not appear | Outside `com.acme.shop` | Declare an additional root or `ApplicationModuleSourceFactory` |
| Package `bootstrap` unexpectedly appears as a module | `bootstrap` is a direct sub-package inside the default region | Reorganize packages or choose explicit detection |
| `@ComponentScan` finds beans yet Modulith misses the module | Component scan and module discovery are independent | Check application root and module sources |
| Modulith recognizes the external module yet runtime lacks beans | Architectural root is open, but Spring bean scan is not configured to match | Configure Spring context/imports and test bootstrap |
| Two modules share the same identifier from two roots | Short names collide | Identify actual identifiers; consider fully qualified names |
| `:app:test` still PASSES despite missing a business project | Test only calls `verify()` without asserting the expected module set | Add assertions confirming mandatory modules |
| Cyclic dependency error between Gradle projects | Build projects reference each other in a cycle | Fix the build graph; also re-evaluate the application graph |
| Internal access error despite successful build | Java compiler allows `public` types; Spring Modulith does not treat them as API | Use valid exposed interfaces / named interfaces |

### Short Diagnostic Workflow

1. Confirm the **actual package** of `ShopApplication`.
2. Check whether classes of subprojects needing analysis are on `app`'s **test classpath**.
3. Build `ApplicationModules.of(ShopApplication.class)` and print recognized modules.
4. Inspect out-of-root packages, detection strategies, and module identifiers.
5. Use `getModuleByName(...)` or `getModuleForPackage(...)` to confirm each mandatory module.
6. Run `verify()`; if it fails, inspect the source type, target type, and dependency direction.
7. Run Spring context, event, and database tests to ensure runtime behavior is right.

## 15. Practice Exercise: Predicting Which Modules Get Scanned

Given the multi-project build:

```text
market/
├── settings.gradle.kts
├── application/
│   └── src/main/java/com/example/market/MarketApplication.java
├── checkout/
│   └── src/main/java/com/example/market/checkout/
│       ├── CheckoutOperations.java
│       └── internal/CheckoutService.java
├── pricing/
│   └── src/main/java/com/example/market/pricing/
│       ├── PriceQuote.java
│       └── internal/PriceCalculator.java
├── reporting/
│   └── src/main/java/com/example/reports/
│       └── analytics/AnalyticsOperations.java
└── logistics/
    └── src/main/java/com/vendor/logistics/
        └── delivery/DeliveryGateway.java
```

Assumptions:

- `MarketApplication` declares `package com.example.market;` and carries `@SpringBootApplication`.
- The `:application` project depends on all four business projects; all classes are present on the test classpath.
- Default detection strategy is used, with no `@Modulithic(additionalPackages = ...)` and no factory yet.
- `CheckoutService` references `pricing.PriceQuote`.

**Questions:**

1. Initially, which application modules is `ApplicationModules.of(MarketApplication.class)` expected to detect? Why?
2. Why do packages from `:reporting` and `:logistics` not appear automatically, even though they are on the classpath?
3. Does the build dependency from `:application` to `:checkout` mean an application module named `application` depends on `checkout`?
4. Declare additional roots to detect `com.example.reports.analytics` and `com.vendor.logistics.delivery`.
5. With default detection at additional roots, which **root packages** should be passed to `additionalPackages`?
6. If `CheckoutService` references `pricing.PriceQuote`, what is the direction of the logical dependency edge?
7. If `pricing.internal.PriceCalculator` is declared `public` and `checkout` imports it directly, what error must `verify()` detect?
8. Why should CI include both a test confirming the module set and a `verify()` test?

**Suggested Answers:**

1. `checkout` and `pricing`, because they are the two direct sub-packages under `com.example.market` containing analyzed classes.
2. `com.example.reports` and `com.vendor.logistics` do not lie under `com.example.market`; being on the classpath does not change the detection root automatically.
3. No. `:application → :checkout` is a build dependency; Spring Modulith analyzes dependencies between **Java types belonging to selected application modules**.
4. You can use `@Modulithic(additionalPackages = {"com.example.reports", "com.vendor.logistics"})` on `MarketApplication`; these roots provide direct sub-packages `analytics` and `delivery`.
5. `com.example.reports` and `com.vendor.logistics` themselves are the roots to scan in this example; passing `com.example.reports.analytics` directly under the default strategy would make the framework look for sub-packages beneath `analytics` rather than selecting `analytics` as a module.
6. `checkout → pricing`, because `CheckoutService` belongs to `checkout` and `PriceQuote` belongs to `pricing`.
7. An **internal type access** violation against the `pricing` module; Java `public` does not automatically expose a Spring Modulith API.
8. Module discovery tests prevent **losing analysis scope**; `verify()` prevents **invalid dependencies within the discovered scope**. The two tests protect against two different risks.

**Advanced exercise:** add a `com.example.market.reporting` package inside the `:reporting` project. Predict whether it gets detected by default and how that interacts if `com.example.reports.analytics` is also a module. Check for identifier collision risks or overlapping business responsibilities between the two modules.

## 16. Checklist Before Integrating into CI

- [ ] The Spring Boot startup class's package sits in the expected location.
- [ ] Projects containing application modules are compiled and present on the verification test's classpath.
- [ ] **Gradle/Maven project** boundaries are distinguished from **application module** boundaries based on packages.
- [ ] Packages outside the application root are declared using an appropriate mechanism.
- [ ] Module identifiers and `allowedDependencies` lists use the exact names in the actual model.
- [ ] A JUnit test confirms all mandatory modules are recognized.
- [ ] A JUnit test calling `ApplicationModules.of(...).verify()` runs in CI.
- [ ] No direct imports into `internal` types from other modules and no unintended cycles exist.
- [ ] `@ApplicationModuleTest` tests bootstrap with properly scoped dependent beans/mocks.
- [ ] Event, repository, transaction, and integration tests continue validating runtime behavior.

**Remember:** In a multi-module Maven/Gradle project, Spring Modulith discovers structure through **Java packages, the classpath, and module discovery sources**, not directly from build artifact names. Packages outside the application root must be additionally declared if you want their boundaries verified. Combining **a test on the discovered module set** with **`ApplicationModules.verify()`** builds a solid quality gate that prevents both missing analysis scope and invalid architectural dependencies.

## References

- [Spring Modulith — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith API — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — ApplicationModuleSourceFactory](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleSourceFactory.html)
- [Gradle — Multi-Project Builds](https://docs.gradle.org/current/userguide/multi_project_builds.html)
