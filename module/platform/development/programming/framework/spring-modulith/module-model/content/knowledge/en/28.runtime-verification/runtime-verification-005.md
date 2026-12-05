# Verifying the Model at Startup

In a modular monolith, the module model describes application modules, exposed APIs, and the dependency relationships between them. Teams typically verify the model with `ApplicationModules.verify()` in architecture tests to catch dependency cycles, internal package access, or dependencies outside an allowlist. However, a test that only runs in CI does not by itself guarantee that every deployment starts with the exact configuration and classpath that were verified.

Spring Modulith provides runtime verification to check the application module arrangement during application startup. When enabled, the framework builds the module model itself and verifies architectural rules; if violations are found, startup is halted. This serves as an additional safeguard at runtime, preventing the application from continuing to run with an invalid module arrangement.

## 1. What problem does runtime verification solve?

Suppose an e-commerce application has the following modules:

```text
com.acme.shop
├── ShopApplication.java
├── order
│   ├── OrderManagement.java
│   └── internal
│       └── OrderRepository.java
├── inventory
│   └── InventoryManagement.java
└── shipping
    └── ShippingService.java
```

During development, the team may have run architecture tests and confirmed:

- There are no dependency cycles between modules.
- Modules only access exposed API packages or Named Interfaces.
- Dependencies comply with `allowedDependencies` if a module declares an allowlist.

Later, a change might accidentally introduce a reference to `order.internal.OrderRepository` into `shipping`. If architecture tests are skipped in some pipeline, or the deployment environment has a different classpath/configuration, the violation can reach application startup.

Runtime verification adds a check right when the application is starting. When the module model violates rules, the application fails to complete startup successfully. As a result, an artifact containing an invalid module arrangement can be caught immediately when deployed.

## 2. Adding `spring-modulith-runtime` to the runtime classpath

Runtime support is provided by the `spring-modulith-runtime` artifact. With Gradle, you can declare:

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

If the project manages versions with the Spring Modulith BOM, you do not need to specify a separate version for the artifact. Some starters already bring runtime support into the dependency graph; for example, `spring-modulith-starter-core` includes `spring-modulith-runtime` at runtime scope. Check the starter you are using to avoid unnecessary duplicate declarations.

The key point is that the runtime artifact must be present on the runtime classpath of the deployed application. Adding the dependency only to `testImplementation` or test scope does not enable runtime verification in the production application.

## 3. Enabling module model verification at startup

Once runtime support is present, enable the `spring.modulith.runtime.verification-enabled` property:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

Or using `application.properties`:

```properties
spring.modulith.runtime.verification-enabled=true
```

Under Spring Modulith 2.2's default configuration, this property has the value `false`. Therefore, merely adding `spring-modulith-runtime` to the classpath does not mean runtime verification is automatically enabled. You must explicitly enable the property in the configuration of the environment you want to verify.

When the property is `true`, Spring Boot auto-configuration registers `RuntimeApplicationModuleVerifier`. This component verifies the application module arrangement during startup and causes startup to fail if a violation is detected.

## 4. Flow when the application starts

The general flow can be visualized as follows:

```text
Spring Boot begins startup
        |
        v
Load runtime auto-configuration
        |
        v
Create ApplicationModulesRuntime
        |
        v
Detect application module arrangement
        |
        v
RuntimeApplicationModuleVerifier
        |
        v
Check dependencies and package boundaries
        |
        +---- Has violation ----> Startup fails
        |
        +---- No errors --------> Application continues startup
```

Runtime support also registers `SpringBootApplicationRuntime` to identify the main application class and provides `ApplicationModulesRuntime` to access the module model at runtime. `RuntimeApplicationModuleVerifier` is the component responsible for checking the structure when the property is enabled.

Runtime verification runs during application startup. It is not a continuous monitor scanning code after every request, nor is it a mechanism for checking business data in the database. The module model is inferred from the application's code, packages, metadata, and detection configuration.

## 5. Which architectural rules are checked?

The runtime verifier uses Spring Modulith's module arrangement to check the architectural constraints supported by the module model. The main rule groups include:

| Rule | Condition |
| --- | --- |
| No module dependency cycles | The dependency graph between application modules must be a directed acyclic graph |
| Access only exposed API packages | A consuming module must not reference types in an internal package of a closed module |
| Use only allowed dependencies | If a module declares `allowedDependencies`, dependencies on other modules or Named Interfaces must be in the allowlist |
| Additional verifications | Built-in verifications or those registered via `VerificationOptions` may run depending on classpath and configuration |

For example, if `shipping` references `order.internal.OrderRepository`, runtime verification can detect the internal package access. If `shipping` calls an API of `order` without declaring that dependency in `allowedDependencies`, verification can also report an error.

Runtime verification checks the module structure that has been detected. It does not automatically infer a list of business modules the team expects if a package is omitted by the detection strategy. If the application uses explicit detection or custom detection, write a separate completeness test to confirm every expected module appears in the model.

## 6. What happens when a violation occurs?

When the verifier detects a violation, startup is aborted. The application is not considered to have started successfully, so the deployment platform should not route traffic to that instance.

Error details are presented via exceptions and Spring Boot failure analysis. Diagnostics typically help identify the source module, target module, and the type or package causing the invalid dependency. Read the entire cause before fixing; a single change can violate both a package boundary and `allowedDependencies` at the same time.

For example, if the log shows `shipping` references `order.internal.OrderRepository`, the usual resolution steps are:

1. Identify what `shipping` truly needs: querying order information or reacting to an event?
2. If querying is needed, expose a business API or Named Interface from `order`.
3. If only reacting is needed, publish an event contract and register a listener.
4. Declare `allowedDependencies` on the consumer side if the module uses an allowlist.
5. Run architecture tests and restart the application to confirm the module model is valid.

Do not fix this by marking the module `OPEN` or turning the entire `internal` package into an API just to get past startup. Fix the boundary according to business needs, and only open a module when that is an intentional architectural decision.

## 7. How do runtime verification and architecture tests differ?

Both mechanisms use the same module model but serve different points in the lifecycle:

| Criterion | Architecture test | Runtime verification |
| --- | --- | --- |
| Timing | When running tests locally or in CI | When the application starts |
| How it is triggered | Calling `ApplicationModules.verify()` in tests | Having `spring-modulith-runtime` and enabling `spring.modulith.runtime.verification-enabled=true` |
| Goal | Early detection before packaging or deployment | Preventing the application from starting with a violating module arrangement |
| Scope | Can create multiple tests, options, and custom assertions | Runs against the application's runtime module model and configuration |
| Diagnostics | Test report and exception in the test runner | Startup exception and Spring Boot failure analysis |

Architecture tests should remain the primary check layer in CI because they give developers early feedback. Runtime verification adds a guardrail in the startup environment, which is especially helpful when artifacts are deployed across multiple environments or have custom module detection configuration.

Runtime verification does not replace tests. If you only enable runtime verification, architectural errors may only be discovered when an instance begins starting in a deployment environment. That creates a slower feedback loop than catching them in CI.

## 8. Synchronizing module detection between tests and runtime

The module model depends on the detection strategy and related customizations. If tests use a custom `ApplicationModuleDetectionStrategy` that the runtime lacks, the two environments may detect different sets of modules.

Spring Modulith notes that module detection customizations used for runtime features need to be placed in production sources. For example, if you configure:

```properties
spring.modulith.detection-strategy=com.acme.shop.architecture.BusinessModuleDetectionStrategy
```

then the `BusinessModuleDetectionStrategy` class must be on the runtime classpath, not just in `src/test/java`. Marker annotations used by the strategy must also exist in production code and be compiled with the application.

Maintain the following conditions:

- Tests and runtime use the same detection strategy.
- Package annotations and module metadata are packaged in the artifact.
- `allowedDependencies`, `sharedModules`, and Named Interface configurations stay consistent.
- Tests include assertions on the expected module list if the application uses explicit/custom detection.

This synchronization avoids a situation where architecture tests verify one module model while the runtime verifier checks a different module model.

## 9. Combining runtime verification with `ApplicationModuleInitializer`

The `spring-modulith-runtime` artifact also provides a mechanism to invoke beans implementing `ApplicationModuleInitializer` on `ApplicationStartedEvent`. This mechanism serves a different goal from the runtime verifier:

- The runtime verifier checks the module arrangement and can fail startup when violations exist.
- `ApplicationModuleInitializer` executes module-specific initialization logic in an order matching the dependency graph.

Example:

```java
package com.acme.shop.order;

import org.springframework.modulith.ApplicationModuleInitializer;
import org.springframework.stereotype.Component;

@Component
class OrderModuleInitializer implements ApplicationModuleInitializer {

    @Override
    public void initialize() {
        // Initialize data or state owned by the order module.
    }
}
```

If the `shipping` module depends on `order`, `order`'s initializer is ordered to run before `shipping`'s initializer, following the module dependency structure. Initializers are only called when `spring-modulith-runtime` is on the classpath.

You do not need to implement `ApplicationModuleInitializer` just to enable runtime verification. These are two separate features provided by the same runtime support artifact.

## 10. Environment-specific activation and operational management

Because runtime verification fails startup when violations exist, teams should clearly decide which environments enable the property. For example, it can be enabled in shared application configuration:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

Or specified in a deployment profile:

```yaml
# application-production.yml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

If using profiles, ensure that profile is actually activated in deployment. Avoid letting the property be overridden to `false` by environment variables or external configuration unnoticed.

In multi-instance systems, each starting instance runs the check according to its own configuration. If an artifact has a violation, new instances may fail to start. This helps block broken builds, but also means the pipeline should run architecture tests prior to deployment to avoid late failures at startup.

Monitor startup logs and instance readiness status. Do not equate a created process with an application that has started successfully and is ready to receive traffic.

## 11. Diagnosing when runtime verification does not run

If the application still starts even when the team expects a module violation to fail startup, check in order:

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| No runtime verification messages | Property is still `false` or not loaded | Check effective configuration and active profiles |
| Runtime verifier is not registered | `spring-modulith-runtime` is missing from the runtime classpath | Inspect the dependency graph of the packaged artifact |
| Tests and runtime detect different modules | Custom detection strategy exists only in the test source set | Move the strategy and required markers to production sources |
| Application fails startup after enabling the property | An actual architectural violation exists | Read the failure analysis, source/target modules, and target package |
| Tests pass but runtime fails | Tests use different options or module model than runtime | Synchronize detection strategy, metadata, and verification config |
| Runtime verification runs but misses an expected module | Package is not discovered by the current strategy | Add a completeness test for expected module roots |

## 12. Common misconceptions

| Claim | Accurate understanding |
| --- | --- |
| Merely adding `spring-modulith-runtime` enables verification automatically | `spring.modulith.runtime.verification-enabled` defaults to `false`; it must be enabled explicitly |
| Runtime verification runs continuously while the application serves requests | It checks the module arrangement during startup |
| Runtime verifier replaces architecture tests | Tests are still needed to catch errors early in CI |
| `ApplicationModuleInitializer` is a verifier | Initializers run module initialization logic; the verifier checks module arrangement |
| Runtime verification checks database data and business logic | It checks module structure and dependencies from code/model |
| Custom detection strategies only need to exist in tests | Runtime features require detection customizations to reside in production sources |
| Violations only produce warnings while the application keeps running | The runtime verifier is configured to abort startup when violations are detected |
| `spring-modulith-runtime` must always be declared directly | If a starter such as `spring-modulith-starter-core` already brings in the runtime artifact, no duplicate dependency is needed |

## 13. Takeaways

To verify the module model at startup, add `spring-modulith-runtime` to the runtime classpath and enable `spring.modulith.runtime.verification-enabled=true`. The property defaults to `false`. When enabled, Spring Boot auto-configuration registers `RuntimeApplicationModuleVerifier` to verify the application module arrangement and abort startup if violations exist.

Runtime verification enforces constraints such as no module dependency cycles, no internal package access, and adherence to `allowedDependencies`. It complements architecture tests running in CI rather than replacing tests, and it is not a continuous monitor after the application is running. If you use custom module detection, place strategies and markers in production sources so tests and runtime build the same module model.

`spring-modulith-runtime` also supports `ApplicationModulesRuntime`, `SpringBootApplicationRuntime`, and invoking `ApplicationModuleInitializer` in dependency order when the application emits `ApplicationStartedEvent`. These are related features of runtime support with distinct goals. Enable runtime verification deliberately, observe startup/readiness, and keep architecture tests in the pipeline to catch violations early.

## References

- [Spring Modulith 2.2 — Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [Spring Modulith 2.2 — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith API — `RuntimeApplicationModuleVerifier`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/autoconfigure/SpringModulithRuntimeAutoConfiguration.RuntimeApplicationModuleVerifier.html)
- [Spring Modulith API — `ApplicationModuleInitializer`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/ApplicationModuleInitializer.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
