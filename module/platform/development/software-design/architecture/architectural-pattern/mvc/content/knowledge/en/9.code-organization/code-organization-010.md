# Verifying Structure with Dependency Diagrams and Architecture Rules

An application can be divided into `model`, `view`, and `controller` packages, yet looking only at directory names is not enough to know whether MVC responsibilities are properly separated. Controllers may still access the database directly, Models may still depend on HTTP, or packages may call one another to form a dependency web that is difficult to change.

To evaluate structure, a development team needs visibility into **who depends on whom** and which rules must remain stable. Dependency diagrams make relationships observable; architecture rules turn design intent into automatically verifiable conditions. Combining both approaches helps catch inverted links, dependency cycles, layering violations, and changes that drift the application's structure away from its design early.

In a web application following the **Model–View–Controller (MVC)** pattern, structural verification must cover Java classes, packages, modules, web frameworks, business layers, and persistence infrastructure. The goal is ensuring state and business rules, presentation, and interaction handling have clear boundaries while components communicate through intentional contracts.

## 1. Why Verify Code Structure?

A small application may start with a few Controllers, several Model classes, and templates. As features grow, developers add services, repositories, DTOs, error handlers, external integrations, and shared modules. Without structural rules, dependencies can form purely out of immediate convenience:

- A Controller calls a repository directly because that is the fastest way to fetch data.
- A domain object uses web framework annotations or APIs to read the session.
- A View traverses ORM relationships to load data during rendering.
- A shared package gradually turns into a dumping ground for unrelated utilities.
- Two packages call each other, making it impossible to change one without impacting the other.
- Different Controllers independently implement the same business policy.

These issues rarely break the application immediately. They drive up the cost of change: a small requirement forces edits across multiple packages, tests need to assemble more components, or a single rule gets implemented differently across multiple entry points.

Structural checks help answer:

1. Which components depend on a given class or package?
2. Does dependency direction match the chosen boundaries?
3. Are there dependency cycles between packages or modules?
4. Are Controller, Model, View, and infrastructure fulfilling their proper roles?
5. Are architectural rules enforced during development?

## 2. What Does a Dependency Diagram Represent?

A dependency diagram (or dependency graph) illustrates components and the usage relationships between them.

- **Node:** can be a class, package, module, or external system.
- **Edge:** shows that one component depends on another component.
- **Edge direction:** indicates which component needs to know about or use which component.

Convention in this article: arrows point from the dependent component to the used component. For example, `OrderController → OrderService` means the Controller needs `OrderService` to carry out its work.

~~~mermaid
flowchart TD
    C[OrderController] --> A[OrderApplicationService]
    A --> D[Order Domain Model]
    A --> P[OrderRepository Port]
    I[JpaOrderRepository] --> P
    I --> DB[(Database)]
    V[Order Detail View] --> VM[OrderViewData]
    C --> VM
~~~

This is an overview diagram of a structure with relatively clear boundaries. The Controller calls the application service; the application service uses the domain model and repository contract; the persistence adapter implements that contract. The View receives presentation data prepared by the web layer.

Dependency diagrams can be drawn at multiple levels:

| Level | Represented Nodes | Common Questions |
|---|---|---|
| Class | Class, interface, enum | Which class depends directly on which class? |
| Package | Groups of classes by feature or layer | Does the `web` package access the `persistence` package? |
| Module | Maven/Gradle modules or JPMS modules | Can a module compile without pulling in unnecessary modules? |
| System | Services, databases, message brokers, external APIs | Which systems does the application depend on at runtime? |

Do not merge every kind of relationship into one diagram without clarifying their meanings. A runtime method call, a source-code import, and a connection to an external service are distinct relationships.

## 3. Distinguishing Types of Dependencies

To read diagrams accurately, understand which type of dependency the diagram depicts.

### 3.1. Source-Code Dependencies

Source-code dependencies arise when one class uses another class's type in imports, fields, parameters, return types, generics, annotations, inheritance, or method calls. Example:

~~~java
public class OrderController {
    private final OrderRepository repository;

    public OrderController(OrderRepository repository) {
        this.repository = repository;
    }
}
~~~

`OrderController` depends on the `OrderRepository` type. If this is a concrete persistence repository, the Controller knows about persistence details. If it is an appropriate contract provided at the application layer, the dependency may be part of an intentional design.

### 3.2. Runtime Dependencies

Runtime dependencies arise when one component needs another component during execution. Dependency injection can supply an implementation for an interface even though the caller's source code only knows the interface.

For instance, `OrderApplicationService` depends on the `OrderRepository` interface; at runtime, the container provides `JpaOrderRepository`. Source-code diagrams and runtime diagrams can therefore differ.

### 3.3. Data and Communication Dependencies

A component can depend on JSON structure, request field names, event schemas, or stored data formats. These dependencies are not always visible through Java imports.

For example, the Controller and View both rely on the `orderStatusLabel` property name in the view model. If one side renames it while the template is not updated, the application can fail during rendering even though a class dependency diagram shows no issue.

### 3.4. Deployment and Configuration Dependencies

Component scanning, bean names, route configuration, reflection, serialization, and template references can create relationships that bytecode analysis tools do not fully detect. Consequently, automatically generated diagrams must be interpreted within the scope of the tool's input data.

### 3.5. Test Dependencies

Tests may depend on internal packages to build fixtures or inspect implementations. Distinguish production code dependencies from test-only dependencies. An architecture rule may need to restrict scanning to the main source set or define explicit exceptions for tests.

## 4. Proper Dependency Direction in an MVC Application

An MVC structure typically has the following component groups:

- **Web/Controller:** receives requests, handles binding, input validation, and chooses responses.
- **Application:** orchestrates use cases, transactions, and collaborators.
- **Domain/Model:** protects state, behaviors, and business rules.
- **Infrastructure:** implements data access, messaging, or external service integration.
- **View:** templates or components presenting provided data.

A dependency direction suitable as a starting point:

~~~mermaid
flowchart TD
    W[Web / Controller] --> A[Application]
    A --> D[Domain / Model]
    A --> P[Ports / Interfaces]
    I[Infrastructure Adapters] --> P
    I --> D
    W --> VM[View Model]
    VM --> V[View]
~~~

This diagram expresses a general principle rather than a mandatory layout for every MVC application. Depending on organization, domain may not need to know infrastructure at all; application services define ports and infrastructure adapters implement those ports. Controllers may call domain directly in very small apps, though when business logic has multiple steps or requires transactions, application services usually keep boundaries clearer.

Several principles can be translated into verifiable rules:

1. Domain does not depend on HTTP, template engines, or storage details.
2. Controllers do not directly access persistence adapters when the architecture requires going through application services.
3. Views do not call repositories or business services to load data on their own.
4. Application does not depend on Controllers or Views.
5. Infrastructure implements required ports and does not become a home for core business rules.
6. Business packages do not form dependency cycles.

## 5. Identifying Dependency Cycles

A cycle (dependency cycle) occurs when A depends on B, B depends on C, and C depends back on A. Cycles can appear between classes, packages, or modules.

Example:

~~~mermaid
flowchart LR
    A[order.controller] --> B[order.service]
    B --> C[customer.service]
    C --> A
~~~

In this example, `customer.service` needs to call back into `order.controller`. That usually indicates a misplaced responsibility or a shared contract that has not been clearly defined.

Cycles cause problems:

- Hard to determine initialization order and dependency injection configuration.
- A change in one package can force the other package to change as well.
- Difficult to extract modules into independent libraries or services.
- Unit tests need to assemble multiple coupled components.
- Responsibility boundaries blur as packages know too much about each other.

Not every cycle immediately causes a compile error. Package-level cycles still compile yet make the architecture hard to maintain. Architecture rules aim to catch them before they harden into major constraints.

### How to Resolve Cycles

When a cycle is detected:

1. Identify which relationships are genuinely necessary and which arose out of convenience.
2. Locate behaviors or contracts placed in the wrong package.
3. Move contracts to the layer that logically owns them—usually application or domain depending on content.
4. Use interfaces/ports to invert dependencies when an inner layer needs a capability provided by an outer layer.
5. Extract shared capabilities into a component with clear responsibilities if genuinely independent.
6. Write or update architecture rules so the cycle does not return.

Do not merely move classes around to make the diagram look acyclic without reviewing business meaning and contract ownership.

## 6. From Design Intent to Architecture Rules

A diagram helps humans observe, but it does not stop an improper change from entering the codebase. An architecture rule specifies what is permitted or forbidden and can be enforced during testing or the build process.

Examples:

| Design Intent | Verifiable Rule |
|---|---|
| Domain is independent of web | The `domain` package does not depend on Servlet, Spring MVC, or templates |
| Controller only orchestrates | The `controller` package does not directly depend on persistence adapters |
| View only presents | The `view`/template package does not access repositories |
| No cycles between feature groups | Package slices have no dependency cycles |
| Controllers follow naming conventions | Classes in the `controller` package end with `Controller` |
| Modules expose only defined APIs | Other modules do not import internal packages |

A good rule should be concrete, testable, and tied to a real architectural decision. Do not write rules solely because they can be checked; overly rigid rules can block valid implementations or create confusing exceptions.

## 7. Verifying Rules with ArchUnit

**ArchUnit** is a Java library that lets you write tests verifying architectural structure against compiled bytecode. It can check packages, classes, annotations, dependencies, layering, and cycles across package groups.

ArchUnit does not by itself prove an application is functionally correct or secure. It checks structural relationships that the team has expressed as rules.

### 7.1. Adding ArchUnit to a Project

For a Maven project, declare the dependency in test scope. Choose the version according to your project's dependency policy:

~~~xml
<dependency>
    <groupId>com.tngtech.archunit</groupId>
    <artifactId>archunit-junit5</artifactId>
    <version>${archunit.version}</version>
    <scope>test</scope>
</dependency>
~~~

For Gradle, the corresponding dependency can be declared in test scope:

~~~kotlin
dependencies {
    testImplementation("com.tngtech.archunit:archunit-junit5:$archunitVersion")
}
~~~

There is no need to add ArchUnit to the application's runtime just to check structure in tests.

### 7.2. Preventing Domain from Depending on Web and Infrastructure

~~~java
@AnalyzeClasses(packages = "com.example.mvc")
class DomainArchitectureTest {

    @ArchTest
    static final ArchRule domain_must_not_depend_on_web_or_infrastructure =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAnyPackage(
                            "..web..",
                            "..infrastructure..",
                            "org.springframework.web..",
                            "jakarta.servlet.."
                    );
}
~~~

This rule detects classes in the `domain` package depending on `web`, `infrastructure`, or specific framework web APIs. If the project intentionally uses a framework annotation in domain, the team must decide whether that aligns with desired boundaries; do not add exceptions merely to turn tests green without understanding the impact.

### 7.3. Checking Dependency Direction Across Layers

~~~java
@AnalyzeClasses(packages = "com.example.mvc")
class LayerArchitectureTest {

    @ArchTest
    static final ArchRule layers_follow_the_dependency_direction =
            layeredArchitecture()
                    .consideringAllDependencies()
                    .layer("Controller").definedBy("..web.controller..")
                    .layer("Application").definedBy("..application..")
                    .layer("Domain").definedBy("..domain..")
                    .layer("Infrastructure").definedBy("..infrastructure..")

                    .whereLayer("Controller")
                    .mayOnlyAccessLayers("Application")
                    .whereLayer("Application")
                    .mayOnlyAccessLayers("Domain")
                    .whereLayer("Domain")
                    .mayNotAccessAnyLayer()
                    .whereLayer("Infrastructure")
                    .mayOnlyAccessLayers("Application", "Domain");
}
~~~

This example describes a strict architecture: Controller calls application; application calls domain; infrastructure may depend on application and domain contracts to implement adapters. Actual packages must match project conventions. If the Controller needs to use DTOs in a separate package or application needs another abstraction, adjust layer definitions and rules to fit the agreed design.

Classes not belonging to any layer may need separate inspection. Do not accidentally leave an important package outside all rules just because package patterns fail to cover it.

### 7.4. Detecting Cycles Between Feature Packages

~~~java
@AnalyzeClasses(packages = "com.example.mvc")
class PackageCycleTest {

    @ArchTest
    static final ArchRule feature_packages_should_be_free_of_cycles =
            slices()
                    .matching("com.example.mvc.(*)..")
                    .should().beFreeOfCycles();
}
~~~

In this example, each top-level subpackage under `com.example.mvc` is treated as a slice. ArchUnit checks whether those slices have circular dependencies. Patterns must fit how packages are divided; if the actual structure is `com.example.order`, `com.example.customer`, the matching expression must accurately reflect feature boundaries.

### 7.5. Checking Controller Naming Conventions

~~~java
@AnalyzeClasses(packages = "com.example.mvc")
class NamingArchitectureTest {

    @ArchTest
    static final ArchRule controllers_should_have_controller_suffix =
            classes()
                    .that().resideInAPackage("..web.controller..")
                    .should().haveSimpleNameEndingWith("Controller");
}
~~~

Simple naming rules keep a codebase consistent and searchable. Only use them if the team genuinely adopts the convention; class names alone are not sufficient criteria to conclude responsibilities are properly placed.

### 7.6. Reading Test Results

When a rule fails, the report typically shows the violating class and the dependency path causing the violation. Use that information to:

- Identify the import, field type, call, or annotation creating the dependency.
- Check whether that dependency is truly necessary.
- Move the contract to the appropriate package or use a port/interface.
- Update diagrams if the design has intentionally changed.
- Add documented exceptions only when there is a clear architectural reason.

Do not ignore an entire rule because of one failing test. Nor should you delete a rule merely to pass the build without recording the architectural change decision.

## 8. Enforcing via Java and Build Tool Module Boundaries

Package rules are helpful, yet packages inside the same module can still import each other unless checked. As a system grows, module boundaries can provide stronger protection.

### 8.1. Maven or Gradle Multi-Module

An application can be split into modules such as:

~~~text
mvc-app/
├── web/
├── application/
├── domain/
└── infrastructure/
~~~

Dependencies between modules are explicitly declared in build files. If the `domain` module does not declare a dependency on `web`, domain code cannot use web classes on the normal compile classpath.

However, dependency direction must be designed appropriately. An example:

~~~mermaid
flowchart TD
    W[web module] --> A[application module]
    A --> D[domain module]
    I[infrastructure module] --> A
    I --> D
~~~

Here, application defines needed ports; infrastructure supplies implementations. Module boundaries prevent certain dependencies at compile time, while ArchUnit can check finer-grained conventions inside modules.

### 8.2. Java Platform Module System (JPMS)

JPMS allows modules to declare exported packages and required modules using `module-info.java`. Unexported packages are not public APIs to other modules under standard module access mechanisms.

JPMS is useful when a project wants to control public APIs at the module level. It does not completely replace internal architecture rules, and attention must be paid to how frameworks, reflection, and existing dependencies interact with the module system.

### 8.3. Comparing Mechanisms

| Mechanism | Verifies Best at Level | Considerations |
|---|---|---|
| Dependency diagram review | Class, package, module, system | Must be updated and reviewed alongside code changes |
| ArchUnit | Class, package, annotation, layer, cycle | Analyzes bytecode; does not cover all runtime configs or templates |
| Maven/Gradle modules | Module and compile dependencies | Requires sensible module sizing; avoid overly tiny modules |
| JPMS | Module and exported API packages | Requires module path configuration and framework compatibility |
| Integration tests | Runtime integration behavior | Does not replace static structural rules |

These mechanisms complement one another. A project can start with packages and ArchUnit, then split modules once boundaries stabilize.

## 9. Combining Auto-Generated Diagrams with Intentional Architecture Diagrams

Diagrams generated from source code are helpful because they reflect existing dependencies. However, they can contain a lot of noise such as getters, libraries, annotations, and technical data types. Intentional architecture diagrams are typically simplified to highlight boundaries the team aims to preserve.

Distinguish between:

- **As-built diagram:** the structure currently existing in the codebase or system.
- **Target diagram:** the desired structure after design or refactoring.
- **Rule set:** verifiable conditions constraining the gap between the two diagrams.

For example, the target diagram specifies `Controller → Application → Domain`, while the as-built diagram shows `Controller → JpaRepository`. That gap is a finding requiring evaluation. The team may move data access into an application service or explicitly decide why a simple use case is permitted to take another path.

Diagrams should include a title, scope, arrow convention, and corresponding date or version. If a diagram is auto-generated, note the tool and analysis scope so readers do not mistake it for the complete runtime architecture.

## 10. Structural Verification Workflow During a Change

Verification can be integrated into the development workflow as follows:

1. **Define scope:** select the module, feature, or layer to inspect.
2. **Collect dependencies:** use IDE tools, bytecode analyzers, or build reports to find key relationships.
3. **Draw the diagram:** show main packages/modules and dependency directions; omit details not serving the question under review.
4. **Compare against target:** check current structure against MVC rules and the project's architectural decisions.
5. **Find cycles and inverted dependencies:** inspect unusual edges, overly broad shared packages, and direct framework coupling.
6. **Write automated rules:** turn stable principles into ArchUnit tests or module boundaries.
7. **Refactor in batches:** shift responsibilities or contracts while keeping external behavior stable.
8. **Run checks:** run architecture tests alongside relevant feature tests.
9. **Update documentation:** revise as-built/target diagrams and document intentional exceptions.

During code reviews, there is no need to demand new diagrams for every minor change. Use diagrams when changes affect package boundaries, modules, dependency directions, or cross-layer integration.

## 11. Example MVC Structure Diagnosis

Suppose the current diagram shows:

~~~mermaid
flowchart LR
    C[OrderController] --> R[JpaOrderRepository]
    C --> V[OrderTemplate]
    V --> R
    D[Order Domain] --> H[HttpSession]
    R --> D
~~~

Three signs require investigation:

1. The Controller accesses the repository directly, possibly bypassing an application service.
2. The View accesses the repository, meaning it may be querying data during rendering.
3. Domain depends on HTTP session, tying business rules to web details.

A potential target structure is:

~~~mermaid
flowchart TD
    C[OrderController] --> A[OrderApplicationService]
    A --> D[Order Domain]
    A --> P[OrderRepository Port]
    I[JpaOrderRepository] --> P
    I --> DB[(Database)]
    C --> VM[OrderViewData]
    VM --> V[OrderTemplate]
~~~

After the change:

- The Controller calls the use case and prepares presentation data.
- The View only reads supplied data.
- Domain receives user information or business context via meaningful parameters rather than reading the session.
- The repository port is defined in the appropriate layer; the JPA adapter implements the port.

ArchUnit rules can verify that domain does not depend on web, Controller does not depend on persistence adapters, and View does not depend on repositories. If templates are not analyzed by ArchUnit, verify templates using conventions, tests, or tools suited to the View technology.

## 12. Limitations to Understand in Automated Checking

Automated structural checking is valuable, yet cannot replace design judgment.

- **Does not grasp business semantics:** ArchUnit can see that a Controller depends on a service, but cannot tell whether the service holds the right rules.
- **Does not cover every runtime relationship:** reflection, component scanning, DI configuration, serialization, and network calls may not appear completely in bytecode graphs.
- **Templates are not always in scope:** JSP, Thymeleaf, FreeMarker, or JavaScript may reference data and endpoints invisible to Java analysis.
- **Overly strict rules cause friction:** if a valid exception occurs repeatedly, boundaries or rule phrasing may need review.
- **Diagrams can go stale:** manual diagrams not updated alongside code lose value. Tie them to changes or generate them from reliable sources.
- **Does not prove runtime correctness:** an acyclic graph can still contain wrong logic, transaction bugs, or security vulnerabilities.

Therefore, combine static verification, integration tests, code reviews, and clearly scoped architecture diagrams.

## 13. MVC Structure Review Checklist

- [ ] Diagrams state scope and arrow direction conventions clearly.
- [ ] Primary packages and modules have easy-to-understand responsibilities.
- [ ] Controllers do not directly depend on persistence details unintentionally.
- [ ] Domain does not depend on HTTP, Views, or web frameworks.
- [ ] Views do not access repositories or execute business rules on their own.
- [ ] Application services orchestrate use cases through explicit contracts.
- [ ] Infrastructure implements ports defined by inner layers.
- [ ] There are no unexplained dependency cycles between packages or modules.
- [ ] Key architectural rules are automatically verified.
- [ ] Architecture tests run in CI alongside appropriate checks.
- [ ] Exceptions have clear reasons and scope, without disabling rules too broadly.
- [ ] As-built and target diagrams are updated when boundaries change.

## Conclusion

Dependency diagrams make links across classes, packages, modules, and systems visible; architecture rules turn design decisions into repeatable checks. In an MVC application, use them to confirm that Controllers coordinate through appropriate contracts, the Model holds business rules, Views focus on presentation, and infrastructure sits at integration boundaries. Detecting cycles or inverted dependencies early reduces change propagation and keeps the structure testable. ArchUnit, module boundaries, and integration tests can work together to preserve structure, while diagrams and code reviews remain necessary to evaluate the meaning of relationships.
