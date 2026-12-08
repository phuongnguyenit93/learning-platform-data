# Coordinating Application Services or Operating on the Model

## 1. The Orchestration Role of the Controller

In the **Model–View–Controller (MVC)** architecture, the Controller receives external interactions and coordinates how the application processes those interactions. In web applications, the input is usually an HTTP request; the output can be an HTML View, a redirect, or JSON data.

The Controller must translate a protocol-level request into an operation the application understands. For example, the request `POST /orders/42/cancel` expresses the intent to cancel order ID `42`. The Controller reads the order ID, user info, and request data, then forwards the request to the component authorized to execute cancellation rules.

There are two common organizational approaches:

- **Operating directly on the Model:** the Controller invokes a simple Model behavior when the operation has a small scope and does not need to coordinate multiple components.
- **Coordinating via an Application Service:** the Controller invokes a use case or application service when the operation needs to coordinate multiple Models, repositories, transactions, access permissions, or side effects.

These two approaches are not mutually exclusive. An Application Service often invokes Domain Model behaviors to execute business logic. What matters is that the Controller maintains its request orchestration role, while business rules live in components that can protect and reuse them.

## 2. What Should a Controller Do?

A web Controller typically handles the following tasks:

1. Receive the request and determine the action based on route, HTTP method, and parameters.
2. Read input data, perform type conversion, and run validation at the request boundary.
3. Obtain required context info such as the current user or locale.
4. Invoke the appropriate Model behavior or application service.
5. Transform the result into data for the View or a response per the HTTP contract.
6. Select the View, redirect, status code, or response format.

The Controller can also coordinate protocol details such as query parameters, path variables, headers, cookies, and multipart uploads. Those details should be converted into clear data types or commands before entering business logic.

The Controller should not become the home for rules like price calculation, ownership checks, order state transitions, shipping fee computation, or refund coordination. When those rules live in the Controller, they are easily duplicated across other endpoints and hard to test outside the web environment.

## 3. Operating Directly on the Model

In MVC, the Controller may invoke Model behavior directly when the operation is simple, clearly scoped, and requires no multi-component coordination. This is common in small MVC examples or applications whose Model is tied to UI state.

For example, a list Model might manage the currently selected item:

```java
public class ProductSelectionModel {
    private Long selectedProductId;

    public void select(Long productId) {
        if (productId == null || productId <= 0) {
            throw new IllegalArgumentException("Invalid product ID");
        }
        this.selectedProductId = productId;
    }

    public Optional<Long> selectedProductId() {
        return Optional.ofNullable(selectedProductId);
    }
}
```

The Controller can accept the product selection action and call `model.select(productId)`. The Model itself protects basic conditions of the state it manages. If the Model notifies the View of changes via an Observer mechanism, the View can read the updated state and refresh the UI.

In web apps using Spring MVC, a simpler example has the Controller retrieve a domain object from a service/repository and call its behavior:

```java
@PostMapping("/{id}/rename")
public String rename(
        @PathVariable long id,
        @Valid @ModelAttribute("form") RenameProductForm form,
        BindingResult errors) {
    if (errors.hasErrors()) {
        return "products/rename";
    }

    Product product = productRepository.findById(id)
            .orElseThrow(() -> new ProductNotFoundException(id));
    product.rename(form.name());
    productRepository.save(product);

    return "redirect:/products/" + id;
}
```

This snippet illustrates calling the `rename` behavior on the Model. However, once the application involves authorization rules, transactions, duplicate-name checks, audit logging, or event publishing, putting all those steps into the Controller causes it to bloat. At that point, move the use case into an application service.

## 4. When Is an Application Service Needed?

An **Application Service** represents an application-level operation, often called a use case. It coordinates the components needed to complete the operation and defines an appropriate transaction boundary.

Consider an application service when a request needs to:

- Read or modify multiple Domain Models or aggregates.
- Coordinate multiple repositories or data sources.
- Enforce authorization rules tied to the resource and current user.
- Execute a multi-step transaction requiring atomicity.
- Write audit logs, emit domain events, or send messages after business logic succeeds.
- Be invoked from multiple interfaces, such as web MVC, REST APIs, background jobs, or message consumers.
- Have a flow complex enough to warrant testing as an independent use case.

For example, cancelling an order may require checking order status, confirming the user has permission to cancel, releasing reserved inventory, creating a refund request, and recording history. The Controller should not orchestrate each of those steps itself. It only needs to call `orderApplicationService.cancel(...)` and turn the outcome into a response.

## 5. Responsibility Boundaries Between Controller, Application Service, and Model

| Component | Primary responsibility | Example |
|---|---|---|
| Controller | Receive request, convert input, call use case, select response | Read `orderId`, get current user, return redirect |
| Application Service | Orchestrate a use case, manage transactions, call business components | Cancel order, release stock, create refund request |
| Domain Model | Protect domain invariants and behavior | `Order.cancel()`, `Inventory.reserve()` |
| Repository | Persist and retrieve aggregates or data per contract | `OrderRepository.findById()` |
| View / Response DTO | Present results per output contract | Order detail page or JSON response |

Typical flow diagram:

```mermaid
flowchart TD
    A[HTTP request] --> B[Controller]
    B --> C[Parse and validate request]
    C --> D[Application Service / Use Case]
    D --> E[Repository]
    E --> F[Domain Model]
    F --> E
    D --> G[Transaction / Event]
    D --> H[Use case result]
    H --> B
    B --> I[View or HTTP response]
```

The Application Service does not necessarily hold every rule. It orchestrates the behavior of the Domain Model. For instance, `OrderApplicationService` can load `Order`, invoke `order.cancel(reason)`, and save it back. The rule "a delivered order cannot be cancelled" should belong to `Order` or an appropriate domain policy, so that any calling flow must comply.

## 6. Complete Example with Spring MVC

Suppose the order cancellation feature needs to identify the user, check permissions, check order status, and record the change.

### 6.1. Input object

```java
public record CancelOrderRequest(
        @NotBlank @Size(max = 300) String reason) {}
```

This object describes the data the request is permitted to send. Do not use the `Order` entity as the direct binding target from the browser, because clients should not be allowed to arbitrarily send fields like `status`, `approvedBy`, or `cancelledAt`.

### 6.2. Domain Model holding the rules

```java
public class Order {
    private OrderStatus status;
    private String cancellationReason;

    public void cancel(String reason) {
        if (status == OrderStatus.SHIPPED
                || status == OrderStatus.DELIVERED) {
            throw new OrderCannotBeCancelledException();
        }
        if (status == OrderStatus.CANCELLED) {
            throw new OrderAlreadyCancelledException();
        }

        this.status = OrderStatus.CANCELLED;
        this.cancellationReason = reason;
    }
}
```

`Order` protects the state transition rules. It does not need to know whether the request came from Spring MVC, a REST API, or a background job.

### 6.3. Application Service orchestrating the use case

```java
@Service
public class OrderApplicationService {
    private final OrderRepository orderRepository;
    private final OrderAuthorization authorization;
    private final InventoryService inventoryService;
    private final RefundService refundService;

    public OrderApplicationService(
            OrderRepository orderRepository,
            OrderAuthorization authorization,
            InventoryService inventoryService,
            RefundService refundService) {
        this.orderRepository = orderRepository;
        this.authorization = authorization;
        this.inventoryService = inventoryService;
        this.refundService = refundService;
    }

    @Transactional
    public void cancel(long orderId, UserId actor, String reason) {
        Order order = orderRepository.findById(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        authorization.checkCanCancel(actor, order);
        order.cancel(reason);
        inventoryService.releaseReservation(order);
        refundService.requestRefundIfRequired(order);

        orderRepository.save(order);
    }
}
```

This is an illustrative example of orchestration. In real systems, refunds or communicating with external services often cannot fit entirely within a single database transaction. A transactional outbox, message queue, saga, or asynchronous workflow may be needed to ensure consistency and safe retries. Do not hold a database transaction open while waiting on a slow external service response.

### 6.4. Controller receiving the request and choosing the response

```java
@Controller
@RequestMapping("/orders")
public class OrderController {
    private final OrderApplicationService orderService;
    private final CurrentUser currentUser;

    public OrderController(
            OrderApplicationService orderService,
            CurrentUser currentUser) {
        this.orderService = orderService;
        this.currentUser = currentUser;
    }

    @PostMapping("/{id}/cancel")
    public String cancel(
            @PathVariable long id,
            @Valid @ModelAttribute("form") CancelOrderRequest form,
            BindingResult errors,
            RedirectAttributes redirectAttributes) {
        if (errors.hasErrors()) {
            return "orders/detail";
        }

        orderService.cancel(id, currentUser.id(), form.reason());
        redirectAttributes.addFlashAttribute(
                "message", "Order cancellation request has been submitted.");
        return "redirect:/orders/" + id;
    }
}
```

The Controller does not need to know how inventory reservations are released or how refund requests are dispatched. It simply passes request-validated data to the use case and decides how to respond.

Example messages must match the actual semantics of the system. If refunds are processed asynchronously, do not claim the money has been refunded immediately; instead, inform the user that the cancellation request has been received and is being processed.

## 7. Validation in the Controller vs. Rules in the Model

Validation often has multiple layers because each layer guards a different kind of condition.

| Check type | Example | Appropriate place |
|---|---|---|
| Syntax and data type | `orderId` must be numeric, `reason` cannot be blank | Binding / Controller |
| Input constraints | Reason length must not exceed 300 characters | Request DTO / validation layer |
| Business rules | Delivered orders cannot be cancelled | Domain Model / Domain Policy |
| Resource permissions | Users may only cancel orders within their scope | Application Service / authorization policy |
| Storage constraints | Order ID must be unique | Database constraint and business layer |

Checks in the Controller enable early feedback and field-level errors. However, business checks should not live solely in the Controller because the same use case can be called from different adapters. The Domain Model and Application Service must protect core conditions even when requests do not originate from the web UI.

## 8. Transactions and Side Effects

The Application Service is usually the right place to define the use case's transaction boundary. For example, transitioning order status and saving history may need to succeed or fail together. The Domain Model decides whether the transition is valid; the repository persists changes; the transaction manager guarantees atomicity for database operations inside the transaction.

Side effects such as sending emails, publishing messages, or calling payment services require separate consideration:

- Do not send emails before the data transaction commits if the email announces a saved change.
- Do not assume a database transaction can roll back an HTTP request already sent to an external service.
- Use post-commit event publishing or a transactional outbox when events must not be lost between commit and publish.
- Design idempotency or business keys for operations that might be retried, such as creating payments or refund requests.
- Log events and correlation IDs so a use case can be traced across components.

The Controller should not habitually open transactions for every endpoint. Transaction boundaries should reflect the use case and typically sit at the Application Service or corresponding orchestration layer.

## 9. Error Handling and Converting Results into Responses

The Application Service and Domain Model can return a success outcome or raise domain business errors. The Controller or a centralized error-handling mechanism translates that outcome into a protocol-appropriate response.

Examples of common cases:

| Situation | Common HTTP response | View feedback |
|---|---|---|
| Malformed request | `400 Bad Request` | Error attached to field or request content |
| Unauthenticated | `401 Unauthorized` or redirect to login depending on app | Authentication prompt |
| Unauthorized | `403 Forbidden` or `404 Not Found` per resource-hiding policy | Cannot perform action message |
| Order not found | `404 Not Found` | Not-found page or error response |
| Business state disallows | `409 Conflict` in many APIs | Explanation of why operation cannot complete |
| Unexpected error | `500 Internal Server Error` | Generic message and tracking ID if available |

In Spring, `@ControllerAdvice` and `@ExceptionHandler` can convert exceptions into consistent error pages or JSON responses. Do not let every Controller duplicate error-handling logic for all error types.

Never return stack traces, query strings, connection details, or sensitive data to clients. Diagnostic details should be written to server-side logs with appropriate access control.

## 10. Controllers for HTML Views vs. Controllers for APIs

A single use case can be invoked from multiple adapters. For instance, order cancellation might have an HTML-returning Controller and a JSON-returning REST Controller. Both should call the same Application Service rather than duplicating business rules.

```java
@RestController
@RequestMapping("/api/orders")
public class OrderApiController {
    private final OrderApplicationService orderService;
    private final CurrentUser currentUser;

    public OrderApiController(
            OrderApplicationService orderService,
            CurrentUser currentUser) {
        this.orderService = orderService;
        this.currentUser = currentUser;
    }

    @PostMapping("/{id}/cancel")
    public ResponseEntity<Void> cancel(
            @PathVariable long id,
            @Valid @RequestBody CancelOrderRequest request) {
        orderService.cancel(id, currentUser.id(), request.reason());
        return ResponseEntity.noContent().build();
    }
}
```

The HTML Controller may return a View name or redirect; the REST Controller returns status and body per the API contract. Both are adapters for the same use case. The Application Service does not need to know whether the client uses HTML or JSON.

## 11. Testing Controllers and Application Services

Separating responsibilities allows testing each layer with different goals:

| Scope | What to verify | How to test |
|---|---|---|
| Controller | Routing, binding, validation, use case call, selected View or status | Web layer test / MockMvc |
| Application Service | Orchestration order, authorization, transactions, and reaction to dependency outcomes | Unit test with mocked dependencies; integration test for transactions |
| Domain Model | Invariants and valid state transitions | Standalone unit test |
| Repository | Mapping and data queries | Repository integration test |
| Full use case | Request flows through adapter, service, persistence, and response | Integration test |

For example, tests for the cancel-order use case should cover cancellable orders, shipped orders, unauthorized users, nonexistent orders, and errors when releasing inventory. Controller tests can verify that malformed requests do not invoke the Application Service and successful requests redirect to the right page.

You do not need to spin up the entire UI to test cancellation rules. Conversely, Domain Model unit tests do not replace Controller tests for HTTP binding, status codes, and responses.

## 12. Common Design Mistakes

1. **Fat Controller:** the Controller contains queries, calculations, authorization, transactions, and side effects. Move use cases to Application Services and rules to appropriate Domain Models.
2. **Anemic Model with scattered rules:** the Model only has getters/setters while state transition rules sit across multiple Controllers. Move invariants back into the Model or domain policies.
3. **Controller calling another Controller:** couples business logic to HTTP. Use an Application Service or shared application-layer component.
4. **Application Service holding all rules:** an orchestration service should not turn into a bloated class. Let the Domain Model own its behavior and invariants.
5. **Using entity as request object:** clients can bind into sensitive or non-updatable fields. Use explicit request DTOs.
6. **Placing transaction at wrong boundary:** part of the use case commits while another part fails. Define transactions around the business operation and design separately for external side effects.
7. **Swallowing exceptions in the Controller:** returning success even though the use case failed or losing diagnostic info. Route errors through centralized handling and proper responses.

## 13. Deciding Between Direct Model Operation and Application Service

You can use these questions when designing an action:

- Does the operation only change a simple state with local rules and no need to coordinate repositories or other services? If yes, calling Model behavior directly may suffice.
- Does the operation involve multiple steps, multiple Models, or need a transaction boundary? If yes, use an Application Service to orchestrate.
- Can the same use case be called from web, API, background jobs, or message consumers? If yes, extract the use case out of the Controller for reuse.
- Must the rule always hold regardless of which adapter calls it? Place the rule in the Domain Model or domain policy, not solely in the Controller.
- Is the Controller having to know persistence details, payments, notifications, or the ordering of multiple operations? If yes, move the orchestration into an Application Service.

There is no need to create a service for every line of code or an intermediate layer with no real responsibility. Use a service when it represents a meaningful use case or orchestration boundary.

## 14. Conclusion

The Controller is the adapter that receives interactions and orchestrates requests in MVC. For small operations, the Controller can invoke Model behaviors directly. When a use case needs to coordinate multiple Models, repositories, access permissions, transactions, or side effects, the Controller should call an Application Service. The Application Service orchestrates the workflow, while the Domain Model holds domain rules and invariants.

Keep the Controller focused on protocol and responses, place rules in the right layer, define transaction boundaries, handle errors consistently, and test each layer against its contract. This organization allows the same business logic to be used across multiple interfaces without duplicating handling code.
