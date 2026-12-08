# Keeping Controllers Thin Without Business Rules

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module (Learning how to organize software with layered architecture), this lesson focuses on the responsibilities of the presentation layer. We use an order creation API in an online store to identify a controller's work, how to convert HTTP requests into use case calls, and how to keep business rules in the right place.

A thin controller still has a clear job: receiving requests, validating boundary data, converting communication data, invoking application functionality, and building HTTP responses. A controller becomes bloated when it decides sales policies itself, performs business calculations, queries the database, or orchestrates multi-step flows that belong in the application and domain layers.

## 1. Where Does the Controller Sit in Layered Architecture?

The presentation layer is the boundary between the outside world and the application. For a Spring REST API, the controller is the adapter that receives HTTP requests and returns HTTP responses. It understands concepts such as:

- Paths and HTTP methods, e.g. `POST /api/orders`.
- Headers, query parameters, path variables, and JSON bodies.
- HTTP status codes, the `Location` header, and response formats.
- How to translate application errors into appropriate HTTP responses.

The controller invokes a use case in the application layer. The use case orchestrates the work; the domain model protects business rules; infrastructure adapters handle persistence or integration with external systems.

| Component | Question the Component Is Responsible for Answering |
|---|---|
| Controller | How is this HTTP request received and responded to according to the protocol? |
| Application service / use case | To fulfill the user's goal, what steps need to be coordinated? |
| Domain model | Which states and actions are valid according to business rules? |
| Repository / infrastructure adapter | With what technology is data read, written, or exchanged with external systems? |

This boundary is a way of organizing responsibilities in source code. A Spring Boot application can still package controllers, application, domain, and adapters within a single process. There is no need to split each layer into a separate server or service.

## 2. What Should a Controller Do?

A controller can perform tasks tied directly to the protocol and input/output data.

**Receiving and routing requests.** Annotations such as `@PostMapping`, `@GetMapping`, `@PathVariable`, and `@RequestParam` describe the endpoint. Spring dispatches the request to the right controller method.

**Validating data structure at the boundary.** For instance, product ID must be present, line items list must not be empty, and quantity must be positive. These are basic format and input checks before invoking the use case.

**Converting DTOs into application commands.** A JSON request is an HTTP communication contract. The controller can map the DTO into a command or input model accepted by the use case.

**Invoking the use case and receiving the result.** The controller hands processing to the application service. It does not need to know how many repositories or external services the use case calls.

**Building the HTTP response.** The controller converts the result into a response DTO, picks the right status code, and adds needed headers. For example, creating a new resource typically returns `201 Created` with a `Location` header.

Small mapping operations in the controller are not business rules. There is no need to add an extra class just to convert a simple DTO if doing so makes the code harder to follow. When mapping gets complex, using a dedicated mapper can make the controller easier to read.

## 3. What Should Not Be Placed in a Controller?

A controller should not decide whether an order is allowed to be created under sales policies, calculate final prices itself, mutate business state itself, or coordinate inventory reservation. Those decisions belong in the application service or domain model depending on the nature of the rule.

For example, a controller should not contain steps like:

- Reading product prices from a repository and calculating the total amount itself.
- Checking inventory and deciding whether an item may be sold per business policy.
- Applying discount codes, taxes, or per-customer quantity limits.
- Instantiating JPA entities directly and calling `save()`.
- Calling multiple external services according to a business workflow.
- Opening, committing, or rolling back database transactions itself.
- Deciding itself whether a paid order can be cancelled.

A useful rule of thumb for categorization: if a decision must still hold when the same business operation is called from a REST API, a background job, a message consumer, or a CLI, it should not exist only inside an HTTP controller.

### Distinguishing Boundary Validation from Business Rules

Two kinds of checks are often mixed up:

| Check Type | Example | Appropriate Place |
|---|---|---|
| Request structure and format | Required fields, valid UUID format, non-empty list, quantity greater than 0 | DTO and Bean Validation in presentation layer |
| Business rules | Product is still for sale, customer is eligible to purchase, order may be cancelled in current state | Application/domain |
| Endpoint access permission | User is logged in and has required role to call the API | Spring Security or boundary protection mechanism |
| Resource action permission | Caller is allowed to cancel this specific order | Use case and appropriate business/security policy |

Validation in the controller helps return early, consistent errors for malformed requests. However, the domain layer must still protect its invariants. You cannot assume every caller of a use case goes through the controller or that all data has already been checked by Bean Validation.

## 4. Tracing an Order Creation Request

Suppose a customer sends a request to create an order with a list of products and quantities. Processing should be divided as follows:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as OrderController
    participant A as PlaceOrderUseCase
    participant D as Domain
    participant Catalog as ProductCatalog
    participant R as OrderRepository
    participant DB as Database
    C->>P: POST /api/orders + JSON
    P->>P: Bind request and validate structure
    P->>A: PlaceOrderCommand
    A->>Catalog: Fetch sellable products
    Catalog->>DB: Query catalog
    DB-->>Catalog: Product data
    Catalog-->>A: ProductSnapshot
    A->>D: Create Order and check rules
    D-->>A: Valid Order
    A->>R: Save Order
    R->>DB: INSERT
    DB-->>R: Save result
    R-->>A: Saved Order
    A-->>P: PlaceOrderResult
    P-->>C: 201 Created + response DTO
```

The diagram only illustrates a simple flow. In practice, application may call ports to fetch products, pricing services, or inventory services; domain may reject the operation if invariants are violated. The controller does not need to coordinate each of those interactions. It only needs to know the input and output contract of the use case.

## 5. Thin Controller Example with Java and Spring

### HTTP DTOs

The request DTO represents data the client is allowed to submit. In this example, the client does not self-declare `customerId` to identify the order owner; customer identity comes from the authenticated user. This prevents a client from arbitrarily sending someone else's customer ID and impersonating the order owner.

```java
public record CreateOrderRequest(
    @NotEmpty
    List<@Valid CreateOrderItemRequest> items
) {}

public record CreateOrderItemRequest(
    @NotNull UUID productId,
    @Positive int quantity
) {}

public record OrderResponse(
    UUID orderId,
    BigDecimal total,
    String status
) {}
```

`@NotEmpty` checks that the list has at least one element; `@Valid` requests validation on each element; `@NotNull` and `@Positive` check their respective fields. For Spring to enforce these constraints, the endpoint must accept the body with `@Valid` and the application must have Bean Validation configured appropriately.

### Controller Doing Only Boundary Work

```java
@RestController
@RequestMapping("/api/orders")
public class OrderController {
    private final PlaceOrderUseCase placeOrder;

    public OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal CurrentUser currentUser) {

        var items = request.items().stream()
            .map(item -> new PlaceOrderItem(
                item.productId(),
                item.quantity()
            ))
            .toList();

        var command = new PlaceOrderCommand(
            currentUser.userId(),
            items
        );

        var result = placeOrder.handle(command);

        var response = new OrderResponse(
            result.orderId(),
            result.total(),
            result.status()
        );

        var location = URI.create("/api/orders/" + result.orderId());
        return ResponseEntity.created(location).body(response);
    }
}
```

`CurrentUser` is the application's principal type, configured in Spring Security. The example assumes the endpoint requires a logged-in user; if the principal is missing or has the wrong type, security configuration must handle that case. The controller takes the identifier from the authentication context and passes it into the command. In systems with complex authorization policies, the use case still needs to check whether the user is allowed to perform the action on the specific resource.

The controller above performs boundary tasks: receiving the DTO, converting line items into use case input, calling the use case, and creating the response. It does not query repositories, calculate totals, check inventory itself, or mutate order status.

### Use Case Contract

Application provides a contract the controller can invoke:

```java
public interface PlaceOrderUseCase {
    PlaceOrderResult handle(PlaceOrderCommand command);
}

public record PlaceOrderCommand(
    UUID customerId,
    List<PlaceOrderItem> items
) {}

public record PlaceOrderItem(
    UUID productId,
    int quantity
) {}

public record PlaceOrderResult(
    UUID orderId,
    BigDecimal total,
    String status
) {}
```

The application layer is responsible for coordinating product lookup, asking the domain to create the order, saving the order, and returning the result. Condensed example:

```java
@Service
public class PlaceOrderService implements PlaceOrderUseCase {
    private final ProductCatalog productCatalog;
    private final OrderRepository orderRepository;

    public PlaceOrderService(
            ProductCatalog productCatalog,
            OrderRepository orderRepository) {
        this.productCatalog = productCatalog;
        this.orderRepository = orderRepository;
    }

    @Transactional
    @Override
    public PlaceOrderResult handle(PlaceOrderCommand command) {
        var lines = command.items().stream()
            .map(item -> {
                var product =
                    productCatalog.getSellableProduct(item.productId());

                return new OrderLine(
                    product.id(),
                    item.quantity(),
                    product.price()
                );
            })
            .toList();

        var order = Order.place(command.customerId(), lines);
        var saved = orderRepository.save(order);

        return new PlaceOrderResult(
            saved.id(),
            saved.total(),
            saved.status().name()
        );
    }
}
```

This is where steps are coordinated and a transaction boundary is placed around persistence. Rules such as an order requiring line items, valid quantities, or allowed state transitions should be protected by the domain model. `ProductCatalog` and `OrderRepository` are abstractions needed by application; concrete adapters may use JPA, JDBC, or another service's API.

The types `CurrentUser`, `ProductCatalog`, `ProductSnapshot`, `OrderRepository`, `Order`, `OrderLine`, and `OrderStatus` are illustrative components belonging to other parts of the application, not full definitions within this snippet.

## 6. Example of a Bloated Controller and How to Separate Responsibilities

A controller easily becomes hard to maintain when every endpoint does everything itself:

```java
@PostMapping
public ResponseEntity<?> create(@RequestBody CreateOrderRequest request) {
    var product = productRepository.findById(request.productId())
        .orElseThrow();

    if (product.getStock() < request.quantity()) {
        return ResponseEntity.badRequest().body("Insufficient stock");
    }

    var total = product.getPrice()
        .multiply(BigDecimal.valueOf(request.quantity()));

    var entity = new OrderEntity();
    entity.setProduct(product);
    entity.setQuantity(request.quantity());
    entity.setTotal(total);

    orderJpaRepository.save(entity);
    product.setStock(product.getStock() - request.quantity());
    productRepository.save(product);

    return ResponseEntity.ok(entity);
}
```

This snippet has multiple responsibility issues:

- The controller knows how to query and persist JPA entities.
- The controller decides stock conditions and calculates total price itself.
- Sales rules are enforced only when requests go through this endpoint; background jobs can accidentally bypass them.
- Writing the order and updating stock may not reside inside a consistent transaction boundary.
- The persistence entity is returned directly from the API, causing schema changes to affect the HTTP contract.

The way to separate them is to move the order creation workflow into `PlaceOrderUseCase`/`PlaceOrderService`, place order rules in the domain, and let repository adapters handle persistence. The controller only converts the request into a command and the use case result into a response. If updating stock requires consistency, application must coordinate it under an appropriate transactional policy—not solve it by stuffing more repository calls into the controller.

## 7. Handling Errors Without Filling Controllers with Try-Catch

A controller can have multiple endpoints encountering errors such as order not found, invalid data, state conflicts, or authentication failures. Writing repeated `try-catch` blocks in every method lets HTTP error plumbing overshadow the main flow.

Spring supports centralized error handling with `@RestControllerAdvice`:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    ResponseEntity<ApiError> handleNotFound(
            OrderNotFoundException exception) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(new ApiError("ORDER_NOT_FOUND",
                "Order not found"));
    }

    @ExceptionHandler(OrderStateConflictException.class)
    ResponseEntity<ApiError> handleConflict(
            OrderStateConflictException exception) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("ORDER_STATE_CONFLICT",
                "Order state does not permit this operation"));
    }
}

public record ApiError(String code, String message) {}
```

This is a condensed example; the application needs to define consistent exceptions and error mapping policies. Spring MVC also provides default handling for many binding and validation errors. Validation responses can be customized in the advice or centralized error-handling mechanism.

Typically:

- `400 Bad Request`: malformed request structure or failed input validation.
- `401 Unauthorized`: unauthenticated or invalid credentials.
- `403 Forbidden`: authenticated but lacking access permission.
- `404 Not Found`: resource does not exist or its existence must not be disclosed per policy.
- `409 Conflict`: request conflicts with the resource's current state, e.g. cancelling a shipped order.
- `201 Created`: resource created successfully.

Do not send stack traces, SQL statements, secrets, or internal exception messages to the client. API responses should have stable error codes and enough content for the client to handle.

## 8. Authentication and Authorization Boundaries

Authentication answers "who is the caller?". Authorization answers "is the caller allowed to do this?". Spring Security typically handles authentication and endpoint access rules before the controller runs. The controller can receive the principal to pass identity into the command.

However, permission to perform an action on a specific order can depend on data and business state. For example, a customer can view only their own orders; support staff can view orders within their assigned scope; shipped orders may no longer be cancellable. Those checks must happen where sufficient context exists—usually in the application service or a domain policy invoked by the use case.

Do not trust `customerId`, `ownerId`, or sensitive roles submitted directly by the client in JSON. Obtain identity from the authentication context and let the use case check permissions on the specific resource.

## 9. Testing Controllers and Use Cases Separately

Separating responsibilities keeps tests focused on the right contracts:

| Test Type | What to Verify | Example |
|---|---|---|
| Web/controller test | Path, HTTP method, binding, validation, status code, response DTO | `@WebMvcTest` and `MockMvc` |
| Application test | Use case orchestrates properly, passes right data, handles results and errors | Unit test with fake/mock `ProductCatalog` and `OrderRepository` |
| Domain test | Invariants and business rules always hold | Unit test for `Order.place`, state transitions |
| Integration test | Adapters and configuration work when wired together | `@SpringBootTest`, test database, or Testcontainers |

A web test can verify that a request missing order lines receives `400`, while a valid request invokes the use case with a command containing the right user and products. That test does not need to prove the total-price calculation is correct; that is the domain test's job. Conversely, a domain test does not prove the endpoint returns `201 Created` or the exact `Location` header; the controller test verifies that.

Avoid writing all business logic tests through HTTP just because an endpoint already exists. That approach tends to make tests slow, hard to isolate on failure, and ties domain rules to web configuration.

## 10. Keeping Controllers Thin Without Adding Mechanical Layers

A thin controller does not mean the controller cannot have a single line of logic. Tasks such as mapping DTOs, choosing status codes, reading query parameters, normalizing date/time representations, or constructing headers are legitimate presentation-layer responsibilities.

Consider extracting a separate mapper when:

- Multiple endpoints share a complex mapping.
- Conversion has multiple branches depending on response type.
- Data representation rules need to be reused or tested independently.

Consider creating an application service when:

- An action involves multiple coordinated steps.
- An action can be invoked from multiple input adapters.
- A transaction boundary, authorization check, or use-case-level error handling must be defined.

Do not create interfaces, mappers, or services solely to forward a single line of code if no real responsibility boundary exists yet. Nor should you place business rules inside a controller just because the current endpoint is currently the only caller. The degree of separation should match the application's complexity and rate of change; a small CRUD app does not have to adopt full DDD or overly granular layering.

## 11. Self-Review Checklist for a Controller

When reviewing an endpoint, ask yourself:

1. Does this method primarily handle HTTP concerns and forward to a use case?
2. Is validation here limited to request structure, format, and boundary conditions?
3. Are business rules still protected if the use case is invoked from a background job or another adapter?
4. Does the controller access repositories, JPA entities, or external services directly?
5. Are identity and sensitive data obtained from a trusted source?
6. Does the response use an API-specific DTO and appropriate status code?
7. Is common error handling centralized to avoid duplication across every endpoint?
8. Can the HTTP contract be tested independently of business logic tests?

A well-organized controller lets readers see immediately what data an endpoint accepts, which use case it calls, and what result it returns. When business policies change, the development team can modify application or domain without hunting down and updating the same rule across individual controllers. That is the practical payoff of keeping the presentation layer thin with clear boundaries.
