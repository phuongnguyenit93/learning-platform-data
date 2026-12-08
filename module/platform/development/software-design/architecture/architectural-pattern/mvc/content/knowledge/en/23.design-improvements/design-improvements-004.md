# Extracting Use Cases into Application Services

In an MVC application, the Controller receives HTTP requests, translates input data into business calls, and chooses the response. When the application is small, a Controller can handle several steps while remaining easy to understand. However, as business logic grows, Controller methods often start querying multiple repositories, checking conditions, mutating state, calling external services, emitting events, and coordinating transactions. At that point, the Controller is no longer just an HTTP adapter and has become where use cases are executed.

**Extracting use cases into application services** is the practice of moving the business orchestration of a user action into an application service. The Controller remains responsible for receiving requests, binding, validation at the web boundary, and creating responses; the application service is responsible for executing a use case; the domain model protects business rules and invariants.

For **Model–View–Controller (MVC)** applications, this separation allows the same use case to be called from a web page, REST API, background job, or message consumer without copying business workflows into multiple adapters. This lesson covers signs indicating a need to refactor, how to define use case boundaries, input/output design, transaction management, and testing application services.

## 1. What Is a Use Case?

A use case describes a goal an actor wants to achieve when interacting with the system. It typically represents a business-meaningful action, for example:

- Creating an order.
- Cancelling an order.
- Registering an account.
- Approving a refund request.
- Resetting a password.
- Generating a revenue report.
- Confirming a payment.

A use case does not necessarily correspond one-to-one with a URL or a CRUD method. One endpoint can execute a use case; conversely, multiple endpoints can invoke the same use case. For instance, a web UI and a mobile API can both invoke the order-creation behavior, even though their requests and responses differ.

Use case boundaries are commonly identified by:

- The business goal the actor wants to accomplish.
- The input data needed to accomplish the goal.
- The rules that must be checked.
- The states or side effects that may occur.
- The result or errors the caller needs to know.
- A meaningful transaction boundary or processing step.

A use case should have a name expressing the business action, such as `CreateOrder`, `CancelOrder`, or `ApproveRefund`. Such names are clearer than a generic service containing methods like `process`, `handle`, or `executeAction`.

## 2. Roles of Controller, Application Service, and Domain Model

These three components collaborate while holding different responsibilities.

| Component | Primary Responsibility | Example |
|---|---|---|
| Controller | HTTP routing, binding, input validation, choosing View/status/response | Receive `POST /orders` |
| Application Service | Orchestrate use case, load needed data, call domain, persist results, coordinate ports | `CreateOrderService` |
| Domain Model | Protect rules, invariants, and business state transitions | `Order.place()`, `Order.cancel()` |

An application service typically orchestrates a scenario, but should not become the place holding every rule. Rules tied to an entity or value object should live inside that domain object itself. Business rules that do not belong solely to one entity can live in an appropriate domain service or policy.

~~~mermaid
flowchart TD
    R[HTTP Request] --> C[Controller]
    C --> V[Bind and validate request]
    V --> A[Application Service / Use Case]
    A --> D[Domain Model]
    A --> P[Repositories and Ports]
    P --> I[Infrastructure Adapters]
    D --> A
    I --> A
    A --> C
    C --> O[View or HTTP Response]
~~~

The Controller knows HTTP. The application service knows the use case. The domain model knows business rules. Infrastructure adapters know database, HTTP client, message broker, or file system details.

## 3. Signs Too Much Business Logic Lives in the Controller

Not every Controller with a few conditional lines needs a service extracted. Consider refactoring when one or more of these signs appear:

- A Controller method has many sequential business steps.
- The Controller calls multiple repositories or multiple external services.
- One operation needs to check ownership, status, limits, and related conditions.
- Similar logic appears in another Controller, another API, or a background job.
- Controller tests have to mock too many dependencies to verify a single action.
- Transactions are opened at the web layer or there are multiple write operations.
- The Controller decides the order of saving, emitting events, sending emails, and calling payment.
- One business change forces edits across multiple endpoints.

Example of a Controller starting to bloat:

~~~java
@PostMapping("/orders")
public String create(
        @Valid @ModelAttribute("form") CreateOrderForm form,
        BindingResult errors,
        Principal principal
) {
    if (errors.hasErrors()) {
        return "orders/create";
    }

    User user = userRepository.findByUsername(principal.getName())
            .orElseThrow(UserNotFoundException::new);
    Product product = productRepository.findById(form.productId())
            .orElseThrow(ProductNotFoundException::new);

    if (!product.isSellable()) {
        throw new ProductUnavailableException();
    }
    if (form.quantity() <= 0) {
        throw new InvalidQuantityException();
    }

    BigDecimal total = product.getPrice()
            .multiply(BigDecimal.valueOf(form.quantity()));

    Order order = new Order(user, product, form.quantity(), total);
    orderRepository.save(order);
    inventoryRepository.reserve(product.getId(), form.quantity());
    emailService.sendOrderConfirmation(user.getEmail(), order.getId());

    return "redirect:/orders/" + order.getId();
}
~~~

This method is doing many things:

1. Receiving and validating the form.
2. Identifying the user.
3. Loading the product and checking sellability.
4. Calculating the total amount.
5. Creating the order.
6. Saving the order and reserving inventory.
7. Sending an email.
8. Choosing the redirect.

Some steps are HTTP responsibilities; most of the rest belong to the use case or domain. When order creation is needed from a REST API or worker, the team would have to duplicate this logic without an application service.

## 4. Do Not Extract a Service by Moving the Method As-Is

A mechanical refactor might move the entire code into another class while keeping the same mixed responsibilities:

~~~java
public class OrderService {
    public String createOrder(
            CreateOrderForm form,
            Principal principal,
            Model model
    ) {
        // Binding, reading Principal, operating repositories,
        // choosing View name and redirect...
    }
}
~~~

This is not yet an application service with a good boundary. It still depends on Servlet/MVC APIs, Views, and UI form types.

An application service should accept HTTP-independent application data, such as a command or input DTO. It returns a business result or application result, not a template name, redirect URL, or `HttpServletRequest` object.

## 5. Designing Use Case Inputs

A command expresses the actor's intent and carries the data needed to execute the use case.

~~~java
public record CreateOrderCommand(
        String customerId,
        String productId,
        int quantity
) {}
~~~

A command should:

- Contain only the data needed for the use case, not the entire HTTP request.
- Have clear data types and units.
- Not accept fields the client is not allowed to decide, such as role, `ownerId`, or internal status.
- Not carry framework objects like `Model`, `BindingResult`, or `HttpServletRequest`.
- Be constructed in the appropriate adapter after authentication and input validation.

If user identity must be obtained from the security context, the Controller or an application adapter can convert the authenticated principal into an actor ID. Do not take `customerId` from a form if the use case must operate on the current account.

Example command that does not let the client choose the owner:

~~~java
public record CreateMyOrderCommand(
        String productId,
        int quantity
) {}
~~~

The application service receives the customer ID from a trusted actor context or an actor parameter supplied by the adapter. How the actor is passed should be consistent with the application's security policy.

## 6. Designing Use Case Outputs

An application service can return an ID, a result object, or a DTO suited to the caller's needs.

~~~java
public record CreateOrderResult(
        String orderId,
        String orderNumber,
        OrderStatus status
) {}
~~~

Do not return a managed JPA entity if the caller only needs a few fields. An entity may contain lazy relationships, internal state, and persistence details. A result object provides a more stable contract between the application layer and adapters.

One use case can return the same application result to multiple adapters:

- A Web Controller converts the result into a View Model.
- A REST Controller converts the result into a response DTO.
- A Message consumer logs the result or emits downstream events.

If two clients have different presentation needs, each adapter can map the same result into its own representation.

## 7. Extracting the Create Order Use Case into an Application Service

The following service example orchestrates the create order use case. Rules such as whether a product is sellable and whether quantity is valid should live in the corresponding domain/policy; the snippet illustrates calling a domain method to do so.

~~~java
@Service
public class CreateOrderService {
    private final CustomerRepository customerRepository;
    private final ProductRepository productRepository;
    private final OrderRepository orderRepository;
    private final InventoryPort inventoryPort;

    public CreateOrderService(
            CustomerRepository customerRepository,
            ProductRepository productRepository,
            OrderRepository orderRepository,
            InventoryPort inventoryPort
    ) {
        this.customerRepository = customerRepository;
        this.productRepository = productRepository;
        this.orderRepository = orderRepository;
        this.inventoryPort = inventoryPort;
    }

    @Transactional
    public CreateOrderResult execute(CreateOrderCommand command) {
        Customer customer = customerRepository.findById(command.customerId())
                .orElseThrow(CustomerNotFoundException::new);
        Product product = productRepository.findById(command.productId())
                .orElseThrow(ProductNotFoundException::new);

        Order order = Order.create(
                customer,
                product,
                command.quantity()
        );

        inventoryPort.reserve(
                product.getId(),
                command.quantity(),
                order.getId()
        );

        orderRepository.save(order);

        return new CreateOrderResult(
                order.getId().toString(),
                order.getOrderNumber(),
                order.getStatus()
        );
    }
}
~~~

This is an illustrative example of consolidating orchestration into one use case. In a real system, if Inventory is an external service or has its own transaction, do not assume the reserve call and saving Order roll back atomically together. In that case, design intermediate states, idempotency, outbox, or an appropriate Saga.

## 8. Controller After Refactoring

The Controller becomes shorter and keeps only web responsibilities:

~~~java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final CreateOrderService createOrderService;

    public OrderController(CreateOrderService createOrderService) {
        this.createOrderService = createOrderService;
    }

    @PostMapping
    public String create(
            @Valid @ModelAttribute("form") CreateOrderForm form,
            BindingResult errors,
            @AuthenticationPrincipal AppPrincipal principal,
            RedirectAttributes redirect
    ) {
        if (errors.hasErrors()) {
            return "orders/create";
        }

        CreateOrderCommand command = new CreateOrderCommand(
                principal.customerId(),
                form.productId(),
                form.quantity()
        );
        CreateOrderResult result = createOrderService.execute(command);

        redirect.addFlashAttribute("notice", "The order has been created.");
        return "redirect:/orders/" + result.orderId();
    }
}
~~~

The Controller does not need to know whether the order is persisted with JPA or another repository. Nor does it need to know whether `InventoryPort` is implemented via an internal call, HTTP, or messaging. The Controller only converts the request into a command, invokes the use case, and turns the result into a web response.

## 9. The Same Use Case Can Be Called from a REST API

A REST Controller can use the same application service:

~~~java
@RestController
@RequestMapping("/api/orders")
public class OrderApiController {
    private final CreateOrderService createOrderService;

    public OrderApiController(CreateOrderService createOrderService) {
        this.createOrderService = createOrderService;
    }

    @PostMapping
    public ResponseEntity<CreateOrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal AppPrincipal principal
    ) {
        CreateOrderResult result = createOrderService.execute(
                new CreateOrderCommand(
                        principal.customerId(),
                        request.productId(),
                        request.quantity()
                )
        );

        URI location = URI.create("/api/orders/" + result.orderId());
        return ResponseEntity.created(location)
                .body(new CreateOrderResponse(
                        result.orderId(),
                        result.orderNumber(),
                        result.status()
                ));
    }
}
~~~

The Web Controller and REST Controller can have different forms, validation messages, and responses while sharing the same use case. If business logic exists only in the application service, the two adapters do not have to duplicate the order creation process.

## 10. Separating Command Use Cases and Query Services

Some applications can organize the application layer into two groups:

- **Command use case:** performs an action that changes state.
- **Query service:** reads and returns data for a screen or API.

For example:

~~~java
public interface CancelOrderUseCase {
    void execute(CancelOrderCommand command);
}

public interface OrderQueries {
    OrderDetailView getDetail(String orderId, String actorId);
    Page<OrderRowView> search(OrderSearchCriteria criteria);
}
~~~

Commands and queries have different needs. Commands need to protect invariants, check permissions, and manage side effects. Queries are typically optimized for reading, projections, pagination, and filtering.

It is not mandatory to apply full CQRS with two databases or two separate data models. Separating command/query at the interface or class level is a simple way to organize application code; advanced CQRS is a broader architectural decision.

## 11. Application Service vs. Domain Service

The two types of services have different goals:

| Type | Role | Example |
|---|---|---|
| Application Service | Orchestrate use case and communication boundary | `CreateOrderService` |
| Domain Service | Execute pure domain rules that do not naturally belong to one entity/value object | `PricingPolicy` |
| Infrastructure Service/Adapter | Integrate technology or external systems | `SmtpEmailAdapter` |

An application service typically:

- Loads aggregates or required data.
- Calls behavior on domain objects.
- Coordinates repositories, gateways, or ports.
- Manages transactions at the use case level.
- Returns an application result.

A domain service typically:

- Contains pure business rules.
- Does not depend on HTTP, databases, or Spring.
- Coordinates domain objects when a rule does not belong solely to one object.

Avoid dumping every method into a class named `Service`. Place responsibilities according to the nature of the behavior.

## 12. Where Should Transactions Live?

The application service is usually the right boundary to declare transactions because a use case may consist of multiple repository operations that must commit or roll back together.

~~~java
@Transactional
public CreateOrderResult execute(CreateOrderCommand command) {
    // Load data, invoke domain behavior, and save aggregate.
}
~~~

The Controller should not open a transaction just because it receives a request. View rendering should not hold a transaction open to load data inside templates either.

A few notes:

- Transactions should be short and tied to a clear use case.
- Do not hold a transaction open while waiting on a slow external API if avoidable.
- Local database transactions do not span message brokers or independent payment services.
- For errors requiring rollback, check the framework's rollback rules and exception types.
- For multi-system operations, design state transitions and compensating actions instead of assuming distributed rollback.

If an application service calls domain methods and repositories within the same transaction, the domain still does not need to know the transaction framework. Annotations can sit at the application layer or be controlled via decorators/interceptors depending on the architecture.

## 13. Do Not Let Application Services Depend on HTTP or Views

An application service should not accept:

- `HttpServletRequest` or `HttpServletResponse`.
- `Model`, `ModelMap`, or `ModelAndView`.
- `BindingResult`.
- `RedirectAttributes`.
- `MultipartFile` directly if it is merely a Servlet/web-layer detail.
- Template names or redirect URLs.

Instead, the adapter converts data into application types:

~~~java
public record UploadDocumentCommand(
        String ownerId,
        String originalFileName,
        String contentType,
        byte[] content
) {}
~~~

For large files, avoid always reading everything into a byte array. An appropriate input port/stream abstraction can be used to avoid excessive memory consumption. The key point is that the application contract describes the business content to process, without forcing the use case to depend on Servlet `MultipartFile`.

## 14. Placing Authorization at the Right Boundary

Controllers can be protected with security filters or method security, yet the application service still needs to ensure the use case cannot be invoked unlawfully from another adapter.

Example:

~~~java
@Transactional
public void cancel(CancelOrderCommand command) {
    Order order = orderRepository.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

    authorizationPolicy.checkCanCancel(
            command.actorId(),
            order
    );

    order.cancel();
}
~~~

Here, permission is checked on the specific object. A user having the `CUSTOMER` role does not automatically allow them to cancel every order. Even if the use case is only invoked from an authenticated boundary, the actor ID must still come from a trusted security context, not arbitrarily from the payload.

Security filters protect endpoints; application/domain policies protect business actions. These two layers complement each other.

## 15. Handling Errors in Application Services and Mapping in Controllers

Application services should express errors in application or domain semantics, such as:

- `OrderNotFoundException`.
- `ProductUnavailableException`.
- `OrderCannotBeCancelled`.
- `CreditLimitExceeded`.
- `DuplicateRequestException`.

The Controller or global exception handler maps errors into web responses:

| Application Error | Possible HTML Response | Possible REST Response |
|---|---|---|
| Order not found | 404 page | 404 Not Found |
| Invalid input data | Re-render form with errors | 400 Bad Request |
| Unauthorized | 403 or 404 page per policy | 403 or 404 |
| State conflict | Conflict notification page | 409 Conflict |
| Dependency temporarily unavailable | Error page with support code | 503 Service Unavailable |

Do not let the application service return View name strings or HTTP status codes. Those values belong to the web adapter. At the same time, do not return internal exception messages or stack traces to users.

## 16. Sending Emails, Emitting Events, and Side Effects

An application service can coordinate ports for side effects, but needs to distinguish side effects that can participate in a local transaction from side effects in external systems.

For example, if an email is sent right before the transaction commits, the email may be sent while order data subsequently rolls back. If sent after commit, the process may crash between commit and sending the email.

Options:

- Write an event/outbox record in the same transaction as the data change.
- Have a worker read the outbox and send emails or publish messages.
- Design idempotent consumers to handle duplicate messages.
- Track delivery status and retry according to policy.

Do not put SMTP logic or message broker details into Controllers. The application service can publish an application event or write to an outbox via a port; infrastructure adapters handle actual communication.

## 17. Designing Small, Focused Application Services

A massive service class with dozens of methods is not automatically better than a large Controller. Each use case should have a clear scope.

Example:

~~~text
ordering/
├── application/
│   ├── CreateOrderService.java
│   ├── CancelOrderService.java
│   ├── ConfirmOrderService.java
│   ├── GetOrderDetailService.java
│   ├── command/
│   └── result/
├── domain/
│   ├── Order.java
│   ├── OrderLine.java
│   └── OrderPolicy.java
├── port/
│   ├── OrderRepository.java
│   └── InventoryPort.java
└── web/
    ├── OrderController.java
    └── OrderApiController.java
~~~

It is not mandatory for every use case to have its own class in every project. For groups of small use cases, grouping by capability is fine as long as responsibilities remain clear and the class does not become an overly broad catch-all service. Optimize for understandability and changeability rather than chasing a specific class count.

## 18. Testing Application Services Independently of MVC

Once a use case is separated from the Controller, application behavior can be tested without starting Spring MVC or MockMvc.

~~~java
@ExtendWith(MockitoExtension.class)
class CancelOrderServiceTest {

    @Mock
    OrderRepository orderRepository;

    @Mock
    AuthorizationPolicy authorizationPolicy;

    @InjectMocks
    CancelOrderService service;

    @Test
    void cancelsOrderWhenActorIsAllowed() {
        Order order = Order.confirmed();
        given(orderRepository.findById("ORD-42"))
                .willReturn(Optional.of(order));

        service.execute(new CancelOrderCommand("ORD-42", "CUSTOMER-7"));

        then(authorizationPolicy).should()
                .checkCanCancel("CUSTOMER-7", order);
        assertThat(order.getStatus()).isEqualTo(OrderStatus.CANCELLED);
        then(orderRepository).should().save(order);
    }
}
~~~

The test focuses on the use case: load the order, check permissions, invoke domain behavior, and save the result. Method names and dependencies should be adjusted to match the actual implementation.

Cases should include:

- Successful use case execution.
- Missing data.
- Unauthorized actor.
- Domain state disallowing the action.
- Dependency errors or timeouts.
- Not saving or emitting events when checks fail.
- Results and side effects matching the contract.

Do not mock domain objects if the goal is to verify their rules. Use real domain objects and mock external ports when appropriate.

## 19. Testing Controllers After Extracting Use Cases

Controller tests now only need to verify the HTTP adapter:

- Route and HTTP method are correct.
- Binding/validation works.
- Command is constructed properly from the form or request DTO.
- Use case is called.
- Result is mapped into View, redirect, or JSON.
- Errors are mapped according to the HTTP contract.

Example:

~~~java
@WebMvcTest(OrderController.class)
class OrderControllerTest {

    @Autowired
    MockMvc mockMvc;

    @MockBean
    CreateOrderService createOrderService;

    @Test
    void validFormCallsUseCaseAndRedirects() throws Exception {
        given(createOrderService.execute(any()))
                .willReturn(new CreateOrderResult(
                        "42", "ORD-42", OrderStatus.PENDING
                ));

        mockMvc.perform(post("/orders")
                        .param("productId", "P-10")
                        .param("quantity", "2"))
                .andExpect(status().is3xxRedirection())
                .andExpect(redirectedUrl("/orders/42"));

        then(createOrderService).should().execute(argThat(command ->
                command.productId().equals("P-10")
                        && command.quantity() == 2
        ));
    }
}
~~~

Controller tests do not need to repeat every order-creation rule already tested in application/domain tests. They focus on mapping between HTTP and the use case.

## 20. Integration and Transaction Testing

Service unit tests do not prove that the transaction manager, ORM mapping, or database constraints work properly. Integration tests should be added for infrastructure-dependent behaviors:

- Saving aggregates and reading them back from the database.
- Rolling back when a persistence step fails.
- Unique constraints and optimistic locking.
- Transactional events/outbox written alongside data.
- Repository queries filtering properly by actor or tenant.
- Integration adapters translating errors and responses according to contract.

An integration test can invoke the real application service with real repositories and a test database. It does not need to go through the Controller if the goal is to test transactions/use cases.

For multi-system workflows, tests must verify intermediate states, retries, and compensating actions. You cannot merely assert that a service method was called.

## 21. Refactoring Step by Step Without Changing Behavior

You do not need to rewrite the Controller and the entire business layer at once. You can migrate gradually:

1. Pick a Controller method with a clear use case.
2. Record current behavior: inputs, conditions, data changes, events, and responses.
3. Identify which steps are HTTP binding/validation and which are business logic.
4. Create web-framework-independent command/result types.
5. Move use case orchestration into an application service.
6. Move rules tied to domain objects into the domain model or appropriate policy.
7. Keep the Controller as an adapter converting forms to commands and results to responses.
8. Write unit tests for the use case and MVC tests for the Controller.
9. Add integration tests for persistence/transactions if behavior depends on infrastructure.
10. Once behavior is verified, remove duplicate legacy code.

~~~mermaid
flowchart TD
    A[Controller containing use case] --> B[Select behavior and record contract]
    B --> C[Create Command and Result]
    C --> D[Create Application Service]
    D --> E[Move orchestration to service]
    E --> F[Keep Controller as HTTP adapter]
    F --> G[Unit test use case]
    G --> H[MVC tests and integration tests]
    H --> I[Remove duplicate legacy logic]
~~~

If multiple Controllers execute the same workflow, define one shared use case and migrate each adapter to call it one by one. Avoid changing all endpoints at once unless necessary.

## 22. Common Mistakes When Extracting Use Cases into Services

### Moving the Controller Method As-Is to a Service

If the service still accepts `Model`, `HttpServletRequest`, or returns View names, it remains coupled to MVC. Create command/result types at the application boundary.

### Putting Every Rule into the Application Service

The service becomes a giant transaction script. Let entities/value objects protect invariants and use domain services for appropriate rules.

### Creating a God Service

An `OrderService` with dozens of unrelated methods makes responsibilities hard to understand. Group by use case or capability.

### Returning Persistence Entities to the Controller

This couples the web layer to ORM mapping and lifecycle. Prefer result DTOs / View Models.

### Letting the Controller Open Transactions

Transactions should align with use cases and usually sit at the application boundary.

### Using Commands That Contain the Entire Form or HTTP Request

Commands should reflect business inputs, not every UI field. Do not put internal fields or framework objects into commands.

### Skipping Authorization Because the Endpoint Is Protected

The use case can be called from another adapter. Check permissions on the actor and resource at the application/domain boundary when policy requires.

### Testing Only at the Controller Level

Controller tests mocking services do not prove business rules are correct. Application services and domain logic must be tested independently.

### Using Events to Avoid Designing the Use Case

Emitting events does not automatically make business logic clearer. Determine who owns state, who orchestrates, and how errors are handled before choosing asynchronous communication.

## 23. Application Service Review Checklist

- [ ] Each use case has a clear business goal and boundary.
- [ ] Controller focuses on HTTP, binding, validation, and responses.
- [ ] Application service does not depend on `Model`, `View`, Servlet, or `RedirectAttributes`.
- [ ] Command contains only inputs required by the use case.
- [ ] Actor ID comes from a trusted security context when required.
- [ ] Application result does not expose persistence entities or framework details.
- [ ] Rules tied to entities/value objects live in the domain model.
- [ ] Application service coordinates repositories and ports through clear contracts.
- [ ] Transactions align with the use case and have appropriate failure policies.
- [ ] External service calls have timeouts, idempotency, and error handling where needed.
- [ ] Side effects such as emails/events have a strategy consistent with commit.
- [ ] Authorization is checked at the endpoint and on objects per policy.
- [ ] Unit tests exist for both successful and failing use cases.
- [ ] MVC tests exist for binding, command mapping, and responses.
- [ ] Integration tests exist for persistence, transactions, and required adapters.
- [ ] Duplicate legacy logic has been removed after refactoring.

## Conclusion

Extracting use cases into application services restores the Controller to its proper role as an HTTP adapter. The Controller receives and validates input data at the web boundary, converts it into a command, invokes the application service, and maps the result into a View or response. The application service orchestrates a business goal, manages transaction boundaries, and calls necessary ports; the domain model protects rules and invariants. When commands/results are independent of MVC, the same use case can be reused from HTML Controllers, REST APIs, or workers. Combining unit tests for use cases, MVC tests for adapters, and integration tests for persistence enables step-by-step refactoring while preserving application behavior.
