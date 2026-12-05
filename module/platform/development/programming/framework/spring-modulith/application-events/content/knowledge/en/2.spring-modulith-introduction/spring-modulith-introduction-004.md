# Automatic Module Detection in Spring Modulith

## 1. Why Is Module Detection Needed?

In a large Spring Boot application, each feature area such as ordering, inventory management, payments, or notifications usually has its own business rules and data. If every class can directly call every other class, the application easily develops dependency cycles, boundary violations, and becomes hard to test per feature independently.

**Spring Modulith** helps organize a Spring Boot application into *application modules* along business boundaries. Each module has:

- **Public API:** the contract other modules are allowed to use, consisting of beans/services and event types to be exposed.
- **Internal implementation:** repositories, adapters, helpers, and business rules that other modules should not depend on directly.
- **Incoming dependencies:** API calls or events that the module needs to receive from other modules.

A distinctive capability is that Spring Modulith can **infer the module model from the Java package structure**. You do not have to create a Maven/Gradle subproject for every module, you do not need a separate `@Configuration` per module, and you do not necessarily have to annotate every package.

> The goal of detection is to create **an analyzable and verifiable logical architectural model**. Modules still belong to the same Spring Boot application and usually run in the same process. Module detection does not automatically turn them into microservices or isolate every dependency at the Java compiler level.

After this lesson, you will be able to explain the default detection rule, design packages aligned with business boundaries, inspect the list of modules via `ApplicationModules`, verify invalid dependencies, and know when to configure a different detection strategy.

## 2. Default Detection Mechanism: One Direct Subpackage Equals One Module

Suppose the application's main class resides in package `com.example.shop`:

```java
package com.example.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {

    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

With the default `direct-sub-packages` strategy, Spring Modulith inspects **first-level subpackages** of `com.example.shop` to discover modules:

```text
src/main/java/
└── com/example/shop/
    ├── ShopApplication.java
    ├── order/                         ← "order" module
    │   ├── OrderService.java         ← API in module root package
    │   ├── OrderPlaced.java          ← public event
    │   ├── OrderEventsPublisher.java  ← module publisher
    │   └── internal/
    │       └── OrderRepository.java  ← internal to "order"
    ├── inventory/                     ← "inventory" module
    │   ├── InventoryManagement.java   ← API in module root package
    │   └── internal/
    │       └── InventoryJpaAdapter.java
    └── notification/                  ← "notification" module
        └── OrderNotificationListener.java
```

Detection results:

| Package | How Spring Modulith Interprets It | Meaning |
| --- | --- | --- |
| `com.example.shop` | Application root package | Starting point for scanning the module model |
| `com.example.shop.order` | `order` module | Order management capability |
| `com.example.shop.inventory` | `inventory` module | Inventory management capability |
| `com.example.shop.notification` | `notification` module | Notification capability |
| `com.example.shop.order.internal` | Internal package of `order` | Does **not** automatically become a fourth module |
| `com.example.shop.inventory.internal` | Internal package of `inventory` | Does **not** automatically become another module |

Modules are identified from **source code** packages, not from arbitrary folder names, bean names, or database table names. For example, a file located in the `order` directory that declares `package com.example.shop.inventory;` belongs to the `inventory` model. Normally, directory paths and `package` declarations must match.

### 2.1. Detection Process Diagram

```mermaid
flowchart TD
    A["ShopApplication.class"] --> B["Determine root package<br/>com.example.shop"]
    B --> C["Find direct subpackages"]
    C --> D["order"]
    C --> E["inventory"]
    C --> F["notification"]
    D --> G["Classify order API and internal"]
    E --> H["Classify inventory API and internal"]
    F --> I["Classify notification API and internal"]
    G --> J["ApplicationModules: module model"]
    H --> J
    I --> J
    J --> K["Inspect, document, verify dependencies"]
```

This process describes how Spring Modulith analyzes **architecture**, which differs from Spring Framework's component scan:

| Criterion | Spring Boot component scan | Spring Modulith module detection |
| --- | --- | --- |
| Purpose | Find beans to register with the application context | Identify logical modules and API/internal boundaries |
| Primary unit | Annotated classes, bean definitions | Java packages and types within packages |
| Default rule | Spring component scanning rules | Direct subpackages under the application package |
| Result | Set of runtime-managed beans | `ApplicationModules` and architectural dependency relationships |
| Prevents calling internal code automatically? | No | Can **detect violations** via structural verification |

Therefore, `@Service`, `@Repository`, or `@Component` help Spring create beans, but they are **not annotations for declaring an application module**.

## 3. Module API and Packages Considered Internal

When a module contains multiple subpackages, Spring Modulith by default treats **public types placed directly in the module's root package** as the API that other modules may reference. Deeper packages are considered internal.

For example:

```text
com.example.shop.inventory
├── InventoryManagement.java       ← public API
├── StockReserved.java             ← public event
├── internal/
│   ├── InventoryService.java      ← internal
│   └── InventoryRepository.java   ← internal
└── persistence/
    └── JpaStockEntity.java        ← internal
```

A `public` class in `inventory.internal` is still allowed by Java to be imported from another package. However, **the Spring Modulith architectural model treats that access path as a boundary violation**, unless the package is intentionally exposed via a suitable mechanism (such as `@NamedInterface` or an open module type).

To keep boundaries clear, designers should:

1. Place stable APIs in the module's root package, such as `inventory.InventoryManagement`.
2. Place implementation details in subpackages, such as `inventory.internal` and `inventory.persistence`.
3. Have other modules use the public API or communicate via application events, minimizing dependencies on internal implementations.
4. Run architecture checks to catch cross-boundary imports that the Java compiler still permits.

**Note:** `@NamedInterface` serves to **expose an additional set of types as part of an existing module's API**, not to create a new top-level module by default. For example, declaring `@NamedInterface("spi")` on package `inventory.spi` allows other modules to call the extension interfaces there; `inventory.spi` still belongs to the `inventory` module.

## 4. Complete Example: Inspecting Auto-Detected Modules

Let's build a shop application with three business areas `order`, `inventory`, and `notification` following the package tree from section 2. This lesson only needs the source code model; no database connection is required to test module detection.

### 4.1. Adding Appropriate Dependencies

The application requires Spring Boot and Spring Modulith. With Maven, a common choice to run module model tests is adding the Spring Modulith test starter:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-starter-test</artifactId>
    <scope>test</scope>
</dependency>
```

With Gradle:

```groovy
dependencies {
    testImplementation 'org.springframework.modulith:spring-modulith-starter-test'
}
```

Choose a Spring Modulith version compatible with your project's Spring Boot version and manage versions consistently (such as via a BOM). To analyze modules with the `ApplicationModules` API in production code, the core library is `org.springframework.modulith:spring-modulith-core`. No event registry, database, or broker setup is needed merely to detect module structure.

### 4.2. Building a Simple API and Internal Class

File `src/main/java/com/example/shop/inventory/InventoryManagement.java`:

```java
package com.example.shop.inventory;

public interface InventoryManagement {

    boolean isAvailable(String productId, int quantity);
}
```

File `src/main/java/com/example/shop/inventory/internal/InventoryService.java`:

```java
package com.example.shop.inventory.internal;

import com.example.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
class InventoryService implements InventoryManagement {

    @Override
    public boolean isAvailable(String productId, int quantity) {
        // Illustrative logic: valid product and positive quantity.
        return productId != null && !productId.isBlank() && quantity > 0;
    }
}
```

File `src/main/java/com/example/shop/order/OrderService.java`:

```java
package com.example.shop.order;

import com.example.shop.inventory.InventoryManagement;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final InventoryManagement inventory;

    public OrderService(InventoryManagement inventory) {
        this.inventory = inventory;
    }

    public boolean canPlaceOrder(String productId, int quantity) {
        return inventory.isAvailable(productId, quantity);
    }
}
```

Here, `order` uses `InventoryManagement` from `inventory`'s public API. `InventoryService` is an internal implementation and does not need to be directly imported by the `order` module. Spring can still inject a bean implementing this interface through standard dependency injection.

Create a type in the `notification` module to complete the example package structure. File `src/main/java/com/example/shop/notification/OrderNotificationListener.java`:

```java
package com.example.shop.notification;

import com.example.shop.order.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    @EventListener
    void on(OrderPlaced event) {
        System.out.println("Notification for order " + event.orderId());
    }
}
```

The `OrderPlaced` type is published in the `order` package in section 7. This listener illustrates depending on another module's **public event** without referencing internal repositories.

### 4.3. Printing the Module List

Create `src/test/java/com/example/shop/ModuleDiscoveryTests.java`:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

import static org.junit.jupiter.api.Assertions.assertTrue;

class ModuleDiscoveryTests {

    @Test
    void detectsBusinessModules() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        modules.forEach(System.out::println);

        assertTrue(modules.getModuleByName("order").isPresent());
        assertTrue(modules.getModuleByName("inventory").isPresent());
        assertTrue(modules.getModuleByName("notification").isPresent());
    }
}
```

Calling `ApplicationModules.of(ShopApplication.class)` uses the package containing `ShopApplication` as the starting point. The returned object stores the module model along with analyzed information about types, beans, and relationships. `modules.forEach(System.out::println)` lets you observe the logical name, base package, and components of each module.

The printed output depends on the actual classes in the project; what needs to be verified in this example is that three top-level modules exist: `order`, `inventory`, and `notification`. At least one Java type must exist in the `notification` package so Spring Modulith has actual source code to analyze.

**Distinction:** `ApplicationModules.of(...)` reads and analyzes code to build a model. Not every call boots a Spring Boot server, and printing modules does not prove that dependencies between them are valid. Verifying the architecture is a separate step in section 7.

## 5. How Do Package Rules Determine Module Boundaries?

Compare two ways of organizing the same system:

**Approach A — split by technical layer:**

```text
com.example.shop
├── controller/
│   ├── OrderController.java
│   └── InventoryController.java
├── service/
│   ├── OrderService.java
│   └── InventoryService.java
└── repository/
    ├── OrderRepository.java
    └── InventoryRepository.java
```

Under the default rule, Spring Modulith sees the first-level packages `controller`, `service`, and `repository` as potential modules. That usually does not match the intended business boundaries. Merely renaming classes or adding `@Service` does not solve the issue.

**Approach B — split by business capability:**

```text
com.example.shop
├── order/
│   ├── OrderService.java
│   ├── web/
│   │   └── OrderController.java
│   └── internal/
│       └── OrderRepository.java
└── inventory/
    ├── InventoryManagement.java
    ├── web/
    │   └── InventoryController.java
    └── internal/
        └── InventoryRepository.java
```

Now, Spring Modulith detects `order` and `inventory` as intended. Controller, service, and repository components live inside their corresponding business modules. They can use technical layers **inside** each module without losing functional boundaries.

Package naming choices at the root have practical consequences:

| Action | How Does the Detected Model Change? |
| --- | --- |
| Add `com.example.shop.payment` | Adds a top-level `payment` module under the default strategy |
| Add `com.example.shop.order.internal` | Expands the internal part of `order`; does not create a top-level module |
| Move `order.service` to `com.example.shop.service` | `service` may be detected as a separate module, detached from `order` |
| Place `ShopApplication` in `com.example` instead of `com.example.shop` | Changes the analyzed root package, so the detected module set may differ |
| Add `@Component` to an internal class | Affects bean discovery, does not change top-level modules on its own |
| Place `@ApplicationModule` on a subpackage with supported nested-module support | Can intentionally create a nested application module; no longer purely an internal package |

Shared packages such as `common`, `shared`, or `config` placed directly under the root package are also considered modules in default mode. If a group of classes is merely supporting infrastructure, explicitly decide which module it belongs to or how it should be configured in the architectural model, rather than assuming every first-level directory is "harmless."

## 6. Customizing How Spring Modulith Detects Modules

### 6.1. Default Strategy: `direct-sub-packages`

This is the right choice when the project already organizes packages by business domain. No `@ApplicationModule` is needed on every module. You can explicitly express the default strategy via configuration:

```properties
spring.modulith.detection-strategy=direct-sub-packages
```

The benefit is that adding a first-level business package, such as `payment`, allows it to be detected automatically. The downside is that unintended first-level technical packages are also brought into the model's scope.

### 6.2. Detecting Only Annotated Packages: `explicitly-annotated`

In legacy codebases, packages may not yet be fully organized by business domain. In that case, explicit marking mode is useful:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

Create `src/main/java/com/example/shop/order/package-info.java`:

```java
@org.springframework.modulith.ApplicationModule
package com.example.shop.order;
```

Similarly, create `package-info.java` for `inventory` and `notification` if both are chosen as modules. When the `explicitly-annotated` strategy is active, a first-level package without a matching annotation will not be auto-detected just for sitting under the application package. Besides Spring Modulith's `@ApplicationModule`, this strategy can also recognize jMolecules' `@Module` annotation when used properly.

Note three points:

1. `@ApplicationModule` placed in `package-info.java` describes the module package itself. It **does not replace** `@SpringBootApplication` on the main application class.
2. Regardless of strategy, verify the result with `ApplicationModules`; missing an annotation under `explicitly-annotated` can drop a module from the analysis model.
3. Configuring the detection strategy affects **building the Spring Modulith model**, not toggling Spring Boot component scanning on or off.

### 6.3. Using `@ApplicationModule` to Describe Allowed Dependencies

This annotation is not only for identifying modules. It also helps define dependency limits. For example, `order` may only use `inventory`'s API:

```java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
```

The declaration above refers to the **logical name of module** `inventory`, not the class name `InventoryManagement`. If `order` code directly depends on another module outside the allowed list, `modules.verify()` can detect and report the violation. You do not need to add this to every project from day one; use it when the team wants dependency boundaries explicitly enforced.

When needing to expose additional APIs in a subpackage, you can use `@NamedInterface`:

```java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.inventory.spi;
```

Another module can declare a dependency on the named interface using the syntax `"inventory :: spi"`. A named interface is **part of `inventory`'s API**, not a standalone `spi` module. Placing public events in the root package or a named interface avoids forcing listeners to import classes inside the publisher's `internal` package.

### 6.4. When Is a Custom Strategy Needed?

If neither the first-level package rule nor the annotation strategy fits the project, Spring Modulith provides the `ApplicationModuleDetectionStrategy` interface. A strategy can select module base packages using custom conventions, such as excluding the first-level `config` package from the module model.

Conceptual implementation example:

```java
package com.example.shop;

import java.util.stream.Stream;
import org.springframework.modulith.core.ApplicationModuleDetectionStrategy;
import org.springframework.modulith.core.JavaPackage;

public class BusinessModuleDetectionStrategy
        implements ApplicationModuleDetectionStrategy {

    @Override
    public Stream<JavaPackage> getModuleBasePackages(JavaPackage rootPackage) {
        return ApplicationModuleDetectionStrategy.directSubPackage()
                .getModuleBasePackages(rootPackage)
                .filter(candidate -> !candidate.getName().endsWith(".config"));
    }
}
```

Register the strategy class using its fully qualified name:

```properties
spring.modulith.detection-strategy=com.example.shop.BusinessModuleDetectionStrategy
```

This option is meant for special structures; prefer reorganizing packages by business domain if possible. A custom strategy must be used consistently across the development environment, structural verification tests, and Spring Modulith runtime components that use the module model. Do not rely on a single test to conclude that every environment loads the same configuration.

If the problem is adding packages **outside the application's root package**, `@Modulithic(additionalPackages = …)` on the main class is another option. This option adds places to look for modules; it does not merge all external packages into a single module.

## 7. Verifying Boundaries After Detection

Merely detecting all modules does not ensure they have valid relationships. Add an architecture test:

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Under the default model (closed modules), `verify()` checks critical issue categories:

- **Cyclic dependencies:** for example, `order → inventory → order` is a static dependency cycle between modules.
- **Access to unexposed APIs:** for example, `order` directly imports `inventory.internal.InventoryService`.
- **`allowedDependencies` violations:** for example, `order` is only allowed to depend on `inventory` yet calls code in `notification`.
- **Additional checks provided by relevant integrations**, such as jMolecules rules if present.

To see the difference, consider two ways of using inventory classes in `order`:

```java
// VALID under default boundaries:
import com.example.shop.inventory.InventoryManagement;

// VIOLATES default boundaries if accessed from another module:
import com.example.shop.inventory.internal.InventoryService;
```

In the section 4 example, `InventoryService` is package-private, so Java already prevents importing it from outside. If it were declared `public`, Java would still compile that call, whereas Spring Modulith's structural check can detect the intrusion into an internal package.

**Important to remember:** `verify()` analyzes dependency relationships at the code level. It does not confirm that database transactions committed, events were delivered successfully, or listeners handled them correctly. Those behaviors require integration tests and appropriate event delivery guarantees.

### 7.1. From Module Detection to Application Events

The `order` module often needs to announce an "order created" event to `notification` or `inventory` without directly calling implementations on the other side. Place the public event in the `order` root package:

```java
package com.example.shop.order;

import java.util.UUID;

public record OrderPlaced(UUID orderId) {}
```

A publisher in the `order` module can emit the event using `ApplicationEventPublisher`. To avoid colliding with `OrderService` created in section 4, use a separate `OrderEventsPublisher` bean:

```java
package com.example.shop.order;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class OrderEventsPublisher {

    private final ApplicationEventPublisher events;

    public OrderEventsPublisher(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void confirmOrder(UUID orderId) {
        // Assumes the business operation of confirming the order has completed.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

The `notification` module can register a listener to receive `OrderPlaced`. This module only needs to know `order`'s **public event contract**. Because Spring Modulith detects both the source module and the receiving module, we can observe, test, and verify the relationship between them.

Here `publishEvent(...)` only illustrates in-memory event publishing. It **does not automatically guarantee** post-commit execution, asynchronous handling, retries, or durable event storage. To receive after commit, you can use `@TransactionalEventListener` or `@ApplicationModuleListener` with appropriate configuration; to prevent losing events and support retries, you need to learn the Event Publication Registry and transaction behavior. These are the next topics in the **SPRING_MODULITH_APPLICATION_EVENTS** learning module.

### 7.2. Testing a Module in Isolation

Once the module model is detected, Spring Modulith supports `@ApplicationModuleTest` to boot an application scope per module:

```java
package com.example.shop.order;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderModuleTests {

    @Test
    void bootsOrderModule() {
        // Add business assertions when real services/repositories are present.
    }
}
```

By default, `@ApplicationModuleTest` uses `STANDALONE` mode, so beans depending on other modules may need to be mocked. In the example where `OrderService` uses `InventoryManagement`, you can mock this interface or change the bootstrap mode to include the required dependent modules in the context. This demonstrates another benefit of module detection: you can test individual functional slices instead of always booting the entire application.

## 8. Common Troubleshooting Cases When Modules Do Not Appear as Expected

| Symptom | Common Cause | How to Check/Fix |
| --- | --- | --- |
| `order` missing from the list | Actual package is not under the analyzed root package; or `explicitly-annotated` strategy is missing the annotation | Print `ApplicationModules`, check the `package` of `ShopApplication` and `package-info.java` |
| `service`, `controller`, `repository` appear as modules | Packages organized at the first level by technical layer | Move technical layers inside business packages like `order`, `inventory`, etc. |
| Unwanted `common` module appears | `common` is a direct subpackage | Redefine shared code boundaries or configure an appropriate strategy |
| `internal` is usable by other modules despite being invalid | `public` classes are still importable in Java | Run `ApplicationModules.of(...).verify()` and redirect dependencies to the API |
| Architecture test reports cyclic dependencies | Two modules import each other's types/beans directly or indirectly | Split API contracts, review ownership, consider events to reduce coupling |
| `explicitly-annotated` makes modules disappear | Package to be detected lacks `@ApplicationModule` / a supported annotation | Add the annotation to the proper package, verify the configuration is loaded |
| Mistaking `order.internal` for an independent module | Equating every subpackage with a module | Review the direct-subpackage rule; nested modules are an explicitly declared feature |
| Application runs, yet `verify()` fails | Runtime dependency injection does not mean architectural validity | Read violation details, fix imports/dependency contracts |

A custom detection strategy or excluding a package from the model must be used intentionally: **a package excluded from the model does not mean it complies with module boundaries**. Classes remaining outside the model may not be subject to the same cross-module verification rules.

## 9. Self-Check Practice Exercise

**Context:** the `com.example.booking` application has `reservation`, `payment`, and `email` capabilities. Each capability has a public API and an internal implementation.

1. **Build the package tree:** Place `BookingApplication` in `com.example.booking`; create three first-level subpackages `reservation`, `payment`, and `email`; create `reservation.internal` to hold repositories. Predict the module names detected by `ApplicationModules.of(BookingApplication.class)`.
2. **Inspect the model:** Write a JUnit test printing the module list and asserting that all three predicted names are present. Add a class in `payment.internal` and check whether a fourth module appears.
3. **Create an intentional architectural error:** Have a class in `reservation` import a `public` class from `payment.internal`. Run `verify()` to observe the violation; then switch the call to the `payment.PaymentManagement` interface in the root package.
4. **Switch strategy:** Enable `explicitly-annotated`, declaring `@ApplicationModule` only on `reservation` and `payment`. Observe whether the `email` module still appears; then add the annotation to it and re-check.
5. **Connect with events:** Expose a `ReservationConfirmed` type in the `reservation` root package and have the `email` module depend on this event type. Explain why the listener does not need to depend directly on `reservation`'s internal repository.

Guided answers: exercise 1 detects three modules; exercise 2 does not create a new module for `payment.internal`; exercise 3 should only access valid APIs; exercise 4 only selects annotated packages when the configuration takes effect; exercise 5 places the event contract in the public API, making inter-module communication clearer.

## 10. Principles to Remember

- Spring Modulith **auto-detects application modules from package structure**; by default, each direct subpackage of the Spring Boot application class's package is a module.
- Deeper subpackages, such as `order.internal`, are normally **internal to the parent module**. Named interfaces or nested modules can be opened when truly necessary.
- The public API resides by default in **the module's root package**. A `public` type in an internal package does not thereby become an API permitted for use by other modules.
- `ApplicationModules.of(Application.class)` builds the model for inspection; `modules.verify()` detects cyclic dependencies, internal access, and violations of declared dependency restrictions.
- You can switch to `explicitly-annotated` or build a custom `ApplicationModuleDetectionStrategy` if the default rule does not fit.
- Module detection lays the groundwork for **publishers, listeners, and application events** to communicate through public contracts, helping reduce coupling within a Spring Boot application.

### References

- [Spring Modulith Reference — Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html): application module model, detection strategies, API/internals, and named interfaces.
- [Spring Modulith Reference — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): dependency verification rules.
- [Spring Modulith Reference — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): how to boot and test a module.
