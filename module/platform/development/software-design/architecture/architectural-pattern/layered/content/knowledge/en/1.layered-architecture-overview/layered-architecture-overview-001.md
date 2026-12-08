# What Is Layered Architecture, What Problem Does It Solve, and How Does It Differ from Folder Organization?

> Chapter: **Layered Architecture Overview**

In the module on organizing software with a layered architecture, this lesson introduces the purpose of dividing a system into layers of responsibility. The goal is not to memorize a fixed diagram, but to understand why boundaries are needed between user interaction, use case orchestration, business rules, and data access, while also knowing how to recognize a genuine layered architecture in source code.

## 1. The Problem When All Responsibilities Live in One Place

Imagine an API for creating orders. A single HTTP handler method might simultaneously:

- Read and validate the incoming JSON payload.
- Check the caller's permissions.
- Look up products in the database.
- Calculate the total price, validate quantities, and apply ordering rules.
- Persist the order to the database.
- Serialize the result into JSON and choose an HTTP status code.

At first, writing everything this way seems fast because everything sits close together. As the application grows, a small change can touch multiple responsibilities. For example, switching from a REST API to a command-line interface still forces you through code tied to HTTP; changing the database may force edits in business logic; testing pricing rules may require starting a web server or connecting to a database.

The core issue is that different reasons for change are mixed together. Communication protocols, use case workflows, business rules, and data storage mechanisms each have their own lifecycle of change. Layered architecture establishes boundaries so each part focuses on one group of responsibilities and communicates with others through clear contracts.

## 2. What Is Layered Architecture?

**Layered Architecture** is a way of organizing a system into logical layers, where each layer takes on a group of responsibilities and provides capabilities for other layers to use. Layers are typically distinguished by level of abstraction or type of work, such as communication, application orchestration, business logic, and infrastructure access.

A layer is a boundary of responsibility and dependency in design. A single layer may consist of many packages, classes, or modules; it does not necessarily correspond to a separate process, server, or service. A Java application running inside a single Spring Boot process can still have multiple logical layers.

A common division consists of the following four groups. This is an illustrative model for explaining responsibilities, not a rule that every application must have exactly four layers.

| Layer | Main Responsibility | Example in an Ordering Application |
|---|---|---|
| Presentation | Receives external requests, transforms input/output data, and represents results according to the protocol | Spring MVC controller, request DTO, response DTO |
| Application | Executes a use case by orchestrating steps, managing transaction boundaries, and coordinating components | `CreateOrderService`, `CreateOrderUseCase` |
| Domain/Business | Models domain concepts, rules, and invariants | `Order`, `Product`, order quantity and order status rules |
| Data Access/Infrastructure | Communicates with databases and external systems; translates between application models and storage mechanisms | JPA adapter, Spring Data repository, HTTP client |

In a simple CRUD application, the Application and Domain layers may not need to be clearly separated; a three-layer architecture often combines them into a Business layer. In another system, Infrastructure may be split into multiple parts such as persistence, messaging, and external service integration. The number of layers should reflect the complexity and the boundaries that need to be managed, not a mandatory count.

What matters is that each layer has a clear purpose. A controller should not decide pricing rules itself; a domain model should not know that an HTTP request arrived as JSON; business rules should not depend directly on SQL statements or a specific database vendor's API.

## 3. How Does a Request Flow Through the Layers?

Consider a `POST /orders` request to create an order. A typical processing flow in a Spring application can be described as follows:

```mermaid
flowchart TD
    A[Client sends HTTP request] --> B[OrderController<br/>Presentation]
    B --> C[CreateOrderService<br/>Application]
    C --> D[Order and Product<br/>Domain]
    C --> E[OrderRepository<br/>Repository port]
    E --> F[JpaOrderRepositoryAdapter<br/>Infrastructure]
    F --> G[(Database)]
    G --> F --> C --> B --> H[HTTP response]
```

The steps may proceed as follows:

1. **Presentation receives and transforms the request.** `OrderController` receives JSON, validates the input format using a mechanism like Bean Validation, maps the required fields into a command, and invokes the use case. The controller handles HTTP details such as routes, status codes, and response formatting.
2. **Application orchestrates the use case.** `CreateOrderService` loads the required data, invokes business behaviors, persists the outcome, and returns the result data. This is also commonly where transaction boundaries are placed, such as using `@Transactional` in Spring.
3. **Domain enforces the rules.** Domain objects or services check conditions such as ensuring quantity is greater than zero, whether the product can be ordered, or how the total amount is calculated. These rules can be invoked from a REST API, a background job, or another interface.
4. **Infrastructure performs technical operations.** An adapter uses JPA, JDBC, or another mechanism to read and write data. Application works with a persistence contract; the adapter is responsible for implementing that contract using a concrete technology.
5. **The result returns to Presentation.** The controller transforms the use case result into an API-appropriate response.

A simplified example of the boundary between the controller and the application service:

```java
@RestController
class OrderController {
    private final CreateOrderUseCase createOrder;

    @PostMapping("/orders")
    OrderResponse create(@Valid @RequestBody CreateOrderRequest request) {
        var command = new CreateOrderCommand(
            request.productId(), request.quantity());
        var result = createOrder.execute(command);
        return OrderResponse.from(result);
    }
}
```

```java
@Service
class CreateOrderService implements CreateOrderUseCase {
    private final ProductRepository products;
    private final OrderRepository orders;

    @Transactional
    public OrderResult execute(CreateOrderCommand command) {
        Product product = products.findById(command.productId())
            .orElseThrow(ProductNotFoundException::new);

        Order order = Order.create(product, command.quantity());
        orders.save(order);
        return OrderResult.from(order);
    }
}
```

This is an example of assigning responsibilities, not a complete codebase for every project. `Order.create(...)` represents the place where order invariants are checked; `OrderRepository` is the contract the use case needs to save the order. Depending on project conventions, the repository interface may live in the application or domain package, while the JPA implementation class lives in infrastructure. The key point to preserve is that business rules do not need to know how JPA persists data.

## 4. Logical Layers vs. Deployment Tiers and Dependency Direction

When reading an architecture, it is necessary to distinguish **runtime call flow** from **source-code dependencies**.

In the example above, a request flows from the controller through the application service, invokes domain logic, and finally triggers the adapter to access the database. That is the execution flow. However, the dependency direction between classes can be designed in several ways.

In traditional layering, an upper layer typically calls the layer below it through that lower layer's API. This approach is easy to understand and can fit small applications. However, if application depends directly on a specific persistence library's API, changing the storage technology can ripple up into the orchestration layer.

Another way to organize this uses **Dependency Inversion**: application or domain defines the interface it needs, and an adapter in Infrastructure implements that interface. Then, the JPA implementation class depends on the inner contract; the business logic does not import the JPA implementation class. This mechanism is often used alongside layered architecture, though that does not mean every layered project must apply the full ports and adapters model.

A useful principle is to avoid letting a layer with stable business logic depend on volatile communication or storage details. At the same time, circular dependencies must be avoided: for example, the domain package importing the controller while the controller imports domain. Boundaries only have meaning when dependencies are kept consistent.

Some literature also distinguishes **closed layering** and **open layering**:

- With closed layering, a layer may only go through the layer immediately below it according to the chosen rules. For example, Presentation calls Application, and Application calls Domain or the contracts it needs; Presentation does not arbitrarily access persistence directly.
- With open layering, certain layers are permitted to bypass intermediate layers when there is a clear design reason. For example, a read-only query might go directly to a dedicated read model instead of being forced through the entire write flow.

Open layering does not mean any class may call anywhere arbitrarily. The project should explicitly document which cases are allowed to take shortcuts and why; otherwise, the boundaries will gradually lose their effectiveness. Nor should the concept of open layering be confused with the Open/Closed Principle in SOLID: these are two different concepts.

## 5. How Does Layered Architecture Differ from Folder Organization?

Folders and packages are a way of **physically arranging** source code. Layers are a way of **separating responsibilities and controlling dependencies**. The two can support each other, but they are not identical.

For example, a project might place classes by technical kind:

```text
src/main/java/com/example/shop/
    controller/
    service/
    repository/
    entity/
```

Folder names suggest certain layers, but by themselves they do not prove the architecture is properly layered. If a controller calculates prices itself, updates multiple tables, and sends emails—or if an entity depends on `HttpServletRequest`—responsibilities are still mixed even though the folder names look reasonable. A class named `Service` does not automatically become an Application layer either: you need to inspect what it does and what it depends on.

Another structure might express role-based boundaries more clearly:

```text
src/main/java/com/example/shop/
    presentation/
        OrderController.java
        CreateOrderRequest.java
        OrderResponse.java
    application/
        CreateOrderUseCase.java
        CreateOrderService.java
        CreateOrderCommand.java
    domain/
        Order.java
        Product.java
        OrderRepository.java
    infrastructure/
        persistence/
            JpaOrderRepositoryAdapter.java
            SpringDataOrderJpaRepository.java
```

This too is only one representation. A project can organize by feature first and then divide into layers inside each feature, such as `orders/presentation`, `orders/application`, `orders/domain`, and `orders/infrastructure`. Which layout is easier to navigate depends on team size, number of features, and how parts change. Whichever layout is chosen, the team still needs rules on responsibilities, allowed APIs, and dependency direction.

You can check an architecture by tracing the processing flow and the imports between packages, seeing which interfaces are called, which adapters implement them, and whether business rules depend on frameworks or databases. For Java projects, automated architecture tests (such as ArchUnit rules) can help detect when a package violates the agreed dependency direction.

## 6. Logical Layers vs. Deployment Tiers

The words "layer" and "tier" are sometimes used interchangeably in conversation, but they describe two different aspects:

| Concept | Description | Example |
|---|---|---|
| Layer (logical layer) | A boundary of responsibility in design and source code | Presentation, Application, Domain, Infrastructure |
| Tier (deployment tier) | A deployment or execution boundary, usually a separate process, server, or environment | Web server, application server, database server |

A monolithic Spring Boot application can contain Presentation, Application, Domain, and Infrastructure inside a single process, connecting to a separate database server. In that case, there are multiple logical layers without necessarily having four deployment tiers. Conversely, a system deploying multiple services across different servers still needs responsibilities organized inside each service; splitting servers does not automatically produce a good layered design.

Therefore, you should not infer the number of logical layers from an infrastructure diagram, nor assume that having a layered architecture requires splitting into multiple microservices. Layering is typically an internal way of organizing an application; distributing across multiple processes is a separate deployment decision that brings network communication, latency, reliability, and operational concerns.

## 7. How Does Layered Architecture Help Testing and Change?

Clear boundaries help you choose the right type of test for each responsibility:

- **Domain:** unit test rules such as valid quantities, order status, and total calculation. These tests usually do not need a Spring context or a database.
- **Application:** use fakes or mocks for repositories and integration ports to test orchestration sequence, branching logic, and use case outcomes.
- **Infrastructure:** integration test adapters against a real or test database to verify mappings, queries, and transactions.
- **Presentation:** test controllers to verify request handling, validation, HTTP status codes, and response mapping.

This separation does not mean each layer should only be tested in isolation. Some critical flows still require integration tests from HTTP to the database to confirm the parts work together properly. The purpose is to allow core rules to be tested quickly and independently while still verifying end-to-end system behavior.

Boundaries also reduce the scope of change. If the API format changes, Presentation is usually the main place that changes; if switching from JPA to JDBC, the persistence adapter can change while the use case continues working against the same contract; if ordering rules change, Domain is the appropriate place to update and test.

## 8. Costs and Limitations of Layered Architecture

Layering brings clarity, testability, and change isolation, but it also introduces additional structure. A request DTO may be converted into a command, then into a domain object, and finally into a persistence entity. If each class merely forwards data without protecting a meaningful boundary, the project ends up with excessive boilerplate and requires navigating through many files to understand a simple operation.

For small applications with few rules and a single storage mechanism, a leaner structure may make more sense. When business logic grows more complex, when there are multiple ways requests enter the system, or when interfaces and infrastructure need to evolve independently, clearly separating layers generally delivers benefits that outweigh the cost.

Not every application needs a rich domain model, nor does using layered architecture require adopting Domain-Driven Design. DDD is a set of practices for modeling and organizing a business domain that can be combined with many architectures. The decision of how many layers to separate should be based on actual complexity, boundaries of change, and the system's testing needs.

## 9. How to Self-Assess Whether a Design Is Layered or Just Has Folders

When examining a feature in a codebase, trace a concrete request and ask yourself:

1. Which component receives external communication, and which component orchestrates the use case?
2. Where do business rules live? Can they be invoked and tested without starting an HTTP server or a database?
3. What contracts does the business logic need to store or retrieve data? Where are JPA, SQL, or HTTP client details placed?
4. Do the layers depend in the agreed direction? Are there reverse imports or circular dependencies?
5. If the interface, business rules, or storage technology changes, which parts of the code actually have to change?

If the only answers are "the class sits in the `service` folder" or "the project has `controller` and `repository` folders," you only know how files are arranged. To conclude there is a layered architecture, you need to see separated responsibilities, contracts between parts, and dependency rules maintained in the actual processing flow.

## Key Takeaways

- Layered architecture divides a system into **logical** layers according to responsibilities and dependency rules.
- Presentation handles communication; Application orchestrates use cases; Domain holds business rules; Data Access/Infrastructure handles integration and storage. These are common roles, not a mandatory layer count.
- Package or folder names are only a way of laying out source code. They do not guarantee that responsibilities are properly separated.
- Layer describes logical structure; tier describes deployment or runtime execution.
- Layering helps limit the impact of changes and supports testing, but it must be balanced against indirection cost and application complexity.
