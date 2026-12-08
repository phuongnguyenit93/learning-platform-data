# Relationship Between MVC and Clean Architecture

MVC and Clean Architecture often appear together in web applications, yet they address different concerns. MVC organizes how an application receives interactions, orchestrates requests, and presents results. Clean Architecture organizes system boundaries, directs dependencies inward toward business policies, and keeps core rules independent of frameworks, databases, or UIs.

Therefore, MVC is not a competing architecture to Clean Architecture. An application can use Spring MVC as its HTTP communication mechanism on the outer ring while organizing use cases, domain models, and data-access ports according to Clean Architecture. Controllers, Views, and data mappers become adapters communicating with the outside world; they do not dictate the structure of the entire system.

A common point of confusion is that the word "Model" in MVC can refer to many things: the domain model, data passed into templates, DTOs, or Spring MVC's `Model` object. These objects do not have to be the same. Understanding each type's role prevents JPA entities, form objects, or Spring's `Model` from becoming dumping grounds for all business logic.

## 1. Two perspectives, two different questions

MVC answers the question: which components does a user interaction pass through to produce a result?

- The Controller receives input and orchestrates processing.
- The Model represents application-related data and behavior.
- The View presents results to the user.

Clean Architecture answers the question: where are system policies and rules placed, and which components are allowed to depend on which?

- Domain entities hold core business rules.
- Use cases orchestrate a specific business goal.
- Interface adapters convert data between use cases and external mechanisms.
- Frameworks and drivers provide HTTP, databases, message brokers, file systems, or concrete UIs.

| Aspect | MVC | Clean Architecture |
|---|---|---|
| Focus | Interaction and presentation flow | Boundaries, policies, and dependency direction |
| Typical components | Model, View, Controller | Entity, Use case, Port, Adapter |
| Key question | How are requests handled and displayed? | What do core rules depend on? |
| Scope | Usually focused on UI or delivery flow | Can span the entire application |
| Relationship with frameworks | MVC frameworks usually provide Controllers, binding, View resolvers | Frameworks sit on the outer ring and must not dictate inner rules |

An application can use MVC without fully applying Clean Architecture. For instance, a Controller calls a repository directly, mutates an entity, and returns the entity as JSON. That can still be MVC in terms of request/response organization, yet business boundaries and dependency directions are not clearly separated.

Conversely, a Clean Architecture application can have multiple inbound adapters: MVC for HTML, REST APIs, command line, or message consumers. Not every adapter has to use MVC.

## 2. Where does MVC sit in Clean Architecture?

In Clean Architecture's concentric circles, the more important the rules, the closer they sit to the center. Outer components may depend on inner components; inner components must not depend back on frameworks or external details.

One way to place MVC components in this architecture:

| MVC or web component | Role in Clean Architecture | Typical location |
|---|---|---|
| Spring Controller | Input adapter | Interface adapters |
| Request DTO / Form object | Adapter input data | Interface adapters |
| Presenter / Response mapper | Output adapter or presentation adapter | Interface adapters |
| ViewModel | Data tailored for the View | Interface adapters |
| Thymeleaf/JSP template | Display mechanism | Frameworks and drivers |
| Application service / Use case | Orchestrating a business goal | Application business rules |
| Domain entity / Value object | Core rules and state | Enterprise business rules |
| Repository interface / Gateway port | Data access contract | Usually defined in inner layers |
| JPA repository adapter | Database access implementation | Interface adapters / infrastructure |
| Spring, Hibernate, Servlet container | Frameworks and runtime mechanisms | Frameworks and drivers |

~~~mermaid
flowchart TB
    subgraph OUTER["Frameworks and drivers"]
        HTTP[Servlet / HTTP]
        DB[(Database)]
        TEMPLATE[Thymeleaf / JSON Serializer]
    end
    subgraph ADAPTER["Interface adapters"]
        CTRL[Spring MVC Controller]
        PRES[Presenter / Response Mapper]
        REPO[JPA Repository Adapter]
        VM[ViewModel / Response DTO]
    end
    subgraph APP["Application business rules"]
        UC[Use Case / Application Service]
        PORT[Repository Port]
    end
    subgraph DOMAIN["Enterprise business rules"]
        ENT[Domain Entity / Value Object]
        POLICY[Domain Policy]
    end
    HTTP --> CTRL
    CTRL --> UC
    UC --> PORT
    REPO -. implements .-> PORT
    REPO --> DB
    UC --> ENT
    ENT --> POLICY
    CTRL --> PRES
    PRES --> VM
    VM --> TEMPLATE
~~~

The diagram shows high-level positions. Solid arrows depict data flow or calls in the example; source-code dependencies must obey the inward-pointing rule. Specifically, the use case defines the repository port interface; the JPA adapter depends on that interface to implement it. The database must never call back into the use case.

Controller and View still belong to an MVC application. What changes is that the Controller is not where business logic lives, the View does not query the database, and the domain does not import Spring MVC or JPA annotations just to function.

## 3. The Dependency Rule points inward

Clean Architecture's most important rule is that source code in outer rings may know and call inner rings, but inner rings do not know details of outer rings.

Examples of proper dependency directions:

- Spring Controller depends on the use case interface.
- Use case depends on domain entities and ports defined in inner layers.
- JPA adapter implements the repository port.
- Presenter converts use case results into a ViewModel or response DTO.
- Template receives the ViewModel and renders HTML.

Examples of improper dependency directions:

- Domain entity imports `HttpServletRequest` to read the current user.
- Use case returns `ModelAndView` or Spring MVC's `Model`.
- Business rules depend directly on `JpaRepository`.
- Domain calls `MessageSource` to fetch localized status labels.
- Controller constructs SQL statements itself or computes pricing, inventory, and authorization rules.

A simple litmus test is to ask: if Spring MVC is replaced with another HTTP framework, or JPA is replaced with another database adapter, do business rules need to change? If yes, dependency boundaries may be inverted wrongly.

Not every class requires an interface. Interfaces are valuable when they define a stable boundary, allowing adapters to be swapped or isolating a policy. Creating an interface for every small class does not automatically make an architecture cleaner.

## 4. Do not equate the MVC Model with the Domain Model

The word "Model" has multiple usages across frameworks:

1. **Domain Model:** entities, value objects, and domain services representing business rules.
2. **Application model/result:** input or output data of a use case.
3. **Spring MVC Model:** the data bag the Controller passes to a template for the View to render.
4. **ViewModel:** a data structure designed specifically for a screen.
5. **Persistence entity:** an object mapped by an ORM to a storage table or document.

In a small application, one class can serve multiple roles while staying manageable. However, when responsibilities differ in lifecycle or purpose, they should be separated.

| Data | Fields it may contain | Should not be responsible for |
|---|---|---|
| Order domain entity | Status, line items, cancel behavior, total calculation | Generating HTML or reading HTTP headers |
| `PlaceOrderCommand` | Product, quantity, customer | Formatting currency by locale |
| `PlaceOrderResult` | Order ID, status code, total amount | Knowing which template will render |
| `OrderViewModel` | Status label, display code, formatted amount for display | Deciding whether an order can be cancelled |
| Spring `Model` | Attributes passed to the template | Holding long-lived business state |
| JPA `OrderEntity` | Storage fields and ORM relationships | Serving as the default public JSON contract |

Do not pass Spring's `Model` into an application service merely because the Controller already has that object. The application service does not need to know whether data will be rendered with Thymeleaf, JSP, or returned via REST.

## 5. Request flow from MVC through Clean Architecture

Consider placing an order from an HTML form. The flow can proceed as follows:

1. The browser sends a POST request.
2. The Spring MVC Controller receives the form object, validates input structure and authentication info.
3. The Controller converts the form into a use case command.
4. The use case checks business rules and invokes required ports.
5. The domain model protects invariants, such as positive quantity and valid order lines.
6. The repository port is called; the JPA adapter performs persistence.
7. The use case returns an application result.
8. The Presenter converts the result into a ViewModel.
9. The Controller puts the ViewModel into Spring's `Model` and selects a template.
10. The View renders HTML and returns it to the browser.

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant C as MVC Controller
    participant U as PlaceOrder Use Case
    participant D as Domain Model
    participant P as Order Repository Port
    participant A as JPA Adapter
    participant V as Presenter
    participant H as HTML View
    B->>C: POST /orders
    C->>C: Bind form and validate input
    C->>U: PlaceOrderCommand
    U->>D: Create and validate Order
    U->>P: Save Order
    P->>A: Port implemented by adapter
    A-->>U: Saved Order
    U-->>C: PlaceOrderResult
    C->>V: Convert result to ViewModel
    V-->>C: OrderCreatedViewModel
    C->>H: Model + template name
    H-->>B: HTML Response
~~~

In practice, the Controller may call an input port, the use case may emit events or call multiple output ports, and transactions may be placed at the application service. The diagram represents a conceptual flow for identifying boundaries, without mandating that every application have each class separately.

## 6. Spring MVC example: Controller invokes a use case

Suppose a store lets customers order products. The Controller only handles HTTP and passes input data to a command.

Request form:

~~~java
public record PlaceOrderForm(
        @NotNull @Positive Long productId,
        @Min(1) int quantity
) {
}
~~~

Command in the application layer:

~~~java
public record PlaceOrderCommand(
        long customerId,
        long productId,
        int quantity
) {
}
~~~

Input port of the use case:

~~~java
public interface PlaceOrderUseCase {
    PlaceOrderResult execute(PlaceOrderCommand command);
}
~~~

Controller depends on the input port:

~~~java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;
    private final OrderPresenter presenter;

    public OrderController(
            PlaceOrderUseCase placeOrder,
            OrderPresenter presenter
    ) {
        this.placeOrder = placeOrder;
        this.presenter = presenter;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") PlaceOrderForm form,
            BindingResult errors,
            @AuthenticationPrincipal CurrentUser user,
            Locale locale,
            Model model
    ) {
        if (errors.hasErrors()) {
            return "orders/new";
        }

        PlaceOrderCommand command = new PlaceOrderCommand(
                user.id(),
                form.productId(),
                form.quantity()
        );

        PlaceOrderResult result = placeOrder.execute(command);
        model.addAttribute("order", presenter.toViewModel(result, locale));
        return "orders/created";
    }
}
~~~

The Controller does not call `JpaRepository` directly and does not instantiate domain entities. It translates information from the HTTP protocol into a command meaningful to the use case. `CurrentUser` comes from the server-side authentication context; do not take an authoritative `customerId` from a client-submitted form.

In a PRG application, the handler can store notices or results in flash attributes and redirect to a GET detail page. Choosing to render a template directly or redirect is a web adapter decision, not a domain rule.

## 7. Use cases and domain models do not depend on MVC

A use case orchestrates a business goal. It should not accept Spring MVC's `Model`, `HttpServletRequest`, `ModelAndView`, or form objects.

Use case result:

~~~java
public record PlaceOrderResult(
        long orderId,
        String orderNumber,
        BigDecimal totalAmount,
        String currency,
        String statusCode
) {
}
~~~

Data-access ports defined in inner layers:

~~~java
public interface OrderRepository {
    Order save(Order order);
}

public interface ProductCatalog {
    Product findAvailableProduct(long productId);
}
~~~

Use case implementation:

~~~java
@Service
public class PlaceOrderService implements PlaceOrderUseCase {
    private final ProductCatalog catalog;
    private final OrderRepository orders;

    public PlaceOrderService(
            ProductCatalog catalog,
            OrderRepository orders
    ) {
        this.catalog = catalog;
        this.orders = orders;
    }

    @Override
    @Transactional
    public PlaceOrderResult execute(PlaceOrderCommand command) {
        Product product = catalog.findAvailableProduct(command.productId());
        Order order = Order.place(
                command.customerId(),
                product,
                command.quantity()
        );

        Order saved = orders.save(order);
        Money total = saved.total();

        return new PlaceOrderResult(
                saved.id(),
                saved.orderNumber(),
                total.amount(),
                total.currency(),
                saved.status().name()
        );
    }
}
~~~

The snippet assumes `Order.place` checks business invariants and `ProductCatalog` returns only orderable products. In a real application, define transaction boundaries clearly, check concurrent inventory, and handle conflicts. The `@Service` and `@Transactional` annotations are Spring integration details; if you want domain/application completely framework-independent, transaction annotations can sit in adapter configuration or via outer decorators/proxies.

Some teams accept Spring annotations on application services to reduce configuration. This is a pragmatic choice, provided you understand it introduces framework coupling in that layer. The desired degree of independence depends on project scale and framework-replacement requirements.

## 8. Repository port and JPA adapter

The use case depends on the `OrderRepository` interface. An outer adapter implements this interface with Spring Data JPA:

~~~java
@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;
    private final OrderPersistenceMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderJpaRepository jpa,
            OrderPersistenceMapper mapper
    ) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Order save(Order order) {
        OrderJpaEntity entity = mapper.toEntity(order);
        OrderJpaEntity saved = jpa.save(entity);
        return mapper.toDomain(saved);
    }
}
~~~

The Spring Data repository and JPA entity reside in `adapter/persistence`. The domain and use cases do not need to know table names, foreign keys, or how Hibernate uses proxies.

For simple applications, the domain object and JPA entity can share a single class to reduce mapping. When doing so, evaluate ORM coupling, lazy loading, annotations, and persistence lifecycle effects. If ORM details make the domain hard to test or hard to evolve, separating the persistence model pays off.

## 9. Presenter and ViewModel are output adapters

The use case returns a business or application result. The Presenter transforms that result into a structure suited for the UI.

ViewModel:

~~~java
public record OrderCreatedViewModel(
        String orderNumber,
        String total,
        String statusLabel
) {
}
~~~

Presenter for HTML:

~~~java
@Component
public class OrderPresenter {
    private final MessageSource messages;

    public OrderPresenter(MessageSource messages) {
        this.messages = messages;
    }

    public OrderCreatedViewModel toViewModel(
            PlaceOrderResult result,
            Locale locale
    ) {
        String statusKey = "order.status."
                + result.statusCode().toLowerCase(Locale.ROOT);
        String statusLabel = messages.getMessage(statusKey, null, locale);

        NumberFormat moneyFormat =
                NumberFormat.getCurrencyInstance(locale);
        Currency currency = Currency.getInstance(result.currency());
        moneyFormat.setCurrency(currency);
        int fractionDigits = currency.getDefaultFractionDigits();
        if (fractionDigits >= 0) {
            moneyFormat.setMinimumFractionDigits(fractionDigits);
            moneyFormat.setMaximumFractionDigits(fractionDigits);
        }

        String total = moneyFormat.format(result.totalAmount());
        return new OrderCreatedViewModel(
                result.orderNumber(),
                total,
                statusLabel
        );
    }
}
~~~

This presenter is HTML-oriented because it produces localized currency strings and labels. For a JSON API, have a separate response DTO keeping numeric values, currency codes, and stable status codes. Do not use human-formatted strings as values for clients to compute with.

API response example:

~~~java
public record PlaceOrderResponse(
        String orderNumber,
        BigDecimal totalAmount,
        String currency,
        String status
) {
}
~~~

Another presenter can map `PlaceOrderResult` to `PlaceOrderResponse`. Two adapters can share the same application result while producing different output contracts.

## 10. Output ports and ways to organize presenters

In classic Clean Architecture presentations, a use case can define an output boundary (output port), and an outer presenter implements that boundary. The interactor calls the output port to deliver processed results.

Interface example:

~~~java
public interface PlaceOrderOutputPort {
    void present(PlaceOrderOutput output);
}
~~~

There are several ways to wire an output port to a request:

- The use case returns an immutable application result; the Controller calls a presenter to build the ViewModel.
- The use case accepts an output port per execution; the Controller creates a presenter for that request and passes it in.
- A presenter is created in request scope or via a factory to avoid retaining results from a previous request.

What must be ensured is that the output port is defined in inner layers, while the concrete presenter belongs to an outer adapter. If a presenter stores results in a field and the bean is a singleton, data from concurrent requests can get mixed up. Use immutable per-call objects or controlled request lifecycles.

For typical Spring MVC applications, having the use case return an immutable result and the Controller call a pure data mapper/presenter is usually simpler and clearer. Do not implement a separate output boundary if it only adds ceremony without clear benefit.

## 11. REST API is also an adapter of the same use case

A use case can be invoked from an HTML Controller, a REST Controller, or a message consumer. Each adapter converts input data according to its own protocol and calls the same input port.

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderApiController {
    private final PlaceOrderUseCase placeOrder;
    private final OrderApiPresenter presenter;

    public OrderApiController(
            PlaceOrderUseCase placeOrder,
            OrderApiPresenter presenter
    ) {
        this.placeOrder = placeOrder;
        this.presenter = presenter;
    }

    @PostMapping
    public ResponseEntity<PlaceOrderResponse> create(
            @Valid @RequestBody PlaceOrderRequest request,
            @AuthenticationPrincipal CurrentUser user
    ) {
        PlaceOrderCommand command = new PlaceOrderCommand(
                user.id(),
                request.productId(),
                request.quantity()
        );

        PlaceOrderResult result = placeOrder.execute(command);
        PlaceOrderResponse response = presenter.toResponse(result);

        URI location = URI.create("/api/orders/" + result.orderId());
        return ResponseEntity.created(location).body(response);
    }
}
~~~

The HTML adapter can return a template; the REST adapter returns JSON. Both use the same use case so ordering rules are not duplicated across two Controllers.

This does not mean every UI must share one DTO. Form requests, JSON requests, application commands, HTML ViewModels, and response DTOs can differ because they belong to different contracts.

## 12. Handling validation and errors in the right layer

Validation takes several forms and should be placed according to meaning:

| Check type | Example | Appropriate location |
|---|---|---|
| Protocol syntax | Valid JSON, numeric query parameter | HTTP adapter/framework |
| Input structure | Required fields, non-blank strings, minimum quantity | Request DTO and Bean Validation |
| Use case rules | Can the user order this product? | Application service/policy |
| Domain invariants | Positive quantity, valid total amount | Domain entity/value object |
| Storage rules | Unique constraints, foreign keys | Database adapter and database |

The Controller can use `@Valid` to catch malformed forms before invoking the use case. However, the use case must still enforce business rules because it can be invoked from REST, message consumers, or background jobs.

The domain should not return errors as HTTP status codes. It can throw domain exceptions or return typed failure outcomes. Adapters translate those errors into HTTP `400`, `403`, `404`, `409`, or error pages matching the contract.

In Spring MVC, `@ControllerAdvice` and `@ExceptionHandler` provide a place for error translation in the web adapter. Do not let application services return `ModelAndView` or `ResponseEntity` merely for Controller convenience.

## 13. Transactions and use case boundaries

Clean Architecture typically places transaction boundaries around a use case or a business unit of work. An MVC Controller should not manage transactions directly by opening and closing database sessions.

An order creation flow might include:

1. Reading authoritative product and price data.
2. Checking ordering rules.
3. Reserving inventory.
4. Saving the order.
5. Writing an outbox event if events must be published after commit.

If steps must be atomic in the same database, the application service can define the transaction boundary. If inventory or payment lives in another service, one database transaction cannot cover the whole system; design sagas, reservations, idempotency, or appropriate compensating mechanisms.

Do not keep a transaction open while waiting for a user to fill out a form or waiting for another HTTP request. Each request normally begins and ends its transaction within the execution of the use case.

## 14. Suggested package structure

A package structure following Clean Architecture can place MVC and persistence adapters in the outer ring:

~~~text
com.example.shop
  domain
    order
      Order.java
      OrderLine.java
      OrderStatus.java
    shared
      Money.java
  application
    port
      in
        PlaceOrderUseCase.java
      out
        OrderRepository.java
        ProductCatalog.java
    usecase
      PlaceOrderService.java
    model
      PlaceOrderCommand.java
      PlaceOrderResult.java
  adapter
    in
      web
        OrderController.java
        OrderApiController.java
        PlaceOrderForm.java
        PlaceOrderRequest.java
        OrderPresenter.java
        OrderApiPresenter.java
        OrderViewModel.java
    out
      persistence
        JpaOrderRepositoryAdapter.java
        SpringDataOrderJpaRepository.java
        OrderJpaEntity.java
        OrderPersistenceMapper.java
  infrastructure
    config
      WebConfig.java
      PersistenceConfig.java
~~~

Package names do not dictate architecture. A project can package by feature such as `order` and divide into `domain`, `application`, `adapter` inside each feature. What matters is that actual imports and dependencies point inward.

Avoid creating an oversized `common` or `shared` package containing every DTO and helper. Shared data types need clear ownership; otherwise layers cross-depend on an unbounded code area.

## 15. Testing when combining MVC and Clean Architecture

Separating boundaries lets each test type focus on one responsibility:

| Layer | Test type | What to verify |
|---|---|---|
| Domain | Unit test | Invariants, calculations, state transitions |
| Application use case | Unit test | Orchestration, port calls, results, and errors |
| MVC input adapter | MVC slice test | Binding, validation, authentication, HTTP contract |
| Presenter | Unit test | Mapping results to ViewModels/responses |
| Persistence adapter | Integration test | ORM mapping, queries, transactions, constraints |
| End-to-end flow | Component/E2E test | A user journey through real adapters |

Domain tests do not need to boot Spring. Use case tests can use fake repositories or mock ports. MVC tests use `MockMvc` to verify statuses, responses, and Views. Persistence tests use an appropriate database to verify real ORM behavior.

Example testing a use case through its port:

~~~java
@Test
void createsOrderAndReturnsApplicationResult() {
    Product product = anAvailableProduct(9L);
    given(catalog.findAvailableProduct(9L)).willReturn(product);
    given(orders.save(any(Order.class)))
            .willAnswer(invocation -> {
                Order order = invocation.getArgument(0);
                return order.withId(42L);
            });

    PlaceOrderResult result = service.execute(
            new PlaceOrderCommand(7L, 9L, 2)
    );

    assertThat(result.orderId()).isEqualTo(42L);
    assertThat(result.statusCode()).isEqualTo("PLACED");
    verify(orders).save(any(Order.class));
}
~~~

The test does not need to know whether the service is called from a Spring Controller or a REST adapter. It checks the business goal through the input port.

Example MVC slice test focused on HTTP:

~~~java
@WebMvcTest(OrderApiController.class)
class OrderApiControllerTest {
    @Autowired
    MockMvc mockMvc;

    @MockitoBean
    PlaceOrderUseCase placeOrder;

    @Test
    void rejectsQuantityBelowMinimum() throws Exception {
        mockMvc.perform(post("/api/orders")
                        .with(csrf())
                        .with(authentication(authenticationFor(7L)))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content("""
                                {
                                  "productId": 9,
                                  "quantity": 0
                                }
                                """))
                .andExpect(status().isBadRequest());

        verifyNoInteractions(placeOrder);
    }
}
~~~

This is a conceptual example; security configuration and principal types must match the concrete application. The test verifies that the adapter rejects invalid input before invoking the use case. Business rules must still be tested separately in domain/application.

`authenticationFor` is a fixture helper creating an `Authentication` with the `CurrentUser` principal expected by the Controller. For applications not using Spring Security, omit authentication setup and configure `MockMvc` accordingly.

## 16. When should you apply Clean Architecture around MVC?

Not every application needs full port/adapter rings. Scale, lifespan, and business complexity determine the right level of separation.

Clean Architecture is helpful when:

- Business logic has many rules, states, and workflows.
- The same use case is invoked from HTML, REST, messaging, or batch jobs.
- There are many external integrations or potential persistence changes.
- Fast business testing is needed without booting frameworks.
- Multiple teams develop in parallel and need clear dependency boundaries.
- The system has a long lifespan requiring adapter changes while keeping core rules intact.

A simpler MVC structure can fit when:

- It is a small internal CRUD application with few rules.
- Data and screens are nearly one-to-one.
- There is only one protocol and one stable data source.
- The overhead of extra interfaces, mappers, and packages exceeds benefits.

Even small applications should preserve basic principles: thin Controllers, clear validation, no sensitive data leaked to Views, no database queries in Views, and no duplicated business rules. You can start simple and extract ports/use cases when concrete needs arise.

## 17. Common misconceptions

| Misconception | Reality |
|---|---|
| MVC and Clean Architecture are mutually exclusive choices | MVC can act as the outer UI adapter of Clean Architecture |
| MVC Model is always a domain entity | Model in MVC frameworks can simply be data for the View |
| Controller must hold the entire business flow | Controller should convert requests into use case inputs |
| Clean Architecture requires an interface for every class | Interfaces are useful at boundaries needing dependency inversion |
| Repositories always belong to the domain | Ports are typically defined in application/domain; JPA adapters sit in outer rings |
| ViewModel is the domain model | ViewModel serves presentation and can change independently |
| Using Spring annotations means Clean Architecture cannot be applied | Most rules can stay independent; framework coupling is a deliberate trade-off |
| JPA entities must be separated from domain in every project | Separate when benefits of independence, lifecycle, or mapping outweigh cost |
| A use case must return `ModelAndView` | Use cases return application results; adapters decide HTTP or View |
| More layers always equal better architecture | Quality comes from clear boundaries and proper dependencies, not class count |

## 18. Roadmap for migrating an existing MVC application

You do not need to rewrite the whole application to improve boundaries. You can proceed incrementally by use case:

1. Pick a flow with clear business logic, such as placing an order or issuing a refund.
2. Document requests, results, and rules currently inside the Controller.
3. Separate commands and results from form objects or Spring's `Model`.
4. Move business rules into domain objects or application services.
5. Define an input port for the use case if adapters need decoupling.
6. Put database access behind a repository port owned by inner layers.
7. Create a JPA adapter implementing the port and add integration tests.
8. Keep the Controller focused on binding requests, calling the use case, and choosing responses.
9. Create a presenter/mapper if the ViewModel differs from the application result.
10. Migrate other flows as needed without mechanically cloning structures.

After each step, verify HTTP contracts and business rules. Refactoring should preserve existing behavior unless a behavior change is explicitly requested.

## 19. Checklist for evaluating MVC and Clean Architecture boundaries

When reviewing a web module, check:

- Does the Controller depend on a use case / input port rather than persistence details?
- Are Request DTOs converted into appropriate commands before entering the application layer?
- Do use cases avoid depending on `HttpServletRequest`, `ModelAndView`, and templates?
- Do domain entities hold core rules without needing Spring MVC?
- Are repository ports defined in inner layers and implemented by JPA adapters?
- Do presenters convert application results into ViewModels / response DTOs per contract?
- Do Views only render data without calling repositories or deciding business rules?
- Are domain/application errors mapped by adapters into appropriate HTTP responses?
- Are transaction boundaries placed around use cases without spanning user interaction time?
- Can tests verify domain/use cases without booting the entire web stack?
- Are any interfaces or mappers created purely ceremonially without protecting a real boundary?
- Would changing the web framework or database force modifying core rules?

MVC and Clean Architecture complement each other when each model is used for its intended purpose. MVC organizes interaction and presentation; Clean Architecture keeps business rules at the center and points dependencies inward. When combined, Controllers become input adapters, presenters and ViewModels become output adapters, while use cases and domain models decide behavior. Layer separation can increase gradually with complexity, provided key boundaries remain clear and justified.
