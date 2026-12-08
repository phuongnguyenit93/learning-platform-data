# Separating the UI Module from the Business Module

In an MVC application, the UI receives interactions and presents results; the business layer decides which data is valid and which actions are permitted. When these two responsibilities are mixed in the same module, UI changes can affect business rules, while new business logic easily gets duplicated across multiple Controllers.

Separating the UI module from the business module establishes a clear boundary: the UI part knows how to accept and present data; the business part knows how to fulfill an application goal. The two parts communicate through intentional contracts such as commands, queries, and DTOs. Consequently, the same business logic can be invoked from an HTML page, an API, a background job, or another communication channel.

This lesson explains how to define module boundaries, organize dependencies, design contracts between parts, and implement them in Java within a web MVC application.

## 1. Objectives

After this lesson, you will be able to:

- Explain why the UI module needs to be separated from the business module.
- Distinguish the responsibilities of presentation, application, domain, and infrastructure.
- Design dependency directions so that business rules do not depend on UI frameworks.
- Define input and output contracts between Controllers and use cases.
- Organize Java packages or modules by responsibility and by feature.
- Recognize signs of inverted dependencies and mixed responsibilities.
- Independently test the UI, use cases, and business rules.

## 2. Why Separate the UI from Business Logic?

Consider an order management system. Customers can create orders through a web page, a mobile app, or a partner API. Despite the different entry points, the rules must be applied consistently:

- An order must have at least one line before confirmation.
- The quantity of each line must be positive.
- Prices are retrieved from a trusted data source.
- Users may only act on orders they are authorized to access.
- Confirmed orders cannot be modified in ways that corrupt transaction history.

If these rules are written directly inside the web page Controller, a new API may have to duplicate them. A change in presentation or framework might also force changes to ordering logic even though the business rules have not changed.

Separating modules solves those issues:

1. **Reduces change propagation.** Editing a template or route does not alter ordering rules.
2. **Reuses business logic.** Multiple entry points can call the same use case.
3. **Focused testing.** Business rules can be tested without starting a web server or UI.
4. **Controls contracts.** Only necessary data is allowed across the boundary.
5. **Manages dependencies.** Web frameworks and ORMs sit on the outside, without dictating the business model.
6. **Facilitates task division.** UI and business teams can develop against an agreed contract.

Separating modules does not mean every class must live in a separate project. A module can be a package within the same application, a Gradle subproject, a Maven module, or an independent service. The degree of separation should match scale, release lifecycle, and deployment needs.

## 3. Distinguishing Responsibilities in an MVC Application

An MVC application can be organized into multiple layers or modules. A common breakdown consists of presentation, application, domain, and infrastructure.

| Part | Responsibility | Examples |
|---|---|---|
| Presentation / Web | Receive requests, binding, communication validation, presentation, and response creation | Controller, request DTO, View Model, template |
| Application | Orchestrate user goals and application-level business steps | CreateOrderUseCase, command, query |
| Domain | Represent core concepts, state, and rules | Order, OrderLine, Money, OrderPolicy |
| Infrastructure | Connect external systems and implement access ports | JPA repository adapter, email gateway, HTTP client |

### 3.1. Presentation Module

The presentation module is responsible for communicating with users or clients. In a server-rendered web application, it typically contains:

- Controllers and route configurations.
- Request DTOs or form models.
- Binding and structural input validation.
- Mappers from requests to commands or queries.
- View Models and response DTOs.
- HTML templates, CSS resources, and JavaScript.
- Logic converting application errors into HTTP responses or View messages.

Presentation needs to know HTTP, HTML, JSON, and the web framework because that is its responsibility. However, it should not independently decide core rules such as selling prices, order confirmation conditions, or business state transitions.

In Spring MVC, the Controller's org.springframework.ui.Model parameter is where attributes are placed for template use. It is an object serving the View, not the Domain Model holding business rules. Distinguish these two meanings when naming packages and data types.

### 3.2. Application Module

The application module represents the goals supported by the system, often called use cases or application services. Examples:

- Create an order.
- Cancel an order.
- Register a customer.
- Calculate a revenue report.
- Look up order details.

A use case orchestrates the necessary steps: receiving a command, checking permissions or policies, fetching required data, invoking the Domain Model, saving changes, and returning a result.

Application does not need to know whether the request came from an HTML form or JSON. It receives normalized data through a stable contract.

### 3.3. Business Module (Domain)

Domain contains concepts and rules that have meaning independent of the UI. Examples:

- Entities such as Order and Customer.
- Value objects such as Money and Address.
- State transition rules.
- Domain services or policies when a rule does not belong to a single entity.
- Domain events when expressing that a business occurrence has happened.

Domain should not import Controllers, Servlet API, Thymeleaf, Jackson, or ORM annotations merely to express business logic. When Domain depends on such details, framework changes can ripple into the part that needs to be most stable.

### 3.4. Infrastructure Module

Infrastructure implements the concrete connections needed by application or domain. Examples:

- Reading and writing data using JPA or JDBC.
- Sending emails through an external provider.
- Calling a payment service.
- Reading files or storing objects in storage.
- Receiving messages from a message broker.

Application can define interfaces describing what it needs, and Infrastructure provides implementations. As a result, use cases do not depend directly on a specific library or vendor.

## 4. Dependency Direction Between Modules

The essence of module separation is controlling dependency direction. The UI module may depend on application contracts to invoke business logic; application may depend on Domain; infrastructure implements interfaces required by application or domain.

A high-level diagram:

~~~mermaid
flowchart TB
    Web["Presentation / Web"]
    App["Application / Use Cases"]
    Domain["Domain Model"]
    Infra["Infrastructure Adapters"]
    DB[("Database")]
    External["External Services"]

    Web -->|"Command / Query / Result"| App
    App -->|"Rules and models"| Domain
    Infra -->|"Implements port"| App
    Infra --> DB
    Infra --> External
~~~

In this organization:

- Web calls application via commands or queries.
- Application orchestrates domain and the ports it requires.
- Infrastructure depends on inner interfaces to implement adapters.
- Domain does not depend on web, templates, database drivers, or infrastructure frameworks.

Arrows in the diagram represent source code dependencies or contract calls, not necessarily runtime data flow in every case. For example, application calls a repository interface; the implementation resides in infrastructure and is wired at runtime by the framework or composition root.

### 4.1. Dependency Inversion

The Dependency Inversion Principle (DIP) encourages high-level policies not to depend directly on low-level details. Both should depend on appropriate abstractions.

For example, the order placement use case needs to save an order. If it directly creates a JPA EntityManager or calls a framework-specific repository class, application logic is tied to infrastructure. Instead, application defines a port:

Java snippets in this article are illustrative excerpts; imports and auxiliary types not directly relevant to the boundary being explained may be omitted.

~~~java
public interface OrderRepository {
    void save(Order order);
    Optional<Order> findById(OrderId id);
}
~~~

Infrastructure implements that port with JPA:

~~~java
@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository springDataRepository;
    private final OrderPersistenceMapper mapper;

    public JpaOrderRepository(
            SpringDataOrderRepository springDataRepository,
            OrderPersistenceMapper mapper) {
        this.springDataRepository = springDataRepository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        springDataRepository.save(mapper.toEntity(order));
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return springDataRepository.findById(id.value())
            .map(mapper::toDomain);
    }
}
~~~

Interface and domain type names here are illustrative examples. What must be preserved is that the interface resides on the side owning the need, while the concrete adapter resides on the infrastructure side.

### 4.2. Composition Root Wires Modules Together

Components must be wired together when the application starts. The composition root is where the object graph is configured: which repository implementation is passed into a use case, which service is provided to a Controller, and which adapters are used.

In a Spring application, the dependency injection container typically performs wiring via constructor injection and bean configuration. The Controller does not need to instantiate repositories itself or create a JPA adapter.

~~~java
public class CreateOrderService implements CreateOrderUseCase {
    private final OrderRepository orders;
    private final ProductCatalog products;
    private final OrderIdGenerator ids;

    public CreateOrderService(
            OrderRepository orders,
            ProductCatalog products,
            OrderIdGenerator ids) {
        this.orders = orders;
        this.products = products;
        this.ids = ids;
    }

    // Use case implementation.
}
~~~

Constructor injection makes required dependencies explicit and allows swapping implementations in tests. The application class does not need Spring annotations; the startup module can register it via bean configuration. Placing @Service directly here would force the application module to depend on Spring Context.

Example configuration at the composition root:

~~~java
@Configuration
public class ApplicationConfiguration {
    @Bean
    CreateOrderUseCase createOrderUseCase(
            OrderRepository orders,
            ProductCatalog products,
            OrderIdGenerator ids) {
        return new CreateOrderService(orders, products, ids);
    }
}
~~~

## 5. Designing Contracts Between UI and Business Logic

The UI module and the business module need to exchange data, yet should not share every internal object. Clear contracts help both sides evolve more independently.

### 5.1. Request DTOs and Form Models Belong to the Communication Boundary

A Request DTO describes the data clients are permitted to send. A Form Model can add binding and validation rules serving forms. For example:

~~~java
public record CreateOrderRequest(
    String productCode,
    Integer quantity
) {}
~~~

The web module can validate structural data using Bean Validation:

~~~java
public record CreateOrderForm(
    @NotBlank String productCode,
    @NotNull @Min(1) @Max(100) Integer quantity
) {}
~~~

These types reflect the communication contract. If an API renames a field or a form adds helper info, the Domain Model does not necessarily have to change.

Do not accept Domain Entities directly from requests. Clients could submit unauthorized fields such as ownerId, status, unitPrice, or approvedBy. A dedicated DTO restricts bindable data and reduces mass assignment risks.

### 5.2. Commands and Queries Belong to Application Contracts

After checking structure and normalizing data, the Controller converts the request into a command or query understood by application.

~~~java
public record CreateOrderCommand(
    CustomerId customerId,
    ProductCode productCode,
    int quantity
) {}
~~~

A Command expresses an intent to change state, such as creating or canceling an order. A Query expresses a need to read data without requesting state changes.

Application contracts should not contain HttpServletRequest, HttpSession, ResponseEntity, Spring MVC's Model, or UI types. If a command requires the caller's identity, pass an authenticated identifier or context according to an appropriate application contract.

### 5.3. Return Values Do Not Have to Be Domain Entities

A use case can return a concise result:

~~~java
public record CreateOrderResult(
    OrderId orderId,
    OrderStatus status
) {}
~~~

The Controller maps this result into a response DTO or View Model. There is no need to expose an entire Domain Entity just to display a few fields.

For a details page, application can provide a separate query result containing the fields the screen needs. For an API, response DTOs can be versioned according to public contracts. The two result types may partially overlap without being forced to be shared.

### 5.4. Errors Across Boundaries

Domain and application should express errors in business terms or structured result types. Examples:

- Product does not exist.
- Invalid quantity.
- Order cannot be canceled in its current state.
- User does not have permission to perform the action.

The Controller or presentation layer maps errors into appropriate responses: displaying field-level errors, general notices, a 404 page, HTTP 409, or API error codes per contract.

Do not let the Domain Model decide HTTP status codes or generate HTML. The same business error can be presented differently on a web page, an API, and a background job.

## 6. Example: Separating the Order Creation Flow

Suppose a customer submits an order creation form. The flow can be organized as follows:

~~~mermaid
sequenceDiagram
    actor User as User
    participant Web as Web Controller
    participant App as CreateOrderUseCase
    participant Domain as Domain Model
    participant Port as OrderRepository port
    participant Adapter as JPA Adapter
    participant DB as Database

    User->>Web: POST /orders
    Web->>Web: Request binding and validation
    Web->>App: CreateOrderCommand
    App->>Domain: Create and confirm Order
    Domain-->>App: Valid Order
    App->>Port: save(order)
    Port->>Adapter: Call implementation
    Adapter->>DB: Persist entity
    DB-->>Adapter: Done
    Adapter-->>App: Save result
    App-->>Web: CreateOrderResult
    Web-->>User: Redirect / response
~~~

### 6.1. Domain Model Protects Rules

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private OrderStatus status;

    public Order(
            OrderId id,
            CustomerId customerId,
            List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException(
                "Order must contain at least one line"
            );
        }

        this.id = Objects.requireNonNull(id);
        this.customerId = Objects.requireNonNull(customerId);
        this.lines = new ArrayList<>(lines);
        this.status = OrderStatus.DRAFT;
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException(
                "Only a draft order can be confirmed"
            );
        }

        status = OrderStatus.CONFIRMED;
    }

    public OrderId id() {
        return id;
    }

    public CustomerId customerId() {
        return customerId;
    }

    public List<OrderLine> lines() {
        return List.copyOf(lines);
    }

    public OrderStatus status() {
        return status;
    }
}
~~~

The Domain Model does not need to know whether the order was created from an HTML page or an API. It only protects order rules.

### 6.2. Application Orchestrates the Use Case

~~~java
public interface CreateOrderUseCase {
    CreateOrderResult handle(CreateOrderCommand command);
}
~~~

The implementation can retrieve product prices from a port, create the Domain Model, and save the order:

~~~java
public class CreateOrderService implements CreateOrderUseCase {
    private final ProductCatalog products;
    private final OrderRepository orders;
    private final OrderIdGenerator ids;

    public CreateOrderService(
            ProductCatalog products,
            OrderRepository orders,
            OrderIdGenerator ids) {
        this.products = products;
        this.orders = orders;
        this.ids = ids;
    }

    @Override
    public CreateOrderResult handle(CreateOrderCommand command) {
        Product product = products.findByCode(command.productCode())
            .orElseThrow(ProductNotFoundException::new);

        Order order = new Order(
            ids.next(),
            command.customerId(),
            List.of(new OrderLine(
                product.code(),
                command.quantity(),
                product.price()
            ))
        );

        order.confirm();
        orders.save(order);

        return new CreateOrderResult(order.id(), order.status());
    }
}
~~~

Ports required by the use case can be declared in the application module:

~~~java
public interface ProductCatalog {
    Optional<Product> findByCode(ProductCode code);
}

public interface OrderIdGenerator {
    OrderId next();
}
~~~

In the example, declarations for CustomerId, ProductCode, Product, OrderLine, OrderIdGenerator, and exceptions are omitted. Code snippets are excerpts so imports and some auxiliary types are omitted as well. Actual data types and policies must fit the application's business domain. The CreateOrderService class carries no Spring annotations; the composition root registers this implementation as illustrated above.

Application does not know whether product prices are fetched from JPA, a REST API, or another service. It only depends on the ProductCatalog port.

### 6.3. Controller Only Converts and Orchestrates

~~~java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final CreateOrderUseCase createOrder;

    public OrderController(CreateOrderUseCase createOrder) {
        this.createOrder = createOrder;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateOrderForm form,
            BindingResult errors,
            @AuthenticationPrincipal AppPrincipal principal) {

        if (errors.hasErrors()) {
            return "orders/new";
        }

        CreateOrderCommand command = new CreateOrderCommand(
            new CustomerId(principal.customerId()),
            new ProductCode(form.productCode()),
            form.quantity()
        );

        CreateOrderResult result = createOrder.handle(command);
        return "redirect:/orders/" + result.orderId().value();
    }
}
~~~

The Controller does not calculate totals or update order status itself. It accepts data, checks input contracts, retrieves identity from the authentication context, creates a command, and invokes the use case.

In a complete application, the Controller needs to reload auxiliary form data on validation errors, handle presentable business errors, and map to the appropriate View or response.

### 6.4. Infrastructure Implements Ports

Example JPA adapter:

~~~java
@Repository
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository dataRepository;
    private final OrderPersistenceMapper mapper;

    public JpaOrderRepository(
            SpringDataOrderRepository dataRepository,
            OrderPersistenceMapper mapper) {
        this.dataRepository = dataRepository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        dataRepository.save(mapper.toEntity(order));
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return dataRepository.findById(id.value())
            .map(mapper::toDomain);
    }
}
~~~

The adapter is responsible for converting between the Domain Model and storage structures. Domain does not need to know table names, JPA annotations, or Spring Data entity types.

## 7. Organizing Java Packages and Modules

There are multiple ways to organize source code. What matters is that the directory structure expresses boundaries and helps readers find the right responsibility.

### 7.1. Organizing by Layer Within One Application

A small application can use a single Gradle or Maven module and divide packages:

~~~text
src/main/java/com/example/shop/
├── web/
│   ├── order/
│   │   ├── OrderController.java
│   │   ├── CreateOrderForm.java
│   │   └── OrderViewMapper.java
│   └── customer/
├── application/
│   ├── order/
│   │   ├── CreateOrderUseCase.java
│   │   ├── CreateOrderService.java
│   │   ├── CreateOrderCommand.java
│   │   └── CreateOrderResult.java
│   └── port/
│       ├── OrderRepository.java
│       ├── ProductCatalog.java
│       └── OrderIdGenerator.java
├── domain/
│   ├── order/
│   │   ├── Order.java
│   │   ├── OrderLine.java
│   │   └── OrderStatus.java
│   └── shared/
│       └── Money.java
└── infrastructure/
    ├── persistence/
    │   ├── JpaOrderRepository.java
    │   └── OrderEntity.java
    └── catalog/
        └── HttpProductCatalog.java
~~~

This structure is easy to start with and suits small or medium applications. However, packages only create organizational boundaries. Java does not automatically prevent a class in the web package from directly importing a JPA class without dependency checking rules or tools.

### 7.2. Organizing by Feature While Keeping Internal Boundaries

When an application has many business capabilities, related components can be grouped by feature:

~~~text
com/example/shop/
├── order/
│   ├── web/
│   │   ├── OrderController.java
│   │   ├── CreateOrderForm.java
│   │   └── OrderViewMapper.java
│   ├── application/
│   │   ├── CreateOrderUseCase.java
│   │   ├── CreateOrderService.java
│   │   └── CreateOrderCommand.java
│   ├── domain/
│   │   ├── Order.java
│   │   ├── OrderLine.java
│   │   └── OrderRepository.java
│   └── infrastructure/
│       ├── JpaOrderRepository.java
│       └── OrderEntity.java
├── customer/
│   ├── web/
│   ├── application/
│   ├── domain/
│   └── infrastructure/
└── shared/
    └── ...
~~~

Package-by-feature keeps code for a business capability close together and reduces navigating across multiple layer directories. Within each feature, sensible dependency directions still need to be maintained.

Do not create a giant shared package and move every hard-to-categorize class into it. Only share types or services when they have genuinely shared meaning; otherwise, keep them inside the feature owning that concept.

### 7.3. Splitting into Multiple Build Modules

When stronger boundaries are needed, multiple Gradle or Maven modules can be used:

~~~text
shop/
├── shop-domain/
├── shop-application/
├── shop-web/
├── shop-infrastructure/
└── shop-boot/
~~~

A typical build dependency diagram:

~~~mermaid
flowchart TD
    Boot["shop-boot / Composition root"]
    Web["shop-web"]
    App["shop-application"]
    Domain["shop-domain"]
    Infra["shop-infrastructure"]

    Boot --> Web
    Boot --> Infra
    Web --> App
    App --> Domain
    Infra --> App
    Infra --> Domain
~~~

In this structure, the application startup module wires components together. The web module calls application; application uses domain; infrastructure implements ports published by application or domain.

Build modules allow the compiler to enforce part of the dependency boundaries. If shop-domain does not declare a dependency on Spring Web, domain classes cannot accidentally import Controllers or web annotations from that dependency.

Splitting modules also increases build configuration, version management, and compile time. Only create multiple modules when the benefits of boundaries, reuse, or independent release are sufficiently clear.

## 8. Package-by-Layer and Package-by-Feature

The two common organization styles have different strengths and weaknesses.

| Criterion | Package-by-layer | Package-by-feature |
|---|---|---|
| Grouping approach | Groups Controllers, services, repositories by layer | Groups components by business capability |
| Visibility of overall architecture | Usually easy to see layers | Requires looking at internal structure per feature |
| Finding all code for a feature | May require traversing multiple packages | Usually more localized |
| Fit | Small applications, teams used to layer-based organization | Applications with many business capabilities and feature-oriented teams |
| Risk | Service or controller packages grow too large | Repeating structure or dividing features without clear boundaries |
| Dependency control | Requires conventions or additional tools | Still requires conventions or additional tools |

Both approaches can be combined: group by feature at the high level, then split web, application, domain, and infrastructure inside each feature. The choice should be based on how the team works and the complexity of the business logic.

## 9. Things That Should Not Cross the Boundary

Module separation is only useful when contracts between parts are controlled.

### 9.1. Do Not Pass Web Framework Types into Application

Inappropriate example:

~~~java
public interface CreateOrderUseCase {
    ResponseEntity<?> create(HttpServletRequest request);
}
~~~

Application now depends on Spring MVC and the Servlet API. It becomes difficult to invoke from a background job or another adapter. Let the Controller convert the request into a command and map the result into a response.

### 9.2. Do Not Return Domain Entities Directly to Views or APIs

Returning entities directly can expose internal fields, tie API structure to the storage model, and cause circular references during serialization. Use View Models or Response DTOs to expose only the necessary data.

### 9.3. Do Not Let Templates Execute Business Logic

Templates should focus on presentation. Do not compute prices, check permissions, or decide order statuses inside template expressions. Those rules need to be enforced in application or domain; the View only receives prepared data.

### 9.4. Do Not Let Application Depend on Repository Implementations

If a use case directly calls JpaOrderRepository, business logic becomes coupled to JPA. Define an appropriate port on the application or domain side, then place the implementation in infrastructure.

### 9.5. Do Not Use a DTO as a Domain Model Just Because Fields Match

DTOs describe communication contracts, whereas Domain Models protect rules and state. An API change should probably not alter a business entity. Matching names or matching fields does not mean two classes share the same responsibility.

### 9.6. Do Not Create Interfaces for Every Class

Module separation does not require every service to have an interface. An interface is valuable when it represents a boundary, a port, a contract used by multiple implementations, or a meaningful substitution point. If an interface merely mirrors a single implementation without creating a useful boundary, it can make the code more complex.

## 10. Testing Along Module Boundaries

When the UI module and business module are clearly separated, each part can be tested at an appropriate scope.

### 10.1. Testing Domain

Domain tests focus on behavior and invariants:

- Empty orders cannot be created if business rules forbid it.
- Orders cannot be confirmed in an invalid state.
- Total amount is calculated from valid lines.
- Incompatible currency operations are disallowed.

These tests do not require a Spring context, HTTP server, or database.

### 10.2. Testing Application

Use fakes or mocks for ports such as OrderRepository and ProductCatalog. Verify:

- The use case calls the right ports.
- Data is retrieved from trusted sources.
- Rules are executed in the proper sequence.
- Orders are not saved when a business step fails.
- Return results conform to the contract.

Do not mock the Domain Model to the extent that tests only verify pre-programmed calls. Domain should be tested through its actual behavior.

### 10.3. Testing Presentation

Controller tests focus on communication:

- Routes and HTTP methods are mapped accurately.
- Request DTOs are bound and validated properly.
- Valid requests produce appropriate commands.
- Errors are translated into the right Views or responses.
- Responses do not leak internal fields.
- Identity and access permissions are handled according to policy.

With Spring MVC, MockMvc can verify request mappings and responses without running a real HTTP server.

### 10.4. Testing Infrastructure and Integration

Adapter tests verify mapping and real communication with databases or external services. Integration tests verify that dependency injection wires the right implementations and transactions behave as expected.

Not every unit test needs to boot the entire application. Separating boundaries helps pick the right test level, reduces execution time, and makes failures easier to localize.

### 10.5. Checking Dependency Rules

When a project grows, ArchUnit or Java's module system can check architectural rules. For example, the domain package must not depend on web or infrastructure packages; application must not import Spring Web.

An architectural rule can be checked automatically:

~~~java
@AnalyzeClasses(packages = "com.example.shop")
class ArchitectureTest {
    @ArchTest
    static final ArchRule domainMustNotDependOnWeb =
        noClasses()
            .that().resideInAPackage("..domain..")
            .should().dependOnClassesThat()
            .resideInAnyPackage("..web..", "org.springframework.web..");
}
~~~

This is an example using ArchUnit syntax; the project needs to declare the corresponding test dependency. Actual rules should reflect the agreed package structure and exceptions.

## 11. Roadmap for Separating Modules from an Existing Application

Rewriting the entire application is not required to achieve better boundaries. Separation can proceed gradually by feature or business flow.

1. **Choose a flow with a clear scope.** For example, order creation or profile updates.
2. **Mark business rules currently sitting in the Controller.** Identify which part is binding, which is orchestration, and which is domain rule.
3. **Create a form model or request DTO.** Accept only fields that clients are permitted to send.
4. **Create a command and use case.** Move the business sequence out of the Controller.
5. **Move rules into the Domain Model or policy.** Ensure every call path goes through the same rules.
6. **Define ports for external dependencies.** For example, repository or product catalog.
7. **Move implementations into infrastructure.** Controllers and application do not instantiate adapters directly.
8. **Keep the Controller thin.** The Controller performs binding, structural checks, calls the use case, and maps results.
9. **Write tests along boundaries.** Domain, application, controller, and adapters each have appropriate tests.
10. **Add architectural checks.** Prevent inverted dependencies from creeping back in subsequent changes.

When separating incrementally, external URLs, responses, and behaviors can remain unchanged to avoid disrupting clients. After each step, run tests relevant to the modified area.

## 12. When to Split into Separate Modules?

Not every application needs four separate build modules. You can start with clear packages within one application and split more strictly when concrete needs arise.

Consider separate modules when:

- Multiple teams develop concurrently and need compile-time boundaries.
- Domain needs to be reused across multiple adapters or applications.
- One part has a separate build or release lifecycle.
- Web or persistence frameworks change independently of business logic.
- Dependencies increase and package conventions are insufficient to prevent violations.
- You want to enforce architectural rules via module dependencies rather than relying solely on reviews.

Keeping a single module can be appropriate when the application is small, the team is small, business logic is simple, and there is no reuse need yet. Package boundaries, contracts, and dependency directions must still be maintained even before splitting build modules.

Splitting into microservices is a much larger decision than splitting modules within one codebase. Microservices add network communication, independent deployment, distributed error handling, observability, and separate data management. Do not turn a package into a separate service solely to achieve UI and business separation.

## 13. Design Checklist

Before completing an MVC feature, verify:

- Does the Controller focus on HTTP, binding, and orchestration?
- Does the Request DTO contain only fields the client is allowed to send?
- Can application be invoked without initializing a web framework?
- Does domain avoid depending on templates, HTTP, or ORMs?
- Are ports located on the side owning the need to use them?
- Does infrastructure implement ports through clear adapters?
- Do View Models and Response DTOs expose only the necessary data?
- Are business errors mapped at the communication boundary?
- Are there independent tests for domain and application?
- Is there a way to prevent inverted dependencies from returning?

## 14. Conclusion

Separating the UI module from the business module helps an MVC application preserve responsibility boundaries when UI, protocols, or frameworks change. Presentation receives and presents data; application orchestrates use cases; domain protects business rules; infrastructure connects external systems through adapters.

Modules should exchange data through commands, queries, results, and ports with clear meanings. When dependency direction points toward business policies, the same use case can be invoked from multiple entry points and tested independently of the UI. The granularity of package or build module separation should follow practical needs, while contracts and dependency directions should be kept consistent from the start.
