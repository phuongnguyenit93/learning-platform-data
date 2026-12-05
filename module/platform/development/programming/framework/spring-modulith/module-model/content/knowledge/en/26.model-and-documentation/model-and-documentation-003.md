# Module Canvas and Information to Display

The Application Module Canvas is a structured summary of a Spring Modulith application module. The canvas helps readers quickly see which package the module owns, which Spring components it exposes, what aggregate roots it has, which events it publishes and listens to, and which configuration properties it exposes. Spring Modulith builds the canvas from the `ApplicationModules` model, so its contents reflect the structure and metadata the framework recognizes in the codebase.

The canvas complements C4/UML component diagrams. Diagrams show how modules relate to one another; the canvas focuses on the key components inside each module. When generated together with `Documenter`, the two types of documentation help readers understand both module boundaries and the responsibilities and contracts each module exposes.

Within **SPRING_MODULITH_MODULE_MODEL**, the Module Canvas helps teams describe business boundaries, public APIs, and dependencies in a modular monolith. The canvas is technical documentation generated from the model; the team still needs to review business meaning and ensure required metadata is declared.

## 1. What Is the Module Canvas?

The Module Canvas is a table describing an application module. It aggregates information Spring Modulith can infer from packages, Spring beans, repositories, event types, listeners, and configuration properties metadata.

A typical canvas has these information groups:

| Group | Information displayed |
|---|---|
| Base package | Root package belonging to the application module |
| Spring components | Recognized beans, grouped by stereotype such as service, repository, event listener, and other components |
| Aggregate roots | Entities recognized as aggregate roots, such as entities with repositories or declared with jMolecules |
| Published events | Application events published by the module |
| Events listened to | Events that components in the module register to listen for |
| Configuration properties | Spring Boot configuration properties exposed by the module |

The canvas is not a list of every class in the module. It focuses on component types that matter to module architecture. Helper classes, mappers, or implementations not considered part of the API may not appear in the default canvas.

## 2. Base Package Defines Module Scope

The base package is the root package Spring Modulith uses to identify an application module. For example:

```text
com.acme.shop.inventory
├── InventoryManagement.java
├── api
│   ├── package-info.java
│   └── InventoryOperations.java
├── internal
│   ├── InventoryRepository.java
│   └── InventoryPolicy.java
└── events
    ├── package-info.java
    └── InventoryReserved.java
```

The `inventory` module's canvas displays the base package `com.acme.shop.inventory`. The root package helps readers connect canvas contents with source code structure and understand the module's ownership scope.

The base package is not the display name or logical identifier. The identifier is used to reference the module in dependency rules; the base package specifies source location. If a module changes its identifier while keeping its package, the base package in the canvas stays unchanged.

## 3. Spring Components Grouped by Stereotype

The canvas lists the Spring beans exposed by the module and groups them by role. The default groupings of `Documenter.CanvasOptions` recognize stereotypes from Spring Framework and jMolecules when the corresponding libraries are on the classpath.

Common groups:

| Group | Example | Role |
|---|---|---|
| Services | `InventoryManagement` | Coordinates use cases or provides business behavior |
| Repositories | `InventoryRepository` | Accesses and persists aggregates/entities |
| Event listeners | `InventoryOrderEventListener` | Reacts to application events from other modules or from the module itself |
| Others | `InventoryItemCreationListener`, other specialized components | Recognized beans that do not belong to a more specific default grouping |

For example, a service annotated with Spring `@Service`:

```java
package com.acme.shop.inventory;

import org.springframework.stereotype.Service;

@Service
public class InventoryManagement {

    public boolean isAvailable(String sku) {
        // Check inventory.
        return true;
    }
}
```

`Documenter` can recognize Spring stereotypes and place the bean into the Services group. If the project uses jMolecules stereotypes such as `@Service`, `@Repository`, or other architectural roles, the corresponding groupings can also be applied.

By default, the canvas focuses on Spring beans exposed in the root package or named interfaces of the module. Internal components may be hidden in the default configuration; when you need to view implementation details, you can use `revealInternals()`.

## 4. Aggregate Roots Show Which Business Data the Module Owns

The canvas can display exposed aggregate roots. Spring Modulith recognizes aggregate roots based on entities with corresponding repositories or entities explicitly declared as aggregates using jMolecules.

For example, module `inventory` has entity `InventoryItem` and a repository:

```java
package com.acme.shop.inventory;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;

@Entity
public class InventoryItem {

    @Id
    private String sku;

    private int availableQuantity;

    protected InventoryItem() {}

    public boolean hasAvailableStock() {
        return availableQuantity > 0;
    }
}
```

Repository for the entity:

```java
package com.acme.shop.inventory;

import org.springframework.data.repository.Repository;

public interface InventoryItemRepository extends Repository<InventoryItem, String> {
}
```

An entity with a repository can be recognized as an aggregate root so the canvas reflects the business data owned by the module. jMolecules also allows declaring aggregates explicitly using the corresponding stereotype.

Having an entity appear in the canvas does not replace designing aggregate boundaries. The team still needs to define invariants, transaction boundaries, and aggregate business behavior. The canvas only presents recognition results from code and metadata.

## 5. Published Events Show What the Module Publishes

The canvas can list application events published by the module. For Spring Modulith to recognize an event as a published domain/application event, the event type needs to be annotated with jMolecules `@DomainEvent` or implement the `DomainEvent` interface.

Example using the `DomainEvent` interface:

```java
package com.acme.shop.inventory.events;

import org.jmolecules.event.types.DomainEvent;

public record InventoryReserved(String sku, int quantity)
        implements DomainEvent {
}
```

A variant of the service publishing an event after completing a state change:

```java
package com.acme.shop.inventory;

import com.acme.shop.inventory.events.InventoryReserved;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;

@Service
public class InventoryManagement {

    private final ApplicationEventPublisher events;

    public InventoryManagement(ApplicationEventPublisher events) {
        this.events = events;
    }

    public void reserve(String sku, int quantity) {
        // Update inventory state.
        events.publishEvent(new InventoryReserved(sku, quantity));
    }
}
```

Annotating the event allows `Documenter` to include it in the Published events section. If an event type lacks appropriate jMolecules metadata, Spring can still publish the event and listeners can still handle it, but it may not appear in the canvas's published events list.

Place event types in the API package or a named interface if other modules need to reference them. The canvas displays published events; `@NamedInterface` and `allowedDependencies` are what determine whether the event contract is exposed and whether consumers are allowed to depend on it.

## 6. Events Listened To Show What the Module Reacts To

The canvas also lists the events the module listens to. Spring Modulith infers this information from:

- Methods annotated with Spring `@EventListener`.
- Methods annotated with Spring `@TransactionalEventListener`.
- Methods annotated with jMolecules `@DomainEventHandler`.
- Beans implementing Spring `ApplicationListener`.

Example listener in module `inventory`:

```java
package com.acme.shop.inventory.internal;

import com.acme.shop.orders.events.OrderCompleted;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOrderEventListener {

    @ApplicationModuleListener
    void on(OrderCompleted event) {
        // Update inventory state after order completion.
    }
}
```

`@ApplicationModuleListener` is a specialized Spring Modulith annotation combining async transactional listener semantics. It is built on Spring's event listener infrastructure, so the listener is recognized as an event listener in the model and canvas.

The Events listened to section indicates which event types the module reacts to. It does not fully describe processing order, retry policies, transaction flow, or runtime listener outcomes. To understand those aspects, inspect the listener code, Event Publication Registry configuration, and corresponding tests.

## 7. Configuration Properties Show Which Configurations the Module Exposes

The canvas can display Spring Boot configuration properties exposed by the module. For example:

```java
package com.acme.shop.inventory;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "shop.inventory")
public record InventoryProperties(int restockThreshold) {
}
```

Configuration file:

```yaml
shop:
  inventory:
    restock-threshold: 10
```

For `Documenter` to extract configuration properties metadata, the project needs the `spring-boot-configuration-processor` artifact during compilation/annotation processing. If the processor is missing or metadata is not generated, the properties section in the canvas may be incomplete even though the application still binds configuration at runtime.

Gradle dependency example:

```groovy
dependencies {
    annotationProcessor("org.springframework.boot:spring-boot-configuration-processor")
}
```

Expose the properties type through the root package or a named interface if other modules genuinely need to use it. The canvas only lists exposed configuration properties; it does not automatically turn every internal `@ConfigurationProperties` class into a cross-module API.

## 8. Example of a Complete Module Canvas

Suppose the `inventory` module has a service, repository, aggregate root, event, and listener. An illustrative canvas can be read as follows:

| Group | Illustrative content |
|---|---|
| Base package | `com.acme.shop.inventory` |
| Services | `InventoryManagement` |
| Repositories | `InventoryItemRepository` |
| Event listeners | `InventoryOrderEventListener` — listens to `OrderCompleted` |
| Aggregate roots | `InventoryItem` |
| Published events | `InventoryReserved` |
| Events listened to | `OrderCompleted`, `OrderCanceled` |
| Configuration properties | `InventoryProperties` — prefix `shop.inventory` |

When reading the canvas, ask:

1. Which package does the module own?
2. Which Spring beans serve as the module's API or key components?
3. Which aggregate roots does the module own?
4. Which events does the module publish for consumers to react to?
5. Which modules' events is this module listening to?
6. Which configurations are exposed for operating or integrating the module?

If the canvas is missing an item the team expected, check source metadata, API packages, stereotypes, and the processor before concluding the module does not have that component.

## 9. Generating Module Canvases with Documenter

Create `ApplicationModules` from the application class, then pass the same model to `Documenter`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;
import org.springframework.modulith.docs.Documenter;

import com.acme.shop.ShopApplication;

class DocumentationTests {

    private final ApplicationModules modules =
        ApplicationModules.of(ShopApplication.class);

    @Test
    void writeModuleCanvases() {
        new Documenter(modules)
            .writeModuleCanvases();
    }
}
```

`writeModuleCanvases()` generates canvases for all application modules. By default, files are written to the `spring-modulith-docs` directory inside the build system's build directory. The default file name pattern is `module-$moduleName.adoc`.

If you want to generate both component diagrams and canvases, use:

```java
new Documenter(modules)
    .writeDocumentation();
```

This method generates an overview component diagram for all modules, individual diagrams for each module along with the modules it directly depends on, a Module Canvas for each module, and an aggregating document `all-docs.adoc` linking the generated diagrams and canvases.

Generate documentation from the same `ApplicationModules` instance used to verify the architecture. That way, the module list, dependency graph, and canvas all reflect a single model.

## 10. Customizing Content with CanvasOptions

`Documenter.CanvasOptions` allows adjusting how the canvas renders. Useful options include:

| API | Effect |
|---|---|
| `defaults()` | Uses default groupings for Spring Framework and jMolecules if present on the classpath |
| `revealInternals()` | Includes internal components in the canvas |
| `revealEmptyLines()` | Retains table rows even when empty, such as an empty aggregate group |
| `withApiBase(String)` | Creates links to Javadoc for types in the canvas based on a base URI |
| `withTargetFileName(String)` | Sets the output canvas file name |
| `groupingBy(...)` | Adds a custom component grouping using a predicate on `SpringBean` |
| `withoutDefaultGroupings()` | Creates options without registering default groupings |

For example, displaying both internal components and empty rows:

```java
var canvasOptions = Documenter.CanvasOptions.defaults()
    .revealInternals()
    .revealEmptyLines();

new Documenter(modules)
    .writeModuleCanvases(canvasOptions);
```

To add a grouping for beans considered API beans:

```java
import org.springframework.modulith.core.SpringBean;
import org.springframework.modulith.docs.Documenter;

var canvasOptions = Documenter.CanvasOptions.defaults()
    .groupingBy(
        "API beans",
        SpringBean::isApiBean,
        "Spring beans exposed through the module API"
    );

new Documenter(modules)
    .writeModuleCanvases(canvasOptions);
```

Custom groupings help documentation reflect how the team classifies components. The predicate must select the right `SpringBean` instances per the defined criteria; it does not change the module's API packages or dependency policy.

## 11. Why Might Some Items Be Missing?

The canvas is generated from metadata and component types recognized by Spring Modulith. If an item does not appear, check the corresponding cause:

| Missing item | Cause to check |
|---|---|
| Spring service/repository | Bean is not registered, lacks a stereotype, or lies outside the module/API scope shown by the canvas |
| Aggregate root | Entity has no recognized repository or is not declared as an aggregate via jMolecules |
| Published event | Event type is not annotated with jMolecules `@DomainEvent` or does not implement `DomainEvent` |
| Event listener | Listener does not use a recognized annotation or bean does not implement `ApplicationListener` |
| Configuration properties | Missing `spring-boot-configuration-processor`, metadata not generated, or properties not exposed |
| Internal component | Canvas is hiding internals; consider `revealInternals()` when viewing them is needed |

Do not add annotations solely to make the canvas have extra rows. Annotations should accurately reflect architectural meaning. If a module has no aggregate roots or exposed configuration properties, the absence of those rows can be completely valid.

## 12. Limitations of the Module Canvas

The canvas is an architectural snapshot generated from code and metadata at the time `Documenter` runs. It is helpful, but it is not a complete specification for every aspect of a module.

- The canvas does not fully explain business rules, invariants, or business workflows.
- The aggregate root list relies on entity/repository or stereotype detection rules and does not replace domain modeling.
- Published events are only complete when event types are marked according to jMolecules conventions recognized by Spring Modulith.
- Events listened to indicate registered event types, not processing order, retries, outcomes, or latency.
- Configuration properties depend on metadata generated by the configuration processor.
- Internal components may be hidden under default options.
- The canvas does not prove on its own that a module passed `ApplicationModules.verify()`; verification must be run separately.
- The canvas does not stay in sync with hand-written documentation unless the team re-runs generation after changes.

Therefore, use the canvas as a reproducible source of technical information, and supplement it with business descriptions, design rationale, and architectural decisions that code cannot express on its own.

## 13. Workflow for Maintaining Module Canvases

A simple workflow to keep canvases consistent:

1. **Organize modules and APIs.** Place root packages, named interfaces, and internal packages under proper ownership.
2. **Register Spring beans.** Use appropriate stereotypes or `@Bean` definitions so components are recognized.
3. **Mark the domain model.** Use repositories or jMolecules aggregate stereotypes to indicate aggregate roots.
4. **Mark events.** Use jMolecules `@DomainEvent` or the `DomainEvent` interface for events that should appear under published events.
5. **Declare listeners.** Use Spring event annotations, `@ApplicationModuleListener`, `@DomainEventHandler`, or `ApplicationListener` as appropriate.
6. **Generate configuration metadata.** Add `spring-boot-configuration-processor` if you want the canvas to show configuration properties.
7. **Build and verify the model.** Use `ApplicationModules` and run `verify()` in architecture tests.
8. **Generate canvases.** Call `Documenter.writeModuleCanvases()` or `writeDocumentation()`.
9. **Review the output.** Confirm that key modules, components, events, and properties appear accurately.
10. **Update aggregated docs.** Re-run after packages, beans, events, or metadata change; update hand-written business descriptions when needed.

## 14. Common Misconceptions

- **“The Module Canvas lists every class in the module.”** The canvas focuses on the base package and recognized groups of components, aggregates, events, and properties.
- **“Every application event automatically appears in Published events.”** Event types need to be annotated with jMolecules `@DomainEvent` or implement `DomainEvent`.
- **“Only `@ApplicationModuleListener` is recognized.”** Spring `@EventListener`, `@TransactionalEventListener`, jMolecules `@DomainEventHandler`, and `ApplicationListener` are also used to infer event listeners.
- **“Every entity is automatically an aggregate root.”** The canvas relies on entities with recognized repositories or aggregates declared via jMolecules.
- **“Configuration properties always appear if Spring binds them successfully.”** The canvas requires metadata from `spring-boot-configuration-processor` to extract properties.
- **“The canvas shows all internal components by default.”** Enabling `revealInternals()` may be required to include internal components in the canvas.
- **“The canvas replaces component diagrams.”** The canvas describes components inside a module; component diagrams describe relationships between modules.
- **“The canvas proves the module is valid.”** `ApplicationModules.verify()` must be run separately to check dependencies and boundaries.
- **“Generating once keeps documentation forever fresh.”** The canvas is a point-in-time artifact; it must be re-run when the model or metadata changes.

## Conclusion

The Module Canvas is a summary table of an application module covering its base package, Spring components, aggregate roots, published events, events listened to, and configuration properties. `Documenter.writeModuleCanvases()` generates canvases for modules from `ApplicationModules`, usually writing to `spring-modulith-docs` in the build directory. `CanvasOptions` lets you reveal internal components, keep empty rows, add Javadoc links, and customize groupings. Canvas completeness depends on stereotypes, event metadata, and the configuration processor; verify metadata sources, run `ApplicationModules.verify()` separately, and regenerate documentation after each architectural change.

## References

- [Spring Modulith — Documenting Application Modules](https://docs.spring.io/spring-modulith/reference/documentation.html)
- [Spring Modulith — Documenter API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.html)
- [Spring Modulith — Documenter.CanvasOptions API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/docs/Documenter.CanvasOptions.html)
- [Spring Modulith — ApplicationModule API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/core/ApplicationModule.html)
