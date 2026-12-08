# Boundary Validation vs. Business Authorization Checks

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, **Presentation Layer** chapter. The module aims to organize software using layered architecture, where each layer has distinct responsibilities and collaborates through clear contracts. This lesson focuses on how the presentation layer validates data right at the ingestion boundary, while distinguishing input validation from identity authentication and business authorization checks.

Three concepts are often loosely grouped together as "validation/verification," yet they answer three different questions:

- **Input validation:** Does the submitted data match the accepted structure, types, formats, and limits?
- **Authentication:** Who is the calling person or system?
- **Authorization:** Is that identity permitted to perform this action on this specific resource under the current circumstances?

The presentation layer plays an important role in validating input and receiving authentication results from the security mechanism. However, permission to perform a business operation typically needs to be evaluated in the application or domain layer, where the use case, target resource, and relevant business state are known.

## 1. Why Validate Data Right at the Boundary?

The presentation layer is where the application meets external protocols such as HTTP. Incoming request data may be malformed, missing fields, out of bounds, or contain values the application does not accept. If invalid data travels deep into subsequent layers, errors surface later, become harder to trace, and force business layers to handle protocol-level cases.

Boundary validation helps:

- Respond early to errors detectable directly from the request.
- Establish a clear input contract for the API.
- Prevent mistyped or out-of-bounds data from entering the processing flow.
- Avoid duplicating HTTP syntax checks across controllers, application services, and domain logic.
- Reduce the risk of accepting fields the client is not authorized to control.

For example, an order creation endpoint may require a non-empty list of order lines, properly formatted product codes, and positive integer quantities. These structural and range conditions can be checked when Spring binds the JSON request to a DTO.

Even so, a request passing input validation does not mean the action is permitted. A request with a valid UUID order ID and a non-empty cancellation reason could still come from someone who does not own the order, or the order might already be shipped and no longer cancellable. Those decisions require information about identity, permissions, and business state.

## 2. Distinguishing the Three Types of Checks

| Check Type | Question to Answer | Example | Where Typically Handled |
|---|---|---|---|
| Input validation | Does the request satisfy the data contract? | `quantity` must be a positive integer | Presentation adapter; some use-case input rules |
| Authentication | Who is sending the request? | A valid token maps to user `U-17` | Security filter chain or system identity mechanism |
| Authorization | Is that user allowed to do this with this resource? | Does `U-17` have permission to cancel order `O-42`? | Security policy, application service, or domain policy |

### 2.1. Input Validation

This checks data against the contract published by the ingestion adapter. Typical conditions include:

- Required fields are present and non-empty.
- Data types can be converted, such as UUIDs, integers, or timestamps.
- String lengths and list sizes fall within limits.
- Values belong to the set supported by the API.
- Relationships among fields within the same request satisfy the defined structure.

For example, an API may accept `quantity = 3` while rejecting `quantity = 0`, `quantity = -2`, or the string `"three"` when an integer is expected. This is input data validation, not yet deciding whether the caller is permitted to order three items.

### 2.2. Authentication

Authentication establishes the request's principal. In a Spring Security application, identity is typically established in the security filter chain via sessions, bearer tokens, an OAuth2 resource server, or another appropriate mechanism.

After this step, the application knows which user ID the principal holds and which authorities or scopes have been granted. A controller can receive the authenticated principal via `@AuthenticationPrincipal`, or an application adapter can obtain caller info from a caller abstraction.

Do not treat a field such as `userId`, `role`, or `isAdmin` in a JSON request as proof of identity. Clients can alter those values themselves. Identity must come from the system's trusted authentication mechanism.

### 2.3. Business Authorization Checks

Authorization decides whether a principal can perform a specific action. This decision can depend on multiple facts:

- Permissions or scopes granted to the principal.
- Whether the user belongs to the tenant or organization owning the resource.
- Whether the user is the owner or an authorized delegate on the resource.
- Whether the resource's current state permits the action.
- Whether limits, time windows, approval workflows, or business relationships satisfy conditions.

Holding a valid token does not mean a user is allowed to read every order. Having the `orders:write` scope is also not enough to conclude a user can cancel any order. The system must check permissions on the specific resource and in the proper context.

## 3. Placing Responsibilities in the Right Layer

### 3.1. Presentation: Checking the Protocol Contract

The presentation adapter handles conditions tied to the request and protocol:

- Converting JSON, path variables, query parameters, and headers into data types.
- Checking required fields, formats, lengths, and input bounds.
- Validating nested structures or relationships between fields in the request.
- Rejecting structurally invalid requests before invoking the use case.
- Translating error outcomes into HTTP statuses and responses per the API contract.

For example, `orderId` in the URL must parse into a UUID. The request body must have a non-empty `reason` field within API length limits. These are appropriate responsibilities for the presentation layer.

Presentation can also enforce endpoint-level security rules—for instance, only principals with the `orders:write` scope may call order-writing endpoints. This is coarse-grained functional access control, usually configured with Spring Security.

### 3.2. Application: Authorization Inside Use Cases and Orchestration

The application service knows the action the caller wants to perform and can load the required resource to evaluate permissions. This is typically the right place to coordinate:

1. Receive the command together with a trusted caller identifier.
2. Load the order or required data.
3. Invoke an authorization policy on the resource.
4. Execute business behavior if permitted.
5. Persist changes within an appropriate transaction boundary.

For example, permission to cancel an order depends on the order's owner. The controller only knows the request contains an `orderId`; the application service loads the order to compare the owner with the caller. If this check lived only in a controller or relied only on a general role, another endpoint could accidentally skip the ownership check.

### 3.3. Domain: Protecting Business Invariants

The domain is responsible for protecting rules that keep business state valid. For instance, a shipped order cannot transition back to cancelled if the workflow disallows it. This rule must hold whether the action originates from a REST API, a background job, a message queue consumer, or another interface.

Not every authorization decision has to live in the domain. A rule such as "only users belonging to the owning tenant may view the resource" can be expressed as an application policy or a domain policy, depending on how central it is to the business model. What matters is that the decision does not depend on HTTP objects or Spring annotations.

The domain should receive the facts it needs as plain data types or explicit parameters. Do not pass `HttpServletRequest`, `SecurityContextHolder`, or Spring's `Authentication` into the domain model. Doing so couples business rules to frameworks and protocols.

### 3.4. Data Access: Protecting Data Access Scope

Repositories and persistence adapters can help isolate data by tenant or query predicates. For example, a query can return only orders belonging to the principal's tenant. This is a useful defense-in-depth layer, though it does not replace authorization decisions in the use case.

If data is filtered only in the UI or in list queries, another access path such as lookup by ID could still expose resources. Data-scoping conditions must be applied consistently across relevant read and write operations.

## 4. Example with Java and Spring Boot

Suppose the system has an endpoint to cancel an order. The request contains only the cancellation reason. The caller is authenticated via Spring Security and holds the `orders:write` scope. The application must additionally check whether the caller has permission to manage that order and whether the order is still in a cancellable state.

### 4.1. DTO Validating Data at the Boundary

Use a dedicated request DTO to restrict which fields the client may send:

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record CancelOrderRequest(
        @NotBlank
        @Size(max = 300)
        String reason
) {}
```

The DTO does not contain `ownerId`, `tenantId`, `status`, or `cancelledAt`. Those are system-managed fields; the client must not supply them to dictate permissions or order status.

The controller receives the DTO with `@Valid`:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final CancelOrderUseCase cancelOrder;

    OrderController(CancelOrderUseCase cancelOrder) {
        this.cancelOrder = cancelOrder;
    }

    @PostMapping("/{orderId}/cancel")
    ResponseEntity<Void> cancel(
            @PathVariable UUID orderId,
            @Valid @RequestBody CancelOrderRequest request,
            @AuthenticationPrincipal AppPrincipal principal) {

        var command = new CancelOrderCommand(
                orderId,
                principal.userId(),
                request.reason()
        );

        cancelOrder.handle(command);
        return ResponseEntity.noContent().build();
    }
}
```

In this example, `AppPrincipal` is a principal type defined by the application or mapped from the active identity mechanism. The endpoint must be configured to require authentication so the controller receives an authenticated principal. `@Valid` instructs Bean Validation to check the DTO before the controller method proceeds.

Coarse-grained endpoint authorization can be configured in Spring Security:

```java
http.authorizeHttpRequests(authorize -> authorize
        .requestMatchers(HttpMethod.POST, "/orders/*/cancel")
            .hasAuthority("SCOPE_orders:write")
        .anyRequest().authenticated()
);
```

This configuration only proves the principal has the required scope to call the order cancellation endpoint. It does not yet prove the principal owns the order or that the order is in a cancellable state.

### 4.2. Application Checking Resource Authorization

The use case loads the order and evaluates permissions against actual data:

```java
@Transactional
public void handle(CancelOrderCommand command) {
    Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

    orderAccessPolicy.assertCanManage(
            command.actorId(),
            order
    );

    order.cancel(command.reason(), clock.instant());
    orders.save(order);
}
```

The policy can check ownership or delegation relationships:

```java
public class OrderAccessPolicy {
    public void assertCanManage(UserId actorId, Order order) {
        if (!order.ownerId().equals(actorId)) {
            throw new OrderAccessDeniedException();
        }
    }
}
```

The domain model enforces valid state transitions:

```java
public void cancel(String reason, Instant now) {
    if (status != OrderStatus.PENDING
            && status != OrderStatus.CONFIRMED) {
        throw new OrderCannotBeCancelledException(status);
    }

    this.status = OrderStatus.CANCELLED;
    this.cancellationReason = reason;
    this.cancelledAt = now;
}
```

The example separates two decisions:

- `OrderAccessPolicy` determines whether the caller has permission to manage this order.
- `Order.cancel()` determines whether the order's state allows transitioning to cancelled.

A system may place both rules in a domain policy or organize them differently depending on its model. Regardless of the arrangement, authorization checks and invariants must run inside the use case flow, not rely solely on a valid request or a UI button.

### 4.3. Why Not Accept `actorId` from the Request Body?

If the API allowed the client to send:

```json
{
  "actorId": "U-17",
  "orderId": "O-42",
  "reason": "No longer needed"
}
```

then the client could change `actorId` to another user's ID. Comparing ownership against a client-supplied value would not protect the resource.

Instead, the adapter extracts the actor from the authenticated principal and passes that identifier into the command. The command is an internal use case contract; it does not need to hold security or HTTP objects. Other adapters such as message consumers or background jobs must also supply an appropriate system identity and pass through the required business rules.

## 5. Validating Data at Multiple Levels Without Duplicating Responsibility

A condition may appear at multiple levels, with each level protecting a different concern.

### 5.1. Syntax and Structure Checks in Presentation

The following checks are typically well suited to DTOs or adapters:

- Whether UUIDs, numbers, timestamps, and enums can be parsed.
- Whether required fields are present.
- Whether strings exceed API limits.
- Whether lists contain an element count within bounds.
- Whether interrelated fields satisfy the request structure.

For example, `@NotBlank`, `@Size`, `@Positive`, `@NotNull`, and `@Valid` can express many input constraints. For cross-field conditions such as `startDate` must precede `endDate`, a class-level constraint or custom validator can be used.

```java
public record CreateOrderLineRequest(
        @NotBlank String productId,
        @Positive int quantity
) {}

public record CreateOrderRequest(
        @NotEmpty
        List<@Valid CreateOrderLineRequest> lines
) {}
```

When using Bean Validation with Spring MVC, include the appropriate validation dependency in the application and annotate the request parameter with `@Valid`. JSON type checks and data conversion can still fail before Bean Validation runs; the application needs to handle both parsing errors and constraint errors.

### 5.2. Checks in Application

Application needs to protect the use case's contract, even when invoked from another adapter. For example:

- The order creation use case requires at least one order line.
- The caller must have permission to perform the action on the specific order.
- The product must exist and be orderable at processing time.
- Quotas or coordination conditions across multiple components must be satisfied.

A use case should not assume every call comes from a controller with `@Valid`. Background jobs, message consumers, tests, or internal adapters can invoke the same use case. Conditions that must hold for every entry path need to be protected in the appropriate inner layer.

### 5.3. Checking Invariants in Domain

Domain protects valid state through value objects, constructors, or business methods. For example, a `Quantity` cannot be constructed with a negative value; a `Money` requires an explicit currency; a shipped order cannot be cancelled if the model disallows that state transition.

Re-checking a condition in the domain is not necessarily pointless duplication. Presentation can reject early and return a friendly error; domain must still protect invariants if another call path bypasses the HTTP adapter. The two validation layers serve different purposes.

Do not put every rule into DTO annotations. Annotations suit data constraints; rules depending on current state, persisted data, permissions, or multiple objects typically belong in an application service or domain policy.

## 6. Normalization, Security, and Common Mistakes

### 6.1. Input Validation Does Not Replace Security Controls

Validation is not a general solution for SQL injection or cross-site scripting. For SQL queries, use parameter binding or safe query APIs instead of string concatenation from inputs. When rendering data, encode appropriately for the output context. For file uploads, restrict file size, inspect actual content types, and control storage locations.

Do not "sanitize" every string by arbitrarily stripping characters. That can corrupt legitimate data or cause the application to misinterpret input meaning. Define clearly which data needs normalization, where normalization occurs, and whether the contract permits that transformation.

For example, trimming leading and trailing whitespace on a display name can be done if specified by the contract. Do not arbitrarily alter passwords, identifiers, or user content without explicit rules.

### 6.2. Avoiding Mass Assignment

Do not bind request JSON directly into JPA entities or domain objects that contain internal fields. If a client can submit `role`, `ownerId`, `price`, `status`, or `approvedAt`, automatic binding may allow modifying data the client is not authorized to control.

Dedicated DTOs per operation publish the exact set of accepted fields. For partial updates, clearly distinguish an omitted field from a field sent as `null`; these two states can carry different meanings.

### 6.3. Do Not Check Only Roles at the Endpoint

A role or scope typically tells whether the caller can use a general feature. It does not by itself answer whether that user is allowed to act on every record.

For example, `orders:write` may allow calling the order update endpoint, yet the application still has to check which tenant the order belongs to, whether the user has rights in that tenant, and whether the order's state allows updating. This check should live in a use case or policy reusable across adapters.

### 6.4. Do Not Confuse Permissions with Business Conditions

The following two conditions are distinct:

- "The user is the order owner or an authorized delegate" is an access condition.
- "The order has not been shipped yet" is a business condition for cancellation.

A user authorized to manage the order still cannot perform the action when state disallows it. Conversely, an order in pending state does not mean just any user may cancel it.

Keeping these two types of decisions separate produces clearer error messages, makes testing easier, and avoids mixing permission logic into simple data checks.

### 6.5. Avoiding Information Leakage Through Errors

APIs typically use status codes as follows:

| Situation | Common Response |
|---|---|
| Malformed JSON, unconvertible data types, or DTO constraint violation | `400 Bad Request` |
| Not logged in or invalid authentication credentials | `401 Unauthorized` |
| Authenticated but lacking permission to perform the feature | `403 Forbidden` |
| Resource does not exist or is intentionally hidden from the caller | `404 Not Found` |
| Valid request conflicting with current state | `409 Conflict` |

Some APIs choose `422 Unprocessable Content` for syntactically valid data that fails processing rules. What matters is keeping the contract consistent and not using validation errors to mask every authorization or business error.

In cases where revealing a resource's existence poses a risk, the system may return `404` instead of `403` to unauthorized callers. This is a security decision that must be consistent across related endpoints. Do not return stack traces, queries, or internal data in error responses.

## 7. Testing Boundaries and Authorization Decisions

Different test types should focus on the behavior owned by each layer:

- **Web/MVC test:** Requests with invalid JSON, missing fields, overly long strings, or invalid quantities must be rejected before the use case runs.
- **Security integration test:** Unauthenticated requests receive the proper response; principals missing required scopes cannot invoke the endpoint.
- **Application test:** Users who do not own the resource or belong to another tenant cannot perform the action; the use case does not persist changes when permission is denied.
- **Domain test:** Invalid states cannot transition, regardless of which adapter calls the method.
- **Integration test:** Verify repositories and tenant-isolation mechanisms if access rules are partially enforced in data queries.

For example, an application test can verify that another user cannot cancel an order:

```java
@Test
void rejectsCancellationByAnotherUser() {
    UserId owner = new UserId("U-10");
    UserId anotherUser = new UserId("U-20");
    Order order = anOrderOwnedBy(owner);

    when(orders.findById(order.id())).thenReturn(Optional.of(order));

    assertThrows(
            OrderAccessDeniedException.class,
            () -> useCase.handle(new CancelOrderCommand(
                    order.id(),
                    anotherUser,
                    "No longer needed"
            ))
    );

    verify(orders, never()).save(any());
}
```

This test checks the authorization decision and verifies that saving does not occur after denial. A separate domain test can verify that a shipped order cannot be cancelled. An MVC test verifies that `@Valid` rejects requests with an empty reason. Each test protects a different contract.

Do not merely check that annotations exist in source code. Test actual behavior through requests or use case calls, since security configuration, validation dependencies, and exception handlers all affect the final result.

## 8. Processing a Request Safely

A typical processing flow can be organized as follows:

```mermaid
flowchart TD
    A[HTTP request] --> B[Security filter chain]
    B -->|Unauthenticated| X[401 Unauthorized]
    B -->|Authenticated| C[Controller and DTO binding]
    C -->|Malformed syntax or data| Y[400 Bad Request]
    C -->|Valid| D[Application use case]
    D --> E[Load resource and check permissions]
    E -->|Not permitted| Z[403 or 404]
    E -->|Permitted| F[Domain checks invariants]
    F -->|Invalid state| W[409 Conflict]
    F -->|Valid| G[Save changes]
    G --> H[HTTP response]
```

Exact ordering can vary by framework and security policy. For instance, the security filter may block a request before the controller reads the body; application may need to load a resource before deciding whether to return `403` or `404`. The diagram shows the main responsibilities and points where the flow can terminate.

When designing an endpoint, clarify:

1. Which data is the client allowed to submit, and which must come from the principal or system?
2. Which conditions belong to the HTTP contract and can be checked before calling the use case?
3. Which scope or authority does the feature require?
4. Which facts does resource authorization depend on, and which layer has enough information to evaluate it?
5. Which invariants must always hold whether the use case is invoked from REST, messaging, or background jobs?
6. What response does each error type map to without exposing sensitive data?

## 9. Key Takeaways

- Input validation, authentication, and authorization are three distinct decisions.
- Presentation validates the protocol contract and may apply coarse-grained endpoint permissions.
- Identity must come from a trusted authentication mechanism; never trust client-supplied `userId`, `role`, or `tenantId`.
- Application or an appropriate policy checks resource-level permissions and orchestrates actions.
- Domain protects invariants and valid state transitions independently of HTTP and Spring Security.
- Dedicated DTOs restrict fields a client can submit; avoid binding requests directly to entities or internal models.
- Early checks at the boundary improve feedback, but rules that must hold for all entry paths must be enforced in inner layers.
- Test validation, authentication, authorization, and business invariants separately so you know exactly which boundary is being protected.
