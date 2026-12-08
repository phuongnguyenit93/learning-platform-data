# Three-Layer, Four-Layer, and Multi-Layer Models: No Mandatory Layer Count

Layered architecture organizes software into groups with distinct responsibilities and defines how those groups collaborate. Three layers, four layers, or more layers are common ways to divide a system, not mandatory maturity levels that every project must climb one by one. A good system has just enough layers to clarify responsibilities, limit dependencies, and support change.

In the **Learning to Organize Software with Layered Architecture** module, what matters is understanding why a team chooses a specific split, which responsibilities are separated, and the cost of those boundaries. Do not decide the number of layers based solely on project size or a sample diagram.

## 1. Distinguishing Logical Layers and Deployment Tiers

The term "layer/tier" is sometimes used for two different concepts:

| Concept | Meaning | Example |
|---|---|---|
| Logical layer | Groups source code by responsibility and dependency rules | Presentation, Application, Domain, Infrastructure |
| Deployment tier | Groups runnable components deployed and operated as a separate unit; usually corresponds to a process, server, or environment | Client/presentation, application server, database server |

Logical layers can live within the same process. For instance, a Spring Boot application packaged into a single JAR file can contain controllers, application services, domain models, and repository adapters. Looking at the server-side components, the application and database server are two primary deployment units, even though the source code has four logical layers.

Including the browser running the UI, a system can be described using a three-tier deployment model: client/presentation, application server, and database server. Meanwhile, the application server's source code may still be organized into four or more logical layers. Therefore, when hearing "three-tier architecture" or "three-layer architecture," determine whether the speaker is referring to responsibilities in source code or deployment tiers. The two numbers do not have to match.

## 2. Three-Layer Model

The three-layer model typically groups responsibilities into three categories:

| Layer | Main Responsibility | Example in an Ordering Application |
|---|---|---|
| Presentation | Receives input, converts communication data, and returns results | **OrderController**, order page |
| Business/Application | Orchestrates processing and enforces business rules | **OrderService**, **Order** |
| Data Access | Reads, writes, and maps persisted data | **OrderRepository**, DAO |

A common flow is:

~~~text
HTTP request
    |
    v
OrderController
    |
    v
OrderService ---- enforces rules and orchestrates
    |
    v
OrderRepository
    |
    v
Database
~~~

In a Java application using Spring, the controller receives a request and calls the service. The service handles the use case, then calls the repository to save or query data. The repository can use Spring Data JPA to interact with the database. The result is passed back up to the controller to construct the response.

Example of a simple package structure:

~~~text
com.example.shop
├── presentation
│   └── OrderController.java
├── business
│   ├── OrderService.java
│   └── Order.java
└── data
    └── OrderRepository.java
~~~

The advantage of this split is that it is easy to understand, has few intermediate classes, and fits CRUD applications or systems with relatively simple business logic. Readers quickly see where communication code lives, where main processing lives, and where data access lives.

Limitations appear when the Business/Application group has to shoulder too many kinds of responsibilities. A service might simultaneously orchestrate use cases, hold domain rules, and depend directly on a persistence framework. When business rules grow complex, changing JPA or testing business logic can become difficult. At that point, separating Application and Domain can create a useful boundary.

## 3. Four-Layer Model

A more granular split separates use-case orchestration from the business model and rules:

| Layer | Responsibility | Common Java/Spring Components |
|---|---|---|
| Presentation | Communicates with HTTP, UI, or external protocols | **@RestController**, request/response DTOs |
| Application | Orchestrates a use case, manages transaction boundaries, and calls needed collaborators | Application service, use case, command handler |
| Domain | Models core concepts, state, invariants, and business rules | Domain entity, value object, domain service |
| Infrastructure | Provides concrete technology for storage, messaging, or calling external systems | JPA adapter, message broker adapter, HTTP client |

Example with an order-placement use case:

1. **OrderController** receives **PlaceOrderRequest**, validates the input format, and converts it into a command for the use case.
2. **PlaceOrderUseCase** orchestrates the order-placement flow, determines the steps to run, and manages transactions.
3. The **Order** model checks domain conditions, such as ensuring an order has at least one line item and only transitions state according to valid rules.
4. A repository adapter uses Spring Data JPA to transform and save data.

Application answers "which steps does the use case need to coordinate?" Domain answers "which business states and behaviors are valid?" Infrastructure answers "which concrete technology performs those operations?"

A common dependency rule is Presentation calls Application; Application uses Domain and the ports it needs; Infrastructure implements those ports. For example, Application can define the **OrderRepository** contract, while Infrastructure provides the JPA implementation class:

~~~java
// Contract needed by the use case; can be placed in Application or Domain
public interface OrderRepository {
    void save(Order order);
}
~~~

~~~java
// Adapter in Infrastructure, using Spring Data JPA internally
@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository jpaRepository;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderJpaRepository jpaRepository) {
        this.jpaRepository = jpaRepository;
    }

    @Override
    public void save(Order order) {
        jpaRepository.save(OrderJpaEntity.from(order));
    }
}
~~~

The exact placement of the repository contract depends on design style and the scope the contract serves. What matters is that business code depends on a contract meaningful to it, while JPA details stay inside the adapter. Spring can wire the adapter to the use case through dependency injection.

The four-layer model makes it possible to unit test domain rules without starting Spring or connecting to a database. It also reduces the impact of changing storage technology on business logic. In return, the project needs additional contracts, adapters, mappings, and configuration. For very simple applications, these classes might merely forward calls without delivering commensurate benefit.

Four layers also do not imply a requirement to apply full Domain-Driven Design (DDD). You can separate Application and Domain to keep responsibilities clear without adopting every DDD concept or tactical pattern. DDD is a domain-modeling methodology; the number of layers is an architectural organization decision.

## 4. Multi-Layer Models

When a system has multiple kinds of interfaces, integrations, or storage mechanisms with different lifecycles of change, a team may further subdivide responsibilities. One way to organize this might include:

- Presentation: web UI, REST controllers, or mobile app interfaces.
- Application/API: entry points or facades tailored for a specific protocol or client group, if genuinely needed.
- Application use cases: business workflows exposed by the system.
- Domain: business models and rules.
- Persistence adapters: access to databases or storage engines.
- Integration adapters: integration with payment gateways, shipping, email, or partner systems.

This is only one example of decomposition. A project can merge API with Presentation, or group persistence and integration adapters under a single Infrastructure group. It is also possible to split modules by business domain rather than adding shared horizontal layers across the whole system.

Separate a responsibility only when there is a concrete reason, such as:

- Multiple input protocols share the same use case but require different request transformations.
- Partner integrations have distinct configuration, error handling, retry policies, and testing needs.
- Multiple storage types may change independently.
- A module requires clear ownership and dependency boundaries so multiple teams can develop in parallel.

Do not create layers just so every class has its own folder or so a diagram looks "complete." If a layer simply takes parameters and passes them unchanged to the next layer, protecting no contract and adding no meaning, it may be an unnecessary middle layer. Too many layers also make tracing a request harder, increase the number of data types to map, and cause small changes to ripple across many places.

Cross-cutting capabilities like logging, metrics, configuration, security, and transaction management do not automatically become separate layers either. They can be cross-cutting concerns applied via frameworks, middleware, interceptors, or appropriate configuration.

## 5. Choosing the Layer Count by Responsibility and Cost

The table below can serve as a starting point when designing:

| Split | Suitable When | What to Watch Out For |
|---|---|---|
| Three layers | Flows and rules are still simple; team wants an easy-to-understand structure with minimal boilerplate | Business/Application can become a dumping ground for too many responsibilities |
| Four layers | Need to distinguish use-case orchestration, domain rules, and technical details | Must define contracts and dependency direction so layers do not merely forward calls |
| Multi-layer | Multiple communication channels, integrations, or storage engines need independent change and testing | Avoid mechanical splitting, overlapping responsibilities, or circular dependencies |

Before adding a layer, answer these questions:

1. Which responsibilities are currently mixed and changing together unnecessarily?
2. Which contracts or rules will the new layer own?
3. Which components are allowed to depend on the new layer, and in which direction?
4. Does splitting make testing, changing, or assigning ownership easier?
5. Is the cost of data mapping, configuration, and navigating through the new layer justified?

If you do not have clear answers yet, keeping the current split and separating only when a real need arises is a sensible choice. You can start with three layers and split out Domain or adapters as responsibilities grow more complex. You can also design four layers from the start if the domain already has rich rules that must stay independent of technology.

The number of layers is also a separate decision from closed vs. open layering rules. With closed layering, a layer only calls the adjacent layer as defined. With open layering, certain layers can call lower layers directly. Whichever is chosen, that path must be explicitly regulated; for example, a controller should not access the database directly if doing so bypasses use cases and business rules.

## 6. Tracing a Request and Testing at Boundaries

With a four-layer model in Spring, the runtime flow of an order request can be visualized as follows:

~~~mermaid
sequenceDiagram
    participant C as OrderController
    participant U as PlaceOrderUseCase
    participant D as Order (Domain)
    participant R as OrderRepository port
    participant A as JPA repository adapter
    participant DB as Database

    C->>U: place(command)
    U->>D: create and validate Order
    D-->>U: Valid Order
    U->>R: save(order)
    Note over R,A: Dependency injection provides the adapter implementing the port
    R->>A: call save(order)
    A->>DB: INSERT / UPDATE
    DB-->>A: save result
    A-->>U: complete
    U-->>C: use case result
~~~

The runtime path shows the controller does not need to know JPA entities or SQL statements. The use case works with the repository contract; the object implementing the contract is supplied by Spring at startup. Business rules on **Order** can be tested separately without a database.

Tests can be organized along those same boundaries:

- **Domain unit test:** checks invariants and state transitions of **Order**; requires neither Spring nor a database.
- **Application unit test:** invokes the use case with a fake or mock repository to verify orchestration and execution branches.
- **Presentation test:** uses Spring MVC test to check request/response mapping, HTTP status codes, and validation at the communication boundary.
- **Infrastructure integration test:** tests the adapter against a compatible database or test environment close to production.
- **End-to-end test:** tests a few critical flows through the connected components.

Not every project needs every type of test at every layer. Focus on the risk at each boundary: domain rules need independent verification, HTTP contracts need verification at the communication boundary, and adapters need testing against the technology they integrate with.

A layered architecture is valuable when developers know where to place responsibilities, know which components a change will affect, and can test those components with an appropriate level of dependencies. Three, four, or more layers are merely means to achieve that; there is no single number that is right for every system.
