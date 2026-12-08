# Comparing layered, onion, and clean architecture by dependency direction

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module — **Learning to organize software with layered architecture**, in the **Architecture Selection and Evolution** chapter. Layered, Onion Architecture, and Clean Architecture all help organize software into bounded areas of responsibility. The difference that matters when choosing among them lies not in drawings of stacked layers or concentric circles, but in how each architecture directs **source-code dependencies** and shields business logic from external details.

All three approaches can use concepts such as presentation, application, domain, and infrastructure. However, they emphasize different rules. Traditional layered often organizes by technical responsibility and allows upper layers to depend on lower layers. Onion and Clean emphasize pointing dependencies inward toward the core; abstractions sit inside, while technical details on the outside implement those contracts. These are design models, not mandates on the number of processes, servers, or containers.

## 1. Distinguishing dependency direction from runtime call direction

Before comparing, we need to distinguish two kinds of arrows:

- **Source-code dependency:** which class or module needs to know the types/APIs of which other class or module in order to compile. If A imports or declares a type from B, we say A depends on B; the arrow points from A to B.
- **Runtime call direction:** which component actually calls which component during a single execution. The arrow points from caller to actual callee.

In designs that use interfaces, these two directions can differ. A use case invokes a method through a repository interface owned by application; the actual object receiving the call may be a JPA adapter in infrastructure. Application source code depends on the inner interface, whereas the runtime call is dispatched to the outer adapter object.

Do not look at a sequence diagram and draw conclusions about source-code dependency direction. Nor should you inspect imports alone to infer which concrete class Spring injects at runtime. When reviewing an architecture, inspect the dependency graph, runtime call flow, and object wiring separately.

## 2. Layered Architecture: organizing by responsibility layers

Layered Architecture divides an application into layers with distinct responsibilities. A common organization:

| Layer | Responsibility |
|---|---|
| Presentation | Receives requests from HTTP, UI, or other protocols; transforms results into responses |
| Application / Business | Orchestrates use cases, operation sequence, and transaction boundaries |
| Domain | Models business concepts, behaviors, and rules |
| Data access / Infrastructure | Accesses databases, filesystems, message brokers, or external services |

In traditional layered architecture, a common organization lets an upper layer call the layer immediately below it:

~~~mermaid
flowchart TD
    P[Presentation] --> A[Application / Business]
    A --> D[Domain]
    D --> R[Data access]
~~~

This diagram illustrates a layered variant with downward calls and dependencies. Some systems merge domain into the business layer; others have application services call domain and repositories. There is no fixed number of layers required for every application.

### Closed layering and open layering

With **closed layering**, a layer may only call the layer directly beneath it. For example, presentation calls application, application calls domain or persistence ports; presentation does not call persistence directly. This makes responsibility flows easy to trace and prevents layers from bypassing one another.

With **open layering**, a layer can call through one or more layers below it when justified. This is occasionally useful for simple queries or optimized read paths, but if allowed indiscriminately it creates layer bypasses: controllers calling DAOs directly, business modules accessing another module's tables directly, or rules getting duplicated across multiple places.

Closed/open layering governs access rules between layers. It does not by itself dictate whether all dependencies must point inward or outward. In a modern layered architecture, a team can still use dependency inversion so application defines repository interfaces and infrastructure implements them.

## 3. Onion Architecture: domain at the center

Onion Architecture places the domain model at the core and organizes areas of responsibility as surrounding rings. Inner rings do not depend on outer rings. Ring names and counts can vary by implementation, but the essential rule is that **dependencies point inward toward the domain core**.

A high-level representation:

~~~mermaid
flowchart TB
    subgraph OUT["Infrastructure and external interfaces"]
        subgraph APP["Application services"]
            subgraph DS["Domain services and domain model"]
                CORE["Entities and value objects"]
            end
        end
    end
~~~

In this model:

- **Domain model** holds entities, value objects, and business invariants.
- **Domain services** express business behaviors that do not naturally belong to a specific entity.
- **Application services** orchestrate use cases, working with the domain and necessary abstractions.
- **Infrastructure and UI** provide integration with databases, web frameworks, message brokers, and external services.

Outer rings are permitted to know and use inner abstractions. The domain core does not need to import Spring, JPA, HTTP clients, or database names. When the domain needs to persist an aggregate, the persistence contract is placed inward according to domain/application needs; an adapter in the outer ring implements that contract.

Onion emphasizes protecting the domain from technical details and making the domain independently testable. It does not mean every use-case orchestration rule must live in entities. Application services still hold the orchestration role; the domain model keeps business behaviors and invariants.

## 4. Clean Architecture: use case boundaries and the Dependency Rule

Clean Architecture also organizes concentric rings and requires source-code dependencies to point inward. A common breakdown:

~~~mermaid
flowchart TB
    subgraph F["Frameworks and Drivers"]
        subgraph IA["Interface Adapters"]
            subgraph UC["Use Cases"]
                E["Entities"]
            end
        end
    end
~~~

The areas represent:

- **Entities:** enterprise-wide or domain business rules that can be used across multiple use cases.
- **Use Cases:** application-specific rules; describe what the application does to achieve a goal, orchestrate entities, and define necessary boundaries.
- **Interface Adapters:** convert data between external protocols and the types needed by use cases/entities. Controllers, presenters, gateways, or repository adapters typically live here.
- **Frameworks and Drivers:** web frameworks, ORMs, database drivers, message brokers, and concrete technologies.

Clean Architecture emphasizes the **Dependency Rule**: source code in an outer ring may depend on inner rings; inner rings must not know the names or details of outer rings. When a use case needs to persist data, it defines an output port or required interface. An outer gateway/repository adapter implements that interface.

Use case boundaries are often expressed through input boundaries and output boundaries. The controller converts a request into input data and calls an input port. The use case executes the work and sends output data through an output port; a presenter transforms that data into an appropriate response. Concrete organization can be leaner, yet the aim remains keeping use cases free of direct dependencies on HTTP responses, ORM entities, or frameworks.

Clean Architecture tends to specify use-case boundaries and data flows more explicitly. Still, you do not need separate interfaces and classes for every operation if they bring no value. Use a boundary when it protects a meaningful contract or reason to change.

## 5. Comparing by dependency direction

| Perspective | Traditional Layered | Onion Architecture | Clean Architecture |
|---|---|---|---|
| Primary organization | Layers by technical responsibility | Rings around the domain core | Rings by entities, use cases, adapters, and frameworks |
| Typical dependency direction | Generally top layer down to lower layers | From outer rings inward toward the domain core | From outer rings inward toward use cases/entities |
| Main focus | Dividing responsibilities and layer access order | Protecting the domain model from external details | Protecting use cases and entities via the Dependency Rule |
| Persistence abstraction | May live in the data layer in simple variants; can be inverted in modern layered | Defined inward, with adapters on the outside | Use cases or inner layers define ports; gateways sit outside |
| Interface boundary | Controllers/services per layer breakdown | UI as outer ring | Controllers, presenters, gateways as interface adapters |
| Key design question | Which layer may call which layer? | Is the domain driven by external details? | Are use cases independent of frameworks and delivery mechanisms? |

Do not treat this table as three rigid recipes. Layered can apply dependency inversion; Onion and Clean are also frequently implemented using packages or layers with names similar to layered. The primary difference is which dependency rules are emphasized and how domain/use-case boundaries are made explicit.

### Visualizing the dependency graph

In a simple traditional layered setup, source code may depend in this direction:

~~~mermaid
flowchart TD
    P[Presentation] --> A[Application]
    A --> D[Domain]
    A --> I[Persistence implementation]
~~~

In an inward-pointing design, application defines ports and adapters depend on those ports:

~~~mermaid
flowchart TD
    C[Controller / Adapter] --> U[Use case interface]
    S[Use case implementation] --> D[Domain]
    S --> R[Repository port]
    A[Repository adapter] --> R
    A --> DB[(Database)]
~~~

In the second diagram, the repository adapter lives in infrastructure, yet its source code depends on the inner port in order to implement it. The use case calls the repository via the port; the adapter object is wired at the composition root. Therefore, source dependencies can point inward while the runtime call from the use case to the adapter object goes outward.

## 6. Java/Spring example: one use case, three perspectives

Suppose an application needs to place an order. The use case must create a valid aggregate and save the order. The contracts can be defined as follows:

~~~java
public interface PlaceOrderUseCase {
    PlaceOrderResult handle(PlaceOrderCommand command);
}

public interface OrderRepository {
    OrderId save(Order order);
}
~~~

The application service implements the use case:

~~~java
public class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        Order order = Order.place(command.customerId(), command.lines());
        OrderId id = orders.save(order);
        return new PlaceOrderResult(id.value());
    }
}
~~~

Persistence adapter in infrastructure:

~~~java
@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;

    public JpaOrderRepository(SpringDataOrderJpaRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public OrderId save(Order order) {
        OrderEntity entity = OrderEntity.fromDomain(order);
        OrderEntity saved = jpa.save(entity);
        return new OrderId(saved.getId());
    }
}
~~~

The controller receives the request and invokes the use case:

~~~java
@RestController
public class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping("/orders")
    public ResponseEntity<OrderResponse> place(
            @RequestBody PlaceOrderRequest request) {
        PlaceOrderResult result =
                placeOrder.handle(request.toCommand());
        return ResponseEntity.status(201)
                .body(OrderResponse.from(result));
    }
}
~~~

In this example, three distinct relationships can be read:

1. **Source dependency:** controller depends on `PlaceOrderUseCase`; `PlaceOrderService` implements that interface; `PlaceOrderService` depends on `OrderRepository`; `JpaOrderRepository` implements `OrderRepository`.
2. **Runtime call:** controller calls the `PlaceOrderService` object; the service calls `save` on the `OrderRepository` reference; the actual object receiving the call is `JpaOrderRepository` if Spring injected that bean.
3. **Data flow:** the request DTO is converted into a command; the command creates an `Order`; `Order` is converted into `OrderEntity` inside the adapter; the saved result is turned into an `OrderId` and then a response.

In Spring, constructor injection and bean configuration are one way of wiring implementations. If multiple beans implement the same interface, selection must be explicitly configured using qualifiers, primary annotations, or bean configuration. Dependency injection does not invert source dependencies by itself; placing the interface inward and having the outer adapter implement it creates the desired dependency direction.

## 7. Choosing an architecture by scale and needs

### When simple layered is enough

Layered can fit when the application is small, business logic is not yet complex, the team needs a straightforward structure, and most changes happen within the same scope. Layers can still use repository abstractions if persistence swaps or testability are needed. There is no need to construct many rings, ports, and presenters just to follow a template.

### When Onion helps

Onion is worth considering when the domain has many rules, lifecycles, and invariants to protect; multiple use cases share the domain model; or frameworks/persistence are likely to change. Placing the domain at the center reduces the impact of external technology and enables independent business testing.

### When Clean helps

Clean is useful when use cases have clear boundaries, the application has multiple communication channels (REST, CLI, message consumer, batch), or input/output contracts must stay clearly separated from frameworks. It helps clarify who calls each use case, which ports the use case needs, and how data crosses boundaries.

### Factors to consider

| Criterion | Question when choosing |
|---|---|
| Business complexity | Are there many invariants and domain behaviors to protect? |
| Number of entry points | Do multiple controllers, consumers, batches, or UIs call the same use cases? |
| Infrastructure volatility | Is the database, framework, or provider significantly likely to change? |
| Testing | Do domain/use cases need to be tested without starting a framework or database? |
| Team capacity | Does the team have the capacity to maintain abstractions, module boundaries, and architecture rules? |
| Organizational overhead | Do the number of interfaces, mappers, and modules solve real problems? |
| Deployment structure | Does the application run in one process or multiple services? This is a separate deployment decision, not directly derived from layered/onion/clean. |

A system does not have to choose a single architectural label for every module. You can use a layered package structure, apply Clean's dependency rule for use cases, and keep the domain core following Onion principles. What to avoid is mixing conflicting rules without clearly defining which module follows which rules.

## 8. Common misconceptions

- **Assuming layered always depends top-down:** that is a common variant; modern layered can invert dependencies using ports and adapters.
- **Assuming Onion and Clean are completely synonymous:** they share an inward dependency direction, yet differ in how they emphasize the domain core, use-case boundaries, and interface adapters.
- **Assuming the domain must contain all business logic:** the domain holds rules and invariants; application still orchestrates use cases and external effects.
- **Assuming rings equate to deployment tiers:** rings are logical zones; they can coexist in one JVM or be distributed according to separate deployment needs.
- **Assuming every interface must live in the domain:** place abstractions where contract ownership belongs; ports can live in application or domain depending on semantics.
- **Assuming dependency injection automatically makes source dependencies point inward:** the container only supplies objects; dependency direction is determined by the types referenced in source code.
- **Creating too many abstractions:** interfaces and mappers are only useful when they protect a boundary, express a contract, or support a concrete change/testing need.

## 9. How to evaluate and evolve from layered

When a layered application starts becoming hard to change, you do not need to rewrite the whole architecture at once. Evaluate one boundary at a time:

1. Identify which domain rules or use cases directly depend on frameworks, ORMs, or persistence classes.
2. Identify the contracts application/domain actually need, such as a repository port, clock, payment gateway, or notification sender.
3. Place the abstraction on the side that owns the need; move technical implementations to an outer adapter.
4. Replace direct calls with constructor injection and wire adapters at the composition root.
5. Convert DTOs/persistence entities at boundaries so internal models are not dictated by schemas or protocols.
6. Add architecture tests to verify dependency direction, unit tests for domain/use cases, and integration tests for adapters.
7. Evolve one use case or module at a time, measuring whether abstractions make the design easier to change.

For example, an application may initially have an `ApplicationService` importing a `JpaRepository` directly. You can begin by defining a repository interface tailored to the use case's needs, having the JPA adapter implement it, and injecting it via constructor. Domain/use cases are tested with fake repositories; adapters are tested separately against a test database. This is an evolutionary step via dependency inversion without changing how the application is packaged or deployed.

## 10. Dependency direction review checklist

When selecting or reviewing layered, onion, or clean, ask yourself:

- Does each layer/ring have a clear responsibility?
- Does inner source code import frameworks, ORMs, or external adapters?
- Are repository/gateway contracts placed where the need is owned, or placed by technology location?
- Do adapters implement contracts and get wired at the composition root?
- Do controllers depend on use case boundaries rather than orchestrating domain and persistence themselves?
- Does the domain protect invariants without knowing about HTTP or the database?
- Is runtime call flow distinguished from the source dependency graph?
- Are DTOs, domain models, and persistence models collapsed into a single type merely for convenience?
- Are dependency rules automatically verified and explainable to the team?
- Is the complexity of abstractions proportional to change and testing needs?

Layered, Onion, and Clean can all support a maintainable application when responsibility boundaries and dependency directions are clearly defined. Layered provides an approachable split of responsibilities; Onion emphasizes the domain core; Clean clarifies use cases and interface adapters. When choosing, examine business complexity, how infrastructure changes, which boundaries require control, and maintenance costs. Do not choose merely by architecture name or diagram shape; choose dependency rules that your team can enforce and verify in the actual system.
