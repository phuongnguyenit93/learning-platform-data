# Reading Direct Dependencies and All Dependencies

When designing a modular monolith, a module often needs to use the APIs of several other modules. To understand the level of coupling between parts of the application, you need to know which modules a given module depends on directly and which additional modules it depends on indirectly through intermediate modules. Spring Modulith provides these two views via `getDirectDependencies()` and `getAllDependencies()` on `ApplicationModule`.

Within `SPRING_MODULITH_MODULE_MODEL`, reading dependency relationships helps identify business boundaries, public APIs, and cascading impact when a module changes. This lesson focuses on how to read these two dependency sets, understand them on the module graph, and apply the results during architecture reviews.

## 1. Dependencies Between Application Modules

A module depends on another module when its code uses a component exposed by that other module, such as an interface, class, or event contract. For example, `order` uses the API of `inventory` to check stock availability before creating an order. In that case, there is a direct dependency from `order` to `inventory`.

Picture the modules as vertices of a directed graph. An arrow from module A to module B means A depends on B:

```mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Order --> Payment["payment"]
    Inventory --> Catalog["catalog"]
    Payment --> Fraud["fraud"]
```

In this graph, `order` directly uses `inventory` and `payment`. `inventory` itself uses `catalog`, and `payment` uses `fraud`. Therefore, from the perspective of `order`, there are two directly depended-on modules and four modules reachable along dependency paths, including the two direct ones.

The graph helps distinguish two questions:

- **Direct dependencies:** Which modules does this module have a direct dependency relationship with?
- **All dependencies:** If we follow dependency relationships from this module through intermediate modules, which modules can be reached?

## 2. What Are Direct Dependencies?

Direct dependencies are the dependencies originating directly from the module under inspection. A relationship is considered direct when the current module's code or structure references a component belonging to another module and creates an edge between the two modules in the Spring Modulith model.

Using the graph from the previous section:

```mermaid
flowchart LR
    Order["order"] --> Inventory["inventory"]
    Order --> Payment["payment"]
```

The direct dependencies of `order` are `inventory` and `payment`. `catalog` is not a direct dependency of `order`, because in this example `order` does not reference the API of `catalog`; the relationship passes through `inventory`. Similarly, `fraud` is reached through `payment`.

Direct dependencies are very useful when evaluating a module's direct coupling. If `order` depends directly on too many modules, it may be taking on too many responsibilities or knowing too many details from other parts of the system.

## 3. What Are All Dependencies?

All dependencies include both direct dependencies and indirect dependencies reachable by following intermediate modules. This gives a view of the entire dependency scope reachable from the module under inspection.

In the example graph:

- `order` depends directly on `inventory` and `payment`.
- `inventory` depends on `catalog`, so `catalog` is an indirect dependency of `order`.
- `payment` depends on `fraud`, so `fraud` is also an indirect dependency of `order`.

Consequently, the all dependencies set of `order` includes `inventory`, `payment`, `catalog`, and `fraud`. This set includes direct modules as well as modules further down the graph.

All dependencies help reveal the potential blast radius. For instance, if `catalog` changes a contract used by `inventory`, that change could affect the behavior of `order` through `inventory`, even though `order` does not call `catalog` directly.

This does not mean `order` is allowed to import the API of `catalog`. A module appearing in all dependencies only indicates that an indirect dependency path reaches it. API access rights must still adhere to public boundaries and Spring Modulith dependency rules.

## 4. Reading Direct Dependencies and All Dependencies via the API

Spring Modulith models a module using `ApplicationModule`. You can retrieve a module from `ApplicationModules`, then call the two methods to inspect both dependency perspectives.

For example, suppose the application root package contains the `ShopApplication` class and the module to inspect is named `order`:

```java
import org.springframework.modulith.core.ApplicationModule;
import org.springframework.modulith.core.ApplicationModules;

class ModuleDependencyReport {

    void printDependencies() {
        ApplicationModules modules = ApplicationModules.of(ShopApplication.class);

        ApplicationModule order = modules.getModuleByName("order")
                .orElseThrow(() -> new IllegalArgumentException("Module order not found"));

        System.out.println("Direct dependencies of order:");
        order.getDirectDependencies().forEach(System.out::println);

        System.out.println("All dependencies of order:");
        order.getAllDependencies().forEach(System.out::println);
    }
}
```

`ApplicationModules.of(ShopApplication.class)` builds the module model from the application's packages. `getModuleByName("order")` finds the module by name. Then:

- `getDirectDependencies()` returns the direct dependency relationships of the `order` module.
- `getAllDependencies()` returns the direct and indirect dependency relationships reachable from `order`.

Both methods return Spring Modulith dependency model objects, not a list of name strings guessed from package names. You can iterate over the elements to inspect the relationship information recorded by the model. The example above uses `System.out::println` to illustrate iteration; in a real application, you can transform the results into an appropriate report format.

### Reading Dependencies of Multiple Modules

You can apply the same reading approach to other modules to compare coupling levels:

```java
ApplicationModule inventory = modules.getModuleByName("inventory")
        .orElseThrow(() -> new IllegalArgumentException("Module inventory not found"));

System.out.println("Direct dependencies of inventory:");
inventory.getDirectDependencies().forEach(System.out::println);

System.out.println("All dependencies of inventory:");
inventory.getAllDependencies().forEach(System.out::println);
```

In the earlier graph example, `inventory` has `catalog` as a direct dependency. If `catalog` does not depend on any other modules in the model, the all dependencies of `inventory` also contain only the relationship to `catalog`.

## 5. Comparing the Two Views

| Criterion | Direct dependencies | All dependencies |
|---|---|---|
| Scope | Relationships going directly out from the current module | Reachable direct and indirect relationships |
| Question answered | Which modules is this module calling or referencing? | Which modules can be reached by tracing dependencies from this module? |
| Graph view | Outgoing edges from the vertex under inspection | Subgraph reachable from the vertex under inspection |
| Purpose | Evaluating direct coupling and dependency rules | Understanding blast radius and dependency chains |
| Risk when misread | Missing indirect dependencies during impact analysis | Mistaking an indirect module for an API the current module is allowed to use |

A simple rule of thumb: direct dependencies answer "who do I depend on directly?", while all dependencies answer "if I keep walking through the modules I depend on, which modules can I reach?".

## 6. Example Impact Analysis of a Change

Suppose a system has the following relationships:

```mermaid
flowchart TD
    Order["order"] --> Inventory["inventory"]
    Order --> Payment["payment"]
    Inventory --> Catalog["catalog"]
    Payment --> Fraud["fraud"]
    Catalog --> Product["product"]
```

From the perspective of `order`:

| Relationship Type | Module | Reason |
|---|---|---|
| Direct | `inventory` | `order` uses the inventory API |
| Direct | `payment` | `order` uses the payment API |
| Indirect | `catalog` | `order` reaches `catalog` via `inventory` |
| Indirect | `fraud` | `order` reaches `fraud` via `payment` |
| Indirect | `product` | `order` reaches `product` via `inventory` and then `catalog` |

If `product` changes, `order` may be affected through the chain `order → inventory → catalog → product`. This information is useful when assessing change impact, planning integration tests, or tracking down the root cause of a bug appearing in an end-to-end business flow.

However, `order` should continue communicating through the APIs of `inventory` and `payment`. You should not introduce a direct import from `order` to `catalog` or `product` just because those two modules appear in all dependencies. If `order` genuinely needs a capability belonging to `catalog`, re-examine responsibility ownership and design an intentional direct dependency contract.

## 7. Applying the Results in Architecture Design

### Controlling Direct Coupling

Inspect direct dependencies to see whether a module has too many outgoing edges. A module depending directly on many other modules may be orchestrating too much business logic, or the APIs of other modules may not be shaped around reasonable needs.

A high dependency count does not automatically prove a bad design. A module orchestrating a business workflow may require several collaborators. Examine the meaning of each dependency, contract stability, and whether the relationship aligns with business responsibilities.

### Assessing Impact Scope

Inspect all dependencies to identify modules that could be impacted across multiple dependency hops. When a foundational module changes, this information helps the development team identify flows to review and areas to test.

All dependencies provide a view of graph reachability, not a guarantee that every module in the set is definitely affected by every change. Actual impact depends on which contract changed and whether the dependency path uses that contract.

### Detecting Overly Deep Dependency Chains

A chain like `order → inventory → catalog → product` can be reasonable if it reflects stable business boundaries. However, if an orchestrating module has to traverse many layers to fetch data or invoke functionality outside its responsibility, you should revisit how responsibilities and APIs are split.

### Keeping Dependencies Clearly Directed

Direct dependencies help reveal which edges are declared directly between two modules. All dependencies help reveal longer paths. Combining both perspectives allows the team to spot cyclic relationships, confusing dependency layers, and modules that are becoming hubs for too many flows.

## 8. Important Caveats

- **All dependencies are not every module in the application.** They only include modules reachable from the inspected module via dependency relationships in the model.
- **Indirect dependencies do not automatically grant access rights.** Module A depending on B and B depending on C does not mean A is allowed to use C's API directly.
- **The two dependency sets answer different questions.** Use direct dependencies to inspect direct coupling; use all dependencies to view reachability and potential impact.
- **Results depend on the model discovered by Spring Modulith.** Relationships must be expressed in code and package structure for the tool to detect them; a hand-drawn architecture diagram does not automatically become a dependency in the model.
- **Do not judge module quality by count alone.** Combine relationship counts with business responsibilities, API stability, and dependency direction.

## 9. Verifying the Module Model

After inspecting the relationships, verify the architecture model with `ApplicationModules.verify()`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifiesModuleStructure() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

The `verify()` method checks the module rules supported by Spring Modulith, including accessing internal packages and invalid dependencies according to configuration. Reading direct and all dependencies helps you understand the model; `verify()` enforces the defined architectural rules.

When a failure occurs, identify the source module, target module, and referenced contract. Then decide whether to expose an appropriate API, adjust the dependency direction, or shift business responsibilities. Avoid adding a direct dependency merely to make a check pass without understanding the underlying cause.

## 10. Dependency Reading Checklist

- [ ] Identify the exact module to analyze by module name.
- [ ] Read `getDirectDependencies()` to see the modules it depends on directly.
- [ ] Read `getAllDependencies()` to see the modules reachable across multiple hops.
- [ ] Clearly distinguish direct edges from indirect dependency paths.
- [ ] Do not treat presence in all dependencies as permission to import an API.
- [ ] Use direct dependencies to review coupling and dependency rules.
- [ ] Use all dependencies to assess the impact scope of changes.
- [ ] Run `ApplicationModules.verify()` to check architectural rules.

## 11. Conclusion

`getDirectDependencies()` shows the direct dependency relationships of an `ApplicationModule`. `getAllDependencies()` broadens the view to indirect dependencies reachable through intermediate modules. These two methods let you view the same model at two levels: the edges immediately adjacent to the current module and the entire reachable dependency scope.

When used properly, both perspectives help the team evaluate direct coupling, understand dependency chains, and estimate the blast radius of changes. The results should be read alongside public API boundaries and verified with `ApplicationModules.verify()` to maintain a clean modular monolith architecture.
