# Evaluating Static Verification and Runtime Verification

## Goals of the Evaluation

Spring Modulith provides two points in time to verify the application module model:

- **Static verification** runs against the model built from source code and bytecode, typically invoked in tests via **ApplicationModules.verify()**.
- **Runtime verification** checks the module model when the application starts up, via Spring Modulith's runtime support.

Both protect architectural rules such as having no dependency cycles between modules, not accessing internal packages of other modules, and only using permitted modules when an allowlist is declared.

This evaluation helps you choose the right verification points, analyze the protection scope of each mechanism, design a CI pipeline, and decide whether to enable verification at application startup.

## What Does Static Verification Check?

Static verification is typically invoked in an architecture test:

~~~java
package com.acme.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

**ApplicationModules.of(ShopApplication.class)** builds the module model from the application. **verify()** runs architectural checks on that model and throws an exception if violations are found.

Key default rules include:

- No cycles at the application module level. The dependency graph between modules must be a directed acyclic graph.
- Modules may only access types in another module's exposed API packages. Accessing internal packages of other modules is rejected, unless the module is declared `OPEN`.
- If a module declares **allowedDependencies**, outgoing dependencies must be within the allowed modules or named interfaces.
- If jMolecules ArchUnit is on the classpath, corresponding DDD architectural rules can also be enforced under default verification configuration.

Static verification relies on code structure and type references analyzed from bytecode. Thus, it is well-suited for catching an import or call that crosses module boundaries early, during development and before changes are merged.

Be clear on what *static* means here: this is dependency structure analysis, not checking Java's `static` keyword and not a compiler syntax check. Code can compile cleanly and still violate module rules.

## What Does Runtime Verification Check?

When adding **spring-modulith-runtime** to an application, Spring Boot auto-configuration registers components supporting the module model at runtime, including **RuntimeApplicationModuleVerifier**.

Gradle declaration example:

~~~groovy
dependencies {
    runtimeOnly("org.springframework.modulith:spring-modulith-runtime")
}
~~~

Maven example:

~~~xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-runtime</artifactId>
    <scope>runtime</scope>
</dependency>
~~~

The runtime verifier only executes verification when the property is enabled:

~~~properties
spring.modulith.runtime.verification-enabled=true
~~~

When enabled, Spring Modulith checks the application module model during startup. If violations are detected, startup is halted. That prevents a deployable artifact whose module structure violates defined rules from continuing to run as if its architecture were valid.

Runtime verification is especially helpful when an application has runtime components requiring the module model, when using custom module detection, or when the team wants an extra guardrail at application startup.

However, runtime verification is still a check of the structural module model. It is not a tool that traces every method call in production, does not measure dependencies arising from live data, and does not replace observability. Nor does it verify that events were processed successfully, transactions committed properly, or business logic returned expected results.

## Comparing the Two Verification Points

| Criterion | Static Verification | Runtime Verification |
|---|---|---|
| Timing | During tests or pre-merge check steps | At application startup |
| Invocation | `ApplicationModules.verify()` | `spring-modulith-runtime` and verification-enabled property |
| Input | Model built from application class and available bytecode | Module model initialized in the application runtime |
| Feedback | Test fails; CI can block the change | Startup fails when violations are detected |
| Appropriate Location | Developer machine, pull request, CI | Staging, production, or environments needing startup artifact verification |
| Primary Purpose | Catch violations early during development | Re-verify the model in the application's running environment |
| Limitations | Does not prove runtime or business behavior is correct | Not dynamic tracing of all interactions or business testing |

The two mechanisms complement each other. Static verification gives fast feedback to the development team. Runtime verification confirms the module model loaded at startup and can prevent the application from running with an invalid structure.

## Architectural Rules to Agree On

Before choosing verification mechanisms, the team must define the rules the system intends to uphold.

### 1. No Cycles Between Modules

Suppose **orders** depends on **catalog**, **catalog** depends on **pricing**, and **pricing** in turn depends on **orders**. This graph forms a cycle:

~~~mermaid
flowchart LR
    O["orders"] --> C["catalog"]
    C --> P["pricing"]
    P --> O
~~~

Cycles make modules hard to change independently. Static verification can detect cycles from the dependency structure; runtime verification can re-check that model at application startup.

### 2. Only Access Exposed APIs

A module should not access repositories, entities, or services inside another module's internal packages. If functionality needs to be shared, expose an API at the root package or a named interface.

For example, **orders** can use **catalog::api**:

~~~java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = "catalog::api"
)
package com.acme.shop.orders;
~~~

This declaration restricts `orders`'s dependencies to `catalog`'s `api` named interface. Declaring an allowlist does not expose that package by itself; the `catalog` module must still annotate the corresponding named interface.

### 3. Only Depend on Permitted Modules

If a module declares **allowedDependencies**, every outgoing dependency must match that list. When adding a new relationship, the team should assess whether it reflects a business responsibility or couples modules more tightly.

### 4. DDD Rules and Additional Rules

If the project uses jMolecules ArchUnit, DDD rules can be included in verification. The team can also register custom architectural rules via **VerificationOptions**.

For example, adding an ArchRule to verification:

~~~java
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.core.VerificationOptions;

var options = VerificationOptions.defaults()
    .withAdditionalVerifications(myArchitectureRule);

ApplicationModules.of(ShopApplication.class).verify(options);
~~~

**myArchitectureRule** is a project-defined ArchUnit rule. Keep additional rules clearly named, purposefully scoped, and reviewed alongside architectural changes.

## Designing the Verification Pipeline

A suitable pipeline can place static verification in the mandatory test stage:

~~~mermaid
flowchart TD
    A["Developer modifies source code"] --> B["Compile and test"]
    B --> C["Static module verification"]
    C --> D{"Verification PASS?"}
    D -->|"No"| E["Block merge and fix violations"]
    D -->|"Yes"| F["Build artifact"]
    F --> G["Deploy to test environment"]
    G --> H["Runtime verification at startup"]
    H --> I{"Startup PASS?"}
    I -->|"No"| J["Stop deployment and investigate"]
    I -->|"Yes"| K["Continue integration and operational checks"]
~~~

At the test step, **ModularityTests** must run in the project's default test command. Do not place it in a source set or task that CI can accidentally skip.

At the runtime step, the artifact must have **spring-modulith-runtime** on the runtime classpath and verification enabled in the target environment. If a custom detection strategy is used, its class and configuration must be in production sources so runtime loads the same model the team verified.

Do not treat a green pipeline as evidence if the static verification step did not actually execute. Likewise, runtime verification only takes effect in environments where the dependency is loaded and the corresponding property is enabled.

## Evaluating Enabling Runtime Verification Per Environment

Not every environment needs the same configuration. Choose based on deployment goals:

| Environment | Static Verification | Runtime Verification | Reason |
|---|---|---|---|
| Developer machine | Run frequently | As needed | Fast feedback during structural changes |
| CI pull request | Mandatory | Can run in smoke tests | Block violations before merging |
| Staging | Already run in CI | Recommended during startup checks | Confirm deployable artifact and configuration |
| Production | Already run in CI | Enable if team wants fail-fast startup | Prevent application from starting with an invalid module model |

When enabling runtime verification in production, understand that violations will prevent the application from starting successfully. This is intentional protective behavior. Operations teams need startup logs and an appropriate rollback or remediation process if a deployed release is blocked.

If the team is not yet ready for startup to be blocked, enable runtime verification first in staging and include the result in release criteria. Once rules and configuration stabilize, decide the scope for enabling in production.

## Runtime Configuration and Custom Module Detection

An application can use a custom **ApplicationModuleDetectionStrategy** to select modules by naming convention or custom rules. If the strategy lives only in **src/test/java** and is registered in **src/test/resources**, static verification in tests may run properly, while runtime lacks that class or configuration.

When runtime needs the same strategy:

- Place the implementation class in **src/main/java**.
- Set **spring.modulith.detection-strategy** in **src/main/resources/application.properties**.
- Ensure **spring-modulith-core** is on the compile classpath to compile the strategy class.
- Add **spring-modulith-runtime** at runtime scope if using runtime support.

Configuration example:

~~~properties
spring.modulith.detection-strategy=com.acme.shop.architecture.BusinessModuleDetectionStrategy
spring.modulith.runtime.verification-enabled=true
~~~

Tests and runtime should use the same module detection rules. If the two environments select different packages, the team could verify one architecture in CI while launching a different model in production.

## Troubleshooting When Static and Runtime Results Differ

If static verification passes but runtime verification fails, compare the inputs that build the model:

1. Is the application class used as the starting point the same?
2. Is the custom detection strategy on the production classpath?
3. Is **spring.modulith.detection-strategy** loaded in the runtime profile?
4. Does the artifact contain the exact same classes and packages as the tested source?
5. Are Spring Modulith and dependency versions consistent between tests and runtime?
6. Does any profile or deployment configuration alter how modules are detected?

If runtime verification succeeds but static verification did not run in CI, the pipeline lacks a pre-merge guardrail. Move the architecture test into a mandatory task and verify test reports show it executed.

If both succeed yet a business flow still fails, inspect at the appropriate layer: unit tests, integration tests, module tests, transaction tests, event publication, or observability. Do not expect architectural verification to prove things outside its scope.

## Analyzing a Design Scenario

A development team has three modules: **orders**, **inventory**, and **notifications**:

- **orders** calls the public API of **inventory**.
- **notifications** listens to the **OrderCompleted** event published by **orders**.
- A new change causes **inventory** to import **OrderRepository** from **orders**'s internal package.

During review, static verification detects that `inventory` is accessing an internal package. The team fixes the code to use the exposed API or event contract, and the architecture test then passes.

When deployed to staging, runtime verification also passes. This confirms that the module model loaded in the deployable artifact satisfies the declared structural rules.

However, the team still needs integration tests to confirm:
- The `inventory` API returns correct results when an order has multiple items.
- The `notifications` listener processes events at the right time.
- Event publication completes or retries according to configuration.
- Notification failures do not corrupt order state.

Static and runtime verification confirm module structure. The remaining tests and operational tools verify application behavior.

## Checklist for the Design Review Session

When reviewing an architectural change, answer the following questions:

**On Rules**
- Do the modules form an acyclic graph?
- Do consumers only use public APIs or exposed named interfaces?
- Does **allowedDependencies** restrict strictly to necessary dependencies?
- Are there any DDD rules or additional architectural rules that should run?

**On Static Verification**
- Does a test calling **ApplicationModules.verify()** exist?
- Is the test executed in a mandatory CI pipeline?
- Does the CI report clearly show the verification outcome?
- Are new violations fixed at their root cause?

**On Runtime Verification**
- Is **spring-modulith-runtime** on the runtime classpath?
- Is **spring.modulith.runtime.verification-enabled** enabled in the intended environments?
- Is any custom detection strategy present in production sources?
- Does the operations team understand that startup will fail if violations are detected?

**On Scope**
- Are there module or integration tests for critical cross-module flows?
- Are there dedicated tests for events, transactions, and persistence?
- Are logs and observability sufficient to investigate startup or business flow failures?

## Practice Exercise

A Spring Boot application already has this test:

~~~java
@Test
void verifiesModuleStructure() {
    ApplicationModules.of(ShopApplication.class).verify();
}
~~~

The team wants to add runtime verification in staging and production. The application currently uses a custom detection strategy in the test source set.

Formulate the design decision:

1. Identify the rules static verification is currently protecting.
2. Move the custom detection strategy and registration config into production sources if runtime needs it.
3. Add **spring-modulith-runtime** to the runtime classpath.
4. Enable **spring.modulith.runtime.verification-enabled=true** in staging.
5. Confirm staging startup succeeds with the built artifact.
6. Discuss operational risks if production startup is halted due to an architectural violation.
7. Keep static verification in CI and add integration tests for critical events/APIs.
8. Decide on enabling runtime verification in production based on startup failure handling and rollback capability.

Expected outcome: the team has a clear decision on the scope of static and runtime verification, understands that the two mechanisms check the same module model at two different times, and does not use runtime verification as a substitute for behavioral testing or operational monitoring.

## Completion Criteria

You have mastered this topic when you can:

- Explain the rules checked by **ApplicationModules.verify()**.
- Distinguish static verification in tests/CI from runtime verification at application startup.
- Configure **spring-modulith-runtime** and **spring.modulith.runtime.verification-enabled**.
- Explain why custom module detection must reside in production sources if used at runtime.
- Assess the impact of startup failures and choose which environments enable runtime verification.
- Identify which behaviors still require separate unit tests, integration tests, module tests, and observability.

References:

- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Modulith — Runtime Support](https://docs.spring.io/spring-modulith/reference/runtime.html)
- [ApplicationModules API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [RuntimeApplicationModuleVerifier API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/runtime/autoconfigure/SpringModulithRuntimeAutoConfiguration.RuntimeApplicationModuleVerifier.html)
