# Modeling Nested Packages

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish between **ordinary sub-packages**, **named interfaces**, and **nested application modules** in Spring Modulith.
2. Predict which module owns a Java type or package when source code has multiple package levels.
3. Explicitly declare a nested module using `@ApplicationModule` and explore the model via `ApplicationModules.of(...)`.
4. Read parent–child relationships with `getParentOf(...)`, look up by type/package, and inspect the list of nested modules using version-appropriate APIs.
5. Verify access rules between parent module, child module, sibling child modules, and external modules using `verify()`; protect structure with assertions in CI.

In the **SPRING_MODULITH_VERIFICATION_TESTING** track, multi-level package modeling is a common source of misunderstanding when building a quality gate. Seeing an `orders.pricing` directory in an IDE **is not enough** to conclude that `pricing` is an independent module. This lesson moves from package structure to discovering the actual model and testing dependency rules; subsequent `@ApplicationModuleTest`, event testing, and database lessons continue verifying runtime behavior.

## 1. Why Can the Same Package Tree Produce Different Models?

Spring Modulith detects application modules based on **the application root package**, the packages beneath it, and the detection configuration. Under the default mechanism, **each direct sub-package** of the application package is treated as an application module.

For example:

```text
com.acme.store                      <- application root package
├── StoreApplication.java
├── orders/                          <- orders module
│   ├── OrderManagement.java
│   ├── internal/
│   │   └── OrderCoordinator.java
│   ├── validation/
│   │   └── OrderValidator.java
│   └── pricing/
│       ├── PricingRules.java
│       └── internal/
│           └── PriceCalculator.java
└── billing/                         <- billing module
    └── BillingManagement.java
```

If `orders.pricing` **has no separate module declaration**, the default model contains only `orders` and `billing`. Types inside `orders.internal`, `orders.validation`, `orders.pricing`, and `orders.pricing.internal` still belong to the `orders` module.

| Class/Package Location | Owning Module Without Extra Config | Default Role |
| --- | --- | --- |
| `com.acme.store.orders.OrderManagement` | `orders` | API in the base package |
| `com.acme.store.orders.internal.OrderCoordinator` | `orders` | Internal detail |
| `com.acme.store.orders.validation.OrderValidator` | `orders` | Internal detail |
| `com.acme.store.orders.pricing.PricingRules` | `orders` | Internal detail because it sits in a sub-package |
| `com.acme.store.orders.pricing.internal.PriceCalculator` | `orders` | Internal detail |
| `com.acme.store.billing.BillingManagement` | `billing` | API of the `billing` module |

In the default **closed module** structure, code in `billing` can depend on public types in `orders`, but is not automatically permitted to reference types in `orders.pricing` or `orders.internal`, even when those Java types are declared `public`.

**Principle:** Java package depth and application module hierarchy are two different concepts. Spring Modulith does not automatically turn every deeply nested package into a sibling module.

## 2. Three Concepts Often Confused

| Concept | How It Is Formed | What Changes in the Model? |
| --- | --- | --- |
| **Ordinary sub-package** | Create `orders.internal` or `orders.validation` | Belongs to the `orders` module; creates no new module |
| **Named interface** | Annotate `orders.spi/package-info.java` with `@NamedInterface("spi")` | Exposes an API group of **the `orders` module**; creates no new application module |
| **Nested application module** | Annotate `orders.pricing/package-info.java` with `@ApplicationModule` | Creates a child application module with its own boundary and dependency rules |

Named interface example:

```java
// com/acme/store/orders/spi/package-info.java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.store.orders.spi;
```

Here `orders.spi` still belongs to the `orders` module. It is merely an explicitly named exposed API; you must not assume a separate `orders.spi` module exists.

Nested module example:

```java
// com/acme/store/orders/pricing/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.store.orders.pricing;
```

With the declaration above, `orders.pricing` is recognized as a **nested application module** of `orders` in Spring Modulith versions supporting this feature (since **1.3**).

## 3. Building an Example with Two Sibling Nested Modules

To clearly observe parent–child and sibling relationships, build this application:

```text
src/main/java/com/acme/store/
├── StoreApplication.java
├── orders/                                <- parent module orders
│   ├── OrderManagement.java              <- parent module API
│   ├── internal/
│   │   └── OrderState.java               <- parent module internal
│   ├── validation/
│   │   └── OrderValidator.java           <- parent module internal
│   ├── pricing/                           <- nested module orders.pricing
│   │   ├── package-info.java             <- @ApplicationModule
│   │   ├── PricingRules.java             <- API of nested module pricing
│   │   └── internal/
│   │       └── DefaultPricingRules.java  <- internal to pricing
│   └── fulfillment/                       <- nested module orders.fulfillment
│       ├── package-info.java             <- @ApplicationModule
│       ├── FulfillmentPolicy.java        <- API of fulfillment
│       └── internal/
│           └── FulfillmentService.java   <- internal to fulfillment
└── billing/                               <- another top-level module
    └── BillingManagement.java
```

```mermaid
flowchart TD
    R["com.acme.store<br/>StoreApplication"]
    R --> O["orders (parent module)"]
    R --> B["billing (independent module)"]
    O --> I["orders.internal<br/>internal package"]
    O --> V["orders.validation<br/>internal package"]
    O --> P["orders.pricing<br/>nested module"]
    O --> F["orders.fulfillment<br/>nested module"]
    P --> PI["pricing.internal<br/>internal to pricing"]
    F --> FI["fulfillment.internal<br/>internal to fulfillment"]
```

Application class as the scan entry point:

```java
// src/main/java/com/acme/store/StoreApplication.java
package com.acme.store;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class StoreApplication {

    public static void main(String[] args) {
        SpringApplication.run(StoreApplication.class, args);
    }
}
```

Declare the two nested modules using **two separate `package-info.java` files**:

```java
// src/main/java/com/acme/store/orders/pricing/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.store.orders.pricing;
```

```java
// src/main/java/com/acme/store/orders/fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.store.orders.fulfillment;
```

Create the public contracts:

```java
// src/main/java/com/acme/store/orders/pricing/PricingRules.java
package com.acme.store.orders.pricing;

import java.math.BigDecimal;

public interface PricingRules {
    BigDecimal priceAfterDiscount(BigDecimal initialPrice);
}
```

```java
// src/main/java/com/acme/store/orders/fulfillment/FulfillmentPolicy.java
package com.acme.store.orders.fulfillment;

public interface FulfillmentPolicy {
    boolean canFulfill(String orderId);
}
```

```java
// src/main/java/com/acme/store/orders/OrderManagement.java
package com.acme.store.orders;

public interface OrderManagement {
    void placeOrder(String orderId);
}
```

In this structure, `PricingRules` is the API of the **nested module `orders.pricing`**. A type in `orders.pricing.internal` belongs to **pricing**, and is no longer an internal part of the parent module `orders`.

## 4. Discovering Results with `ApplicationModules.of(...)`

Create a pure architectural JUnit 5 test:

```java
// src/test/java/com/acme/store/NestedModuleInspectionTests.java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class NestedModuleInspectionTests {

    @Test
    void printDetectedModuleModel() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        modules.forEach(System.out::println);
    }
}
```

`ApplicationModules.of(...)` analyzes the module model from compiled classes/packages; **`@SpringBootTest` is not required**, and it does not start a database or broker. `forEach(System.out::println)` helps inspect names, base packages, public APIs, and dependencies in the model.

With the sample package tree and default detection strategy, the expected logical identifiers are:

```text
billing
orders
orders.fulfillment
orders.pricing
```

The list above is **sorted for illustration**; do not assume a default framework iteration order. A nested module has an identifier representing the branch under the root package; if the project customizes naming/detection strategies, read actual IDs rather than hardcoding folder-based names.

To print a deterministic inventory:

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

modules.stream()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .forEach(System.out::println);
```

**Note:** If you remove `@ApplicationModule` from `orders.pricing/package-info.java`, `pricing` reverts to an ordinary sub-package of `orders`. This changes **module count and boundaries** even though the Java package names of the classes remain unchanged.

## 5. Identifying the Exact Owning Module of Types and Packages

In a multi-level tree, looking only at package prefixes can be misleading. Ask the model directly:

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

var pricingOwner = modules.getModuleByType(
        com.acme.store.orders.pricing.PricingRules.class)
        .orElseThrow();

var fulfillmentOwner = modules.getModuleByType(
        com.acme.store.orders.fulfillment.FulfillmentPolicy.class)
        .orElseThrow();

System.out.println(pricingOwner.getIdentifier());
System.out.println(fulfillmentOwner.getIdentifier());
```

In this example, the results are `orders.pricing` and `orders.fulfillment`, respectively.

Looking up by **fully qualified package name** is also helpful:

```java
var packageOwner = modules.getModuleForPackage(
        "com.acme.store.orders.pricing.internal")
        .orElseThrow();

System.out.println(packageOwner.getIdentifier());
// orders.pricing
```

Meanwhile:

```java
var validationOwner = modules.getModuleForPackage(
        "com.acme.store.orders.validation")
        .orElseThrow();

System.out.println(validationOwner.getIdentifier());
// orders
```

Both `orders.pricing.internal` and `orders.validation` **lie under the `orders` prefix**, yet their owning modules differ because the `pricing` branch was declared as a nested module.

| Queried Type/Package | Expected Owner with Both `@ApplicationModule` Annotations |
| --- | --- |
| `orders.OrderManagement` | `orders` |
| `orders.internal.OrderState` | `orders` |
| `orders.validation.OrderValidator` | `orders` |
| `orders.pricing.PricingRules` | `orders.pricing` |
| `orders.pricing.internal.DefaultPricingRules` | `orders.pricing` |
| `orders.fulfillment.FulfillmentPolicy` | `orders.fulfillment` |
| `billing.BillingManagement` | `billing` |

When converting a package into a nested module, review **type ownership**, not just printed module names. That is why some previously valid imports between classes in the same module can become cross-module dependencies subject to stricter verification.

## 6. Reading Parent–Child Module Relationships via API

Once `orders.pricing` is recognized, you can ask for its parent module:

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

var pricing = modules.getModuleByName("orders.pricing")
        .orElseThrow();

var parent = modules.getParentOf(pricing).orElseThrow();

System.out.println(parent.getIdentifier()); // orders
System.out.println(modules.hasParent(pricing)); // true
```

`getParentOf(ApplicationModule)` returns `Optional<ApplicationModule>`, and `hasParent(...)` indicates whether the module has a parent. These APIs were introduced in **Spring Modulith 1.3**, alongside nested module support.

To retrieve **all nested modules under `orders`** on **Spring Modulith 1.4.2 and above**, use:

```java
import java.util.List;

var orders = modules.getModuleByName("orders").orElseThrow();

List<String> nestedIds = modules.getNestedModules(orders)
        .stream()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .toList();

System.out.println(nestedIds);
// [orders.fulfillment, orders.pricing]
```

`getNestedModules(orders)` returns child modules, including deeper descendants if the model has multiple nesting levels. This is a **public method on `ApplicationModules`**, distinct from non-public nested-module helper methods on `ApplicationModule` in some versions.

On Spring Modulith **1.3 prior to 1.4.2**, you can combine `modules.stream()` and `modules.getParentOf(module)` to list direct children without relying on `getNestedModules(...)`:

```java
var orders = modules.getModuleByName("orders").orElseThrow();

modules.stream()
        .filter(module -> modules.getParentOf(module)
                .filter(orders::equals)
                .isPresent())
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .forEach(System.out::println);
```

**Distinction:** `getNestedModules(orders)` returns all child modules across levels; filtering `getParentOf(module).equals(orders)` returns only **direct children**. In the two-level example model, both approaches yield `pricing` and `fulfillment`; if `orders.pricing.tax` is later introduced, the results will differ.

## 7. Access Rules with Nested Modules

Nested modules do more than group packages; they introduce additional dependency boundaries for `verify()`. Spring Modulith applies specific rules to a module hierarchy:

- **A parent module** can use the APIs exposed by its direct nested modules.
- **A child module** can also use internal types of its ancestor modules in the containing chain.
- **Sibling nested modules** can use types exposed as APIs by a sibling, but may not access a sibling's internal parts by default.
- **Top-level modules outside the parent tree** may not directly access nested module types by default.
- A nested module can still use APIs exposed by other top-level modules subject to general dependency rules.

Compare several relationships:

| Source Code → Referenced Type | Expected Result in Closed Model | Explanation |
| --- | --- | --- |
| `orders.internal` → `orders.pricing.PricingRules` | Valid | Parent module uses nested module API |
| `orders.pricing.internal` → `orders.internal.OrderState` | Valid | Child module is allowed to access parent module internals |
| `orders.fulfillment.internal` → `orders.pricing.PricingRules` | Valid | Sibling uses sibling's public API |
| `orders.fulfillment.internal` → `orders.pricing.internal.DefaultPricingRules` | Violation | Sibling reaches into sibling's internal part |
| `billing` → `orders.OrderManagement` | Can be valid | Public API of top-level module `orders` |
| `billing` → `orders.pricing.PricingRules` | Violation by default | Module outside parent tree directly accesses nested module |

The "Valid" assessments assume no stricter `allowedDependencies` constraints, no unintended dependency cycles, and no custom open-module configuration.

```mermaid
flowchart LR
    B["billing<br/>top-level module"] -->|"orders API"| O["orders<br/>parent"]
    O -->|"nested API"| P["orders.pricing"]
    O -->|"nested API"| F["orders.fulfillment"]
    F -->|"sibling API"| P
    P -.->|"allowed to use parent internal"| I["orders.internal"]
```

### Example 1: Nested Module Using Parent Internals

```java
// src/main/java/com/acme/store/orders/internal/OrderState.java
package com.acme.store.orders.internal;

public class OrderState {
    public boolean isActive(String orderId) {
        return orderId != null && !orderId.isBlank();
    }
}
```

```java
// src/main/java/com/acme/store/orders/pricing/internal/PricingContext.java
package com.acme.store.orders.pricing.internal;

import com.acme.store.orders.internal.OrderState;

class PricingContext {
    private final OrderState state;

    PricingContext(OrderState state) {
        this.state = state;
    }

    boolean canCalculate(String orderId) {
        return state.isActive(orderId);
    }
}
```

Java requires `OrderState` to be `public` so another package can import it; Spring Modulith has its own boundary rules allowing a nested module to access its parent module's internals. Even so, a child module depending too heavily on parent implementation details can make refactoring harder; being permitted does not mean it should always be used.

### Example 2: Sibling Using a Sibling's API

```java
// src/main/java/com/acme/store/orders/fulfillment/internal/FulfillmentService.java
package com.acme.store.orders.fulfillment.internal;

import com.acme.store.orders.pricing.PricingRules;

class FulfillmentService {
    private final PricingRules pricingRules;

    FulfillmentService(PricingRules pricingRules) {
        this.pricingRules = pricingRules;
    }
}
```

The relationship `orders.fulfillment → orders.pricing` uses **an API directly in the nested module's base package**. If you change `FulfillmentService` to import `orders.pricing.internal.DefaultPricingRules` and actually reference that type, `verify()` will report a boundary violation.

### Example 3: External Module Accessing a Nested Module

```java
// VIOLATION ILLUSTRATION, do not keep in production
package com.acme.store.billing;

import com.acme.store.orders.pricing.PricingRules;

public class BillingCalculator {
    private final PricingRules pricingRules;

    public BillingCalculator(PricingRules pricingRules) {
        this.pricingRules = pricingRules;
    }
}
```

`billing` is a top-level module outside the `orders` tree. Although `PricingRules` has the `public` modifier and Java compiles it, Spring Modulith restricts access to nested modules from the outside by default. The contract between `billing` and `orders` should go through the parent module API, such as `orders.OrderManagement`, if that is the intended business boundary.

**Note on imports:** An unused `import` statement may not create a dependency in bytecode. When testing an architectural violation, you must declare a field, constructor, method, or call that actually references the type.

## 8. Reading Dependencies to Detect Changed Boundaries

After extracting `pricing` into a nested module, edges that used to lie **inside `orders`** can become inter-module dependencies:

```java
ApplicationModules modules =
        ApplicationModules.of(StoreApplication.class);

var fulfillment = modules.getModuleByName("orders.fulfillment")
        .orElseThrow();

fulfillment.getDirectDependencies(modules)
        .uniqueModules()
        .map(module -> module.getIdentifier().toString())
        .sorted()
        .forEach(System.out::println);
```

If `FulfillmentService` uses `PricingRules`, the target set contains `orders.pricing`. Other dependencies detected by the model may also add targets.

When you need to trace **source and target classes**, iterate over `ApplicationModuleDependencies`:

```java
fulfillment.getDirectDependencies(modules)
        .stream()
        .forEach(dependency -> System.out.printf(
                "%s -> %s [%s]%n",
                dependency.getSourceType().getName(),
                dependency.getTargetType().getName(),
                dependency.getTargetModule().getIdentifier()));
```

Do not rely solely on `import` statements in the currently open file: dependencies can arise from method signatures, fields, constructors, annotations, or other type references detected by the code analysis tool.

## 9. Turning Module Tree Expectations into JUnit Assertions

A useful quality gate needs to verify **parent modules, child modules, and type/package ownership**, not just count modules.

```java
package com.acme.store;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import com.acme.store.orders.pricing.PricingRules;
import com.acme.store.orders.fulfillment.FulfillmentPolicy;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class NestedModuleContractTests {

    @Test
    void recognizesNestedModuleBoundaries() {
        ApplicationModules modules =
                ApplicationModules.of(StoreApplication.class);

        var orders = modules.getModuleByName("orders").orElseThrow();
        var pricing = modules.getModuleByType(PricingRules.class)
                .orElseThrow();
        var fulfillment = modules.getModuleByType(FulfillmentPolicy.class)
                .orElseThrow();

        assertEquals("orders.pricing",
                pricing.getIdentifier().toString());
        assertEquals("orders.fulfillment",
                fulfillment.getIdentifier().toString());

        assertEquals(orders, modules.getParentOf(pricing).orElseThrow());
        assertEquals(orders, modules.getParentOf(fulfillment).orElseThrow());
        assertFalse(modules.hasParent(orders));
        assertTrue(modules.hasParent(pricing));

        assertEquals("orders.pricing", modules
                .getModuleForPackage(
                        "com.acme.store.orders.pricing.internal")
                .orElseThrow()
                .getIdentifier()
                .toString());

        assertEquals("orders", modules
                .getModuleForPackage(
                        "com.acme.store.orders.validation")
                .orElseThrow()
                .getIdentifier()
                .toString());
    }
}
```

The test above expresses these constraints:

- `pricing` and `fulfillment` must be **two child modules**, not accidentally merged back into `orders`.
- A type belonging to `orders.pricing` must be owned by `orders.pricing`, even though the package starts with `orders`.
- `orders.validation` remains an internal package **not extracted as a module** unless the team makes a new decision.

If you want to protect the full list of child modules, with **Spring Modulith 1.4.2+**:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import java.util.Set;
import java.util.stream.Collectors;

var orders = modules.getModuleByName("orders").orElseThrow();

Set<String> children = modules.getNestedModules(orders)
        .stream()
        .map(module -> module.getIdentifier().toString())
        .collect(Collectors.toSet());

assertEquals(Set.of("orders.pricing", "orders.fulfillment"), children);
```

Only use an assertion on the **exact complete set of children** when that is a fixed architectural contract. If the team expects to add nested modules frequently, you can check `containsAll` to guard mandatory modules while still allowing growth.

## 10. Verifying Dependencies with `verify()`

After locking down the module model, verify actual dependencies:

```java
package com.acme.store;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class NestedModuleArchitectureTests {

    @Test
    void moduleBoundariesMustBeValid() {
        ApplicationModules.of(StoreApplication.class).verify();
    }
}
```

`verify()` checks architectural constraints, including:

1. No **cyclic dependencies** at the module level.
2. No unauthorized access to another module's internal API; nested modules have parent–child exceptions supported by the framework.
3. Compliance with `allowedDependencies` if a module declares specific restrictions.

With nested modules, a useful experiment is intentionally creating an edge from `orders.fulfillment.internal` to `orders.pricing.internal`; then running the test and restoring it by depending on `orders.pricing.PricingRules`. Another experiment is having `billing` use `PricingRules` directly; compare the violation message against depending on the parent module API.

**Be careful with cyclic dependencies:** Two sibling nested modules depending on each other (`pricing → fulfillment` and `fulfillment → pricing`) can form a rejected cycle. Organize business contracts so dependency direction is clear; sharing a parent module does not automatically legitimize cyclic dependencies.

## 11. Integrating Nested Package Checks into CI

A strong pipeline for this area should include:

| Test | Goal |
| --- | --- |
| **NestedModuleContractTests** | Verify IDs, parent–child relationships, and designed type/package ownership |
| **NestedModuleArchitectureTests** | Verify whether actual dependencies violate boundaries or form cycles |
| **`@ApplicationModuleTest`** | When needed, test the module's Spring context and behavior within the chosen scope |
| **Event, database, and integration tests** | Protect runtime flows, transactions, and external system connections |

In a project with Spring Modulith and JUnit 5 configured in Gradle:

```bash
./gradlew test
```

Or Maven Wrapper:

```bash
./mvnw test
```

In CI, keep both architectural tests mandatory before merging changes. When intentionally extracting a sub-package into a nested module, update the model tests alongside the code change; review all dependencies that became cross-module and add runtime tests for services that actually need to run.

Specifically, `@ApplicationModuleTest` has mechanisms to choose module scope along with which dependencies are bootstrapped based on the test mode. **Package diagrams and `verify()` results do not prove that Spring beans in child modules are wired properly**, nor that events are delivered or database transactions commit. Those checks belong to a separate runtime test layer.

## 12. Common Mistakes with Nested Packages

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `orders.pricing` does not appear as a module | Missing `@ApplicationModule` or `package-info.java` not compiled | Check annotation, package placement, and classpath |
| `orders.internal` is mistaken for a child module | Confusing ordinary sub-packages with nested application modules | Use `getModuleForPackage` and `getParentOf` to inspect the real model |
| `billing` cannot use `orders.pricing.PricingRules` | Module outside `orders` tree accesses nested module API | Provide a contract on the parent module API if external interaction is needed |
| Sibling using `pricing.internal` is rejected | Target type is not part of the API exposed by the nested module | Use `PricingRules` or an appropriate named interface |
| Previously valid code is now rejected by `verify()` | Package was extracted into a new module, turning internal references into cross-module ones | Review dependency direction and redesign APIs |
| `getModuleByName("pricing")` returns empty | Nested module ID may include parent logical path, such as `orders.pricing` | Print `getIdentifier()` and use the real ID |
| `getNestedModules(module)` API does not exist | Spring Modulith version is older than the version providing this API | Use `getParentOf` from 1.3 or upgrade as appropriate |
| Architecture tests pass, but Spring bean fails to instantiate | Static structure verification does not initialize runtime | Add `@ApplicationModuleTest` or integration tests |

Another cause is a project using `spring.modulith.detection-strategy=explicitly-annotated` or a custom detection strategy. In that case, **top-level module** detection can differ from the default; do not rigidly apply the rule "direct sub-package of the app = module" without checking the actual configuration.

## 13. Hands-On Exercise

**Context:** `orders` is growing into a large module. The team decides to extract `pricing` and `fulfillment` into two nested modules while keeping `validation` and `internal` as internal packages of `orders`.

**Tasks:**

1. Create the package tree from section 3 and place `StoreApplication` in `com.acme.store`.
2. Before adding annotations, print modules using `ApplicationModules.of(StoreApplication.class)`; note the ID and owner of `orders.pricing.PricingRules`.
3. Add `@ApplicationModule` to `pricing/package-info.java` and `fulfillment/package-info.java`; reprint the module list and explain the change.
4. Use `getModuleByType(PricingRules.class)`, `getModuleForPackage("com.acme.store.orders.pricing.internal")`, and `getParentOf(...)` to confirm the parent–child module tree.
5. Use `getModuleForPackage("com.acme.store.orders.validation")` to confirm it remains an internal package of the parent module.
6. Write `NestedModuleContractTests` and `NestedModuleArchitectureTests`; run both in the project's test command.
7. Try making `fulfillment` depend on `PricingRules` and then on a `pricing.internal` type (on a practice branch); compare `verify()` results and fix the violation.
8. Try having `billing` directly reference `PricingRules`; explain why access rules for a nested module's API differ from access rules for `orders`'s API.
9. When adding pricing logic involving a database or events, create corresponding `@ApplicationModuleTest` and integration tests; do not use static test results to infer runtime behavior.

**Completion Criteria:** You can identify the owner of each multi-level package, accurately point out parent and nested modules, explain parent–child/sibling/external access rules, and maintain tests protecting boundaries after refactoring.

## 14. Self-Check Questions

1. If `orders.internal.stock.StockService` exists with no `@ApplicationModule` on any sub-package, which module does this type belong to under default configuration?
2. What is the modeling difference between `@NamedInterface("spi")` and `@ApplicationModule` placed on a sub-package?
3. Why can `getModuleForPackage("com.acme.store.orders.pricing.internal")` return `orders.pricing`, while `getModuleForPackage("com.acme.store.orders.validation")` returns `orders`?
4. Under what condition is a nested module allowed to access internal types of its parent module?
5. Why can `billing` code use `orders.OrderManagement` while by default it cannot directly call `orders.pricing.PricingRules`?
6. How does `getNestedModules(orders)` differ from filtering with `getParentOf(module) == orders` when the nested tree has multiple levels?
7. Why is it necessary to run both structural assertions and `verify()` after extracting a package into a nested module, while still needing event/database tests for runtime behavior?

## Summary

**Nested packages do not automatically create nested application modules.** By default, sub-packages belong to the nearest application module; to split off a child module with its own boundary starting in Spring Modulith 1.3, declare `@ApplicationModule` on the desired sub-package. Use `ApplicationModules.of(...)`, `getModuleByType(...)`, `getModuleForPackage(...)`, and `getParentOf(...)` to read the true owners and module tree; in version 1.4.2+, you can also use `getNestedModules(...)`. Run `verify()` and assertions in CI to prevent invalid access or regressions during refactoring, combined with `@ApplicationModuleTest` and event/database tests for runtime application behavior.

### References

- [Spring Modulith — Fundamentals: Nested Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html#fundamentals.nested-application-modules)
- [Spring Modulith — ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
