# Closed Layering: Using Only Adjacent Layers According to Chosen Rules

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, which aims to help learners organize software using layered architecture. In the **Layer Boundaries and Rules** chapter, we examine a specific rule: a layer may only use the API of an adjacent layer following the prescribed dependency direction. That rule is commonly called *closed layering*.

## 1. What Does Closed Layering Mean?

A layered architecture divides source code into groups with different responsibilities. For instance, the presentation layer receives HTTP requests, the application layer orchestrates use cases, the domain layer enforces business rules, and the data access layer communicates with the database.

In a closed layering model, a layer may only call or depend directly on the next permitted layer. An upper layer cannot skip an intermediate layer to call a lower layer directly. If the chosen order is `Presentation → Application → Domain → Data Access`, an HTTP request must go through the application API before reaching business logic; presentation does not query the data store on its own.

The key point is to explicitly write down **what counts as adjacent and which dependency directions are allowed**. Package names, layer counts, or folder locations do not create rules by themselves. Two projects may both have `controller`, `service`, and `repository` packages while applying two completely different dependency policies.

Closed layering is often contrasted with *open layering*. In an open model, a layer may be allowed to bypass an intermediate layer to use a lower one. For instance, a controller might call a repository directly. That can reduce some forwarding layers, but it also allows multiple places in the application to access data directly and makes business rules prone to scattering. Neither model automatically fits every system; what matters is choosing and enforcing a consistent policy.

## 2. Choosing Boundaries and Dependency Direction

To illustrate, let us select four responsibility groups for an order management application:

| Group | Responsibility | Direct APIs Permitted to Use |
|---|---|---|
| Presentation | Receive HTTP requests, validate input format, convert requests/responses | Application APIs |
| Application | Orchestrate use cases, manage transaction boundaries, coordinate steps | Domain APIs |
| Domain | Model business concepts and invariants | Domain types and ports owned by Domain |
| Infrastructure / Data Access | Implement ports, map data, and interact with JPA, SQL, or external services | Domain ports and required infrastructure libraries |

In this example, `OrderRepository` is a port declared by Domain; an adapter in Infrastructure implements that port. Therefore, the chosen source-code dependency graph is:

```mermaid
flowchart TD
    P[Presentation] --> A[Application]
    A --> D[Domain API: models and repository port]
    I[Infrastructure: JPA adapter] -. implements .-> D
    I --> DB[(Database)]
```

Solid arrows denote source code using the target group's API. The dashed arrow denotes the adapter depending on the contract it implements. Under this policy:

- Presentation is allowed to call Application, but must not directly import Domain types or Infrastructure adapters.
- Application is allowed to use Domain APIs, including the repository port, but does not depend on concrete JPA classes.
- Domain does not depend on Spring MVC, Spring Data, JPA, or Infrastructure packages.
- Infrastructure is allowed to depend on the Domain port to implement it and may use persistence libraries.

This organization uses dependency inversion at the storage boundary. The `OrderRepository` contract belongs to Domain; `JpaOrderRepositoryAdapter` belongs to Infrastructure. At runtime, Spring injects the adapter wherever `OrderRepository` is needed. Consequently, Application only knows the domain contract even though method calls are executed by the adapter object. Be sure to distinguish compile-time type dependencies in source code from the executing object injected at runtime.

Another project might place the repository contract in Application or choose a traditional layering style with a different dependency direction. In that case, adjust the rule table and checks accordingly. Do not declare that a layer can only use adjacent layers while quietly allowing imports of more distant classes.

## 3. Processing Flow in a Java/Spring Application

Suppose a client sends `POST /orders` to create an order. The processing flow can proceed as follows:

1. `OrderController` receives the request, validates HTTP data structure, and creates a use case command.
2. `PlaceOrderUseCase` orchestrates the operation, opens a transaction boundary, and calls the Domain API.
3. The `Order` model checks invariants such as requiring at least one line item and valid quantities.
4. The use case calls the `OrderRepository` port declared in Domain.
5. Spring supplies `JpaOrderRepositoryAdapter` as the port implementation. The adapter converts the domain model into a persistence entity and calls Spring Data JPA.
6. Spring Data JPA performs the database operation; the result flows back through the layers according to the chosen contracts.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as OrderController
    participant A as PlaceOrderUseCase
    participant D as Order / OrderRepository port
    participant I as JpaOrderRepositoryAdapter
    participant DB as Database
    C->>P: POST /orders
    P->>A: handle(command)
    A->>D: Order.place(...)
    D-->>A: Valid Order
    A->>I: orders.save(order) via interface
    Note over A,I: Spring injects adapter; Application only depends on Domain's OrderRepository
    I->>DB: Save entity via Spring Data JPA
    DB-->>I: Save result
    I-->>A: Done
    A-->>P: OrderId
    P-->>C: HTTP response
```

The sequence diagram describes executing objects at runtime. In source code, `PlaceOrderUseCase` only references `OrderRepository`; it does not need to know about `JpaOrderRepositoryAdapter` or `EntityManager`. This is an important boundary that lets you swap persistence mechanisms without forcing the application layer to change.

### Domain Contract and Storage Adapter

A simple port can be declared in the Domain package:

```java
package com.example.orders.domain;

public interface OrderRepository {
    void save(Order order);
}
```

The use case coordinates the operation and relies on that contract:

```java
package com.example.orders.application;

import com.example.orders.domain.Order;
import com.example.orders.domain.OrderRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderUseCase(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public OrderId handle(PlaceOrderCommand command) {
        Order order = Order.place(command.customerId(), command.lines());
        orders.save(order);
        return order.id();
    }
}
```

`Order.place(...)` is responsible for protecting order invariants. The use case decides the order of steps and transaction boundaries. The repository port describes the capability to save an order without making Domain or Application depend on JPA details.

An adapter in Infrastructure can implement the port as follows:

```java
package com.example.orders.infrastructure.persistence;

import com.example.orders.domain.Order;
import com.example.orders.domain.OrderRepository;
import org.springframework.stereotype.Repository;

@Repository
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;
    private final OrderMapper mapper;

    JpaOrderRepositoryAdapter(
            SpringDataOrderJpaRepository jpa,
            OrderMapper mapper) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        jpa.save(mapper.toEntity(order));
    }
}
```

`SpringDataOrderJpaRepository` works with persistence entities; `OrderMapper` converts between entities and the domain model. These types live in Infrastructure. Thanks to constructor injection, Spring finds the bean implementing `OrderRepository` and provides it to `PlaceOrderUseCase` at application startup.

The example above illustrates boundaries, not a mandatory package structure. A system may need multiple ports, multiple adapters, or a different mapping approach. Keep the core principle intact: a calling class only knows the permitted API at its boundary.

## 4. Spotting Layer-Skipping Violations

The following examples violate the chosen policy:

```java
@RestController
class OrderController {
    // Violation: Presentation directly knows Spring Data / Infrastructure.
    private final SpringDataOrderJpaRepository repository;
}
```

The controller could then query or write data itself, risking scattering business rules, error handling, and transactions across multiple endpoints. Another violation is Application importing `JpaOrderRepositoryAdapter` directly; this forces the use case to know the concrete persistence mechanism and makes swapping adapters harder.

Domain should also not import `OrderController`, HTTP DTOs, `JpaRepository`, or ORM-only entities. If the domain model depends on such types, protocol or storage technology changes can leak into business rules.

Not every call through an interface is automatically valid. Check which boundary the interface belongs to, who owns the contract, and where the implementation lives. Placing an interface in the `application` package while declaring a method containing `EntityManager` still leaks infrastructure details.

## 5. Enforcing Rules Through Structure and Architecture Tests

Layering rules should be reflected in source code structure and verified automatically. For a small application, separate packages and code review conventions may suffice initially. As the system grows, Gradle/Maven modules, the Java Platform Module System, or ArchUnit can be used to prevent unauthorized dependencies.

The example below illustrates several prohibitions using ArchUnit; package names should match the actual project:

```java
@AnalyzeClasses(packages = "com.example.orders")
class LayerRulesTest {

    @ArchTest
    static final ArchRule presentation_does_not_skip_layers =
        noClasses().that().resideInAPackage("..presentation..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..domain..", "..infrastructure..");

    @ArchTest
    static final ArchRule application_does_not_use_infrastructure =
        noClasses().that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..infrastructure..");

    @ArchTest
    static final ArchRule domain_is_independent =
        noClasses().that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "..presentation..", "..application..", "..infrastructure..",
                "org.springframework..", "jakarta.persistence..", "javax.persistence..");
}
```

These rules inspect dependencies that ArchUnit detects in bytecode. They do not replace behavioral tests or checking runtime dependency injection configuration. If a project has an approved exception, express the exception as a specific rule, limit its scope, and document the reason so it does not become an arbitrary shortcut.

Combine architecture checks with appropriate types of tests:

- **Domain unit tests:** verify `Order` invariants with JUnit, without Spring or a database.
- **Application unit tests:** pass a fake or mock `OrderRepository` to verify the use case calls the right operations and handles outcomes appropriately.
- **Infrastructure integration tests:** verify the adapter maps and saves/reads data against a test database.
- **Presentation tests:** verify endpoints translate requests into commands, call the right use case, and produce appropriate HTTP responses.
- **Architecture tests:** verify packages or modules do not create dependencies crossing defined boundaries.

These tests answer different questions: is the business logic right, is the application flow right, does the adapter communicate properly with external systems, and does the codebase comply with the layering policy?

## 6. Benefits and Costs of Closed Layering

Closed layering makes request paths predictable. Controllers cannot access the database directly; use cases have a single orchestration point; storage details stay behind adapters. When changing HTTP protocols or persistence technologies, the blast radius is usually smaller if contracts are designed to be stable.

This rule also makes testing and reviewing easier. Readers can tell which APIs a class is allowed to know, and architecture tests can catch a wrong-layer import early before it spreads.

In return, closed layering can introduce extra interfaces, adapters, and forwarding calls. A simple read operation may have to traverse several classes; if classes merely forward data without protecting any responsibility, the structure becomes heavy. Misplacing contracts can also make the domain layer depend on storage concepts or make it harder for the application layer to coordinate use cases.

Therefore, there is no need to create an interface for every class or force every application to use the same number of layers. Place boundaries where there is a clear reason: independent change, business rules needing protection, external technology needing isolation, or multiple adapters implementing the same contract. In a small system, several responsibilities can live in the same module while still being separated by APIs and dependency conventions.

Layers are also logical boundaries in source code, not necessarily separate processes or servers. A Spring Boot application can run inside a single JVM and deploy as one artifact while still maintaining Presentation, Application, Domain, and Infrastructure layers. Splitting into multiple deployment tiers is a separate deployment decision that introduces network, operational, and latency costs.

## 7. How to Decide and Review Rules

When applying closed layering to a module, answer these questions in order:

1. Which responsibilities are separated into layers or modules? Names must reflect actual responsibilities.
2. For each layer, which adjacent layer's API is it allowed to use? Are any inverted dependencies allowed, such as an adapter implementing a port?
3. Which layer owns the contract? Does the contract contain framework types or storage details?
4. Are there call paths bypassing the chosen APIs, such as a controller accessing a repository or application importing a JPA adapter?
5. Which rules can be verified with module boundaries or architecture tests, and which exceptions need to be documented?

A good rule is specific enough that another team member can determine whether an import is valid. If two people look at the same diagram and reach two different conclusions about whether one layer can call another, the boundary or dependency direction still needs clarification.

## 8. Key Takeaways

Closed layering restricts usage between layers to permitted adjacent APIs. Its value lies in an explainable and verifiable dependency path: presentation forwards requests to application, application orchestrates through domain APIs, and infrastructure adapters implement required ports. Define dependency directions clearly, distinguish source-code contracts from runtime-injected objects, and protect the rules with module structure and architecture checks. Layer count and port placement are contextual design choices, not a rigid formula for every system.
