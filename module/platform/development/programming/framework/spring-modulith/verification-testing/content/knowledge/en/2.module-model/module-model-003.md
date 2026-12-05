# JavaPackage and How Module Roots Are Derived

When verifying the architecture of a Spring Modulith application, we need to determine accurately **which package a module starts at**, which classes belong to that module, and whether sub-packages are treated as separate modules. Spring Modulith uses `JavaPackage` during code analysis to model package structure, and then determines the **base packages** of application modules.

This lesson belongs to the **Module Model** chapter of **SPRING_MODULITH_VERIFICATION_TESTING**. Understanding how module roots are derived helps you use `ApplicationModules.verify()` with the right scope, explain why `@ApplicationModuleTest` initializes a specific group of components, and design CI quality gates that catch invalid dependencies before regressions occur in event, database, or integration tests.

## 1. What Is JavaPackage?

`org.springframework.modulith.core.JavaPackage` is **the class representing a Java package in Spring Modulith's code analysis model**. It provides information about the package name, sub-packages, and Java types within the represented scope. Spring Modulith builds this model with the help of **ArchUnit** to infer boundaries and dependency relationships.

Do not confuse `JavaPackage` with other familiar concepts:

| Concept | Role | Difference |
| --- | --- | --- |
| Package name in Java code | Declares a namespace with `package com.acme.store.order;` | An identifier string for Java types |
| `java.lang.Package` | Package metadata provided by the JVM at runtime | Not a package tree model for architectural verification |
| `org.springframework.modulith.core.JavaPackage` | Model of packages, types, and sub-packages analyzed by Spring Modulith | Used to select module roots and inspect source code scope |
| `ApplicationModule` | A business module, with identity, API, internal parts, and dependencies | Uses a `JavaPackage` as the module's base package |
| `ApplicationModules` | Collection of `ApplicationModule`s along with the analyzed root packages | Provides query APIs and `verify()` |

**A `JavaPackage` does not automatically equal an `ApplicationModule`.** Even as the same `JavaPackage` type, `com.acme.store` can be the **application root**, `com.acme.store.order` the **module base**, and `com.acme.store.order.internal` an **internal package of the module**.

### Which "Root" Is It?

In documentation and source code, at least three uses of the word *root* commonly appear:

1. **Source root:** a build tool directory, such as `src/main/java`. This is a file location, **not** a Java package name.
2. **Application root package:** the package of the Spring Boot application class used as the starting point for module detection, such as `com.acme.store`.
3. **Module base package (module root):** the package selected as the starting boundary of an application module, such as `com.acme.store.order`.

Within this lesson, **"deriving module roots"** means finding **module base packages** from one or more **application root packages**.

## 2. Full Example: From the Application Class to Three Modules

Suppose an e-commerce application is organized as follows:

```text
src/main/java/
└── com/acme/store/
    ├── StoreApplication.java
    ├── order/
    │   ├── OrderOperations.java
    │   ├── OrderId.java
    │   └── internal/
    │       ├── DefaultOrderOperations.java
    │       └── persistence/
    │           └── OrderRepository.java
    ├── inventory/
    │   ├── InventoryQuery.java
    │   ├── events/
    │   │   └── StockChanged.java
    │   └── internal/
    │       └── DefaultInventoryQuery.java
    └── billing/
        ├── BillingOperations.java
        └── internal/
            └── InvoiceService.java
```

The application class resides in package `com.acme.store`:

```java
package com.acme.store;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {
}
```

Building the model:

```java
package com.acme.store;

import org.springframework.modulith.core.ApplicationModules;

public class InspectModuleModel {

    public static void main(String[] args) {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        modules.forEach(System.out::println);
    }
}
```

With the **default detection strategy**, Spring Modulith:

1. Identifies `StoreApplication`'s package as `com.acme.store`.
2. Treats **direct sub-packages** of `com.acme.store` as module root candidates.
3. Creates three logical application modules—`order`, `inventory`, and `billing`—corresponding to the three roots `com.acme.store.order`, `com.acme.store.inventory`, and `com.acme.store.billing`.
4. Treats deeper packages such as `order.internal.persistence` or `inventory.events` as part of the parent module by default.

```mermaid
flowchart TB
    SRC["Source root: src/main/java"]
    APP["Application root: com.acme.store"]
    OR["Module base: com.acme.store.order"]
    IN["Module base: com.acme.store.inventory"]
    BI["Module base: com.acme.store.billing"]
    OINT["order.internal<br/>order.internal.persistence"]
    IINT["inventory.events<br/>inventory.internal"]
    BINT["billing.internal"]
    SRC -.->|"contains Java code"| APP
    APP -->|"direct sub-package"| OR
    APP -->|"direct sub-package"| IN
    APP -->|"direct sub-package"| BI
    OR -->|"packages in the same module"| OINT
    IN -->|"packages in the same module"| IINT
    BI -->|"packages in the same module"| BINT
```

**Note:** the arrows in the diagram represent **package location** relationships, not dependency directions between modules. The architectural dependency graph is formed only when a type in one module references a type in another module.

## 3. Default Rule for Deriving Module Roots

Let:

- `R` be the application root package: `com.acme.store`.
- `D(R)` be the set of **direct** sub-packages of `R`.
- `B` be the set of selected module base packages.

Under default configuration:

```text
R = com.acme.store

D(R) = {
  com.acme.store.order,
  com.acme.store.inventory,
  com.acme.store.billing
}

B = D(R)
```

We do not turn sub-packages at **every depth** into independent modules. For example:

```text
com.acme.store.order                  -> base package of order
com.acme.store.order.internal         -> belongs to module order
com.acme.store.order.internal.persistence -> still belongs to module order
```

When there is no special configuration, which module a type belongs to is determined by package boundaries:

```text
com.acme.store.order.OrderOperations
    -> order

com.acme.store.order.internal.OrderEntity
    -> order

com.acme.store.inventory.InventoryQuery
    -> inventory
```

In principle, **package name segments** (separated by dots) must match, avoiding arbitrary string-prefix matching. For instance, `com.acme.store.ordering` is **not** a sub-package of `com.acme.store.order` merely because both start with the letters "order".

### Do Not Confuse "Discovered Package" with "Spring-Scanned Package"

`@SpringBootApplication` typically brings in component scanning. However, **Spring component scan** and **Spring Modulith module discovery** are two mechanisms serving two different purposes:

- Component scan determines which beans are discovered to be registered in the Spring context.
- Module discovery determines which **source code regions** become application modules for structural verification.

A `record`, JPA entity, utility class, or interface can belong to a module even if it is **not** a Spring bean. Conversely, adjusting `scanBasePackages` to find additional Spring beans **does not implicitly change** the application root package or module base packages used by `ApplicationModules.of(StoreApplication.class)`.

## 4. JavaPackage APIs You Should Know

The APIs below belong to `org.springframework.modulith.core.JavaPackage`. Several methods return objects or collections related to **ArchUnit**'s type (`JavaClass`), rather than simply returning reflection `java.lang.Class<?>`.

| Method | Purpose | Example Result |
| --- | --- | --- |
| `getName()` | Full package name | `com.acme.store.order` |
| `getLocalName()` | Last segment of the package name | `order` |
| `getDirectSubPackages()` | Set of direct sub-packages | `order.internal` from `order` |
| `getTrailingName(child)` | Relative name part of a sub-package | `internal.persistence` relative to `order` |
| `getClasses()` | Java types within the represented `JavaPackage` scope | May include types in sub-packages depending on how the scope was created |
| `stream()` | Streams `JavaClass` instances within the object's scope | Inspect the list of analyzed types |
| `getExposedClasses()` | `public` Java types within the scope under inspection | Does not itself decide API rules at the application module level |
| `toSingle()` | Narrows the object to the base package alone, without sub-packages | Useful when inspecting only root-level types |

**Warning about `getExposedClasses()`:** "exposed" in the context of `JavaPackage` filters `public` types within the represented package scope. That **is not equivalent** to allowing that class to be called from any application module. Module API rules also depend on the **base package**, **named interfaces**, and module type (closed/open).

At the same time, distinguish:

- `JavaPackage.getDirectSubPackages()`: inspects package structure.
- `ApplicationModule.getBasePackage()`: inspects the package **chosen as the root of a specific module**.
- `ApplicationModules.getRootPackages()`: inspects **the application roots** used when detecting the set of modules.

## 5. Reading Application Roots and Module Roots in Java Code

Spring Modulith from **1.4 onward** provides `ApplicationModules.getRootPackages()`. The following example illustrates looking up application roots and module roots once the model has been built:

```java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.JavaPackage;

import java.util.Set;
import java.util.stream.Collectors;

import static org.junit.jupiter.api.Assertions.*;

class PackageModelTest {

    @Test
    void derivesModuleBasePackagesFromApplicationRoot() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        // Identify the application root that Spring Modulith is analyzing.
        JavaPackage root = modules.getRootPackages().stream()
                .filter(pkg -> pkg.getName().equals("com.acme.store"))
                .findFirst()
                .orElseThrow();

        Set<String> directChildren = root.getDirectSubPackages().stream()
                .map(JavaPackage::getLocalName)
                .collect(Collectors.toSet());

        assertTrue(directChildren.containsAll(
                Set.of("order", "inventory", "billing")));

        // Identify the package actually selected as the base of the order module.
        ApplicationModule order =
                modules.getModuleByName("order").orElseThrow();

        assertEquals("com.acme.store.order",
                order.getBasePackage().getName());
        assertEquals("order",
                order.getBasePackage().getLocalName());
    }

    @Test
    void mapsNestedPackagesBackToOwningModule() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        ApplicationModule owner = modules
                .getModuleForPackage("com.acme.store.order.internal.persistence")
                .orElseThrow();

        assertEquals("com.acme.store.order",
                owner.getBasePackage().getName());
    }
}
```

These assertions are **examples based on the package structure shown above**; they will not run until the corresponding classes are created in the project. The goal is to confirm that **the model recognizes the right package regions**, not yet to assert that every dependency direction between modules is valid.

If using an older Spring Modulith version without `getRootPackages()`, you can still inspect the discovered modules with `ApplicationModules.of(...).forEach(...)` and retrieve each module's root via `getBasePackage()`. Use the API set matching the version managed in your project.

### Useful Query Methods on ApplicationModules

| Method | Answers the Question |
| --- | --- |
| `ApplicationModules.of(StoreApplication.class)` | "From this application class, which modules are recognized?" |
| `ApplicationModules.of("com.acme.store")` | "If specifying a root package name, which modules make up the model?" |
| `getRootPackages()` | "Which application roots are being analyzed?" |
| `getModuleByName("order")` | "Is there a module with logical name `order`?" |
| `getModuleForPackage("com.acme.store.order.internal")` | "Which module does this package belong to?" |
| `getModuleByType(SomeType.class)` | "Which module does this Java type belong to?" |
| `getBasePackage()` on `ApplicationModule` | "Where does the starting package boundary of this module lie?" |

In applications configured with additional root packages, **`getRootPackages()` can return multiple packages**. Therefore, do not assume `getRootPackages().get(0)` is always the sole root.

## 6. Module Roots Determine the API and Internal Parts

For the `order` module:

```text
com.acme.store.order
├── OrderOperations.java                   (public, in base package)
├── OrderId.java                           (public, in base package)
└── internal
    ├── DefaultOrderOperations.java        (internal implementation)
    └── persistence
        └── OrderRepository.java           (internal implementation)
```

Under the default **closed** module model:

1. `public` types in the **base package** are the default exposed API members.
2. Types in **sub-packages** are internal by default, even when Java requires declaring them `public` for other packages **within the same module** to use them.
3. Other modules may reference only valid APIs of `order`, unless open configuration or additional API declarations apply.

For example, `billing` calling `order.OrderOperations` is a reference to an API in the base package. But `billing` calling `order.internal.persistence.OrderRepository` is a cross-boundary dependency on an internal component, which `verify()` can detect even if Java compiles it.

**A sub-package named `api` is not automatically an API.** If a module's contract is placed in `order.api`, you must configure a named interface or place exposed types directly in `order`. Simply changing a package name is not enough to alter Spring Modulith's exposure rules.

### Named Interfaces Do Not Change the Module Root

For instance, to share the `StockChanged` event of the `inventory` module:

```java
// com/acme/store/inventory/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.acme.store.inventory.events;
```

The `inventory.events` region is now published as a **named interface** of the `inventory` module; it does **not** become a fourth module. The root of `inventory` remains `com.acme.store.inventory`. Other modules are only permitted to depend on this API part if existing dependency constraints allow it, such as referencing the `inventory :: events` named interface in `allowedDependencies`.

## 7. When Does Module Root Derivation Change?

The rule "a direct sub-package of the application root is a module" is only the **default strategy**. There are valid ways to customize it:

| Configuration | Effect on Determining Module Base Packages |
| --- | --- |
| Default | Selects direct sub-packages of the application root |
| `spring.modulith.detection-strategy=explicitly-annotated` | Selects packages explicitly declared as modules under this strategy |
| Custom `ApplicationModuleDetectionStrategy` | Selects module base packages according to the project's custom rules |
| `@Modulithic(additionalPackages = ...)` | Adds another **application root package** for running module detection |
| Nested application module (Spring Modulith 1.3+) | Allows declaring a sub-package as a nested module |
| `@NamedInterface` | Exposes an API portion inside a module; does **not** create a new module base package |
| Open application module | Relaxes internal encapsulation rules; does **not** change the base package |

### Selecting Module Roots with a Custom Strategy

In a project, a `shared` package alongside `order`, `inventory`, and `billing` might merely be a widely used utility area. If a custom detection strategy is needed, Spring Modulith provides the `ApplicationModuleDetectionStrategy` interface taking the application root's `JavaPackage` as input:

```java
package com.acme.store;

import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;
import java.util.stream.Stream;

public class BusinessModuleDetection
        implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return rootPackage.getDirectSubPackages().stream()
                .filter(pkg -> !pkg.getLocalName().equals("shared"));
    }
}
```

And configure Spring Modulith to use it:

```properties
spring.modulith.detection-strategy=com.acme.store.BusinessModuleDetection
```

When Spring Modulith calls `getModuleBasePackages(rootPackage)`, the result is the `JavaPackage` instances **chosen as module roots**. The example code skips `shared`; this decision has an architectural consequence: types in `shared` may fall outside the boundary checks between the discovered application modules. Hence, detection strategies must be designed and tested carefully.

If a project only needs the default detection strategy, **there is no need to create a custom strategy**. Custom configuration is shown here to clarify the link between `JavaPackage` and the module base package selection step.

### When a Package Has the @ApplicationModule Annotation

When using the `explicitly-annotated` strategy, the package must be explicitly declared:

```java
// com/acme/store/order/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.store.order;
```

This is a basic example of metadata at the base package. Keep in mind:

- Under **default** detection, `@ApplicationModule` is not required for every direct sub-package.
- When switching to **explicit** detection, modules not properly annotated may no longer be detected as before.
- When **nested modules** exist, you cannot infer ownership of a type simply by "taking the outermost module" in the package tree; use the query API on the built model instead.

### When Adding Application Root Packages

Suppose an application has two large source regions:

```text
com.acme.store
├── StoreApplication
├── order
└── inventory

com.acme.backoffice
├── reporting
└── auditing
```

If you only build the model from `com.acme.store` by default, `com.acme.backoffice` does not lie under this root. You can declare an additional application root via `@Modulithic(additionalPackages = "com.acme.backoffice")` on the appropriate application class. The detection mechanism is then also applied to the additionally configured packages; `getRootPackages()` helps observe the actual roots.

**Adding an application root differs from declaring a single extra module**: an additional root is a **starting point for detection**, while each module is selected by the detection strategy applied to that starting point.

## 8. Connection to Boundary Verification and @ApplicationModuleTest

Once base packages are known, Spring Modulith can determine which module a type belongs to and then derive inter-module dependency edges.

For example, `DefaultOrderOperations` resides in `order.internal` and references `InventoryQuery` in `inventory`:

```java
// com/acme/store/order/internal/DefaultOrderOperations.java
package com.acme.store.order.internal;

import com.acme.store.inventory.InventoryQuery;
import org.springframework.stereotype.Service;

@Service
class DefaultOrderOperations {

    private final InventoryQuery inventory;

    DefaultOrderOperations(InventoryQuery inventory) {
        this.inventory = inventory;
    }
}
```

For the example to compile, assume `InventoryQuery` is a `public interface` declared in `com.acme.store.inventory`. Spring Modulith can derive the edge:

```mermaid
flowchart LR
    O["Module order<br/>Base: com.acme.store.order"]
    I["Module inventory<br/>Base: com.acme.store.inventory"]
    O -->|"References InventoryQuery"| I
```

If a class in `order` references `inventory.internal.DefaultInventoryQuery`, the model sees the target module is still `inventory`, yet the target type lies in an **internal package**. Under the default closed model, this is a boundary violation. If `inventory` also references `order`, the model can additionally detect a **cyclic dependency**.

Architectural test:

```java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTest {

    @Test
    void enforcesModuleBoundaries() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

This test serves to protect **package structure and dependency relationships**. It does not need to boot the entire Spring context, and it does not on its own prove that business logic, transactions, event listeners, or repositories work properly.

With `@ApplicationModuleTest`, Spring Modulith uses the module model to determine the application scope to load for module integration tests. When module roots are detected incorrectly, the bootstrap scope and dependencies considered part of the module can also deviate from expectations. Therefore, check the package tree and model early before writing event/database tests. Including `verify()` in the CI test suite ensures that changes breaking architectural boundaries fail the pipeline.

## 9. Common Failure Scenarios

| Symptom | Why Does It Happen? | How to Check/Fix |
| --- | --- | --- |
| `order` missing from the model | The root class passed to `of(...)` has a package not enclosing `order`, or the detection strategy skips this package | Print the model, inspect `getRootPackages()` and `getModuleByName("order")` |
| `order.internal` mistaken for a new module | Assuming every package level is a module, contrary to the default | Check `getBasePackage()` of the owning module; distinguish sub-packages and base packages |
| `com.acme.store.common` suddenly appears as a module | `common` is a direct sub-package so it is detected by default | Re-evaluate `common`'s responsibility and package design instead of arbitrarily disabling verification |
| A package is scanned by Spring but does not become an application module | Component scan and module discovery serve different purposes | Check the application root and detection strategy |
| `getExposedClasses()` contains a `public` type yet `verify()` still reports internal access | Java `public` does not guarantee belonging to the application module's API | Move the API to the base package or declare an appropriate named interface |
| Module roots are detected properly yet CI still fails | There is a cyclic dependency, internal access, or `allowedDependencies` violation | Read the `verify()` message, fix dependency direction or public contracts |
| A deep package belongs to a different module than expected | There is a nested module or custom detection strategy | Query `getModuleForPackage(...)` on the actual model |

In particular, placing the startup class too deep (for example `com.acme.store.bootstrap.StoreApplication`) makes the default root package `com.acme.store.bootstrap`. Sibling packages `com.acme.store.order` and `com.acme.store.inventory` then **no longer lie under this root**. The solution is usually to place the application class in an appropriate common package or explicitly configure the roots to analyze.

## 10. Hands-On Exercise: Deriving Module Roots Yourself

Given the following Java structure and assuming the application uses default module detection:

```text
com.acme.travel
├── TravelApplication.java
├── booking
│   ├── BookingService.java
│   ├── api
│   │   └── BookingView.java
│   └── internal
│       └── BookingRepository.java
├── payment
│   ├── PaymentOperations.java
│   └── internal
│       └── StripePaymentAdapter.java
└── notification
    ├── NotificationOperations.java
    └── email
        └── SmtpSender.java
```

**Tasks:**

1. Identify `R` as the application root package, then list the set `D(R)` and the derived module base packages.
2. Which module do `BookingRepository` and `BookingView` belong to? Is `BookingView` automatically an exposed API just because it is in an `api` package?
3. If `booking.internal.BookingRepository` is `public` and `payment.internal.StripePaymentAdapter` references it, what violation will `verify()` see?
4. If you add package `com.acme.travel.reporting.internal` with business classes without a `reporting` package containing its own classes, is `reporting` still a module root candidate based on package structure?
5. If you want to check in code which module `com.acme.travel.notification.email` belongs to, which API should you use?

**Suggested answers:**

1. `R = com.acme.travel`; the three direct elements of `D(R)` are `booking`, `payment`, and `notification`, yielding three corresponding module roots.
2. Both belong to the `booking` module. `BookingView` is in sub-package `booking.api`, so by default it **is not yet exposed to other modules** unless a named interface is declared.
3. That is a dependency from `payment` on an **internal** type of `booking`, even though the Java type is declared `public`. Fix it using the `booking` module's API.
4. Yes. `reporting` is a direct package branch under `R`; the package model can recognize the parent package through the presence of types in sub-packages. When real code exists and there are no special detection restrictions, `reporting` is a candidate base package.
5. Use `modules.getModuleForPackage("com.acme.travel.notification.email")`, then read `getBasePackage().getName()` on the returned module. In this setup, the result is `com.acme.travel.notification`.

**Extension test:** move `TravelApplication` into `com.acme.travel.bootstrap` without configuring additional module roots. Predict the detection result before running the test, then move the application class back to an appropriate package or configure detection roots accordingly.

## 11. Checklist Before Enabling the Quality Gate

- Know the actual **application root package** of `ApplicationModules.of(...)`.
- Clearly distinguish **source root**, **application root**, and **module base package**.
- Be able to derive candidate base packages from a package tree under default detection.
- Be able to query the module owning a package using `getModuleForPackage(...)` and verify the module root with `getBasePackage()`.
- Do not confuse Java `public` or a package named `api` with a module's exposed API.
- Account for `@Modulithic(additionalPackages)`, explicit detection, custom strategies, and nested modules if used by the project.
- Have an `ApplicationModules.of(...).verify()` test in the CI test suite and complement it with `@ApplicationModuleTest` tests for integration behavior when needed.

**Remember:** `JavaPackage` is **the unit for modeling package structure**. Spring Modulith uses application roots and detection strategies to select certain `JavaPackage`s as **application module base packages**. The module root defines the source ownership region, which makes it possible to accurately verify exposed APIs, internal access, and inter-module dependencies.

## References

- [Spring Modulith Reference — Fundamentals: Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith API — JavaPackage](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/JavaPackage.html)
- [Spring Modulith API — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith Reference — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
