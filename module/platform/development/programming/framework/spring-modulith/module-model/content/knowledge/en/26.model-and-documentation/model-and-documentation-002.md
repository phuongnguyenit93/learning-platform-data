# Representing the Module Graph and Dependency Relationships

A modular monolith can contain many application modules within the same process, yet each module still needs clear boundaries and contracts. As the number of modules grows, reading the package tree or tracing individual imports is no longer enough to understand the whole structure. Spring Modulith provides `ApplicationModules` to build a module model from code and `Documenter` to render that model into diagrams and documentation that can be included in developer documentation.

The module graph shows which modules depend on which other modules and what kind of relationship exists. It is a static architectural view inferred from packages, Java types, and metadata. The graph is not a runtime call graph, does not show the order in which methods are called during a request, and does not prove that a business branch actually executed.

## 1. Creating the Module Model as the Data Source for the Graph

Spring Modulith typically discovers application modules from direct subpackages of the package containing the Spring Boot application class. Annotations such as `@ApplicationModule`, `@NamedInterface`, named interfaces, and `allowedDependencies` add information about boundaries and contracts between modules.

Example of a sales application:

```text
com.acme.shop
├── ShopApplication.java
├── orders
│   ├── OrderManagement.java
│   └── events
├── catalog
│   └── ProductManagement.java
├── customers
│   └── CustomerManagement.java
└── inventory
    └── InventoryManagement.java
```

Create the model using `ApplicationModules.of(...)`:

```java
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);
```

If you only want to generate documentation for a structure that passes architectural rules, you can verify immediately when creating the model:

```java
ApplicationModules modules = ApplicationModules.of(ShopApplication.class)
        .verify();
```

`ApplicationModules` is the collection of `ApplicationModule` instances recognized by Spring Modulith. This model serves as the shared input for inspecting modules, querying dependencies, and generating documentation. If a package is not detected properly, the resulting diagrams will also miss or misrepresent modules; therefore, verify the structure and metadata before using the graph as architecture documentation.

## 2. Reading Arrow Directions in the Module Graph

In a dependency graph, an arrow points from the source module to the target module that the source module depends on. For example:

```text
orders ─────> catalog
orders ─────> customers
inventory ──> orders
```

Meaning:

- `orders` references an API or type exposed by `catalog`.
- `orders` depends on a contract exposed by `customers`.
- `inventory` references a contract belonging to `orders`; if that contract is an event, the relationship may be a listener dependency.

Do not interpret arrows as method call order. For example, if `inventory` listens to the `OrderPlaced` event exposed by `orders`, the static dependency direction is `inventory -> orders`, because the listener must know the event type. The runtime event delivery direction is `orders -> inventory listener`, because `orders` publishes and `inventory` receives.

## 3. Types of Relationships Represented

Spring Modulith classifies inter-module dependencies into `DependencyType` values:

| Dependency type | Meaning on the graph |
|---|---|
| `USES_COMPONENT` | The source module uses a component of the target module; the target module must be bootstrapped for the source module to run |
| `EVENT_LISTENER` | The source module declares a listener for an event exposed by the target module; the target module does not need to be bootstrapped just to run the source module |
| `ENTITY` | The source module references an entity belonging to the target module |
| `DEFAULT` | A dependency relationship not classified into a more specific type |

A pair of modules can have multiple relationships. For instance, `inventory` may both use a component from `orders` and listen to an event published by `orders`. When reading the graph, read the relationship labels instead of collapsing everything into an undifferentiated arrow.

You can query dependency records directly from the module model:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

ApplicationModule orders = modules.getModuleByName("orders")
        .orElseThrow();

orders.getDirectDependencies(modules).stream()
        .forEach(dependency -> System.out.printf(
                "%s -> %s | %s | %s -> %s%n",
                orders.getDisplayName(),
                dependency.getTargetModule().getDisplayName(),
                dependency.getDependencyType(),
                dependency.getSourceType().getName(),
                dependency.getTargetType().getName()));
```

The source module in the example is `orders`, because we are querying `orders.getDirectDependencies(...)`. `getSourceType()` indicates the source Java type creating the relationship, `getTargetType()` indicates the referenced type, and `getTargetModule()` identifies the module containing the target type. This information helps trace an edge in the graph back to specific source code.

`getDirectDependencies()` returns only direct relationships. `getAllDependencies()` includes transitive relationships as well. When explaining an edge drawn between two modules, start with direct dependencies so you do not misattribute an intermediate module's relationship to the source module.

## 4. Generating Component Diagrams with Documenter

Spring Modulith provides `Documenter` in the `spring-modulith-docs` artifact. This artifact is typically added in test scope because generating diagrams and documentation is part of the test or build process.

Gradle:

```groovy
dependencies {
    testImplementation 'org.springframework.modulith:spring-modulith-docs'
}
```

Maven:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-docs</artifactId>
    <scope>test</scope>
</dependency>
```

If the project already imports the Spring Modulith BOM, no separate version declaration is needed for this artifact.

Create component diagrams for the whole application and individual diagrams for each module:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void writeModuleDiagrams() {
        ApplicationModules modules = ApplicationModules
                .of(ShopApplication.class)
                .verify();

        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml();
    }
}
```

`writeModulesAsPlantUml()` creates an overview diagram containing the modules and relationships between them. `writeIndividualModulesAsPlantUml()` generates additional per-module diagrams focusing on each module and the modules it depends on. Diagrams are written in PlantUML format so they can be included in Asciidoctor or rendered into images by PlantUML tools.

To generate all diagrams and module canvases in a single call, use:

```java
new Documenter(modules)
        .writeDocumentation();
```

`writeDocumentation()` generates the overview component diagram, individual module component diagrams, Application Module Canvases, and the aggregating document `all-docs.adoc`. If you previously called only individual diagram or canvas methods, you can create the aggregating file afterward with:

```java
new Documenter(modules)
        .writeAggregatingDocument();
```

The aggregating file links to the component diagrams and canvases that have been generated. If those documents do not exist yet, this call does not generate aggregated content.

## 5. Choosing C4 or UML and Adjusting Graph Scope

`Documenter.DiagramOptions` controls how the module graph is rendered. Spring Modulith supports two main styles:

| Style | When suitable |
|---|---|
| `DiagramStyle.C4` | Component diagrams in C4 notation, suited for discussing module boundaries at the architectural level |
| `DiagramStyle.UML` | Traditional UML component diagrams, suited when the team is accustomed to reading UML notation |

Choose the style explicitly so documentation output stays consistent across versions or build environments:

```java
import org.springframework.modulith.docs.Documenter.DiagramOptions;
import org.springframework.modulith.docs.Documenter.DiagramOptions.DiagramStyle;

DiagramOptions diagramOptions = DiagramOptions.defaults()
        .withStyle(DiagramStyle.C4);

new Documenter(modules)
        .writeModulesAsPlantUml(diagramOptions)
        .writeIndividualModulesAsPlantUml(diagramOptions);
```

In addition to diagram style, you can control which relationships are drawn:

```java
import org.springframework.modulith.core.DependencyDepth;
import org.springframework.modulith.core.DependencyType;

DiagramOptions diagramOptions = DiagramOptions.defaults()
        .withStyle(DiagramStyle.UML)
        .withDependencyDepth(DependencyDepth.ALL)
        .withDependencyTypes(
                DependencyType.USES_COMPONENT,
                DependencyType.EVENT_LISTENER,
                DependencyType.ENTITY);
```

Key options:

- `withDependencyTypes(...)` selects which relationship types are included in the diagram. You can omit a type if the diagram focuses on a specific architectural question.
- `withDependencyDepth(...)` adjusts the scope of related modules in individual module diagrams. `IMMEDIATE` includes only direct dependencies; `ALL` expands to transitive dependencies; `NONE` does not expand dependencies.
- `withExclusions(...)` excludes modules from the diagram based on a predicate.
- `withElementsWithoutRelationships(...)` determines whether modules with no relationships to other modules are kept in the diagram.
- `withTargetFileName(...)` sets the output file name. When generating individual diagrams for multiple modules, the file name needs a `%s` placeholder to substitute the module name.

Do not filter out dependency types just to make a diagram look cleaner if readers need to see all relationships. Clearly note the filtering scope in the document title or caption so viewers do not mistake a reduced graph for the full dependency model.

## 6. Reading the Application Module Canvas

Component diagrams show modules and the relationships between them. The Application Module Canvas adds an information table about each module. Use `writeModuleCanvases()` to generate canvases for all modules:

```java
new Documenter(modules)
        .writeModuleCanvases();
```

A canvas can include:

| Section | Information |
|---|---|
| Base package | Root package of the application module |
| Spring components | Exposed beans, grouped by stereotype such as service, repository, or component |
| Aggregate roots | Entities with repositories or marked as aggregates using jMolecules |
| Published events | Events published by the module, if recognized via corresponding jMolecules metadata |
| Events listened to | Events that the module's listeners register to handle |
| Configuration properties | Properties discovered from Spring Boot configuration metadata |

Detection of certain items depends on additional metadata:

- Events published by a module need to be annotated with jMolecules `@DomainEvent` or implement the `DomainEvent` interface to be recognized in the published events section.
- Listeners are inferred from methods using `@EventListener`, `@TransactionalEventListener`, jMolecules `@DomainEventHandler`, or beans implementing `ApplicationListener`.
- Configuration properties require the `spring-boot-configuration-processor` artifact to extract metadata.

By default, the canvas focuses on exposed components. To display internal components as well, you can use `CanvasOptions.revealInternals()`:

```java
import org.springframework.modulith.docs.Documenter.CanvasOptions;

CanvasOptions canvasOptions = CanvasOptions.defaults()
        .revealInternals();

new Documenter(modules)
        .writeModuleCanvases(canvasOptions);
```

Enable `revealInternals()` only when documentation is meant for internal analysis. For module contract documentation aimed at module consumers, keep the default canvas to avoid exposing implementation details that do not belong to the public API.

`CanvasOptions.withApiBase(...)` can set the Javadoc base URL so types in the canvas link to API documentation. `groupingBy(...)` lets you define custom bean groupings; `withoutDefaultGroupings()` creates options without registering the default Spring and jMolecules groupings.

## 7. Managing the Generated Documentation Folder

By default, `Documenter` writes documentation to the `spring-modulith-docs` folder inside the build tool's build directory:

| Build tool | Common directory |
|---|---|
| Gradle | `build/spring-modulith-docs` |
| Maven | `target/spring-modulith-docs` |

You can change the directory using `Documenter.Options`:

```java
import org.springframework.modulith.docs.Documenter;

var documenterOptions = Documenter.Options.defaults()
        .withOutputFolder("build/generated-modulith-docs");

new Documenter(modules, documenterOptions)
        .writeDocumentation()
        .writeAggregatingDocument();
```

Note: `withOutputFolder(...)` creates the directory if it does not exist and, by default, cleans the target directory contents before writing new documentation. Choose a dedicated directory for generated artifacts, and do not point it at a folder containing hand-written docs or files you want to preserve. If you want to keep existing contents in the output folder, `Documenter.Options.withoutClean()` disables the pre-write cleanup step.

Generate documentation in tests or a dedicated build task. There is no need to commit every intermediate file if the team already has a process to regenerate documentation in CI; what matters is that output can be reproducibly generated from the same module model and code version.

## 8. Using the Graph for Architecture Reviews

When reviewing a module graph, ask concrete questions instead of just counting arrows:

1. **Which module has many direct dependencies?** Check whether that module is taking on too many responsibilities or needs its contracts split.
2. **Does any module depend back on an orchestrating module?** Check if the relationship can be shifted to an event contract or an abstraction owned by the consumer.
3. **Are there many `EVENT_LISTENER` relationships?** Ensure event contracts are public and dependency direction is not confused with runtime event flow.
4. **Are there isolated modules with no relationships?** Confirm whether the module is genuinely independent or accidentally excluded from detection scope.
5. **Are there `ENTITY` relationships between modules?** Evaluate the degree of data model sharing and entity ownership.
6. **Is the overview graph too dense?** Use per-module diagrams or filter relationship types with explicit scope notes.

Example overview graph:

```text
             ┌───────────┐
             │ customers │
             └─────▲─────┘
                   │ depends on
┌────────┐   ┌─────┴─────┐       ┌───────────┐
│catalog │◄──│  orders   │       │ inventory │
└────────┘   └───────────┘       └─────┬─────┘
                                      │ listens to
                                      └────────> orders
```

The diagram above only illustrates how to read relationships; real module graphs must be generated from the application's code and metadata. When spotting an unexpected edge, query the dependency record to inspect `sourceType`, `targetType`, and `DependencyType`, then open the source code to find the root cause.

## 9. Combining Graph, Canvas, and Verification

An effective documentation workflow can combine verification and documentation generation in the same architecture test:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;
import org.springframework.modulith.docs.Documenter.CanvasOptions;
import org.springframework.modulith.docs.Documenter.DiagramOptions;
import org.springframework.modulith.docs.Documenter.DiagramOptions.DiagramStyle;

class ModuleDocumentationTests {

    @Test
    void verifiesAndDocumentsModuleStructure() {
        var modules = ApplicationModules.of(ShopApplication.class).verify();

        var diagrams = DiagramOptions.defaults()
                .withStyle(DiagramStyle.C4);

        var canvases = CanvasOptions.defaults();

        new Documenter(modules)
                .writeDocumentation(diagrams, canvases);
    }
}
```

This order is intentional: `verify()` validates the module structure first; only when verification passes does `Documenter` generate diagrams and canvases from that model. If the dependency graph contains an unintended relationship, fix the code or metadata and re-run verification and documentation generation.

Generated documentation does not replace intentional architectural narrative. Supplement it with explanations of key decisions such as why a module depends on another, the responsibilities of event listeners, named interface contracts, and accepted trade-offs. Diagrams show the structure; team documentation explains why that structure exists.

## 10. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| The module graph is a runtime call graph | The graph represents static dependency relationships inferred from code and metadata |
| Arrows always point to the event receiver | Dependency arrows point from the listener module to the module exposing the event contract; runtime events flow from publisher to listener |
| Each pair of modules has only one relationship | A pair can have multiple dependency records with different types |
| The overview diagram and individual diagrams have the same scope | Individual diagrams may include only the target module and its dependencies according to `DependencyDepth` |
| The canvas shows all internal types by default | The canvas hides internals by default; `revealInternals()` includes them |
| Generating PlantUML means PNG/SVG images are already rendered | `Documenter` generates PlantUML sources and Asciidoctor snippets; image rendering is a separate documentation tool step |
| The output folder is where hand-written docs belong | `Documenter.Options.withOutputFolder()` cleans the target folder before writing by default; use a dedicated generated folder |
| A clean-looking graph means the architecture is valid | `ApplicationModules.verify()` is needed to check rules before using the graph as documentation |

## 11. Checklist for Generating Module Graphs and Documentation

- [ ] Created `ApplicationModules` from the correct Spring Boot application class.
- [ ] Confirmed modules are discovered accurately by package and metadata.
- [ ] Ran `verify()` before generating architecture documentation.
- [ ] Added `spring-modulith-docs` in test scope.
- [ ] Explicitly selected C4 or UML for component diagrams.
- [ ] Selected dependency types and dependency depth matching the diagram's goal.
- [ ] Distinguished dependency direction from runtime event flow.
- [ ] Generated module overview, individual diagrams, and module canvases as needed.
- [ ] Decided whether `revealInternals()` is needed or only public APIs should appear in the canvas.
- [ ] Configured a dedicated output folder for generated artifacts.
- [ ] Reviewed the graph and explained unusual relationships in architecture documentation.

`ApplicationModules` provides a queryable and verifiable module model; `Documenter` turns that model into component diagrams and module canvases. By reading dependency directions properly, distinguishing relationship types, and managing outputs cleanly, teams can keep architecture documentation close to code and detect boundary drift early.

## References

- [Spring Modulith – Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Documenter API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html)
- [Documenter.DiagramOptions API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.DiagramOptions.html)
- [Documenter.CanvasOptions API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.CanvasOptions.html)
- [Documenter.Options API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.Options.html)
- [DependencyType API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html)
- [DependencyDepth API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyDepth.html)
