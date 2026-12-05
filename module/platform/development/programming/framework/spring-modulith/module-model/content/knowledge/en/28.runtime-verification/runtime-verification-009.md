# Risk of Application Failing to Start Due to Violations

Spring Modulith can verify the application module structure as soon as the application starts up. If runtime verification is enabled and the module model contains violations, Spring Boot will halt startup rather than letting an application with broken architectural boundaries serve requests. This mechanism helps catch errors early in the runtime environment, but it also introduces an operational risk: an unresolved architectural violation can prevent an instance from starting.

Runtime verification does not turn itself on merely because a project has annotations such as @ApplicationModule or @NamedInterface. To activate it, the application needs the spring-modulith-runtime artifact on the runtime classpath and the configuration spring.modulith.runtime.verification-enabled=true. This property defaults to false. Therefore, it is important to clearly distinguish verification in tests, verification on startup, and ordinary Spring initialization failures.

Within SPRING_MODULITH_MODULE_MODEL, this lesson explains the conditions under which a violation blocks startup, the types of violations that can be detected, how to diagnose logs, and how to roll out runtime verification safely across CI, staging, and production.

## 1. Distinguishing verification in tests from verification at runtime

Spring Modulith provides ApplicationModules.verify() to verify the application module model. The common usage is calling this method inside a JUnit test:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesApplicationModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

In this usage, violations fail the test. It does not automatically stop the production application from starting, because tests normally run in a test task or CI and are not part of the application's runtime classpath.

Runtime verification is a separate option. When runtime support is enabled, Spring Modulith automatically creates the module verifier during bootstrap. If the verifier detects a violation, it throws an error and Spring Boot does not complete application startup.

| Check method | Timing | Consequence when violations exist |
|---|---|---|
| ApplicationModules.verify() in JUnit | When running tests | Test fails; build/CI can be blocked |
| Runtime verification | During application startup | Startup is aborted; instance is not ready to serve |
| Spring context test | When test creates ApplicationContext | Test fails if beans or configuration cannot be initialized |
| Runtime bean initialization | When Spring creates beans | Application may stop due to dependency injection or configuration errors |

You should not assume every module violation automatically prevents the application from starting. That outcome happens when runtime verification is enabled or when the application explicitly calls verify in a startup hook.

## 2. Two conditions to enable runtime verification

Runtime verification requires both the runtime library and the enabling property.

### Adding spring-modulith-runtime

With Gradle Kotlin DSL:

~~~kotlin
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-runtime")
}
~~~

With Maven:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-runtime</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

Let the Spring Modulith BOM or the project's dependency management keep versions synchronized across Spring Modulith artifacts.

### Enabling the property

In application.yml:

~~~yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
~~~

The full property is spring.modulith.runtime.verification-enabled. It defaults to false. When the runtime artifact is present and the property is enabled, auto-configuration registers RuntimeApplicationModuleVerifier to verify the module arrangement when the application starts.

Two cases to distinguish:

| Runtime artifact | Property | Result |
|---|---|---|
| Absent | false or true | No runtime verifier provided by Spring Modulith runtime; the property requires this artifact to take effect |
| Present | false | Runtime support may be configured, but startup module verification remains disabled |
| Present | true | Module arrangement is verified at startup; violations abort startup |

Simply adding the runtime dependency does not mean the application will be blocked by module violations. The verification property is the deciding switch.

## 3. Which version introduced runtime verification?

Runtime verification via spring.modulith.runtime.verification-enabled belongs to Spring Modulith 2.0 and later. Projects using Spring Modulith 1.x should not assume this property is available or behaves the same way.

Before enabling it:

- Check the actual Spring Modulith version managed by the BOM.
- Read the runtime documentation corresponding to the version in use.
- Do not upgrade spring-modulith-runtime alone out of sync with other Spring Modulith artifacts.
- If still on 1.x, continue protecting module structure with JUnit architecture tests until the project upgrades appropriately.

If the property is configured but the artifact or version does not support the runtime verifier, do not conclude the application is protected. Verify the runtime dependency and actual behavior against that version's documentation.

## 4. Which violations does the runtime verifier check?

The runtime verifier uses the application module model and Spring Modulith's verification rules. Core rule categories include:

| Violation category | Example | Why it must be fixed |
|---|---|---|
| Dependency cycle | order → inventory → catalog → order | Modules form a circular dependency, making independent changes difficult |
| Internal package access | order imports inventory.internal.InventoryRepository | Consumer depends on implementation details not exposed by the provider |
| Dependency outside whitelist | order only allows inventory yet directly references payment | Module relationship exceeds declared dependencies |
| Additional architectural rules | jMolecules rules activated when the corresponding integration is on the classpath | Additional constraints can also contribute to verification failures |

### Dependency cycle

Example:

~~~mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Inventory --> Catalog["catalog"]
    Catalog --> Order
~~~

The path order → inventory → catalog → order is a cycle. Trace each edge to identify the reference creating the backward relationship and refactor contract ownership or communication direction.

### Internal package access

A public type inside an unexposed subpackage can still violate encapsulation:

~~~java
package com.example.shop.order.internal;

import com.example.shop.inventory.internal.InventoryRepository;

class PlaceOrderService {
    private final InventoryRepository repository;

    PlaceOrderService(InventoryRepository repository) {
        this.repository = repository;
    }
}
~~~

If inventory is a closed module, order needs to use the root API package or a Named Interface exposed by inventory instead of importing the internal repository.

### Dependency not in allowedDependencies

If order declares:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "inventory"
)
package com.example.shop.order;
~~~

but code in order directly references a type belonging to payment, verification will catch the non-whitelisted dependency. If the dependency is intentional, declare the proper module identifier or named interface. If not, remove the reference or move the responsibility to the right module.

## 5. Why can violations cause startup to fail?

When runtime verification is enabled, Spring Modulith builds the module model from the application and runs verification rules during bootstrap. If violations exist, the verifier prevents the application from continuing startup as though the structure were valid.

Overview flow:

~~~mermaid
flowchart TD
    A["Spring Boot starts bootstrap"] --> B["Runtime auto-configuration"]
    B --> C["Build ApplicationModules model"]
    C --> D["RuntimeApplicationModuleVerifier"]
    D --> E{"Has violations?"}
    E -->|No| F["Continue startup"]
    E -->|Yes| G["Throw verification failure"]
    G --> H["Spring Boot reports error and aborts startup"]
~~~

This is intentional fail-fast behavior. The application is not allowed to enter a ready state if the module model violates rules that the team asked the runtime to enforce.

Operational consequences can include:

- New instances cannot transition to the ready state.
- Deployment rollouts stall if new instances fail to start.
- Orchestrators may repeatedly restart containers if restart policies keep applying.
- If all old replicas are replaced before new instances become healthy, the service risks losing availability.
- A misconfiguration rolled out across replicas can cause multiple instances to fail startup simultaneously.

Therefore, runtime verification should be treated as a startup gate with direct impact on deployability.

## 6. Violations are not the same as Spring bean creation errors

Not every error preventing application startup is a module violation. Distinguish the root causes:

| Error type | Example | How to check |
|---|---|---|
| Module verification failure | Dependency cycle, internal package access, whitelist violation | ApplicationModules.verify() or runtime verifier |
| Bean creation failure | No matching bean found for injection | Spring context test, inspect BeanCreationException |
| Configuration failure | Missing property or invalid configuration | Check configuration binding and active profiles |
| Infrastructure failure | Cannot connect to database or broker | Check connectivity and infrastructure health |
| Classpath/version failure | Missing class or incompatible dependencies | Inspect dependency management and runtime classpath |

For example, a module may respect every module boundary yet the Spring context still fails due to a missing PaymentGateway bean. Conversely, Spring may create all beans successfully while the runtime module verifier still rejects the application because one module imports an internal package of another.

Read the root cause and exception type before making changes. Do not add a whitelist entry or open a module when the real cause is a missing bean or database configuration.

## 7. Configuring runtime verification by environment

The property can be managed by profile or external configuration. For example, enabling it in staging:

~~~yaml
spring:
  config:
    activate:
      on-profile: staging
  modulith:
    runtime:
      verification-enabled: true
~~~

If production also enables runtime verification, ensure the same checks have already passed in CI and staging before rollout. Do not rely on having the property only in staging if production needs to be protected by the same gate.

Configuration management points to watch:

- Verify which profile is actually activated during deployment.
- Check whether environment variables or command-line arguments override the property.
- Avoid having replicas in the same deployment run with unintentionally different verification settings.
- Document clearly which environments enable runtime verification.
- Keep architecture test configuration independent from runtime properties.

Spring Boot can receive properties from many sources. When an environment unexpectedly fails to start, inspect the effective configuration instead of looking only at the default application.yml.

## 8. Diagnosing startup failures caused by module violations

When the application fails to start, begin with the logs from the failed bootstrap:

1. Confirm whether runtime verification is enabled.
2. Locate the Spring Modulith runtime verification message or an error whose cause is Violations.
3. Read the entire list of violations, not just the first line of the stack trace.
4. Record the consumer, provider, and involved types/packages.
5. Classify the issue as a cycle, internal access, out-of-whitelist dependency, or additional rule.
6. Find the source reference creating that dependency edge.
7. Check module metadata, Named Interfaces, and allowedDependencies.
8. Fix the root cause and run architecture tests before redeploying.

In current versions with a dedicated runtime failure analyzer, Spring Boot can produce a more readable Failure Analysis section for verification errors. The analyzer does not replace reading the Violations list and tracing the source reference.

A stack trace pointing to RuntimeApplicationModuleVerifier only indicates where the check failed. The code causing the violation usually lives in a class inside the consumer module, not in the framework verifier.

## 9. Example analysis of a blocked startup

Suppose production is configured with:

~~~yaml
spring:
  modulith:
    runtime:
      verification-enabled: true
~~~

The runtime classpath includes spring-modulith-runtime. On startup, the verifier detects:

~~~text
Module 'order' depends on non-exposed type
'com.example.shop.inventory.internal.InventoryRepository'
~~~

This is an illustrative message to explain how to analyze the issue; the actual format depends on the version and failure analyzer.

Analysis:

| Element | Value |
|---|---|
| Consumer | order |
| Provider | inventory |
| Reference | InventoryRepository |
| Package | inventory.internal |
| Error type | Internal package access |
| Root condition | inventory is closed and its internal package is not exposed |

Resolution steps:

1. Identify the business capability that order actually needs.
2. Expose a stable interface, such as InventoryAvailability, in inventory's API package.
3. Keep the implementation and InventoryRepository in the internal package.
4. Update the dependency in order to reference only InventoryAvailability.
5. Run ApplicationModules.verify() in tests.
6. Run Spring context tests to confirm the implementation bean is injected through the interface.
7. Redeploy after CI and staging confirm the new structure.

Do not switch inventory to OPEN just to get past startup when order only needs a small capability.

## 10. Using architecture tests as a gate before runtime

Runtime verification should be an additional safeguard. A faster, lower-risk way to catch issues early is running module verification in CI:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

When this test runs on every pull request or build pipeline, violations are caught before the artifact reaches staging or production.

A sound pipeline:

~~~mermaid
flowchart LR
    A["Code change"] --> B["Compile"]
    B --> C["Architecture test"]
    C --> D["Unit and integration tests"]
    D --> E["Build artifact"]
    E --> F["Deploy staging"]
    F --> G["Runtime verification"]
    G --> H["Deploy production"]
~~~

Runtime verification protects even deployment paths where tests may not have run or environment configuration may differ. However, do not use the runtime gate as a substitute for architecture tests in CI.

## 11. Rolling out runtime verification safely

Before enabling the property in traffic-serving environments, perform a controlled rollout:

1. **Confirm version.** Use a Spring Modulith version that supports runtime verification.
2. **Confirm dependency.** Ensure spring-modulith-runtime is on the runtime classpath.
3. **Enable in development.** Catch violations while developers run the application.
4. **Enable in CI or staging.** Test with the same sources and detection configuration as production.
5. **Evaluate logs and startup time.** Confirm the verifier completes without introducing unexpected delays.
6. **Verify readiness.** Ensure deployments transition instances to ready only after startup completes.
7. **Roll out incrementally.** Observe new instances before replacing all replicas.
8. **Prepare configuration or artifact rollback.** If an unexpected violation appears, you can revert to a known-good version per operational procedures.
9. **Keep architecture tests in CI.** Do not remove static checks after enabling runtime verification.

If you need to temporarily disable the runtime gate to restore service, treat it as a controlled incident mitigation measure. Record the reason, scope, and expiration; proceed to fix the violation and re-enable the check. Do not turn disabling verification into a permanent workaround.

## 12. Detection strategy must stay consistent between tests and runtime

Runtime verification builds the module model from production runtime configuration. If tests and runtime use different module detection rules, the two environments can see different models.

For example:

- Tests have a custom ApplicationModuleDetectionStrategy, but the configuration lives only in test sources.
- Production lacks package metadata required for explicit module detection.
- The root application class at runtime differs from the class used in tests.
- Certain packages are ignored in tests but not at runtime, or vice versa.

Spring Modulith's runtime documentation notes that customizations for module detection must be placed in production sources so runtime features can use them, unless they are already present there.

Confirm that:

- The same root application class is used.
- The detection strategy is identical.
- @ApplicationModule and @NamedInterface are present in the production artifact.
- Required customizations do not exist solely in tests.
- The runtime classpath includes the modules and packages that need to be verified.

If CI is green while runtime fails, differences between the test model and the production model are among the first things to inspect.

## 13. Checking verification scope and additional rules

Beyond core module rules, Spring Modulith can integrate additional architectural rules from jMolecules when the corresponding dependency is present. In that case, runtime verification may surface extra violations under those activated rules.

Therefore, when test and runtime results differ, check:

- Does the runtime classpath contain a jMolecules dependency that the test classpath lacks, or vice versa?
- Are custom VerificationOptions used in tests while the runtime uses defaults?
- Are certain packages/types excluded from the test model yet still present in the runtime model?
- Does any detection configuration or module metadata exist only in test sources?

Do not assume every additional error is a bug in Spring Modulith core. Identify which rule emitted the violation and which dependency activated that rule.

## 14. How does runtime verification affect deployment?

When the property is enabled, a module violation becomes a condition that prevents an instance from starting. This benefits architectural integrity but must be accounted for in the deployment strategy.

| Scenario | Potential impact | Mitigation |
|---|---|---|
| Deploying a new artifact with violations | New instances fail startup | Block the artifact via CI architecture tests |
| Property accidentally enabled in production | Application starts checking and may fail immediately | Review profiles and effective configuration |
| Replicas use different configurations | Inconsistent startup behavior | Synchronize deployment configuration |
| Module detection differs between tests and runtime | CI is green but production fails | Move customizations into production sources |
| Adding a jMolecules dependency triggers rules | Runtime experiences additional verification failures | Review classpath and additional rules |
| Rollout replaces all replicas too early | Risk of reduced or lost serving capacity | Use rolling/canary rollouts and readiness gates |

Runtime verification does not replace health checks, readiness probes, or rollback strategies. It only decides whether the module model passes the configured rules before the application proceeds with startup.

## 15. Anti-patterns to avoid

| Approach | Risk | Appropriate approach |
|---|---|---|
| Permanently disabling the property as soon as a violation occurs | Loses runtime protection without resolving architecture | Use a time-boxed temporary disable, fix the error, and re-enable |
| Switching a module to OPEN to suppress internal access errors | Exposes more packages than needed | Use the root API package or a Named Interface |
| Adding all modules to allowedDependencies | Whitelist no longer reflects design | Allow only intentional direct dependencies |
| Ignoring all violations | Hides invalid dependencies | Address each violation and allow exceptions only with clear justification |
| Running only runtime verification and dropping architecture tests | Violations caught too late at deploy/startup | Keep test verification in CI |
| Modifying logs or failure analyzers instead of source code | Fails to remove the violating dependency | Trace back to the consumer and offending reference |
| Assuming green CI guarantees runtime will not fail | Test/runtime models or classpaths may differ | Synchronize detection, dependencies, and production metadata |

## 16. Checklist before enabling runtime verification

- [ ] The project uses a Spring Modulith version that supports runtime verification.
- [ ] spring-modulith-runtime is on the runtime classpath.
- [ ] The spring.modulith.runtime.verification-enabled property is set deliberately.
- [ ] The team understands the property defaults to false.
- [ ] ApplicationModules.verify() runs in CI architecture tests.
- [ ] No dependency cycles remain.
- [ ] No unauthorized internal package accesses remain.
- [ ] allowedDependencies matches direct dependencies.
- [ ] Named Interfaces are declared and referenced properly.
- [ ] Runtime and tests use the same root application class/detection strategy.
- [ ] Custom module detection resides in production sources.
- [ ] Additional rules on the runtime classpath are well understood.
- [ ] Staging starts successfully with the same verification configuration.
- [ ] Readiness and rollout strategies account for startup aborts.
- [ ] Controlled rollback and configuration recovery procedures are in place.

## 17. Checklist when the application fails to start

- [ ] Confirm whether runtime verification is actually enabled.
- [ ] Confirm whether spring-modulith-runtime is on the runtime classpath.
- [ ] Search logs for RuntimeApplicationModuleVerifier or Violations.
- [ ] Read the entire list of violations and rule types.
- [ ] Record the consumer, provider, and involved types/packages.
- [ ] Distinguish module violations from BeanCreationException, configuration errors, or infrastructure failures.
- [ ] Compare module detection between tests and runtime.
- [ ] Check profiles, environment variables, and property overrides.
- [ ] Fix source/API/dependency metadata based on the root cause.
- [ ] Run architecture tests and context tests before redeploying.
- [ ] Monitor readiness and logs of new instances during rollout.

## 18. Conclusion

An application module violation can prevent the application from starting if runtime verification is enabled. The prerequisites are having the spring-modulith-runtime artifact on the runtime classpath and setting spring.modulith.runtime.verification-enabled to true; the property defaults to false. When activated, RuntimeApplicationModuleVerifier checks the module arrangement during startup and aborts if violations are detected.

Common errors include dependency cycles, internal package access, and direct dependencies outside allowedDependencies. Distinguish them from Spring bean creation or infrastructure failures, read the full diagnostics, and trace back to the consumer/provider/reference causing the violation. To minimize deployment risk, run ApplicationModules.verify() in CI, synchronize module detection between tests and runtime, enable the runtime gate in staging before production, and maintain a clear rollback plan. Runtime verification is an additional safeguard for architectural boundaries; it should go hand in hand with automated tests and controlled rollout processes.

## References

- [Spring Modulith — Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Configuration Properties](https://docs.spring.io/spring-modulith/reference/appendix.html)
- [Spring Modulith — Runtime Failure Analyzer API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/autoconfigure/FailedModuleVerificationFailureAnalyzer.html)
