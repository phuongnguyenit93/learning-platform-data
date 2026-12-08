# Breaking Circular Dependencies by Adjusting Responsibilities and Ownership

Circular dependencies occur when two or more packages, modules, or components must know about one another in a cycle. For example, Application depends on Infrastructure to use a repository, while Infrastructure imports Application to call a service. Such cycles erode layer boundaries: changes on one side easily ripple to the other, independent testing becomes difficult, and system builds or startup can become complicated.

A sustainable way to break circular dependencies is to re-examine responsibilities and ownership: which component actually needs the capability, who should own the contract, and which implementation should depend on that contract. Sometimes dependency direction must be inverted with an interface/port; sometimes a shared concept with stable semantics should be extracted; and sometimes a responsibility must be moved to the module that owns it.

In the **Learning Software Organization with Layered Architecture** module, breaking cycles keeps dependency direction sound across Presentation, Application, Domain, and Data Access/Infrastructure. The goal is to clarify ownership and bound change impact—not merely to silence build tool errors.

## 1. What is a circular dependency?

A circular dependency occurs when there is a path from component A through other components and back to A. For example:

~~~mermaid
flowchart LR
    A[Application] --> I[Infrastructure]
    I --> A
~~~

At the package level, you may see a cycle:

- Package `application.order` imports classes in `infrastructure.persistence`.
- Package `infrastructure.persistence` imports use cases or services in `application.order`.
- The two packages cannot change independently; some module setups will not even compile if split into separate build modules.

Cycles can also appear at the module level:

~~~mermaid
flowchart LR
    M1[orders-application] --> M2[orders-persistence]
    M2 --> M3[orders-api]
    M3 --> M1
~~~

Distinguish source code dependencies from runtime call flows. An Application service calling a repository interface while an Infrastructure adapter implements that interface is a valid design: Infrastructure source code depends on a contract owned by Application, whereas the runtime call flows from Application through the interface to the adapter. That is not a source-code dependency cycle.

Additionally, Spring can encounter a circular bean dependency when bean A requires bean B and bean B requires bean A during initialization. This is an issue in the runtime object graph—related to, yet not identical with, package/module dependencies. Fixing it by enabling circular reference handling or using lazy injection can get the application to boot, but it often masks intertwined responsibilities. Look for the design root cause before picking a configuration workaround.

## 2. Why do circular dependencies make a system hard to change?

A cycle typically causes several problems:

- **Unclear ownership:** two modules both define or mutate the same concept, with no single party ultimately responsible.
- **Cascading changes:** modifying a DTO, interface, or entity forces multiple modules to update simultaneously.
- **Hard to test in isolation:** testing one package requires standing up components from the other side.
- **Hard to reuse:** reusing a module elsewhere pulls along the reverse-dependent modules as well.
- **Coupled builds and deployments:** modules cannot be built independently or must be built as a large group.
- **Hard-to-follow control flow:** readers must trace across multiple layers to see who owns rules and who only provides technical mechanics.

Not every bidirectional link at runtime is a bug. Two objects can hold references to each other when the domain model requires it. However, source-code dependencies between layers or modules must be strictly controlled. In particular, Domain should not import Presentation or Infrastructure merely to invoke a technical utility.

## 3. Finding cycles before fixing them

Do not start by moving files into another package by intuition. First identify the nodes and edges in the dependency graph:

- Nodes can be packages, build modules, services, or beans.
- Edge `A -> B` means A needs to know the source code or contract of B.
- A cycle is a path that returns to the starting node.

You can use your IDE, dependency analysis tools, Gradle/Maven dependency reports, or architecture verification tools like ArchUnit to find links. During analysis, classify each edge:

| Dependency type | Example | Question to ask |
|---|---|---|
| Data type | Application imports JPA entity | Which layer's semantics does this type belong to? |
| Service call | Infrastructure directly calls Application service | Is a port or event needed? |
| Repository | Application depends on Spring Data interface | Is Application aware of the storage framework? |
| DTO | Two layers share a composite DTO | Does this contract serve the protocol or the use case? |
| Utility | Two modules import the same helper | Does the helper have stable meaning and a clear owner? |

For example, the graph might look like:

~~~text
application.order
  -> infrastructure.persistence
  -> domain.order

infrastructure.persistence
  -> application.order
  -> domain.order
~~~

Here, `application.order` needs the JPA repository to save orders, while the persistence adapter needs `application.order` to fetch command types or call a service. Both directions can be resolved by placing contracts on the proper owning side.

When a cycle spans multiple modules, look for strongly connected components (SCCs): groups of nodes where every node has a path to every other node. A multi-module SCC usually signals the need to review module boundaries or contract ownership. You do not necessarily have to cut every edge in the SCC; start with the edge whose direction is most clearly wrong.

## 4. Placing the contract on the side that needs the capability

A common way to break a cycle is to let the side needing a capability define the interface, while the side providing that capability implements it.

Initial example with a reverse dependency:

~~~java
// Application directly calls Infrastructure implementation
public class PlaceOrderService {
    private final JpaOrderRepositoryAdapter repository;

    public PlaceOrderService(JpaOrderRepositoryAdapter repository) {
        this.repository = repository;
    }
}
~~~

If the adapter also imports Application to use commands or call services, the two modules are locked together.

Switch to an Application-owned port:

~~~java
package com.example.shop.application.port;

public interface OrderStore {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

The Application service depends only on the contract:

~~~java
package com.example.shop.application.order;

public class PlaceOrderService {
    private final OrderStore orders;

    public PlaceOrderService(OrderStore orders) {
        this.orders = orders;
    }

    public OrderId place(PlaceOrderCommand command) {
        Order order = Order.place(
                command.customerId(),
                command.productId(),
                command.quantity()
        );
        orders.save(order);
        return order.getId();
    }
}
~~~

Infrastructure depends on the port to implement it:

~~~java
package com.example.shop.infrastructure.persistence;

@Repository
public class JpaOrderStoreAdapter implements OrderStore {
    private final SpringDataOrderRepository jpa;

    public JpaOrderStoreAdapter(SpringDataOrderRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpa.findById(id.value())
                .map(OrderJpaEntity::toDomain);
    }

    @Override
    public void save(Order order) {
        jpa.save(OrderJpaEntity.fromDomain(order));
    }
}
~~~

Dependency graph after the change:

~~~mermaid
flowchart LR
    A[Application]
    P[OrderStore port]
    I[Infrastructure adapter]
    D[Domain]
    A --> P
    A --> D
    I --> P
    I --> D
~~~

Both Application and Infrastructure know the `OrderStore` contract; Infrastructure knows the Domain model it must map. Application does not need to import `JpaOrderStoreAdapter` or Spring Data. At runtime, dependency injection provides the appropriate adapter.

Ports should express use case needs rather than copying library interfaces verbatim. If an interface exposes types like `EntityManager`, `JpaRepository`, or Spring Data `Page`, framework details are still leaking into higher layers.

## 5. Moving data types back to their rightful owners

A cycle often persists because two modules share a type without agreeing on who owns it. For example, Application defines `OrderRequest`, and Infrastructure imports it to construct entities; meanwhile Application imports entities to execute use cases.

Separate types by semantics:

- Presentation owns HTTP request/response DTOs.
- Application owns use case commands, queries, input/output models, and ports.
- Domain owns entities, value objects, and domain rules.
- Infrastructure owns JPA entities, technical projections, and external client types.

Example:

~~~java
// Presentation: describes JSON sent by the client
public record PlaceOrderRequest(
        UUID productId,
        int quantity
) {}

// Application: describes the intent of the use case
public record PlaceOrderCommand(
        CustomerId customerId,
        ProductId productId,
        Quantity quantity
) {}

// Domain: represents a business concept
public record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}

// Infrastructure: storage structure, condensed example
@Entity
public class OrderJpaEntity {
    @Id
    private UUID id;

    private UUID customerId;
    private UUID productId;
    private int quantity;
}
~~~

Presentation maps requests into commands. Application uses commands to invoke Domain. Infrastructure adapters translate between Domain and JPA entities. Having mapping at boundaries is not a sign of bad architecture; it is how each layer keeps representations aligned with its responsibilities.

Do not create a `common` module to hold every DTO and entity solely to break a cycle. If `common` imports Application or Infrastructure, the cycle has only been relocated. If `common` holds types without stable shared semantics, it turns into a dependency magnet.

## 6. Extracting a shared abstraction when semantics are truly shared

Sometimes two modules depend on each other because both genuinely need an independent concept—such as `Money`, `Currency`, or a shared identifier within the same domain. You can extract that concept into a smaller module with clear ownership that has no reverse dependencies on the original two modules.

~~~mermaid
flowchart TD
    A[Orders]
    B[Billing]
    S[Shared Domain Types]
    A --> S
    B --> S
~~~

This approach fits when the new module holds a small, stable set of independently meaningful types. Do not move orchestration logic from Orders or Billing into Shared simply to remove cycles from the graph. A shared module must have a narrow API, compatibility rules, and an explicit owner.

If a concept makes sense only inside one bounded context, you do not have to share a single class across contexts. Each context can own its own type and map at the boundary. Two types with the same name or structure do not necessarily represent the same contract.

## 7. Decoupling bidirectional communication with events or a mediator when appropriate

Another cycle appears when two modules call each other's services directly. For instance, `OrderService` calls `BillingService` to charge payment, while `BillingService` calls `OrderService` to update order status.

Before switching to events, determine whether the two steps truly require synchronous calls. If Billing only needs to notify that payment was confirmed, it can publish an event; Orders handles that event via an Orders-owned handler.

~~~mermaid
flowchart LR
    O[Orders] -->|PaymentRequested| E[Event channel]
    E --> B[Billing]
    B -->|PaymentAuthorized| E
    E --> H[Orders event handler]
    H --> O
~~~

Events remove direct dependencies between two modules, but introduce new requirements: event schemas, versioning, duplicate handling, ordering, retries, and eventual consistency. If an immediate result is required, use a port on the caller side and an adapter on the integration side. Events are not the default fix for every cycle.

A mediator or application orchestrator can also coordinate multiple modules without letting them call each other directly. However, a mediator must have a clear responsibility and should not become a central service holding all business logic across modules.

## 8. Adjusting responsibilities rather than merely moving interfaces

Some cycles arise because one module is doing work that belongs to another module. For example:

- Infrastructure calls Application to ask Application to convert JPA entities itself.
- Domain calls an email-sending service because the business requires notifications.
- Presentation accesses a repository because Application lacks the needed use case.
- A reporting module calls back into the orders module to fetch internal data instead of using a query contract.

Move responsibilities back to the right layer:

| Misplaced responsibility | Adjustment |
|---|---|
| Application knows JPA entities and Spring repositories | Put ports and use case data types in Application; Infrastructure adapters map them |
| Domain sends emails or makes HTTP calls | Domain expresses events/intent; Application orchestrates, Infrastructure executes |
| Presentation accesses the database directly | Create a use case/query port in Application |
| Infrastructure calls back into controllers or application services | Have adapters implement ports, or emit events for the appropriate use case to handle |
| Shared module holds module-specific logic for many modules | Return logic to owning modules; keep only genuinely shared types |

If you only move an interface while still letting a lower layer decide business rules, import cycles may vanish, yet ownership remains wrong. Check interface location, data types used by the interface, and where behavior decisions are made.

## 9. Distinguishing module cycles from circular beans in Spring

Spring reports bean creation errors when A depends on B and B depends on A via constructor injection. For example:

~~~java
@Service
public class OrderService {
    public OrderService(BillingService billing) {}
}

@Service
public class BillingService {
    public BillingService(OrderService orders) {}
}
~~~

Both beans require each other for instantiation, so the container cannot construct one completely before the other under normal initialization.

Better fixes usually adjust responsibilities:

- Extract a third application service for the use case orchestrating both operations.
- Define a port on the side needing the capability and have an adapter provide it.
- Use events if synchronous feedback is unnecessary.
- Extract shared logic into a small, independently meaningful component.

Using `@Lazy` or setter injection can sometimes defer reference resolution, but does not eliminate coupling. Use them only for specific lifecycle reasons whose impact is understood. Do not enable global circular references just to hide a design cycle.

## 10. Incremental refactoring workflow in an existing system

Breaking circular dependencies in a running system requires preserving behavior and minimizing risk. You can proceed step by step:

1. **Record the cycle:** identify participating packages/modules/beans and the imports or calls forming the loop.
2. **Define the target:** choose the desired dependency direction based on layer responsibilities.
3. **Identify contract ownership:** decide whether interfaces and data types belong to Application, Domain, Presentation, or an external provider.
4. **Create a narrow abstraction:** define a port or query contract containing only the capabilities actually needed.
5. **Write an adapter:** move the current implementation into an adapter depending on the port and mapping types at the boundary.
6. **Migrate callers:** replace concrete class dependencies with the interface using constructor injection.
7. **Remove old dependency paths:** remove obsolete imports, forwarding methods, and shared types.
8. **Re-check the graph:** verify the cycle is gone at package/module/bean levels without introducing a new cycle.
9. **Run appropriate tests:** use case unit tests, adapter integration tests, and critical flow tests.
10. **Roll out in small slices:** if changes are broad, keep temporary compatibility steps and remove old adapters once all callers migrate.

A good refactoring can adjust packages or modules across several small commits. Avoid moving and renaming large numbers of files simultaneously if doing so makes it difficult to pinpoint which change caused an error.

## 11. Enforcing dependency direction with architecture tests

After breaking a cycle, prevent it from returning. You can use ArchUnit to verify that the Domain package does not depend on Presentation or Infrastructure:

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class LayerRulesTest {

    @ArchTest
    static final ArchRule domainDoesNotDependOnInfrastructure =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..infrastructure..");

    @ArchTest
    static final ArchRule applicationDoesNotDependOnInfrastructure =
            noClasses()
                    .that().resideInAPackage("..application..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..infrastructure..");

    @ArchTest
    static final ArchRule domainDoesNotDependOnPresentation =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAPackage("..presentation..");
}
~~~

Rules must match the project's real package layout. When using separate build modules, Gradle/Maven can also prevent modules from declaring reverse dependencies. Architecture tests do not replace design reviews, but they turn key rules into automated checks.

Also verify the Spring context dependency graph if the application has many beans. A context startup test helps catch circular bean dependencies, though it does not replace source dependency checks across packages/modules.

## 12. Common mistakes when breaking circular dependencies

| Approach | Why it falls short | Better approach |
|---|---|---|
| Moving interfaces into a `common` package arbitrarily | Fails to establish ownership and can introduce new coupling | Place ports on the side needing the capability; extract shared types only when independently meaningful |
| Using `@Lazy` to make Spring boot | Masks circular bean references without fixing responsibilities | Separate orchestration, ports, or events |
| Creating a `Shared` module holding everything | `Shared` turns into a dependency bottleneck | Keep modules small, stable, and explicitly owned |
| Moving classes across packages while keeping the same imports | Dependency graph remains unchanged | Check dependency edges after every step |
| Using events for every call | Adds eventual consistency and unnecessary operational complexity | Choose events when asynchronous communication fits the business |
| Creating an interface for every class | Adds abstraction without solving ownership | Create interfaces where boundaries, substitutability, or real testing needs exist |
| Deleting an edge while dropping behavior | System builds, yet use cases become incomplete | Write behavioral tests before and after refactoring |

## 13. Post-refactoring verification checklist

After making changes, verify:

1. Package/module graphs contain no cycles across chosen boundaries.
2. Domain does not import Presentation, Infrastructure, or technical frameworks.
3. Application depends on ports/contracts instead of concrete adapters.
4. Infrastructure implements contracts and keeps technical mappings internal.
5. Presentation calls use cases and does not access persistence directly.
6. No new `common` module holds unowned responsibilities.
7. Spring context boots without circular bean workarounds.
8. Unit tests, integration tests, and architecture tests validate the right boundaries.
9. Business behavior before and after refactoring remains equivalent.
10. Temporary abstractions or transitional adapters are scheduled for removal.

Breaking circular dependencies by adjusting responsibilities and ownership is a design activity, not merely an import-editing exercise. When contracts sit where their semantics belong, higher layers depend on abstractions, and technical layers implement those abstractions, the system can maintain clear dependency direction. Incremental refactoring combined with architecture tests eliminates cycles while preserving the behavior of the existing system.
