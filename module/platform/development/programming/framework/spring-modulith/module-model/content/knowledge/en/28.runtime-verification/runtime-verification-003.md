# RuntimeApplicationModuleVerifier

Spring Modulith can check the application module structure during application startup using `RuntimeApplicationModuleVerifier`. This mechanism brings architectural rules into the runtime environment's startup: if modules have a dependency cycle, access an unexposed internal package, or violate `allowedDependencies`, the application does not complete normal startup.

The runtime verifier is useful when a team wants to detect architectural violations in the actual deployed artifact, even when an environment does not run full architecture tests during the build step. It complements architectural testing in the test suite; both mechanisms inspect the module model, but they are triggered at different times.

## 1. What does RuntimeApplicationModuleVerifier do?

`RuntimeApplicationModuleVerifier` belongs to Spring Modulith's runtime support. When enabled, it verifies the module arrangement while the Spring Boot application is starting up. Verification is based on the module model that Spring Modulith infers from packages, types, and metadata such as `@ApplicationModule`, `@NamedInterface`, and `allowedDependencies`.

The checked rules correspond to Spring Modulith's core verification:

- There are no dependency cycles between application modules.
- Modules only access exposed APIs of other modules; internal packages of `CLOSED` modules are protected.
- Dependencies between modules comply with `allowedDependencies` when an allowlist is declared.

If violations are detected, verification raises `Violations`. Because the verifier runs during startup, this error prevents the application from starting successfully. As a result, an artifact containing an invalid module structure can be caught as soon as it enters a runtime environment.

The runtime verifier checks the **static module arrangement at startup**. It does not trace individual method calls, measure actual event ordering, verify business outcomes, or replace health checks, integration tests, or runtime observability.

## 2. Adding runtime support to the application

To use the verifier, add the `spring-modulith-runtime` artifact to the application. This artifact provides the runtime integration needed for Spring Modulith to provide support at runtime.

Gradle:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-runtime'
}
```

Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-runtime</artifactId>
    <scope>runtime</scope>
</dependency>
```

If the project already manages versions using a Spring Modulith BOM compatible with the application's Spring Boot version, you do not need to declare a separate version for this dependency. Keep Spring Modulith artifacts on the same release train to avoid API or auto-configuration discrepancies between modules.

## 3. Enabling RuntimeApplicationModuleVerifier

Runtime verification is an opt-in feature. After adding the runtime dependency, enable the `spring.modulith.runtime.verification-enabled` property:

```properties
spring.modulith.runtime.verification-enabled=true
```

You can also set the property in `application.yml`:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

When the property is enabled, runtime support registers and executes the verifier during application startup. When it is not enabled, the application does not run startup verification merely because the runtime dependency is present.

Minimal configuration example:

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

You do not need to manually instantiate `RuntimeApplicationModuleVerifier` in `main()` or call a verify method directly. Runtime support manages activating the verifier according to configuration. In architecture tests, you can still call `ApplicationModules.of(ShopApplication.class).verify()` directly to catch errors earlier in the development lifecycle.

## 4. What happens during startup?

Conceptual processing flow:

```text
Spring Boot begins startup
          │
          ▼
Runtime support is loaded
          │
          ▼
Check verification-enabled
          │
          ├── false ──> Skip runtime module verification
          │
          └── true
                │
                ▼
       Build module model from application
                │
                ▼
       RuntimeApplicationModuleVerifier
                │
                ▼
       Check module rules
                │
          ┌─────┴─────┐
          ▼           ▼
      No errors   Has Violations
          │           │
          ▼           ▼
    Startup continues  Startup fails
```

When there are no violations, startup proceeds normally. When violations exist, the verifier exposes the architectural errors right in the startup logs and the application is not considered ready to serve traffic.

You should not rely on a specific internal ordering between the verifier and every application bean initializer. What to rely on is the framework-level contract: runtime verification is performed during startup, and architectural errors cause startup to fail.

## 5. Example of a violation that causes startup to fail

Suppose the `orders` module only exposes APIs in its root package and is a `CLOSED` module. A class in the `inventory` module directly imports an internal repository:

```java
package com.acme.shop.inventory;

import com.acme.shop.orders.internal.OrderRepository;
import org.springframework.stereotype.Service;

@Service
class InventoryOrderLookup {

    private final OrderRepository orders;

    InventoryOrderLookup(OrderRepository orders) {
        this.orders = orders;
    }
}
```

Java can compile if `OrderRepository` has modifiers and signatures that permit access. However, that does not mean the `inventory` module is allowed to use the `orders.internal` package.

When runtime verification is enabled, Spring Modulith detects the dependency crossing the API boundary. `RuntimeApplicationModuleVerifier` fails startup with `Violations` details indicating the modules and types involved. The exact module names, packages, and exception content depend on the application's code structure.

To fix this, the `orders` module should expose a stable contract, such as `OrderLookup`, in its root package or a named interface. The `inventory` module depends on that contract and declares the appropriate `allowedDependencies` if the project uses an allowlist. Do not change `orders` to `OPEN` just to hide an internal access error, unless opening the entire internal package is an intentional migration decision.

## 6. Reading logs and resolving startup failures

When the application stops during startup due to the verifier, look for the root exception rather than reading only Spring Boot's final message line. Investigation steps:

1. Find `Violations` in the stack trace and read the full aggregated message.
2. Identify the source module and target module for each violating dependency.
3. Locate the source type and target type mentioned in the message.
4. Classify the cause: module cycle, internal package access, or dependency outside the allowlist.
5. Open the source code creating the relationship and decide how the module contract should be adjusted.
6. Run the architecture tests during the build step to confirm the error is fixed before redeploying.

For example, if the log states that `inventory` depends on an unexposed type in `orders`, check imports or method signatures in `inventory` first. If the log reports a dependency cycle, inspect all edges forming the cycle rather than fixing only the first edge printed.

Do not catch and ignore `Violations` to let the application continue starting. Doing so defeats the purpose of the runtime verifier and allows an artifact that violates architecture to start serving traffic.

## 7. How does runtime verification differ from architecture tests?

Both checks use the same module model concept but differ in timing, cost, and operational purpose:

| Aspect | Architecture test | RuntimeApplicationModuleVerifier |
|---|---|---|
| Timing | During test/build pipeline | When the application starts |
| How it is enabled | Test calls `ApplicationModules.verify()` | Add `spring-modulith-runtime` and enable the property |
| Scope | Module model built by tests, with customizable import options | Module arrangement checked by runtime support at startup |
| Failure feedback | Test fails and CI can block the build | Startup fails and the application is not ready |
| Goal | Early detection during development and review | Protecting the runtime environment from artifacts with violating module structure |

Keep architecture tests as the primary check because developers receive early feedback and can investigate in the development environment. The runtime verifier is an additional safeguard for the packaged artifact and deployment configuration.

Architecture test example:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test does not need to boot the full application. It analyzes the module model and fails the test if the structure violates the rules. The runtime verifier checks again at startup using the runtime configuration, so both layers can coexist without replacing each other.

## 8. The runtime verifier is not a runtime behavior monitor

The name "runtime verification" can easily mislead people into thinking the verifier observes all behavior while the application is running. In practice, `RuntimeApplicationModuleVerifier` verifies the module structure at startup.

It does not prove that:

- Every Spring bean is created successfully across every profile or every combination of properties.
- Every request flows through the intended use case or module.
- Event listeners process successfully without retries or asynchronous failures.
- Databases, message brokers, and external HTTP services are operational.
- There are no dynamic interactions via reflection, bean names, message brokers, or external systems beyond the static dependency model.

To verify those things, use appropriate Spring integration tests, module integration tests, contract tests, health indicators, logs, metrics, and distributed tracing. The runtime verifier protects module structure; other tools verify operational capability and observe actual runtime behavior.

## 9. Configuration by deployment environment

You can enable the property in shared configuration so every environment verifies the module arrangement:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

If your organization manages configuration by profile, ensure that the actual deployment profile includes this property. For example:

```yaml
# application-production.yml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

Do not enable it only in the local profile and assume production is also protected. Conversely, if you disable it in an environment for diagnostics, record the reason and avoid turning a temporary exception into a permanent configuration.

The runtime verifier checks the module arrangement from the artifact and metadata on the classpath. Therefore, the same artifact with the same module metadata generally yields the same architectural result across environments; changing a profile does not make an unauthorized package dependency valid. Profiles can affect bean wiring and runtime behavior, which is a different testing scope.

## 10. Distinguishing RuntimeApplicationModuleVerifier from ApplicationModuleInitializer

Spring Modulith runtime support also includes `ApplicationModuleInitializer`. The two components have similar names but different responsibilities:

| Component | Responsibility |
|---|---|
| `RuntimeApplicationModuleVerifier` | Checks the module arrangement during startup and fails startup when violations exist |
| `ApplicationModuleInitializer` | Provides a module initialization callback; Spring Modulith orders initializers according to inter-module dependencies |

The verifier answers whether the module structure complies with the rules. The initializer serves to execute initialization work belonging to a module in dependency order. Do not use an initializer to replace architecture verification, and do not treat initializer order as the order for handling requests or events throughout the application lifecycle.

## 11. Runtime verification rollout checklist

- [ ] The application has added `spring-modulith-runtime` with a version compatible with the same release train.
- [ ] `spring.modulith.runtime.verification-enabled=true` is enabled in the environments to be protected.
- [ ] The module model is accurately detected from the application's packages and metadata.
- [ ] The `ApplicationModules.of(...).verify()` architecture test still runs in the build pipeline.
- [ ] Tested how the application reacts to a violation in a development environment or test deployment.
- [ ] Startup logs are collected so full `Violations` details can be read.
- [ ] Deployment procedures treat verifier errors as startup failures and do not route traffic to that instance.
- [ ] Architectural errors are not caught and ignored to force the application to keep running.
- [ ] Separate integration tests and monitoring are in place for bean wiring, events, databases, and external services.
- [ ] Distinguished the runtime verifier from `ApplicationModuleInitializer`.

`RuntimeApplicationModuleVerifier` brings module arrangement checks into application startup. When combining build-time architecture tests with runtime verification in the deployment environment, the team gets two control points: early detection during development and confirmation that the artifact does not violate module boundaries before the application serves traffic.

## References

- [Spring Modulith – Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [Spring Modulith – Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [RuntimeApplicationModuleVerifier API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/RuntimeApplicationModuleVerifier.html)
- [ApplicationModuleInitializer API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/ApplicationModuleInitializer.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
