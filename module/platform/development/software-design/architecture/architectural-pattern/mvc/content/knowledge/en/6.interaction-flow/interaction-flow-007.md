# Responding When Business Logic Rejects an Operation

## 1. What Is a Business Rejection?

In an MVC application, a request may be syntactically valid, authenticated, and routed to the right Controller, yet the operation still cannot proceed under business rules. This situation is a **business rejection** (business rule rejection).

For example, a user sends `POST /orders/42/cancel` to cancel an order. The request is valid HTTP, the user is logged in and authorized to access the order, but the order has already shipped and therefore cannot be canceled. The system must reject the operation, keep order state consistent, and return a clear response so the user understands what happened.

A business rejection is a predictable outcome during processing. It differs from technical failures such as lost database connections, timeouts, or programming bugs. This distinction affects HTTP status codes, UI messages, logging, and how the user can proceed.

In MVC, responsibilities are typically divided as follows:

- **Model / Domain Model** checks rules and decides whether the operation is valid given the current state.
- **Application Service** orchestrates the use case, access permissions, transactions, and translates business outcomes for the adapter.
- **Controller** converts the outcome into a response tailored to HTTP and the client type.
- **View** presents the rejection reason in clear language and indicates next steps if any.

## 2. Distinguishing Business Rejections from Other Errors

Not every failed response represents the same kind of error. Identify which layer raised the error and what it means to the caller.

| Situation Type | Example | Primary Handler | Meaning |
|---|---|---|---|
| Request syntax error | Missing required parameter, non-numeric ID, malformed JSON | HTTP binding / Controller | Request cannot be understood properly |
| Input validation error | Empty name, negative quantity, reason exceeds character limit | Request DTO / validation layer | Input data fails the contract |
| Business rejection | Order already shipped so cannot cancel; insufficient balance to withdraw | Domain Model / Application Service | Request is understood, but action is invalid per state or policy |
| Access denial (authorization) | User is not allowed to edit someone else's order | Authorization / Application Service / Security layer | Caller lacks permission for the resource or action |
| Concurrency conflict | Data was updated by another user before saving | Persistence / Application Service | State changed, making the operation no longer applicable |
| Technical failure | Database connection lost, external service timeout | Infrastructure / error handling | System cannot finish processing due to a fault |

Proper classification prevents two common problems: returning 500 errors for normal business scenarios, or masking technical faults behind generic rejection messages.

## 3. Flow When the Model Rejects an Operation

A typical flow for an order cancellation request:

```mermaid
sequenceDiagram
    actor User as User
    participant View
    participant Controller
    participant App as Application Service
    participant Model as Order Model
    participant DB as Repository
    User->>View: Click Cancel Order
    View->>Controller: POST /orders/42/cancel
    Controller->>Controller: Bind and validate request
    Controller->>App: cancel(orderId, actor, reason)
    App->>DB: Load order
    DB-->>App: Order
    App->>Model: cancel(reason)
    Model->>Model: Check state
    Model-->>App: Reject: ORDER_ALREADY_SHIPPED
    App-->>Controller: Rejected business outcome
    Controller-->>View: Redirect / error response
    View-->>User: Display reason and next steps
```

Key guarantees:

1. Requests undergo syntax and input constraint checks before invoking the use case.
2. Business rules are verified in the authoritative Model or domain policy.
3. On rejection, state is never partially updated.
4. The Application Service returns a result with stable semantics, avoiding forcing the Controller to parse free-form message strings.
5. The Controller maps the result to an appropriate HTTP response or View.
6. The View renders a safe message without disclosing internal details.

## 4. Representing Rejection Outcomes in the Business Layer

There are two common approaches to representing a rule rejection:

- **Typed result:** suits cases where rejection is an expected branch, such as an already shipped order or a reached quota.
- **Domain exception:** suits cases where an operation violates a contract or state such that the caller cannot continue normally, and the system translates exceptions centrally into responses.

Avoid using arbitrary free-text strings as error codes. Controllers and Views need stable codes to map onto HTTP statuses, localized messages, and follow-up handling.

### 4.1. Example Using a Typed Result

```java
public enum CancelRejection {
    ALREADY_SHIPPED,
    ALREADY_CANCELLED
}

public record CancelDecision(
        boolean accepted,
        CancelRejection rejection) {

    public static CancelDecision allow() {
        return new CancelDecision(true, null);
    }

    public static CancelDecision reject(CancelRejection reason) {
        return new CancelDecision(false, reason);
    }
}
```

The Domain Model checks rules and mutates state only when accepted:

```java
public class Order {
    private OrderStatus status;
    private String cancellationReason;

    public CancelDecision cancel(String reason) {
        if (status == OrderStatus.SHIPPED
                || status == OrderStatus.DELIVERED) {
            return CancelDecision.reject(CancelRejection.ALREADY_SHIPPED);
        }

        if (status == OrderStatus.CANCELLED) {
            return CancelDecision.reject(CancelRejection.ALREADY_CANCELLED);
        }

        this.status = OrderStatus.CANCELLED;
        this.cancellationReason = reason;
        return CancelDecision.allow();
    }
}
```

The Model knows nothing about HTTP statuses or UI copy. It returns only a domain decision. The Application Service persists changes when accepted:

```java
public record CancelOrderOutcome(
        boolean accepted,
        String code) {
    public static CancelOrderOutcome success() {
        return new CancelOrderOutcome(true, null);
    }

    public static CancelOrderOutcome rejected(String code) {
        return new CancelOrderOutcome(false, code);
    }
}

@Service
public class OrderApplicationService {
    private final OrderRepository repository;

    public OrderApplicationService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public CancelOrderOutcome cancel(long orderId, String reason) {
        Order order = repository.findByIdForUpdate(orderId)
                .orElseThrow(() -> new OrderNotFoundException(orderId));

        CancelDecision decision = order.cancel(reason);
        if (!decision.accepted()) {
            return CancelOrderOutcome.rejected(decision.rejection().name());
        }

        repository.save(order);
        return CancelOrderOutcome.success();
    }
}
```

The method name `findByIdForUpdate` here illustrates one way of locking data during processing; the application can also use optimistic locking with a version field. Choose a mechanism suited to the database and concurrency level. Reading state and updating without guarding against concurrent requests can let two operations pass an outdated check simultaneously.

### 4.2. When to Use Exceptions

Some systems throw exceptions such as `OrderCannotBeCancelledException` when the Model detects a rule violation. If choosing this approach, use specific domain exception types and translate them into responses at a centralized boundary like `@ControllerAdvice`.

Avoid generic exceptions like `RuntimeException("Invalid")` across all branches. Typed error codes help distinguish causes, clarify tests, and avoid coupling to prose wording.

For expected rejections in routine workflows, result objects often make control flow easier to read. For infrastructure failures or unexpected faults, exceptions remain the right mechanism. Regardless of choice, rules must be enforced on the business side and state must never be left half-written.

## 5. Controller Mapping Outcomes to HTML Responses

In server-rendered HTML applications, Controllers commonly use Post/Redirect/Get (PRG) after a POST request. If business logic rejects the operation, the Controller can store an error code or safe message in a flash attribute and redirect back to the detail page.

```java
@PostMapping("/{id}/cancel")
public String cancel(
        @PathVariable long id,
        @Valid @ModelAttribute("form") CancelOrderForm form,
        BindingResult errors,
        RedirectAttributes redirectAttributes) {

    if (errors.hasErrors()) {
        return "orders/detail";
    }

    CancelOrderOutcome outcome = orderService.cancel(id, form.reason());
    if (!outcome.accepted()) {
        redirectAttributes.addFlashAttribute(
                "errorCode", outcome.code());
        return "redirect:/orders/" + id;
    }

    redirectAttributes.addFlashAttribute(
            "successCode", "ORDER_CANCELLED");
    return "redirect:/orders/" + id;
}
```

The detail page can map `errorCode` to an appropriate message:

| Business Code | User Message |
|---|---|
| `ALREADY_SHIPPED` | Order has already been handed over to the carrier and cannot be canceled here. Please contact support if changes are needed. |
| `ALREADY_CANCELLED` | Order has already been canceled previously. |
| `ORDER_NOT_FOUND` | Order not found or you do not have access to this order. |

Flash attributes survive across the next redirect and fit one-time notifications well. Never pass sensitive content or full business payloads in URL query strings.

If the rejection needs to appear bound to a specific form field, the Controller can re-render the View directly with `BindingResult` and entered inputs. For action-wide rejections, show a global error banner at the top of the form or notification region. Decide based on UX and how the app manages form state.

## 6. Controller Mapping Outcomes to REST APIs

REST APIs typically return an HTTP status code and a structured body. For business errors, **Problem Details** per RFC 9457 (`application/problem+json`) or an equivalent standardized API error contract can be used.

Example in Spring:

```java
@PostMapping("/{id}/cancel")
public ResponseEntity<ProblemDetail> cancel(
        @PathVariable long id,
        @Valid @RequestBody CancelOrderRequest request) {

    CancelOrderOutcome outcome = orderService.cancel(id, request.reason());
    if (!outcome.accepted()) {
        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.CONFLICT,
                "Order cannot be canceled in its current state.");
        problem.setTitle("Cannot cancel order");
        problem.setType(URI.create("https://api.example.test/problems/order-cannot-cancel"));
        problem.setProperty("code", outcome.code());
        return ResponseEntity.status(HttpStatus.CONFLICT).body(problem);
    }

    return ResponseEntity.noContent().build();
}
```

In real products, `type` should point to stable error documentation controlled by the organization or an appropriate URI identifier. Do not use the example domain above as a live address.

A Problem Details response can contain standard fields:

```json
{
  "type": "https://api.example.test/problems/order-cannot-cancel",
  "title": "Cannot cancel order",
  "status": 409,
  "detail": "Order cannot be canceled in its current state.",
  "instance": "/api/orders/42/cancel",
  "code": "ALREADY_SHIPPED"
}
```

Clients should inspect `status` and the stable `code` property to decide behavior; `title` and `detail` are intended for humans. Never require clients to parse prose messages to infer error codes.

## 7. Choosing an Appropriate HTTP Status

The status code must reflect the nature of the issue. Common choices:

| HTTP Status | When Used | Example |
|---|---|---|
| `400 Bad Request` | Malformed request syntax, missing required fields, or binding failure | Invalid JSON, malformed ID |
| `401 Unauthorized` | Request requires authentication without valid credentials | Expired login session |
| `403 Forbidden` | Caller is authenticated but lacks permission to act | Not allowed to cancel order |
| `404 Not Found` | Resource does not exist or security policy conceals existence | Order missing or hidden |
| `409 Conflict` | Operation conflicts with current resource state | Order already shipped, stale data version |
| `422 Unprocessable Content` | Request syntax is valid but content violates semantic API contract | Field value unacceptable per API rules |
| `500 Internal Server Error` | Unexpected server-side fault | Null pointer, bug, abnormal system state |
| `503 Service Unavailable` | Service temporarily unavailable | Critical dependency under maintenance or overloaded |

No single status code is mandatory for all business rejections. `409` typically fits when resource state prevents the action. `422` can fit semantic payload errors per API contract. Maintain consistent conventions across endpoints and document them in API specs.

If a user lacks permission, never use `409` merely because business rules disallow them from acting. Distinguish access authorization from state conditions. In some systems, returning `404` instead of `403` is a security choice to avoid disclosing whether a resource exists.

## 8. Designing Rejection Messages for the View

Good messages answer three questions: did the operation succeed, why was it rejected, and what can the user do next?

A message should:

- Use clear language, avoiding internal terms like exception names or database table names.
- State the exact rejection condition the user needs to know.
- Suggest a next step if available, such as retrying after updating data or contacting support.
- Never blame the user or disclose another person's information.
- Be localizable to the user's language and region.
- Distinguish operation-wide error banners from field-specific form errors.

Examples:

| Less Helpful Message | Better Message |
|---|---|
| Operation failed. | Order has already been shipped to the carrier and cannot be canceled online. |
| Invalid state: SHIPPED | Order has already been handed to the carrier. Please contact support for assistance. |
| Error 409 | Order changed while you were working on it. Please reload the page to view the latest state. |

UI messages can be mapped from stable error codes via a message bundle or presentation layer. Never store translated prose inside the Domain Model, as the Model must stay independent of language and UI.

## 9. Keeping State Consistent on Rejection

A business rejection must guarantee no half-finished state remains. For instance, when canceling an order, the system must not mark the order `CANCELLED` and then fail while releasing inventory without a recovery strategy.

Principles to consider:

- Check inspectable preconditions before mutating state.
- Enclose data operations requiring atomicity inside the same transaction when sharing one storage boundary.
- Use optimistic locking or pessimistic locking if concurrent requests can mutate the same resource.
- If an operation involves external systems, use an appropriate consistency mechanism such as outbox, saga, or async workflows; never assume a database rollback undoes external side effects.
- Emit success notices only after changes are accepted and persisted per use case semantics.
- For repeatable requests, define idempotent behavior or use idempotency keys for critical actions.

For example, if an order was already canceled by an earlier request, a product might return idempotent success since the desired end state is already achieved; or return `409` to indicate current state prohibits re-execution. The choice depends on the business contract, yet must remain consistent and documented.

## 10. Security in Rejection Responses

Error messages are outbound data and must be controlled:

- Never return stack traces, SQL queries, internal class names, server paths, or configuration details.
- Never leak other users' data inside `detail`.
- Consider returning the same message for "not found" and "unauthorized" when protecting resource existence.
- Never inject untrusted request content into HTML without escaping.
- Never record rejection reasons containing sensitive data in broad logs or URLs.
- Keep error codes stable while avoiding encoding secrets into the codes themselves.

On the server side, logs can record use case code, error code, correlation ID, actor ID per data policy, and necessary resource identifiers. Logs must have access controls and avoid storing excessive personal data.

## 11. Testing Business Rejection Flows

Tests should verify the business decision, persisted state, and outbound response.

| Scope | Case | What to Verify |
|---|---|---|
| Domain Model | Cancel pending order | Accepted and transitions state accurately |
| Domain Model | Cancel shipped order | Rejected with proper reason code; state unchanged |
| Application Service | Business rejection | No partial changes saved or success events emitted |
| Application Service | Unauthorized user | Use case blocked per policy; data unchanged |
| HTML Controller | Rejection outcome | Redirects or renders proper View with matching message |
| API Controller | Rejection outcome | Status code and Problem Details match contract |
| Concurrent requests | Two requests update same resource | One request does not overwrite newer state with stale data |
| Security | Error involving sensitive data | Response leaks no internal details |

In addition to normal cases, test repository failures, external service timeouts, and transaction rollbacks. These are technical or orchestration failures and must not be mistakenly returned as ordinary business rejections.

## 12. Common Design Mistakes

1. **Returning 500 for every rejection:** misleads clients and monitoring into treating normal business rules as server outages.
2. **Returning only "Operation failed":** leaves users unaware of the reason or next step.
3. **Letting the View enforce business rules:** hidden or disabled buttons do not protect endpoints.
4. **Putting translated messages inside the Model:** couples the Domain Model to languages and UI.
5. **Using free-form strings as error codes:** forces clients to parse text and breaks easily on copy edits.
6. **Writing partial state before rejecting:** creates inconsistent data requiring manual cleanup.
7. **Using the same status for every cause:** blurs validation, authorization, state conflicts, and technical faults.
8. **Disclosing internal details:** error responses contain stack traces, SQL, or another user's data.

## 13. Process for Designing Rejection Responses

When building a use case that may be rejected, define the outcome branches upfront:

1. List business conditions that can cause the operation to be rejected.
2. Assign a stable error code to each cause meaningful to clients.
3. Identify the authoritative component checking each condition: request validation, authorization, or Domain Model.
4. Ensure state remains unchanged on rejection and transactions are handled cleanly.
5. Define how each outcome maps to HTTP status and response body or View.
6. Write clear, safe, localizable messages guiding next steps.
7. Test rejection outcomes, post-processing state, and external responses.

## 14. Conclusion

When business logic rejects an operation, the application should treat it as a meaningful domain outcome rather than a generic technical error. The Model or domain policy decides the rule, the Application Service orchestrates the use case and preserves consistency, the Controller maps the outcome to the HTTP contract, and the View presents the reason and next steps.

Clearly distinguishing validation, authorization, business rejection, concurrency conflict, and technical failure leads to accurate status codes, helpful messages, and maintainable tests. Stable error codes, safe responses, and consistent state form the foundation for reliable failure handling in MVC interaction flows.
