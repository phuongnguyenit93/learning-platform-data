# Automatically Checking Forbidden Dependencies, Cycles, and Data Type Leaks

This lesson belongs to the **Testing Strategy** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, in the **Learning to Organize Software with Layered Architecture** curriculum. A layered architecture retains its value only when source code respects the designed boundaries: presentation does not access persistence directly if rules require going through application; domain does not depend on web frameworks; packages/modules do not form cycles; and data types from one layer do not leak through another layer's contract.

Manual code reviews can catch violations, but as a codebase grows, a misplaced import or a framework type slipping into a public API is easy to overlook. **Architecture tests** turn architectural decisions into automated rules that run alongside the test suite and fail when the dependency graph changes in a forbidden direction. This lesson uses Java and ArchUnit to illustrate checking inter-layer dependencies, detecting cycles, and preventing persistence/web types from leaking into application/domain contracts.

After this lesson, you will be able to model architectural rules as tests, choose appropriate verification scopes, read violation reports, and handle intentional exceptions without turning tests into rigid dogma for every application.

## 1. Architecture can be tested as a contract

An architecture diagram usually describes what is allowed and what is forbidden. For instance, an application might have these packages:

```text
com.example.orders
├── presentation
├── application
├── domain
└── dataaccess
    ├── api
    └── jdbc
```

The team can agree on the following rules:

- `presentation` calls `application`; controllers do not call `dataaccess.jdbc` directly.
- `application` may use `domain` and chosen storage contracts; it does not depend on JDBC/JPA details or Spring MVC.
- `domain` does not depend on `presentation`, `dataaccess`, or outer-layer frameworks.
- `dataaccess.jdbc` does not call back up into presentation/application.
- Packages representing independent areas must not form circular dependencies.
- Types such as `HttpServletRequest`, `ResponseEntity`, `EntityManager`, `JpaRepository`, or persistence entities do not appear in application/domain public contracts.

This is an example policy, not a mandatory diagram for every project. An application may allow application to depend directly on DAOs in a traditional layered style, or place interfaces on the application/core side for adapters to implement. Architecture tests must reflect actual project decisions; if the architecture permits a dependency, tests must not forbid it merely because of another reference pattern.

## 2. The dependency graph and three kinds of violations

### Forbidden dependencies

A dependency exists whenever source code references another type or component. It can arise via imports, fields, parameters, return types, constructors, inheritance, annotations, or method calls. For example, `OrderController` calling `JdbcOrderDao` directly creates a dependency from presentation to a data access implementation.

A violation may not cause a compile error or immediately break the application at runtime. The issue is that code broke responsibility rules: controllers might start writing SQL, domain becomes tied to Spring, or application becomes hard to swap adapters. Architecture tests catch those dependency edges during development.

### Dependency cycles

A cycle occurs when a group of modules/packages depends directly or indirectly back on itself. For example:

```mermaid
flowchart LR
    A[orders.application] --> B[orders.domain]
    B --> C[orders.shared]
    C --> A
```

When cycles exist, ownership boundaries and change directions become unclear. A change in `application` can ripple into `shared` and bounce back to affect `application`. Cycles between packages can also make splitting modules or testing in isolation difficult.

Cycles can appear at multiple levels:

- **Class-level:** two or more classes reference each other circularly.
- **Package/slice-level:** packages treated as architectural units depend circularly via one or more classes.
- **Build-module-level:** Gradle/Maven/JPMS modules form a cyclic dependency graph or an unresolvable build configuration.

Some build systems reject module dependency cycles at configuration or build time. Architecture tests remain useful at the package/class level, where build tools do not know the logical boundaries the team wants to protect.

### Data type leaks across boundaries

Type leakage happens when one layer's contract exposes types belonging to another layer. For example:

```java
// Application contract coupled to Spring MVC and JPA
public interface OrderQuery {
    ResponseEntity<Page<OrderEntity>> findOrders(
            HttpServletRequest request);
}
```

This interface forces callers to know Spring MVC, Servlet API, Spring Data, and persistence entities. If the use case is later invoked from a CLI, message consumer, or another adapter, callers must still drag in web/JPA dependencies they do not need.

A less leaky contract can use application types:

```java
public interface OrderQuery {
    OrderPageResult findOrders(OrderSearch search);
}

public record OrderSearch(int page, int size, OrderStatus status) {}

public record OrderSummary(
        UUID id,
        String customerName,
        OrderStatus status) {}

public record OrderPageResult(
        List<OrderSummary> items,
        int page,
        int totalPages,
        long totalItems) {}
```

The HTTP adapter can translate `OrderPageResult` into JSON or `ResponseEntity`; the persistence adapter translates entities/JDBC rows into the types required by application. The contract in between needs no knowledge of which frameworks are used.

## 3. Architecture tests with ArchUnit

ArchUnit is a library for checking Java code structure by analyzing compiled bytecode. It lets you write rules close to natural language: which classes may depend on which packages, which layers may call which layers, or whether slices are cycle-free.

In a JUnit 5 project, add ArchUnit to test scope following your project's dependency management. Example Gradle Kotlin DSL:

```kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:<version>")
}
```

Replace `<version>` with the ArchUnit version selected and centrally managed by your project. Avoid hardcoding a fixed version in every module if the project already uses a version catalog or dependency constraints.

### Checking that packages do not depend on forbidden layers

The example below forbids domain from depending on presentation and data access implementations:

```java
@AnalyzeClasses(packages = "com.example.orders")
class DomainDependencyTest {

    @ArchTest
    static final ArchRule domain_must_not_depend_on_outer_layers =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAnyPackage(
                            "..presentation..",
                            "..dataaccess..",
                            "org.springframework..",
                            "jakarta.servlet..");
}
```

`@AnalyzeClasses` specifies the package imported for analysis. `noClasses()` creates a negated rule; `that()` selects the target classes; `should()` states what they must not do. When a class in domain references a class in a forbidden package, ArchUnit fails the test and lists the offending dependencies.

The rule above is intentionally strict: it forbids domain from depending on the entire data access package. If the project allows domain to use a specific abstraction, place that abstraction in an appropriate package and adjust the forbidden list. Avoid banning an entire broad namespace when it contains both valid interfaces and forbidden implementations.

### Checking access direction between layers

ArchUnit provides `layeredArchitecture()` to describe layers and access directions. The following example expresses a policy where presentation calls only application; application calls domain and data access; domain and data access do not call back into declared outer layers:

```java
@AnalyzeClasses(packages = "com.example.orders")
class LayerDependencyTest {

    @ArchTest
    static final ArchRule layers_follow_the_declared_direction =
            layeredArchitecture()
                    .consideringAllDependencies()
                    .layer("Presentation").definedBy("..presentation..")
                    .layer("Application").definedBy("..application..")
                    .layer("Domain").definedBy("..domain..")
                    .layer("DataAccess").definedBy("..dataaccess..")
                    .whereLayer("Presentation")
                        .mayOnlyAccessLayers("Application")
                    .whereLayer("Application")
                        .mayOnlyAccessLayers("Domain", "DataAccess")
                    .whereLayer("Domain")
                        .mayNotAccessAnyLayer()
                    .whereLayer("DataAccess")
                        .mayNotAccessAnyLayer();
}
```

This rule illustrates one concrete model, not the only way to layer code. If application should call `dataaccess.api` without calling `dataaccess.jdbc`, declare the API package separately or write a `noClasses()` rule targeting the implementation. If the team uses dependency inversion, ports can live in application/core while adapters depend on ports; the layer diagram and allowed directions must then reflect that inverted direction.

`consideringAllDependencies()` instructs ArchUnit to evaluate all dependencies it detects, not just method calls. Read error messages carefully and verify package patterns match actual code structure; an overly broad or overly narrow pattern can make a rule ineffective.

## 4. Detecting cycles between packages/slices

When packages represent independent architectural parts, you can group them into *slices* and require them to be cycle-free:

```java
@AnalyzeClasses(packages = "com.example")
class PackageCycleTest {

    @ArchTest
    static final ArchRule order_slices_must_be_free_of_cycles =
            slices()
                    .matching("com.example.orders.(*)..")
                    .should().beFreeOfCycles();
}
```

The pattern `com.example.orders.(*)..` groups direct subpackages of `orders` into slices. For instance, `application`, `domain`, `presentation`, and `dataaccess` become separate slices. If `application` depends on `domain`, `domain` depends on `shared`, and `shared` depends back on `application`, the test reports a cycle.

Patterns must match the actual package layout. If classes sit directly in `com.example.orders` or use deeper nesting, adjust the pattern and verify which slices are matched. Do not assume a test is effective merely because it passes: the pattern might match zero classes.

### When is a cycle a sign to fix?

Not every bidirectional dependency must be resolved by creating extra interfaces. First, inspect whether the two packages truly represent independent units of responsibility. If they always change together and belong to one concept, package boundaries may be drawn poorly. If one package only needs part of the data or behavior from the other, consider:

- Moving the shared type to a package with clear ownership.
- Defining an interface/port on the consuming side and letting the implementation depend on the contract.
- Replacing direct calls with events or callbacks when lifecycle and asynchronous communication justify it.
- Merging the two parts if they have no reason to exist as separate units.

Avoid creating a `common` or `shared` dump package just to break cycles. A shared package without clear boundaries can become a magnet for new dependencies and make problems harder to see.

## 5. Checking for framework and persistence type leaks

### Forbidding application from depending on web/persistence types

A practical check forbids the application package from referencing adapter-only types:

```java
@AnalyzeClasses(packages = "com.example.orders")
class ApplicationApiBoundaryTest {

    @ArchTest
    static final ArchRule application_must_not_depend_on_adapter_types =
            noClasses()
                    .that().resideInAPackage("..application..")
                    .should().dependOnClassesThat()
                    .resideInAnyPackage(
                            "org.springframework.web..",
                            "org.springframework.data.jpa..",
                            "jakarta.servlet..",
                            "jakarta.persistence..",
                            "..dataaccess.jdbc..",
                            "..dataaccess.jpa.entity..");
}
```

This rule checks more than parameter and return type names. Class dependencies can enter via fields, constructors, annotations, supertypes, interfaces, or calls. Therefore, it catches leaks that manual checks of a few method signatures would miss.

If the application intentionally uses Spring Data repositories directly in application, the rule above will fail. That does not automatically mean the application is broken; it means the code does not match the "application is adapter-independent" policy written in the test. The team must decide whether to keep the direct design and update the rule, or extract ports/adapters to achieve the desired independence.

### Distinguishing DTOs, domain models, and persistence entities

A common leaky boundary involves data types serving different purposes:

| Type category | Owner / Responsibility | Example | Should not leak into |
|---|---|---|---|
| HTTP DTO | API protocol and format | `CreateOrderRequest`, `OrderResponse` | Domain and application contracts |
| Domain model | Business concepts, state, and rules | `Order`, `OrderId`, `OrderStatus` | Should not depend on web/persistence frameworks |
| Persistence entity/row | Mapping to tables/columns or storage schema | `OrderEntity`, `OrderRow` | HTTP API and domain contracts when independence is needed |
| Application command/result | Use case inputs/outputs | `PlaceOrderCommand`, `PlaceOrderResult` | Should not depend on servlets, HTTP responses, or ORM |

Not every project must maintain four separate sets of classes. A small application can share domain objects and JPA entities if doing so keeps code simple and the team accepts the dependency. Architecture tests should verify the chosen boundaries, not demand mappers or DTOs just to multiply classes.

### Checking data types in API signatures

The dependency bans above usually suffice to catch leaking framework types. If a narrower check is needed, write rules targeting contract packages and forbidden packages rather than building custom reflection crawlers over generic signatures. ArchUnit analyzes bytecode and statically detectable dependencies; for reflection, class names assembled from strings, XML configs, or runtime wiring, add appropriate configuration or integration tests because those dependencies may not show up as ordinary bytecode references.

## 6. Checking dependencies across build modules

Package tests do not completely replace checking the Gradle/Maven/JPMS module graph. Two modules might have no package cycles inside one analyzed slice while build dependencies still form a cycle or pull in unwanted libraries.

Use build system mechanisms to enforce module boundaries:

- **Gradle:** declare minimal project dependencies; do not add dependencies from domain to application/boot; inspect dependency insight when unexpected framework libraries appear.
- **Maven:** keep artifact dependencies aligned with the designed direction; reactor builds detect unorderable module graphs caused by cycles.
- **JPMS:** use `requires` and `exports` to control which modules read which and which packages are public; the module graph must be valid.

For example, if `orders-domain` is a standalone module, do not add a dependency on `spring-boot-starter-web` just to borrow an annotation or HTTP type. If a library appears transitively, inspect the dependency tree and exclude or constrain transitive dependencies using the proper build mechanism. Class/package architecture tests pinpoint usage sites; build dependency reports trace what brought the library onto the classpath.

## 7. Organizing architecture tests for high signal

### Run with the test suite

Place architecture tests in a module's test source set or a dedicated architecture test module. They should run in CI alongside unit/integration tests so a newly introduced forbidden dependency is caught before merge. For large codebases, partition tests by module to keep runtimes manageable.

A good architecture test name expresses the decision:

- `domain_must_not_depend_on_web_or_persistence`
- `presentation_must_call_application_only`
- `order_slices_must_be_free_of_cycles`
- `application_contracts_must_not_expose_jpa_entities`

Test names should help reviewers understand why a dependency is forbidden, instead of generic names like `architectureTest1`.

### Avoid overly broad or outdated rules

Keep these points in mind:

- Verify package patterns against real packages; wrong patterns can let tests pass while analyzing no classes.
- Do not ban a library globally if one layer legitimately needs it. Target the specific package or module whose boundary needs protection.
- Do not exclude an entire package just because of a few generated classes; use narrow exclusions and document why.
- Avoid permanent allowlists for legacy violations with no owner or remediation plan.
- If the architecture has valid exceptions, express them in specific rules or dedicated tests so they get reviewed.
- Do not write tests solely to assert package names; verify actual dependencies that need control.

### Handling codebases with existing violations

When adding architecture tests to a legacy system, many violations may appear immediately. Do not silently make tests green by ignoring everything. Instead, scope incrementally:

1. Record a baseline and categorize violations by impact.
2. Start with high-value boundaries, such as domain not depending on web/persistence or cycle-free core modules.
3. Add rules for new packages or cleaned-up areas first.
4. Use a small allowlist with justification and an owner; avoid letting the allowlist grow over time.
5. As groups are fixed, narrow or remove allowlist entries and keep tests as regression guards.

An architecture test is valuable when it catches unintended architectural changes and produces clear messages telling the team where to fix them.

## 8. Interpreting and fixing test failures

Suppose a test reports `OrderController` depends on `JdbcOrderDao`. Do not merely delete the dependency or move the class to make the test green. Identify why the controller needed the DAO: is it orchestrating business logic, querying a read model, or simply fetching data? Then pick the right fix:

- If it is a business operation, route the call through an application use case.
- If it is a read query, create an explicit query service/port and have the controller call across the application boundary.
- If project policy permits presentation to use data access directly for certain queries, narrow the architecture rule and document the decision.

If a test reports a cycle `application -> domain -> shared -> application`, inspect whether `shared` holds types belonging to application. Move types to their true owner, define a smaller contract, or merge parts that lack independent boundaries. Never create a `common2` package to dodge warnings.

If a test reports application uses `OrderEntity` in a method signature, identify whether the entity leaks from a repository or into a response. Map the entity to a domain model or application result at the adapter. However, if the application deliberately uses entities as its primary model, document the trade-off and adjust the rule rather than keeping a meaningless failing test.

## 9. Common mistakes

1. **Checking source dependencies only through code review.** New imports slip through reviews; architecture tests make rules repeatable.
2. **Banning large packages without separating API from implementation.** This can ban valid abstractions alongside concrete adapters. Split namespaces or write narrower rules.
3. **Confusing package cycles with build-module cycles.** They are two distinct graphs and must be verified at their respective levels.
4. **Checking only explicit imports.** Types leak via fields, method signatures, annotations, generics, inheritance, or calls; use dependency analysis rather than simple import grepping.
5. **Assuming architecture tests catch all runtime dependencies.** Reflection, class names in strings, configs, and dynamic wiring may need additional checks.
6. **Adding excessive abstractions just to make tests pass.** A new interface adds value only when it establishes a meaningful boundary or contract.
7. **Ignoring entire legacy packages.** Doing so loses detection of new violations; use narrow baselines/allowlists with a reduction plan.
8. **Treating every upward/reverse dependency as wrong.** Valid relationships exist depending on the chosen architecture. Tests must reflect actual policy rather than enforcing one universal dependency direction.

## 10. Process for introducing architecture tests to a project

1. **Write down the rules first:** define which packages/modules may depend on what, and which types must not cross boundaries.
2. **Choose the right check level:** classes/packages with ArchUnit; slice cycles with `slices()`; build modules with Gradle/Maven/JPMS.
3. **Start with small, clearly named tests:** begin with high-impact rules such as domain not depending on web or presentation not calling JDBC implementations.
4. **Verify tests actually cover code:** check package patterns, imported classes, and test an intentional violation locally if needed.
5. **Run in CI:** ensure tests execute as part of the standard pipeline.
6. **Resolve violations by root cause:** move responsibilities, relocate types to their rightful owners, extract ports/adapters, or refine rules when the architecture intentionally allows it.
7. **Maintain the rules:** review exceptions, update tests when architectural boundaries evolve, and remove old baselines once no longer needed.

Automatically checking forbidden dependencies, cycles, and data type leaks turns a layered architecture into a verifiable contract. ArchUnit can guard class/package/slice relationships; build systems guard inter-module dependencies; integration tests cover wiring or runtime-only dependencies. Selecting the right verification levels and encoding actual policies helps teams catch violations early while keeping the flexibility an application needs.
