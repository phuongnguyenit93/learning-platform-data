# Dependency and Architectural Boundary Checks

## 1. Lesson objectives

In the **Automated Checks** chapter of the **CODE_QUALITY_FUNDAMENTALS** module, we explore how to turn architectural rules into **automatically verifiable conditions**. A rule such as "business logic must not depend directly on storage infrastructure" becomes far more reliable if a violating change causes a test to fail right during development.

The module's goal is **to understand the properties that determine whether source code is reliable, understandable, and easy to change**. Checking dependency relationships helps surface hidden couplings early, limits cascading ripple effects, and clarifies where responsibility for change belongs as technology or business needs evolve.

After this lesson, you will be able to:

- Distinguish **compile-time dependencies**, **runtime call directions**, and **team-chosen architectural boundaries**.
- Identify common violations: core domain depending on adapters, dependency cycles, direct access to internal classes, and bypassing defined contracts.
- Write architectural tests with **ArchUnit and JUnit 5** to verify dependency rules expressible via Java classes and packages.
- Know when additional checks are needed for **build configurations**, **JPMS**, **public APIs**, or runtime behavior.
- Establish a strategy to bring checks into CI, manage existing violations, and avoid overly rigid rules that hinder legitimate refactoring.

## 2. What are dependencies and why control them?

A **dependency** is a relationship in which one component needs to know about or use another component. For example, class `OrderLookupService` uses interface `OrderReader`; a database adapter implements that interface; an application module uses a math library.

In Java, several kinds of dependencies must be distinguished:

| Type | Example | What can check it? |
| --- | --- | --- |
| **Code / bytecode dependency** | A class declares a field of type `OrderReader`, calls a method, uses an annotation, or instantiates another type | Class analysis with tools like ArchUnit; some tools detect further relations via bytecode |
| **Artifact / build dependency** | Subproject `app` declares it needs `adapter-db` or a JDBC library | Maven/Gradle dependency model and build rules |
| **JPMS dependency** | `module com.example.shop.app` declares `requires com.example.shop.catalog;` | Java compiler/module descriptor, tests on module path |
| **Runtime invocation** | `OrderLookupService` invokes an instance supplied by `JdbcOrderReader` through an interface | Integration tests, traces, and behavioral checks |
| **Dynamic or out-of-code dependency** | Reflection, class names in config, HTTP to another service, queue messages | Config analysis, contract/integration tests, operational observability |

**Runtime call direction is not identical to code dependency direction.** A business service can **call** an adapter method at runtime, while the service's source code only **knows an interface** residing in the application layer. It is the adapter that depends on the interface in order to implement it. This structure allows swapping adapters without modifying business logic.

The goal is not to "eliminate all dependencies"—that is unrealistic. The goal is **permitted dependencies with clear direction, free of cycles, and keeping volatile details out of places that need stability**.

## 3. Architectural boundaries must be stated before checking

Suppose an order management application is divided into four responsibility groups:

- **`domain`:** business models and invariants, needing no knowledge of databases or web interfaces.
- **`application`:** orchestrates use cases and declares required interfaces/ports; allowed to use domain models.
- **`adapter`:** implements ports using databases, files, HTTP, or memory; allowed to use application contracts and domain.
- **`web`:** receives and translates HTTP requests into use cases; does not bypass application to touch storage adapters directly.

A separate **composition root**, such as a `bootstrap` package, wires concrete implementations together at application startup.

```mermaid
flowchart TB
    W["web: receives requests"] --> A["application: use cases and ports"]
    A --> D["domain: business rules"]
    P["adapter.persistence: implements ports"] --> A
    P --> D
    B["bootstrap: wires system"] --> W
    B --> P
    B --> A
```

The diagram shows **code-level dependency direction**. At runtime, application can call the injected adapter instance; that does not create a reverse import from application to adapter.

In this example, the team can specify the **enforced rules**:

1. Classes in `domain` must not depend on classes in `application`, `adapter`, or `web`.
2. Classes in `application` must not depend directly on `adapter` or `web`.
3. Classes in `web` must not directly access classes in `adapter`; component wiring lives in `bootstrap`.
4. There must be no **dependency cycles** among the defined top-level package groups.
5. Build dependencies, public APIs, and runtime configuration must **align with the scope** of the rules above.

This is a **hypothetical policy for this lesson**, not a mandatory law for every project. A system organized into packages such as `feature-order` and `feature-payment` may require feature- or capability-based rules instead of layer-based ones. Architectural tests must start from **agreed decisions**, not from a randomly chosen tool template.

## 4. Java 17 example: design enabling proper dependency direction

Let us build an **order lookup** use case. The application needs to check whether an order exists, without needing to know whether data comes from JDBC, a cache, or an in-memory store.

### 4.1. Domain knows nothing of outer layers

```java
// com/example/shop/domain/Order.java
package com.example.shop.domain;

import java.util.Objects;

public record Order(String orderId, long subtotalVnd) {
    public Order {
        Objects.requireNonNull(orderId, "orderId");
        if (orderId.isBlank()) {
            throw new IllegalArgumentException("orderId must not be blank");
        }
        if (subtotalVnd < 0) {
            throw new IllegalArgumentException(
                    "subtotalVnd must not be negative");
        }
    }
}
```

`Order` uses only basic types and the Java standard library. Domain code contains no `import com.example.shop.adapter...` or persistence annotations tied purely to one database engine.

### 4.2. Application owns the data-reading contract

```java
// com/example/shop/application/OrderReader.java
package com.example.shop.application;

import com.example.shop.domain.Order;
import java.util.Optional;

public interface OrderReader {
    Optional<Order> findById(String orderId);
}
```

```java
// com/example/shop/application/OrderLookupService.java
package com.example.shop.application;

import com.example.shop.domain.Order;
import java.util.Objects;
import java.util.Optional;

public final class OrderLookupService {
    private final OrderReader orderReader;

    public OrderLookupService(OrderReader orderReader) {
        this.orderReader = Objects.requireNonNull(
                orderReader, "orderReader");
    }

    public Optional<Order> findById(String orderId) {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                    "orderId must not be blank");
        }
        return Objects.requireNonNull(
                orderReader.findById(orderId),
                "OrderReader must not return null");
    }
}
```

`OrderLookupService` knows the **`OrderReader` contract** and the `Order` type, without knowing which `JdbcOrderReader` or `InMemoryOrderReader` class is used at runtime.

### 4.3. Adapter depends on the application contract

```java
// com/example/shop/adapter/inmemory/InMemoryOrderReader.java
package com.example.shop.adapter.inmemory;

import com.example.shop.application.OrderReader;
import com.example.shop.domain.Order;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class InMemoryOrderReader implements OrderReader {
    private final Map<String, Order> ordersById;

    public InMemoryOrderReader(Map<String, Order> ordersById) {
        this.ordersById = Map.copyOf(
                Objects.requireNonNull(ordersById, "ordersById"));
    }

    @Override
    public Optional<Order> findById(String orderId) {
        Objects.requireNonNull(orderId, "orderId");
        return Optional.ofNullable(ordersById.get(orderId));
    }
}
```

`InMemoryOrderReader` is an illustrative implementation, not a durable storage adapter. When switching to JDBC, a class in `adapter.persistence` can implement the same `OrderReader`. Application code **does not need to import that implementation class**.

### 4.4. Composition root wires dependencies

```java
// com/example/shop/bootstrap/ShopBootstrap.java
package com.example.shop.bootstrap;

import com.example.shop.adapter.inmemory.InMemoryOrderReader;
import com.example.shop.application.OrderLookupService;
import com.example.shop.domain.Order;
import java.util.Map;

public final class ShopBootstrap {
    private ShopBootstrap() {}

    public static void main(String[] args) {
        var adapter = new InMemoryOrderReader(
                Map.of("ORDER-1", new Order("ORDER-1", 120_000)));
        var service = new OrderLookupService(adapter);
        System.out.println(service.findById("ORDER-1"));
    }
}
```

`ShopBootstrap` is allowed to know both application and adapter because it is responsible for wiring them together. **Do not forbid instantiating adapters everywhere** without making a transparent exception for the composition root. If the service directly called `new JdbcOrderReader(...)`, application code would depend straight on infrastructure and become harder to swap data sources.

Note: placing code in the right package **does not automatically prove** the API meets all requirements for error handling, transactions, data freshness, and security. Architectural checks are one layer of **structural** evidence, not a replacement for behavioral tests.

## 5. Writing architectural tests with ArchUnit and JUnit 5

**ArchUnit** is a Java library for expressing architectural rules by analyzing classes and dependency relationships. It integrates with JUnit 5 so each test run detects newly introduced forbidden dependencies.

The example below **assumes** the project has already added the ArchUnit JUnit 5 integration dependency to test dependencies. Do not assume a specific dependency version without knowing the build setup; the API packages used are:

- `com.tngtech.archunit.junit.AnalyzeClasses` and `ArchTest`.
- `com.tngtech.archunit.lang.ArchRule`.
- `com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses`.
- `com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices`.

A test class can be placed in the **test source set** of a component that has access to all production classes under inspection:

```java
// src/test/java/com/example/architecture/DependencyRulesTest.java
package com.example.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(packages = "com.example.shop")
class DependencyRulesTest {

    @ArchTest
    static final ArchRule domainMustNotKnowOuterLayers =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAnyPackage(
                            "..application..",
                            "..adapter..",
                            "..web..");

    @ArchTest
    static final ArchRule applicationMustNotKnowAdapters =
            noClasses()
                    .that().resideInAPackage("..application..")
                    .should().dependOnClassesThat()
                    .resideInAnyPackage(
                            "..adapter..",
                            "..web..");

    @ArchTest
    static final ArchRule webMustNotBypassApplication =
            noClasses()
                    .that().resideInAPackage("..web..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..adapter..");

    @ArchTest
    static final ArchRule topLevelPackagesMustNotFormCycles =
            slices()
                    .matching("com.example.shop.(*)..")
                    .should().beFreeOfCycles();
}
```

**How to read a rule:** "No class residing in `..application..` may depend on classes residing in `..adapter..` or `..web..`." If someone adds `import com.example.shop.adapter.persistence.JdbcOrderReader` into `OrderLookupService` and instantiates the adapter directly, the application rule test can detect the wrong dependency direction.

**Cycle rule:** `slices().matching("com.example.shop.(*)..")` groups classes by the package segment immediately following `com.example.shop`. For example, `application`, `domain`, `adapter`, and `web` become slices; a cycle across these groups can fail the test.

That is only the **chosen grouping granularity**. A cycle *between two subpackages both inside `adapter`* may go undetected by this top-level slice rule. If finer-grained packages need control, define appropriate slice patterns or dedicated rules.

### Conditions for the tests to have value

This structural check must **scan the right set of classes**. If a project has multiple artifacts yet the test only sees `domain` classes, a violation in `application` in another artifact might not be checked. Ensure relevant production classes are reachable for ArchUnit to import via test classpath configuration or appropriate artifact analysis.

Package names in examples only make sense if they match **actual** conventions. If code moves from layer-based packages to feature-based packages without updating rules, tests may miss violations or produce false failures.

When first adding these tests, introduce **a controlled violation** on a development branch, verify the test fails, and then revert that edit. This step prevents tests that are "green simply because they scanned no matching classes," rather than trusting a PASS blindly.

## 6. Violation cases and fixing in the right direction

Suppose the service needs to read orders from a database. One approach incompatible with the chosen policy is having `application` directly instantiate an object from `adapter.persistence`:

```java
// Violation sketch: application depends directly on adapter.
package com.example.shop.application;

import com.example.shop.adapter.persistence.JdbcOrderReader;

// ...
// new JdbcOrderReader(dataSource) is created inside the use case.
```

Under the illustrative policy, the issue is not the name `JdbcOrderReader`, but **storage details intruding into business orchestration**. When switching to a cache, a different database, or a fake adapter for testing, application logic would have to change.

A more appropriate structure is:

1. Keep the `OrderReader` interface where it expresses the application's need.
2. Have `JdbcOrderReader` in adapter implement that interface.
3. Wire the concrete object in `bootstrap` or dependency injection configuration.
4. Have `OrderLookupService` receive `OrderReader` via constructor as shown.
5. Run behavioral and architectural tests to confirm business results are unchanged and dependency direction is respected.

**Do not "fix" warnings by renaming packages, using reflection to call forbidden classes, or adding test skips** while leaving the real boundary broken. If the policy no longer fits, review the architectural change with justification and update the rules accordingly.

## 7. Checking build configuration and transitive dependencies

ArchUnit analyzes relationships expressed across the classes it imports. It **does not completely replace** controlling artifact dependencies in Maven/Gradle.

For example, in a system split into Gradle subprojects `:domain`, `:application`, `:adapter-db`, and `:app`, an allowed dependency direction might be:

```text
:application  --> :domain
:adapter-db   --> :application, :domain
:app          --> :application, :adapter-db
```

This is only a **hypothetical model**, not a verified diagram of any repository. If `:domain` declares `implementation(project(":adapter-db"))`, the boundary is already breached in build configuration even before any domain class directly uses an adapter.

An example dependency declaration in a **Gradle build script**:

```kotlin
// Illustrates only the :application subproject build file.
dependencies {
    implementation(project(":domain"))
}
```

Application code does not need to declare `:adapter-db` directly. To verify in practice, use build-tool dependency reports, dependency ban rules, or dedicated architecture verification tasks.

Examples of **diagnostic** commands, not commands executed in this lesson:

```text
./gradlew :application:dependencies
./gradlew :application:dependencyInsight --dependency <library-name>
```

Commands and task names must be adjusted to your shell, build, and project configuration. Beyond direct dependencies, consider **transitive dependencies**: a library pulled in across multiple layers can bring incompatible versions, security vulnerabilities, or APIs that should not surface on public boundaries.

### Do not equate declared dependencies with actual usage

- **Build configuration** shows which libraries a module or artifact **can** use per declarations and resolution rules.
- **Class analysis** shows which types compiled code **currently references** within the scanned class set.
- **Integration testing** verifies that certain interactions occur **for real at runtime**.

All three views complement one another. An unused dependency declared in the build might not be flagged by class-import rules; conversely, classes forming a cycle within a single artifact need not create a cycle in the subproject graph.

## 8. Java module boundaries (JPMS) are a different mechanism

If a project uses the **Java Platform Module System (JPMS)**, `module-info.java` descriptors define named modules, `requires` relations, and `exports` packages. For example:

```java
// module-info.java of domain artifact, illustrated separately.
module com.example.shop.domain {
    exports com.example.shop.domain;
}
```

```java
// module-info.java of application artifact, illustrated separately.
module com.example.shop.application {
    requires com.example.shop.domain;
    exports com.example.shop.application;
}
```

```java
// module-info.java of adapter artifact, illustrated separately.
module com.example.shop.adapter {
    requires com.example.shop.application;
    requires com.example.shop.domain;
    exports com.example.shop.adapter.inmemory;
}
```

These three snippets are **three separate descriptors belonging to three different artifacts**, not combined in one `module-info.java`. Here, the application module requires the domain module, while adapter requires both application contracts and domain. There is no `requires com.example.shop.adapter` in the application module.

JPMS can prevent certain accesses to **non-exported** packages when using the module path, yet an architectural policy is still required to decide what **should** be depended upon. For instance, exporting a package does not mean every module should be allowed to depend on it under the chosen architecture.

Projects using only the **classpath** are not protected by the same JPMS access controls; many projects use Maven/Gradle subprojects **without** named modules. Furthermore, reflection and frameworks may use `opens`; inspect actual configuration rather than assuming `exports` checks cover all dynamic access.

## 9. Checking dependency cycles and API stability

### 9.1. Dependency cycles make change hard to control

Suppose:

```text
domain --> application
application --> adapter
adapter --> domain
```

This cycle means a change in adapter can ripple back into domain along the dependency path. At the build level, module cycles may be rejected by the build tool; at the package or class level within one artifact, cycles may still compile yet make the design harder to split and test.

Not every class-level cycle is an error to eliminate blindly regardless of semantics. For example, two data types forming one model may reference each other by contract. The goal is to prevent **undesired cycles across responsibility boundaries**. Choose the right checking granularity: layer, feature, package, or artifact.

### 9.2. Do not access internal classes

Another rule might be "only the library's `..api..` package may be used by other modules." On the classpath, naming a package `internal` **does not by itself prevent** importing `public` classes inside it. Teams can use JPMS, artifact structure, or dependency analysis rules to forbid that access path.

However, do not write a blanket rule like "every class with `internal` in its name is forbidden" if actual packages have different meanings or legitimate tests need access to a special boundary. Policies must target the exact **maintenance contract** the team intends to preserve.

### 9.3. Exposing unintended data types

For example, `OrderLookupService`'s API returns an adapter's `JpaEntity` directly. Even if no reverse imports appear in a few classes right now, the public contract now depends on a persistence type. Changing the ORM or database schema will impact callers.

Additional boundaries worth checking:

- Does application's public API expose types belonging solely to adapter/framework layers?
- Does domain use database-specific annotations or exceptions?
- Does an adapter directly call internals of another feature instead of using published contracts?
- Are DTOs/contracts independent of persistence models when infrastructure replacement is required?

Some properties can be expressed via rules on method signatures, fields, annotations, and packages; others require **contract review and behavioral tests**.

## 10. Integrating architectural checks into CI

A rule that only lives in documentation is easily forgotten. Automated checks ensure violating PRs receive early feedback:

```mermaid
flowchart TD
    A[Pull request modifies code or build] --> B[Compile and check dependency configuration]
    B --> C[Run architectural tests on relevant classes]
    C --> D{Violations found?}
    D -->|Yes| E[Display dependency path and broken rule]
    E --> F[Fix design or review controlled decision]
    F --> B
    D -->|No| G[Behavioral tests, integration tests, and review]
    G --> H[Evaluate results and remaining risks]
```

A well-structured pipeline can:

1. **Compile all code under inspection:** ensure tests do not skip modules because they were not built or missing from the classpath.
2. **Run architectural rules alongside other tests:** rules must have an execution path in CI, not sit in test sources excluded from running tasks.
3. **Report useful violations:** show source class, target class, relationship type, and violated rule so developers find the root cause quickly.
4. **Maintain reasonable feedback times:** cheap rules run on every PR; heavier analyses can be scheduled appropriately without dropping critical checks.
5. **Handle exceptions transparently:** if a dependency is genuinely needed, update the policy or structure with review; do not silently disable all checks.
6. **Combine behavioral and integration testing:** green dependency-direction tests do not ensure payments, concurrency, or deployments are correct.

When a legacy system already has many violations, enabling global rules immediately can produce a flood of errors that drives the team to turn checks off. A **controlled baseline** can be used: record known existing violations, block new ones, and plan debt reduction. Baselines need an owner, rationale, and review date; they must never become a blanket bypass for every change.

## 11. Limitations of automated checks

No tool automatically understands full architectural intent. Evidence from static analysis and dependency graphs has limits:

| What you need to know | What tools can detect | What still needs to be done |
| --- | --- | --- |
| Java code dependencies | Many relationships across classes, methods, fields, annotations, and calls | Ensure complete class scanning and matching package/module patterns |
| Build dependencies | Declared and resolved artifacts | Analyze transitive dependencies, versions, and runtime scopes |
| JPMS | Module/export boundaries in module-path mode | Verify deployment mode, reflection, and actual module graph |
| Reflection/config | Certain patterns analyzable from config | Integration tests with real frameworks and configurations |
| HTTP/messaging | Client types or call gateways may be partially identified | Contract tests, service maps, runtime observability |
| Business behavior | Certain structural invariants | Unit/integration tests; requirements verification |
| Performance/reliability | May spot certain excessive dependencies | Benchmarks, load tests, fault testing, and telemetry |

**Green architectural rules only state that the implemented rule set found no violations in the scanned scope.** They do not prove the system has an optimal architecture, zero dynamic dependency leaks, or complete business correctness.

Specifically:

- **Dependencies via reflection** may not appear as direct imports.
- **REST calls** to another service may only be URL strings or configuration.
- **Message queues** can create dependencies on event schemas and ordering assumptions.
- **Generated code** can reside in a separate source set not scanned during tests.
- **Annotation processors, plugins, `ServiceLoader`**, or dynamic class loading can create relationships needing different verification methods.

Thus, treat automated results as **one layer of evidence**, complementing architecture reviews, contract tests, and operational checks.

## 12. Designing good rules: strict enough without backfiring

An overly broad rule can ban legitimate dependencies; an overly narrow rule can stay green even when architecture breaks.

For instance, a rule saying "no package may import any other package" would make an application nearly unusable. A rule saying "domain must not depend on adapters" has clear meaning and still allows domain to use the Java standard library and its own types.

Proceed step by step:

1. **Pick boundaries worth protecting:** where reasons to change are independent, contracts are shared by many components, or reverse-dependency costs are high.
2. **State the rule clearly:** "application must not import adapter," rather than "architecture must be clean."
3. **Map concepts to actual code:** which packages, artifacts, JPMS modules, or annotations represent that boundary?
4. **Match tools to evidence types:** ArchUnit for class/package relationships; build graphs for artifacts; integration tests for dynamic paths.
5. **Create a test violation:** verify the rule turns from green to red when broken.
6. **Account for exceptions and wiring points:** composition root may use adapters; adapters may use ports; tests may need fakes.
7. **Review rules when architecture evolves:** when moving from layered to feature packaging, do not leave old package globs untouched as if the design never changed.

**Rule stability matters:** checks should not fail merely for renaming an internal helper while responsibility boundaries hold. Yet importing an infrastructure class directly into application must fail even when business unit tests remain green.

## 13. Practice exercise

Suppose a project has these packages:

```text
com.example.shop.domain
com.example.shop.application
com.example.shop.adapter.persistence
com.example.shop.web
com.example.shop.bootstrap
```

The team agrees: domain is independent of outer layers; application may use domain but not web/persistence; adapter implements application ports; bootstrap wires implementations together.

Examine four scenarios:

**Scenario A.** `OrderLookupService` in application directly instantiates `JdbcOrderReader`. Unit tests remain green.

**Scenario B.** `JdbcOrderReader` in adapter imports `OrderReader` and `Order`, and is passed into the service by bootstrap.

**Scenario C.** A new feature uses reflection to load an adapter class by name from configuration, while ArchUnit only checks static class relationships.

**Scenario D.** After renaming package `application` to `feature.order.usecase`, rules still match on `..application..` and CI stays green.

Answer:

1. Which cases comply with the policy, and which violate it?
2. Which ArchUnit rule can detect A? Why might it fail to detect C?
3. What test types besides import-direction checks are needed for B?
4. Why is D dangerous even though all checks are green?
5. If one special component must depend directly on an adapter, how should the exception be documented and controlled?

**Hints:** A violates because application depends on infrastructure; B follows the right dependency direction, yet still requires behavioral, integration, and wiring tests. C can slip past static analysis due to reflection/config; add runtime and configuration checks. D shows the rule has drifted out of scope—update rules and verify with a controlled violation. Valid exceptions need clear scope, rationale, and review, not disabling all architectural tests.

## 14. Checklist for review and CI integration

Before concluding that architectural boundaries are protected, confirm:

- **Policy is clearly documented:** which layers/features/modules may depend on which?
- **Import scope is sufficient:** do tests see classes from all artifacts requiring analysis?
- **Rule expressions match real package layout:** is any code missed due to renaming or source-set changes?
- **Rules fail when a violation is intentionally introduced:** can this be verified rather than trusting green?
- **Build configuration is consistent:** are there artifact dependencies violating policy even before classes are used?
- **Cycles are checked at the right granularity:** top-level packages, features, or subprojects?
- **Public APIs do not leak unintended infrastructure details:** are signatures and contracts checked when needed?
- **Side effects and dynamic paths are checked separately:** reflection, config, HTTP, messaging, and DI behave properly?
- **CI runs the right tasks and environment:** tests are not filtered out, skipped, or run on only part of the code?
- **Exceptions and architectural debt have owners:** is there a plan to revisit and block new debt?

Every answer should tie to **specific rules, configurations, or evidence**, not just "follows clean architecture."

## 15. Key takeaways

**Dependency and architectural boundary checks** turn design decisions from static documents into **automated feedback whenever code changes**. State permitted dependency directions clearly, model actual package/artifact/module scopes accurately, write tests that catch violations, and run them in CI. At the same time, distinguish **compile-time dependency graphs**, **build configuration**, and **runtime interactions**: no single tool checks everything on its own. Combining appropriate rules, behavioral tests, integration tests, and review makes source code **clearer in its boundaries, freer of reverse dependencies, and safer to change**.
