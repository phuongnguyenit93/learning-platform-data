# Relationship Between Controller and Model When Executing Actions

In the Model–View–Controller (MVC) architecture, a user action typically starts at the UI, passes through the Controller, modifies or queries the Model, and then the result is returned to the View for display. The relationship between Controller and Model determines whether the application maintains a clear boundary between receiving requests and executing business logic.

For example, when a user clicks the **Confirm order** button, the application needs to identify the order, validate the request, verify that the user is authorized to perform the action, check whether the order meets confirmation conditions, update the status, and return a result. The Controller coordinates the request's processing flow; the Model is responsible for the order's state and business rules.

## 1. Roles of Controller and Model

### Controller Receives and Coordinates Actions

The Controller is the entry point for an action from outside the application. In web applications, that action is usually represented by an HTTP request. The Controller's primary responsibilities are:

- Identify the action through the route, HTTP method, or corresponding dispatch mechanism.
- Read input data from path parameters, query parameters, headers, or the request body.
- Validate data at the communication level, such as required fields, data types, and formats.
- Obtain authenticated user details and coordinate with the access-control mechanism.
- Convert received data into a meaningful call to the Model, then invoke the appropriate operation.
- Receive results or errors from the Model and decide the appropriate response: return JSON, render a View, redirect, or return an HTTP status code.

The Controller should understand **which operation the user is requesting** and **which protocol is used to communicate with the application**. It should not decide core rules itself, such as which orders can be confirmed, whether inventory quantity is sufficient, or which states are allowed to transition.

### Model Manages Data and Business Rules

The Model represents the data and business behavior that the application must manage. Depending on project organization, the Model can include domain objects, application services, data access components, and components collaborating to fulfill a use case.

When handling an action, the Model can:

- Read current state from the data source.
- Check business conditions and invariants.
- Perform state transitions or business calculations.
- Coordinate data persistence and ensure related changes are applied consistently.
- Return business-meaningful results or raise business errors when an action is invalid.

The Model does not need to know that the request arrived over HTTP, which button the user clicked, which Controller called it, or which HTML page will display the result. Thus, the same business operation can be reused from a web UI, an API, a background job, or another processing flow.

### Dependency Relationship Between the Two Components

In a typical MVC processing flow, the Controller calls the Model and receives results from the Model. The Model does not call back into the Controller to ask it to display a UI or build an HTTP response.

```mermaid
flowchart TD
    U[User performs an action] --> R[Request or UI event]
    R --> C[Controller receives and validates input]
    C -->|Business call| M[Model enforces rules and updates state]
    M -->|Business result or error| C
    C -->|Response data| V[View or HTTP response]
    V --> U
```

The arrow from Controller to Model represents a processing call. The reverse arrow represents the result returned from that call; it does not mean the Model depends on the Controller. This is an essential boundary: the Controller knows how to invoke business logic; the Model does not know details of the communication layer.

## 2. Processing Flow When a User Performs an Action

Consider the action of confirming an order. A typical flow may proceed as follows:

1. **User sends a request.** The browser sends a request to an endpoint for confirming an order, such as `POST /orders/{id}/confirm`.
2. **Controller receives and converts inputs.** The Controller reads the order ID, form content, and authenticated user information. It validates request structure and format conditions.
3. **Controller constructs a business call.** The Controller turns the required data into parameters or a command object, and calls the corresponding Model operation.
4. **Model fetches required state.** The business component looks up the order by ID and reads related data from the repository.
5. **Model checks rules.** The Model verifies whether the order exists, whether the user is permitted to act per business policy, and whether the current status allows confirmation.
6. **Model executes the action.** If conditions are valid, the Model updates the state and persists the result. Changes that must happen together should be handled within an appropriate transaction boundary.
7. **Model returns result.** The Model returns business information after processing or raises a meaningful error, such as order not found or cannot be confirmed in its current state.
8. **Controller builds response.** The Controller turns the result into response data, selects an appropriate status code or View, and sends it back to the user.

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller
    participant Model as Model / business service
    participant Repo as Repository

    User->>Browser: Click "Confirm order"
    Browser->>Controller: POST /orders/{id}/confirm
    Controller->>Controller: Validate request structure
    Controller->>Model: confirmOrder(command)
    Model->>Repo: Find order by id
    Repo-->>Model: Current order
    Model->>Model: Check permissions and state rules
    Model->>Model: Transition status to CONFIRMED
    Model->>Repo: Save changes
    Repo-->>Model: Save result
    Model-->>Controller: Business result
    Controller-->>Browser: HTTP response
    Browser-->>User: Display result
```

The diagram describes a success case. If input data is invalid, the Controller can reject the request before calling the Model. If the order does not exist or violates business rules, the Model returns an error; the Controller translates that error into an appropriate response.

## 3. Data Contract Between Controller and Model

The Controller and Model must agree on a clear contract: which operation is called, what data is needed, and how results are represented. This contract keeps the two components loosely coupled to each other's internal details.

### Pass Needed Data, Not HTTP Objects

Suppose the Controller receives an order confirmation request. It can convert the data into a command object as follows:

```java
public record ConfirmOrderCommand(
    UUID orderId,
    UUID actorId,
    String note
) {}
```

The Controller calls the Model with business data:

```java
orderApplicationService.confirmOrder(
    new ConfirmOrderCommand(orderId, currentUser.id(), request.note())
);
```

The Model receives the order ID, actor, and necessary note. The Model does not receive `HttpServletRequest`, `HttpSession`, `HttpServletResponse`, `ModelAndView`, or any web-framework-dependent object. Passing those objects into the Model ties business logic to how the application receives requests.

### Distinguishing Request Data, Commands, and Domain Objects

The following data types serve different purposes:

| Data type | Role | Example |
|---|---|---|
| Request DTO | Describes data sent by the UI/API | `ConfirmOrderRequest(note)` |
| Command | Describes a request to perform a business operation | `ConfirmOrderCommand(orderId, actorId, note)` |
| Domain object | Represents business state and behavior | `Order`, `OrderLine` |
| Response DTO or View model | Describes data to return to the UI | `OrderResponse(id, status)` |

Not every project needs all four object types. In small applications, some types may be combined. However, you must recognize the purpose of each type to avoid directly using request structures as domain models or returning entire domain objects to APIs.

### Result and Error Conventions

The Model should return business results or raise business errors. For example:

- Success: return the confirmed order or a confirmation result containing the order ID and new status.
- Data not found: raise `OrderNotFoundException`.
- Invalid action: raise `InvalidOrderStateException`.
- Not permitted: raise an access-denied error matching application policy.

The Model should not return `ResponseEntity`, HTTP status codes, HTML pages, or template names. Those details belong to the communication layer. The Controller or a centralized error-handling component maps business results and errors into responses for the protocol in use.

## 4. Java Implementation Example with Spring MVC

The example below illustrates how a Controller receives a request, turns data into a command, and calls a business service. The service coordinates with the domain object and repository to execute the action.

Imports, constructors, getters, and supporting type definitions are omitted to focus on responsibility boundaries between components.

### Request DTO and Controller

```java
public record ConfirmOrderRequest(
    @NotBlank String note
) {}
```

```java
@RestController
@RequestMapping("/orders")
@RequiredArgsConstructor
public class OrderController {

    private final OrderApplicationService orderService;

    @PostMapping("/{id}/confirm")
    public ResponseEntity<OrderResponse> confirm(
            @PathVariable UUID id,
            @Valid @RequestBody ConfirmOrderRequest request,
            @AuthenticationPrincipal AppPrincipal principal) {

        ConfirmOrderCommand command = new ConfirmOrderCommand(
            id,
            principal.userId(),
            request.note()
        );

        Order confirmedOrder = orderService.confirmOrder(command);
        return ResponseEntity.ok(OrderResponse.from(confirmedOrder));
    }
}
```

The Controller in this example performs tasks belonging to the HTTP boundary: extracting `id`, validating the request with `@Valid`, obtaining the authenticated user, constructing the command, calling the service, and turning the result into a response. It does not mutate the order's state itself or write confirmation rules itself.

### Business Service and Domain Object

```java
@Service
@RequiredArgsConstructor
public class OrderApplicationService {

    private final OrderRepository orderRepository;

    @Transactional
    public Order confirmOrder(ConfirmOrderCommand command) {
        Order order = orderRepository.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        order.assertCanBeConfirmedBy(command.actorId());
        order.confirm();

        return orderRepository.save(order);
    }
}
```

```java
public class Order {

    private UUID ownerId;
    private OrderStatus status;
    private List<OrderLine> lines;

    public void assertCanBeConfirmedBy(UUID actorId) {
        if (!ownerId.equals(actorId)) {
            throw new OrderAccessDeniedException();
        }
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderStateException(
                "Only an order in DRAFT status can be confirmed"
            );
        }

        if (lines == null || lines.isEmpty()) {
            throw new EmptyOrderException();
        }

        status = OrderStatus.CONFIRMED;
    }
}
```

In this example, `OrderApplicationService` coordinates the use case: loading the order, calling domain behavior, and saving changes within a transaction. The `Order` object protects state transition rules. The Controller only knows the `confirmOrder` contract and its result.

In a real application, checking the actor's permissions must also be placed in a layer with sufficient information and appropriate responsibility. The Controller or security layer can block requests right at the application boundary; the business service can check resource-level permissions; the Model must still protect its core invariants. Do not rely on the UI hiding an action button to guarantee security.

## 5. Error Handling Between Controller and Model

An action can fail at multiple stages. Request errors must be distinguished from errors arising from business logic:

| Scenario | Component typically detecting it | Common API response |
|---|---|---|
| Missing required field or invalid format | Controller / request validator | `400 Bad Request` |
| Not logged in or invalid credentials | Security layer at application boundary | `401 Unauthorized` |
| User lacks permission to access resource | Security layer or business service | `403 Forbidden` |
| Order does not exist | Model / business service | `404 Not Found` |
| Order is in a state that cannot be confirmed | Model / business service | `409 Conflict` |
| Unexpected system error | Infrastructure or error-handling layer | `500 Internal Server Error` |

These codes are common mappings, not mandatory rules for every API. Your project's API contract should consistently define status codes and error structures.

With Spring MVC, `@ControllerAdvice` and `@ExceptionHandler` can centralize error mapping:

```java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ApiError> handleNotFound(
            OrderNotFoundException exception) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(new ApiError("ORDER_NOT_FOUND", exception.getMessage()));
    }

    @ExceptionHandler(InvalidOrderStateException.class)
    public ResponseEntity<ApiError> handleInvalidState(
            InvalidOrderStateException exception) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("INVALID_ORDER_STATE", exception.getMessage()));
    }
}
```

Through centralized mapping, the Model can preserve the business meaning of errors while the API standardizes how errors are presented. Controllers do not need to repeat the same `try/catch` block across every endpoint. Unexpected errors must also be logged appropriately without exposing internal details in user-facing responses.

### What Happens When Saving Data Fails?

If an action updates multiple related pieces of data, the Model or business service must define a transaction boundary. For example, confirming an order might simultaneously update order status and record inventory reservation. If a required step fails, changes within the same transaction must be rolled back so data does not end up in a half-completed state.

The Controller only receives the final outcome of the operation. It should not open a database connection itself to try fixing state when the Model reports an error. For requests that may be retried due to unstable networks, business design should also consider idempotency or duplicate-processing prevention if the operation has effects that cannot be repeated arbitrarily.

## 6. Common Coupling Mistakes

| Practice | Consequence | Better organization |
|---|---|---|
| Controller checks all business rules itself | Rules scatter across endpoints and easily become inconsistent | Move rules into the Model or business service |
| Controller accesses database tables and updates multiple columns itself | Controller depends on storage structure and struggles to guarantee transactions | Invoke Model business operations; let the Model coordinate persistence |
| Model accepts `HttpServletRequest` or returns `ResponseEntity` | Model becomes coupled to HTTP and web framework | Use commands, domain data types, and business results |
| Model calls Controller to request redirects or send responses | Circular dependency between components and hard to test independently | Model returns results; Controller decides the response |
| Checking conditions only in the UI or Controller | Actions can be called directly via API or other flows without protection | Protect invariants in the Model and check permissions in the appropriate layer |
| Returning domain objects directly to API | May accidentally expose internal fields or tie API contract to domain structure | Convert results into Response DTOs or View models |

An easily spotted sign of unclear boundaries is rewriting the same rule in multiple Controllers. For example, if every endpoint checks `order.status == DRAFT` itself before confirming, that rule might be missed when a background job or another API performs the same action. Placing the rule in the Model ensures every caller obeys the same condition.

## 7. Testing the Relationship Between Controller and Model

Each component can be tested according to its responsibility, followed by end-to-end integration tests for the full flow.

### Testing the Controller

Controller tests focus on the HTTP contract and coordination:

- Does the endpoint accept the right HTTP method and parameters?
- Are requests with missing or invalid data rejected properly?
- Is authenticated user info passed into the command?
- Does the Controller call the right business operation with the required data?
- Are success results and business errors mapped to responses matching the contract?

In unit tests, `OrderApplicationService` can be replaced with a mock to verify that the Controller calls the right method and builds the appropriate response. This test does not need to prove that `Order`'s state transition rules are correct.

### Testing the Model and Business Services

Model tests focus on business behavior and consistency:

- Is an order in a valid state confirmed?
- Is an order in an invalid state rejected?
- Is an empty order rejected?
- Are domain object invariants always preserved after the operation?
- When saving fails, does the transaction roll back the necessary changes?

These tests should call business methods or application services directly with appropriate input data. No HTTP request is needed to test a purely business rule.

### Integration Testing

Integration tests send requests through Spring MVC using the real business components and an appropriate data store. They catch wiring bugs between layers, such as misconfigured routes, incorrect data conversions, wrong error mappings, or changes not persisting as expected. For sensitive actions, authentication and authorization tests are needed to verify that invalid or unauthorized requests cannot mutate data.

## 8. Checklist When Designing an MVC Action

Before finalizing an endpoint or UI action, verify:

- Does the Controller receive the request and convert data into a clear business contract?
- Does the Model protect the necessary rules and invariants itself?
- Does the Model avoid depending on HTTP, View, and Controller?
- Are request data, business data, and response data separated where necessary?
- Do input errors, business errors, and system errors have consistent handling?
- Are related data changes protected by an appropriate transaction or consistency mechanism?
- Do Controller, Model, and integration flows have tests matching each layer's responsibility?

## Conclusion

When a user performs an action, the Controller receives the request, validates data at the communication boundary, invokes the appropriate Model operation, and translates the result into a response. The Model manages state and business rules, decides whether the action is valid, and coordinates saving changes. Clear data contracts and a dependency direction from Controller to Model allow each component to be modified, reused, and tested with less mutual impact.
