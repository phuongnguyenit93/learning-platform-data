# Controlling Direct Dependencies, Transitive Dependencies, and Cycles Between Layers

In a layered architecture, dividing source code into groups such as presentation, application, domain, and data access delivers value only when those groups have clear boundaries. Those boundaries are expressed through the dependencies each layer is permitted to create. If a layer arbitrarily calls or references any other layer, the initial structure gradually loses meaning: changes in one place ripple widely, tests become hard to isolate, and replacing a component becomes costly.

This lesson focuses on reading and controlling dependency graphs: recognizing direct dependency edges, understanding transitive dependency paths, detecting cycles, and choosing appropriate ways to break them. Examples use Java and Spring for illustration, though the principles apply to other layered systems as well. The number of layers and layer naming may vary by system; what must be defined are the responsibilities, contracts, and dependency directions of each boundary.

## 1. Reading a Dependency Graph Correctly

One component has a **direct dependency** on another component when its source code or configuration needs to know the other component to compile, configure, or fulfill its responsibility. In Java, common indicators are type references in field declarations, parameters, return types, inheritance, interface implementations, annotations, or method calls. Using a fully qualified name instead of an `import` statement does not eliminate that dependency.

When drawing a graph, the convention `A → B` means **A depends on B**. The arrow goes from the consumer to the component being used. This convention avoids confusing source-code dependency direction with the order in which components are called at runtime.

For example, an ordering application can organize responsibilities into logical groups:

- **presentation:** receives HTTP requests, validates input data at the communication level, and forwards requests to the application.
- **application:** orchestrates use cases, manages transactions, and calls required ports.
- **domain:** holds business rules and state such as orders, order lines, and state transition conditions.
- **infrastructure.persistence:** implements persistence using JPA or another specific technology.

These are logical layers in the example, not necessarily four separate processes or four servers. A Spring Boot application can package everything in a single process while maintaining these boundaries.

Suppose the application layer declares the `OrderRepository` port for saving orders, while the infrastructure layer provides the class implementing that port:

~~~java
// application/port/OrderRepository.java
public interface OrderRepository {
    void save(Order order);
}

// application/PlaceOrderUseCase.java
public interface PlaceOrderUseCase {
    void place(PlaceOrderCommand command);
}

// application/PlaceOrderService.java
@Service
public class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public void place(PlaceOrderCommand command) {
        Order order = Order.create(command.customerId(), command.items());
        orders.save(order);
    }
}

// infrastructure/persistence/JpaOrderRepository.java
@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;

    public JpaOrderRepository(SpringDataOrderJpaRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public void save(Order order) {
        jpa.save(OrderEntity.from(order));
    }
}
~~~

In this design, `PlaceOrderService` knows the `OrderRepository` interface, not the `JpaOrderRepository` class. The JPA adapter class knows the interface in order to implement it, as well as the types needed to map to the storage model. The source-code dependency graph can be depicted as follows:

~~~mermaid
flowchart LR
    P["presentation"] --> A["application"]
    A --> D["domain"]
    I["infrastructure.persistence"] --> A
    I --> D
~~~

When handling a request, the runtime call flow may go from the controller to `PlaceOrderService`, through the `OrderRepository` interface to the `JpaOrderRepository` object supplied by Spring, and then to the database. That call flow does not invert the source-code dependency graph. The application layer's source code still references only the interface at the application boundary; the adapter in infrastructure depends on that interface.

This is an important point when using dependency injection: Spring can instantiate and wire concrete objects at runtime, but injecting an object through a constructor does not remove type dependencies in source code. If `PlaceOrderService` imports `JpaOrderRepository` and declares a field of that concrete type, the application layer directly depends on infrastructure even though Spring still instantiates the object.

## 2. Distinguishing Direct and Transitive Dependencies

Suppose the graph contains the path:

~~~text
presentation → application → domain
~~~

`presentation` depends directly on `application`. Since `application` depends on `domain`, `presentation` has a **transitive dependency path** to `domain`. This path indicates that changes in the domain layer can indirectly affect the presentation layer via the application layer. It does not automatically mean presentation source code is allowed to reference every type in domain.

Three situations must be distinguished:

1. **A transitive path exists:** a controller calls a use case in `application`, and the use case uses `domain`. If the controller does not reference domain types, the controller has not created a direct source-code edge to `domain`.
2. **A contract leaks lower-layer types:** if a public use case method returns `Order` from `domain`, the controller must know the `Order` type to use the result. That creates a direct dependency from `presentation` to `domain`, even though the controller only calls a single `application` method.
3. **Dependencies propagated by build tools:** a library or module can appear on the classpath because another dependency declares it. Being able to import a type via the classpath does not mean the architecture permits the current layer to use that type.

Therefore, when evaluating a dependency, examine the module graph, source-code references, and types appearing in public APIs. Do not just look at whether the project compiles. A broad classpath can hide a dependency edge prohibited by architectural rules.

### 2.1. Closed and Open Layer Rules

Layer rules determine which direct edges are acceptable:

- With **closed layers**, a layer may only access the adjacent layer in the prescribed direction. For example, `presentation` calls `application`, and `application` works with `domain`. Presentation may not bypass the application layer to call the domain layer directly.
- With **open layers**, a layer may be allowed to bypass one or more intermediate layers in well-defined cases. For instance, a simple query flow might be permitted to read a domain data type without traversing the full orchestration chain, if the design accepts and explicitly documents that exception.

Neither open nor closed is universally right for every system. Closed layers keep orchestration flows consistent and reduce the chance of upper layers knowing too many underlying details, though they sometimes create low-value forwarding methods. Open layers can reduce intermediate layers, yet require clear specification of allowed access paths so they do not turn into arbitrary dependencies.

A practical rule for the ordering example is: `presentation` accesses only application contracts; `application` uses the domain model and ports it owns; `infrastructure` implements those ports. If a system chooses to let `presentation` access certain domain types directly, the exception should be stated explicitly and enforced with architecture tests.

### 2.2. Recognizing Dangerous Transitive Dependencies

Transitive dependencies become problematic when an intermediate layer's contract exposes too many details from a lower layer. For example, a controller directly receives a JPA `OrderEntity` or a use case returns `Page<OrderEntity>`. At that point, storage structures have crossed through the application boundary into presentation. Switching from JPA to another persistence mechanism could force changes in controllers and HTTP tests.

Leakage can be reduced by:

- Using commands, query results, or DTOs suited to the use case contract at the application boundary.
- Converting `OrderEntity` to a domain model or application result inside the persistence adapter.
- Keeping persistence framework types, connection details, and HTTP objects out of APIs of layers that do not own them.
- Explicitly declaring which modules may depend on which modules; avoid relying on transitive classpath dependencies as an implicit way to share types.

There is no need to mechanically create DTOs for every data type. Create boundary types when they protect a real contract: an API format needs stability, storage models may evolve independently, or callers should not know the internal rules of the called layer.

## 3. Dependency Cycles Between Layers

A graph has a **cycle** when starting from a component, following dependency edges can lead back to that same component. For two layers A and B, a cycle typically takes the form `A → B → A`.

For example, the application layer imports `JpaOrderRepository` to instantiate or call it directly, while `JpaOrderRepository` implements `OrderRepository` declared in the application layer:

~~~mermaid
flowchart LR
    A["application"] --> I["infrastructure.persistence"]
    I --> A
~~~

Application needs infrastructure to work, while infrastructure needs application to implement the contract. The two layers are locked together. Another example is `domain` importing a service from `application` while that service also uses domain types. In that case, the rule of inward-pointing dependencies is broken.

Cycles can appear at multiple levels:

- **Class level:** two classes reference each other.
- **Package level:** packages have mutual dependency paths, even if no single pair of classes forms the entire cycle.
- **Module level:** two build modules depend on each other. With separate Maven modules, dependency cycles typically prevent the reactor from determining a valid build order.
- **Runtime object level:** Spring beans with mutual constructor dependencies can cause a circular reference when initializing the application context.

These levels are related but not identical. A cycle between packages can compile if they belong to the same Java module, yet it still makes the architecture hard to understand. A circular dependency error when Spring creates beans signals that the object graph needs investigation; it does not by itself prove every package or module has a cycle. Conversely, two packages with mutual source-code dependencies might still not trigger a bean initialization cycle.

Do not infer an architectural cycle solely from runtime call order. A service can call an interface, an adapter implements that interface, and the adapter might emit an event handled by another component. Control flow can return to an earlier component during a business scenario while the source-code reference graph remains acyclic. When inspecting, state clearly whether you are examining the source-code reference graph, module graph, bean graph, or runtime call flow.

### 3.1. Why Do Cycles Cause Problems?

Cycles blur responsibility ownership. When A and B must compile or change together, it is hard to tell which component provides the stable contract. Testing a single layer in isolation also becomes harder because the remaining components must be constructed in a specific order or complex setup. When splitting modules, deploying independently, or swapping adapters, a cycle can force dragging the entire group of components along.

At the source-code level, cycles also cause small changes to propagate widely. For example, if a controller and a repository both depend directly on a JPA entity, a mapping or entity relationship change can affect HTTP communication. If the application layer depends on a concrete repository class, changing the repository constructor or configuration can impact business logic.

## 4. Detecting and Controlling Dependencies

Dependencies can be checked following a short workflow:

1. **Choose the level to control.** Decide whether rules apply to modules, packages, or classes. Do not claim "layers do not depend on each other" if only inter-module dependencies are actually checked.
2. **List direct edges.** Inspect type references, imports, inheritance, annotations, public method signatures, Spring configuration, and dependencies declared in Maven or Gradle.
3. **Trace transitive paths.** For each layer, find which other layers are reachable across one or more edges. Then check whether those paths expose inappropriate types or contracts at upper boundaries.
4. **Look for paths returning to the starting point.** If A reaches B and B has a path back to A, there is a cycle at the graph level under inspection. In large systems, grouping packages or modules in the same strongly connected component helps isolate the issue.
5. **Turn rules into tests.** Automated checks prevent a new import or dependency from accidentally breaking boundaries later.

The example below uses ArchUnit to prevent the domain layer from referencing outer layers. Adjust package names to match the project structure:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.example.orders")
class LayerDependencyTest {

    @ArchTest
    static final ArchRule domainDoesNotDependOnOuterLayers =
        noClasses().that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..presentation..",
                "..application..",
                "..infrastructure.."
            );

    @ArchTest
    static final ArchRule applicationDoesNotDependOnInfrastructure =
        noClasses().that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..infrastructure..");
}
~~~

The second rule prevents the application layer from referencing infrastructure directly. Meanwhile, infrastructure can still depend on interfaces in the application layer to implement ports. If the system uses open layers or has approved exceptions, express those exceptions in rules and architectural documentation instead of quietly loosening all packages.

Architecture tests do not replace design reviews. A rule can confirm there are no imports from `domain` to `infrastructure`, yet it cannot automatically judge whether an API leaks entities, schemas, or framework concepts across a boundary. Combine automated checks with reading public contracts and reviewing transitive dependency paths.

## 5. How to Break Cycles

When a cycle is detected, first identify which edge reverses the intended dependency direction. Do not rush to move all shared types into a `common` package; that approach usually just hides the dependency and creates a catch-all location holding unrelated concepts.

In the `application ↔ infrastructure.persistence` example, the standard fix is placing the interface at the inward boundary owned by the orchestrator, and having the infrastructure adapter implement that interface:

~~~mermaid
flowchart LR
    P["presentation"] --> A["application"]
    A --> R["OrderRepository port"]
    I["JpaOrderRepository adapter"] --> R
    A --> D["domain"]
    I --> D
~~~

After the change:

- `application` calls `OrderRepository`, the contract describing the order-saving capability the use case needs.
- `infrastructure.persistence` implements the contract with JPA and handles conversion between persistence entities and the appropriate model.
- Spring wires the implementation to the interface via configuration or component scanning.
- `application` does not need to know the adapter class name, repository annotations, or Spring Data APIs.

If the cycle stems from a misplaced data type, move ownership of that type to the appropriate layer or create a smaller boundary contract. For instance, the controller can accept `PlaceOrderRequest`, convert it to `PlaceOrderCommand`, and return `PlaceOrderResponse`; there is no need to return `OrderEntity` outward. If two packages genuinely share the same responsibility and always change together, consider organizing them in the same module or a more natural boundary instead of forcing an artificial layering line.

When components need to notify one another without direct references, domain events, application events, or message contracts can be used. Place contracts where ownership is clear, define who emits and who handles them, and accept asynchronous communication characteristics if a message broker is involved. Events are not a way to dodge all dependencies: an event carrying a JPA entity or adapter-internal type still leaks details across boundaries.

After fixing the issue, update architecture tests and related use case tests. Confirm that the orchestration layer still invokes the needed port, the adapter remains properly configured by Spring, and data maps accurately. If modules are split, re-check build dependencies to verify that inward modules no longer declare dependencies on infrastructure modules.

## 6. Common Scenarios

| Scenario | How to Read the Dependency | Recommended Approach |
|---|---|---|
| Controller calls `PlaceOrderUseCase` in `application` | Direct edge `presentation → application` | Matches the closed-layer rule in the example |
| Controller uses `Order` in signatures or result handling | Direct edge to `domain`, even though it went through `application` | Use application contracts/DTOs if rules prohibit layer skipping |
| Application calls a repository interface; JPA adapter implements it | `application` owns the contract; `infrastructure` depends on the contract | Keep the interface at the appropriate boundary and inject the implementation |
| Application imports `JpaOrderRepository` | Direct edge `application → infrastructure`; can form a cycle if the adapter also depends on `application` | Invert the dependency through a port/interface |
| Two modules declare dependencies on each other | Module-level cycle | Extract a contract, reassign ownership, or adjust module boundaries |
| Runtime callback returns to an earlier component | May be a runtime control loop, not necessarily a source-code reference cycle | Inspect call flow, bean graph, and source-code graph separately |

## 7. Balancing Control and Cost

Stricter dependency rules make boundaries easier to verify, yet the system may require additional commands, DTOs, adapters, or mapping steps. These artifacts are valuable when they protect contracts and allow parts to change independently. If they merely pass raw data untouched across multiple layers without guarding any boundary, revisit how layers are divided.

Conversely, letting every layer access every lower layer can make code shorter initially, but causes a layer to depend on more details than its responsibility warrants. In particular, letting an intermediate layer's public API expose persistence or framework types pushes change costs upward into outer layers.

When choosing rules, base them on concrete goals: which layer needs to change independently, which contracts need stability, which parts need isolated testing, and what benefit a layer-skipping exception provides. Keep the dependency graph acyclic at the chosen boundary level; allow transitive paths where appropriate for the design, while controlling direct edges and types exposed across contracts.

## 8. Self-Check Before Adding a Dependency

Before adding an import or dependency between two layers, ask yourself:

- Which contract does the current component need to know to fulfill its responsibility?
- Is the new dependency a direct edge at the class, package, or module level?
- Can you reach an unauthorized layer from the current layer by following other edges?
- Are framework, persistence, or external communication types being leaked through a public API?
- Does the new edge create a path back to the starting layer or introduce a cycle?
- Is this rule already captured in architecture tests or exception documentation?

If the answers show that one layer knows implementation details of another, consider narrowing the contract, moving the interface toward the side needing the capability, or adding an adapter at the boundary. The goal is to keep each layer depending only on the contracts needed for its responsibilities while maintaining a clear, verifiable graph.
