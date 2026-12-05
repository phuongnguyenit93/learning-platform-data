# ApplicationModules as the Source for Module Documentation

In a modular monolith, package structure, module boundaries, public APIs, and dependencies are often described in multiple places: source code, architecture diagrams, wikis, and onboarding docs. If these documents are updated manually, they easily drift out of sync with the code after a few package renames or added modules.

Spring Modulith provides `ApplicationModules` to build a module model from the application. That model can be used as the source for `Documenter`, a tool that generates component diagrams and the Application Module Canvas. As a result, architecture documentation is produced from the same structure that Spring Modulith uses to verify dependencies.

This lesson walks through building a model with `ApplicationModules`, generating documentation with `Documenter`, customizing diagrams and canvases, integrating documentation generation into tests/builds, and keeping outputs synchronized with source code.

## Objectives

After this lesson, you will be able to:

- Explain why `ApplicationModules` is a suitable model source for generating architecture documentation.
- Build a module model from an application class using `ApplicationModules.of(…)`.
- Use `Documenter` to generate an overview diagram, individual module diagrams, and Module Canvases.
- Select C4 or UML diagram styles using `DiagramOptions`.
- Customize canvas content and the visibility of internal implementations using `CanvasOptions`.
- Generate the aggregating document `all-docs.adoc` to link the outputs together.
- Place documentation generation in tests or builds and inspect architectural changes through version control.
- Distinguish generated architecture documentation from application module runtime metadata.

## Why Use `ApplicationModules` as the Source?

`ApplicationModules` analyzes the application structure according to Spring Modulith rules. The model contains the discovered application modules, base packages, public APIs, named interfaces, and dependency relationships recognized by the tool.

The model is created from the application class:

```java
ApplicationModules modules = ApplicationModules.of(Application.class);
```

`Application.class` is the Spring Boot application class or corresponding root class that Spring Modulith uses to determine the scanning scope. The result depends on the package structure, module metadata, detection strategy, and classpath of the current build.

When passing the same `ApplicationModules` instance to `Documenter`, documentation is generated based on that model. Therefore, if a package is moved, a named interface changes, or a dependency is added, the documentation can reflect the change after the next generation run.

```mermaid
flowchart TD
    Source[Source code and package metadata]
    Config[Module detection and configuration]
    Model[ApplicationModules]
    Verify[Architecture verification]
    Docs[Documenter]
    Diagrams[Component diagrams]
    Canvas[Module canvases]
    Index[all-docs.adoc]
    Source --> Model
    Config --> Model
    Model --> Verify
    Model --> Docs
    Docs --> Diagrams
    Docs --> Canvas
    Diagrams --> Index
    Canvas --> Index
```

The key point is that diagrams and canvases describe the model discovered by Spring Modulith. They do not prove by themselves that every business decision is right. The team still needs to review boundaries, data ownership, and the meaning of dependencies.

## Preparing the Dependency for `Documenter`

`Documenter` resides in the `spring-modulith-docs` artifact. Because documentation generation typically runs during the build or tests, the dependency is usually declared in test scope.

Gradle example:

```groovy
dependencies {
    testImplementation("org.springframework.modulith:spring-modulith-docs")
}
```

Maven example:

```xml
<dependency>
    <groupId>org.springframework.modulith</groupId>
    <artifactId>spring-modulith-docs</artifactId>
    <scope>test</scope>
</dependency>
```

Use the dependency management or BOM matching the project's Spring Modulith version to keep artifact versions aligned. If tests already use `ApplicationModules` from `spring-modulith-core`, you only need to add the docs artifact for the documentation generation API.

## Generating All Documentation with `writeDocumentation()`

The shortest approach is to create `ApplicationModules` and pass it to `Documenter`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    ApplicationModules modules = ApplicationModules.of(Application.class);

    @Test
    void writesModuleDocumentation() {
        modules.verify();

        new Documenter(modules).writeDocumentation();
    }
}
```

`writeDocumentation()` produces the main outputs:

1. An overview component diagram containing all modules and the dependencies between them.
2. Individual component diagrams for each module, showing that module alongside its related modules by dependency direction.
3. An Application Module Canvas for each module.

This method also generates `all-docs.adoc`, an aggregating Asciidoc file that links the generated diagrams and canvases.

Calling `modules.verify()` before generating documentation ensures the test fails if the model has architectural violations. `Documenter` is a tool for generating documentation from the model; successful diagram generation should not be treated as a substitute for verification.

If only specific output types are needed, you can call the individual methods:

```java
Documenter documenter = new Documenter(modules);

documenter
    .writeModulesAsPlantUml()
    .writeIndividualModulesAsPlantUml()
    .writeModuleCanvases();
```

These methods return the `Documenter` instance itself, so calls can be chained. This approach works well when the team wants explicit control over which documentation types are generated.

## Overview Component Diagram and Individual Module Diagrams

`writeModulesAsPlantUml()` creates a component diagram for all application modules. The overview diagram helps readers see the overall structure and dependency directions.

```java
new Documenter(modules)
    .writeModulesAsPlantUml();
```

`writeIndividualModulesAsPlantUml()` creates a separate diagram for each module. These diagrams are useful when documenting a single module together with the modules it directly relates to, helping team members focus on one part of the system.

```java
new Documenter(modules)
    .writeIndividualModulesAsPlantUml();
```

Spring Modulith supports both C4 component diagrams and UML component diagrams. The default may depend on the version and configuration; if outputs need to remain stable across upgrades, choose `DiagramStyle` explicitly. Example using UML component diagrams:

```java
import org.springframework.modulith.docs.Documenter.DiagramOptions;
import org.springframework.modulith.docs.Documenter.DiagramOptions.DiagramStyle;

var options = DiagramOptions.defaults()
    .withStyle(DiagramStyle.UML);

new Documenter(modules)
    .writeModulesAsPlantUml(options)
    .writeIndividualModulesAsPlantUml(options);
```

`DiagramStyle.C4` is suitable for communicating modules as high-level components and the dependencies between them. `DiagramStyle.UML` fits teams that already use UML in their design documentation. Choose one consistent style across the entire documentation set.

## Application Module Canvas per Module

A Module Canvas is a summary table of key information for an application module. It helps readers understand what the module does, what components it exposes, and how it interacts with other modules via events.

```java
new Documenter(modules)
    .writeModuleCanvases();
```

The default canvas can include:

| Section | Summarized content |
|---|---|
| Base package | Root package of the application module |
| Spring components | Beans exposed in the API package or named interfaces, grouped by stereotype |
| Aggregate roots | Aggregate roots identified via repositories or the jMolecules model |
| Published events | Events published by the module, if marked using the jMolecules vocabulary recognized by Documenter |
| Events listened to | Events consumed by the module through supported listeners |
| Configuration properties | Spring Boot configuration properties identified from metadata |

The displayed beans are components exposed by the module in its API or named interfaces. Internal implementations are hidden by default in the canvas so readers can focus on the module contract.

Recognition of certain items depends on metadata and libraries on the classpath:

- Aggregate roots can be identified via repositories or the jMolecules DDD model.
- Published events need to be annotated with `@DomainEvent` or implement `DomainEvent` per the jMolecules vocabulary.
- Event listeners are detected from `@EventListener`, `@TransactionalEventListener`, `@DomainEventHandler`, or beans implementing `ApplicationListener`.
- Configuration properties require `spring-boot-configuration-processor` to generate the metadata used by Documenter.

If an item does not appear, check its declaration and corresponding metadata dependency before concluding the module lacks that component.

## Customizing the Module Canvas

`Documenter.CanvasOptions` lets you adjust how components are grouped and displayed in the canvas. For example, if you also need to inspect internal types during a review or migration, you can enable `revealInternals()`:

```java
import org.springframework.modulith.docs.Documenter.CanvasOptions;

var canvasOptions = CanvasOptions.defaults()
    .revealInternals();

new Documenter(modules)
    .writeModuleCanvases(canvasOptions);
```

This option is intended for technical documentation or internal analysis. For documentation introducing a module to consumers, keeping the default of hiding internals makes the public API easier to recognize.

CanvasOptions also supports adjusting grouping and empty-row display depending on the version. You can use the default grouping or define custom groups by stereotype, interface, annotation, or type name. When doing deep customization, check the API of your exact Spring Modulith version to select available methods.

Do not include all internal implementations in public canvases if the goal of the documentation is to explain the module contract. Separate API documentation and internal documentation if two audiences need different levels of detail.

## Customizing Component Diagrams

`Documenter.DiagramOptions` adjusts how diagrams are built. Several commonly useful options include:

- `withStyle(…)`: selects C4 or UML style.
- `withDependencyDepth(…)`: adjusts the depth of dependencies shown.
- `withExclusions(…)`: excludes components that do not need to appear in the diagram.
- `withDefaultDisplayName(…)`: sets a readable default label when a module has no display name.
- `withDependencyTypes(…)`: selects which types of dependency relationships are represented.

Example setting the default display name to the module identifier:

```java
var diagramOptions = DiagramOptions.defaults()
    .withDefaultDisplayName(module -> module.getIdentifier().toString());

new Documenter(modules)
    .writeModulesAsPlantUml(diagramOptions);
```

If a module already declares `displayName` via `@ApplicationModule`, that metadata is the right place to keep business names consistent. Default customization is helpful for modules without a display name or when documentation requires a specific labeling convention.

Do not filter out dependencies just to make a diagram look simpler if those relationships matter to readers. If diagrams are needed for multiple audiences, you can produce one overview diagram and separate per-module diagrams rather than omitting information from a single chart.

## Generating the Aggregating Document `all-docs.adoc`

Once component diagrams and Module Canvases are available, `writeAggregatingDocument()` creates the `all-docs.adoc` Asciidoc file linking the existing outputs:

```java
new Documenter(modules)
    .writeDocumentation()
    .writeAggregatingDocument();
```

The aggregating file is useful when the team wants to include all module documentation on a single developer documentation page written in Asciidoc. This method links the diagrams and canvases that have already been generated; if the corresponding outputs do not exist yet, it does not generate replacement content on its own.

A typical workflow:

1. Call `writeDocumentation()` to generate diagrams and canvases.
2. Call `writeAggregatingDocument()` to generate `all-docs.adoc`.
3. Include the aggregating file in the project's Asciidoc site or developer portal documentation.

If the documentation is rendered by another system, verify that the system supports PlantUML and the includes/paths used by the aggregating file.

## Output Location and Repository Organization

By default, `Documenter` writes documentation into the `spring-modulith-docs` directory inside the build tool's build directory. For example:

| Build tool | Default directory |
|---|---|
| Gradle | `build/spring-modulith-docs` |
| Maven | `target/spring-modulith-docs` |

This is a build output. The team can:

- Keep outputs in the build folder and let the pipeline regenerate them when needed.
- Copy or publish outputs to a separately managed documentation location according to project workflow.
- Commit generated files if reviewers want to inspect diagram changes directly in pull requests.

If committing outputs, establish clear rules for when to regenerate them and avoid editing generated files manually. Every change should start from source code or module metadata, followed by re-running Documenter to produce the updated output.

Do not treat the output directory as the source of truth. The source of truth is the source code, package metadata, module detection, and dependency rules that form `ApplicationModules`.

## Distinguishing Module Documentation from Runtime Metadata

`Documenter` also has `writeModuleMetadata()`, but this method serves a different purpose from generating diagrams and canvases. It writes application module metadata into the build folder so it can be packaged for runtime use.

| Method | Purpose |
|---|---|
| `writeModulesAsPlantUml()` | Generate overview component diagram |
| `writeIndividualModulesAsPlantUml()` | Generate individual diagrams per module |
| `writeModuleCanvases()` | Generate summary tables of module information |
| `writeAggregatingDocument()` | Create `all-docs.adoc` linking generated documentation |
| `writeDocumentation()` | Generate the full default documentation suite |
| `writeModuleMetadata()` | Write module metadata for runtime use |

Do not use `writeModuleMetadata()` as another name for `writeDocumentation()`. If the goal is developer documentation, use the methods that generate diagrams, canvases, and the aggregating document.

## Integrating Documentation Generation into Tests/Builds

A dedicated test ensures documentation is regenerated from the same model used by architecture tests:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    @Test
    void generatesCurrentModuleDocumentation() {
        var modules = ApplicationModules.of(Application.class);

        modules.verify();

        new Documenter(modules)
            .writeDocumentation()
            .writeAggregatingDocument();
    }
}
```

Place the test in a source set executed by the CI build. With Gradle, you can run `./gradlew test` or `./gradlew check`; with Maven, run `mvn test` or the `mvn verify` lifecycle depending on project configuration. There is no need to create a separate publish step if outputs are only used during the build; if documentation needs to be published, chain the publish step after tests and documentation generation succeed.

If you do not want to generate documentation on every quick local test run, you can separate a dedicated test/documentation task and configure CI to run that task on pull requests or release branches. What matters is that documentation is regenerated in a mandatory, reproducible process.

## Reviewing Generated Documentation in Pull Requests

When module boundaries change, review both the source code and the generated documentation:

- Which modules were added, removed, or renamed?
- Are new dependencies in the right direction and targeting the right named interfaces?
- Has any module started depending on more modules than expected?
- Which public APIs or event contracts were added?
- Does the canvas display the expected beans, aggregate roots, events, or configuration properties?
- Does the aggregating document correctly link the new diagrams and canvases?

A diagram change might only reflect a package rename or display name update, or it might reveal a new dependency that couples the architecture more tightly. Inspect diagram diffs alongside source diffs to separate presentation changes from architectural changes.

## Common Mistakes

| Mistake | Consequence | How to fix |
|---|---|---|
| Drawing diagrams independently of source | Diagrams quickly become outdated | Generate from `ApplicationModules` using `Documenter` |
| Calling Documenter without verify | Documentation may describe a model with rule violations | Call `modules.verify()` before generating |
| Forgetting `spring-modulith-docs` dependency | Cannot compile `Documenter` import | Add the docs artifact in test scope |
| Generating only the overview diagram | Readers struggle to understand per-module details | Also generate individual diagrams and canvases |
| Assuming canvas always shows every class | Internal implementations are hidden by default | Use `revealInternals()` when internal documentation needs it |
| Missing `spring-boot-configuration-processor` | Configuration properties may not appear in canvas | Add the processor and verify generated metadata |
| Assuming every event appears automatically in canvas | Events not marked per vocabulary may go unrecognized | Use `@DomainEvent` or `DomainEvent` per jMolecules |
| Editing output files manually | Subsequent runs overwrite manual edits | Update source or options, then regenerate |
| Confusing `writeModuleMetadata()` with developer docs | Produces the wrong kind of output | Use `writeDocumentation()` or individual doc methods |

## Standard Workflow for Maintaining Module Documentation

1. Identify the application class and detection configuration used by the application.
2. Create `ApplicationModules` from that application class.
3. Run `verify()` to prevent documenting a model with violations.
4. Use `Documenter.writeDocumentation()` or individual methods to generate diagrams and canvases.
5. If needed, customize `DiagramOptions` and `CanvasOptions` for the target audience.
6. Call `writeAggregatingDocument()` to produce the aggregated Asciidoc page.
7. Review outputs alongside source diffs when module boundaries change.
8. Include documentation generation in CI tests/builds to prevent stale documentation.
9. If outputs are committed, do not edit generated files manually; always regenerate from the updated model.

## Self-Assessment Exercise

An application has three modules: `orders`, `inventory`, and `shipping`. The team changed dependencies: `shipping` started using the named interface `orders::events`, while `inventory` no longer depends on `orders.internal`. Current architecture documentation is still a hand-drawn diagram from last month.

Propose how to update the documentation:

1. Which class should `ApplicationModules` be created from, and why is it important to use the right application class?
2. Which methods generate the overview diagram and individual module diagrams?
3. What additional information does the Module Canvas provide beyond dependency diagrams?
4. How do you choose UML instead of C4, and when should `revealInternals()` be enabled?
5. Which dependency needs to be added to use `Documenter` in tests?
6. How do you ensure documentation does not become stale in subsequent pull requests?

One implementation approach is to add `spring-modulith-docs` in test scope, build `ApplicationModules.of(Application.class)`, call `verify()`, and then run `new Documenter(modules).writeDocumentation().writeAggregatingDocument()`. If readers need UML diagrams, pass `DiagramOptions` with `DiagramStyle.UML`; only enable `CanvasOptions.revealInternals()` for documentation intended for internal developers. Add the documentation generation test to CI so boundary changes produce reviewable diffs.

## Conclusion

`ApplicationModules` is the architectural model Spring Modulith builds from source and module metadata; `Documenter` uses that model to generate component diagrams, Module Canvases, and an aggregating document. Combining `verify()` before generation, tailoring options to readers, and placing documentation tests in CI ensures diagrams reflect the actual structure of the modular monolith. When documentation is generated from the same model the team uses to verify architecture, maintenance costs drop and boundary changes become easier to review.

## References

- [Spring Modulith Reference — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith API — `Documenter`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html)
- [Spring Modulith API — `ApplicationModules`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModules.html)
- [Spring Modulith API — `Documenter.DiagramOptions`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.DiagramOptions.html)
- [Spring Modulith API — `Documenter.CanvasOptions`](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.CanvasOptions.html)
