# Runtime Verification

## ApplicationModuleInitializer and Module Initialization

In a modular monolith, each application module may need to perform work when the application starts: loading default data, preparing business configuration, checking initial state, or warming a cache. A challenge arises when one module's work depends on the initialization outcome of another module.

Spring Modulith provides `ApplicationModuleInitializer` to express module-level initialization tasks. When `spring-modulith-runtime` is present, Spring Modulith invokes initializers after the application has started and orders their execution according to the dependency graph between application modules. If the `orders` module depends on `catalog`, `catalog`'s initializer runs before `orders`'s initializer, even when the two initializers do not directly inject one another.

### 1. Why initialize according to the module graph?

Suppose an application has three modules:

```text
com.acme
├── catalog
│   ├── CatalogApi.java
│   └── internal
│       └── CatalogInitializer.java
├── orders
│   └── internal
│       └── OrdersInitializer.java
└── reporting
    └── internal
        └── ReportingInitializer.java
```

The `orders` module uses `catalog`'s API, and `reporting` uses `orders`'s API. Before the system accepts business requests, the team wants `catalog`'s default data to be prepared first, then `orders` to set up its configuration, and finally `reporting` to load aggregated data.

The dependency graph can be represented as follows:

```mermaid
flowchart LR
    C[Catalog initializer] --> O[Orders initializer]
    O --> R[Reporting initializer]
```

The arrows in the diagram represent initializer execution order. Module-level dependencies point in the opposite direction: `orders` depends on `catalog`, and `reporting` depends on `orders`. Spring Modulith uses the analyzed module structure itself to determine a valid initialization order.

If you manually order all initializers with a global `@Order` list, that ordering must be maintained by hand whenever new modules appear or dependencies change. `ApplicationModuleInitializer` ties execution order to the application's inherent dependency structure.

### 2. Enabling runtime support

`ApplicationModuleInitializer` is only invoked when the application has `spring-modulith-runtime` on the runtime classpath. With Gradle:

```kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-runtime")
}
```

With Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-runtime</artifactId>
    <scope>runtime</scope>
</dependency>
```

Manage versions using the Spring Modulith BOM or the project's existing dependency management so Spring Modulith modules use the same compatible version.

Spring Modulith also includes a configuration check to detect cases where an application declares beans implementing `ApplicationModuleInitializer` but lacks `spring-modulith-runtime`. If you encounter a message about the missing runtime dependency, fix the runtime classpath and dependency management instead of manually calling `initialize()` from another listener.

When runtime support is active, Spring Boot auto-configuration registers supporting components such as `ApplicationModulesRuntime` to access the application module model, `SpringBootApplicationRuntime` to identify the main application class, and an event listener to invoke `ApplicationModuleInitializer` beans. Runtime support can also register module structure verification on startup if the corresponding property is enabled.

### 3. Writing an initializer per module

An initializer is a Spring bean implementing the `org.springframework.modulith.ApplicationModuleInitializer` interface. The interface has a single `initialize()` method to execute module initialization logic.

For example, the `catalog` module needs to ensure default product categories exist:

```java
package com.acme.catalog.internal;

import org.springframework.modulith.ApplicationModuleInitializer;
import org.springframework.stereotype.Component;

@Component
class CatalogInitializer implements ApplicationModuleInitializer {

    private final CategoryRepository categories;

    CatalogInitializer(CategoryRepository categories) {
        this.categories = categories;
    }

    @Override
    public void initialize() {
        categories.createDefaultsIfMissing();
    }
}
```

`CategoryRepository` represents an internal persistence component of the `catalog` module. The `createDefaultsIfMissing()` method is designed so it can be re-run without creating duplicate records.

The `orders` module depends on `catalog` through a public contract:

```java
package com.acme.catalog;

public interface CatalogApi {

    String defaultCurrency();
}
```

`orders`'s initializer uses that API to set up initial configuration:

```java
package com.acme.orders.internal;

import com.acme.catalog.CatalogApi;
import org.springframework.modulith.ApplicationModuleInitializer;
import org.springframework.stereotype.Component;

@Component
class OrdersInitializer implements ApplicationModuleInitializer {

    private final CatalogApi catalog;
    private final OrderSettingsRepository settings;

    OrdersInitializer(CatalogApi catalog, OrderSettingsRepository settings) {
        this.catalog = catalog;
        this.settings = settings;
    }

    @Override
    public void initialize() {
        settings.createDefaultsIfMissing(catalog.defaultCurrency());
    }
}
```

Because `orders` references `CatalogApi`, Spring Modulith recognizes the dependency from `orders` to `catalog` in the module model. When runtime support invokes initializers, `CatalogInitializer` runs before `OrdersInitializer`. Ordering is based on inter-module dependencies and does not require the two initializers to call each other directly.

Place each initializer in a package belonging to the module it initializes. Use constructor injection for required repositories and APIs so the initializer's dependencies are explicit in source code.

### 4. When are initializers invoked?

Spring Modulith registers an event listener for `ApplicationStartedEvent`. This event is published after the Spring `ApplicationContext` has been refreshed and before Spring Boot invokes `ApplicationRunner` or `CommandLineRunner` beans.

High-level startup flow:

```mermaid
flowchart TD
    A[SpringApplication.run] --> B[Create and refresh ApplicationContext]
    B --> C[ApplicationStartedEvent]
    C --> D[Spring Modulith sorts initializers by dependency]
    D --> E[CatalogInitializer.initialize]
    E --> F[OrdersInitializer.initialize]
    F --> G[ApplicationRunner / CommandLineRunner]
    G --> H[ApplicationReadyEvent]
```

This creates a clear boundary between Spring bean creation and initializers performing module work. Bean constructors, `@PostConstruct`, and bean lifecycle callbacks still run during bean creation or initialization; they are not automatically ordered by the application module graph.

Therefore, place work that requires module ordering inside `initialize()`. Do not place operations that need to wait for another module's data inside constructors or `@PostConstruct` expecting Spring Modulith to orchestrate them. Spring still needs to create the beans before publishing `ApplicationStartedEvent`; initializer ordering governs only the `initialize()` calls.

### 5. What ordering is guaranteed?

Spring Modulith sorts initializers based on the application module dependency graph. The core rule is that a foundational module is initialized before modules that depend on it.

| Relationship between modules | Initializer order |
|---|---|
| `orders` depends on `catalog` | `CatalogInitializer` runs before `OrdersInitializer` |
| `reporting` depends on `orders`, and `orders` depends on `catalog` | `Catalog`, then `Orders`, then `Reporting` |
| Two modules do not depend on each other | No business order between the two initializers is guaranteed by the dependency graph |
| Two initializers in the same module | The module graph does not express ordering between initializers within the same module |

If two initializers within the same module need a specific order, combine the interdependent steps into one initializer and call them in an explicit sequence. If two independent modules need an ordered workflow, model that workflow with a coordinator component that has explicit responsibility. Do not create artificial dependencies just to force startup order.

### 6. Combining with runtime verification

Runtime support also provides an option to verify the application module structure when the application starts. It can be enabled with configuration:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

In Spring Modulith versions that support runtime verification (starting from 2.0), when enabled, `RuntimeApplicationModuleVerifier` checks the module model and fails startup if violations are detected. This helps catch changes that introduce dependency cycles or invalid API access early when deploying the application.

Runtime verification and `ApplicationModuleInitializer` solve two different problems:

- Runtime verification checks whether the module structure complies with architectural rules.
- Initializers execute initialization logic in module dependency order.

Both can be used in the same application. Structural checks do not replace initialization logic, and initializers do not make an invalid dependency valid.

### 7. Designing initializers safely for application startup

Initializers are invoked every time the application context starts. In a multi-replica deployment environment, each application instance can invoke its initializers. Therefore, initialization logic must be designed for real operational conditions.

**Prefer idempotent operations.** Use methods such as `createIfMissing`, `putIfAbsent`, or upserts with unique keys. If a process restarts after an initializer has partially run, the next run must not create duplicate data or corrupt state.

**Distinguish per-instance work from cluster-wide work.** Warming a local cache for each instance fits an initializer well. Work that must run only once across the cluster—such as creating a shared dataset or triggering a one-time command—needs a coordination mechanism such as a distributed lock, leader election, or unique database constraints. Do not rely on `ApplicationModuleInitializer` to guarantee single-replica execution.

**Keep scope within the module.** An initializer should only prepare state belonging to its module's responsibility. If `orders` needs data from `catalog`, use `catalog`'s public API; do not access that module's internal repositories or tables.

**Keep startup duration predictable.** Avoid loading large datasets or making many synchronous network calls inside an initializer when the application needs to become ready quickly. For long-running tasks, consider a stateful, retryable, and observable background workflow instead of prolonging startup.

**Define error-handling behavior.** If foundational data is mandatory for serving requests, let initialization failures surface clearly and prevent the application from running in a broken state. For optional work or dependencies on services that may be temporarily unavailable, design explicit retry or recovery mechanisms; never silently swallow all exceptions.

### 8. What initializers do not replace

| Mechanism | Primary responsibility | When to use |
|---|---|---|
| Constructor injection | Provide dependencies to a bean | Declaring required collaborators for an initializer or service |
| `@PostConstruct` | Callback initializing a bean after its dependencies are injected | Validating or preparing bean-specific state, without requiring module-level ordering |
| `ApplicationRunner` / `CommandLineRunner` | Run logic after the application context has initialized | Application-level bootstrap tasks not requiring module dependency graph ordering |
| `ApplicationModuleInitializer` | Run initialization logic in application module dependency order | Bootstrapping data or state owned by a module |
| Flyway or Liquibase | Manage and apply schema/database migrations | Controlled schema structure changes or versioning |

Do not use an initializer as a replacement for migrations. If schema changes are needed, use a migration tool to manage versions and migration order. Initializers are better suited for preparing application data or state after the context has been created.

### 9. Implementation checklist

- [ ] Added `spring-modulith-runtime` to the runtime classpath with consistent version management.
- [ ] Each initializer is a Spring bean implementing `ApplicationModuleInitializer`.
- [ ] Initialization logic is placed in `initialize()`, not relying on constructor or `@PostConstruct` ordering.
- [ ] Dependencies between modules are expressed through APIs and the actual module structure.
- [ ] No reliance on ordering between independent modules or between initializers in the same module.
- [ ] Operations are safe to re-run when the application restarts.
- [ ] Cluster-wide once-only work has its own coordination mechanism.
- [ ] Runtime verification is enabled if startup module structure verification is desired.

`ApplicationModuleInitializer` helps place bootstrap logic in the module that owns it and lets Spring Modulith orchestrate ordering via the dependency graph. Combined with idempotent operations, clear module APIs, and appropriate runtime checks, starting a modular monolith becomes more predictable and easier to operate.

### References

- [Spring Modulith — Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [Spring Modulith API — `ApplicationModuleInitializer`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModuleInitializer.html)
- [Spring Modulith API — Runtime Verification](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/autoconfigure/SpringModulithRuntimeAutoConfiguration.RuntimeApplicationModuleVerifier.html)
- [Spring Boot — Application Events and Listeners](https://docs.spring.io/spring-boot/reference/features/spring-application.html)
