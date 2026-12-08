# Layered Architecture Overview

## Foundational Vocabulary: Layer, Component, Contract, Dependency, and Call Flow

In module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` — **Learning to Organize Software with Layered Architecture** — we use the concepts below to describe how source code is divided by responsibility and how parts collaborate. Mastering the right vocabulary helps you read architecture diagrams, trace a request, and recognize where a change can propagate.

Layered architecture is a way of organizing a system into groups of responsibilities with boundaries and dependency rules. Layer names can differ across projects; the number of layers also depends on scale and needs. A small application might combine business logic and orchestration into one application layer. A large system might separate additional specialized layers or modules. What matters is that each boundary is meaningful and dependency directions are intentionally defined.

## 1. Layer

A **layer** is a logical organizational boundary that groups components with closely related responsibilities and defines how they are allowed to collaborate. A layer answers the question: *what kind of work is this part responsible for, and what is it allowed to depend on?*

In a Java business application, a common division is:

| Logical Layer | Common Responsibility | Example |
|---|---|---|
| Presentation | Receives external communication, transforms data into/out of the system | REST controller, web UI |
| Application | Orchestrates a use case, manages transaction boundaries, and coordinates services | `PlaceOrderService`, use case handler |
| Domain | Represents core domain concepts and business rules | `Order`, `Money`, pricing policy |
| Data access / infrastructure | Stores, queries, and communicates with external technical systems | JPA adapter, repository implementation, service client |

This is a common way to illustrate the separation, not a mandatory formula for every application. Some projects merge the domain layer into the application layer; some split infrastructure into multiple modules. You should not create a layer merely because you want another folder.

A layer is a **logical** concept, not synonymous with a server, process, or deployment target. A monolithic Spring Boot application can contain controllers, services, domain models, and data adapters in the same JVM process. Those parts are still distinct logical layers even though they are packaged and deployed together.

A **deployment tier** refers to where parts run and deployment boundaries. For example, a Spring Boot backend and a database server can form two deployment tiers, while the backend source code has four logical layers. If the web UI runs separately, the backend runs separately, and the database runs separately, the system may have three deployment tiers. Therefore, you cannot deduce the number of logical layers from the number of servers, or vice versa.

## 2. Component

A **component** is a software unit with a relatively focused responsibility that can be identified and used through a boundary. A component typically lives inside a layer and collaborates with other components through contracts.

For example, in the presentation layer, `OrderController` is a component that receives HTTP requests. In the application layer, `PlaceOrderService` is a component that orchestrates the order placement use case. In infrastructure, `JpaOrderStore` is a component that translates order persistence operations into JPA operations.

A component can consist of multiple classes, interfaces, and configurations. Conversely, not every class needs to be treated as an architectural component: a small internal helper class may not form a significant independent boundary. When identifying a component, look at its responsibility, how it is called, and the details it encapsulates.

Layers and components sit at two different levels: **a layer typically contains multiple components**. For example, the application layer may contain `PlaceOrderService`, `CancelOrderService`, and the ports those use cases need. These two terms should not be used interchangeably.

## 3. Contract

A **contract** is an agreement that both provider and consumer rely on when communicating. A contract describes what can be requested, what data is exchanged, and what outcomes or errors can occur. Depending on the boundary, a contract can be:

- A Java interface between two components, such as `OrderStore`.
- An HTTP API consisting of methods, paths, request/response structures, and status codes.
- A schema for messages or events exchanged between services.

Method signatures are only one part of a contract. Parameter semantics, validity preconditions, error rules, consistency guarantees, and side effects can also be part of the agreement. For example, `save(order)` needs to make clear whether saving throws an error when data is invalid and when the caller can expect data to be durably persisted.

Contracts shield the consumer from knowing implementation details. If `PlaceOrderService` only needs the ability to find and save orders, it can depend on the `OrderStore` interface; it does not need to know whether the adapter uses JPA, JDBC, or calls another storage service.

## 4. Dependency

A **dependency** exists when one part of a system needs to know about or rely on another part to function. In source code, visible signs are a class importing, declaring type references to, calling methods on, or directly instantiating another class.

When we say "A depends on B," we are describing the direction from **the party that needs** to **the thing it needs**. If `OrderController` uses `PlaceOrderService`, the controller depends on the application layer's contract. Dependency arrows in diagrams are usually read from the consumer to what is consumed; always check a diagram's convention before interpreting it.

Two frequently confused directions must be distinguished:

- **Source-code dependency** indicates which component's code needs to reference which other component's types or contracts in order to compile.
- **Runtime call flow** indicates which component actually calls which other component during an execution.

These two directions can differ. With dependency inversion, the application layer defines the `OrderStore` interface; the infrastructure adapter implements that interface. The adapter's source code depends on the contract in the application layer, yet at runtime, the application calls the method through the interface and the actual object receiving the call is the infrastructure adapter.

Example of source-code dependency direction in an organization using a persistence port:

```text
Presentation  ->  Application  ->  Domain
Infrastructure -> Application (implements OrderStore port)
Infrastructure -> Domain (when the adapter needs to map domain models)
```

The diagram only illustrates one design choice: the `OrderStore` interface is placed in the application layer, while `JpaOrderStore` lives in infrastructure and implements that interface. The adapter may also reference the domain model when it needs to map data. Another project might place contracts elsewhere; always read the actual code and architectural rules before drawing conclusions.

A layered architecture needs to specify which dependency edges are permitted. In closed layering, a layer may typically only use the next layer according to chosen rules. With open layering, a layer may be allowed to use a lower layer without going through every intermediate layer. Specific rules must be documented; one should not assume a controller is allowed to access the database directly just because the code can be written.

## 5. Call Flow

**Call flow** is the sequence of calls that occur when an action or request is processed. Call flow answers the question: *when the user performs this action, which component runs first, which component does it call next, and how does the result return?*

Consider an HTTP request to create an order in a Spring Boot application:

1. `OrderController` receives the request, validates input data structure at the HTTP boundary, and converts the data into use case input.
2. `PlaceOrderService` orchestrates the use case, calling the domain model to apply rules such as requiring positive quantity and calculating the total consistently.
3. The application service invokes the `OrderStore` contract to save the order.
4. The `JpaOrderStore` instance provided by Spring fulfills that contract, maps data to the storage model, and uses Spring Data JPA to write to the database.
5. The result is returned back through the application service to the controller; the controller turns the result into an HTTP response.

The runtime flow can be visualized as follows:

```mermaid
sequenceDiagram
    actor Client as Client
    participant C as OrderController
    participant A as PlaceOrderService
    participant I as JpaOrderStore
    participant J as Spring Data JPA
    database DB as Database

    Client->>C: POST /orders
    C->>A: placeOrder(command)
    A->>A: Apply domain rules
    A->>I: save(order) via OrderStore
    Note over A,I: Application code only knows the interface; JVM dispatches to the JpaOrderStore bean
    I->>J: persist data
    J->>DB: INSERT / UPDATE
    DB-->>J: Save result
    J-->>I: Result
    I-->>A: Complete
    A-->>C: OrderId
    C-->>Client: 201 Created
```

In this example, the runtime call arrow goes from the application service to the adapter. However, `PlaceOrderService`'s source code only knows the `OrderStore` interface; it does not need to import or instantiate `JpaOrderStore`. Spring creates and injects the appropriate bean at application startup. This is why source-code dependency diagrams and call-flow diagrams do not necessarily have identical arrows.

A minimal Java contract can be declared in the application layer:

```java
// application/port/out/OrderStore.java
public interface OrderStore {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

The application service only references the contract:

```java
@Service
public class PlaceOrderService {
    private final OrderStore orderStore;

    public PlaceOrderService(OrderStore orderStore) {
        this.orderStore = orderStore;
    }

    // Orchestrates the use case and calls orderStore.save(order).
}
```

The infrastructure adapter implements the contract and uses a concrete persistence library:

```java
@Repository
class JpaOrderStore implements OrderStore {
    private final SpringDataOrderRepository repository;

    // Maps models and delegates operations to the JPA repository.
}
```

These snippets illustrate structure, not a complete example that compiles as-is. In Spring, constructor injection lets the container provide the bean implementing `OrderStore`. If multiple beans implement the same interface, configuration must specify which bean is chosen, such as with `@Qualifier` or corresponding configuration.

Not every call flow is synchronous like the HTTP example above. A component can emit an event or send a message for another component to process later. In that case, execution flow can be split across multiple processes or points in time; message contracts and error handling become especially important.

## 6. Reading the Concepts Together

The five concepts are interconnected yet answer different questions:

| Concept | Question to Answer | Signs When Reading a Project |
|---|---|---|
| Layer | Which logical area does this responsibility belong to? | Layering rules, packages, or modules |
| Component | Which unit performs the specific responsibility? | Class, group of classes, module, or adapter |
| Contract | How do the two sides agree to communicate? | Interface, API schema, DTO, or event schema along with their semantics |
| Dependency | Which code needs to know another piece of code's contracts or types? | Imports, type references, configuration, and dependency rules |
| Call flow | Which components does a request actually pass through at runtime? | Call stack, trace, sequence diagram, or logs |

When tracing a request, identify the responsible layer, locate the executing component, read the contract at the boundary, inspect dependency direction, and finally trace the runtime call flow. This reading method helps spot cases where one layer takes on too many responsibilities, one component knows too many implementation details, or a call flow bypasses defined boundaries.

## 7. Testing and Trade-offs When Placing Boundaries

Contracts and component boundaries create natural testing points:

- Unit tests for the domain model verify business rules without starting Spring or a database.
- Tests for the application service can pass in a fake `OrderStore` to verify that the use case orchestrates properly and requests appropriate persistence.
- Adapter integration tests verify that `JpaOrderStore` maps and queries properly against the database.
- Controller tests verify that HTTP requests/responses conform to the API contract.

Clear layering typically helps keep a change to one detail from spilling into other parts, enables independent component testing, and makes responsibilities easier to locate. In exchange, more boundaries can introduce additional interfaces, adapters, DTO conversions, and forwarding code. If a class simply forwards a call unchanged without creating a useful responsibility, rule, or boundary, it can make the design heavier.

Choose a level of separation suited to the system's complexity, rate of change, and testing needs. There is no single optimal layer count for every project; quality lies in clear responsibilities, meaningful contracts, and intentional dependencies.

## Self-Check

1. Can a Spring Boot application with controller, service, domain model, and repository running together in one JVM have multiple logical layers and only one application tier? Why?
2. `PlaceOrderService` holds a reference of type `OrderStore`, while the actual bean is `JpaOrderStore`. Where do the source-code dependency and the runtime call point?
3. Why does the signature `save(Order order)` not necessarily describe the full contract of the save operation?
4. If a controller accesses a repository directly to complete a use case, which architectural rule should be checked before accepting that approach?
