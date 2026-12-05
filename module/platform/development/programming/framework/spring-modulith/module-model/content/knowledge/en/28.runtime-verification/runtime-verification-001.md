# What Components Does `spring-modulith-runtime` Provide?

`spring-modulith-runtime` adds the ability to use the application module model while a Spring Boot application is running. This artifact enables Spring Boot auto-configuration to provide runtime components: accessing `ApplicationModules`, identifying the application environment, verifying the module arrangement on startup if enabled, and invoking `ApplicationModuleInitializer` instances in module dependency order.

Starting with Spring Modulith 2.0, runtime support can also customize Flyway to run migrations per application module. These features let the application use the module model during the runtime lifecycle, alongside using the model in architecture tests, documentation, and module integration tests.

After this lesson, you will be able to:

- Explain the purpose of the `spring-modulith-runtime` artifact.
- Identify the roles of `ApplicationModulesRuntime` and `SpringBootApplicationRuntime`.
- Enable runtime module verification with `spring.modulith.runtime.verification-enabled`.
- Write an `ApplicationModuleInitializer` and understand execution order based on the dependency graph.
- Enable module-aware Flyway migrations with `spring.modulith.runtime.flyway-enabled`.
- Distinguish runtime support from Actuator, observability, and test support.

## 1. How does runtime support differ from module verification in tests?

Spring Modulith lets you build the module model via `ApplicationModules.of(ShopApplication.class)` and call `verify()` in architecture tests. That approach checks code structure during test execution. Once the application is deployed, if you want features directly tied to the module model, you need runtime support.

The `spring-modulith-runtime` artifact registers components via Spring Boot auto-configuration. These components can use the application module arrangement inside the running Spring `ApplicationContext`.

```mermaid
flowchart TD
    app["Spring Boot application"] --> runtime["spring-modulith-runtime"]
    runtime --> modules["ApplicationModulesRuntime"]
    runtime --> appRuntime["SpringBootApplicationRuntime"]
    runtime --> verifier["RuntimeApplicationModuleVerifier"]
    runtime --> listener["ApplicationModuleInitializer listener"]
    modules --> model["Application module model"]
    model --> verifier
    model --> listener
```

These components are registered automatically when the artifact is present on the runtime classpath. In particular, the runtime verifier only performs verification when the `spring.modulith.runtime.verification-enabled` property is enabled. `ApplicationModuleInitializer` beans are only invoked when runtime support is present.

## 2. Adding `spring-modulith-runtime` to the application

If the project manages dependencies directly, add the artifact to the runtime scope.

Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-runtime</artifactId>
    <scope>runtime</scope>
</dependency>
```

Gradle:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-runtime'
}
```

Use the same Spring Modulith version managed by the project's BOM or dependency management. If you already use `spring-modulith-starter-core`, the runtime artifact is usually pulled in transitively by the starter; check your existing dependency configuration before declaring a direct dependency.

Runtime support uses ArchUnit to analyze the module model and JGraphT to sort modules in dependency order. Therefore, adding this artifact also brings the required dependencies into the application's runtime.

## 3. `ApplicationModulesRuntime`: accessing the module model at runtime

`ApplicationModulesRuntime` is the bootstrap component for initializing and providing `ApplicationModules` at runtime. It ensures the module model is initialized once per application class instead of each consumer re-analyzing the codebase.

This class implements `Supplier<ApplicationModules>`, so you can obtain the module model by calling `get()`:

```java
package com.acme.shop.infrastructure;

import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.runtime.ApplicationModulesRuntime;
import org.springframework.stereotype.Component;

@Component
class ModuleModelInspector {

    private final ApplicationModulesRuntime modulesRuntime;

    ModuleModelInspector(ApplicationModulesRuntime modulesRuntime) {
        this.modulesRuntime = modulesRuntime;
    }

    void printModules() {
        ApplicationModules modules = modulesRuntime.get();
        modules.forEach(System.out::println);
    }
}
```

The example illustrates how a Spring bean receives the module model provided by runtime support. The application can use this model for components that need to look up modules, dependencies, or package ownership at runtime.

You should not create `ApplicationModules.of(...)` on every request or every service call. The module model describes the code structure of the application, not business data that changes per request. Let runtime support manage the initialization lifecycle and only access the model when a feature genuinely needs it.

## 4. `SpringBootApplicationRuntime`: identifying the running application

`SpringBootApplicationRuntime` is an implementation of the `ApplicationRuntime` abstraction, built from the Spring `ApplicationContext` and the class annotated with `@SpringBootApplication`.

It provides information so runtime support can identify:

- The main Spring Boot application class.
- The application identifier.
- The actual bean type when a bean is wrapped by a proxy.
- Whether a type belongs to an application package or an external framework.

This component serves as the foundation for `ApplicationModulesRuntime`: runtime support needs to know which application class is the starting point for building the module model and which types belong to application code.

Normally, you do not need to create `SpringBootApplicationRuntime` manually. The Spring Boot auto-configuration in `spring-modulith-runtime` registers it along with the related runtime components.

## 5. `RuntimeApplicationModuleVerifier`: verifying modules on startup

Runtime support can verify the application module arrangement during application startup. The component responsible for this is `RuntimeApplicationModuleVerifier`.

By default, runtime verification is disabled. Enable it in `application.properties`:

```properties
spring.modulith.runtime.verification-enabled=true
```

Or in `application.yml`:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

When enabled, the runtime verifier checks the module arrangement and causes startup to fail if violations are detected. The core rules correspond to Spring Modulith module verification, such as:

- The dependency graph between modules has no cycles.
- A module does not access internal packages of another closed module.
- Dependencies comply with `allowedDependencies` if the module declares an allowlist.
- Configured additional verifications can also be applied according to `VerificationOptions`.

This helps catch architectural violations in the deployment environment even when a change was not caught in an earlier test step.

Runtime verification does not replace architecture tests in CI. Tests remain the fast feedback loop for developers; runtime verification is an additional safeguard when the application starts. If you enable this property in production, ensure that any detection strategy, custom module metadata, and required verification customizations are present in production sources/classpath.

## 6. `ApplicationModuleInitializer`: initializing modules by dependency graph

Some modules need to perform specific work when the application starts, for example:

- Loading initial reference data.
- Checking or synchronizing metadata owned by the module.
- Preparing required registries or internal structures.
- Registering default data before dependent modules use it.

If module B depends on module A, A's initialization needs to run before B's. Using `@Order` or `Ordered` can order callbacks manually, but that order easily drifts when the dependency graph changes. Spring Modulith provides the `ApplicationModuleInitializer` interface so initializer invocation order follows the module dependency structure.

For example, the `catalog` module prepares reference data:

```java
package com.acme.shop.catalog;

import org.springframework.modulith.ApplicationModuleInitializer;
import org.springframework.stereotype.Component;

@Component
class CatalogInitializer implements ApplicationModuleInitializer {

    @Override
    public void initialize() {
        // Prepare reference data owned by catalog.
    }
}
```

The `checkout` module depends on `catalog` and has its own initializer:

```java
package com.acme.shop.checkout;

import org.springframework.modulith.ApplicationModuleInitializer;
import org.springframework.stereotype.Component;

@Component
class CheckoutInitializer implements ApplicationModuleInitializer {

    @Override
    public void initialize() {
        // Prepare initial state of checkout.
    }
}
```

If the dependency graph has an edge `checkout → catalog`, `catalog`'s initializer is called before `checkout`'s initializer. Spring Modulith sorts initializers in topological order of the module dependency graph, even when the two initializers do not directly inject one another.

```mermaid
flowchart TD
    catalog["catalog initializer"] --> checkout["checkout initializer"]
    note["catalog is a dependency of checkout"] -.-> catalog
```

Initializers are Spring beans in the application context. They are invoked via an `ApplicationStartedEvent` listener registered by runtime support. If `spring-modulith-runtime` is not on the classpath, beans implementing `ApplicationModuleInitializer` will not be invoked by runtime support.

Keep initializers concise, safe to run repeatedly, and focused solely on preparing state owned by the module. Do not turn initializers into a place for executing full business workflows or rely on an arbitrary order among multiple initializers within the same module.

## 7. Module-aware Flyway migrations

Starting with Spring Modulith 2.0, runtime support can customize Flyway so that each application module manages migrations for the persistent data it owns.

This feature is disabled by default. Enable it with:

```properties
spring.modulith.runtime.flyway-enabled=true
```

Or YAML:

```yaml
spring:
  modulith:
    runtime:
      flyway-enabled: true
```

With the default Flyway configuration using `classpath:db/migration`, Spring Modulith organizes migrations into two scopes:

```text
src/main/resources/db/migration
├── __root
│   └── V1__create_shared_schema.sql
├── catalog
│   └── V1__create_products.sql
└── checkout
    └── V1__create_orders.sql
```

- `db/migration/__root` contains shared migrations, using Flyway's default tracking table.
- `db/migration/{moduleIdentifier}` contains module-specific migrations, with each module having a tracking table `flyway_schema_history_{moduleIdentifier}`.
- Module-specific migrations are configured with baseline version `0` and baseline on migrate.
- Migrations are executed in the order of the module dependency graph.

For example, if `checkout` depends on `catalog`, `catalog`'s migrations are executed before `checkout`'s migrations. Version numbers are managed within each module's scope, so there is no need to maintain a global version sequence across all modules.

In module tests, Spring Modulith only runs the root migrations and the migrations of the modules participating in the test run. This prevents a module test from having to run migrations for the entire application. By default, runtime support executes migrations for all modules that have migration files; you can register a `MigrationFilter` bean if you need to customize the scope.

This feature requires Flyway to be configured in the application and the property `spring.modulith.runtime.flyway-enabled=true`. If you do not use Flyway or want to keep a single application-wide migration strategy, you do not need to enable this property.

## 8. Distinguishing runtime from Actuator, observability, and test support

Spring Modulith artifacts have distinct responsibilities. You should not treat `spring-modulith-runtime` as the entirety of production-ready features.

| Artifact/component | Role |
|---|---|
| `spring-modulith-runtime` | Bootstraps the module model at runtime, runtime verification, module initializers, and module-aware Flyway support |
| `spring-modulith-actuator` | Exposes the module structure via the `modulith` Actuator endpoint |
| `spring-modulith-observability-core` | Observability infrastructure for module interactions and event publications |
| `spring-modulith-test` | `@ApplicationModuleTest`, module slicing, and module testing support |
| `spring-modulith-core` | Module model analysis and core verification APIs |

For example, if you want to view the module arrangement via `GET /actuator/modulith`, you need the corresponding Actuator support, typically provided via `spring-modulith-starter-insight`. Simply adding `spring-modulith-runtime` does not create this Actuator endpoint.

Similarly, the runtime verifier checks the module structure on startup; it is not a tool for tracing every call between modules during request handling. To observe actual runtime interactions, you need separate observability support.

## 9. Custom module detection must reside in production sources

Runtime support builds the module model from the configuration and metadata available when the application runs. If the project has a custom `ApplicationModuleDetectionStrategy` or other module detection customizations, place them in `src/main/java` and configure them in `src/main/resources`.

If a custom strategy only exists in `src/test/java`, architecture tests may detect modules according to custom conventions while the production application lacks that implementation on the classpath. Runtime support may then build a module model different from the one verified by tests.

Ensure the following parts are consistent between tests and runtime:

1. The `@SpringBootApplication` class used as the root.
2. `@Modulithic` and `additionalPackages`.
3. `spring.modulith.detection-strategy`.
4. Custom `ApplicationModuleDetectionStrategy`, if any.
5. `@ApplicationModule`, named interfaces, and `allowedDependencies`.
6. Fully qualified module identifiers, if enabled.

## 10. Common errors

| Symptom | Common cause | Resolution |
|---|---|---|
| `ApplicationModulesRuntime` bean not found | `spring-modulith-runtime` is not on the runtime classpath or auto-configuration is not enabled | Check dependencies and Spring Boot configuration |
| `ApplicationModuleInitializer` is not called | Runtime artifact is not on the classpath or the initializer is not a Spring bean | Add runtime support and register the initializer with `@Component` or an appropriate bean mechanism |
| Initializer runs in an unexpected order | The dependency graph does not reflect the required relationship or module detection is incorrect | Check module dependencies and the actual module model |
| Application stops during startup | Runtime verification is enabled and the module arrangement has violations | Read the verification error, fix the dependency/API boundary, and restart |
| Tests pass but runtime verifier fails | Custom detection is only in test sources or test/runtime configurations differ | Move custom detection into production sources and synchronize configurations |
| Migrations do not run per module | Flyway is missing or `flyway-enabled` is not enabled | Check Flyway dependency, location, and property |
| `/actuator/modulith` is not available | Only the runtime artifact was added | Add the appropriate Actuator support and expose the endpoint per Spring Boot configuration |

## 11. Takeaways

`spring-modulith-runtime` activates runtime support through Spring Boot auto-configuration. `ApplicationModulesRuntime` provides the module model; `SpringBootApplicationRuntime` identifies the application; `RuntimeApplicationModuleVerifier` checks the module arrangement when `spring.modulith.runtime.verification-enabled` is enabled; and an event listener invokes `ApplicationModuleInitializer` beans in dependency order. Starting in Spring Modulith 2.0, `spring.modulith.runtime.flyway-enabled` also enables running migrations per module and according to the dependency graph. The runtime artifact is distinct from Actuator, observability, and test support; choose the right artifact for the functionality your application needs.

## References

- [Spring Modulith 2.2 – Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [Spring Modulith 2.2 – Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith API – `ApplicationModulesRuntime`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/ApplicationModulesRuntime.html)
- [Spring Modulith API – `ApplicationModuleInitializer`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModuleInitializer.html)
- [Spring Modulith API – `SpringBootApplicationRuntime`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/SpringBootApplicationRuntime.html)
- [Spring Modulith API – `RuntimeApplicationModuleVerifier`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/autoconfigure/SpringModulithRuntimeAutoConfiguration.RuntimeApplicationModuleVerifier.html)
