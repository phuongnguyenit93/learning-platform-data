# ApplicationModulesRuntime and the Runtime Model

Spring Modulith can use the module structure while a Spring Boot application is running. When module runtime support is added, the application can access the `ApplicationModules` model, verify architecture on startup, and execute initialization tasks in dependency order between modules.

A key distinction is that the module model describes the architectural structure derived from source code and packages. It is not a trace log of every call between beans while the application is operating. `ApplicationModulesRuntime` provides that model to the runtime; `RuntimeApplicationModuleVerifier` can use it to verify structure on startup; `ApplicationModuleInitializer` lets you run initialization tasks in topological order of the module graph.

## 1. Runtime support is provided by a separate module

To have Spring Modulith initialize the module model in a production application, add the `spring-modulith-runtime` artifact to the runtime classpath. With Gradle:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-runtime'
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

Use the Spring Modulith BOM or the Spring Boot dependency management selected by the project so that Modulith artifacts have compatible versions. Do not mix different versions across `spring-modulith-core`, `spring-modulith-runtime`, and related integrations.

When the runtime artifact is on the classpath, Spring Boot auto-configuration registers the main components:

| Component | Role |
|---|---|
| `ApplicationModulesRuntime` | Provides access to an initialized `ApplicationModules` model for the application |
| `SpringBootApplicationRuntime` | Identifies the Spring Boot application class as the starting point for module detection |
| `RuntimeApplicationModuleVerifier` | Verifies module structure on startup if the runtime verification property is enabled |
| Application-started listener | Invokes beans implementing `ApplicationModuleInitializer` after `ApplicationStartedEvent` |

Without `spring-modulith-runtime`, these runtime components are not auto-configured in this way. Architecture tests using `ApplicationModules.of(…).verify()` can still be run in the test source set via the corresponding test/core dependencies; runtime support addresses the need to use the model inside the running application.

## 2. How do ApplicationModulesRuntime and ApplicationModules differ?

`ApplicationModules` is the module model built from the application's root package. It contains the `ApplicationModule` instances, base packages, exposed APIs, and dependency relationships inferred from source code.

`ApplicationModulesRuntime` is a runtime class implementing `Supplier<ApplicationModules>`. It manages initializing the model for the application class and provides the model via its `get()` method. Per the API, bootstrapping is performed once per application class in the corresponding runtime. Because the installation documentation recommends declaring `spring-modulith-runtime` in `runtimeOnly` scope, application code can inject the JDK `Supplier<ApplicationModules>` interface instead of referencing the `ApplicationModulesRuntime` implementation directly.

```mermaid
flowchart TD
    app[Spring Boot application] --> runtime[ApplicationModulesRuntime]
    runtime -->|get()| model[ApplicationModules model]
    model --> orders[orders module]
    model --> inventory[inventory module]
    model --> customers[customers module]
```

Therefore, when you need to read the module structure inside a Spring bean while keeping the runtime dependency in `runtimeOnly` scope, inject `Supplier<ApplicationModules>`, then call `get()` to obtain the model:

```java
package com.acme.shop.diagnostics;

import java.util.List;
import java.util.function.Supplier;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.stereotype.Component;

@Component
public class ModuleCatalog {

    private final Supplier<ApplicationModules> modules;

    public ModuleCatalog(Supplier<ApplicationModules> modules) {
        this.modules = modules;
    }

    public List<String> modulePackages() {
        return modules.get().stream()
                .map(ApplicationModule::getBasePackage)
                .map(javaPackage -> javaPackage.getName())
                .toList();
    }
}
```

`ApplicationModulesRuntime` belongs to the `org.springframework.modulith.runtime` package; `ApplicationModules` and `ApplicationModule` belong to `org.springframework.modulith.core`. The runtime bean implements `Supplier<ApplicationModules>`, so Spring can inject the `Supplier<ApplicationModules>` abstraction when the application only needs to read the model. If the project intentionally puts `spring-modulith-runtime` on the compile classpath, you can inject the concrete `ApplicationModulesRuntime` type; doing so makes source code depend directly on the runtime implementation. The model provided via `get()` is a source of architectural information for querying, not a registry for registering or instantiating business beans.

## 3. Looking up modules and dependencies in the model

`ApplicationModules` lets you iterate over modules or look up a specific module. For example, retrieve the `orders` module and inspect its direct dependencies:

```java
package com.acme.shop.diagnostics;

import java.util.List;
import java.util.function.Supplier;

import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.stereotype.Component;

@Component
public class ModuleDependencyInspector {

    private final Supplier<ApplicationModules> modulesSupplier;

    public ModuleDependencyInspector(Supplier<ApplicationModules> modulesSupplier) {
        this.modulesSupplier = modulesSupplier;
    }

    public List<String> directDependenciesOfOrders() {
        ApplicationModules modules = modulesSupplier.get();

        ApplicationModule orders = modules.getModuleByName("orders")
                .orElseThrow(() -> new IllegalArgumentException("Unknown module: orders"));

        return orders.getDirectDependencies(modules)
                .uniqueModules()
                .map(ApplicationModule::getDisplayName)
                .toList();
    }
}
```

Some commonly used lookup APIs:

| API | Purpose |
|---|---|
| `modules.stream()` | Iterate over all modules |
| `modules.getModuleByName("orders")` | Find a module by name |
| `modules.getModuleByType(OrderService.class)` | Find the module containing a Java type |
| `modules.getModuleForPackage("com.acme.shop.orders")` | Find the module containing a package |
| `module.getBasePackage()` | Get the module's base package |
| `module.getDirectDependencies(modules)` | Get direct dependencies |
| `module.getAllDependencies(modules)` | Get direct and transitive dependencies |
| `module.getNamedInterfaces()` | Inspect exposed Named Interfaces |

When you need to check which module a class belongs to, `getModuleByType(…)` is more suitable than manually splitting package names as strings. When inspecting dependency relationships, distinguish `getDirectDependencies(…)` from `getAllDependencies(…)`; the latter includes transitive dependencies.

## 4. Using the runtime model to verify structure on startup

Runtime support can automatically verify the module arrangement when the application starts. Enable this feature in `application.yml`:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

The full property is `spring.modulith.runtime.verification-enabled`; its default value is `false`. When set to `true` and `spring-modulith-runtime` is on the runtime classpath, Spring Modulith registers `RuntimeApplicationModuleVerifier`. This component verifies the module structure on startup and causes startup to fail if a violation is detected.

The processing flow can be visualized as follows:

```mermaid
flowchart TD
    start[Spring Boot startup] --> auto[Runtime auto-configuration]
    auto --> build[Build ApplicationModules model]
    build --> enabled{verification-enabled?}
    enabled -->|false| continue[Continue startup]
    enabled -->|true| verify[Verify module arrangement]
    verify --> valid{No violations?}
    valid -->|yes| continue
    valid -->|no| fail[Abort startup]
```

Runtime verification adds a check gate when deploying or starting the application. It does not replace architecture tests in CI: CI catches errors early when source code changes, while runtime verification confirms that the running artifact still conforms to the module structure it was packaged with.

You should not enable the property before resolving known violations. If the application fails to start, read the error to identify the invalid dependency, internal package access, or module cycle; then fix the boundary, Named Interface, or `allowedDependencies` according to your architectural intent.

## 5. Custom module detection must reside in production sources

The runtime model is built from the application class and package structure present on the runtime classpath. If the project customizes `ApplicationModuleDetectionStrategy`, the implementation and strategy registration configuration must exist in production sources/resources so runtime support can see them.

For example, if the strategy is implemented in `src/test/java` and registered in `src/test/resources/META-INF/spring.factories`, architecture tests might detect modules by custom conventions while the production application uses the default rules. The two environments then produce two different module models.

Place the strategy implementation in `src/main/java` and factory registration in `src/main/resources/META-INF/spring.factories` if the runtime needs it. Afterward, check both architecture tests and runtime startup to confirm that both environments detect the same set of modules. Avoid letting test-only configuration dictate architecture that production is unaware of.

## 6. Running initialization tasks according to the dependency graph

An application may need to run module-specific tasks on startup, such as loading reference data or preparing a cache structure. If the `inventory` module depends on `catalog`, `catalog`'s initialization task needs to run before `inventory`'s task.

Spring Modulith provides `ApplicationModuleInitializer` to represent these tasks:

```java
package com.acme.shop.catalog;

import org.springframework.modulith.ApplicationModuleInitializer;
import org.springframework.stereotype.Component;

@Component
class CatalogInitializer implements ApplicationModuleInitializer {

    @Override
    public void initialize() {
        // Prepare reference data required for catalog.
    }
}
```

Another module can also declare an initializer:

```java
package com.acme.shop.inventory;

import org.springframework.modulith.ApplicationModuleInitializer;
import org.springframework.stereotype.Component;

@Component
class InventoryInitializer implements ApplicationModuleInitializer {

    @Override
    public void initialize() {
        // Initialize data that depends on catalog.
    }
}
```

Spring Modulith invokes initializers after `ApplicationStartedEvent` and orders them according to the module dependency graph. If `inventory` depends on `catalog`, `catalog`'s initializer runs before `inventory`'s initializer, even when the two initializers do not directly inject one another.

Initializers are only invoked when `spring-modulith-runtime` is on the classpath. The `ApplicationModuleInitializer` interface is in the `org.springframework.modulith` API package; if the project does not yet have `spring-modulith-api` or a starter providing this API on the compile classpath, add the appropriate compile dependency. Design initializers so they can run safely on every startup of each application instance. If an operation has side effects or updates shared data, ensure idempotency, handle concurrency across multiple instances, and separate tasks that belong to Flyway or a migration mechanism.

## 7. The runtime model is not runtime call tracing

`ApplicationModulesRuntime` provides the architectural model built from application source code and metadata. It is useful for looking up modules, packages, Named Interfaces, and dependencies. However, it does not automatically record every method call, HTTP request, or event that passes through modules.

| Need | Appropriate mechanism |
|---|---|
| Look up modeled modules and dependencies | `ApplicationModulesRuntime.get()` |
| Verify the module graph on startup | `spring.modulith.runtime.verification-enabled=true` |
| Check architecture in the pipeline | `ApplicationModules.of(…).verify()` in tests |
| Run initialization tasks in module order | `ApplicationModuleInitializer` |
| Observe actual calls or events while the application operates | Appropriate observability/tracing integration |

Do not use the module model as a data source for API usage frequency or traffic between modules. That information requires instrumentation and observability. Likewise, looking up a module in the model does not mean every bean in that module has been successfully initialized.

## 8. Common issues when using runtime support

| Symptom | Possible cause | What to check |
|---|---|---|
| Cannot inject `Supplier<ApplicationModules>` | Missing `spring-modulith-runtime` or auto-configuration is not activated | Check runtime dependencies and Spring Boot configuration |
| Runtime detects a different number of modules than tests | Custom detection strategy is only in the test source set | Move the strategy and factory registration into production sources/resources |
| Application fails to start after enabling verification | The module graph has violations | Read the violation and fix the dependency or package boundary |
| Initializer is not invoked | Runtime artifact is missing from the classpath or there is no initializer bean | Check dependencies, component scan, and bean registration |
| Initializer runs in an unexpected order | The dependency graph does not represent the required relationship | Declare proper architectural dependencies between modules |
| An initialization task runs multiple times in a multi-instance environment | Each starting instance can invoke the initializer | Design for idempotency or use an appropriate coordination/migration mechanism |

If you use a Spring Modulith starter that already includes runtime support in your current version, you do not necessarily need to declare the artifact separately again. Inspect your dependency tree and your project version's starter documentation to avoid adding duplicate or version-mismatched dependencies.

## 9. Process for introducing the runtime model into an application

1. Manage Spring Modulith versions consistently with the BOM or dependency management.
2. Add `spring-modulith-runtime` to the runtime classpath if the current starter does not already provide it.
3. Place custom module detection strategies and related configuration in production sources/resources.
4. Inject `Supplier<ApplicationModules>` in components that need to query architectural information and call `get()` to retrieve the model; only inject `ApplicationModulesRuntime` directly if the runtime artifact is also on the compile classpath.
5. Enable `spring.modulith.runtime.verification-enabled=true` only after architecture tests have already verified the module arrangement.
6. If data initialization according to the dependency graph is needed, implement `ApplicationModuleInitializer` and ensure operations are safe to re-run.
7. Test startup of the production artifact and keep `ApplicationModules.verify()` in CI.

## 10. Self-check exercises

Given the `com.acme.shop` application with `orders`, `inventory`, and `customers`, complete the following tasks:

1. Add `spring-modulith-runtime` to the runtime classpath and confirm Spring can inject `Supplier<ApplicationModules>`.
2. Write a bean that uses `modules.get().stream()` to list the base packages of the modules.
3. Look up the `orders` module using `getModuleByName("orders")`, then list its direct dependencies.
4. Enable `spring.modulith.runtime.verification-enabled=true` and start the application to confirm the module structure is checked.
5. Create two `ApplicationModuleInitializer` beans with a known dependency, log the invocation order, and confirm the foundational module is initialized before the consuming module.
6. Temporarily introduce a boundary violation in an experimental branch, observe that the application fails to start when runtime verification is enabled, then restore a valid dependency.

When finished, you should be able to explain that `ApplicationModules` is the model, `ApplicationModulesRuntime` is the access point to the model in the Spring runtime, the runtime verifier is the startup verification gate, and initializers are the mechanism for running tasks by dependency graph. These are related roles, not interchangeable ones.

## References

- [Spring Modulith — Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [API — ApplicationModulesRuntime](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/ApplicationModulesRuntime.html)
- [API — ApplicationModules](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [API — ApplicationModule](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
- [Spring Modulith — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
