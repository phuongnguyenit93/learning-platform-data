# Detecting Cycles Between Packages, Modules, and Feature Groups

In Clean Architecture, dependencies need to point toward stable inner policies. When packages, modules, or feature groups depend on one another in a circle, those boundaries become difficult to change and test: changing one side can force the other side to change as well, while reusing or extracting modules becomes complex. Architecture testing can detect these cycles automatically during the build.

## 1. Understanding Dependency Graphs and Cycles

Treat each package or module group as a vertex in a graph. There is an edge `A → B` when code in A depends on a type or component in B. A cycle occurs when there is a path from A back to A, including paths through multiple intermediate vertices.

For example:

```mermaid
flowchart LR
    A[orders.application] --> B[customers.application]
    B --> C[notifications.application]
    C --> A
```

This is an indirect cycle among three packages. Checking only direct pairwise dependencies can miss this pattern; graph analysis tools need to find cycles longer than two edges as well.

A cycle often indicates that responsibilities are not placed in the right location. For example, `orders` calls `customers` to get customer policies, while `customers` calls `orders` to inspect orders. You may need to move shared rules into a stable abstraction, or let a use case orchestrate two ports instead of letting two domain packages call each other.

## 2. Choosing Boundaries to Check

Define package conventions before writing rules. For example, a system might have the following groups:

| Scope | Package convention | Meaning of a slice |
| --- | --- | --- |
| Packages inside the orders module | `com.acme.modules.orders.(*)..` | `api`, `application`, `domain`, `persistence` |
| Modules in the application | `com.acme.modules.(*)..` | `orders`, `customers`, `notifications` |
| Feature groups | `com.acme.features.(*)..` | `billing`, `catalog`, `identity` |

In ArchUnit patterns, `(*)` captures one package segment; `..` allows nested subpackages afterward. Therefore, patterns must match the actual package structure. If modules or features do not have dedicated namespaces, pick a different pattern or establish a clear package convention before relying on automated rules.

## 3. Checking Cycles with ArchUnit

Add ArchUnit to the test classpath (for example with Gradle):

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:1.4.1")
}
```

Create an architecture test and have ArchUnit import production classes. The example below checks three levels independently: packages inside orders, modules in the application, and feature groups.

```java
import com.tngtech.archunit.core.importer.ImportOption;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(
    packages = "com.acme",
    importOptions = ImportOption.DoNotIncludeTests.class
)
class DependencyCycleTest {
    @ArchTest
    static final ArchRule packages_inside_orders_are_acyclic =
        slices().matching("com.acme.modules.orders.(*)..")
            .should().beFreeOfCycles();

    @ArchTest
    static final ArchRule application_modules_are_acyclic =
        slices().matching("com.acme.modules.(*)..")
            .should().beFreeOfCycles();

    @ArchTest
    static final ArchRule feature_groups_are_acyclic =
        slices().matching("com.acme.features.(*)..")
            .should().beFreeOfCycles();
}
```

The first rule detects cycles among subpackages inside the `orders` module. The second rule treats each module as a slice and searches for circular dependencies between modules. The third rule does the same for feature groups. `DoNotIncludeTests` prevents test code or fixtures from creating cycles that do not exist in production.

An important condition is that the test must be able to import the bytecode of all modules you want to check. If the test only scans one module, ArchUnit cannot detect cycles passing through unimported modules. With Gradle multi-project builds, you can place tests in an architecture-test module and declare the production modules to analyze on the test runtime classpath; be careful not to let the test module itself introduce a reverse dependency on production.

## 4. Reading Results and Resolving Cycles

When a rule fails, read the reported path to identify the classes and packages forming the edges. For example:

```text
orders.application.OrderService
  -> customers.application.CustomerQuery
  -> notifications.application.NotificationPolicy
  -> orders.application.OrderLookup
```

This is a cycle among package groups, even though each class only directly references the next group. Trace the business reason behind each edge, then choose an appropriate way to break the cycle:

- Place a stable contract in an inward module so external adapters or modules depend on that contract.
- Let an application use case orchestrate multiple ports instead of letting two domains/modules depend on each other.
- Extract a genuinely shared concept into a small module with clear responsibilities; avoid creating a `common` dump-everything module.
- Use events or callbacks via ports when the relationship needs one-way communication and does not require a synchronous call back.

For example, instead of `orders.domain` calling `customers.application`, let a use case in application accept a `CustomerStatusPort`; an adapter provides the implementation that queries customers. Dependencies of domain/application point toward abstractions, while integration details live outside.

## 5. Testing That Rules Can Detect Sample Cycles

Verify that rules actually run in the build using a small architecture fixture or a dedicated test for the pattern. For example, in a test fixture module, create three packages with dependencies `alpha → beta`, `beta → gamma`, `gamma → alpha`, then run the same `beFreeOfCycles()` rule and confirm it fails. Fixtures are only for validating ArchUnit configuration; do not put intentionally violating classes into production source sets.

In a real project, keep architecture tests as a CI gate:

```bash
./gradlew test
```

When a new rule is added to a system that already has cycles, you can catalog the known violations and gradually narrow the scope by package or module. Do not disable the entire rule because of one old cycle; keep the checked scope narrow enough so new changes cannot introduce additional circular dependencies.

## 6. Review Checklist

- Package patterns are agreed upon for modules and feature groups.
- ArchUnit imports all production bytecode within the scope to be checked.
- Separate rules exist for packages, modules, and feature groups at the right level of abstraction.
- Tests exclude test fixtures and generated code that do not belong to the production architecture.
- Violation reports are used to trace the entire cycle path, including indirect edges.
- Rules run in CI and there is a plan to address existing violations.

Cycle checks turn the Dependency Rule into an enforceable constraint. When packages, modules, and feature groups maintain an acyclic dependency graph, each part can be changed and tested with a clearer blast radius.
