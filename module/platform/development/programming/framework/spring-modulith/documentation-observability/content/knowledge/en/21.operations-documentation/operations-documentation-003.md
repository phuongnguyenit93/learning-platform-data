# Documenting dependency types in the module graph

## 1. Why document dependency types explicitly?

In a Spring Boot application using **Spring Modulith**, the **order** module might expose an API for the **inventory** module to call directly, while simultaneously publishing an `OrderPlaced` event for the **notification** module to handle. Both approaches create a relationship between modules, but their architectural meanings differ: one depends on a Spring component of another module, while the other depends on an event contract.

If the module graph only draws an arrow `inventory → order`, readers cannot tell whether it is a synchronous component call, an entity reference, or an event listener relationship. **Dependency type** describes the nature of each edge in the graph, thereby supporting coupling reviews, bootstrap ordering analysis, module extraction assessment, and explaining interaction flows to operations teams.

This lesson belongs to the **Operations Documentation** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This learning module uses Spring Modulith to generate documentation for application module boundaries and observe interactions across parts of Spring Boot through module graphs, Actuator, event metrics, tracing, and context propagation. The direct topic here is **documenting dependency types in the module graph**: understanding edge types, reading dependency direction, generating component diagrams with `Documenter`, filtering graphs by relationship type, and combining documentation with architecture verification.

After this lesson, you will be able to:

1. Explain the source → target direction of a module dependency.
2. Distinguish `DEFAULT`, `ENTITY`, `EVENT_LISTENER`, and `USES_COMPONENT`.
3. Read the dependency type together with source type, target type, and target module.
4. Generate C4/UML component diagrams using Spring Modulith `Documenter`.
5. Filter diagrams to show only a single dependency type or a subset of dependency types.
6. Combine the module graph, Application Module Canvas, and `ApplicationModules.verify()` into reviewable, reproducible documentation.

## 2. In what direction does the module graph represent relationships?

A module dependency is read from the **source module** to the **target module**:

- **Source module:** the module whose code creates the dependency relationship.
- **Target module:** the module containing the type referenced by the source, or the module publishing the event listened to by the source.

For example, `inventory` listens to `OrderPlaced` published by `order`. The edge is read as `inventory → order`, because `inventory` depends on the event contract provided by `order`.

~~~mermaid
flowchart LR
    Inventory["inventory module"]
    Order["order module"]
    Customer["customer module"]
    Inventory -->|"EVENT_LISTENER"| Order
    Inventory -->|"USES_COMPONENT"| Customer
~~~

Edge direction is an important convention when reading the graph. Do not flip the arrow to “order calls inventory” just because the event is published from order. For event listeners, the module receiving the event is the dependency source; the module publishing the event is the target.

A pair of modules can have multiple relationships at once. For instance, `inventory` might both inject a component from `order` and declare a listener for an `order` event. In that case, the graph can contain two edges of different types between the same two modules. Do not collapse them into a single relationship if the goal is to document dependency types.

## 3. Four DependencyType values in Spring Modulith

Spring Modulith represents relationship types with the enum `org.springframework.modulith.core.DependencyType`. The current API has four values:

| Dependency type | Meaning | Architectural interpretation |
| --- | --- | --- |
| `DEFAULT` | General dependency relationship not classified into one of the more specific types. | The source module depends on the target type/module. |
| `ENTITY` | The source module references an entity belonging to the target module. | There is a direct link to another module's data model/domain entity. |
| `EVENT_LISTENER` | The source module declares an event listener for an event published by the target module. | Relationship via an event contract; the target module does not need to be bootstrapped as a Spring component dependency to run the source module. |
| `USES_COMPONENT` | The source module depends on a component of the target module. | The target module must be bootstrapped for the source module to operate with that component dependency. |

### 3.1. DEFAULT — general dependency

`DEFAULT` is the general type in the dependency model. In component diagrams, a general relationship is typically labeled as `depends on`. When reading an edge of this type, also inspect the source type and target type to understand the concrete code reference.

Do not manually label every method call as `DEFAULT`. Spring Modulith analyzes code structure and classifies a relationship as `USES_COMPONENT`, `ENTITY`, or `EVENT_LISTENER` whenever it satisfies the corresponding semantics.

### 3.2. ENTITY — referencing another module's entity

Example where module `reporting` references the `Customer` entity in module `customer`:

~~~java
package com.example.shop.reporting;

import com.example.shop.customer.Customer;

class CustomerReport {

    String customerName(Customer customer) {
        return customer.getName();
    }
}
~~~

When the `Customer` type is recognized as an entity belonging to the `customer` module, the relationship can be classified as `ENTITY`. This is a signal worth reviewing because the source module depends directly on another module's entity model.

Entity references can increase coupling between the schema/persistence model and consumers. If another module only needs a subset of the data, consider exposing an appropriate API or projection/DTO instead of letting multiple modules depend directly on internal entities.

The example above illustrates the code reference; for Spring Modulith to specifically classify it as `ENTITY`, the target type must be recognized as an entity according to the metadata/abstraction used by the version and stack. Check `getDependencyType()` on the actual graph rather than inferring the type solely from the class name.

### 3.3. EVENT_LISTENER — depending via an event contract

Example where module `inventory` listens to an event published by module `order`:

~~~java
package com.example.shop.order;

public record OrderPlaced(String orderId) {
}
~~~

~~~java
package com.example.shop.inventory;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOrderListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        reserveItems(event.orderId());
    }

    private void reserveItems(String orderId) {
        // Handle reservation inside the inventory module.
    }
}
~~~

The relationship is read as `inventory → order` with type `EVENT_LISTENER`. `inventory` depends on the `OrderPlaced` event contract, without needing to inject a Spring bean from `order` to handle the event.

Listeners are detected from Spring event listener APIs, including `@EventListener`, `@TransactionalEventListener`, and beans implementing `ApplicationListener`; `@ApplicationModuleListener` is Spring Modulith's shortcut for a transactional application module listener.

`EVENT_LISTENER` only describes a structural relationship in code. It does not prove that the event was published in production, that the listener ran, or that the publication completed. For runtime execution visibility, combine it with event publication metrics/registry, logs, and traces.

### 3.4. USES_COMPONENT — depending on a Spring component

Example where module `inventory` injects a component API from module `customer`:

~~~java
package com.example.shop.customer;

import org.springframework.stereotype.Service;

@Service
public class CustomerLookup {

    public boolean isActive(String customerId) {
        return true;
    }
}
~~~

~~~java
package com.example.shop.inventory;

import com.example.shop.customer.CustomerLookup;
import org.springframework.stereotype.Service;

@Service
class ReservationService {

    private final CustomerLookup customers;

    ReservationService(CustomerLookup customers) {
        this.customers = customers;
    }

    void reserve(String customerId) {
        if (!customers.isActive(customerId)) {
            throw new IllegalStateException("Customer is inactive");
        }
        // Proceed with reservation.
    }
}
~~~

The `inventory → customer` relationship is classified as `USES_COMPONENT` when the dependency is detected as a component dependency. The `customer` module must be bootstrapped so that the component is available when `inventory` runs.

This is usually a direct call between modules. When designing boundaries, check whether the consumer depends on an exposed API or an implementation type inside an internal package.

## 4. DependencyType is inferred from code, not manually assigned labels

Spring Modulith builds `ApplicationModules` from the package structure and type relationships it analyzes. A dependency can be accessed through `ApplicationModuleDependency`, which provides:

| API | Meaning |
| --- | --- |
| `getDependencyType()` | Dependency type. |
| `getSourceType()` | Java type creating the dependency. |
| `getTargetType()` | Referenced Java type. |
| `getTargetModule()` | Application module containing the target type. |

This lets you trace a module-level edge back to the exact classes/types creating the relationship. When an edge needs review, do not just write “inventory depends on order”; also record `InventoryOrderListener → OrderPlaced` or `ReservationService → CustomerLookup`.

`@ApplicationModule` and `@NamedInterface` serve to declare boundaries/exposed contracts; they are not annotations for manually tagging a `DependencyType` onto individual edges. The relationship type is inferred from the code structure detected by Spring Modulith.

## 5. Building the ApplicationModules model to read the graph

The starting point is `ApplicationModules.of(...)`, passing in the Spring Boot application class:

~~~java
package com.example.shop;

import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
class Application {
}
~~~

Build the model:

~~~java
import com.example.shop.Application;
import org.springframework.modulith.core.ApplicationModules;

class ModuleGraphInspection {

    ApplicationModules modules = ApplicationModules.of(Application.class);
}
~~~

By default, Spring Modulith detects application modules from the direct sub-packages under the package containing the application class. If using nested modules, explicit detection, or additional packages, the result depends on the corresponding arrangement/configuration.

You can print the arrangement to inspect detected modules and components:

~~~java
ApplicationModules modules = ApplicationModules.of(Application.class);
modules.forEach(System.out::println);
~~~

This is an input sanity check before generating diagrams. If package detection is wrong, the generated module graph will also miss or merge modules unintentionally.

## 6. Reading the dependency list with source/target types

To produce an edge-by-edge detailed report, use `getDirectDependencies(modules)` and iterate over `ApplicationModuleDependency`:

~~~java
import com.example.shop.Application;
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class DependencyInventory {

    void printDependencies() {
        ApplicationModules modules = ApplicationModules.of(Application.class);

        for (ApplicationModule source : modules) {
            source.getDirectDependencies(modules)
                    .stream()
                    .forEach(dependency -> System.out.printf(
                            "%s --%s--> %s | %s -> %s%n",
                            source.getDisplayName(),
                            dependency.getDependencyType(),
                            dependency.getTargetModule().getDisplayName(),
                            dependency.getSourceType().getName(),
                            dependency.getTargetType().getName()));
        }
    }
}
~~~

Illustrative output:

~~~text
inventory --EVENT_LISTENER--> order
  com.example.shop.inventory.InventoryOrderListener
  -> com.example.shop.order.OrderPlaced

inventory --USES_COMPONENT--> customer
  com.example.shop.inventory.ReservationService
  -> com.example.shop.customer.CustomerLookup

reporting --ENTITY--> customer
  com.example.shop.reporting.CustomerReport
  -> com.example.shop.customer.Customer
~~~

The class/package names above are examples. In a real application, the output depends on the detected types and how the code references them.

### Direct dependencies vs. transitive dependencies

- `getDirectDependencies(modules)` returns direct relationships of the current module.
- `getAllDependencies(modules, ...)` can include transitive dependencies as well.
- `ApplicationModuleDependencies.stream()` preserves every dependency edge, including source/target type and dependency type.
- `uniqueModules()` returns only unique target modules; if a pair of modules has multiple dependency types, this operation loses per-edge detail.

When documenting dependency types, prefer iterating `stream()` to preserve all edges. Only use `uniqueModules()` when the question is strictly “which modules does this module depend on?” without needing to distinguish how they depend.

## 7. Generating component diagrams with Documenter

Spring Modulith provides `Documenter` to generate PlantUML component diagrams from `ApplicationModules`. Place the invocation inside a test or documentation task:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class ModuleDocumentationTests {

    ApplicationModules modules = ApplicationModules.of(Application.class);

    @Test
    void writeModuleDiagrams() {
        new Documenter(modules)
                .writeModulesAsPlantUml()
                .writeIndividualModulesAsPlantUml();
    }
}
~~~

These two calls produce:

1. **Overview diagram:** one component diagram containing all application modules and the relationships between them.
2. **Individual diagrams:** one diagram per module, focusing on that module and the modules it directly depends on according to the active options.

By default, `Documenter` writes documentation into the `spring-modulith-docs` directory inside the build output. For example, with Maven it is typically under `target`; with Gradle, under the project's build directory.

`Documenter` supports C4 and UML component diagrams. Spring Modulith 2.x switched the default style to C4; if traditional UML is desired, specify the style explicitly to keep documentation consistent across versions:

~~~java
import org.springframework.modulith.docs.Documenter;
import org.springframework.modulith.docs.Documenter.DiagramOptions;
import org.springframework.modulith.docs.Documenter.DiagramOptions.DiagramStyle;

DiagramOptions umlOptions = DiagramOptions.defaults()
        .withStyle(DiagramStyle.UML);

new Documenter(modules)
        .writeModulesAsPlantUml(umlOptions)
        .writeIndividualModulesAsPlantUml(umlOptions);
~~~

## 8. Filtering the module graph by dependency type

`DiagramOptions.withDependencyTypes(...)` selects which dependency types are included in the diagram. By default, `DiagramOptions.defaults()` uses **all dependency types**.

### 8.1. Showing only event listener edges

When reviewing an event-driven architecture, show only `EVENT_LISTENER`:

~~~java
import org.springframework.modulith.core.DependencyType;
import org.springframework.modulith.docs.Documenter;
import org.springframework.modulith.docs.Documenter.DiagramOptions;

DiagramOptions eventOptions = DiagramOptions.defaults()
        .withDependencyTypes(DependencyType.EVENT_LISTENER);

new Documenter(modules)
        .writeModulesAsPlantUml(eventOptions)
        .writeIndividualModulesAsPlantUml(eventOptions);
~~~

The resulting diagram helps answer:

- Which modules publish event contracts that other modules listen to?
- Is one module receiving events from too many source modules?
- Is there any module connected to the rest only via events?

If filtering leaves only a few modules with event relationships, modules without relevant edges may be hidden by default. You can request keeping isolated modules visible:

~~~java
DiagramOptions eventOptions = DiagramOptions.defaults()
        .withDependencyTypes(DependencyType.EVENT_LISTENER)
        .withElementsWithoutRelationships(
                DiagramOptions.ElementsWithoutRelationships.VISIBLE);
~~~

### 8.2. Showing only component/entity dependencies

To inspect more direct relationships between modules:

~~~java
DiagramOptions componentOptions = DiagramOptions.defaults()
        .withDependencyTypes(
                DependencyType.USES_COMPONENT,
                DependencyType.ENTITY);

new Documenter(modules)
        .writeModulesAsPlantUml(componentOptions);
~~~

This diagram is useful when reviewing coupling caused by component injection or entity references. If a module only has event listener relationships, it will not appear with an edge in this view.

### 8.3. Showing all dependency types

To inspect the overall graph, use the defaults or declare explicitly:

~~~java
DiagramOptions allDependencyTypes = DiagramOptions.defaults()
        .withDependencyTypes(
                DependencyType.DEFAULT,
                DependencyType.ENTITY,
                DependencyType.EVENT_LISTENER,
                DependencyType.USES_COMPONENT);

new Documenter(modules)
        .writeModulesAsPlantUml(allDependencyTypes);
~~~

Filtering the graph does not alter the module model or code. It only changes which edges are rendered in the diagram.

## 9. Reading relationship labels in component diagrams

Diagrams generated by Spring Modulith may display human-readable labels such as `depends on`, `uses`, and `listens to`. Labels help readers grasp relationships quickly, while the `DependencyType` enum provides structured data for filtering and verification.

| Common label | Interpretation |
| --- | --- |
| `depends on` | General dependency relationship. Inspect source/target types for the code reference. |
| `uses` | Uses a component or type/entity exposed by the target module. Check `DependencyType` for the exact kind. |
| `listens to` | Source module declares a listener for an event exposed by the target module; corresponds to `EVENT_LISTENER`. |

Example:

~~~text
inventory -> order : listens to
inventory -> customer : uses
reporting -> customer : depends on
~~~

Do not infer full semantics solely from short labels on a diagram. When detailed review is needed, inspect the dependency inventory using `ApplicationModuleDependency.getDependencyType()`, `getSourceType()`, and `getTargetType()`.

## 10. A module pair can have multiple edge types

Suppose `inventory` both injects `OrderQuery` from `order` and listens to `OrderPlaced`:

~~~mermaid
flowchart LR
    Inventory["inventory"]
    Order["order"]
    Inventory -->|"USES_COMPONENT"| Order
    Inventory -->|"EVENT_LISTENER"| Order
~~~

These are two distinct dependencies:

- `USES_COMPONENT`: `inventory` calls a component of `order`.
- `EVENT_LISTENER`: `inventory` receives an event contract from `order`.

Documentation should keep both edges so reviewers can see both direct coupling and event-based integration. If you only store a deduplicated list of target modules, this important distinction disappears.

## 11. Module graph and Application Module Canvas complement each other

Component diagrams answer **which module depends on which module and through what kind of relationship**. Application Module Canvases answer **what a module provides and which key components it contains**.

Canvases generated by `Documenter.writeModuleCanvases()` can list:

- The module's base package.
- Exposed Spring components, grouped by stereotype.
- Identified aggregate roots.
- Published application events.
- Event listeners and the event types they listen to.
- Exposed configuration properties.

Example:

~~~java
new Documenter(modules)
        .writeModuleCanvases();
~~~

Canvases do not replace dependency diagrams. When reading an `EVENT_LISTENER` edge, open the source module's canvas to find the listener and event type; open the target module's canvas to find the published event. Combining both documents allows checking the relationship from both sides.

You can generate all documentation and an aggregating document:

~~~java
new Documenter(modules)
        .writeDocumentation();
~~~

`writeDocumentation()` generates the overview diagram, individual diagrams, canvases, and the aggregating file `all-docs.adoc`. If diagrams/canvases were generated separately beforehand, you can call `writeAggregatingDocument()` to regenerate the aggregating file. If no diagrams/canvases exist yet, the aggregating file may not be created.

## 12. Distinguishing dependency type from allowed dependency and named interface

These three concepts are related but not synonymous:

| Concept | Question answered |
| --- | --- |
| **Dependency type** | In what way does the code depend: component, entity, event listener, or general relationship? |
| **Allowed dependency** | Which modules/named interfaces is a module permitted to depend on? |
| **Named interface** | Which package/API does a module expose for other modules to use? |

### 12.1. Declaring allowed dependencies

Example allowing module `inventory` to depend only on module `order`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "order"
)
package com.example.shop.inventory;
~~~

This declaration sets a constraint on permitted dependencies. It does not create a dependency edge if the code does not actually reference `order`, nor does it turn an existing edge into a specific `DependencyType`.

### 12.2. Using named interfaces to expose an SPI

Example where module `order` exposes an SPI package:

~~~java
@org.springframework.modulith.NamedInterface("spi")
package com.example.shop.order.spi;
~~~

Module `inventory` can restrict its dependency to that named interface:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "order :: spi"
)
package com.example.shop.inventory;
~~~

Named interfaces clarify the public contract. The dependency type is still inferred from the actual code using the exposed interface or component.

## 13. Verifying the module graph with verify()

Diagrams are documentation for humans to read. To enforce structural constraints, call:

~~~java
import com.example.shop.Application;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(Application.class).verify();
    }
}
~~~

Verification checks key rules including:

1. No dependency cycles at the application module level; the graph must be a directed acyclic graph.
2. Other modules only access exposed API packages/named interfaces, according to module arrangement rules.
3. If a module declares `allowedDependencies`, actual dependencies must be within the allowed set.

`verify()` is not a runtime test and does not prove events were delivered successfully. It verifies code structure and declared architectural rules.

## 14. Dependency type review workflow

When updating the module graph, follow this sequence:

1. **Build the model:** use `ApplicationModules.of(Application.class)` with the right root package.
2. **List edges:** retrieve direct dependencies and record source type, target type, target module, and dependency type.
3. **Generate overview diagram:** call `writeModulesAsPlantUml()` to see the big picture.
4. **Generate focused diagrams:** filter by `EVENT_LISTENER` or `USES_COMPONENT` when reviewing specific coupling types.
5. **Cross-check Canvas:** inspect event listeners, published events, beans, and named interfaces of the involved modules.
6. **Verify:** run `ApplicationModules.verify()` to detect cycles, internal access, and dependencies outside the allowlist.
7. **Review changes:** compare the graph before/after changes to packages, constructor injection, event listeners, or entity references.
8. **Store docs:** integrate generated output into the appropriate build/docs pipeline; do not manually edit auto-regenerated diagrams.

~~~mermaid
flowchart TD
    A["Scan ApplicationModules"] --> B["Inspect dependency edges"]
    B --> C["Generate overview diagram"]
    C --> D["Filter by DependencyType"]
    D --> E["Review Module Canvas"]
    E --> F["Run ApplicationModules.verify()"]
    F --> G{"Architecture rules pass?"}
    G -->|No| H["Fix package/API/dependency"]
    H --> A
    G -->|Yes| I["Publish generated docs"]
~~~

## 15. Common reading and documentation mistakes

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Arrow read backwards | Confusing source module with target module. | Read the edge from the module containing the source type to the module containing the target type. |
| Event listener mistaken for synchronous call | Only seeing that two modules have a relationship. | Check `EVENT_LISTENER`; this is an event contract, not component injection. |
| Module missing in event-only diagram | Module has no event edges or nodes without relationships are hidden. | Enable `ElementsWithoutRelationships.VISIBLE` if isolated nodes should be shown. |
| Two modules only show one edge in custom report | Using `uniqueModules()` loses edges of different types. | Iterate `ApplicationModuleDependencies.stream()`. |
| Diagram is too dense | Showing all dependency types and all modules at once. | Separate overview, event-only, component/entity-only, and individual diagrams. |
| Module appears in diagram but verify fails | Diagram depicts actual dependencies, whereas `allowedDependencies` restricts permitted ones. | Cross-check `@ApplicationModule(allowedDependencies = …)` and named interfaces. |
| Canvas does not list expected event | Event type not recognized by convention or listener outside scanned API set. | Check event/listener declarations and package arrangement. |
| Diagram is stale after code changes | Documentation was not regenerated. | Re-run the task/test invoking `Documenter` and check build output. |
| Event edge appears but no events seen in production | Graph is static code structure analysis, not runtime proof. | Check event publication registry, logs, metrics, and traces. |
| Diagram omits unrelated modules | Default hides elements without relationships. | Use `withElementsWithoutRelationships(VISIBLE)` or adjust filters. |

## 16. Automating documentation in the build

A common pattern is placing documentation generation in a test class so it runs in CI:

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

class GenerateModuleDocumentation {

    @Test
    void generateDocs() {
        ApplicationModules modules = ApplicationModules.of(Application.class);

        new Documenter(modules)
                .writeDocumentation();
    }
}
~~~

The artifact needed for `Documenter` is `spring-modulith-docs`, usually declared in test scope:

~~~groovy
dependencies {
    testImplementation 'org.springframework.modulith:spring-modulith-docs'
}
~~~

Manage versions with the Spring Modulith BOM compatible with the application's Spring Boot version. Do not mix Spring Modulith modules of different versions on the same classpath.

### Organizing output

- Keep generated diagrams in build output such as `spring-modulith-docs`.
- If publishing to a developer portal or AsciiDoc site, use `all-docs.adoc` as the entry point.
- Store operational documentation sources and generator configuration in the repository; regenerate diagrams from code rather than hand-editing generated PlantUML files.
- You can generate the overview diagram for architecture docs and focused diagrams per module in the same pipeline.

## 17. Dependency type review checklist

- [ ] `ApplicationModules` is built from the correct application root class.
- [ ] Package arrangement detects modules and nested modules accurately.
- [ ] Every dependency edge records source module, target module, source type, and target type.
- [ ] `DEFAULT`, `ENTITY`, `EVENT_LISTENER`, and `USES_COMPONENT` are clearly distinguished.
- [ ] Source → target direction is verified, especially for `EVENT_LISTENER` edges.
- [ ] Multiple dependency edges between the same module pair are not collapsed.
- [ ] Overview diagram shows all dependency types needing review.
- [ ] Focused diagrams exist for event listener or component/entity coupling when needed.
- [ ] Isolated modules hidden from default diagrams have been accounted for.
- [ ] Dependencies are cross-checked against named interfaces and allowed dependencies.
- [ ] Module Canvases of relevant modules have been reviewed.
- [ ] `ApplicationModules.verify()` has been executed.
- [ ] Static dependency graph is distinguished from runtime traces/events.
- [ ] Generated docs are regenerated in build/CI and not manually edited.
- [ ] `all-docs.adoc` is generated if aggregated documentation is needed.

## 18. Official references

- **Spring Modulith — Documenting Application Modules:** https://docs.spring.io/spring-modulith/reference/documentation.html — `Documenter`, C4/UML component diagrams, Module Canvas, and aggregating documentation.
- **Spring Modulith — DependencyType API:** https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/DependencyType.html — `DEFAULT`, `ENTITY`, `EVENT_LISTENER`, and `USES_COMPONENT`.
- **Spring Modulith — ApplicationModuleDependency API:** https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModuleDependency.html — source type, target type, target module, and dependency type.
- **Spring Modulith — ApplicationModule API:** https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html — direct/transitive dependencies and module model API.
- **Spring Modulith — Documenter.DiagramOptions API:** https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.DiagramOptions.html — filtering dependency types, dependency depth, style, and isolated elements.
- **Spring Modulith — Fundamentals:** https://docs.spring.io/spring-modulith/reference/fundamentals.html — application modules, allowed dependencies, and named interfaces.
- **Spring Modulith — Verifying Application Module Structure:** https://docs.spring.io/spring-modulith/reference/verification.html — cycle detection, API access, and allowed dependency verification.
- **Spring Modulith — Appendix:** https://docs.spring.io/spring-modulith/reference/appendix.html — `spring-modulith-docs` artifact and output folder.

## 19. Summary

Dependency types indicate **how a source module depends on a target module**. Spring Modulith classifies relationships into `DEFAULT`, `ENTITY`, `EVENT_LISTENER`, and `USES_COMPONENT`; `ApplicationModuleDependency` also provides source type, target type, and target module to trace an edge back to specific code.

Use `Documenter` to generate overview and individual component diagrams, and `DiagramOptions.withDependencyTypes(...)` to produce focused views for each relationship type. Combine diagrams with Module Canvases and `ApplicationModules.verify()` to both explain dependencies and enforce boundaries. Remember that the module graph is static structural documentation; when you need to confirm whether events ran or components were invoked in production, cross-check metrics, the Event Publication Registry, logs, and traces.
