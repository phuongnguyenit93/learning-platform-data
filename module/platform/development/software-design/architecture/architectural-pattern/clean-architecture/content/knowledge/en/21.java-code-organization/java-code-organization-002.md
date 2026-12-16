# Designing Domain, Application, Adapter, and Bootstrap Modules by System Scale

## Learning Objectives

After this lesson, you will be able to:

- Distinguish the responsibilities of domain, application, adapter, and bootstrap in a Clean Architecture system.
- Place classes, interfaces, and packages in the right locations based on role and dependency direction.
- Organize code in a small application, a multi-module system, and a modular monolith with multiple bounded contexts.
- Design input ports, output ports, and adapters so frameworks or storage technologies can be swapped without changing business policies.
- Enforce structure using build rules, unit tests, integration tests, and architecture tests.

The code examples use Java 17 or higher to demonstrate records and modern collection APIs.

## 1. Module Organization Is How the Dependency Rule Is Enforced

Clean Architecture requires source code dependencies to point inward toward business policies. Domain describes the core business; application orchestrates use cases; adapters translate between the outside world and internal contracts; bootstrap wires concrete components into a runnable application.

A folder structure named domain, application, adapter, and bootstrap does not automatically create Clean Architecture. What decides it is whether the modules maintain the right boundaries and dependency direction. For example, if a class in domain imports Spring, JPA, or a REST API DTO, the boundary is broken even though the class resides in the domain folder.

In the diagrams below, arrows indicate source code dependency direction: the component on the left knows about and calls the component on the right.

~~~text
adapter.in.web -----------+
                          v
                      application ------> domain
                          ^
                          |
adapter.out.persistence --+

bootstrap ------> application
bootstrap ------> adapter.in.web
bootstrap ------> adapter.out.persistence
~~~

Application defines the contracts that use cases need. Outer adapters implement those contracts. Bootstrap knows the concrete implementations to instantiate and connect the object graph. Domain does not need to know that application, adapters, or bootstrap exist.

A practical rule for deciding where a class belongs is to ask: “Who needs this capability, and who is responsible for this rule?”. A rule such as an order cannot have empty order lines belongs to domain. Translating an HTTP request into a place-order command belongs to an inbound adapter. Saving an order is a capability the use case needs, so application defines the corresponding port and the persistence adapter implements it.

## 2. Four Areas of Responsibility

### 2.1. Domain: Business Models and Rules

Domain contains concepts that are meaningful in the business language:

- Entities and aggregates protect state consistency.
- Value objects represent values with explicit rules, such as Money, OrderId, or EmailAddress.
- Domain services handle rules that do not naturally belong to a specific entity.
- Domain events record a business event that has occurred.
- Specifications or policies can express reusable business rules.

Domain should not depend on Spring, Hibernate, Jakarta Persistence, servlets, JSON, SQL, or message broker clients. These technologies are implementation details and may vary across environments.

For example, an order line must have a valid SKU and a positive quantity. That rule is protected directly in the model:

~~~java
package com.acme.shop.order.domain;

public record OrderLine(String sku, int quantity) {
    public OrderLine {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be positive");
        }
    }
}
~~~

OrderId is a value object maintaining an explicit identifier type in the domain:

~~~java
package com.acme.shop.order.domain;

import java.util.Objects;
import java.util.UUID;

public record OrderId(UUID value) {
    public OrderId {
        Objects.requireNonNull(value);
    }
}
~~~

The Order aggregate continues to protect its own rules:

~~~java
package com.acme.shop.order.domain;

import java.util.List;
import java.util.Objects;

public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;

    private Order(OrderId id, List<OrderLine> lines) {
        this.id = Objects.requireNonNull(id);
        this.lines = List.copyOf(lines);
    }

    public static Order place(OrderId id, List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException(
                "An order must contain at least one line"
            );
        }
        return new Order(id, lines);
    }

    public OrderId id() {
        return id;
    }

    public List<OrderLine> lines() {
        return lines;
    }
}
~~~

OrderId can be a dedicated value object. Domain classes should enforce invariants via constructors, factory methods, and behaviors named in the business language. There is no need to create an interface for every entity; create abstractions only when there is a boundary or genuine polymorphic behavior.

### 2.2. Application: Use-Case Orchestration

Application expresses what the system does for a business request. Each use case typically has a clear input, coordinates domain objects and required ports, manages the execution flow, and returns a result to the caller.

Application typically contains:

- Input ports: contracts called by inbound adapters, such as PlaceOrderUseCase.
- Use-case services: implement the business flow of the use case.
- Output ports: contracts the use case needs from the outside, such as OrderRepository or PaymentGateway.
- Commands, queries, results, and data types serving the use-case boundary.
- Use-case-level decisions such as transaction boundaries or authorization checks. Concrete framework mechanisms for opening transactions should be provided via configuration, decorators, or adapters to avoid making the use case depend on Spring solely for transactions.

Application should not accept HttpServletRequest, return ResponseEntity, or depend directly on a Spring Data repository. It works with data types and contracts defined by inner layers.

For example, the input port and command of the place-order use case reside in application:

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.PlaceOrderResult;

public interface PlaceOrderUseCase {
    PlaceOrderResult handle(PlaceOrderCommand command);
}
~~~

~~~java
package com.acme.shop.order.application;

import java.util.List;
import java.util.UUID;

public record PlaceOrderCommand(
    UUID orderId,
    List<Line> lines
) {
    public record Line(String sku, int quantity) {}
}
~~~

The use-case result also belongs to application so inbound adapters do not have to depend directly on domain types:

~~~java
package com.acme.shop.order.application;

import java.util.UUID;

public record PlaceOrderResult(UUID orderId) {}
~~~

The use case needs to save the order, so application defines an output port:

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Order;

public interface OrderRepository {
    void save(Order order);
}
~~~

The use-case service orchestrates the domain and output port:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.PlaceOrderResult;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.OrderId;
import com.acme.shop.order.domain.OrderLine;

public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        var lines = command.lines().stream()
            .map(line -> new OrderLine(line.sku(), line.quantity()))
            .toList();

        var order = Order.place(new OrderId(command.orderId()), lines);
        orders.save(order);
        return new PlaceOrderResult(order.id().value());
    }
}
~~~

The example omits transactions, inventory checks, and error handling to focus on dependency boundaries. In a real application, clearly define which use cases open transactions and which business errors are returned to inbound adapters.

### 2.3. Adapter: Translating Between Contracts and Technology

Adapters are where external data, protocols, and APIs are converted into contracts understood by application or domain. There are two common groups:

**Inbound adapters (driving/primary adapters)** trigger a use case. Examples: REST controllers, GraphQL resolvers, CLI handlers, message consumers, or admin CLI interfaces. Inbound adapters read external formats, validate structure, translate into commands/queries, and invoke input ports.

**Outbound adapters (driven/secondary adapters)** fulfill a capability requested by a use case. Examples: JPA adapters, JDBC, HTTP clients calling payment services, object storage, or message publishers. Outbound adapters implement output ports defined by application.

The REST controller only needs to know the input port:

HTTP DTOs belong to the web adapter package. Each record can be placed in its own file:

~~~java
package com.acme.shop.order.adapter.in.web;

import java.util.List;
import java.util.UUID;

record CreateOrderRequest(UUID orderId, List<Line> lines) {
    record Line(String sku, int quantity) {}
}

record CreateOrderResponse(UUID orderId) {}
~~~

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
final class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<CreateOrderResponse> create(
        @RequestBody CreateOrderRequest request
    ) {
        var command = new PlaceOrderCommand(
            request.orderId(),
            request.lines().stream()
                .map(line -> new PlaceOrderCommand.Line(
                    line.sku(), line.quantity()
                ))
                .toList()
        );

        var result = placeOrder.handle(command);
        return ResponseEntity.accepted()
            .body(new CreateOrderResponse(result.orderId()));
    }
}
~~~

CreateOrderRequest and CreateOrderResponse are web adapter data types. They should not be used as domain entities or internal commands if doing so makes application depend on HTTP formats.

The persistence adapter implements the output port. JPA entities and mappers belong to the adapter:

~~~java
package com.acme.shop.order.adapter.out.persistence;

import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.Order;
import org.springframework.stereotype.Repository;

@Repository
final class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository repository;

    JpaOrderRepositoryAdapter(SpringDataOrderJpaRepository repository) {
        this.repository = repository;
    }

    @Override
    public void save(Order order) {
        repository.save(OrderJpaMapper.toEntity(order));
    }
}
~~~

OrderJpaMapper converts between Order and OrderJpaEntity. Consequently, changing schemas, ORMs, or databases mainly affects the persistence adapter. Domain does not need JPA annotations or to carry lazy-loading proxies.

### 2.4. Bootstrap: Wiring the Application

Bootstrap is the composition root: where components are created, implementations selected, and dependencies connected. For a Spring Boot application, this area typically contains the startup class, bean configuration, environment configuration, and integration configuration.

Example use-case configuration:

~~~java
package com.acme.shop.bootstrap;

import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.application.service.PlaceOrderService;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class OrderWiring {
    @Bean
    PlaceOrderUseCase placeOrderUseCase(OrderRepository orders) {
        return new PlaceOrderService(orders);
    }
}
~~~

Spring can discover JpaOrderRepositoryAdapter via component scanning and pass that implementation into the configuration bean. The startup class should be placed in the root package com.acme.shop or configure scanBasePackages so Spring scans both bootstrap and the adapters in corresponding subpackages. In another environment, the composition root can choose a mock adapter or another adapter without modifying the use case.

Bootstrap is allowed to know concrete adapters because its job is to wire them. However, business logic should not move into configuration or startup classes.

## 3. A Complete Vertical Slice Across Areas

For the place-order use case, the processing flow passes through components as follows:

~~~text
HTTP request
    |
    v
OrderController                 adapter.in.web
    |
    v
PlaceOrderUseCase               application input port
    |
    v
PlaceOrderService               application
    |
    +------> Order / OrderLine  domain
    |
    v
OrderRepository                 application output port
    ^
    |
JpaOrderRepositoryAdapter       adapter.out.persistence
    |
    v
Spring Data / database

ShopApplication + OrderWiring   bootstrap
    |
    +------ creates PlaceOrderService
    +------ provides OrderRepository implementation
    +------ starts the application
~~~

Controller does not call JpaOrderRepositoryAdapter directly. PlaceOrderService knows neither HTTP nor JPA. Both depend on contracts appropriate to their roles. This enables replacing REST with a message consumer, or replacing JPA with JDBC, without rewriting ordering rules.

## 4. Package and Module Structure by Scale

There is no single optimal module count for every project. Start with business boundaries and dependency control requirements; split physical modules only when doing so brings clear benefits for builds, ownership, or deployment.

### 4.1. Small Systems: One Build Module, Multiple Packages

For a simple application, a small team, and a single deployment unit, one Gradle/Maven module suffices. Maintain boundaries via packages and import conventions:

~~~text
com.acme.shop
├── order
│   ├── domain
│   │   ├── Order.java
│   │   ├── OrderId.java
│   │   └── OrderLine.java
│   ├── application
│   │   ├── PlaceOrderCommand.java
│   │   ├── port
│   │   │   ├── in
│   │   │   │   └── PlaceOrderUseCase.java
│   │   │   └── out
│   │   │       └── OrderRepository.java
│   │   └── service
│   │       └── PlaceOrderService.java
│   └── adapter
│       ├── in
│       │   └── web
│       │       ├── OrderController.java
│       │       └── CreateOrderRequest.java
│       └── out
│           └── persistence
│               ├── JpaOrderRepositoryAdapter.java
│               ├── OrderJpaEntity.java
│               └── OrderJpaMapper.java
└── bootstrap
    ├── ShopApplication.java
    └── OrderWiring.java
~~~

Organizing by feature/bounded context at the top level keeps order-related classes close together. Inside the feature, domain, application, and adapter packages clarify architectural boundaries. As the number of features grows, the team can apply the same convention to catalog, payment, or shipping.

At this scale, code reviews and architecture tests can serve as the primary guardrails. Still, do not let a shared package like service, controller, or repository become a container for all features; that forces a business change to hunt for classes across multiple technical areas and blurs ownership.

### 4.2. Medium Systems: Splitting Modules When Build-Time Enforcement Is Needed

When multiple teams develop concurrently, build times increase, or wrong dependencies must be prevented at compile time, a feature can be split into Gradle/Maven modules:

~~~text
orders-domain
orders-application
orders-adapter-web
orders-adapter-persistence
shop-bootstrap
~~~

Dependency rules can be expressed as follows:

| Module | Allowed to depend on | Should not depend on |
|---|---|---|
| orders-domain | Small Java libraries, pure domain | Application, adapter, Spring, JPA |
| orders-application | orders-domain | Concrete adapters, HTTP, ORM |
| orders-adapter-web | orders-application | Persistence adapter |
| orders-adapter-persistence | orders-application, orders-domain | Web adapter |
| shop-bootstrap | Modules needed for wiring | Must not contain business rules |

In a Gradle multi-project setup, inter-module dependencies are declared explicitly using project dependencies. For instance, orders-application depends on orders-domain; orders-adapter-persistence depends on orders-application and orders-domain; shop-bootstrap depends on application and the adapters to instantiate. Do not declare a reverse dependency from domain to adapter merely for import convenience.

Splitting physical modules creates stronger constraints than packages, but also increases build configuration, maintenance time, and the number of contracts to manage. Split only when the team genuinely needs the compiler/build to forbid a class of dependencies, needs independent ownership, or has differing change cadences. Without those needs, package boundaries within a single module can still be a good choice.

### 4.3. Large Systems: Modular Monolith by Bounded Context

With many business capabilities and multiple teams, organize by bounded context first, then maintain the layers inside each context:

~~~text
modules
├── orders
│   ├── domain
│   ├── application
│   ├── adapter
│   │   ├── in
│   │   └── out
│   └── module-api
├── catalog
│   ├── domain
│   ├── application
│   ├── adapter
│   └── module-api
├── payments
│   ├── domain
│   ├── application
│   ├── adapter
│   └── module-api
└── platform-bootstrap
~~~

Each bounded context owns its own models and rules. Orders should not directly access Payments' internal repositories or entities. If Orders needs payment, it uses a published contract, calls through a port, or exchanges integration events. module-api should only expose data types and operations needed for integration; do not turn it into a place to share all internal models.

A modular monolith can still be deployed as a single application. Module boundaries allow teams to change and control dependencies independently without paying distributed operational costs. Split into independently deployed services only when there are clear needs for ownership, load scaling, release cycles, fault isolation, or security boundaries. Having many packages or many developers alone is not enough to justify microservices.

## 5. Placing Interfaces and Data Types on the Right Side

A common mistake is placing every interface in a package named interfaces or adapters. The proper location depends on who needs the contract:

- Input ports belong to application because inbound adapters need a contract to invoke the use case.
- Output ports belong to application or domain depending on the concept and responsibility. If it is a capability needed by a use case, it typically goes in application.
- Output port implementations belong to adapters because they depend on specific technologies.
- REST DTOs, message schemas, or persistence entities belong to their respective adapters.
- Entities, value objects, and domain events belong to domain when they express business language and rules.

Do not create an interface just to rename a class or give every class an IThing/Thing pair. Abstractions are useful when they mark a boundary, invert dependencies, or allow meaningful replacement of implementations.

Also distinguish domain events from integration events. Domain events describe something that happened within the business model. Integration events are contracts published outside a bounded context; they are typically mapped from domain events by an adapter and have their own schema, versioning, and compatibility rules. Do not broadcast internal entity classes directly over a message broker.

## 6. Enforcing Boundaries with Tests and Builds

Each area needs the appropriate kind of testing:

| Area | Appropriate test | What to verify |
|---|---|---|
| Domain | Unit test | Invariants, valid states, business rules |
| Application | Unit test with fake/mock ports | Use-case flow, port invocations, result and error handling |
| Adapter | Integration test | Mapping, queries, HTTP/message contracts, technology configuration |
| Bootstrap | Context/startup test | Dependencies are wired properly, application starts up |
| Entire architecture | Architecture test and build rules | No dependencies crossing boundaries in reverse |

Example using ArchUnit to prevent domain from depending on frameworks and application from depending on adapters:

~~~java
import com.tngtech.archunit.junit.AnalyzeClasses;
import com.tngtech.archunit.junit.ArchTest;
import com.tngtech.archunit.lang.ArchRule;

import static com.tngtech.archunit.lang.syntax.ArchRuleDefinition.noClasses;

@AnalyzeClasses(packages = "com.acme.shop")
class ArchitectureRulesTest {
    @ArchTest
    static final ArchRule domainMustNotUseFrameworks =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.springframework..",
                "jakarta.persistence.."
            );

    @ArchTest
    static final ArchRule applicationMustNotDependOnAdapters =
        noClasses()
            .that().resideInAPackage("..application..")
            .should().dependOnClassesThat()
            .resideInAPackage("..adapter..");
}
~~~

The rules above are a starting point; adjust package patterns to match the actual structure. If Gradle/Maven modules are already separated, dependency declarations should prevent most wrong dependency directions right in the build. Architecture tests remain useful for protecting package-level rules, checking exceptions, and preventing someone from accidentally relaxing module dependencies.

Do not check only that packages have the right names. A class can sit in adapter while still being called directly by application via its concrete type. Checks must focus on actual dependencies and the contracts used.

## 7. Roadmap for Refactoring an Existing System

You can transition incrementally while keeping the application running:

1. Pick a moderately scoped use case, such as placing an order, and describe the current flow from input to database.
2. Identify business rules that must remain stable; move entities, value objects, and invariants into pure Java domain.
3. Extract orchestration flow into a use case in application. Replace direct framework calls with appropriate input/output ports.
4. Move REST controllers, message consumers, and persistence implementations into adapters. Write mappers at boundaries to convert DTOs and persistence entities.
5. Move dependency injection configuration and implementation selection into bootstrap.
6. Write unit tests for domain and application, integration tests for adapters, and then add architecture rules to prevent regression of dependencies.
7. Repeat per use case or bounded context. Split Gradle/Maven modules only when package boundaries are stable and there is a specific build or ownership need.

At each step, keep the application buildable and runnable. If a class contains both business rules and database calls, separate responsibilities along a small slice rather than moving files in bulk based solely on package names.

## 8. Signs of Poor Module Organization

| Sign | Consequence | Remedy |
|---|---|---|
| Domain imports framework annotations or classes | Business rules coupled to technology | Remove framework dependencies from domain; map in adapter |
| Application calls concrete JPA repositories | Use case depends on storage details | Define output port on the inside, implement in adapter |
| Controller contains pricing or order status calculations | Rules locked into HTTP protocol | Move rules to domain, orchestrate in application |
| A common package holds DTOs, entities, and helpers for every feature | Cross-dependencies and ambiguous ownership | Move data types back to the bounded contexts that own them |
| Modules import each other in a cycle | Hard-to-control builds, unclear boundaries | Re-establish owners of abstractions and integration contracts |
| Bootstrap contains business decision logic | Configuration becomes an implicit use case | Move decisions into domain/application |
| Creating too many tiny modules | Complex builds and configurations | Merge modules when there is no real need for independence |

A package with the right name but wrong dependencies is still wrong architecture. Conversely, a single-module application can maintain Clean Architecture if contracts, dependency directions, and tests are clearly upheld.

## 9. Design Review Checklist

Before accepting a structural change, verify:

- [ ] Domain expresses business rules and does not depend on frameworks or adapters.
- [ ] Application has clear use cases, input ports, and required output ports.
- [ ] Inbound adapters translate requests/messages into use-case calls.
- [ ] Outbound adapters implement ports and keep technical details on the outside.
- [ ] DTOs, persistence entities, and integration schemas do not leak into domain.
- [ ] Bootstrap is where implementations are wired and the application is configured.
- [ ] There are no dependency cycles between packages or modules.
- [ ] Tests verify both use-case behavior and dependency rules.
- [ ] Module granularity matches team size, build, and deployment requirements.

## 10. Practice Exercise

An existing e-commerce system has an OrderService class that simultaneously receives REST requests, checks ordering rules, writes data via Spring Data JPA, and calls a payment service. Propose how to reorganize it across the four areas.

In your answer:

1. Indicate which rules belong to domain and which orchestration steps belong to application.
2. Propose an input port and at least two output ports needed by the use case.
3. Identify the corresponding inbound adapter and outbound adapters.
4. Indicate which classes go in bootstrap to wire implementations.
5. Choose a package or module structure suitable for the team size and explain why.
6. Name at least two architecture rules or test types that prevent wrong dependencies from returning.

A good design must make clear who owns each contract, the dependency direction of each module, and where conversions occur between business models and external technologies.
