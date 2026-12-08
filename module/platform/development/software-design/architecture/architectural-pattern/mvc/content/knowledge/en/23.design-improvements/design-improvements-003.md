# Separating Input Handling and Response Creation from Business Code

In web applications following the **MODEL_VIEW_CONTROLLER (MVC)** architecture, the Controller is typically where HTTP requests are received, input data is transformed, processing is invoked, and a View or response is returned. If the Controller also contains business rules, data queries, message formatting, and response content decisions, it becomes a focal point of multiple responsibilities. Then, changing the UI or adding a new API can force the team to edit business logic unrelated to HTTP.

An important improvement is **separating input handling and response creation from business code**. The Controller and presentation adapters handle translating between the web protocol and application calls. The Application Service orchestrates the use case; the Domain Model and policies protect business rules. Use case results are converted into a ViewModel or Response DTO at the presentation boundary.

This separation allows the same use case to be called from an HTML page, a REST API, a background job, or a message handler without duplicating rules. It also makes testing easier to target: test binding at the web layer, rules at the domain/application layer, and presentation data in mappers/ViewModels.

## 1. Identifying the Problem: The Controller Is Doing Too Much

A Controller that starts simple can gradually accumulate many responsibilities:

- Reading path, query, form fields, and JSON body.
- Converting types, checking format, and verifying required values.
- Retrieving user identity and checking permissions.
- Finding entities in the database.
- Calculating prices, fees, status, or business conditions.
- Calling multiple repositories and external services.
- Managing transactions.
- Translating exceptions into HTTP status codes.
- Formatting currency, dates, and status labels.
- Building ViewModels, JSON responses, redirects, and notifications.

Some responsibilities belong to the HTTP boundary; some belong to the use case; some belong to the domain; some are only for display. When they are mixed in the same method, the Controller becomes hard to read, hard to test, and hard to reuse.

### Example of an Overloaded Controller

```java
@PostMapping("/orders")
String createOrder(
        @RequestParam String customerId,
        @RequestParam String productId,
        @RequestParam int quantity,
        Principal principal,
        Model model) {

    Customer customer = customerRepository.findById(customerId)
            .orElseThrow(() -> new IllegalArgumentException("Customer not found"));
    Product product = productRepository.findById(productId)
            .orElseThrow(() -> new IllegalArgumentException("Product not found"));

    if (!customer.getOwnerId().equals(principal.getName())) {
        throw new AccessDeniedException("Not allowed");
    }
    if (quantity <= 0 || quantity > 100) {
        model.addAttribute("error", "Invalid quantity");
        return "orders/new";
    }
    if (product.getAvailableQuantity() < quantity) {
        model.addAttribute("error", "Insufficient product stock");
        return "orders/new";
    }

    BigDecimal total = product.getPrice().multiply(BigDecimal.valueOf(quantity));
    Order order = new Order(customer, product, quantity, total);
    orderRepository.save(order);

    model.addAttribute("message", "Created order " + order.getId());
    return "orders/success";
}
```

This code illustrates multiple issues at once: the Controller queries data itself, checks ownership itself, decides stock availability itself, calculates total price, creates the entity, and persists data. The order creation rule can only run through this HTTP handler; a background job or another API would easily end up duplicating the logic.

## 2. Defining Responsibility Boundaries

A common division in MVC is:

| Responsibility | Appropriate Place | Example |
|---|---|---|
| Receiving HTTP path/query/body/headers | Controller or web adapter | `@PathVariable`, `@RequestBody` |
| Type conversion and syntax checking | Binding/converter/Request DTO | Valid UUID, properly formatted date |
| Checking input constraints | Request DTO/Form Object validator | Non-blank name, quantity within input bounds |
| Orchestrating an application action | Application Service/Use Case | `CreateOrderUseCase` |
| Protecting invariants and domain rules | Domain Model/Policy | Do not confirm an empty order |
| Reading/writing data | Repository/Infrastructure | Load product, save order |
| Converting results into View data | Presenter/Mapper/ViewModel factory | Status label, formatted total |
| Rendering HTML or JSON | View/Serializer/Response adapter | Thymeleaf, JSON converter |
| Mapping errors to HTTP | Exception handler/Controller advice | 404, 409, 422 |

Boundaries can vary by application size, but the principle is that business code should not depend on HTTP details or template engines. Conversely, the Controller can know HTTP but should not become where business policies are defined.

### Data Flow After Separation

```mermaid
flowchart TD
    R[HTTP Request] --> C[Controller / Input Adapter]
    C --> B[Bind, Convert, Validate Input]
    B -->|Valid| CMD[Command or Query]
    CMD --> A[Application Service / Use Case]
    A --> D[Domain Model and Policy]
    A --> RP[Repository Port]
    RP --> DB[(Database / Infrastructure)]
    DB --> RP
    D --> A
    A --> RES[Application Result]
    RES --> MAP[Presenter / Response Mapper]
    MAP --> VM[ViewModel / Response DTO]
    VM --> V[View / Serializer]
    V --> HTTP[HTTP Response]
    B -->|Invalid| ERR[Input Error Response]
    A -->|Application/Domain Error| EH[Exception Mapper]
    EH --> HTTP
```

The Controller translates the protocol into input for the use case. The use case does not need to know whether the request came from an HTML form or JSON. The use case result is not necessarily HTML or an HTTP response; the presentation adapter decides how to represent it.

## 3. Separating Input Data from the Domain Model

You should not bind requests directly into business entities by default. Requests have their own structure and update permissions; the Domain Model has its own state and invariants.

### Request DTO or Form Object

An input DTO describes the fields the client is allowed to send:

```java
public record CreateOrderRequest(
        @NotNull UUID productId,
        @Min(1) @Max(100) int quantity,
        @NotBlank @Size(max = 80) String deliveryNote
) {}
```

The Request DTO does not need to contain `ownerId`, `status`, `total`, `approvedAt`, or fields decided by the server. The Controller receives the DTO, gets the actor from the security context, and converts it into a command.

### Command for the Use Case

A Command describes the intent to perform an application action:

```java
public record CreateOrderCommand(
        CustomerId customerId,
        ProductId productId,
        int quantity,
        String deliveryNote,
        UserId actorId
) {}
```

A Command can use application/domain IDs and types instead of HTTP types. It is not mandatory to create a command class for every endpoint; create one when it clarifies the use case and data boundary.

### Controller Converting a Request DTO into a Command

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {

    private final CreateOrderUseCase createOrder;
    private final CurrentUser currentUser;

    OrderController(
            CreateOrderUseCase createOrder,
            CurrentUser currentUser) {
        this.createOrder = createOrder;
        this.currentUser = currentUser;
    }

    @PostMapping
    ResponseEntity<OrderCreatedResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {

        CreateOrderCommand command = new CreateOrderCommand(
                new CustomerId(currentUser.customerId()),
                new ProductId(request.productId()),
                request.quantity(),
                request.deliveryNote(),
                new UserId(currentUser.id()));

        OrderCreatedResult result = createOrder.execute(command);
        URI location = URI.create("/api/orders/" + result.orderId().value());

        return ResponseEntity.created(location)
                .body(new OrderCreatedResponse(result.orderId().value()));
    }
}
```

`CurrentUser` is an abstraction at the web/application adapter layer to obtain the authenticated identity; for instance, it avoids forcing the Domain Model to depend on `Principal`, `HttpServletRequest`, or Spring Security. `CustomerId` can be determined from the actor or from a verified customer-selection rule; do not trust an arbitrary `customerId` if the user is not allowed to place orders for that customer.

## 4. Distinguishing Binding, Input Validation, and Business Rules

Separating input handling does not mean every validation must sit in the Controller. There are multiple layers of checks with different purposes:

| Validation Layer | Question | Example | Where Performed |
|---|---|---|---|
| Binding/conversion | Can the value be converted to the expected type? | Malformed UUID | Framework converter |
| Input validation | Does the data satisfy the request contract? | Quantity must be from 1 to 100 | Request DTO/Form validator |
| Business validation | Is the action valid in the current state? | Is the product still for sale? | Application/domain |
| Authorization | Is the actor allowed to perform this action on this resource? | Is the user allowed to create an order for this customer? | Security policy/use case |
| Persistence constraint | Does the data violate storage constraints? | Unique order code | Database and data layer |

Client-side validation only improves user experience. The server must still re-check. Some conditions such as stock or order status can change between when the user opens the form and when they submit; they need to be verified inside the use case/transaction.

### Example Check in the Domain Model

```java
public void addLine(Product product, int quantity) {
    if (status != OrderStatus.DRAFT) {
        throw new OrderNotEditableException(id);
    }
    if (quantity <= 0) {
        throw new InvalidOrderQuantityException(quantity);
    }
    lines.add(OrderLine.create(product, quantity));
}
```

The Domain Model protects invariants whether the call comes from the web, a batch job, or a test. The Controller cannot be the only place protecting these conditions.

## 5. Moving Business Orchestration into the Application Service

The Application Service receives commands/queries, loads necessary data, invokes domain behavior, coordinates repositories, and manages the transaction boundary of the use case.

```java
public interface CreateOrderUseCase {
    OrderCreatedResult execute(CreateOrderCommand command);
}
```

```java
@Service
class CreateOrderService implements CreateOrderUseCase {

    private final ProductRepository products;
    private final CustomerRepository customers;
    private final OrderRepository orders;
    private final OrderPermissionPolicy permissions;

    CreateOrderService(
            ProductRepository products,
            CustomerRepository customers,
            OrderRepository orders,
            OrderPermissionPolicy permissions) {
        this.products = products;
        this.customers = customers;
        this.orders = orders;
        this.permissions = permissions;
    }

    @Transactional
    public OrderCreatedResult execute(CreateOrderCommand command) {
        Customer customer = customers.findById(command.customerId())
                .orElseThrow(CustomerNotFoundException::new);
        permissions.checkCanCreateOrder(command.actorId(), customer);

        Product product = products.findAvailableForOrder(command.productId())
                .orElseThrow(ProductUnavailableException::new);

        Order order = Order.create(customer.id());
        order.addLine(product, command.quantity());
        order.setDeliveryNote(command.deliveryNote());

        Order saved = orders.save(order);
        return new OrderCreatedResult(saved.id());
    }
}
```

This is an illustrative example. In a real system, checking and reserving stock requires atomic operations or appropriate concurrency mechanisms; merely reading available stock and then saving the order can cause race conditions. The application service orchestrates the use case, while the Domain Model protects internal invariants.

Do not move all code from the Controller into one giant service while keeping all responsibilities mixed. Divide clearly: the use case orchestrates, the domain holds rules, repositories access data, and mappers prepare representations.

## 6. Separating Output Data from Business Results

A use case result should express what happened at the application level without carrying template or HTTP details.

For example:

```java
public record OrderCreatedResult(OrderId orderId) {}
```

For another use case, the result may contain information needed by the caller:

```java
public record OrderSummaryResult(
        OrderId id,
        OrderStatus status,
        Money total
) {}
```

The presentation adapter converts this result into a response DTO or ViewModel:

```java
public record OrderCreatedResponse(String id, String message) {}

public final class OrderResponseMapper {
    public OrderCreatedResponse toResponse(OrderCreatedResult result) {
        return new OrderCreatedResponse(
                result.orderId().value().toString(),
                "The order has been created.");
    }
}
```

The mapper lives in the presentation/API adapter because messages and response shapes belong to the communication contract. If a message needs translation, use a message code or message source at the presentation layer instead of storing HTTP wording in the Domain Model.

### ViewModel for Server-Rendered Views

A ViewModel can contain formatted data and display flags:

```java
public record OrderDetailViewModel(
        String reference,
        String statusLabel,
        String totalText,
        boolean showCancelAction
) {}
```

`showCancelAction` only helps the UI render the button. When the user submits a cancel request, the backend must still check permissions and cancellation conditions in the use case. Do not use UI flags as an authorization mechanism.

## 7. Separating Query and Command When Read Needs Differ from Write Needs

Some screens need aggregated, formatted, or multi-source joined data, whereas write use cases need Domain Entities to protect behavior. You can separate:

- **Command path:** receives intent to change, checks permissions and rules, mutates the Model, and saves.
- **Query path:** retrieves a projection/DTO tailored to the screen without needing to load the full entity when unnecessary.

For example:

```java
public interface OrderQueryService {
    OrderDetailViewModel getDetail(OrderId id, UserId viewer);
}

public interface CancelOrderUseCase {
    void execute(CancelOrderCommand command);
}
```

This is a read/write separation of responsibilities that can be used without implementing full CQRS with two databases or event sourcing. Only separate query/command when data shapes and processing requirements actually differ.

## 8. Creating Responses in the Right Adapter

One use case can be invoked by multiple adapters:

```mermaid
flowchart TD
    H[HTML Controller] --> UC[CreateOrderUseCase]
    API[REST Controller] --> UC
    JOB[Scheduled Job] --> UC
    MSG[Message Handler] --> UC
    UC --> D[Domain Model]
    UC --> RP[Repository]
    H --> HV[HTML ViewModel / Redirect]
    API --> AV[JSON Response DTO]
    JOB --> JR[Job Result / Metrics]
    MSG --> MR[Message Ack / Event]
```

Each adapter has its own way of representing the result:

- An HTML Controller can redirect and attach a flash message.
- A REST Controller can return `201 Created`, `Location`, and a JSON body.
- A Job can record logs, metrics, or batch results.
- A Message handler can acknowledge, retry, or emit downstream events.

An Application Service should not return `ModelAndView`, `ResponseEntity`, `IActionResult`, template names, or request framework objects. Those types tie the use case to a specific adapter.

## 9. Error Handling: Keep Semantics in the Application, Map at the Protocol

Use cases and Domain Models should express errors meaningful to the action: `OrderNotFoundException`, `OrderNotEditableException`, `ProductUnavailableException`. The web adapter translates them into statuses, Views, or response bodies.

Spring MVC example:

```java
@RestControllerAdvice
class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ProblemDetail> handleNotFound() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "The requested order was not found.");
        problem.setTitle("Resource not found");
        problem.setProperty("code", "ORDER_NOT_FOUND");
        return ResponseEntity.status(HttpStatus.NOT_FOUND).body(problem);
    }

    @ExceptionHandler(OrderNotEditableException.class)
    ResponseEntity<ProblemDetail> handleConflict() {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "The order is no longer in an editable state.");
        problem.setTitle("Operation cannot be performed");
        problem.setProperty("code", "ORDER_NOT_EDITABLE");
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }
}
```

In server-rendered MVC, an exception handler or Controller can translate errors into an error ViewModel. Request binding/validation errors are usually handled at the web boundary to safely preserve form data. Business errors are mapped according to use case semantics.

Do not return stack traces, SQL, or internal database messages to clients. Detailed logging belongs to observability infrastructure; user-facing messages belong to the response adapter.

## 10. Security: Separating Input Does Not Mean Trusting Input

A Request DTO limits bound fields, but does not by itself prove the sender has permission to perform the action.

Principles:

- Obtain the actor from the authenticated identity; do not trust `actorId` or `ownerId` self-reported by the client.
- Only accept fields that the use case allows the client to control.
- Check permissions on resources in application/policy using authoritative data.
- Do not use hidden fields or ViewModel flags as proof of permission.
- Validate syntax at the boundary and verify business rules in the authoritative layer.
- Apply CSRF protection for cookie-based authentication flows where appropriate.
- Escape user data when rendering HTML.
- Do not include tokens, passwords, or sensitive data in error responses/logs.

For example, an order creation request can send `productId` and `quantity`, while price, payment status, and owner must be determined by the backend. If a product has customer-contract pricing, the use case must load and apply the active pricing policy.

## 11. Transactions and Side Effects Belong to the Use Case Flow

A Controller should not open a transaction just to group repository calls. A transaction typically wraps a use case or a business-meaningful write operation.

For example, creating an order may require:

1. Checking that the actor has permission to create the order.
2. Verifying the product and price.
3. Reserving or deducting stock with an appropriate concurrency mechanism.
4. Creating the order and order lines.
5. Recording events to be published after commit.

The application service orchestrates the transaction and steps requiring database atomicity. Calling email, payment, or external services may require an outbox, saga, or separate workflow; do not hold database transactions open while waiting on network calls unnecessarily.

Splitting the Controller does not automatically solve transactions. Transaction boundaries must be chosen according to use case consistency.

## 12. Handling File Uploads and Special Inputs

Some inputs should not be converted straight into a large byte array inside a Command or Domain Entity. For file uploads, the web adapter can receive a `MultipartFile`, check protocol limits, and convert it into a suitable abstraction such as a stream, metadata, and storage reference.

```java
public record UploadDocumentCommand(
        UserId actorId,
        DocumentCategory category,
        String originalFileName,
        String declaredContentType,
        InputStreamSource content
) {}
```

`InputStreamSource` here is an illustrative abstraction; the application can define its own port to avoid depending on Spring. The use case must check permissions, size, actual content type, safe storage naming, and storage policy. Do not trust file extensions or MIME types sent by the client.

The presentation adapter decides whether to return `201`, a preview page, or an upload error; domain/application does not need to know the file came from `MultipartFile`.

## 13. Refactoring Large Controllers Step by Step

You do not need to rewrite the entire application to separate responsibilities. You can refactor incrementally while preserving observable behavior.

### Step 1: Record the Current Contract

List URL, HTTP method, inputs, status, responses, redirects, flash messages, and errors. Write or supplement tests protecting critical cases before moving code.

### Step 2: Create a Request DTO / Form Object

Extract scattered parameters into an object describing the endpoint's input. Keep only fields the client is allowed to send. Add appropriate conversion and validation.

### Step 3: Create a Command/Query

Convert web inputs into use case data types. Get the actor from the security context and pass it into the command via an appropriate ID/abstraction.

### Step 4: Move Orchestration to an Application Service

Move data loading, repository coordination, and domain behavior calls into the use case. Choose an appropriate transaction boundary.

### Step 5: Move Rules to the Domain Model/Policy

If business conditions live in the Controller or procedural services, move invariants into appropriate entities/value objects/domain services. Do not move HTTP syntax validation into the Domain Model.

### Step 6: Create Application Results and ViewModel / Response DTO

Have the use case return a protocol-neutral result. The adapter maps the result into display data or JSON.

### Step 7: Separate Exception Mapping and Messages

Map semantic errors to statuses/Views. Keep error codes stable and messages safe; do not let the Domain Model return template names or HTTP wording.

### Step 8: Remove Old Code and Verify Behavior

Once tests confirm the new flow, delete the old business logic from the Controller. Re-check responses, authorization, transactions, logging, and error cases.

```mermaid
flowchart TD
    A[Controller with many responsibilities] --> B[Specify request/response and add tests]
    B --> C[Extract Request DTO / Form]
    C --> D[Create Command / Query]
    D --> E[Move orchestration into Use Case]
    E --> F[Move invariants into Domain / Policy]
    F --> G[Create Result and ViewModel / Response DTO]
    G --> H[Separate error mapping]
    H --> I[Delete duplicate logic in Controller]
    I --> J[Run tests and compare behavior]
```

## 14. Before and After Refactoring Example

### Before: Controller Knows Business and Response Details

```java
@PostMapping("/orders/{id}/cancel")
String cancel(@PathVariable UUID id, Principal principal, Model model) {
    Order order = orderRepository.findById(id).orElseThrow();

    if (!order.getCustomerId().equals(principal.getName())) {
        throw new AccessDeniedException("Forbidden");
    }
    if (order.getStatus() == OrderStatus.SHIPPED) {
        model.addAttribute("error", "Shipped orders cannot be cancelled");
        model.addAttribute("order", order);
        return "orders/detail";
    }

    order.setStatus(OrderStatus.CANCELLED);
    orderRepository.save(order);
    model.addAttribute("message", "Order cancelled");
    return "orders/detail";
}
```

### After: Controller Passes Input, Use Case Executes Action

```java
@PostMapping("/orders/{id}/cancel")
String cancel(
        @PathVariable UUID id,
        Principal principal,
        RedirectAttributes flash) {

    cancelOrder.execute(new CancelOrderCommand(
            new OrderId(id), new UserId(principal.getName())));

    flash.addFlashAttribute("notice", "Order cancellation requested.");
    return "redirect:/orders/" + id;
}
```

```java
@Service
class CancelOrderService implements CancelOrderUseCase {

    private final OrderRepository orders;
    private final OrderPermissionPolicy permissions;

    @Transactional
    public void execute(CancelOrderCommand command) {
        Order order = orders.findById(command.orderId())
                .orElseThrow(OrderNotFoundException::new);

        permissions.checkCanCancel(command.actorId(), order);
        order.cancel();
        orders.save(order);
    }
}
```

```java
public void cancel() {
    if (status == OrderStatus.SHIPPED || status == OrderStatus.DELIVERED) {
        throw new OrderCannotBeCancelledException(id);
    }
    if (status != OrderStatus.PENDING && status != OrderStatus.CONFIRMED) {
        throw new OrderCannotBeCancelledException(id);
    }
    status = OrderStatus.CANCELLED;
}
```

The "after" example is a sketch; actual cancellation policies must follow product business rules. The Controller no longer decides which states can be cancelled. The Domain Model protects state transition conditions; the policy checks permissions; the application service orchestrates; the Controller decides redirects and notifications.

## 15. Testing After Separation

When responsibilities are divided, tests can focus on the right layer:

| Test Type | What to Verify | Example |
|---|---|---|
| Controller/Web test | Binding, validation, route, status, and mapping | Invalid UUID returns 400; valid input calls use case |
| Application service test | Orchestration, permissions, repositories, and transaction intent | Unauthorized actor does not save order |
| Domain unit test | Invariants and state transitions | Delivered order cannot be cancelled |
| Repository integration test | Queries, mapping, and persistence | Save then reload preserves status |
| Presenter/Mapper test | Application result to correct ViewModel | Status `CANCELLED` displays cancelled label |
| End-to-end test | Complete user flow | Submit form, redirect, and view result |

### Important Tests

- Requests missing fields or having invalid format do not invoke the use case.
- Requests containing out-of-contract fields do not alter owner, role, price, or status.
- The use case rejects actors without sufficient permissions.
- The Domain Model rejects invalid state transitions even when called outside the web.
- Business errors are mapped to appropriate status and error codes.
- Mappers do not put sensitive data into ViewModels/Response DTOs.
- After refactoring, URLs, statuses, redirects, and response contents still follow the existing contract.

Do not test every layer exclusively with mocks. Domain tests should run domain logic directly; repository tests need a suitable database; web tests need real MVC infrastructure to check binding and exception handling.

## 16. Common Refactoring Mistakes

### Moving All Code into One Giant Service

The Controller becomes shorter, but the new service holds HTTP requests, ViewModels, SQL, and rules. Separate by responsibility and keep application services focused on use cases.

### Letting Application Services Accept `HttpServletRequest` or `ModelAndView`

The use case becomes locked to Spring MVC. Convert needed data into commands/queries and return protocol-neutral results.

### Returning Entities Directly to Views or JSON

Responses can expose internal fields, trigger lazy loading, or couple to persistence schemas. Use a ViewModel/Response DTO when the presentation contract differs from the entity.

### Putting All Validation in the Controller

Business conditions can be bypassed when the use case is called from a batch job or another API. The Controller handles binding/input; domain/application protects rules and permissions.

### Putting All Validation in the Domain Model

The domain does not need to know date strings in query parameters or form error messages. Conversion and syntax belong to adapters; invariants belong to the domain.

### Creating Interfaces and Mappers for Every Class

Abstractions are only helpful when they create a boundary, swap implementations, or define a meaningful contract. Avoid pass-through layers with no clear responsibility.

### Using ViewModel Flags Instead of Authorization

Hiding buttons in the UI does not prevent direct requests. The use case must check permissions when executing the action.

### Losing Error Information Across Layers

If every error is converted into a generic `RuntimeException`, the Controller cannot map it accurately. Keep semantic errors or stable application error codes.

### Unintentionally Changing the HTTP Contract During Refactoring

Structural refactors should preserve URLs, statuses, response schemas, and observable behavior unless a separate API change is planned.

## 17. When Is Further Splitting Not Needed Yet?

Not every Controller needs a chain of Controller → Mapper → Facade → Interactor → Service → Manager for a simple operation. If an endpoint only reads a list with no complex rules and a query service already produces an appropriate ViewModel, adding more layers can make it harder to follow.

Split when specific signs appear:

- Business rules are duplicated across multiple endpoints or adapters.
- The Controller has many business branches and is hard to test.
- View/HTTP types are leaking into application/domain.
- The request model and entity have different field sets or update permissions.
- The same use case needs to be invoked from web, jobs, or message handlers.
- Complex presentation logic needs independent testing.
- Transactions or authorization are being done inconsistently across places.

Keep the design just enough: one Form Object, one use case, and one ViewModel may already suffice for a screen; only add ports, policies, or presenters when they clarify a necessary boundary.

## 18. Design Checklist Before Completion

- [ ] Controller only handles protocol, binding, orchestration dispatch, and response selection.
- [ ] Request DTO/Form Object only accepts fields the client is allowed to send.
- [ ] Actor identity is obtained from an authenticated context.
- [ ] Input validation and business rules are distinguished.
- [ ] Application Service represents a meaningful use case.
- [ ] Domain Model/Policy protects invariants and business permissions.
- [ ] Repository is only responsible for data access according to contract.
- [ ] Transaction boundary aligns with the use case.
- [ ] Use case result does not depend on HTTP or a template engine.
- [ ] ViewModel/Response DTO only contains data allowed to be presented.
- [ ] Exceptions are mapped into safe and consistent responses.
- [ ] Tests cover binding, use cases, domain behavior, and response mapping.
- [ ] Refactor preserves observable behavior if no contract change was requested.

## Conclusion

Separating input handling and response creation from business code helps the Controller maintain its role as an HTTP adapter, while application/domain takes responsibility for executing actions and protecting rules. Request DTOs/Form Objects describe the data clients are allowed to send; Commands/Queries express use case intent; Application Services orchestrate; Domain Models and Policies protect invariants; and ViewModels/Response DTOs are built at the presentation boundary.

When refactoring, start from the request/response contract, add tests protecting behavior, separate inputs, move orchestration into use cases, move rules back to the domain, and create appropriate output models. There is no need to add classes just to make Controllers short; the goal is to put every decision in the right place so the same business logic can be used across adapters, tested independently, and have its UI changed without disrupting core rules.
