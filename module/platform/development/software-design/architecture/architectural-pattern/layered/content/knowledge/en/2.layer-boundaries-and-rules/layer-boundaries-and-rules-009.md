# Layer Boundaries and Rules

## Establishing Inter-Module Dependency Rules and Automatically Detecting Violations

In the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module — **Learning to Organize Software with Layered Architecture** — dividing source code into layers or modules delivers value only when those boundaries are maintained. If every module can import every other module, the initial structure gradually loses meaning: the domain layer learns database details, presentation calls adapters directly, or two modules form a dependency cycle.

This lesson explains how to define permitted dependency directions between modules and turn those rules into automated checks. Examples use a Java retail application with presentation, application, domain, infrastructure, and bootstrap parts. Module names and counts can vary by project; the dependency matrix must reflect the system's real boundaries.

## 1. Why Define Dependency Directions?

One module can use another module through data types, interfaces, method calls, annotations, or configuration. Each such relationship creates a **dependency**. We write `A -> B` when A's source code needs to know a type or contract belonging to B in order to compile or operate as designed.

As the number of modules grows, dependencies form a directed graph. This graph needs an intentional structure:

- Core business modules should not depend on HTTP interfaces or specific persistence libraries.
- Presentation modules should send requests through application contracts instead of accessing databases directly.
- Infrastructure adapters should implement contracts defined on the inside, rather than forcing business logic to know concrete adapters.
- Modules should not form dependency cycles that make changing or compiling one part hard to manage.

A program can still compile and run even when its architecture has been violated. For example, `OrderController` can call `JpaOrderRepository` directly, yet doing so exposes storage details to the HTTP flow and bypasses application use cases. Therefore, standard compilation checks are not enough to protect all architectural rules.

### Distinguishing Meanings of the Word "Module"

In a Java project, "module" can refer to different boundaries:

| Boundary Type | Meaning | Common Enforcement Mechanisms |
| --- | --- | --- |
| Logical module | A group of code with clear responsibilities and internal APIs; can be represented via packages | Package conventions, ArchUnit |
| Build module | A subproject in Maven or Gradle with dependencies declared in the build | Maven POM, Gradle project dependencies |
| Java module (JPMS) | A module unit of the Java Platform Module System, declared in `module-info.java` | `requires`, `exports`, `opens` |

These three boundaries may overlap but are not identical by default. One project might have only a single Gradle project yet split into several logical modules using packages. Another project might separate each logical module into its own Gradle subproject and JPMS module. Identify which boundary is being protected before writing rules.

## 2. Defining Modules and Public Contracts

Before writing checks, list the modules, their responsibilities, and the contracts other modules are permitted to use. For example, source code can be organized as follows:

```text
com.acme.shop
├── bootstrap       # Application startup and wiring adapters
├── presentation    # REST controllers and HTTP conversion
├── application     # Use case orchestration and defining required ports
├── domain          # Business models and rules
└── infrastructure  # JPA adapters, messaging, and technical integrations
```

Packages are simply how boundaries are represented in this example. If a module is extracted into a separate project, the package can reside in that project; if using JPMS, each module can also declare which packages it exports.

A module should expose exactly what callers need. For instance, `application` might expose `PlaceOrder` or `OrderStore` as contracts; detailed implementation classes and internal helpers should not become part of the default API. Limiting the API helps keep internal changes from affecting other modules.

When defining boundaries, answer three questions:

1. Which decisions or tasks is the module responsible for?
2. Which contracts of this module do other modules need to use?
3. Which packages, classes, or libraries must remain internal?

Do not create modules just to increase package count. A boundary is valuable when it separates responsibilities, controls change, or enables independent testing and deployment.

## 3. Building a Permitted Dependency Matrix

First agree on the arrow convention. In this lesson, `A -> B` means **A is permitted to depend on B**. With an organization using application ports, an example matrix could be:

| Consuming Module | Permitted to Depend On | Not Permitted to Depend Directly On |
| --- | --- | --- |
| `presentation` | `application` | `domain`, `infrastructure` |
| `application` | `domain` and necessary foundational libraries | `presentation`, `infrastructure` |
| `domain` | Java standard libraries or explicitly approved domain libraries | `presentation`, `application`, `infrastructure` |
| `infrastructure` | `application` contracts and `domain` models needed by adapters | `presentation` |
| `bootstrap` | `presentation`, `application`, `infrastructure` to wire the application | Should not hold business rules in place of `domain` or `application` |

Corresponding valid relationships include:

```text
presentation    -> application
application     -> domain
infrastructure  -> application
infrastructure  -> domain
bootstrap       -> presentation, application, infrastructure
```

In this example, `application` defines the `OrderStore` port; `infrastructure` provides `JpaOrderStore implements OrderStore`. Thus, the adapter's source code depends on the application contract, while the application service knows only the interface. At runtime, calls through the interface are routed to the adapter bean supplied by Spring.

A matrix is a design policy, not a universal rule. Some architectures place repository ports in `domain`, some use a separate `contracts` module, and small applications combine certain responsibilities. If contract placement changes, update the matrix and checks accordingly. What matters is keeping dependency directions clear and preventing core logic from being locked to external details.

### Avoiding Dependency Cycles

Suppose `catalog -> pricing`, `pricing -> inventory`, and `inventory -> catalog`. That forms a cycle. Changing `catalog`'s API can force both remaining modules to change; testing or reusing one module in isolation also becomes harder.

An acyclic dependency graph (DAG) helps establish build order and clarify which modules are foundational. If two modules need each other's data, consider one of the following options:

- Move the stable contract both truly need into a smaller module with a clear responsibility.
- Invert the dependency using an interface/port defined by the side needing that capability.
- Merge the two parts if they always change together and there is no practical reason to separate them.
- Replace direct calls with events or messages when the business allows asynchronous processing; this still requires clear contracts and operational rules.

Do not resolve cycles by dumping all shared classes into an unbounded `common` package. An overly broad shared module tends to accumulate dependencies from the entire system and blur initial boundaries.

## 4. Enforcement at Build-Module and JPMS Levels

When a project uses multiple Maven/Gradle subprojects, declaring dependencies between projects manages the build graph and restricts the compile classpath. If `infrastructure` classes are not on `application`'s compile classpath, application code cannot import them. However, transitive dependencies can place a library on the classpath even without a direct project declaration; therefore, inspect `api`/`implementation` configurations or dependency scopes alongside architectural rules.

With the Java Platform Module System, `module-info.java` can restrict which modules can read which modules and which packages are public. Abbreviated example:

```java
// domain/src/main/java/module-info.java
module com.acme.shop.domain {
    exports com.acme.shop.domain.model;
}
```

```java
// application/src/main/java/module-info.java
module com.acme.shop.application {
    requires com.acme.shop.domain;
    exports com.acme.shop.application.api;
    exports com.acme.shop.application.port;
}
```

```java
// infrastructure/src/main/java/module-info.java
module com.acme.shop.infrastructure {
    requires com.acme.shop.application;
    requires com.acme.shop.domain;
}
```

In this setup, `domain` declares no `requires` on `application` or `infrastructure`; `application` does not read the infrastructure module either. The infrastructure module reads application contracts and domain models to implement adapters. The bootstrap module can `requires` the modules it needs to wire together. Exported package names must match the project's actual packages.

`requires` governs readability between JPMS modules; `exports` specifies packages made public to other modules. `opens` enables deep reflection access when needed, such as for certain frameworks. Avoid making `opens` or `exports` broader than necessary because they widen the exposed surface.

Build-level and JPMS controls are helpful, yet they do not fully replace class/package-level architectural rules. A single project can contain multiple logical modules; a single JPMS module can also contain multiple packages with differing dependency policies. Accordingly, checks can be supplemented with ArchUnit.

## 5. Automated Verification with ArchUnit

**ArchUnit** is an architecture testing library for Java. It reads compiled bytecode and lets you express rules about packages, classes, annotations, dependencies, and component slices as tests. When a rule is violated, the test fails and reports offending dependencies so the team catches issues early during builds or CI.

Add the `archunit-junit5` artifact to your Maven or Gradle test configuration, selecting a version compatible with JUnit and your project's build setup. Gradle Kotlin DSL example:

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<archunit-version>")
}
```

The example below encodes the matrix policy using `layeredArchitecture`. Even though the API calls the groups layers, we can use them to represent logical modules organized by package:

```java
package com.acme.shop.archtests;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.Architectures.layeredArchitecture;
import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(packages = "com.acme.shop")
class ModuleArchitectureTest {

    @ArchTest
    static final ArchRule module_dependencies_follow_policy =
        layeredArchitecture()
            .consideringAllDependencies()
            .layer("Bootstrap").definedBy("com.acme.shop.bootstrap..")
            .layer("Presentation").definedBy("com.acme.shop.presentation..")
            .layer("Application").definedBy("com.acme.shop.application..")
            .layer("Domain").definedBy("com.acme.shop.domain..")
            .layer("Infrastructure").definedBy("com.acme.shop.infrastructure..")
            .whereLayer("Bootstrap").mayNotBeAccessedByAnyLayer()
            .whereLayer("Presentation").mayOnlyBeAccessedByLayers("Bootstrap")
            .whereLayer("Application").mayOnlyBeAccessedByLayers(
                "Presentation", "Infrastructure", "Bootstrap")
            .whereLayer("Domain").mayOnlyBeAccessedByLayers(
                "Application", "Infrastructure")
            .whereLayer("Infrastructure").mayOnlyBeAccessedByLayers("Bootstrap");

    @ArchTest
    static final ArchRule module_packages_must_be_acyclic =
        slices().matching("com.acme.shop.(*)..")
            .should().beFreeOfCycles();
}
```

In `mayOnlyBeAccessedByLayers`, read it as **which modules are permitted to depend on the layer being constrained**. For instance, `Application` may only be used by `Presentation`, `Infrastructure`, and `Bootstrap`; `Domain` may only be used by `Application` and `Infrastructure`. `Infrastructure` may only be accessed by `Bootstrap` for wiring. Thus, controllers cannot call JPA adapters directly without failing the test.

The `slices()` rule divides packages into slices matching `com.acme.shop.(*)..` and requires those slices to be cycle-free. This pattern assumes the first segment after `com.acme.shop` is the logical module name. If the project's package structure differs, adjust the pattern so each slice corresponds to the boundary you want to check.

This code is an illustrative template for the package structure shown. When applying it, tailor package names, permitted accessing layers, and class-scanning scope to match actual source code. If the project contains packages outside the architecture—such as generated code, migration scripts, or special integrations—decide explicitly whether to include them in checks. Avoid adding broad exclusions just to turn tests green.

### Running Checks in the Build Pipeline

Place ArchUnit rules in the test source set and run them alongside the regular test suite, such as `./gradlew test` or `mvn test`. Add this step to CI so pull requests containing dependency violations are flagged as failed before merging. In multi-project systems, place tests in each project or create an architecture-test project that reads bytecode from the modules under verification.

ArchUnit checks dependencies it detects from bytecode and import configurations. It cannot automatically prove all dynamic behavior, such as classes resolved via reflection, class names loaded from configuration files, or communication happening through external systems. For those boundaries, rely on configuration checks, integration contract tests, or other suitable verification. Build tools and JPMS also play their own part in preventing project/module-level dependencies.

## 6. Handling Detected Violations

When tests report that `presentation` depends on `infrastructure`, do not merely delete an import to make the test pass. Identify why the call appeared and move the responsibility back to the right boundary. For instance:

1. If a controller is saving orders directly, move orchestration to `PlaceOrder` in `application`.
2. If `application` needs persistence capability, define the `OrderStore` port in the appropriate module.
3. Have `JpaOrderStore` in `infrastructure` implement that port.
4. Let `bootstrap` or Spring configuration wire the interface to the adapter.
5. Re-run architecture tests and related functional tests.

For a cycle between two modules, inspect which contract is misplaced or which two parts actually belong to the same responsibility. If an exception is needed, document the reason, class/package scope, and review deadline; exceptions should be as narrow as possible. Do not exempt an entire module or disable a general rule because of a single special case.

## 7. Maintaining Architectural Policy

Automated rules are only useful if they reflect the design the team genuinely wants to preserve. When adding modules or renaming packages, update the dependency matrix, module descriptors, and ArchUnit rules together. During reviews, treat a new dependency as an architectural decision: does the consuming module truly need that contract, is the contract in a stable location, and does the new relationship create a cycle or open a path for unwanted dependencies?

Not every dependency is bad, and no single matrix fits all systems. The goal is to limit dependencies that lock responsibilities together, keep core modules independent of implementation details, and catch deviations from agreed conventions early.

## Self-Check

1. In this lesson's matrix, for what reason can `infrastructure -> application` be valid? Why is the reverse direction usually forbidden?
2. If `catalog -> pricing` and `pricing -> catalog`, what architectural problem arises? State an appropriate way to handle it.
3. Which aspects do JPMS `requires` and `exports` control? Why might a project still need ArchUnit?
4. In ArchUnit, which dependency direction does `mayOnlyBeAccessedByLayers("Presentation")` describe?
5. A call resolved through reflection may not appear as a regular dependency in bytecode. What supplementary checks should be added for that case?
