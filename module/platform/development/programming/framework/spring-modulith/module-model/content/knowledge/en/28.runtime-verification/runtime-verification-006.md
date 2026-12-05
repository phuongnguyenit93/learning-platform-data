# Verification Tests vs. Runtime Verification

Spring Modulith can verify module boundaries either in the test suite or when the application starts up. Both approaches use the same module model and core architectural rules, but they run at different times and protect different stages of the software lifecycle.

`ApplicationModules.verify()` is typically called inside a JUnit test to catch violations before changes are integrated. Runtime verification uses the `spring-modulith-runtime` artifact and the `spring.modulith.runtime.verification-enabled=true` configuration to verify the module structure when Spring Boot starts up. If violations are detected, the application fails to start successfully.

A key distinction is that runtime verification checks the architectural model at startup. It does not trace every method call while the application is running, nor does it replace tracing, metrics, or business behavior testing.

## 1. Verification in the test suite

Architecture tests are the common way to verify module structure. Create a JUnit test in the test source set:

```java
package com.example;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
```

`ApplicationModules.of(Application.class)` builds the application module model from the application's root package. `verify()` checks rules such as:

- There are no circular dependencies between application modules.
- Modules only access exposed APIs of other modules and do not reference types in internal packages.
- If a module declares `allowedDependencies`, its dependencies must adhere to the allowed list.
- Additional checks configured via `VerificationOptions`, if any.

If violations exist, `verify()` throws an error and JUnit marks the test as failed. Build tools and CI can use that result to block an invalid architectural change before deployment.

This test does not need to initialize the entire `ApplicationContext`. It analyzes source code structure and type relationships to verify the architecture. As a result, it is usually lighter than a `@SpringBootTest` and can run in a standard test task.

## 2. Runtime verification when the application starts

Spring Modulith provides runtime support through the `spring-modulith-runtime` artifact. When this artifact is on the runtime classpath, Spring Boot auto-configuration registers the components that provide access to the module model. The runtime verifier checks the module structure at startup if the enabling property is set to `true`.

With Maven, declare the dependency in `pom.xml`:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-runtime</artifactId>
    <scope>runtime</scope>
</dependency>
```

With Gradle:

```groovy
dependencies {
    runtimeOnly 'org.springframework.modulith:spring-modulith-runtime'
}
```

Then enable runtime verification in `application.yml`:

```yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

Or in `application.properties`:

```properties
spring.modulith.runtime.verification-enabled=true
```

When the property is enabled and `spring-modulith-runtime` is on the classpath, `RuntimeApplicationModuleVerifier` checks the module model during startup. If violations are detected, Spring Boot stops initialization and the application does not enter a ready-to-serve state.

Runtime verification is disabled by default. Adding only the property without the runtime artifact will not register the runtime verifier. Likewise, adding the artifact without enabling the property will not automatically trigger structural verification at startup.

Runtime support was officially introduced in Spring Modulith 2.0. Check your project's library version and Spring Boot compatibility matrix before adding this dependency.

## 3. Comparing the two mechanisms

| Criterion | Verification in tests | Runtime verification |
|---|---|---|
| Execution timing | When the test task executes | When the application starts |
| How it is triggered | Calling `ApplicationModules.verify()` in JUnit | Adding `spring-modulith-runtime` and enabling the property |
| Primary goal | Catch violations during development and CI | Prevent an application with a violating module structure from starting |
| Result when violations exist | Test fails; build/CI can fail | Application startup is aborted |
| Requires running the full Spring Boot application? | No | Yes, because the verifier is registered via runtime auto-configuration |
| Default behavior | Only runs when tests are invoked | Disabled unless the property is enabled |

The two mechanisms are not mutually exclusive. Architecture tests provide early feedback to developers and pull requests. Runtime verification adds another safeguard in the application's runtime environment, for example when an artifact is packaged or deployed by a pipeline different from the one that ran the tests.

## 4. What do both check?

Both mechanisms verify based on Spring Modulith's module model. For example, the `shipping` module directly depends on an internal implementation of `inventory`:

```java
package com.example.shipping;

import com.example.inventory.internal.InventoryService;
import org.springframework.stereotype.Service;

@Service
class ShippingService {

    private final InventoryService inventory;

    ShippingService(InventoryService inventory) {
        this.inventory = inventory;
    }
}
```

Suppose `InventoryService` resides in an unexposed internal package. `ApplicationModules.verify()` can detect this reference in an architecture test. When runtime verification is enabled, the verifier also checks the module model at application startup and detects the same violation.

The fix is for `inventory` to expose an appropriate contract, such as `InventoryOperations` in its root package or in a named interface `inventory::api`, and then have `shipping` depend on that contract. After fixing it, both the test and a startup with runtime verification enabled should pass.

## 5. Runtime verification is not monitoring every interaction

The word "runtime" can easily make readers assume Spring Modulith continuously observes every call between modules. Runtime verification does not work that way. It verifies the module structure during the startup phase based on the model built from the application.

If the goal is to observe interactions between modules after the application is running, look at Spring Modulith observability. Observability features can create Micrometer spans for calls to Spring beans belonging to module APIs, recording the interaction type and involved modules. Those spans can be sent to a compatible tracing system.

| Need | Appropriate mechanism |
|---|---|
| Checking module boundaries in pull requests | Architecture tests with `ApplicationModules.verify()` |
| Blocking application startup when module structure violates rules | Runtime verification |
| Observing bean calls and module interactions in production | Spring Modulith observability and tracing |
| Verifying that a business flow produces the right outcome | Unit tests, module integration tests, or end-to-end tests |

Runtime verification should not be viewed as a security or sandboxing mechanism. It enforces modeled module architectural conventions; it does not replace authorization, data access control, business testing, or operational monitoring.

## 6. Choosing where to enable runtime verification

Because runtime verification can cause the application to refuse startup, decide on environments and deployment procedures before enabling it.

A common setup is to enable it in development, staging, and production after architecture tests have stabilized. If production needs to guarantee that artifacts always respect module boundaries, runtime verification can serve as an extra check right when the process starts. In environments where a structural error could prevent multiple replicas from starting simultaneously, the operations team needs to understand the error messages and have a way to roll back the artifact or configuration.

Profile-based configuration example:

```yaml
# application-staging.yml
spring:
  modulith:
    runtime:
      verification-enabled: true
```

Ensure the `spring-modulith-runtime` artifact is on the runtime classpath for that deployment profile. Property configuration alone cannot substitute for the dependency.

## 7. Synchronizing module configuration between tests and runtime

Runtime support uses the module model inside the running application at startup. If the project customizes how modules are detected, those customizations must exist in production sources so runtime features receive the same configuration. Do not put all module detection configuration in the test source set and expect the runtime verifier to see it automatically.

When tests and runtime produce different results, check:

1. The same Spring Modulith version is used across related dependencies.
2. `Application.class` sits in the root package the team intends to use for module detection.
3. `@ApplicationModule`, `@NamedInterface`, and `allowedDependencies` annotations are included in the production artifact.
4. Any required module detection customizations are declared in production sources.
5. The `spring-modulith-runtime` dependency is actually present on the runtime classpath.
6. The `spring.modulith.runtime.verification-enabled` property is `true` in the running environment.

If you use custom `VerificationOptions`, organize the configuration so runtime auto-configuration can pick it up. You can register `VerificationOptions` as a bean in the application context for the runtime verifier to use; avoid declaring options only inside a test helper.

## 8. Process for applying two verification layers

A suitable workflow for a modular monolith can include:

1. Modify module source code.
2. Run architecture tests in CI.
3. If tests fail, fix violations before packaging.
4. Package and deploy the artifact.
5. Runtime verification checks module structure at startup.
6. If startup fails, read the verification error, review the structure, or roll back the artifact/configuration.

Architecture tests are the regular check step in CI. Runtime verification adds an extra check when the artifact actually starts. When both are configured, violations are caught in CI before deployment; if a change or a different configuration slips past the build process, the runtime verifier can still block the application from starting.

## 9. Hands-on exercise

1. Create `ModularityTests` and call `ApplicationModules.of(Application.class).verify()` inside a JUnit test.
2. Run the test task and confirm that an internal package violation causes the test to fail.
3. Add the `spring-modulith-runtime` dependency to the runtime classpath.
4. Enable `spring.modulith.runtime.verification-enabled=true` in the staging profile.
5. Start the application with a valid structure and confirm the application starts successfully.
6. Temporarily introduce an invalid dependency, run the architecture test, and observe the test failing.
7. Start the application with runtime verification enabled and observe startup being aborted due to the violation.
8. Restore a valid module API, re-run the test, and start the application to confirm both mechanisms pass.

After this exercise, you should be able to explain the difference in timing and impact between verification tests and runtime verification, the dependencies and properties required to enable the runtime verifier, and why runtime verification is not a mechanism for observing every call while the application is serving requests.

## References

- [Spring Modulith Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [SpringModulithRuntimeProperties API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/autoconfigure/SpringModulithRuntimeProperties.html)
- [Production-ready Features – Observing Application Modules](https://docs.spring.io/spring-modulith/reference/production-ready.html)
