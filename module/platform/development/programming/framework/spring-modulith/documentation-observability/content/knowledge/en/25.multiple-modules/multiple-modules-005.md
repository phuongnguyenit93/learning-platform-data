# Handling Nested Modules

As a Spring Boot application grows, an **application module** can become too broad: an `inventory` module that originally only managed stock gradually accumulates catalog management, reservations, stocktaking, and warehouse synchronization. Putting everything into one package obscures internal boundaries, while splitting everything into peer modules can fragment the high-level architecture. Spring Modulith's **nested application modules** help model independent parts **inside** a parent module while still enforcing dependency rules.

This lesson belongs to the **Multiple Modules** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. Within the scope of using Spring Modulith to document application module boundaries and observe interactions in Spring Boot, we will design parent/child modules, verify the module graph, generate documentation with `Documenter`, inspect parent/nested relationships in Actuator, and identify interaction trails via metrics/tracing. It also explains context propagation issues when handling events asynchronously.

> **Version requirement:** Spring Modulith has supported *nested application modules* since **1.3**. Verify your actual Spring Modulith version before copying examples; APIs and dependencies for documentation, Actuator, and observability must be compatible with your Spring Boot/Spring Framework versions. Not every subfolder is automatically detected as a nested module.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish internal subpackages, top-level application modules, and nested application modules.
2. Use `@ApplicationModule` on `package-info.java` to explicitly declare nested modules.
3. Design parent module APIs, nested module APIs, and `internal` packages with proper access scope.
4. Build the `ApplicationModules` model, run `verify()`, and verify that actual boundaries match the intended architecture.
5. Generate diagrams and module canvases, read Actuator's parent/nested metadata, and cross-check against runtime traces and event metrics.
6. Handle refactoring or debugging when nested packages are misdetected, dependency cycles appear, or trace context is lost.

## 2. Three Easily Confused Concepts

Spring Modulith builds its logical model from **Java package structure**, rather than equating modules directly with Maven modules, Gradle subprojects, the Java Platform Module System (JPMS), or independently deployed services.

| Concept | Example | Meaning |
|---|---|---|
| Top-level application module | `com.acme.shop.inventory` | Under default detection, a direct subpackage of the package containing `@SpringBootApplication` |
| Internal subpackage | `com.acme.shop.inventory.internal` | Implementation detail of `inventory`; **does not automatically become an independent application module** |
| Nested application module | `com.acme.shop.inventory.reservation` with `@ApplicationModule` | Becomes a child module inside `inventory`, with its own API and internal parts |
| Nested module's internal subpackage | `com.acme.shop.inventory.reservation.internal` | Implementation detail of `reservation`, not the child module's public API |

With a typical structure:

```text
com.acme.shop
├── ShopApplication.java
├── inventory/                        ← top-level application module
│   ├── InventoryOperations.java      ← parent API
│   ├── internal/                     ← internal to inventory
│   ├── reservation/                  ← nested module (with @ApplicationModule)
│   │   ├── package-info.java
│   │   ├── ReservationOperations.java
│   │   └── internal/                 ← internal to reservation
│   └── catalog/                      ← nested module (with @ApplicationModule)
│       ├── package-info.java
│       ├── CatalogQueries.java
│       └── internal/
└── orders/                           ← another top-level application module
    └── OrderPlacement.java
```

We have two top-level modules: `inventory` and `orders`. Inside `inventory` are two nested modules: `reservation` and `catalog`. The `internal` packages are not independent modules; they are governed by the boundary of their enclosing module.

An application can nest even deeper, but **you should not create multi-level trees just because Java allows subpackages**. Only mark a nested module when that part has a sufficiently distinct responsibility, a stable API, and tangible value from dependency verification.

## 3. Module Detection Rules

### 3.1. Default Mechanism

For an application whose main package is `com.acme.shop`:

```java
package com.acme.shop;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ShopApplication {
    public static void main(String[] args) {
        SpringApplication.run(ShopApplication.class, args);
    }
}
```

By default, Spring Modulith treats direct subpackages such as `inventory` and `orders` as top-level application modules. Deeper subpackages such as `inventory.internal` or `orders.persistence` belong to their enclosing module unless configured otherwise.

**Avoid this mistake:** simply creating `inventory.reservation` and placing classes inside it is **not enough** for Spring Modulith to recognize `reservation` as a nested module. To give it its own boundary, declare it explicitly:

```java
// File: com/acme/shop/inventory/reservation/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.inventory.reservation;
```

Similarly:

```java
// File: com/acme/shop/inventory/catalog/package-info.java
@org.springframework.modulith.ApplicationModule
package com.acme.shop.inventory.catalog;
```

Here you do not need `@ApplicationModule` on `inventory` and `orders` if keeping the **default** detection strategy. Annotating the two subpackages marks nested module boundaries; the annotation does not create extra processes, databases, or network hops.

### 3.2. When Using the `explicitly-annotated` Strategy

Spring Modulith offers an option to recognize only explicitly annotated modules:

```properties
spring.modulith.detection-strategy=explicitly-annotated
```

If you choose this strategy, you must also annotate the top-level modules you want detected, such as `com.acme.shop.inventory` and `com.acme.shop.orders`, in addition to the nested modules. Do not assume the default strategy and the explicitly annotated strategy produce identical graphs.

Depending on organizational requirements, you can customize `ApplicationModuleDetectionStrategy`. However, a custom strategy directly affects the architectural model, documentation, and runtime observability. Lock down one detection strategy and use it consistently across tests, generated documentation, and the live application configuration.

### 3.3. Nested Module or Internal Subpackage?

Use a nested module when the inner part:

- Has a **relatively independent business capability**, such as stock reservation vs. catalog lookup.
- Needs an **API between parts** of the parent module rather than letting them reach freely into every implementation detail.
- Has different rates of change, owners, or invariants that should be visible on the module graph.
- Needs dependencies, events, or execution times observed at a finer boundary than the parent module.

Keep an `internal` subpackage when the code is purely implementation organization, such as repository adapters, mappers, helpers, persistence classes, or a group of classes without a shared contract. Overusing nested modules inflates dependency counts and documentation without adding architectural insight.

## 4. Access Rules Among Parent, Child, and External Modules

Since Spring Modulith 1.3, a nested module has special access rules with its parent module and sibling nested modules.

| Relationship | Rule to apply |
|---|---|
| `inventory` → API of `inventory.reservation` | Allowed; the parent module can use a nested module's API |
| `inventory.reservation` → `inventory.internal` | A nested module can also reference internal parts of its parent module |
| `inventory.catalog` → API of `inventory.reservation` | Allowed to use types **exposed** by a sibling nested module |
| `inventory.catalog` → `inventory.reservation.internal` | Avoid depending on a sibling nested module's internals; boundary verification protects `internal` |
| `orders` → public API in `inventory` | Allowed unless forbidden by other dependency constraints |
| `orders` → `inventory.reservation` | Direct access to a nested module's API from outside is disallowed under default nesting boundaries |
| `orders` → `inventory.internal` | Disallowed to access another module's internals |
| `inventory.reservation` → public API of `orders` | Can reference another top-level module's API if allowed by dependency rules and cycle-free |

This creates an **outer boundary at the parent module** and **granular boundaries among nested modules**.

```mermaid
flowchart LR
    O["orders<br/>top-level module"]
    subgraph I["inventory — parent module"]
        F["InventoryOperations<br/>parent API"]
        P["inventory.internal<br/>shared logic"]
        R["reservation<br/>nested module API"]
        RI["reservation.internal<br/>internal"]
        C["catalog<br/>nested module API"]
        CI["catalog.internal<br/>internal"]
        F --> R
        R --> RI
        R --> P
        C --> CI
        C --> R
    end
    O -->|"Call parent API"| F
```

The diagram illustrates **one valid dependency flow**; not every project with two nested modules must create those exact edges. Notice that `orders` calls the `InventoryOperations` API exposed by the parent module, and the parent module delegates to `reservation`. This keeps the external surface stable even if the internal nested-module breakdown changes.

**Distinguishing API from Java visibility:** a `public` class in `reservation.internal` can still be imported by Java from another package, yet that **does not make** it a valid API in Spring Modulith. Catching these boundary-crossing references is the job of `ApplicationModules.verify()`.

## 5. Example: Building Parent and Nested Modules

### 5.1. Parent Module Exposes a Simple External Contract

API in the root package of `inventory`:

```java
// File: com/acme/shop/inventory/InventoryOperations.java
package com.acme.shop.inventory;

public interface InventoryOperations {
    boolean reserve(String sku, int quantity);
}
```

`orders` only needs to know the "reserve stock" capability, not which subpackage implements reservations. This reduces coupling to `inventory`'s internal nesting structure.

### 5.2. Nested Module Defines Its Own API

```java
// File: com/acme/shop/inventory/reservation/ReservationOperations.java
package com.acme.shop.inventory.reservation;

public interface ReservationOperations {
    boolean reserve(String sku, int quantity);
}
```

This API serves the parent module and sibling nested modules allowed to use it. If there is no need for communication between internal parts, you may not need an interface yet; design nested modules around responsibilities rather than mechanically forcing an interface in every package.

### 5.3. Placing Shared Rules in the Parent's Internal Package

```java
// File: com/acme/shop/inventory/internal/StockPolicy.java
package com.acme.shop.inventory.internal;

import org.springframework.stereotype.Component;

@Component
public class StockPolicy {
    public boolean isValidQuantity(int quantity) {
        return quantity > 0;
    }
}
```

`StockPolicy` is a `public` class so it can be referenced from other packages within the `inventory` area, while still residing in `inventory.internal`. Under nested module rules, code in a nested module may use internal types of its parent. **This is not a license for `orders` or another top-level module to import `StockPolicy`.**

### 5.4. Implementation in the Nested Module's Internal Package

```java
// File: com/acme/shop/inventory/reservation/internal/ReservationService.java
package com.acme.shop.inventory.reservation.internal;

import com.acme.shop.inventory.internal.StockPolicy;
import com.acme.shop.inventory.reservation.ReservationOperations;
import org.springframework.stereotype.Service;

@Service
class ReservationService implements ReservationOperations {

    private final StockPolicy policy;

    ReservationService(StockPolicy policy) {
        this.policy = policy;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        // Only illustrates class wiring:
        // must add SKU checks, stock checks, transactions, write concurrency ...
        return sku != null && !sku.isBlank()
                && policy.isValidQuantity(quantity);
    }
}
```

This code illustrates **module boundaries**, not a production-grade stock reservation algorithm. Production systems require accurate inventory consistency and concurrency handling. Spring Modulith does not magically solve transactional consistency simply because classes live inside a nested module.

### 5.5. Parent Module Coordinates the Nested Module

```java
// File: com/acme/shop/inventory/internal/InventoryFacade.java
package com.acme.shop.inventory.internal;

import com.acme.shop.inventory.InventoryOperations;
import com.acme.shop.inventory.reservation.ReservationOperations;
import org.springframework.stereotype.Service;

@Service
class InventoryFacade implements InventoryOperations {

    private final ReservationOperations reservations;

    InventoryFacade(ReservationOperations reservations) {
        this.reservations = reservations;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        return reservations.reserve(sku, quantity);
    }
}
```

External callers inject the public `InventoryOperations` interface, while the `InventoryFacade` implementation sits inside the parent module's internal area. The parent module is responsible for turning detailed internal architecture into a clean API for peer modules.

### 5.6. Other Modules Only Know the Parent Module's API

```java
// File: com/acme/shop/orders/OrderPlacement.java
package com.acme.shop.orders;

import com.acme.shop.inventory.InventoryOperations;
import org.springframework.stereotype.Service;

@Service
public class OrderPlacement {

    private final InventoryOperations inventory;

    public OrderPlacement(InventoryOperations inventory) {
        this.inventory = inventory;
    }

    public boolean place(String sku, int quantity) {
        return inventory.reserve(sku, quantity);
    }
}
```

**Boundary-violation case:**

```java
// Do not write in com.acme.shop.orders:
import com.acme.shop.inventory.reservation.ReservationOperations;

// orders is bypassing inventory's API to access the nested module directly.
```

If `orders` needs a new capability from `reservation`, consider extending the contract on `inventory` or redesigning the agreed boundary. Never move packages solely to get past the compiler.

## 6. Understanding `@NamedInterface` with Nested Modules

Spring Modulith distinguishes a module's default API (usually public types in its base package) from **named interfaces** for API segments intentionally exposed from subpackages.

For example, if the parent module needs to expose an SPI group to another module:

```java
// File: com/acme/shop/inventory/spi/package-info.java
@org.springframework.modulith.NamedInterface("spi")
package com.acme.shop.inventory.spi;
```

The annotated package becomes a named interface of the enclosing module per package analysis rules. Another module can restrict its dependencies using syntax like `inventory :: spi` in `allowedDependencies` when genuinely needed.

Keep three limitations in mind:

1. **A named interface is not a nested module.** The `inventory.spi` package does not become an independent application module merely by having `@NamedInterface`.
2. **A nested module does not automatically become the parent module's public API.** An API in `inventory.reservation` still obeys nested-module rules even when its types are declared `public`.
3. **`allowedDependencies` is not a universal fix for boundary mistakes.** It restricts allowed dependencies against the modeled structure; you must first get module detection and API exposure right.

Nested modules are most useful when `reservation` serves its parent or siblings while clients outside `inventory` go through a parent-level facade. If broader external access is desired, reconsider whether that capability should be a peer module rather than accidentally opening all internals.

## 7. Verifying the Model with `ApplicationModules`

### 7.1. Checking Dependencies and Boundaries

In your application's test sources, you can write a test using `spring-modulith-starter-test` (or the equivalent dependencies for your project version):

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTests {

    @Test
    void moduleBoundariesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` checks architectural rules including:

- No dependency cycles among detected application modules.
- No references to another module's internals across restricted boundaries.
- Compliance with `allowedDependencies` when a module declares an allowlist.
- Other extension rules if corresponding dependencies/extensions are configured.

Distinguish **module-level dependency cycles** from methods calling one another. A cyclic module graph is worth resolving even if functional tests currently pass.

### 7.2. Proving a Package Is Actually Recognized as a Child Module

An additional test can query by package and parent/child relationships:

```java
package com.acme.shop;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class NestedModuleDetectionTests {

    @Test
    void reservationIsNestedInsideInventory() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        var inventory = modules.getModuleForPackage(
                "com.acme.shop.inventory").orElseThrow();
        var reservation = modules.getModuleForPackage(
                "com.acme.shop.inventory.reservation").orElseThrow();

        assertThat(modules.getParentOf(reservation))
                .contains(inventory);

        modules.verify();
    }
}
```

`getParentOf(…)` is available in nested-module-capable APIs starting in Spring Modulith 1.3. This test prevents a silent mistake: a folder tree looks like a nested module, yet the framework still treats the whole package as an internal part of the parent.

**When this test fails:** check the annotation on the right `package-info.java`, the package declaration, the Spring Boot application's root package, and the active detection strategy. If `reservation` has no scanned/imported classes or its definition was excluded by custom configuration, check code visibility in the test environment.

### 7.3. Negative Test to Prove Boundaries Work

On an experimental branch, temporarily change `OrderPlacement` to inject `ReservationOperations` directly. Re-run `ArchitectureTests`; depending on version and configuration, `verify()` should report a boundary violation when an external module attempts to use the nested module without permission.

Then restore the dependency through `InventoryOperations` and run again. Do not leave violating code around just to keep a negative test passing. The goal is to prove **the rule is actually enforced**, avoiding tests that stay green only because elements were accidentally merged into the same module.

## 8. Generating the Module Graph and Boundary Documentation

A core goal of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** is keeping architecture represented by documentation generated from code rather than outdated hand-drawn diagrams.

Use Spring Modulith's `Documenter` inside a documentation test:

```java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generateArchitectureDocumentation() {
        ApplicationModules modules =
                ApplicationModules.of(ShopApplication.class);

        modules.verify();

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml()
                .writeModuleCanvases();
    }
}
```

Documentation is typically generated under `spring-modulith-docs` in the project's build output directory; the exact path depends on build configuration and version. `writeModulesAsPlantUml()` produces the system-wide diagram; `writeIndividualModulesAsPlantUml()` creates per-module views; `writeModuleCanvases()` records beans, events, and useful module metadata in tabular form. To create an aggregate document linking the generated artifacts, use `writeDocumentation()` as supported by your version.

When reviewing the artifacts:

1. Locate `inventory` and verify it contains the intended nested modules such as `reservation` and `catalog`.
2. Cross-check dependency edges among the parent module, nested modules, and `orders` against approved dependencies.
3. Compare the module canvases of `inventory` and `reservation` to see which beans/APIs/events belong to which boundary.
4. Integrate artifact generation into CI or your docs workflow; whenever packages or annotations change, review the diagram diff alongside code changes.

**Note:** diagrams render Spring Modulith's model; formatting and level of detail depend on `Documenter` options and version. Never treat "seeing a child box in the picture" as the sole proof. The `getParentOf(…)` test together with `verify()` provides automatable architectural verification.

## 9. Observing Nested Modules via Actuator

Spring Modulith exposes module information at runtime through Spring Boot Actuator, typically under `/actuator/modulith`.

To use it, the application needs compatible Spring Modulith Actuator and Spring Boot Actuator dependencies (or an integrated starter if provided by your version). In a test environment, expose the endpoint with matching configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,modulith
```

Query from an authorized machine in dev/test:

```bash
curl --fail --silent http://localhost:8080/actuator/modulith
```

The response is JSON describing the modules. Fields useful for diagnosing nested structures include:

| JSON property | Meaning |
|---|---|
| Module object key | Technical identifier of the recognized module |
| `basePackage` | Root Java package of the module |
| `displayName` | Human-readable display name of the module |
| `parent` (if present) | Parent module identifier |
| `nested` (if present) | List of child module identifiers |
| `dependencies[]` | Outgoing dependencies from the module and their dependency types |

Actual identifiers depend on module detection rules; **do not guess module ID strings solely from folder paths**. When inspecting:

- `inventory` must list the designed nested modules.
- Child modules must have `parent` pointing to the right parent module.
- No unexpected dependency edge from `orders` into `inventory` internals should appear.
- The runtime model must match the model verified in CI.

The endpoint exposes **architectural metadata** that can reveal internal structure. In production, expose it only behind authentication/authorization or on a private management network; never leave it open on the public Internet.

If CI detects nested modules while runtime does not, check dependency consistency and module detection configuration. **A detection strategy registered only in test sources may not be active at runtime**; place required configuration in production sources per Spring Modulith guidance and re-check Actuator.

## 10. Tracing: Observing Real Interactions Across Module Boundaries

Documentation and `verify()` reflect static dependencies; tracing shows **the calls and events that actually occurred** while the application ran.

Modules recognized by Spring Modulith can be instrumented at API boundaries via observability support, producing Micrometer spans. Library and artifact names vary across release lines; newer lines use `spring-modulith-observability-core` or the corresponding Insight starter. Meanwhile, the application needs Micrometer Tracing infrastructure and an exporter/collector matching your organization's observability stack.

An illustrative flow:

```mermaid
sequenceDiagram
    participant Http as HTTP Request
    participant Orders as orders
    participant Inventory as inventory (parent API)
    participant Reservation as inventory.reservation
    participant Store as reservation.internal

    Http->>Orders: placeOrder(sku, quantity)
    Orders->>Inventory: InventoryOperations.reserve()
    Inventory->>Reservation: ReservationOperations.reserve()
    Reservation->>Store: check/write reservation
    Store-->>Reservation: result
    Reservation-->>Inventory: true/false
    Inventory-->>Orders: true/false
    Orders-->>Http: result
```

With full instrumentation and a tracing backend, spans reveal where calls enter, processing durations, and traversal across module APIs. Span metadata can include attributes such as:

- `module.identifier`: module identifier.
- `module.name`: display name.
- `module.invocation-type`: invocation kind, such as bean invocation or event listener.
- `module.method`: executed method.

**Do not claim every method inside `internal` gets its own span.** Spring Modulith instrumentation focuses on interactions at recognized API entry points. If the goal is deep measurement of a database query, I/O operation, or private method, add appropriate instrumentation at that specific operation.

### 10.1. When Traces Do Not Show Nested Modules

Check in order:

1. Does `ApplicationModules` detect the nested module? Verify via tests/Actuator.
2. Does the called bean belong to an API surface monitored by instrumentation?
3. Does the call go through a Spring bean proxy, or is it self-invocation within the same object?
4. Has the application included the observability dependency, Micrometer Tracing bridge, and matching exporter?
5. Are sampling, collector settings, security policies, or context propagation breaking span linkage?

A valid diagram does not guarantee complete traces, and missing spans do not prove the module structure is wrong. Both sources complement each other.

## 11. Event Metrics and Context Propagation

Nested modules often communicate internally via method calls; for longer business flows or decoupled work, **application events** can be used. Spring Modulith supports observing event publications with metrics; examples from current releases include:

- Counter `module.events.published` for published events.
- Module- and event-type-specific counters like `module.events.published.$moduleIdentifier.$simpleEventTypeName`.
- Useful attributes/tags such as `module.identifier`, `module.name`, and `module.event.type`.

You can inspect metrics in your monitoring backend (or Actuator metrics when configured), though **exported series names may be normalized/transformed by the registry** such as Prometheus. Cross-check original names against actual exported names; never treat counter totals as sole proof that consumers succeeded.

### 11.1. Designing Event Types on the Right Boundary

If `orders` needs to receive an inventory-related event, the event type should live in an API area that `orders` is permitted to use, for example:

```java
// File: com/acme/shop/inventory/StockReserved.java
package com.acme.shop.inventory;

public record StockReserved(String sku, int quantity) {}
```

The nested `reservation` module can publish this event, while `orders` references `inventory`'s public event. Do not place an event that `orders` must import directly inside `inventory.reservation.internal`: that couples subscribers to implementation details and typically violates module boundaries.

If the event must be handled asynchronously, clearly specify `@EventListener`/`@TransactionalEventListener` semantics, transaction boundaries, idempotent re-execution, failed events, and delivery guarantees. Nested modules do not automatically provide durable delivery or exactly-once processing.

### 11.2. Why Can Traces Break During Asynchronous Processing?

Suppose `orders` publishes an event after completing a business action. A listener in another module uses `@Async` and runs on a thread pool. **The publishing thread's ThreadLocal trace context is not automatically present on every downstream worker thread.** If the executor does not propagate context, event listener spans may appear as a separate trace or lack a parent.

Solutions to evaluate for your Spring Boot/Micrometer version:

1. Use the context propagation mechanism suited to your executor and framework (such as `ContextPropagatingTaskDecorator` on supported Spring Framework versions).
2. Ensure the executor actually running the listener/`@Async` method has the decorator attached, rather than declaring an unused bean.
3. Verify trace IDs, parent-child spans, or span links according to synchronous/asynchronous flow semantics.
4. Carry a business correlation identifier in the event when lookups independent of sampling/tracing are needed; avoid relying exclusively on `ThreadLocal`.

An example **specific to environments using Spring Framework with `ContextPropagatingTaskDecorator`**—adjust the executor/`@Async` wiring for your application:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncExecutionConfiguration {

    @Bean(name = "moduleEventExecutor")
    ThreadPoolTaskExecutor moduleEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("module-event-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
```

To use this executor for async work, the application configuration must enable `@EnableAsync` and point `@Async("moduleEventExecutor")` to this exact bean, or configure the executor registration mechanism corresponding to the event multicaster. The snippet above **only defines the executor**; by itself it does not make listeners run asynchronously and does not replace Micrometer observation/tracing/exporter configuration.

**Be careful with PII:** never attach `orderId`, `customerId`, or high-cardinality event payloads as metric tags. They cause cardinality explosions and leak sensitive information. Prefer module identifier and event type as tags; store detailed lookup identifiers in controlled logs or trace attributes per data governance policies.

## 12. Testing Nested Modules at the Right Scope

Spring Modulith's `@ApplicationModuleTest` lets you bootstrap a single module and choose how dependencies are included:

| Mode | Scope |
|---|---|
| `STANDALONE` | Only the module under test (default) |
| `DIRECT_DEPENDENCIES` | The module under test plus modules it directly depends on |
| `ALL_DEPENDENCIES` | The module under test plus the entire dependency tree in the model |

A test placed in the package of the module to verify can look like:

```java
package com.acme.shop.inventory.reservation;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class ReservationIntegrationTests {

    @Test
    void startsModuleContext() {
        // Add assertions on beans/APIs/business rules in a real implementation.
    }
}
```

The default bootstrap mode does not guarantee every bean an implementation needs, especially when a nested module uses types in its parent module or another module. In that situation, distinguish:

- **Architectural error:** a reference forbidden by `verify()`. Do not widen bootstrap scope to mask this violation.
- **Missing valid bean in test:** an allowed API dependency is omitted because the test only bootstraps part of the app. Use a mock or pick an appropriate bootstrap mode.
- **Wrong module model:** annotations/detection caused the test to run with a different scope than expected. Re-run `getParentOf(…)` tests before modifying business code.

A solid test suite includes architecture tests, tests per nested module API, integration tests flowing from the parent module through nested modules, and event/tracing tests when async processing exists. Fast architecture tests should run in CI; tests requiring Actuator/exporters belong in an appropriate integration environment.

## 13. Common Pitfalls When Handling Nested Modules

| Symptom | Possible cause | How to inspect and fix |
|---|---|---|
| Subpackage does not appear as a module | Missing `@ApplicationModule` in `package-info.java`; incompatible detection strategy | Query `getModuleForPackage`, `getParentOf`, and audit annotations |
| `verify()` reports internal access | Another module imports `*.internal` or reaches into a nested API from outside the parent | Route dependency through boundary-compliant API; consider a facade |
| Cycle appears between nested modules | Two parts call each other's logic bidirectionally | Separate responsibilities, move shared logic up to parent, or use events where suitable |
| `orders` needs a class in `reservation` | Parent API design does not cover the use case | Expose a public operation/event on `inventory` |
| Graph becomes cluttered after splitting nested modules | Created modules for helper packages lacking clear boundaries | Merge technical subpackages back into `internal` |
| CI and Actuator report different modules | Different detection configuration between tests and runtime | Align config/dependencies in production runtime sources |
| Traces omit nested modules | Missing instrumentation, API call bypassed proxy, sampling, or context propagation | Verify the static model first, then inspect the observation pipeline |
| Event metric exists, yet business state did not update | Event published, but listener failed/pending | Inspect event handling, transactions, retries, and error handling |
| `STANDALONE` test fails on missing bean | Valid dependency lies outside bootstrap scope | Use a mock or appropriate dependency bootstrap mode |
| Opening a module with `Type.OPEN` makes errors vanish | Widened the boundary instead of fixing dependencies | Use OPEN deliberately, mainly during legacy migration |

`@ApplicationModule(type = Type.OPEN)` can be useful during a transitional phase from legacy code; however, in a clean modular architecture, favor closed boundaries and explicit APIs. If you use OPEN, document the reason and a plan to narrow dependencies.

## 14. Refactoring a Large Module into Nested Modules

1. **Establish a baseline:** run `ApplicationModules.of(…).verify()` (if already clean) and generate the module graph and module canvases. Record dependencies, active APIs, and communicating events.
2. **Select responsibilities to split:** e.g., `inventory.reservation` and `inventory.catalog`. Other parts like persistence adapters stay `internal` if they have no distinct module contract.
3. **Define APIs:** decide which use cases are exposed by parent `InventoryOperations` and which APIs serve only parent/siblings.
4. **Place packages and annotations:** create `package-info.java` with `@ApplicationModule` in each nested module's base package; keep the application root package stable.
5. **Move implementations:** relocate nested module classes into their corresponding packages; prevent peer modules from importing internal classes or nested APIs directly.
6. **Verify architecture:** run `verify()` and parent/nested tests; resolve violations cleanly rather than disabling rules to get a green build.
7. **Update documentation:** regenerate module graphs and canvases; review changes to APIs, module identifiers, and dependencies.
8. **Verify runtime:** check `/actuator/modulith` in a test environment; compare `parent`/`nested`/`dependencies` against CI output.
9. **Check observability:** run a test flow through parent API → nested module, inspect spans/metrics with instrumentation enabled, and verify async if used.
10. **Deploy with monitoring:** watch latency, event processing, and errors after refactoring; compare against baseline before marking complete.

A good refactoring typically **does not force external clients to change the parent module's API**. If a nested module's part is promoted into a brand-new external API, evaluate versioning and impact on consuming modules rather than treating it as a mere package move.

## 15. Practical Scenario: Nested Module or Peer Module?

Suppose the system has these components:

- `inventory.catalog`: reads inventory catalog data.
- `inventory.reservation`: reserves quantities for orders.
- `orders`: creates orders and must reserve stock before confirming.

Option A: `orders` calls `inventory.reservation.ReservationOperations` directly. This couples `orders` to `inventory`'s internal structure and contradicts using a nested module as an internal building block of its parent.

Option B: `orders` calls `InventoryOperations.reserve(…)`, and the parent delegates internally to `reservation`. The main diagram stays simple (`orders → inventory`), while detailed modules can still be observed and documented inside `inventory`. This usually fits well when `reservation` belongs to the inventory business lifecycle.

Option C: extract `reservation` into a top-level module alongside `inventory` and `orders`. This fits better if reservations represent a distinct bounded context with independent APIs for multiple parts of the system, separate team ownership, and explicit dependency rules.

Choose based on **contracts and business independence**, not line counts. Spring Modulith gives you tools to verify that design; the tool does not decide bounded contexts on behalf of the development team.

## 16. Verified Hands-On Exercise

**Requirement:** build a small Spring Boot application with `inventory`, `orders`, and two nested modules `inventory.reservation` and `inventory.catalog`.

Follow these milestones:

1. Create the package tree shown in section 2. Initially omit `@ApplicationModule` from `reservation` and run the detection test; record which modules are found.
2. Add the annotation to the proper `package-info.java`, then verify `getParentOf(reservation)` returns `inventory`.
3. Implement `InventoryOperations` as in the example and have `orders` depend only on the parent API.
4. Intentionally add a reference from `orders` to `inventory.reservation.internal`, run `verify()` to observe the violation, then restore the proper design.
5. Generate PlantUML and module canvases; capture before/after visuals of marking the nested modules.
6. Enable Actuator on a test network and inspect the JSON to see `parent` and `nested`.
7. If tracing and metrics are available in your environment, invoke a use case passing through `orders → inventory → reservation`; cross-check the spans actually produced. If adding an async event handler, verify correlation and propagation.
8. Answer: should `reservation` become a top-level module? Justify based on dependencies, API consumers, and business ownership.

### Evaluation Criteria

| Criterion | Completed when |
|---|---|
| Accurate detection | Tests confirm the correct child and parent modules |
| Valid boundaries | `ApplicationModules.verify()` passes on the final design |
| No reverse/bypass coupling | `orders` only calls the parent API or approved top-level APIs |
| Clear documentation | Module graph and canvases accurately reflect the new breakdown |
| Runtime consistency | Actuator matches the model verified in tests |
| Proper observability | Traces/metrics reflect instrumented flows; async context is handled if used |
| Negative test performed | An access violation was caught before fixing |

## 17. Handoff Review Checklist

- [ ] Spring Modulith version supports nested application modules (1.3+).
- [ ] Internal subpackages and nested modules are intentionally distinguished.
- [ ] Every nested module has `@ApplicationModule` on its proper `package-info.java`.
- [ ] Detection strategy configuration is consistent across local tests, CI, and runtime.
- [ ] Parent module exposes a stable public API; peer modules do not access internals of parent or child.
- [ ] `verify()` enforces cycle checks, internal access protection, and allowed dependencies.
- [ ] `Documenter` documentation is regenerated after every module structure change.
- [ ] Actuator displays accurate `parent`/`nested`/`dependencies` and is access-controlled.
- [ ] Tracing/event metrics are configured and tested at boundaries needing observation.
- [ ] Context propagation is handled for event listeners/async flows.
- [ ] No metric tags or trace attributes carry unnecessary sensitive data.

## References

- [Spring Modulith — Fundamentals: Nested Application Modules](https://docs.spring.io/spring-modulith/reference/fundamentals.html): detection, annotations, and parent/child module access rules.
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html): `ApplicationModules.verify()` and dependency rules.
- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html): generating module graphs, PlantUML, and module canvases.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): Actuator, tracing, and event metrics.
- [Spring Modulith — Integration Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html): `@ApplicationModuleTest` and bootstrap modes.

**Remember:** a subpackage is merely code organization; a **nested application module** is an explicitly declared architectural boundary verified by Spring Modulith and visible in documentation and runtime observability. When working with nested modules, keep the parent module's external API clean, scope nested module APIs appropriately, and verify structure with `ApplicationModules`, `Documenter`, and Actuator.
