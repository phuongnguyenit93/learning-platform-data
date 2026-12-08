# Organizing Packages, Compile Modules, and Automated Checks for Forbidden Dependencies

Layered architecture provides lasting value only when source code structure helps developers see and preserve boundaries between responsibilities. If every class sits in one huge package, or any package can directly call any other package, architectural rules quickly break down as the project scales.

Three levels of organization are commonly used together:

- **Packages** group classes by concept and create namespaces. Packages make source code easy to find, yet by themselves do not prevent a class from importing a class in another package.
- **Compile modules** establish dependency boundaries at the build or language level. Gradle multi-project setups and the Java Platform Module System (JPMS) can restrict which module may depend on which module.
- **Automated architecture checks** inspect class structures or bytecode to detect wrong-way dependencies, forbidden package dependencies, or cycles between parts.

These three levels complement each other. Packages express how code is grouped; modules make boundaries enforceable by compiler/build tools; architecture checks turn design rules into conditions repeatable in CI. This lesson belongs to the curriculum on organizing software with layered architecture, focusing on organizing and protecting dependencies in Java code.

## 1. Starting from the Desired Dependency Direction

Before creating packages or modules, decide which parts are permitted to know which parts. For a layered application with presentation, application, domain, and infrastructure, a common dependency direction is:

```mermaid
flowchart TB
    Web[Presentation<br/>Controller / HTTP] --> App[Application<br/>Use case]
    App --> Domain[Domain<br/>Models and business rules]
    Infra[Infrastructure<br/>JPA / HTTP adapters] --> AppPort[Application ports]
    Infra --> Domain
    Bootstrap[Composition root<br/>Configuration and wiring] --> Web
    Bootstrap --> App
    Bootstrap --> Infra
```

The diagram depicts source-code dependencies. Application can declare ports to read/write data or call external systems; infrastructure adapters implement those ports. Adapters can depend on application for contracts and on domain to map models. Domain does not depend on application, presentation, or infrastructure. The composition root is where concrete components are known to wire the application, so it may depend on multiple modules.

A simple matrix helps align on rules before writing code:

| Calling Component | Allowed to Depend On | Forbidden Direct Dependencies |
|---|---|---|
| Presentation | Application API | Infrastructure, domain details not exposed by use cases |
| Application | Domain and abstractions/ports owned by use cases | Presentation, concrete infrastructure adapters |
| Domain | Plain Java types and abstractions genuinely belonging to the domain | Application, Presentation, Infrastructure, technical frameworks if the goal is an independent domain |
| Infrastructure | Application ports and Domain models needed for implementation/persistence | Presentation |
| Composition root | Components needed to configure and boot the application | Does not apply the same dependency-ban rules as business layers; keep this package small and focused |

This is a common convention, not the sole diagram for every system. If a repository port belongs to domain because it expresses aggregate lifecycles, infrastructure will depend on domain to implement it; if a port belongs to application because it serves a specific use case, the adapter may depend on application. What matters is that domain is not forced to depend on adapters and outer layers do not bypass use cases to manipulate data arbitrarily.

## 2. Organizing Packages So Readers See Boundaries

Within a single Java module, packages can be organized by layer:

```text
com.example.shop
├── presentation
│   ├── order
│   │   ├── OrderController.java
│   │   ├── CreateOrderRequest.java
│   │   └── OrderResponse.java
│   └── customer
├── application
│   ├── order
│   │   ├── CreateOrderUseCase.java
│   │   ├── CreateOrderService.java
│   │   └── port
│   │       └── out
│   │           ├── OrderRepository.java
│   │           └── PaymentGateway.java
├── domain
│   ├── order
│   │   ├── Order.java
│   │   ├── OrderId.java
│   │   └── OrderPolicy.java
│   └── customer
└── infrastructure
    ├── persistence
    │   └── JpaOrderRepository.java
    └── payment
        └── HttpPaymentGateway.java
```

The structure above places layer names near the package root. It is easy to scan when a project has few features or the team wants to review all controllers, application services, or adapters by category. However, as feature count grows, changing an order feature may require opening many different package branches.

Another approach is organizing by feature first, then splitting responsibilities inside each feature:

```text
com.example.shop
├── order
│   ├── presentation
│   ├── application
│   ├── domain
│   └── infrastructure
│       ├── persistence
│       └── payment
├── customer
│   ├── presentation
│   ├── application
│   ├── domain
│   └── infrastructure
└── bootstrap
```

Feature-first keeps code related to one feature close together and supports extracting modules by feature when needed. Layer-first structure is convenient when layers have distinct scales or shared conventions are applied broadly. Both can be combined: group by feature at the top level, then use subpackages to express layers.

### Avoid Generic Packages That Blur Responsibilities

Packages like `common`, `utils`, `helpers`, or `services` easily become dumping grounds for anything without an obvious home. Over time, they can accumulate business rules, HTTP converters, repositories, and unrelated utility functions. Place classes near the concept or feature owning them. Create shared packages only when a concept is genuinely used by multiple parts and has clear ownership rules.

Do not create a package per class or nest packages too deeply merely to mirror diagrams. The goal is making dependencies easy to understand and restricting access meaningfully. Java's package-private visibility can help keep certain classes internal to a package; expose only necessary APIs as public.

## 3. Packages Are Not Compile Modules

Two classes in different packages can still import each other if classes and members are declared `public` and reside in the same accessible compile module. Thus, a tidy folder layout is insufficient to guarantee dependency direction. The rule "domain must not depend on infrastructure" can be violated even when both sit in very clear separate package trees.

A **Gradle subproject** or **Maven module** creates a separate build unit with declared dependencies. If `orders-domain` does not declare a dependency on `orders-infrastructure`, domain code cannot directly use types present only in the infrastructure module on its compile classpath. This is a stronger barrier than regular packages.

Java also has **JPMS** (Java Platform Module System), described via `module-info.java`. JPMS allows declaring which modules are read via `requires` and which packages are exposed via `exports`. It adds Java module-level encapsulation. JPMS and Gradle multi-project address two different aspects: Gradle organizes builds and dependencies between projects; JPMS governs Java modules and compile/runtime accessibility. A project can use Gradle without using JPMS.

## 4. Splitting Gradle Modules Along Boundaries Needing Protection

As a codebase grows, components can be split into compile modules. For example:

```text
shop/
├── settings.gradle
├── orders/
│   ├── domain/
│   ├── application/
│   ├── web/
│   └── persistence/
└── bootstrap/
```

In `settings.gradle`:

```groovy
rootProject.name = 'shop'

include 'orders:domain'
include 'orders:application'
include 'orders:web'
include 'orders:persistence'
include 'bootstrap'
```

Dependencies are declared in the module needing types from another module:

```groovy
// orders/application/build.gradle
dependencies {
    implementation project(':orders:domain')
}
```

```groovy
// orders/web/build.gradle
dependencies {
    implementation project(':orders:application')
}
```

```groovy
// orders/persistence/build.gradle
dependencies {
    implementation project(':orders:application')
    implementation project(':orders:domain')
}
```

```groovy
// bootstrap/build.gradle
dependencies {
    implementation project(':orders:web')
    implementation project(':orders:application')
    implementation project(':orders:persistence')
}
```

Dependency diagram of the modules:

```mermaid
flowchart BT
    Domain[orders:domain]
    Application[orders:application]
    Web[orders:web]
    Persistence[orders:persistence]
    Bootstrap[bootstrap]
    Application --> Domain
    Web --> Application
    Persistence --> Application
    Persistence --> Domain
    Bootstrap --> Web
    Bootstrap --> Application
    Bootstrap --> Persistence
```

Arrows in the diagram point from the depending module to the module it uses. `orders:domain` declares no dependencies on any application modules. `orders:application` depends on domain to orchestrate use cases. `orders:web` depends on application to invoke use cases. `orders:persistence` depends on application to implement repository ports and depends on domain to convert aggregates/entities. `bootstrap` knows concrete adapters to configure dependency injection and start the application.

The example assumes the `OrderRepository` port is declared in application. If the project places repository contracts in domain, adjust dependencies accordingly: persistence depends on domain; application still depends on domain. Do not add a dependency merely for the convenience of importing a class; first check whether that class belongs in the right module and right public API.

### What Does Modularization Gain and Cost?

Compile modules catch undeclared dependencies early and make API sharing intentional. The domain module can be built and tested independently; adapters can be swapped without putting JPA libraries onto domain's compile classpath.

In exchange, modularization adds build configuration, dependency management, API boundaries, and sometimes requires integration modules for wiring. For a small application, splitting into many modules too early can complicate moving classes and running tests before delivering real benefits. You can start with packages and architecture tests, then extract modules once boundaries stabilize or require compiler/build enforcement.

## 5. Using JPMS to Restrict Accessibility

A domain module can declare its public API via `module-info.java`:

```java
module com.example.shop.orders.domain {
    exports com.example.shop.orders.domain.model;
    exports com.example.shop.orders.domain.value;
}
```

The application module can read domain and export only the package containing use cases the web module needs to invoke:

```java
module com.example.shop.orders.application {
    requires com.example.shop.orders.domain;

    exports com.example.shop.orders.application.port.in;
}
```

Packages not listed in `exports` do not become public API for other modules under standard JPMS access rules. This prevents the web or bootstrap module from depending on internal implementation classes of application.

If public use case signatures expose types from the domain module, the calling module may also need to read domain. Consider using application-owned command/result types to keep the API independent; use `requires transitive` only when genuinely wanting to expose that dependency to every module reading application.

Adapter modules declare `requires` for modules they use and for external libraries with module names matching the version in use. A library's module name can come from its module descriptor or an automatic module name in the JAR; check actual documentation and artifacts before writing `requires`. Do not guess module names from Maven artifact names.

Some frameworks, especially those using reflection to create proxies or access members, may need packages opened selectively via `opens`. Open only required packages and follow framework requirements strictly. JPMS strengthens encapsulation, yet misconfiguration can prevent Spring or persistence libraries from accessing required types. Therefore, not every Spring Boot application needs JPMS enabled from day one.

## 6. Automatically Checking Forbidden Dependencies with ArchUnit

Even with package conventions in place, a pull request can still introduce a wrong-layer import. ArchUnit allows writing architecture checks in Java and running them like ordinary tests. The tool analyzes compiled bytecode to inspect dependency relationships among classes, packages, and modules within the imported scope.

With JUnit 5, add the `archunit-junit5` test dependency to the module holding architecture tests, using a version compatible with the project's JDK and JUnit suite. Then create a test:

```java
package com.example.shop.architecture;

import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.Architectures.layeredArchitecture;

@AnalyzeClasses(packages = "com.example.shop")
class LayerDependencyTest {

    @ArchTest
    static final ArchRule layers_follow_dependency_direction =
            layeredArchitecture()
                    .consideringAllDependencies()
                    .layer("Presentation").definedBy("..presentation..")
                    .layer("Application").definedBy("..application..")
                    .layer("Domain").definedBy("..domain..")
                    .layer("Infrastructure").definedBy("..infrastructure..")
                    .layer("Bootstrap").definedBy("..bootstrap..")
                    .whereLayer("Presentation").mayOnlyBeAccessedByLayers("Bootstrap")
                    .whereLayer("Application")
                        .mayOnlyBeAccessedByLayers("Presentation", "Infrastructure", "Bootstrap")
                    .whereLayer("Domain")
                        .mayOnlyBeAccessedByLayers("Application", "Infrastructure")
                    .whereLayer("Infrastructure").mayOnlyBeAccessedByLayers("Bootstrap")
                    .whereLayer("Bootstrap").mayNotBeAccessedByAnyLayer()
                    .ensureAllClassesAreContainedInArchitecture();
}
```

The rule above expresses one specific dependency choice: bootstrap may wire presentation, application, and infrastructure; presentation calls application; application calls domain; infrastructure depends on application ports and domain to implement them. Business layers may not call back into infrastructure or bootstrap. `ensureAllClassesAreContainedInArchitecture()` requires every class in the imported scope to belong to a declared layer; if the project has other packages, add layers or intentionally narrow the scan scope.

If the project's package layout differs, adjust the `..presentation..`, `..application..`, `..domain..`, and `..infrastructure..` patterns to match actual packages. If repository ports live in domain, adjust the check model accordingly. Do not copy a rule without understanding valid system dependencies.

### Writing Rules Directly Banning Specific Dependencies

When a narrow, readable rule is needed, `noClasses()` can be used:

```java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example.shop")
class ForbiddenDependencyTest {

    @ArchTest
    static final ArchRule domain_must_not_use_spring_or_outer_layers =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "..presentation..",
                            "..application..",
                            "..infrastructure..",
                            "org.springframework..");

    @ArchTest
    static final ArchRule application_must_not_use_infrastructure =
            noClasses()
                    .that().resideInAPackage("..application..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "..presentation..",
                            "..infrastructure..");

    @ArchTest
    static final ArchRule presentation_must_not_use_infrastructure =
            noClasses()
                    .that().resideInAPackage("..presentation..")
                    .should().dependOnClassesThat().resideInAnyPackage(
                            "..infrastructure..");
}
```

The first rule stops domain from depending on outer layers and Spring. The second stops application from calling back to presentation or concrete adapters. The third stops controllers from accessing infrastructure directly. Additional forbidden packages or libraries can be added, yet bans should follow concrete architectural reasons rather than forming an arbitrary large blacklist.

### Detecting Cycles Between Features

If organizing packages by feature, one feature might accidentally call internal implementations of another feature directly, creating a cycle. ArchUnit can check that slices have no cyclic dependencies:

```java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.library.dependencies.SlicesRuleDefinition.slices;

@AnalyzeClasses(packages = "com.example.shop")
class FeatureDependencyTest {

    @ArchTest
    static final ArchRule features_should_be_free_of_cycles =
            slices()
                    .matching("com.example.shop.(*)..")
                    .should().beFreeOfCycles();
}
```

This pattern treats each immediate subpackage under `com.example.shop` as a slice, such as `order`, `customer`, or `inventory`. If the project uses a different package layout, adjust the pattern so each slice corresponds to an actual feature. A detected cycle does not always mean splitting services; first examine which concept the two features share and whether a shared contract can be placed under appropriate ownership.

## 7. Automatically Checking Module and Build Dependencies

ArchUnit checks class/package dependency relationships in bytecode. Gradle or Maven controls dependencies between build modules. Both mechanisms should be used complementarily:

- If domain must not use Spring libraries, do not declare Spring in `dependencies` of the domain module. Building domain independently catches missing-dependency imports right at compile time.
- Check transitive dependencies as well: a library may expose its dependencies onto the compile classpath via `api` configuration or an equivalent mechanism. Avoid exposing unnecessary dependencies and inspect the actual compile classpath when investigating why an unwanted type remains accessible.
- Export only needed APIs from modules; keep implementation packages internal.
- In JPMS, use `requires` in the right direction and `exports` selectively. Limit `requires transitive` when there is no reason to expose that dependency to module consumers.
- Put ArchUnit tests in CI to verify dependencies across scanned packages, even while all packages still reside in one Gradle module.
- Review Gradle/Maven dependency reports when an unwanted library appears on the domain module's compile classpath.

Build tools can guard module boundaries, yet do not understand business semantics. If all code lives in a single module, the compiler does not inherently know `presentation` is forbidden from depending on `infrastructure`; in that case, ArchUnit or a similar architecture-checking tool is necessary. Conversely, ArchUnit does not replace declaring module dependencies properly and only checks classes within the imported scope.

## 8. Bringing Architecture Checks into the Development Workflow

Architecture checks are only useful when run regularly with clear output. ArchUnit tests can live in the test source set of an appropriate module and run alongside unit/integration tests in CI. When a rule fails, the message should pinpoint which class depends on a forbidden package so the author knows whether to move responsibilities, change contracts, or deliberately adjust the rule.

A practical workflow:

1. Agree on the project's dependency diagram and valid exceptions.
2. Organize packages so package names express features and layers.
3. Split Gradle/Maven modules at boundaries needing compiler/build protection.
4. Write ArchUnit rules for dependency direction, forbidden packages, and cycles.
5. Run rules in CI with other tests; require every exception to carry an explanation and owner.
6. When architecture changes, update diagrams and tests in the same change so documentation and rules do not drift.

Avoid making rules so rigid that every valid change requires fixing tests, or adding endless exceptions just to turn tests green. When a rule is repeatedly violated, revisit package/module boundaries or how use cases are expressed. If only one adapter needs to be called directly by the composition root, restrict the exception to the bootstrap package rather than letting all of application access infrastructure.

## 9. Example Identifying a Wrong Dependency

Suppose a controller calls `JpaOrderRepository` directly to load an order and calculates the total itself. The code may run, yet creates two problems: presentation depends on storage technology and total calculation rules sit outside the business model. The fix is having the controller call `GetOrderUseCase`; the application service coordinates the repository port and domain model; the JPA adapter implements the port. ArchUnit can catch the presentation → infrastructure dependency as soon as tests run.

Similarly, if `Order` imports `org.springframework.data.jpa.repository.JpaRepository` to load data itself, domain knows persistence details. The fix is moving data loading out of the entity: the application service loads the aggregate via a repository and invokes `Order`'s behavior. A rule banning domain from depending on Spring prevents this mistake from returning.

## 10. Choosing an Appropriate Level of Protection

| Scale or Need | Appropriate Protection |
|---|---|
| Small application, single build module | Clear packages and ArchUnit rules for dependency direction |
| Multiple features, multiple teams developing together | Feature-based packages, cycle checks between slices, and clear public APIs |
| Domain needs independence from infrastructure libraries | Separate Gradle/Maven module and verify domain module dependencies |
| Need module encapsulation at Java runtime level | Consider JPMS with `module-info.java`, selective `exports` and `requires` |
| Large system, multiple integration exceptions | Clear composition root, architecture tests in CI, and exception review process |

You do not need to deploy every mechanism simultaneously. Start at boundaries currently posing risk and pick tools capable of enforcing those rules. Packages help humans locate responsibilities; modules help compiler/build tools restrict dependencies; ArchUnit catches class relationships violating conventions; CI ensures rules are checked on every change.

When packages, modules, and architecture tests all reflect one consistent dependency direction, software structure becomes easy to read and hard to break accidentally. Consequently, the team can develop each layer or feature with clear blast radius while keeping domain and application lightly constrained by infrastructure details.
