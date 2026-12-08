# Distinguishing the Three MVC Roles and the Three Presentation, Business, and Data Layers

In web application development, two organizational models often appear side by side: **Model–View–Controller (MVC)** and the **three-layer architecture (Presentation, Business, Data)**. Because both consist of three roles or three parts, learners often assume that Model is the business layer, View is the presentation layer, and Controller is the data layer, or that each MVC role maps one-to-one to a layer.

In reality, these two organizational approaches answer different questions. MVC divides responsibilities in how the application receives interactions, manages display data, and produces responses. Three-layer architecture divides the system by technical and business responsibilities: communicating with users, handling use cases/rules, and accessing storage. Therefore, **MVC and three-layer architecture can be combined, but they do not map one-to-one**.

This lesson explains each role, each layer, the relationship between them, and request flows in a Java/Spring MVC application. The goal is to help design clear boundaries: Controllers coordinate requests, Views present, Models represent state and domain concepts; the business layer handles use cases and rules; and the data layer handles storage and retrieval.

## 1. Two ways to partition a system, two different goals

### What question does MVC answer?

MVC is an architectural pattern that organizes the interactive part of an application into three roles:

- **Model:** represents the data, state, and concepts/behaviors the application works with.
- **View:** presents data to a user or a client.
- **Controller:** receives input, interprets actions, and coordinates updating the Model or choosing a View/response.

MVC reduces direct coupling between UI, interaction handling, and application state. When a user clicks a button, submits a form, or opens a URL, the Controller determines the action to take; the Model provides or mutates data according to rules; the View presents the result.

### What question does three-layer architecture answer?

Three-layer architecture divides an application by responsibility:

1. **Presentation Layer:** receives requests, validates communication data, coordinates interactions, and produces responses.
2. **Business Layer:** executes use cases, policies, and business rules; enforces domain invariants.
3. **Data Layer:** retrieves, stores, and integrates with databases or other data sources.

This division helps control where logic is placed and allows UI or persistence technologies to change without affecting the entire application.

### Quick comparison table

| Aspect | MVC | Three-layer architecture |
|---|---|---|
| Components | Model, View, Controller | Presentation, Business, Data |
| Focus | Organizing interaction and presentation | Partitioning application responsibilities |
| Key question | Who receives input, and who holds/presents state? | Where do communication, business, and storage logic live? |
| Typical scope | Web/UI adapter or interaction part | Entire application or a service |
| Relationship | Can live inside the presentation layer and connect to the business Model | Can contain an MVC application in the presentation layer |
| Mapping | Not equivalent role-by-role to each layer | A responsibility-based partition distinct from MVC |

## 2. The three roles in MVC

### Model: data, state, and application concepts

The Model represents the information the application manages or manipulates. Depending on the MVC variant and framework, the Model may include:

- Domain objects such as `Order`, `Customer`, `Product`.
- Value Objects such as `Money`, `Address`, `DateRange`.
- Application state that needs to be presented or updated.
- Rules and behaviors associated with domain objects.
- Read data aggregated to serve a use case or screen.

In domain-driven design, the Domain Model holds state and business invariants. For example, `Order` can know how to add line items, calculate totals, and transition validly from draft to confirmed.

```java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines = new ArrayList<>();
    private OrderStatus status = OrderStatus.DRAFT;

    public void addLine(OrderLine line) {
        if (status != OrderStatus.DRAFT) {
            throw new IllegalStateException("Order is no longer editable");
        }
        lines.add(Objects.requireNonNull(line));
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT || lines.isEmpty()) {
            throw new IllegalStateException("Order cannot be confirmed");
        }
        status = OrderStatus.CONFIRMED;
    }
}
```

This is a condensed example of domain behavior. The Model does not need to know HTTP methods, HTML input names, template engines, or how the database stores each column.

In Spring MVC applications, the term `Model` is also used for the `org.springframework.ui.Model` object where the Controller places attributes for the View to render. This framework object is the **data model for the current render**, not synonymous with the entire Domain Model. Context-based naming distinctions are necessary to avoid confusion.

### View: presenting data

The View is responsible for displaying data and generating the user interface. For example:

- Thymeleaf or JSP templates generating HTML.
- React/Vue components rendering JSON from the backend.
- List pages, detail pages, edit forms.
- JSON/XML responses for API clients, if response representation is viewed as the presentation part of an adapter.

Views can format data, display labels, show messages, and drive interactions. Views should not decide business rules such as whether an order can be cancelled, what the final price is, or whether a user has approval permission.

### Controller: receiving and coordinating interactions

The Controller receives requests or input, converts them into appropriate input data, invokes use cases, and selects responses. In web MVC, the Controller typically performs:

- Mapping URLs and HTTP methods to handlers.
- Binding path variables, query parameters, form fields, or request bodies.
- Checking formatting and input validation at the communication boundary.
- Extracting user identity from the security context.
- Invoking application services / use cases.
- Selecting Views, redirects, or HTTP statuses/response DTOs.
- Translating application errors into appropriate responses.

The Controller should keep a coordination role. If it calculates prices itself, decides every state rule, runs SQL queries, and builds HTML strings, multiple responsibilities have been placed in the wrong spot.

## 3. The three layers in application architecture

### Presentation Layer

The presentation layer is the communication boundary between the application and users/clients. In a Spring MVC application, this layer typically contains:

- `@Controller` or `@RestController`.
- Form Objects and Request DTOs.
- Response DTOs and ViewModels.
- Templates, Views, serializers, or response renderers.
- Input binding, conversion, and validation.
- Web configuration, HTTP exception mapping, and parts of authentication/authorization adapters.

This layer knows about HTTP, URLs, sessions, headers, cookies, and communication formats. It translates requests into use case calls and results into responses. It should not hold core business rules.

### Business Layer

The business layer executes the goals that users or systems want to achieve. It typically includes:

- Application Services or Use Cases.
- Domain Entities and Value Objects.
- Domain Services or Policies.
- State-transition rules and invariants.
- Transaction coordination at use case boundaries.
- Business authorization checks and required preconditions.

For example, the `ConfirmOrder` use case checks whether the order has line items, verifies confirmation permissions, checks business conditions, and tells the repository to save changes. The business layer does not need to know whether the operation was triggered from an HTML form, a REST API, a batch job, or a message queue.

### Data Layer

The data layer provides data read/write capabilities and communicates with storage sources. It typically includes:

- Repository implementations and DAOs.
- ORM mappings such as JPA/Hibernate entity persistence.
- SQL, query builders, and database clients.
- Migrations, persistence transactions, and data mapping.
- Adapters connecting to external systems when they act as data sources.

The data layer handles the technical details of storage. It should not decide whether an order can be confirmed according to business policy. The business layer issues requests; the data layer executes queries and storage according to contract.

## 4. MVC does not map one-to-one to the three layers

This is the key takeaway of this lesson. You cannot conclude that Model = Business, View = Presentation, and Controller = Data. View and Controller usually sit in the presentation layer, whereas Model can span multiple aspects of the application.

| MVC component | Typical location in three-layer architecture | Explanation |
|---|---|---|
| View | Presentation layer | Renders HTML or representation for the client |
| Controller | Presentation layer | Receives HTTP requests, binds input, and calls use cases |
| Domain Model | Business layer | Represents concepts, state, and business rules |
| Application Model/ViewModel | Usually at presentation or application boundary | Holds data needed for a response or screen |
| Repository/DAO | Data layer (implementation) | Reads/writes data sources |
| Repository interface/port | Usually defined in business or application layer | Declares the contract the use case needs; implementation sits in data layer |

Model is a broad term in MVC. A Domain Model can belong to the business layer; a ViewModel can belong to the presentation layer; the Model's data is loaded via a repository in the data layer. There is no reason to cram everything into one package or one class named `Model`.

### Diagram combining both organizational approaches

```mermaid
flowchart TB
    subgraph P[Presentation Layer]
        V[View / Template]
        C[Controller]
        VM[Form Object / ViewModel / Response DTO]
        C --> VM
        VM --> V
    end

    subgraph B[Business Layer]
        A[Application Service / Use Case]
        D[Domain Model: Entity, Value Object, Policy]
        A --> D
    end

    subgraph DL[Data Layer]
        RP[Repository Implementation / DAO]
        DB[(Database)]
        RP --> DB
    end

    C --> A
    A --> RP
    RP -. loaded data .-> A
    A -. use case result .-> C
    C -. render data .-> V
```

The diagram shows a common call path in a simple layered application. Under Dependency Inversion design, the business layer can define the repository interface/port it needs; the data layer implements that interface. Hence, runtime call direction and source-code dependency direction do not have to be identical.

## 5. Request flow through MVC and the three layers

Example of a user confirming an order:

```mermaid
sequenceDiagram
    actor User as User
    participant View as View
    participant Controller as OrderController
    participant App as OrderApplicationService
    participant Domain as Order Model
    participant Repo as OrderRepository
    participant DB as Database

    User->>View: Click Confirm
    View->>Controller: POST /orders/42/confirm
    Controller->>Controller: Bind request and validate input
    Controller->>App: confirm(orderId, currentUser)
    App->>Repo: findById(orderId)
    Repo->>DB: SELECT order
    DB-->>Repo: Order data
    Repo-->>App: Order
    App->>Domain: order.confirm()
    Domain-->>App: Status CONFIRMED
    App->>Repo: save(order)
    Repo->>DB: UPDATE order
    DB-->>Repo: Commit
    Repo-->>App: Save result
    App-->>Controller: ConfirmationResult
    Controller-->>View: Redirect or response
    View-->>User: Display confirmed order
```

Each layer performs a distinct part:

1. The View triggers the action that sends the request.
2. The Controller receives the request and passes data to the use case.
3. The Application service orchestrates the operation and loads the Model from the repository.
4. The Domain Model checks invariants and changes state.
5. The Repository implementation persists changes to the database.
6. The Controller chooses the response and the View presents the result.

If the order cannot be confirmed, the Domain Model or application service returns a business error. The Controller maps that error to an error page, notification, or HTTP response. The View does not infer order status itself from submitted data.

## 6. Three-layer Java/Spring MVC example

An implementation can organize components as follows.

### Controller in the presentation layer

```java
@Controller
@RequestMapping("/orders")
class OrderController {

    private final ConfirmOrderUseCase confirmOrder;

    OrderController(ConfirmOrderUseCase confirmOrder) {
        this.confirmOrder = confirmOrder;
    }

    @PostMapping("/{id}/confirm")
    String confirm(
            @PathVariable UUID id,
            Principal principal,
            RedirectAttributes redirectAttributes) {

        confirmOrder.execute(new ConfirmOrderCommand(
                new OrderId(id), principal.getName()));

        redirectAttributes.addFlashAttribute(
                "notice", "Order has been confirmed.");
        return "redirect:/orders/" + id;
    }
}
```

The Controller does not load entities, mutate states directly, or write SQL. It constructs a command from request data and authenticated identity, calls the use case, and selects a redirect.

### Use case in the business layer

```java
public record ConfirmOrderCommand(OrderId orderId, String actorId) {}

public interface ConfirmOrderUseCase {
    void execute(ConfirmOrderCommand command);
}

@Service
class ConfirmOrderService implements ConfirmOrderUseCase {

    private final OrderRepository orders;
    private final OrderPermissionPolicy permissionPolicy;

    ConfirmOrderService(
            OrderRepository orders,
            OrderPermissionPolicy permissionPolicy) {
        this.orders = orders;
        this.permissionPolicy = permissionPolicy;
    }

    @Transactional
    public void execute(ConfirmOrderCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(OrderNotFoundException::new);

        permissionPolicy.checkCanConfirm(command.actorId(), order);
        order.confirm();
        orders.save(order);
    }
}
```

The application service orchestrates the use case. It checks business permissions via a policy, loads the Model, calls domain behavior, and requests persistence. In a real project, an explicit `save` call might not be needed if the ORM uses dirty checking; the example keeps the call to make the save intent clear.

### Domain Model

`Order` holds state and the `confirm()` behavior. It does not depend on Spring MVC, HTTP, Thymeleaf, or JDBC.

### Repository port and implementation

The business layer can define the contract:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    Order save(Order order);
}
```

The data layer implements this contract using JPA:

```java
@Repository
class JpaOrderRepository implements OrderRepository {

    private final SpringDataOrderJpaRepository jpaRepository;
    private final OrderMapper mapper;

    JpaOrderRepository(
            SpringDataOrderJpaRepository jpaRepository,
            OrderMapper mapper) {
        this.jpaRepository = jpaRepository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpaRepository.findById(id.value())
                .map(mapper::toDomain);
    }

    @Override
    public Order save(Order order) {
        OrderEntity entity = mapper.toEntity(order);
        return mapper.toDomain(jpaRepository.save(entity));
    }
}
```

Mapper/entity examples are condensed to focus on boundaries. A project can use the JPA entity directly as the Domain Entity if the model fits; what must be avoided is letting the Controller or View depend directly on persistence details.

### View displaying the result

The Controller can load `OrderDetailViewModel` through a query service and render the template. The View only reads prepared fields such as order code, status, and messages; it does not call repositories or mutate the Domain Model.

## 7. Distinguishing types of Models in real applications

The word "Model" is used for many concepts. Specific naming is needed to avoid merging responsibilities.

| Kind | Purpose | Example | Typical location |
|---|---|---|---|
| Domain Entity | Business object with identity | `Order`, `Customer` | Business/domain |
| Value Object | Value defined by attributes | `Money`, `Address` | Business/domain |
| Persistence Entity | Maps database tables/relations | `OrderEntity` with `@Entity` | Data/infrastructure |
| Request DTO / Form Object | Receives data from clients | `CreateOrderRequest` | Presentation adapter |
| Response DTO | Data contract returned by API | `OrderResponse` | Presentation/API adapter |
| ViewModel | Data prepared for a View | `OrderDetailViewModel` | Presentation |
| Spring `Model` | Container holding attributes for templates | `model.addAttribute(...)` | Presentation framework |

In a small application, the Domain Entity and JPA Entity can be the same class. In complex applications, separating them keeps the Domain Model independent of the ORM and lets persistence schemas evolve independently. The decision to separate or share should be based on differences in responsibility, lifecycle, and change requirements, not merely wanting more classes.

## 8. Dependency direction between layers

A layered architecture must specify who may depend on whom. If every package can call every other package, the three layers become mere folder names.

### Common call flow

In a simple MVC application, processing flow typically goes from presentation to business to data:

```text
Presentation -> Business -> Data
```

This is the usual runtime call path: Controller calls application service; service calls repository; repository accesses the database.

### Dependency Inversion

When applying the Dependency Inversion Principle, business/application does not need to depend directly on the persistence implementation. It defines the abstraction it needs, and the data layer implements that abstraction:

```mermaid
flowchart LR
    P[Presentation Adapter] --> A[Application Use Case]
    A --> D[Domain Model]
    A --> R[Repository Port]
    I[Persistence Adapter] -. implements .-> R
    I --> DB[(Database)]
```

Here, runtime calls still travel from the use case to the repository implementation, while source-code dependencies point inward toward the abstraction owned by application/business. This organization allows replacing JPA with another data source without forcing the use case to depend on a persistence framework.

### Do not let the data layer drive business logic

Repositories can provide queries, persist entities, and handle persistence-level concurrency. However, decisions like "can a paid order be cancelled?" or "is the customer eligible for this promotion?" belong to business rules and should not be hidden in SQL triggers or Controllers.

## 9. Combining MVC with other architectures

MVC is not the sole overall architecture of an application. It can combine with several organizational styles:

- **Layered Architecture:** Controller/View sit in presentation; use cases/domain in business; repository implementations in data.
- **Hexagonal Architecture (Ports and Adapters):** Controller is an inbound adapter; repository/database is an outbound adapter; application/domain sits in the core.
- **Clean Architecture:** web controllers and presenters sit in outer rings; use cases and entities sit in inner rings; dependencies point inward.
- **Modular Monolith:** each business module has its own controller, application service, domain, and persistence; MVC is used in each module's web interface.
- **Microservices:** each service can have MVC endpoints/controllers and internal layers; service-to-service communication does not make MVC disappear.

Thus, there is no need to choose between "MVC or layered architecture" as mutually exclusive options. MVC can be the pattern organizing the presentation adapter inside a layered or hexagonal architecture.

## 10. Packaging by layer or by feature

### Packaging by technical layer

```text
com.example.shop
├── presentation
│   ├── controller
│   ├── form
│   ├── dto
│   ├── viewmodel
│   └── view
├── business
│   ├── application
│   ├── domain
│   └── policy
└── data
    ├── repository
    ├── persistence
    └── integration
```

This structure makes technical boundaries easy to see and suits small applications or teams structured by layer. As an application grows, each package can hold many unrelated features, forcing a business change to touch distant folders.

### Packaging by feature/module

```text
com.example.shop
├── orders
│   ├── presentation
│   │   ├── OrderController.java
│   │   └── OrderDetailViewModel.java
│   ├── application
│   │   ├── ConfirmOrderService.java
│   │   └── CreateOrderUseCase.java
│   ├── domain
│   │   ├── Order.java
│   │   └── OrderStatus.java
│   └── infrastructure
│       └── JpaOrderRepository.java
├── catalog
│   ├── presentation
│   ├── application
│   ├── domain
│   └── infrastructure
└── customers
    ├── presentation
    ├── application
    ├── domain
    └── infrastructure
```

Packaging by feature groups code related to the same business capability. Both approaches can be combined: divide modules by feature, and inside each module divide into presentation/application/domain/infrastructure.

There is no mandatory package structure for every project. What matters is that boundaries are recognizable and verifiable, not specific folder names.

## 11. Comparative example: one feature, two perspectives

Suppose a user updates the shipping address of an order.

| Task | Viewed through MVC | Viewed through three layers |
|---|---|---|
| User enters the address | View | Presentation |
| Request `POST /orders/42/shipping-address` | Controller receives input | Presentation |
| Bind `shippingAddress` and validate format | Controller/Form Object | Presentation boundary |
| Verify user has permission to edit order | Controller may authenticate identity; policy/use case decides business permission | Business (along with security adapter in presentation) |
| Check whether order status permits editing address | Model/domain behavior | Business |
| Save new address | Model changes state | Business coordinates, Data persists |
| Write data to database | Not View/Controller responsibility | Data |
| Display new address and confirmation notice | View | Presentation |

This table shows that a single MVC operation traverses all three layers. One MVC role does not represent an entire layer. Controller and View primarily belong to presentation; the domain Model typically sits in business; persisting the Model goes through the data layer.

## 12. Signs that boundaries are being mixed

### Fat Controller

Controllers contain database queries, price calculations, complex permission checks, state mutations, and multiple business branches. Move use cases to application services and invariants to the Domain Model or appropriate policies.

### View containing business logic

Templates decide themselves whether an order can be cancelled by checking status strings or totals. Views may show/hide actions based on supplied data, but the backend must re-verify permissions and preconditions upon receiving requests.

### Domain Model depending on UI

Entities have fields such as `activeTab`, `successMessage`, `selectedCssClass`, or import `HttpServletRequest`. These are UI or protocol states, not domain concepts. Move them into ViewModels or presentation adapters.

### Business layer calling templates directly

Application services return HTML filenames or build response strings themselves. This couples business logic to presentation. Return appropriate results/DTOs so presentation chooses the representation.

### Controller accessing the database directly

Controllers call `EntityManager`, write SQL, or manage transactions themselves. Move data access behind repositories/query services and use cases for testability, reuse, and rule protection.

### Repository containing use case rules

Repositories decide approval permissions or business states themselves. Keep repositories focused on retrieval/persistence and put decisions in application/domain.

### Treating Spring's `Model` as the entire Domain Model

`org.springframework.ui.Model` is only a data container for rendering a View. Do not dump all business logic or entity graphs into it and consider the Domain Model designed.

## 13. Testing along MVC and three-layer boundaries

The two organizational styles produce complementary test groups:

| Scope | What to test | Example |
|---|---|---|
| View/Presentation | Renders data and messages properly | ViewModel has appropriate status labels |
| Controller | Routes, binding, validation, status, redirects | `MockMvc` verifies POST calls the right use case |
| Application/Business | Use case flow and orchestration | Order confirmation calls policy and repository in order |
| Domain Model | Invariants and behavior | Empty order cannot be confirmed |
| Data/Repository | Queries, mapping, and persistence | Saving and reloading an order preserves state |
| Architecture test | Dependency boundaries | Domain does not import Spring Web or JPA if independence is required |

Controller tests should mock use cases to focus on the HTTP contract. Business tests should call services/domain without booting a web server. Repository tests need an appropriate database to verify queries and mappings. Integration tests verify that layers are wired together properly.

## 14. Testing dependency boundaries

If a project wants to ensure the Domain Model does not depend on Spring MVC or persistence, ArchUnit or an architecture testing tool can verify package dependencies.

Illustrative example with ArchUnit:

```java
@AnalyzeClasses(packages = "com.example.shop")
class ArchitectureRulesTest {

    @ArchTest
    static final ArchRule domainShouldNotDependOnWeb =
            noClasses()
                    .that().resideInAPackage("..domain..")
                    .should().dependOnClassesThat()
                    .resideInAnyPackage("org.springframework.web..", "jakarta.servlet..");
}
```

This example illustrates ArchUnit syntax; add the dependency and adjust packages for your project. Additional rules can ensure domain does not depend on infrastructure/persistence packages if keeping the domain pure is a goal.

Do not make rules overly rigid when real architecture intentionally permits certain dependencies. Architecture tests should reflect agreed architectural decisions, not merely check package names.

## 15. Distinguishing logical layers and physical tiers

In architecture literature, "layer" and "tier" are sometimes used interchangeably, though they can be distinguished:

- **Layer (logical layer):** groupings of responsibility in source-code design, such as presentation, business, and data.
- **Tier (physical/deployment tier):** process or machine boundaries, such as web server, application server, and database server.

An application can have three logical layers while deploying inside a single process. That is still a layered architecture, though not yet a system with three separate physical tiers.

Conversely, a system with separate web and database servers whose business logic still lives in Controllers does not automatically gain good business boundaries simply from splitting servers.

Example:

```mermaid
flowchart LR
    subgraph One[Single application deployment]
        P[Presentation Layer]
        B[Business Layer]
        D[Data Access Layer]
        P --> B --> D
    end
    D --> DB[(Database Server)]
```

In this example, three logical layers live inside one Spring Boot application, while the database is a separate physical tier. Splitting processes should only be done when justified by scaling, security, operational, reliability, or data ownership reasons.

## 16. When to use MVC together with three-layer architecture?

This combination fits many business web applications:

- Controller and View manage HTTP/UI.
- Application services coordinate user actions.
- Domain Model protects business rules and state.
- Repository/DAO manages persistence.
- DTOs/ViewModels define data contracts across boundaries.

For small applications, you can start with one Controller, one service, and one repository per feature. As rules grow more complex, separate Domain Models, policies, and appropriate ports. You do not need every interface, mapper, and intermediate class if they do not protect a worthwhile boundary.

For large applications, you can organize by feature/module or adopt Hexagonal/Clean Architecture. MVC remains the way to organize the outer web adapter.

## 17. Process for deciding where a component belongs

When adding a new class or method, ask:

1. **Does it receive or return protocol data?** If yes, it likely belongs to a presentation adapter.
2. **Does it decide how a use case is executed?** If yes, consider the application/business layer.
3. **Does it protect invariants of a domain concept?** If yes, place the behavior in the Domain Model or an appropriate domain service.
4. **Does it read/write the database or invoke persistence technology?** If yes, that is a data/infrastructure responsibility.
5. **Does it format data specifically for one screen?** If yes, consider a ViewModel/DTO in presentation.
6. **Does it depend on a web framework or ORM?** Check whether that dependency is permitted in the current layer.
7. **Can the component be tested independently?** Good boundaries usually allow testing without booting the entire system.

A quick selection table:

| Component to create | Typically appropriate place |
|---|---|
| `OrderController` handling `POST /orders` | Presentation / Controller |
| `CreateOrderForm` receiving form inputs | Presentation / Form Object |
| `OrderDetailViewModel` supplying data to templates | Presentation / ViewModel |
| `CreateOrderService` orchestrating order creation | Business / Application |
| `Order.confirm()` protecting state transition | Business / Domain Model |
| `OrderRepository` interface needed by use case | Business/Application port |
| `JpaOrderRepository` executing queries | Data / Infrastructure |
| `OrderEntity` mapping persistence tables | Data / Persistence |

## Conclusion

MVC and three-layer architecture are two ways of dividing responsibilities from two different viewpoints. MVC organizes interaction into Model, View, and Controller; three-layer architecture organizes the application into Presentation, Business, and Data. View and Controller typically reside in the presentation layer; the Domain Model typically belongs to the business layer; repository implementations belong to the data layer. ViewModels, DTOs, and other Model forms sit at boundaries suited to their purpose.

When combining the two styles, requests flow from Controller to use case, the use case works with the Domain Model and repositories, and results are turned into data for the View. Keeping boundaries clear prevents Controllers from bloating, prevents Views from deciding business logic, keeps Domain Models independent of UIs, and stops the Data Layer from dictating business rules. This forms the foundation for an MVC application that is easy to test, easy to evolve technologically, and able to scale with complexity.
