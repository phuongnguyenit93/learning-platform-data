# Top-Down Direct Dependencies in Traditional Layered Architecture

This lesson belongs to the **Dependency Organization and Application Composition** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, in the **Learning Software Organization with Layered Architecture** curriculum. Layered architecture divides software into groups of responsibilities at different levels of abstraction. In the traditional organization, code in a higher layer typically references lower layers directly to use services provided by the layers below. This dependency direction creates an easy-to-read order: the presentation layer calls the application/business layer, and the application layer uses the business model and data access components.

"Top-down dependency" describes the relationship between source code and the data types a layer knows about. It is related to the call flow when the program runs, though the two concepts are not entirely identical. Having Spring inject an implementation via constructor also does not automatically reverse the source-code dependency direction; where the interface is declared determines which module must depend on which module.

After this lesson, you will be able to read the dependency diagram of a traditional layered application, distinguish compile-time dependencies from runtime calls, explain closed and open layer rules, and recognize the benefits as well as costs of having upper layers depend directly on lower layers.

## 1. What Does Top-Down Dependency Mean?

Suppose an application is organized into logical layers: presentation, application, domain, and data access. Each layer provides a set of responsibilities to the layer above it. In traditional layering, an upper layer may import types, invoke methods, or hold references to components in lower layers.

For example, `OrderController` calls `PlaceOrderService`; `PlaceOrderService` calls domain objects and a data access component such as `OrderDao`. These source-code relationships can be represented as follows:

```mermaid
flowchart TD
    P["Presentation\nOrderController"]
    A["Application\nPlaceOrderService"]
    D["Domain\nOrder and business rules"]
    DA["Data access\nOrderDao / JdbcOrderDao"]
    DB[(Database)]
    P --> A
    A --> D
    A --> DA
    DA --> DB
```

In this diagram, arrows indicate that **code at the arrow tail depends on code at the arrow head**. Application may depend simultaneously on domain and data access because it orchestrates the use case: invoking business rules, loading required data, and saving results. Domain does not need to know about controllers, Spring MVC, or JDBC. Data access does not need to call back up to the controller to complete a query.

This is one specific way of organizing, not a rule that every system must have exactly four layers or follow the exact diagram above. A simple application may merge application and domain; other systems may add integration or service layers. What must be preserved is that each layer's responsibilities and dependency rules are clearly described.

## 2. Distinguishing Source-Code Dependency from Runtime Call Flow

The two perspectives often align in direction, yet answer two different questions.

**Source-code dependency (compile-time dependency)** occurs when one module or package needs to know types from another module/package to compile. For example, `PlaceOrderService` imports `OrderDao` and calls `orderDao.insert(...)`; thus application code depends on the `OrderDao` type. Changing this interface signature may require application to be recompiled.

**Runtime call flow** describes which object invokes methods on which object during an execution. On an incoming request, the controller calls the application service; the service calls the DAO; the DAO sends SQL to the database. Results typically travel back along the return path.

A source-code dependency diagram might look like this:

```mermaid
flowchart LR
    Controller["presentation module"] --> Application["application module"]
    Application --> Domain["domain module"]
    Application --> DataAccessApi["data-access API"]
    JdbcAdapter["data-access JDBC adapter"] --> DataAccessApi
```

The runtime diagram for the same example might be:

```mermaid
sequenceDiagram
    participant Browser as Browser
    participant C as OrderController
    participant S as PlaceOrderService
    participant D as Order domain object
    participant DAO as JdbcOrderDao
    participant DB as Database
    Browser->>C: HTTP request
    C->>S: execute(command)
    S->>D: validate rules and create order
    S->>DAO: insert(order)
    DAO->>DB: INSERT / UPDATE
    DB-->>DAO: save result
    DAO-->>S: operation result
    S-->>C: PlaceOrderResult
    C-->>Browser: HTTP response
```

The first diagram shows which code needs to know the types of which code. The second shows which objects interact during a run. Do not infer every dependency solely from a runtime trace: a component may be invoked through an interface, callback, or event, and source-code dependency depends on where the contract is declared.

## 3. Java/Spring Example with Direct Dependency Down to the Data Access Layer

A traditional implementation lets the application service depend directly on a data access interface declared in the data access package/module. Spring supplies the concrete implementation at application startup.

```java
// package com.example.orders.dataaccess
public record OrderData(UUID id, UUID customerId, String status) {}

public interface OrderDao {
    void insert(OrderData order);
    Optional<OrderData> findById(UUID id);
}
```

```java
// package com.example.orders.application
@Service
public class PlaceOrderService {
    private final OrderDao orders;

    public PlaceOrderService(OrderDao orders) {
        this.orders = orders;
    }

    @Transactional
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        var order = Order.place(command.customerId(), command.items());
        if (order instanceof Order.Creation.Rejected rejected) {
            return new PlaceOrderResult.Rejected(rejected.reason());
        }

        var created = ((Order.Creation.Accepted) order).order();
        orders.insert(new OrderData(
                created.id(), created.customerId(), created.status().name()));
        return new PlaceOrderResult.Created(created.id());
    }
}
```

```java
// package com.example.orders.dataaccess.jdbc
@Repository
public class JdbcOrderDao implements OrderDao {
    private final JdbcTemplate jdbc;

    public JdbcOrderDao(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void insert(OrderData order) {
        jdbc.update(
                "insert into orders (id, customer_id, status) values (?, ?, ?)",
                order.id(), order.customerId(), order.status());
    }

    @Override
    public Optional<OrderData> findById(UUID id) {
        // Query execution and row mapping to OrderData are omitted.
        return findOrderRow(id);
    }
}
```

The domain, command, result types, and query logic in the example are omitted. `OrderData` is a data type of the data access layer; application converts the domain result into this type before calling the DAO. Because `OrderDao` and `OrderData` are declared on the data access side, application imports those types and has a source-code dependency down to the data access layer. `JdbcOrderDao` implements the interface and is discovered by Spring via `@Repository`. Constructor injection allows the service to receive an implementation without creating `new JdbcOrderDao(...)` itself.

When a request runs, Spring injects `JdbcOrderDao` into `PlaceOrderService`; the service calls `insert`; the DAO uses `JdbcTemplate` to send the SQL statement. This is a top-down dependency at the contract level, even though the concrete object is assembled by the container.

### The Composition Root Assembles Components

An application typically has an initialization or configuration point where the framework discovers beans, reads configuration, and builds the object graph. This is the application's *composition root*. In Spring Boot, component scanning and auto-configuration often handle much of the wiring; explicit configuration can use `@Configuration` and `@Bean`.

The composition root needs to know concrete implementations and configuration to create a runnable application. It is normal for it to depend on multiple modules because its job is precisely assembly. Every layer should not instantiate lower-layer implementations on its own, because configuration, lifecycle, and component replacement would then be scattered across the codebase.

## 4. Closed and Open Layers in Top-Down Dependencies

In layered architecture, the team needs to decide whether an upper layer is allowed to skip intermediate layers.

### Closed Layering

Under the closed-layer rule, a layer may only call the layer immediately below it. For example, in a three-layer model `Presentation -> Business -> Data Access`, presentation only calls business; it does not call the DAO directly. If presentation needs data, business provides an appropriate use case or query.

When splitting business into application orchestration and domain model, it is necessary to define clearly which layer is a neighbor of which. A design may allow application to call domain and data access while domain remains independent of persistence. One should not deduce that domain must call the DAO just to form a four-layer chain.

The benefit is that intermediate layers preserve their roles of orchestration, authorization checks, data transformation, and rule enforcement. The drawback is that numerous pass-through calls or data-forwarding classes may arise if boundaries are sliced too finely.

### Open Layering

Under the open-layer rule, a layer is permitted to call any lower layer if needed. Presentation may call a query service in a lower layer without passing through every intermediate layer; or application may call data access directly rather than forcing every operation through a domain service.

This can reduce unnecessary pass-through classes, but it also increases the risk of bypassing intermediate layer responsibilities. For instance, if controllers access DAOs directly, different endpoints might handle authorization checks, transactions, or mapping inconsistently.

### Mixed Rules

It is not necessary to pick one mode for the entire system. A team can enforce a closed rule between presentation and application so every interaction passes through a use case, while allowing application to access data access alongside domain. It is also possible to allow a query handler to read projections directly from a DAO while state-changing aggregate operations must go through the domain model.

What matters is documenting exceptions and their rationale. "Open layering" does not mean every layer can call anything anywhere; "closed layering" also does not automatically make an architecture good if layers merely forward data without holding real responsibility.

## 5. Representing Dependencies in Java Packages and Modules

In a small project, layers can be represented as packages within the same Gradle/Maven module:

```text
orders-app/
└── src/main/java/com/example/orders/
    ├── presentation/
    │   └── OrderController.java
    ├── application/
    │   └── PlaceOrderService.java
    ├── domain/
    │   └── Order.java
    └── dataaccess/
        ├── OrderDao.java
        └── jdbc/JdbcOrderDao.java
```

Packages help humans read and review dependency directions, but Java packages do not automatically prevent an upper package from importing a lower package according to an architectural rule. Teams can use conventions, reviews, or automated architecture tests to detect violations.

For larger projects, layers or groups of responsibilities can be split into Gradle/Maven modules. Then dependencies declared in build files can enforce part of the rules:

```text
orders-presentation -> orders-application
orders-application  -> orders-domain
orders-application  -> orders-dataaccess-api
orders-dataaccess-jdbc -> orders-dataaccess-api
orders-boot -> modules needed for composition
```

Build modules help block undeclared dependencies and create clearer boundaries. The example above uses `OrderData` belonging to data access so the adapter does not have to import the domain model. If the adapter uses domain types directly for mapping, it adds a dependency from data access to domain; that is a dependency edge that must be deliberately accepted or eliminated if the team wants to preserve strict unidirectional rules. However, if all modules are packaged into one Spring Boot application and run in the same JVM, they may still be a single deployment unit. Source-code module boundaries are not automatically process or deployment-tier boundaries.

## 6. Does Spring Dependency Injection Invert Dependencies?

One cannot conclude the dependency direction solely from using constructor injection. Dependency Injection (DI) is a way to supply an object that a component needs, rather than having that component instantiate the implementation itself. Source-code dependency direction depends on **which type is referenced and where that type is declared**.

In the example above:

- `PlaceOrderService` imports `OrderDao` from the data access package.
- `JdbcOrderDao` implements `OrderDao`.
- Spring instantiates `JdbcOrderDao` and injects it into `PlaceOrderService`.

Application still depends downward on data access's contract. DI only separates object instantiation from the service; it does not change the compile-time dependency graph.

Another way to organize is placing the `OrderRepository` interface inside the application or domain/core module, then having the data access adapter depend on that interface and implement it. Then source-code dependencies point from the adapter inward, even though at runtime application still calls the interface and the implementation resides in the adapter. That is a dependency inversion choice, different from the traditional model being studied. These two approaches must be clearly distinguished so that not every constructor injection is mistakenly called the Dependency Inversion Principle.

```mermaid
flowchart LR
    subgraph Traditional["Traditional dependency"]
        A1["Application"] --> I1["OrderDao interface\nin data access"]
        Impl1["JdbcOrderDao"] --> I1
    end
    subgraph Inverted["Inverted dependency"]
        Core["Application / Core\nOrderRepository interface"]
        Adapter["Data access adapter\nJpaOrderRepository"]
        Adapter --> Core
    end
```

In the inverted diagram, application/core defines the contract it needs; the outer adapter depends on that contract. At runtime, the composition root supplies the adapter to application. The call flow can still travel from application to the adapter, but source-code dependencies point toward core. This is an important difference between **runtime call direction** and **compile-time dependency direction**.

## 7. Benefits and Costs of Top-Down Direct Dependencies

| Aspect | Benefits | Costs / Risks |
|---|---|---|
| Readability | Simple dependency direction, easy to trace from UI down to storage | Diagrams can become overly linear when the system has many exceptions |
| Team organization | Lower layers provide services to upper layers | Changes to lower-layer contracts can affect many upper callers |
| Implementation | Easy to start with a monolith and few abstractions | Application can become coupled to frameworks or persistence technologies |
| Testing | DAOs/repositories can be swapped with fakes or mocks if contracts are separated | If depending on concrete classes or static APIs, replacement and testing are harder |
| Data optimization | Upper layers can directly leverage query capabilities of lower layers | Callers may overuse queries, bypass business rules, or scatter dependencies |

The traditional model is often suitable when the system is moderate in size, storage technology is stable, the team needs an easy-to-follow structure, and the cost of changing dependencies is low. When the application needs to swap databases, support multiple adapters, isolate domain from frameworks, or have multiple teams developing in parallel, inverting dependencies or creating explicit ports can yield greater benefits.

Do not split every layer into a microservice simply because they depend sequentially. Layers are logical design boundaries; services/processes are deployment and operational boundaries. Splitting services introduces network communication, distributed failures, inter-service security, monitoring, and separate data management.

## 8. Testing and Enforcing Dependency Direction

### Layer-by-Layer Testing

- **Presentation:** verify the controller receives requests, converts data, and calls the right application service; no need to test SQL here.
- **Application:** verify use case orchestration, call ordering, business outcomes, and transaction boundaries. DAOs can be replaced with fakes/mocks when testing orchestration logic.
- **Domain:** verify invariants and business behavior independently of Spring or a database.
- **Data access:** verify SQL, mapping, transaction participation, and constraints with an appropriate test database.

### Checking Architecture Rules

In a codebase with multiple packages/modules, the team can verify dependencies using ArchUnit, build configuration, or an architecture test. Example desired rules:

- Presentation package may depend on application, must not import `dataaccess.jdbc` directly.
- Domain does not depend on presentation, Spring MVC, or JDBC.
- Application does not depend on the boot/composition root module.
- Only data access implementation modules may depend on driver/database libraries.

Rules must match the actual model. If the team intentionally chose for application to depend on `dataaccess-api`, architecture tests should not ban the entire data access package; instead, they can allow the API while forbidding dependencies on concrete JDBC implementations. Architecture checks are useful when they encode agreed decisions, not when they impose a generic template regardless of context.

## 9. Common Design Mistakes

1. **Having lower layers call back up to controllers or UI.** Data access should not depend on presentation to return results. Return results via calls, callbacks, or event mechanisms with clearly designed boundaries.
2. **Controllers accessing DAOs directly everywhere.** This can bypass use case orchestration, authorization, or transactions. Only allow direct access if the project's open-layer rules explicitly state that case.
3. **Assuming DI inverts dependencies.** Constructor injection does not change where interfaces are declared. Check imports, packages, and module dependencies.
4. **Letting domain depend on persistence frameworks just for convenience.** Using JPA entities as domain objects can be acceptable in simple applications, but understand that domain then depends on ORM annotations, lifecycles, and behavior.
5. **Creating multiple pass-through layers with no responsibility.** Classes that merely take parameters and forward them verbatim downward increase step count without creating valuable boundaries.
6. **Confusing layers with deployment tiers.** Multiple logical layers can run in the same JVM; a separate server is not needed for each layer.
7. **Failing to govern open-layer exceptions.** If any layer can bypass intermediate layers, call paths become unpredictable and shared logic easily gets duplicated. Clear rules and architecture tests are needed.

## 10. How to Read a Dependency Graph

When reviewing a diagram or Java project, proceed in order:

1. Identify the logical layers and the responsibilities each layer owns.
2. Read arrows by convention: do arrows denote runtime calls or source-code dependencies? The diagram must make this clear.
3. Check whether higher layers depend downward on lower layers in accordance with the project's closed/open policy.
4. Check whether lower layers import or directly call higher layers; if so, determine whether it is a violation or an intentionally designed callback/event.
5. See which module declares the interfaces. Constructor injection is not sufficient to conclude dependencies have been inverted.
6. Check whether the composition root wires implementations in an easy-to-find and easy-to-configure location.

For example, if `OrderController` depends on `PlaceOrderService`, the service depends on `OrderDao` in the data access package, and `JdbcOrderDao` executes SQL, that is the traditional top-down dependency direction. If the repository interface is moved into the core module and the JDBC adapter implements that interface, source-code dependencies have been inverted at the persistence boundary even though the runtime call flow still travels from application to the adapter. Understanding this difference helps the team choose an appropriate structure instead of relying solely on pattern names or framework annotations.
