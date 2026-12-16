# ArchUnit and Verifying Architectural Rules from Bytecode Structure

## Learning Objectives

A Java system can compile and pass every unit test while still violating the architecture agreed upon by the team: the domain layer calls JDBC directly, controllers access repositories bypassing services, or two business modules depend cyclically on each other. This is not necessarily a syntax error or a defect caught by a business unit test. It is a **dependency boundary violation** that can make code harder to change, harder to test, and pull infrastructure decisions into places meant to hold only business rules.

**ArchUnit** is a library that turns architectural rules into **automatically executable Java tests**. The tool analyzes **compiled bytecode** to build a model of classes, packages, methods, and dependencies, then evaluates them against team-defined rules. As a result, a promise like "domain does not depend on infrastructure" becomes a condition CI verifies on every code change. However, ArchUnit **does not deduce the right architecture on its own**, nor does it prove all runtime behaviors or business correctness.

This lesson belongs to the **Java Tools** chapter of the **CODE_QUALITY_STATIC_ANALYSIS_FUNDAMENTALS** module: studying static analysis of source code and bytecode, reading warnings, assessing false positives, and integrating checks into IDEs, builds, and CI.

After this lesson, you can:

- Explain the flow **Java source → class files → ArchUnit import → ArchRule → test result**.
- Write tests verifying package dependency directions, layer boundaries, naming conventions, and cycles across package groups.
- Set up ArchUnit with **JUnit 5**, Maven, or Gradle and understand the build stage where bytecode must exist.
- Use `ClassFileImporter`, `JavaClasses`, `ArchRuleDefinition`, `@AnalyzeClasses`, `@ArchTest`, `layeredArchitecture()`, and `slices()` at a foundational level.
- Distinguish real architectural defects from warnings caused by mismatched **import scope, package patterns, or dependency models**.
- Manage architectural debt with justified rules, narrow exceptions, and `FreezingArchRule` instead of disabling checks entirely.
- Capture evidence from a failing architecture test and integrate tests into review/CI workflows.

## 1. Why Verify Architecture Like Testing Code?

Consider a Java project organized into packages:

```text
com.example.shop
├── web               # HTTP controllers / REST endpoints
├── application       # Use-case orchestration
├── domain            # Domain model and business rules
└── infrastructure    # Database, HTTP clients, file system
```

The team agrees that **domain knows nothing about infrastructure**: business objects should not import concrete repository implementations or call JDBC. Yet a developer could add:

```java
// Example violation, placed in package com.example.shop.domain
import com.example.shop.infrastructure.JpaOrderRepository;

public final class OrderPolicy {
    private final JpaOrderRepository repository;

    public OrderPolicy(JpaOrderRepository repository) {
        this.repository = repository;
    }
}
```

The snippet may be completely valid for `javac` if classes and dependencies exist. A unit test verifying only fee calculation may still pass. Yet **a dependency arrow from domain to infrastructure has appeared**.

ArchUnit can turn the architectural rule into a repeatable check:

```text
No class in com.example.shop.domain..
may depend on classes in com.example.shop.infrastructure..
```

When bytecode contains the forbidden dependency, the architecture test reports a violation. This is a **structural contract** of the codebase, not a contract on method output values.

### 1.1. Intended Dependency Graph vs. Observed Graph

```mermaid
flowchart TB
    subgraph Allowed["Expected dependency direction"]
      W["web"] --> A["application"]
      A --> D["domain"]
      I["infrastructure"] --> D
    end
    subgraph Violation["Violation to prevent"]
      D2["domain"] -->|"Not allowed"| I2["infrastructure"]
    end
```

Arrows represent **code in the source package using types/members from the target package**; they do not automatically represent runtime request flow or data flow direction.

In ports-and-adapters architecture, infrastructure can implement interfaces owned by domain or application. Thus **bytecode dependencies can point from adapters into abstractions**, even though runtime requests flow the opposite direction across the interface.

### 1.2. Architectural Rules Must Be Chosen by the Team First

ArchUnit does not know whether your project should use layered architecture, onion architecture, modular monolith, or another layout. Two mutually contradictory rules can both be expressed as Java tests; **only one matches the agreed architectural contract**.

Before writing tests, specify:

- Which components/packages hold which responsibilities?
- In which direction are dependencies allowed?
- Which dependencies are strictly forbidden?
- Are there reviewed exceptions?
- Where do generated code, test code, and migration code fall?
- Must rules apply across other source modules, dependency JARs, or only internal classes?

## 2. What Does ArchUnit See When Reading Bytecode?

Conceptual workflow:

```mermaid
flowchart LR
    S[".java"] --> J["javac / build"]
    J --> B[".class or JAR"]
    B --> C["ClassFileImporter"]
    C --> M["JavaClasses / JavaClass / dependencies"]
    M --> R["ArchRule"]
    R --> T{"Rule satisfied?"}
    T -->|"Yes"| P["Test passes"]
    T -->|"No"| F["Test fails + violation details"]
```

ArchUnit reads **compiled Java class files** and builds a queryable model. Examples of commonly useful relationships:

| Bytecode Element | Example | Rule That Can Be Enforced |
| --- | --- | --- |
| Class and package | `OrderService` resides in `..application..` | Classes reside in the right packages |
| Field/parameter/return types | Field of type `JpaOrderRepository` | Domain does not use infrastructure types |
| Inheritance/interfaces | `RepositoryAdapter implements OrderPort` | Implementations obey boundaries |
| Method/constructor calls | `new SqlClient()` or method calls | Forbidden APIs not called from this package |
| Field accesses | Class A reads a field of class B | No boundary-crossing accesses |
| Annotations retained in class files | `@Service` or corresponding annotations | Check placement conventions |
| Package/slice relationships | `order → payment → order` | No dependency cycles |

**Important boundary:** ArchUnit checks structures inferable from the bytecode it imports. An `import` line in source **does not create a dependency merely by appearing in text** if unused to emit corresponding bytecode. Conversely, code emitted by annotation processors or the compiler can introduce dependencies not plainly visible in original source.

### 2.1. ArchUnit Does Not Run the Whole Application to Find Dependencies

It does not need to start an HTTP server, connect to a database, or execute a business transaction to check static type dependencies. That makes architecture tests faster than many integration tests, yet introduces limits:

- Reflection via dynamic class names/strings may not appear as corresponding static call edges.
- Dependency injection via interfaces can maintain a **runtime relationship between abstraction and implementation** while caller bytecode only sees the interface.
- Proxies, plugins, service loaders, dynamically loaded classes, or native methods can complicate the real graph.
- A dependency present in bytecode **is not guaranteed to execute** on every runtime path.
- Passing a package rule **does not prove** code is business-correct, thread-safe, free of SQL injection, or free of NPEs.

Thus ArchUnit fits verifying **static dependencies and architectural conventions**, rather than replacing deep CFG/dataflow analysis, behavioral testing, or security testing.

## 3. Core Concepts

ArchUnit groups practical APIs into three layers:

| API Layer | Role | Examples |
| --- | --- | --- |
| **Core** | Import and model classes/dependencies from bytecode | `ClassFileImporter`, `JavaClasses`, `JavaClass` |
| **Lang** | Express check conditions as executable rules | `ArchRule`, `classes()`, `noClasses()` |
| **Library** | High-level common architectural rules | `layeredArchitecture()`, `onionArchitecture()`, `slices()` |

An `ArchRule` answers: **within the imported class set, do structural relationships satisfy this specification?** If not, evaluation reports violations traceable back to where dependencies originate.

### 3.1. `JavaClasses` and `JavaClass` Are Models, Not Business Objects

```java
JavaClasses imported = new ClassFileImporter()
        .importPackages("com.example.shop");
```

`imported` represents the classes found by the importer within the selected scope. It holds no `Order` instances created during real requests, nor does it simulate full runtime heap state.

### 3.2. `ArchRule` Is a Criterion Written in Java

```java
ArchRule rule = noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("..infrastructure..");

rule.check(imported);
```

This forms the core check: **no class in domain may depend on infrastructure**. When verification fails, the rule emits violation details; in JUnit, failure causes the test to fail.

### 3.3. Package Patterns Are Not Standard Regex

ArchUnit uses **package identifier** syntax, where `..` denotes zero or more package segments, and `(*)`/`(**)` in `slices()` create capture groups. Examples:

```text
..domain..             packages containing segment domain
com.example.shop..     package hierarchy under chosen root
com.example.shop.(*).. slices by single package segment immediately under root
```

Verify patterns against **actual packages**. Unexpected package names can place classes outside the rule. Also do not treat a pattern as standard Java regex merely because it contains dots.

## 4. Adding ArchUnit to a Java Project

Examples below use **JUnit 5**. Official ArchUnit documentation shows `archunit-junit5` version `1.5.1`; check available versions, JDK, and project dependencies before applying to a real build.

### 4.1. Maven

In `pom.xml`:

```xml
<dependency>
    <groupId>com.tngtech.archunit</groupId>
    <artifactId>archunit-junit5</artifactId>
    <version>1.5.1</version>
    <scope>test</scope>
</dependency>
```

`archunit-junit5` is a convenience artifact containing the API and corresponding JUnit TestEngine. The project also needs **JUnit Platform** execution configured so architecture tests are discovered and run. If your organization manages versions centrally via dependency management, follow that policy rather than duplicating versions across modules.

### 4.2. Gradle with Groovy DSL

In `build.gradle`:

```groovy
dependencies {
    testImplementation 'com.tngtech.archunit:archunit-junit5:1.5.1'
}

test {
    useJUnitPlatform()
}
```

If the project already configures JUnit Platform, do not duplicate it mechanically. Likewise, Kotlin DSL projects need corresponding `build.gradle.kts` syntax.

### 4.3. Where to Place Test Files?

One layout:

```text
src/
├── main/java/com/example/shop/...
└── test/java/com/example/shop/ArchitectureTest.java
```

Even when placed in `src/test/java`, rules can analyze **production classes**. What determines targets is **import scope**, not which directory the test file lives in.

### 4.4. Why Adding the Dependency Alone Is Not Enough

Adding the artifact to the classpath does not mean architecture tests run. You need:

1. Compiled class files.
2. Tests defining `ArchRule`s and specifying classes to import.
3. A test engine or method invoking `rule.check(...)` appropriately.
4. Maven/Gradle tasks actually running tests in IDE and CI.
5. Checking discovered test lists, rather than merely seeing "build succeeded".

## 5. Approach One: Using `ClassFileImporter` in Standard JUnit Tests

This makes the path from import to check explicit. Complete example:

```java
package com.example.shop;

import com.tngtech.archunit.core.domain.JavaClasses;
import com.tngtech.archunit.core.importer.ClassFileImporter;
import com.tngtech.archunit.lang.ArchRule;
import org.junit.jupiter.api.Test;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

class ArchitectureImportTest {

    @Test
    void domainMustNotDependOnInfrastructure() {
        JavaClasses imported = new ClassFileImporter()
                .importPackages("com.example.shop");

        ArchRule rule = noClasses()
                .that().resideInAPackage("..domain..")
                .should().dependOnClassesThat()
                .resideInAPackage("..infrastructure..")
                .because("Domain must remain independent of storage details");

        rule.check(imported);
    }
}
```

Step by step:

- `ClassFileImporter` selects classes from classpath/packages.
- `noClasses().that()` selects the **source class group** whose relationship we want to forbid.
- `dependOnClassesThat()` specifies the **relationship kind to forbid**.
- `resideInAPackage("..infrastructure..")` selects the **target class group**.
- `because(...)` records architectural rationale in the rule description.
- `check(imported)` evaluates and reports violations if present.

### 5.1. Prohibition Rules Differ from Requirement Rules

These two goals differ:

```text
Forbid domain -> infrastructure.
Require every domain class to have a specific dependency.
```

`noClasses()...should().dependOnClassesThat()` is a **prohibition form**. It does not mean "every domain class must use interface X". When authoring rules, clarify whether you are checking **absence of forbidden dependencies** or **presence of a required property**.

### 5.2. ArchUnit Does Not Require `@ArchTest`

You can import and call `rule.check(imported)` inside a normal `@Test`. `@ArchTest` is simply a convenient JUnit integration allowing ArchUnit to automatically import and cache class sets per test config.

## 6. Approach Two: JUnit 5 `@AnalyzeClasses` and `@ArchTest`

In projects with many rules, the annotation style is usually cleaner:

```java
package com.example.shop;

import com.tngtech.archunit.core.importer.ImportOption.DoNotIncludeTests;
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(
        packages = "com.example.shop",
        importOptions = DoNotIncludeTests.class
)
public class ArchitectureTest {

    @ArchTest
    public static final ArchRule domain_does_not_depend_on_infrastructure =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..infrastructure..")
                    .because("Architecture depends on abstractions, not adapters");
}
```

With `archunit-junit5` and JUnit Platform active, the test engine processes `@ArchTest` members. No `@Test` is needed on the field. This avoids repetition when multiple rules share one imported class set.

### 6.1. Why `@AnalyzeClasses` Matters

It defines the **input evidence** for rules:

- `packages = "com.example.shop"`: imports classes in matching packages.
- `packagesOf = SomeApplicationClass.class`: scopes by a known class's package to reduce refactoring breakage.
- `importOptions = DoNotIncludeTests.class`: excludes classes from test locations per import policy.
- `wholeClasspath = true`: can import a huge scope; avoid unless you understand cost and scope.

If the import scope omits the intended `infrastructure` or `domain` module, the rule may fail to inspect what needs protection.

### 6.2. `@ArchTest` Can Also Be Written as a Method

```java
@ArchTest
static void checkDomain(JavaClasses classes) {
    ArchRule rule = noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAPackage("..infrastructure..");

    rule.check(classes);
}
```

ArchUnit supplies the `JavaClasses` parameter from the imported set. This example must reside in a test class annotated with `@AnalyzeClasses` and matching Java imports.

### 6.3. Caching Cuts Cost Without Changing Coverage

ArchUnit JUnit support caches imported class sets. Many rules over the same packages avoid repeatedly importing bytecode unnecessarily. However, **caching does not expand scan scope**. If target packages are wrong or a module was not compiled, results still omit the target.

## 7. Checking Dependency Direction with a Concrete Violation

Suppose business code depends on a storage adapter:

```java
// src/main/java/com/example/shop/domain/OrderPolicy.java
package com.example.shop.domain;

import com.example.shop.infrastructure.SqlOrderStore;

public final class OrderPolicy {
    private final SqlOrderStore store;

    public OrderPolicy(SqlOrderStore store) {
        this.store = store;
    }
}
```

Static dependency edge:

```text
com.example.shop.domain.OrderPolicy
    -> com.example.shop.infrastructure.SqlOrderStore
```

The rule `domain_does_not_depend_on_infrastructure` flags this as a violation if classes on both ends are imported/modeled sufficiently. **No real request needs to execute `OrderPolicy`** to observe the field/constructor referencing a type from the forbidden package.

### 7.1. Fixing via Dependency Inversion

Move the abstraction into the core:

```java
// com.example.shop.domain.OrderStore
package com.example.shop.domain;

public interface OrderStore {
    void save(Order order);
}
```

Service uses the interface:

```java
// com.example.shop.application.PlaceOrder
package com.example.shop.application;

import com.example.shop.domain.Order;
import com.example.shop.domain.OrderStore;

public final class PlaceOrder {
    private final OrderStore orders;

    public PlaceOrder(OrderStore orders) {
        this.orders = orders;
    }

    public void execute(Order order) {
        orders.save(order);
    }
}
```

Adapter implements the interface:

```java
// com.example.shop.infrastructure.SqlOrderStore
package com.example.shop.infrastructure;

import com.example.shop.domain.Order;
import com.example.shop.domain.OrderStore;

public final class SqlOrderStore implements OrderStore {
    @Override
    public void save(Order order) {
        // Uses JDBC/JPA per application design.
    }
}
```

Now static type dependencies are mainly:

```text
application -> domain.OrderStore
infrastructure -> domain.OrderStore
domain -X-> infrastructure
```

The composition root or dependency injection configuration decides which adapter instance is supplied to the service at runtime. ArchUnit checks **code dependency direction**; it does not prove Spring/Jakarta DI registered the right bean, DB transactions work, or `save` is business-correct.

## 8. Layering Rules with `layeredArchitecture()`

When a project follows a traditional three-layer structure:

```text
com.example.shop.controller..
com.example.shop.service..
com.example.shop.persistence..
```

you can use the Library API:

```java
package com.example.shop;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

@AnalyzeClasses(packages = "com.example.shop")
public class LayeredArchitectureTest {

    @ArchTest
    static final ArchRule layers_are_respected =
            layeredArchitecture()
                    .consideringAllDependencies()
                    .layer("Controller").definedBy("..controller..")
                    .layer("Service").definedBy("..service..")
                    .layer("Persistence").definedBy("..persistence..")
                    .whereLayer("Controller")
                        .mayNotBeAccessedByAnyLayer()
                    .whereLayer("Service")
                        .mayOnlyBeAccessedByLayers("Controller")
                    .whereLayer("Persistence")
                        .mayOnlyBeAccessedByLayers("Service");
}
```

This model primarily governs **which layer may access which layer**:

- No layer may access Controller.
- Service may only be accessed by Controller per the example policy.
- Persistence may only be accessed by Service per the example policy.

These constraints are **one architectural choice**, not mandatory Java rules for every project. In real systems, services may be invoked by schedulers or message consumers outside Controller; in that case, update the layer model accurately instead of suppressing arbitrarily.

### 8.1. `consideringAllDependencies()` Does Not Mean "The Entire System Is Safe"

This parameter governs **how ArchUnit evaluates dependencies inside the layering rule**, not a promise that every runtime path, module, dynamically loaded bytecode, or safety property was checked.

What gets evaluated still depends on:

- Package patterns defining layers.
- Classes actually imported.
- Dependencies readable from bytecode.
- Declared rules and any exceptions.
- Run configuration and limits.

### 8.2. Avoid Combining Layered and Onion Models Thoughtlessly

In onion/clean architecture, adapters may depend on abstractions in domain/application, whereas a traditional layered model may express services depending on persistence. **The two dependency directions are not automatically compatible.**

Pick rule sets from your **actual approved architecture**, not merely because both APIs exist. If rules contradict each other, test failure does not prove developers erred—the **architectural specification** itself may be inconsistent.

## 9. Onion Architecture: Keeping the Core Independent of Adapters

ArchUnit offers `onionArchitecture()` DSL for designs where the domain/application core does not depend on concrete adapters.

Example structure:

```text
com.example.shop.domain.model..
com.example.shop.domain.service..
com.example.shop.application..
com.example.shop.adapter.rest..
com.example.shop.adapter.persistence..
```

Illustrative rule:

```java
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.Architectures.onionArchitecture;

ArchRule onion = onionArchitecture()
        .domainModels("com.example.shop.domain.model..")
        .domainServices("com.example.shop.domain.service..")
        .applicationServices("com.example.shop.application..")
        .adapter("rest", "com.example.shop.adapter.rest..")
        .adapter("persistence", "com.example.shop.adapter.persistence..");
```

This rule can be placed in a test calling `onion.check(importedClasses)`, or declared as an `@ArchTest` field as earlier.

In this layout:

- Domain models stay free of framework/infrastructure details.
- Domain services may use domain models as designed.
- Application services use the domain core without depending directly on adapters.
- Adapters connect to external environments and use inner abstractions.
- Adapters should not create cross-dependencies violating policy.

**Do not interpret "onion" as a guarantee of runtime isolation.** An adapter can still have logic bugs, leak data, or misconfigure DBs even when ArchUnit accepts all dependency directions.

## 10. Detecting Cycles Across Business Modules with `slices()`

Suppose packages are organized by business capability:

```text
com.example.shop.order..
com.example.shop.payment..
com.example.shop.inventory..
com.example.shop.customer..
```

If `order` depends on `payment`, `payment` depends on `inventory`, and `inventory` depends back on `order`, you have a cycle making changes or module extraction difficult.

Use:

```java
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

ArchRule business_modules_must_be_acyclic =
        slices().matching("com.example.shop.(*)..")
                .should().beFreeOfCycles();
```

`(*)` captures the first package segment immediately after `com.example.shop` to form slices. ArchUnit inspects relationships among those slices and reports cycles in the imported graph.

### 10.1. A Concrete Cycle

```mermaid
flowchart LR
    O["order"] --> P["payment"]
    P --> I["inventory"]
    I --> O
```

Two classes do not need to call each other directly to form a cycle. Cycles can span multiple packages or multiple classes.

### 10.2. What Is Not Proven by `beFreeOfCycles()`?

If the rule passes, we know **no cycle was detected by the rule among the evaluated slices/dependencies**. Do not assume:

- Modules have zero dependencies on one another.
- There are no runtime dependencies via event brokers, DB schemas, or protocols.
- There are no cycles through unimported classes/plugins.
- Modules can deploy independently without any other changes.

If a stricter rule is needed where **no slice depends on another slice**, ArchUnit also provides `notDependOnEachOther()`; yet that is a **stronger policy**, not a mechanical replacement for `beFreeOfCycles()`.

### 10.3. Choose Patterns Matching Real Boundaries

If `com.example.shop.shared` holds shared utilities, capturing `(*)` creates an extra `shared` slice. That may be fine or cause unexpected check noise.

Review:

- Which slices appear in imported data?
- Which packages are captured and which omitted?
- Where do generated classes or adapters reside?
- Should packages be grouped by name or custom mapping?

A wrong pattern can make tests flag irrelevant violations or miss cycles that need catching.

## 11. Checking Naming and Class Placement Conventions

Not every architectural rule is solely about dependencies. Sometimes a team wants a group of classes to live in the right package or follow conventions.

For example, classes ending in `Controller` must reside in the web package:

```java
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.classes;

ArchRule controllers_are_in_web_package =
        classes()
                .that().haveSimpleNameEndingWith("Controller")
                .should().resideInAPackage("..web..");
```

This rule checks **class name and package relationships**, without knowing whether the class actually handles HTTP. If a Spring controller is named `OrderEndpoint`, it will not be selected—**not because the tool proved it isn't a controller**, but because the name-based predicate did not match.

### 11.1. Annotations and Framework Conventions

Another option uses annotations retained in bytecode and recognized by ArchUnit:

```java
// Idea: select classes annotated @RestController
// and require them to reside in package ..web..
classes()
    .that().areAnnotatedWith(RestController.class)
    .should().resideInAPackage("..web..");
```

This assumes the project uses Spring and imports `org.springframework.web.bind.annotation.RestController`. If the annotation is absent from class files or the framework registers routes via another mechanism, the rule may miss some endpoints.

### 11.2. Rules Should Express Architectural Invariants

Before forcing every `*Service` class into `..service..`, identify real exceptions: domain services, infrastructure services, or classes using "service" in a library sense. An overly broad convention creates false positives and pushes teams into awkward naming just to pass tests.

## 12. Knowing Import Scope Matters More Than Rule Count

An accurate rule running over the **wrong class set** yields misleading results.

### 12.1. When Imports Omit Classes

```java
@AnalyzeClasses(packages = "com.example.shop.web")
public class ArchitectureTest {
    // Yet rules try to check domain and infrastructure.
}
```

If the main class set contains only `web`, a rule selecting `..domain..` gets an **empty source class set**. With modern ArchUnit defaults, a `should` check matching an empty set typically **fails** to prevent false passes. Do not disable that safeguard just to turn tests green.

### 12.2. `allowEmptyShould(true)` Needs a Concrete Reason

You can permit a rule to pass when no classes match:

```java
ArchRule optionalRule = classes()
        .that().resideInAPackage("..optional.plugin..")
        .should().haveSimpleNameEndingWith("Plugin")
        .allowEmptyShould(true);
```

This makes sense when a module is genuinely optional and absent in some build variants. For mandatory domain packages, allowing empty selection can **mask wrong patterns or broken source scope**.

### 12.3. Bytecode from External Dependencies

Some edges to the JDK or external libraries can still be modeled via import/classpath info. However, whether internals of library JARs are fully imported or only partially resolved depends on import mode and missing-dependency resolution.

Never claim a test "checked every dependency in every JAR" without evidence of **classpath, import scope, and resolution config**. Prioritize checking dependency directions across team-owned components first, then expand for specific goals.

### 12.4. Generated Code and Test Code

- Use `DoNotIncludeTests` to avoid accidentally pulling test bytecode into production rules.
- If code is generated under `target/generated-sources` or build directories, verify whether it is compiled and imported.
- Code generation can introduce bytecode dependencies not written directly in hand-authored source.
- If generated code violates a rule, consider fixing the **template/generator** or a controlled exception model, rather than deleting generated files and re-running.

## 13. Example Failing Architecture Test and How to Read It

Suppose a rule forbids domain → infrastructure, yet there is a class:

```text
com.example.shop.domain.PricePolicy
    has field of type
com.example.shop.infrastructure.JpaPriceRepository
```

A hypothetical log might summarize:

```text
Architecture Violation:
  Rule: domain must not depend on infrastructure

  Source: com.example.shop.domain.PricePolicy
  Dependency: field type -> com.example.shop.infrastructure.JpaPriceRepository

Test status: FAILED
```

**This is an illustrative log**, not verbatim output from a live ArchUnit run on this machine. When investigating real failures, inspect the violation details emitted by your running tool version.

### 13.1. Five Questions to Verify

1. **Does the rule match policy?** Must domain truly stay independent of adapters?
2. **Which packages do source/target classes belong to?** Do they match patterns as expected?
3. **What kind of dependency is it?** Field type, constructor call, method call, inheritance, or annotation?
4. **Why is the dependency in bytecode?** Hand-written code, Lombok/generator, or build transformation?
5. **Where to fix to preserve the contract?** Move an abstraction into domain/application, change module boundaries, or refine the rule if the initial model lacked accuracy?

Do not slap `@ArchIgnore` on a failure right away. A failing architecture test signals that a code change may have broken a long-term design decision.

### 13.2. Appropriate Conclusion

**Measured conclusion:**

> "At the inspected source revision, rule `domain_does_not_depend_on_infrastructure` failed because bytecode of `PricePolicy` contains a type dependency on `JpaPriceRepository` within the import scope. Invert the dependency or approve an exception."

**Do not conclude:**

> "The application definitely loses data or has SQL injection."

A wrong architectural dependency creates maintainability, testability, or long-term safety risks, yet does not by itself prove a specific exploit.

## 14. From Architectural Violation to Verifiable Fix

Practical workflow:

1. Capture the **rule, source revision, class dependency, and classpath**.
2. Confirm the architectural constraint against docs/design team.
3. Identify the proper boundary: interface, DTO, domain port, event contract, or adapter.
4. Refactor to remove the direct dependency rather than hiding it with annotations.
5. Run unit/integration tests for affected business behavior.
6. Re-run ArchUnit on the same scope and rule version.
7. Verify the violating dependency **genuinely vanished** from source/bytecode rather than merely being excluded.
8. Record the fix commit and decision in the PR.

### 14.1. Passing ArchUnit Does Not Confirm Dependency Injection Works

Suppose after refactoring, `PlaceOrder` accepts `OrderStore`. ArchUnit may pass because domain → infrastructure is gone. Yet if the composition root forgets to register `SqlOrderStore`, the application can fail at startup. Separate framework configuration or integration tests are needed.

In other words: **architecture tests verify structural boundaries; integration tests verify runtime wiring**. Both complement each other.

## 15. Controlling Legacy Debt with `FreezingArchRule`

When introducing ArchUnit to a large application, hundreds of pre-existing wrong dependencies may already exist. Disabling the rule repo-wide forfeits the chance to stop new code from adding more debt. ArchUnit provides `FreezingArchRule` to **record existing violations** and **detect new violations**.

Example:

```java
import com.tngtech.archunit.lang.ArchRule;
import com.tngtech.archunit.library.freeze.FreezingArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

ArchRule original = noClasses()
        .that().resideInAPackage("..domain..")
        .should().dependOnClassesThat()
        .resideInAPackage("..infrastructure..");

ArchRule frozen = FreezingArchRule.freeze(original);
```

Creating a baseline is an **architectural debt governance decision**, not proof that old violations are safe.

### 15.1. How It Works Conceptually

```text
First run (approved):
  12 existing violations -> recorded in baseline

After a change:
  12 old violations + 1 new violation -> reports 1 new

After fixing one old violation:
  11 old violations -> baseline updated per store policy
```

Read the exact matching and storage mechanism of your ArchUnit version, especially when classes/lines shift. Numbers in the example are purely illustrative.

### 15.2. Store Configuration and CI

Example `archunit.properties`:

```properties
# Allow creating the store only during controlled baseline initialization.
freeze.store.default.allowStoreCreation=false

# Store path when using the default implementation.
freeze.store.default.path=architecture/violations
```

Per documentation, store creation can be temporarily enabled during deliberate initialization:

```text
-Darchunit.freeze.store.default.allowStoreCreation=true
```

Do not enable automatic baseline creation on every CI run: if the store is missing and the system recreates it from all current violations, the gate loses enforcement. Keep the store in version control, review diffs, and update only upon approval.

### 15.3. Avoid Unconscious "Refreezing"

A broad refreeze mode can treat all current violations as a new baseline. While convenient during deliberate policy shifts, it easily hides newly added wrong dependencies. Require reviewers to inspect **exactly which violations entered the baseline** and why.

### 15.4. `FreezingArchRule` Differs from Suppression

| Mechanism | Meaning | Risk |
| --- | --- | --- |
| Fix dependency | Removes real violation | Can affect behavior; needs regression tests |
| Narrow suppression | Does not report one specific case | May hide new violations in the same spot |
| Freeze baseline | Accepts existing violation set, blocks new ones | Baseline can grow if updated carelessly |
| Disable rule | Stops checking that dependency kind | Loses detection across the entire scope |
| Exclude package | Drops scope from imports/rules | Can cause false passes or blind spots |

A well-governed architecture schedules **remediation of old debt**, rather than keeping baselines frozen indefinitely.

## 16. `@ArchIgnore` and Rule Exceptions

ArchUnit JUnit support provides `@ArchIgnore` to skip a marked rule or test. With JUnit 5, note that JUnit's `@Disabled` does not replace ArchUnit's `@ArchIgnore` mechanism for `@ArchTest` elements as ArchUnit is designed.

```java
import com.tngtech.archunit.junit.ArchIgnore;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

@ArchIgnore
@ArchTest
static final ArchRule temporarily_disabled_rule = /* existing rule */;
```

This **illustrates annotation placement**; `/* existing rule */` must be replaced with an actual `ArchRule` if copied into code.

An ignored rule **has not been proven satisfied**. Leave a reason, ticket, owner, and review date; avoid leaving ignores indefinitely without governance.

### 16.1. Dependency-Specific Exceptions

With supporting DSLs, you can exclude one reviewed relationship rather than turning off the entire layering rule. For example, `ignoreDependency(...)` on layered architecture can restrict an exception to specific classes.

Decision template:

```text
Rule:
  Do not let domain access infrastructure.

Exception:
  LegacyBridge -> OldAdapter.

Reason:
  Cannot invert dependency during current migration step.

Owner:
  Team responsible for the module.

Review trigger:
  Upon migration completion or agreed milestone.
```

Exception validity must be evaluated against real code and rules. An exception wide enough to cover every class in `..domain..` is very different from ignoring **one specific dependency**.

### 16.2. Ignore Pattern Files Can Hide More Than Intended

ArchUnit also supports `archunit_ignore_patterns.txt` on the classpath to ignore violations by regex. This is handy for legacy code yet easily filters out too many findings if regexes are overly broad.

If used:

- Read patterns carefully and test against known violations.
- Keep the file under version control.
- Record justification and approver.
- Re-check whenever message formats or packages change.
- Never use this instead of fixing a serious new defect.

## 17. When a Rule Fails: Code Defect or Rule Defect?

An architecture test can fail because **code violates real policy**, or because policy was inaccurately specified.

| Situation | Possible Cause | Verification Direction |
| --- | --- | --- |
| Domain uses repository implementation | Real forbidden dependency | Invert through abstraction |
| Controller calls persistence class | Layering policy violation | Check whether service is needed or justified exception |
| Generated class flagged | Generator emits unexpected dependency | Inspect bytecode, templates, and scope |
| New package assigned to wrong layer | Pattern too broad/narrow | List actually matched packages |
| Test fails with no matching classes | Wrong package or uncompiled module | Check imports, test discovery, and empty-should |
| External libraries cause many violations | Dependency scope too wide | Inspect model and restrict as intended |
| Spring configuration placed in wrong layer | Composition root wires many components | Design rules/exceptions for config roles |
| Cycle reported across modules | Real dependency or wrong slice grouping | Inspect individual edges and package capture |
| Rule suddenly passes after refactor | Violation fixed or scope lost | Compare classpath/config and bytecode |

### 17.1. False Positives in the Architectural Sense

A finding can be **accurate on bytecode yet misaligned with the team's true policy**. For instance, "every class under `..service..` may only be called from controllers" accidentally blocks a batch job from using a service. This is not strictly an analysis bug in ArchUnit; it is an **overly narrow rule** or an architectural model omitting batch consumers.

When concluding false positive, document:

- What did the rule misstate?
- What is the actually accepted architecture?
- Which packages/classes should be permitted?
- Will the revised rule still catch violations that must be prevented?

### 17.2. False Negatives from Missing Models

A rule passes while unwanted runtime coupling remains if modules connect via reflection, class names in config, message brokers, database schemas, or service discovery. That is an **observability limit of bytecode/specifications**, not automatically a DSL bug.

Check runtime configurations and integration tests when architectural goals also cover **dynamic relationships**.

## 18. Integrating into Maven, Gradle, and CI

ArchUnit is designed to be used as **architecture tests**, fitting cleanly into existing Java test pipelines.

### 18.1. Maven

In a project with JUnit Platform and valid ArchUnit tests configured:

```bash
mvn -B test
```

To test the entire configured lifecycle:

```bash
mvn -B clean verify
```

`mvn verify` **does not automatically create ArchUnit rules**. It only runs plugins/goals configured in the project. Confirm architecture tests are discovered and actually executed by Surefire/JUnit Platform.

### 18.2. Gradle

With Gradle configured to run tests via JUnit Platform:

```bash
./gradlew test
```

On Windows, use `gradlew.bat test`. Illustrative commands **were not executed in this lesson**; when applying, inspect logs and test reports in your environment.

### 18.3. Which CI Stage Should Run These Tests?

A common ordering:

```text
Checkout exact revision
  -> Compile source and required generated source
  -> Run unit tests + ArchUnit tests
  -> Run supplementary analyzers (nullness, bytecode bug patterns, taint...)
  -> Aggregate results and quality gate
  -> Review / merge
```

ArchUnit needs suitable bytecode to import. If a pipeline skips tests or targets the wrong module, the job can still turn green with **no proof rules were checked**.

### 18.4. Minimum Criteria for CI Reports

```text
Source revision: <commit SHA>
JDK: <observed JDK>
ArchUnit: <actual artifact version>
Test class: ArchitectureTest
Rule: domain_does_not_depend_on_infrastructure
Imported packages/classes: <observed scope>
Result: PASSED / FAILED / INCOMPLETE
Build command: <actual command>
Evidence: <test report / violation details>
```

Never write "0 architecture violations" if the test was not discovered, imported classes were empty, or the build skipped tests.

### 18.5. Quality Gates and Legacy Debt

For new projects, you can require **all mandatory ArchUnit rules to pass**. For older projects, `FreezingArchRule` helps block **new violations** while handling old cases on a plan. Yet a baseline does not turn old debt into clean code.

A rule's architectural severity differs from a confirmed security finding; merge-blocking decisions should rely on team policy and real impact, not a single count.

## 19. Which Java Analysis Tools Does ArchUnit Complement?

| Tool Group | Main Question | Examples | Can ArchUnit Replace It? |
| --- | --- | --- | --- |
| **Compiler** | Is code valid per Java language/types? | `javac` | No |
| **Unit tests** | Is behavior on test cases correct? | JUnit 5 | No; ArchUnit runs inside the test framework |
| **Bug-pattern analyzers** | Are there patterns prone to NPE, leaks, API errors? | SpotBugs, PMD, Error Prone | Not completely; different focus |
| **Nullness/type checkers** | Can nullable values be dereferenced? | Checker Framework, NullAway | No |
| **Security/taint analyzers** | Does untrusted data reach dangerous sinks? | SAST/taint tools | No |
| **Architecture checkers** | Do classes/packages obey design boundaries? | ArchUnit | This is its main scope |
| **Integration tests** | Are frameworks, DBs, message buses wired properly? | JUnit + Testcontainers/framework tests | No |

A PR can **pass ArchUnit yet fail an NPE analyzer** or vice versa. That is not contradictory: the two tools ask about **different properties**.

### 19.1. Assurance Level of a "Pass" Result

If architecture tests pass, a sound conclusion is:

> "Across the imported class set and dependencies observed in bytecode at this revision, no relationships violating the executed `ArchRule`s were found."

Do not say:

> "Overall system architecture, business correctness, and security are proven."

How strong or weak the claim is depends on **rule specifications**, **import scope**, **dependency graph accuracy**, and **completion status**.

## 20. Workflow for Designing Maintainable Rules

A long-lived architectural rule needs to be as clear as an API contract. Practical workflow:

1. **Pick key architectural decisions:** domain independent of adapters, forbid cycles, only web uses controllers.
2. **Write the statement in plain language:** who may depend on whom, and what exceptions exist.
3. **Draw a package diagram:** verify actual arrow directions.
4. **Pick the DSL layer:** `noClasses` for forbidden dependencies, `layeredArchitecture` for layers, `slices` for cycles.
5. **Define import scope:** root packages, modules, generated/test sources, and relevant JARs.
6. **Create an intentional violation in a fixture:** rule must fail.
7. **Create a valid case:** rule must pass.
8. **Check behavior when packages rename:** avoid silently sliding into an empty set.
9. **Run on fixed source revisions:** store outputs and tool info.
10. **Assess old debt:** fix, freeze, or narrow owned exceptions.
11. **Bring into CI:** ensure tests are discovered, compilation is complete, and gates fail when needed.
12. **Review periodically:** update rules when architecture intentionally changes, not merely to silence warnings.

### 20.1. Why Is a Violating Fixture Needed?

If a complex rule always passes, it may be because:

- No classes belong to the checked group.
- Dependency targets were not resolved as expected.
- Patterns do not match packages.
- Exceptions/suppressions are too broad.
- The test engine did not run.
- The architectural policy was written too weakly.

An **intentionally violating** test fixture shows the rule can at least catch the target violation pattern. This is configuration verification, not proof the rule covers the whole system.

## 21. Practice Exercises

### Exercise 1 — Identify the Forbidden Dependency

A project has `domain.Order` referencing a field of type `infrastructure.JpaOrderRepository`. Policy states domain does not depend on infrastructure.

**Task:** What is the violation, and which relationship should the ArchUnit test check?

**Suggested answer:** Bytecode of a class in `..domain..` has a dependency on a type in `..infrastructure..`. Use `noClasses().that().resideInAPackage("..domain..").should().dependOnClassesThat().resideInAPackage("..infrastructure..")`. That the code compiles does not make the architectural violation acceptable.

### Exercise 2 — Invert Dependencies

`OrderService` directly uses `SqlOrderStore` in domain.

**Task:** Redesign package relationships so domain does not depend on adapters.

**Suggested answer:** Put interface `OrderStore` in domain/application, have the service depend only on the interface, have the infrastructure adapter implement it, and let the composition root wire them. The adapter's static dependency points inward to the abstraction; separate runtime/DI tests are needed.

### Exercise 3 — Why Is an `import` Alone Not Proof?

A source file has `import com.example.shop.infrastructure.SqlClient;` yet does not use that type in code.

**Task:** Will ArchUnit definitely report domain → infrastructure?

**Suggested answer:** No. `import` is only source syntax and may emit no corresponding bytecode dependency if unused. ArchUnit primarily reads compiled class files rather than grepping `import` lines.

### Exercise 4 — Test Finds No Classes

`@AnalyzeClasses(packages = "com.example.shop.web")`, yet a rule selects `..domain..`. The real domain resides in another package.

**Task:** What should you conclude if the test fails due to empty should?

**Suggested answer:** Import scope is wrong or insufficient. By default, rules can fail when no classes match; fix the import scope instead of calling `allowEmptyShould(true)` just to turn tests green.

### Exercise 5 — Difference Between Layered and Onion

A layered rule lets Service depend on Persistence; an onion rule requires Application not to depend on persistence adapters.

**Task:** Should both be enabled with the same package mapping?

**Suggested answer:** No, if their dependency specs conflict. First choose the accepted architectural model and write rules matching the right dependency direction, instead of treating every failure as a code bug.

### Exercise 6 — Cycle Check

Dependencies exist: `order → payment`, `payment → inventory`, `inventory → order`.

**Task:** Which rule type should you use, and what is proven if it passes?

**Suggested answer:** `slices().matching("com.example.shop.(*)..").should().beFreeOfCycles()` if package layout matches. Passing only rules out modeled cycles among slices within import scope; it says nothing about runtime dependencies over a message bus.

### Exercise 7 — Test Passes After Package Rename

After refactoring `domain` to `core`, the rule still targets `..domain..` and reports no errors.

**Task:** Is the conclusion trustworthy?

**Suggested answer:** Check whether the rule still matches any classes. Under default fail-on-empty policy, it should fail; if empty-pass or other config is enabled, a false green can occur. Update the package pattern and verify with a violating case.

### Exercise 8 — `FreezingArchRule`

A project has 20 old architectural violations. The team uses a freeze baseline.

**Task:** If a 21st violation appears, what should the test do? Do the 20 old violations become valid?

**Suggested answer:** With a stable baseline, the frozen rule should report the new violation. Old violations are merely recorded as known debt, not proven right or safe. Govern the store and avoid uncontrolled refreezing.

### Exercise 9 — Runtime Code Using Reflection

Module `domain` reads an adapter implementation class name from config and calls `Class.forName(name)`.

**Task:** Does passing ArchUnit prove domain cannot access the adapter at runtime?

**Suggested answer:** No. Reflection calls with dynamic class names may create no static dependency edge to a concrete adapter. Add policy/config validation, code review, and appropriate runtime tests.

### Exercise 10 — Overly Broad Naming Rule

A team forces every class ending in `Service` into `..application..`, yet there is a valid `DomainPricingService` in `..domain..`.

**Task:** Should you rename the code or fix the rule?

**Suggested answer:** First clarify architectural vocabulary. If domain services are valid roles, the current naming rule is too broad; refine predicates or define clearer conventions. Do not rename classes meaninglessly just to pass tests.

### Exercise 11 — Green CI Without Running Architecture Tests

Maven `verify` succeeds, yet logs show no `ArchitectureTest` class discovered.

**Task:** Can we conclude layer boundaries were verified?

**Suggested answer:** No. A green build does not prove `@ArchTest` ran. Check test engine, Surefire/JUnit Platform, test names, source sets, compilation, and reports.

### Exercise 12 — Distinguishing ArchUnit from Taint Analysis

ArchUnit passes all domain/service/persistence rules, yet a controller still concatenates request data straight into SQL.

**Task:** Is there a contradiction?

**Suggested answer:** No. ArchUnit checks declared dependency/architecture rules; it does not analyze SQL injection by default. Use `PreparedStatement`, check source-to-sink with SAST tools, or run dedicated security tests/reviews.

## 22. Checklist Before Merging Architecture Rules or Refactors

- [ ] A **verbal architectural rule** is agreed upon by the team.
- [ ] Dependency arrows in diagrams reflect **static type relationships**, not confused with request flow.
- [ ] Package patterns match actual packages.
- [ ] `@AnalyzeClasses` or importer covers target modules/source sets.
- [ ] Tests do not accidentally pass due to empty class sets.
- [ ] Clear whether the rule checks **forbidden dependencies**, **placement conventions**, **layer direction**, or **cycles**.
- [ ] A violating fixture causes the test to fail and a valid one passes.
- [ ] Bytecode/generated classes are accounted for if they affect architecture.
- [ ] Dynamic dependencies via reflection, DI, plugins, and config are assessed where relevant.
- [ ] Conflicting layered/onion models are not applied simultaneously.
- [ ] Exceptions or freeze baselines have rationale, owner, bounds, and review schedule.
- [ ] CI genuinely discovers and executes ArchUnit tests.
- [ ] Source revision, JDK, ArchUnit version, rule IDs/names, and violation details are recorded.
- [ ] Refactored code still passes business unit/integration tests.
- [ ] Conclusions state only **imported structures and executed rules**, not extrapolated into whole-system/security guarantees.

## 23. Summary

1. **ArchUnit turns Java architectural decisions into automated tests** by importing bytecode and evaluating class/package relationships against `ArchRule`s.
2. `ClassFileImporter` and `JavaClasses` build the model; `ArchRuleDefinition` expresses conditions; JUnit 5 `@AnalyzeClasses`/`@ArchTest` runs and reuses imported sets.
3. `noClasses()...dependOnClassesThat()` helps prevent domain from depending on infrastructure. `layeredArchitecture()` checks layer dependency directions; `onionArchitecture()` expresses adapter-independent cores; `slices()` detects cycles.
4. **Package patterns and import scope are part of the conclusion.** A sound rule selecting the wrong classes misses violations; never enable empty-should carelessly.
5. **Bytecode models static structure, not the entire runtime wiring graph.** Reflection, dependency injection, plugins, and message brokers may require extra evidence.
6. **Passing architecture tests does not prove business correctness, NPE safety, or absence of SQL injection.** ArchUnit complements rather than replaces unit/integration tests and other SAST tools.
7. For legacy code, `FreezingArchRule` helps prevent new debt without erasing old violations. Exceptions must have rationale and narrow scope.
8. In IDEs, Maven/Gradle, and CI, confirm **tests were discovered and executed on the right bytecode revision**, rather than relying on a green build alone.
9. A good result can be audited: **which rule, which classes, which dependencies, which revision, under what scope and assumptions?**

Official documentation for syntax matching your version in use: [ArchUnit User Guide](https://www.archunit.org/userguide/html/000_Index.html) and [ArchUnit on GitHub](https://github.com/TNG/ArchUnit).

**Practical conclusion:** Do not merely ask "Did ArchUnit pass?". Ask **"Which architectural rules were checked on which class files, and are any dynamic dependencies or modules outside that evidence?"**. That is how architectural conventions move from code-review reminders into maintainable, verifiable engineering contracts enforced consistently in CI.
