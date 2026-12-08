# Sequence of Receiving Input, Changing State, and Updating View

In the Model–View–Controller (MVC) architecture, an interaction typically begins when a user enters data or selects an action in the UI. The application receives the input, validates the request, invokes business logic to mutate or query state, and builds a response so the View can display the result. Understanding this exact sequence helps each component maintain clear responsibilities and prevents updating the UI before business data has been processed successfully.

Consider an order confirmation feature. The user opens the detail page, enters a note, and clicks **Confirm**. The application must receive the request, authenticate the user, validate the input, verify whether the order is eligible for confirmation, save the new state, and display the result. Whether the UI uses server-side HTML or JavaScript, the server-side processing sequence must guarantee correctness.

## 1. The Overall Picture of an MVC Interaction

A typical web interaction cycle consists of these phases:

1. **User provides input:** fills a form, picks a filter, clicks a button, or opens a link.
2. **Browser sends request:** data is transmitted via URL, query string, headers, or request body with an appropriate HTTP method.
3. **Application routes request:** the web dispatcher locates the Controller and handler matching the route and method.
4. **Controller receives and validates input:** converts request data into application types, checking structure, format, and boundary validation constraints.
5. **Application layer invokes business logic:** the Controller converts required inputs into parameters or a command and invokes the appropriate use case.
6. **Model processes state:** business components read current state, check permissions and invariants, execute domain behavior, and coordinate saving changes.
7. **Transaction completes:** if the operation succeeds, changes are committed; if an error occurs within the transaction, required changes are rolled back.
8. **Controller builds response:** selects display data, View, redirect, or JSON response along with an appropriate status code.
9. **View is updated:** the browser receives new HTML or response data to update the UI.

```mermaid
flowchart TD
    U[User enters data or selects action] --> B[Browser creates HTTP request]
    B --> D[Dispatcher / routing]
    D --> C[Controller receives input]
    C --> V{Valid input?}
    V -->|No| E[Return validation errors for display]
    V -->|Yes| A[Application service]
    A --> M[Model checks rules and changes state]
    M --> T{Transaction succeeded?}
    T -->|No| X[Map error]
    T -->|Yes| R[Controller builds response]
    E --> H[View / HTTP response]
    X --> H
    R --> H
    H --> U
```

This diagram illustrates the general flow. In a Spring MVC application, `DispatcherServlet` typically receives the request and dispatches it to the matching handler. Security filters may run before the Controller. Input checking, business invocation, and View rendering can be assisted by the framework, but architectural responsibilities must remain clearly separated.

## 2. Phase 1: Receiving Input

Inputs for an interaction can arrive from several places:

| Input Source | Example | How Read in Web App |
|---|---|---|
| Path parameter | `/orders/42` | `@PathVariable` |
| Query parameter | `/orders?status=DRAFT` | `@RequestParam` |
| JSON request body | `{"note":"Checked"}` | `@RequestBody` |
| Form field | `note=Checked` | `@ModelAttribute` |
| Header | `Accept-Language: vi` | `@RequestHeader` or locale resolver |
| Authenticated identity | Current user | Security context / principal |

The Controller receives data via framework mechanisms and converts it into types meaningful to the application. Never make the business Model depend directly on `HttpServletRequest`, `HttpSession`, or similar HTTP objects.

### Choosing HTTP Method by Operation Semantics

- `GET` is for querying or displaying data and must not cause business state changes.
- `POST` is commonly used to submit forms or execute an action that creates or processes data.
- `PUT` typically represents replacing a resource according to an API contract.
- `PATCH` typically represents partially updating a resource.
- `DELETE` represents requesting deletion of a resource per an API contract.

Method selection must align with endpoint semantics and idempotency characteristics of the operation. Do not use `GET` to confirm, cancel, or pay for an order, because GET requests can be automatically re-sent by browsers, proxies, or other tools to fetch resources.

### Using DTOs to Restrict Input Data

For example, the order confirmation form only needs to accept a note:

```java
public record ConfirmOrderForm(
    @Size(max = 300, message = "Note must not exceed 300 characters")
    String note
) {}
```

This object defines the data the UI is permitted to send. Never bind requests directly onto an `Order` entity and allow users to submit fields such as `status`, `total`, `ownerId`, or `approvedBy`. Direct binding can introduce mass assignment vulnerabilities: a user can inject extra fields not displayed in the UI to attempt modifying sensitive data.

## 3. Phase 2: Validating Input and Access Permissions

Input validation happens at multiple layers, each guarding a different kind of condition.

### Structural Validation at the Interface Boundary

The Controller or data binder checks conditions determinable directly from the request:

- Whether required fields were supplied.
- Whether values match expected types, lengths, and formats.
- Whether path parameters parse into a UUID or integer.
- Whether the user is logged in.
- Whether the request includes a valid CSRF token when the endpoint uses cookies/sessions and security policy requires it.

Example with Spring MVC:

```java
@PostMapping("/{id}/confirm")
public String confirm(
        @PathVariable UUID id,
        @Valid @ModelAttribute("form") ConfirmOrderForm form,
        BindingResult errors,
        @AuthenticationPrincipal AppPrincipal principal,
        RedirectAttributes redirectAttributes) {

    if (errors.hasErrors()) {
        return "orders/confirm";
    }

    ConfirmOrderCommand command = new ConfirmOrderCommand(
        id, principal.userId(), form.note()
    );
    orderApplicationService.confirm(command);
    redirectAttributes.addFlashAttribute("message", "Order has been confirmed");
    return "redirect:/orders/" + id;
}
```

In Spring MVC, `BindingResult` must immediately follow the validated parameter so the Controller can handle binding and validation errors. When errors occur, the Controller returns the form template along with errors for the View to render. If input is valid, the Controller invokes the use case and redirects after successful processing.

### Checking Permissions and Business Rules

Successful login does not mean a user is allowed to act on every resource. The application must verify whether the user has permission to confirm the specific requested order. Permissions can be checked in the security layer, policy, or application service depending on the authorization model.

Beyond access permissions, the Model must check business invariants. For instance, the order must be in `DRAFT` status and contain at least one line item. This condition must be verified at execution time because data could have changed since the View was loaded.

Distinguishing the two validation groups:

| Check Type | Example | Typical Enforcement Location |
|---|---|---|
| Format / structure | Note max 300 characters | DTO validation / Controller |
| Identity authentication | User is logged in | Security filter / security framework |
| Resource authorization | User is allowed to confirm this order | Security policy / application service |
| Business invariant | Order is in `DRAFT` status | Domain object / Model |
| Data consistency | Do not overwrite newer changes | Transaction / concurrency control |

## 4. Phase 3: Translating Input into a Business Request

After verifying request structure, the Controller translates necessary data into a business call. A command object can be used to explicitly name the user's intent.

```java
public record ConfirmOrderCommand(
    UUID orderId,
    UUID actorId,
    String note
) {}
```

The Controller then simply constructs the command and invokes the application service:

```java
ConfirmOrderCommand command = new ConfirmOrderCommand(
    id,
    principal.userId(),
    form.note()
);

orderApplicationService.confirm(command);
```

A command is not always mandatory. For small operations, passing a few clearly named parameters is sufficient. When an action involves multiple pieces of data or needs a stable contract, a command avoids passing framework request objects into the Model.

The Controller should not execute a sequence of business rules itself—such as loading the order, checking status, updating fields, and saving to the repository. It invokes the use case; the Model or business service is responsible for enforcing business decisions.

## 5. Phase 4: Model Validates and Changes State

A state-changing action usually needs to read the current state before making a decision. For example, the application service loads the order, checks permissions, asks the domain object to confirm, and saves the result.

The domain object protects state transition rules:

```java
public class Order {
    private OrderStatus status;
    private List<OrderLine> lines;
    private String confirmationNote;
    private Instant confirmedAt;

    public void confirm(String note, Instant now) {
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderStateException(
                "Only draft orders can be confirmed"
            );
        }

        if (lines == null || lines.isEmpty()) {
            throw new EmptyOrderException();
        }

        status = OrderStatus.CONFIRMED;
        confirmationNote = note;
        confirmedAt = now;
    }
}
```

The application service orchestrates the use case and transaction:

```java
@Service
@RequiredArgsConstructor
public class OrderApplicationService {
    private final OrderRepository orderRepository;
    private final OrderAccessPolicy accessPolicy;
    private final Clock clock;

    @Transactional
    public void confirm(ConfirmOrderCommand command) {
        Order order = orderRepository.findById(command.orderId())
            .orElseThrow(() -> new OrderNotFoundException(command.orderId()));

        accessPolicy.ensureCanConfirm(command.actorId(), order);
        order.confirm(command.note(), clock.instant());
        orderRepository.save(order);
    }
}
```

`Order` protects state transition conditions. `OrderApplicationService` loads the object, coordinates the policy and repository, and places data operations inside a transaction boundary. The Controller does not need to know how the order is persisted.

### Transactions and When State Takes Effect

In Spring, `@Transactional` is typically applied via a proxy. When the service method exits normally, the transaction interceptor commits before the call returns to the Controller. If an exception causes the transaction to roll back, the Controller must not report success.

By default in Spring, unchecked exceptions usually trigger rollback; checked exceptions do not roll back by default in all configurations. If business logic uses checked exceptions, configure an appropriate rollback policy such as `rollbackFor`, and test transactional behavior.

An action updating multiple related records must have an appropriate transaction boundary. For example, confirming an order while recording order status and an inventory reservation record. If a mandatory step fails, changes within the same transaction must roll back to avoid partial state.

### Handling Concurrent Requests

Two users might simultaneously open an order in `DRAFT` status. The first user confirms successfully; the second user submits a request from the stale page. If the application does not guard against concurrent updates, the second request may overwrite or act upon outdated data.

With JPA, optimistic locking can be implemented using a `@Version` field:

```java
@Version
private long version;
```

When two transactions update the same version simultaneously, the transaction committing second receives a conflict error instead of silently overwriting. The application must map this error into an appropriate message, such as asking the user to reload the data. For business processes with high contention, stricter locking or synchronization strategies may be required.

## 6. Phase 5: Building the Response and Updating the View

After the use case finishes, the Controller builds a response based on the outcome. How the response is constructed depends on the UI style.

### Server-Side Rendering

For applications rendering HTML on the server, the Controller typically:

1. Selects the template to render.
2. Fetches required display data from the query service.
3. Converts data to a ViewModel if needed.
4. Adds the ViewModel to the framework's model.
5. Returns the View name or a redirect.

Example GET to display order details after confirmation:

```java
public record OrderDetailsData(
    String orderNumber,
    OrderStatus status
) {}

public record OrderDetailsView(
    String orderNumber,
    String statusLabel
) {}
```

`OrderQueryService` returns `OrderDetailsData`; a presenter converts the business status into a localized label to build `OrderDetailsView`. Supporting classes and imports are omitted to focus on the MVC sequence.

```java
@GetMapping("/{id}")
public String details(
        @PathVariable UUID id,
        Locale locale,
        Model model) {

    OrderDetailsData data = orderQueryService.getDetails(id);
    OrderDetailsView view = orderPresenter.present(data, locale);
    model.addAttribute("order", view);
    return "orders/details";
}
```

The template reads the data for presentation:

```html
<h1>Order Details</h1>
<p>Order Number: <span th:text="${order.orderNumber}">ORD-001</span></p>
<p>Status: <span th:text="${order.statusLabel}">Confirmed</span></p>
```

The template does not query the database or decide whether the order can be confirmed. It simply presents the state supplied by the application.

### Post/Redirect/Get Pattern

After a successful POST, the Controller usually redirects to a GET URL. This is the Post/Redirect/Get (PRG) pattern:

```mermaid
sequenceDiagram
    actor User as User
    participant Browser as Browser
    participant Controller
    participant Service as Application Service
    participant Model as Model / Repository
    participant View as View

    User->>Browser: Submit confirmation form
    Browser->>Controller: POST /orders/{id}/confirm
    Controller->>Service: confirm(command)
    Service->>Model: Check and update state
    Model-->>Service: Saved successfully
    Service-->>Controller: Complete after commit
    Controller-->>Browser: 302/303 Redirect /orders/{id}
    Browser->>Controller: GET /orders/{id}
    Controller->>Model: Query display data
    Model-->>Controller: Order details
    Controller->>View: ViewModel
    View-->>Browser: New HTML
    Browser-->>User: Display confirmed status
```

PRG ensures that refreshing the page does not resubmit the just-executed POST, reducing the risk of users accidentally repeating an action on refresh. Redirecting does not replace idempotency or business-level duplicate protections when needed.

### JavaScript UI or SPA

For client-side UIs, the Controller can return JSON instead of a template name:

```java
public record ConfirmOrderRequest(
    @Size(max = 300) String note
) {}

public record OrderDetailsResponse(
    String orderNumber,
    String status
) {
    public static OrderDetailsResponse from(OrderDetailsData data) {
        return new OrderDetailsResponse(
            data.orderNumber(), data.status().name()
        );
    }
}
```

```java
@RestController
@RequestMapping("/api/orders")
@RequiredArgsConstructor
public class OrderApiController {
    private final OrderApplicationService orderService;
    private final OrderQueryService orderQueryService;

    @PostMapping("/{id}/confirm")
    public OrderDetailsResponse confirm(
            @PathVariable UUID id,
            @AuthenticationPrincipal AppPrincipal principal,
            @Valid @RequestBody ConfirmOrderRequest request) {

        orderService.confirm(new ConfirmOrderCommand(
            id, principal.userId(), request.note()
        ));

        return OrderDetailsResponse.from(orderQueryService.getDetails(id));
    }
}
```

JavaScript receives the JSON and updates UI state—for example, changing the status label from "Draft" to "Confirmed" and hiding the confirm button. This is the client-side View update step. State transition rules are still enforced on the server; the frontend must never treat changing a label on screen as proof that data was persisted successfully.

## 7. Error Flow and UI Recovery

Not every interaction succeeds. The application must identify at which stage an error occurred and return appropriate details so the user can recover.

| Situation | Typical Detection Point | Typical Response |
|---|---|---|
| Missing field or invalid format | Binding / validation | `400 Bad Request` or re-render form |
| Unauthenticated | Security filter | `401 Unauthorized` or redirect to login page |
| Unauthorized for action | Security policy / application service | `403 Forbidden` |
| Order not found | Query service / repository | `404 Not Found` |
| Order already transitioned | Model / business logic | `409 Conflict` or conflict notice on form |
| Data updated by someone else | Optimistic locking / transaction | `409 Conflict` or prompt to reload |
| Unexpected infrastructure error | Infrastructure / exception handler | `500 Internal Server Error` |

For server-side forms, format errors can return the same View while preserving valid entered values for correction. Business errors can be shown as a form-level summary message. For APIs, use a stable error structure containing an error code, safe message, and field details where appropriate.

Example of business error mapping in Spring:

```java
@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(OrderNotFoundException.class)
    public ResponseEntity<ApiError> notFound(OrderNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(new ApiError("ORDER_NOT_FOUND", "Order not found"));
    }

    @ExceptionHandler(InvalidOrderStateException.class)
    public ResponseEntity<ApiError> invalidState(InvalidOrderStateException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("INVALID_ORDER_STATE", "Order cannot be confirmed in its current state"));
    }
}
```

Messages sent to users must not contain stack traces, SQL statements, tokens, or infrastructure details. Technical details must be logged on the server with appropriate correlation context for investigation.

## 8. Principles for Protecting Flow Correctness

A sound MVC flow requires more than calling layers in order; it must protect state under real-world conditions:

- **Validate on the server side:** all data coming from the browser can be tampered with. Do not trust hidden fields, disabled buttons, or JavaScript-computed values.
- **Authorize per resource:** verify the user has permissions on the specific order, not just that they are logged in.
- **Clear transaction boundaries:** group changes requiring consistency into the same transaction, or design appropriate coordination mechanisms when spanning multiple systems.
- **Handle re-submissions:** determine whether an action is repeatable or needs an idempotency key, business lock, or state check to prevent duplicate processing.
- **Concurrency:** use optimistic locking, pessimistic locking, or other strategies fitting data contention levels.
- **Do not update the View as succeeded before confirmation:** the UI can show a submitting state, but only show success when the server returns a success result.
- **Restrict response fields:** return only fields the user is permitted to view and needed by the UI.

For sending emails or calling external services after commit, never assume a database transaction can roll back side effects already executed in an external system. Use post-commit events, a transactional outbox, or controlled retry mechanisms depending on reliability requirements.

## 9. Testing the Complete Interaction Sequence

Tests should cover each phase and at least one integrated flow from request to response.

| Test Type | What to Verify | Example |
|---|---|---|
| Validation unit test | Invalid inputs rejected properly | Note exceeding limit does not reach use case |
| Domain unit test | State transition rules are accurate | Canceled order cannot be confirmed |
| Application service unit test | Orchestration and permissions work | Order is not saved when policy denies |
| Repository/transaction test | State is persisted consistently | Changes roll back when a mandatory save step fails |
| Controller test | Request routed properly and response matches | Successful POST redirects to detail URL |
| View test | Updated data and errors render properly | Detail page displays confirmed status |
| Integration test | Components collaborate properly | Submit POST, follow redirect, GET, and verify HTML/state |
| Concurrency test | Stale updates are detected | Two concurrent updates to the same version do not silently overwrite |

In Spring MVC, `MockMvc` can send requests and verify statuses, redirects, model attributes, or HTML content. Unit tests for domain objects do not require starting Spring; transaction and repository tests require an appropriate integration environment.

A useful integration scenario for order confirmation:

1. Create an order in `DRAFT` status with at least one line item.
2. Log in as a user authorized to confirm the order.
3. Send POST with a valid note and CSRF token if required by configuration.
4. Verify the redirect or success JSON response.
5. Read the order back from the repository and verify status is `CONFIRMED`.
6. Load the detail page and verify the View shows the new status while removing the confirm button.
7. Re-submit the action or test with an unauthorized user to verify rules and permissions remain enforced.

## 10. Common Mistakes in Handling Interaction Flows

| Mistake | Consequence | Proper Handling |
|---|---|---|
| Controller mutates entity and saves directly | Controller contains business rules and storage coupling | Delegate to application service / Model |
| View changes status before server confirms | UI can show false success | Show in-progress state; show success only after response |
| Validating only in the browser | Direct requests bypass validation | Re-validate on server and inside business logic |
| Using GET to mutate state | Link previews, crawlers, or refreshes can trigger actions | Use mutating HTTP methods like POST with proper CSRF protection |
| Binding requests directly to entities | Users can modify sensitive fields unexpectedly | Use DTOs/forms containing only permitted fields |
| Reporting success before transaction commit | UI reports success even when data rolled back | Respond with success only after use case commits |
| Ignoring concurrent requests | Stale updates overwrite newer data | Use appropriate optimistic/pessimistic locking |
| Returning full entity to View | Data leakage and tight coupling to ORM structure | Use ViewModels or response DTOs |

## 11. Checklist for Designing an MVC Flow

- Does the request have a route and HTTP method matching the operation's semantics?
- Is input mapped into an explicit DTO or command?
- Is data validated both at the interface boundary and inside business logic?
- Are identity and resource-level permissions verified on the server side?
- Does the Controller focus on receiving input, coordinating, and building responses?
- Does the Model protect state and invariants when mutating data?
- Are related modifications enclosed within an appropriate transaction boundary?
- Does the application handle repeated requests and concurrent updates?
- Does the View render success only after receiving a trustworthy result from the server?
- Are errors mapped to safe, helpful, and consistent messages?
- Are there tests spanning from request through business logic to persisted data and final View?

## Conclusion

An MVC interaction flows from user input to an HTTP request, through the Controller for validation and orchestration, into the Model to verify rules and mutate state, and back to the Controller to build a response for the View. Transactions must complete before reporting success; the View renders only server-confirmed state. Maintaining this sequence and clear responsibility boundaries makes the application easier to test, protects data better, and allows UI changes without distorting business logic.
