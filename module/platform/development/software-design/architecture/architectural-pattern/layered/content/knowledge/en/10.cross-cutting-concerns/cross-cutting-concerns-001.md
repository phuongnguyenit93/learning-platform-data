# Separating Authentication, Access Control, and Business Decisions

This lesson belongs to the **Cross-Cutting Concerns** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, within the **learning how to organize software using layered architecture** curriculum. An application needs to know who is sending a request, which resources that caller is allowed to access, and whether the requested action is valid according to business rules. These three questions often appear in the same request, yet they represent three distinct responsibilities: **authentication**, **authorization / access control**, and **business decision**.

If you mix them into a controller or a single `SecurityService` class, the system easily duplicates logic, misses checks on another channel, or uses access control as a substitute for business rules. In a layered architecture, authentication is typically performed at the request-receiving boundary; authorization applies across boundaries and must be checked at the execution point of the use case/resource; and business invariants and decisions must be protected in application/domain according to their nature.

After this lesson, you will be able to distinguish the three types of decisions, place them in the right locations in a Java/Spring application, design permission checks on specific resources, and independently test user identification, access permissions, and business validity.

## 1. Three Different Questions in a Single Request

Suppose a user sends a request to cancel order `ORD-204`:

1. **Authentication:** Does the request prove the caller's identity? The system identifies which account the request belongs to, based on a session, token, or another trusted mechanism.
2. **Access control (Authorization):** Is that authenticated identity allowed to perform the cancel action on this order? For example, does the caller have the appropriate role, belong to the right tenant, or have assignment to manage the order?
3. **Business decision:** Even if the caller has access permission, is the order currently eligible for cancellation? For example, has the order not been shipped or completed yet, and does the cancellation policy still allow it?

A user may be logged in yet lack permission to access the order. A user with access permission may also request an action that is invalid under the business state. Conversely, an operation may be valid in business terms, yet the caller is not permitted to perform it. Each question must be answered using the appropriate data and rules.

| Concept | Question | Typical Inputs | Outcome |
|---|---|---|---|
| Authentication | Who is the caller? | Credentials, session, token, certificate, or identity from a trusted system | Authenticated principal/identity or authentication error |
| Authorization | Is that caller allowed to access this resource/action? | Identity, role, permission, tenant, relationship to the resource, context | Allow or deny access |
| Business decision | Is the action valid under business rules and state? | Aggregate, state, business policy, timestamp, and use-case data | Accept, reject on business grounds, or corresponding outcome |

## 2. Authentication: Identifying the Caller

### What does authentication do?

Authentication verifies the evidence provided by a subject to determine that subject's identity. In a web application, the evidence can be login credentials, a session cookie, an access token, or a federated identity mechanism. For service-to-service systems, it can be client credentials, a certificate, or a workload identity.

After authentication succeeds, the security framework typically creates a principal or security context so downstream components know the verified identity. In Spring Security, `Authentication` usually contains the principal, authorities, and authentication state. The application can pass a stable identifier such as `userId` or `subject` into the application layer.

Authentication does not mean the user is allowed to perform every operation. A valid token only proves identity/claims under the configured mechanism; it does not by itself prove the user owns a specific order or that the order is eligible to be cancelled.

### Authentication typically lives at the communication boundary

With HTTP and Spring Security, a request passes through the security filter chain before reaching the controller. Filters can extract credentials, verify signatures or sessions, check expiration, and populate the security context. If credentials are invalid or missing when an endpoint requires authentication, the request is rejected at this boundary.

```mermaid
flowchart TD
    Client[Client sends request + credential]
    Filters["Security filter chain\nRead and verify credential"]
    Context["SecurityContext\nAuthenticated principal"]
    Controller["Controller / inbound adapter"]
    UseCase[Application use case]
    Client --> Filters
    Filters -->|Valid| Context
    Context --> Controller --> UseCase
    Filters -->|Missing or invalid| Reject[401 / challenge]
```

An example Spring Security configuration for a stateless API might look like the following. The actual configuration must match the credential type and deployment policy of the application:

```java
@Configuration
@EnableWebSecurity
public class SecurityConfiguration {
    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/health").permitAll()
                        .requestMatchers("/api/**").authenticated()
                        .anyRequest().denyAll())
                .oauth2ResourceServer(oauth -> oauth.jwt())
                .build();
    }
}
```

This configuration snippet illustrates requiring authentication for the API and using a JWT resource server. It does not yet fully define token issuance, audience/issuer checks, CORS, CSRF, or per-endpoint policies; those parts depend on the application type and environment. For an application using sessions/cookies, CSRF and session configuration will differ.

### Identity must come from a trusted source

Do not treat `userId`, `role`, or `tenantId` sent by the client in JSON or query parameters as a verified identity. The client can alter those values. Obtain the subject from the security context or a trusted identity provider, then pass the verified identifier into the use-case command.

Example of a controller obtaining the principal from Spring Security:

```java
@PostMapping("/api/orders/{id}/cancel")
public ResponseEntity<?> cancel(
        @PathVariable UUID id,
        @AuthenticationPrincipal Jwt jwt,
        @RequestBody CancelOrderRequest request) {
    var actorId = UUID.fromString(jwt.getSubject());
    var result = cancelOrder.execute(
            new CancelOrderCommand(actorId, id, request.reason()));
    return toHttpResponse(result);
}
```

In this example, `actorId` is taken from the subject of a JWT already verified by the resource server. The application still needs to validate the claim format, issuer/audience, and the rules for mapping the subject to an internal user according to security configuration. Do not pass the entire JWT into a domain object if the domain only needs the actor identifier.

## 3. Access Control: Deciding Who Can Do What on Which Resource

### Authorization differs from authentication

Once the caller's identity is known, the application needs to decide what that caller can do. An authorization model typically considers:

- **Subject:** the user, service account, or group requesting the action.
- **Action:** the operation such as read, create, update, cancel, approve, or export data.
- **Resource:** the specific resource such as an order, account, record, or tenant.
- **Context:** additional attributes such as current tenant, time, assignment status, network address, or risk level.

For example, the `ORDER_MANAGER` role may be allowed to view orders within its own tenant; a staff member may only view assigned orders; a buyer may only view their own orders. Checking a coarse role at the endpoint alone is insufficient when permission depends on a specific resource.

### RBAC and attribute/relationship-based access control

**RBAC (Role-Based Access Control)** assigns permissions through roles. For example, `ADMIN`, `ORDER_MANAGER`, or `CUSTOMER_SUPPORT` are bound to a set of permissions. RBAC fits permissions that are relatively stable by job function.

When permission depends on attributes of the user, the resource, or the relationship between them, additional checks based on attributes (ABAC) or relationships (ReBAC) are needed. For example:

- The user has role `ORDER_MANAGER` and a `tenantId` matching the order's tenant.
- The staff member is assigned to handle that specific case.
- The buyer is the owner of the order being viewed.

These models can be combined. Roles determine the kinds of operations a group may perform; relationship or attribute checks restrict operations on specific resources.

### Checking permissions at multiple levels

A system may check permissions at several boundaries:

1. **Endpoint/request-level:** Does the endpoint require the user to be logged in or hold a general authority? For instance, only authenticated principals may call `/api/orders/**`.
2. **Use-case/method-level:** Does the principal have permission to invoke this use case? For instance, only staff with `ORDER_CANCEL` may request an order cancellation.
3. **Resource-level/object-level:** Does the principal have permission on the specific order indicated? For instance, the order belongs to the principal's tenant or the caller is the order owner.
4. **Data-level:** Queries or updates must scope data by tenant/ownership, and the database can also support constraints or row-level security if the architecture requires it.

Checking at a filter or controller helps reject early, but it should not be the only layer of protection. A use case can be invoked from HTTP, CLI, a message consumer, or an internal job; application/resource-level permissions must be protected at the point through which all channels pass. Conversely, there is no need to repeat every role check in every layer if a shared policy already protects the right boundary.

### Example of checking permissions with Spring Security

Spring Security supports method security. The following example expresses a general permission on a use case:

```java
@Service
public class CancelOrderUseCase {
    @PreAuthorize("hasAuthority('ORDER_CANCEL')")
    public CancelOrderResult execute(CancelOrderCommand command) {
        // Load the order, check resource-level permission, and execute the use case.
        return doCancel(command);
    }
}
```

For method security to work, the application must enable the corresponding configuration, such as `@EnableMethodSecurity`, and calls must go through a Spring proxy according to how the framework operates. Calling a protected method from another method within the same object (self-invocation) can bypass the proxy; do not rely on annotations without verifying the actual call path.

Resource-level permission checks can be delegated to a policy component:

```java
public interface OrderAccessPolicy {
    boolean canCancel(Actor actor, Order order);
}

@Component
public class DefaultOrderAccessPolicy implements OrderAccessPolicy {
    @Override
    public boolean canCancel(Actor actor, Order order) {
        return actor.hasAuthority("ORDER_CANCEL")
                && actor.tenantId().equals(order.tenantId());
    }
}
```

The use case can invoke the policy after loading the resource:

```java
@Service
public class CancelOrderService {
    private final OrderRepository orders;
    private final OrderAccessPolicy access;

    public CancelOrderService(OrderRepository orders,
                              OrderAccessPolicy access) {
        this.orders = orders;
        this.access = access;
    }

    public CancelOrderResult execute(CancelOrderCommand command) {
        var order = orders.findById(command.orderId());
        if (order.isEmpty()) {
            return new CancelOrderResult.NotFound();
        }

        if (!access.canCancel(command.actor(), order.get())) {
            return new CancelOrderResult.AccessDenied();
        }

        // Business decision is checked separately on the aggregate.
        var decision = order.get().cancel(command.reason());
        if (decision instanceof Order.CancelDecision.Rejected rejected) {
            return new CancelOrderResult.BusinessRejected(rejected.reason());
        }

        orders.save(order.get());
        return new CancelOrderResult.Cancelled(order.get().id());
    }
}
```

This is an illustrative example; `Actor` must be built from authenticated identity/claims and mapped according to application policy. `OrderAccessPolicy` decides access permission on the resource; the `order.cancel(...)` method decides whether the action is valid in business terms. Separating the two steps allows the same use case to enforce permissions consistently whether invoked from HTTP or another channel.

## 4. Business Decisions: Is the Action Valid Under State and Policy?

### Access permission does not replace business rules

Authorization answers "is this person permitted to request the action?". A business decision answers "is the action allowed under the state and policies of the business domain?". The two answers can differ.

For example, a user has the `ORDER_CANCEL` authority and the right tenant, yet the order has already been delivered. They have permission to request order cancellation in general, but business rules do not allow cancelling a delivered order. Conversely, an order is in `PENDING` state and can be cancelled, yet the caller does not belong to the order's tenant; the system must still deny access.

### Keeping invariants inside the domain

Rules that must always hold for domain state should be protected by the domain model or an appropriate business component. For example:

```java
public final class Order {
    private OrderStatus status;

    public CancelDecision cancel(String reason) {
        if (status == OrderStatus.SHIPPED
                || status == OrderStatus.DELIVERED) {
            return new CancelDecision.Rejected(
                    CancelRejectionReason.ALREADY_SHIPPED);
        }

        if (reason == null || reason.isBlank()) {
            return new CancelDecision.Rejected(
                    CancelRejectionReason.REASON_REQUIRED);
        }

        status = OrderStatus.CANCELLED;
        return new CancelDecision.Accepted();
    }
}
```

This code illustrates the order cancellation rules inside the aggregate. The domain does not need to know which user sent the request, which role they hold, what the JWT looks like, or which HTTP status will be returned. The domain protects valid state regardless of whether the caller is a controller, a batch job, or a message handler.

Not every decision belongs inside an entity. Rules that coordinate multiple aggregates, external data, or organization-specific policies can belong in an application service or a domain policy/service. The criterion is the nature of the decision: if it is access control, place it in an authorization policy; if it is a rule about how the business operates, place it in domain/application according to its data scope and lifecycle.

### Some decisions look like authorization but are business rules

- "Staff with role `APPROVER` can open the approval screen" is an access permission.
- "A request must be approved by two different people" is a workflow business rule.
- "The requester cannot approve their own request" can be a business control rule (separation of duties); it involves identity, yet it protects process integrity.
- "An order can only be cancelled before handover to shipping" is a business state rule.
- "Users may only view records belonging to their own tenant" is data access control.

A rule may require both identity and domain state. Identify its purpose and where all execution paths can enforce it; do not classify solely based on whether the condition mentions a user or role.

## 5. Processing Flow Combining the Three Responsibilities

An order cancellation request can go through the following steps:

```mermaid
sequenceDiagram
    participant Client
    participant Filter as Security filters
    participant C as OrderController
    participant A as CancelOrderService
    participant P as OrderAccessPolicy
    participant R as OrderRepository
    participant D as Order domain
    Client->>Filter: Request + credential
    Filter->>Filter: Authenticate credential
    alt Invalid credential
        Filter-->>Client: 401 / challenge
    else Valid principal
        Filter->>C: Request + principal
        C->>A: Command(actorId, orderId, reason)
        A->>R: findById(orderId)
        R-->>A: Order
        A->>P: canCancel(actor, order)
        alt Access denied
            P-->>A: deny
            A-->>C: AccessDenied
            C-->>Client: 403 or response not leaking resource existence
        else Access allowed
            P-->>A: allow
            A->>D: cancel(reason)
            alt Rejected by business rule
                D-->>A: BusinessRejected
            else Valid
                D-->>A: Accepted
                A->>R: save(order)
                R-->>A: saved
            end
            A-->>C: Use-case result
            C-->>Client: HTTP response
        end
    end
```

The flow above shows the three responsibilities executed at different points. The filter verifies credentials and creates the principal. Application/use case coordinates resource access and invokes the authorization policy. Domain checks state and cancellation rules. Controller only translates the use-case result into an appropriate response.

The order of resource checks must be designed carefully. A system can look up the order and then check permissions, but it must avoid leaking the existence of a resource in the response to an unauthorized caller. Some APIs return the same `404` response for "not found" and "not permitted to view" to reduce ID enumeration; this is a security and API contract decision. Queries can also scope by tenant directly in the database to reduce data-leak risks.

## 6. Common Mistakes When Placing Responsibilities in the Wrong Layer

### Checking permissions only in the UI

Hiding the "Cancel order" button or disabling a form improves user experience, but a client can call the API directly or use an outdated UI. Permissions must be enforced server-side at a trusted execution point. The UI only reflects the permissions provided to it.

### Confusing login with being authorized

An endpoint that only requires `.authenticated()` knows who the caller is, but has not determined whether that caller has permission to read a specific order. You must check authority, tenant, ownership, or relationship to the resource according to policy.

### Putting every rule into Spring Security annotations

`@PreAuthorize` is useful for method-level permissions or simple policies. If you cram order state conditions, credit limits, approval rules, or state transition conditions into security expressions, business logic becomes coupled to the framework and hard to reuse from batch/message handlers. Let security annotations guard invocation permission; let domain/application guard business rules.

### Mechanically putting authorization into domain entities

Domain objects should not depend on `SecurityContextHolder`, JWTs, or Spring Security. Passing an actor/value object or calling a policy from application keeps the domain framework-independent. Some business rules may depend on participant roles, but the needed information should be passed as an explicit model rather than reading a global security context from inside an entity.

### Using overly broad roles

An `ADMIN` role can be convenient, yet it easily becomes a bypass for all controls. Define permissions by required action and scope; grant least privilege; separate technical administration privileges from business approval authorities. Every special privilege should have a justification and be tested.

### Checking permission and having data change before write

If ownership or assignment relationships can change concurrently, a permission check result can become stale before the update commits. For sensitive operations, place the check and the mutation within an appropriate transaction, using locks/versions or atomic conditional updates when needed. An authorization check does not replace concurrency control.

## 7. HTTP Status Codes and How Results Are Represented

For HTTP APIs, several status codes are commonly used:

| Situation | Common Response | Meaning |
|---|---|---|
| Missing or invalid credential | `401 Unauthorized` (often with an appropriate challenge) | Client must authenticate or provide valid credentials |
| Authenticated but insufficient permission | `403 Forbidden` | Server recognizes caller but denies the operation |
| Resource does not exist or existence is intentionally hidden | `404 Not Found` | Contract does not disclose the resource to the caller |
| Action rejected due to state/business rule | Often `409 Conflict`, `422 Unprocessable Content`, or status per contract | Request may be syntactically valid but cannot be executed in the current state |
| Success | `200`, `202`, `204`, or appropriate status | Use case has completed or been accepted per contract |

`401` historically contains the word "Unauthorized", yet its actual meaning is missing or invalid authentication credentials. `403` represents an access control denial. A business error should not automatically turn into `403`: a caller may have permission to cancel an order, yet the order has already been delivered so the action is rejected due to business state.

Application should return meaningful results such as `AccessDenied`, `BusinessRejected`, or `Cancelled`; the HTTP adapter maps them to status codes and response bodies. A CLI can convert them into messages/exit codes; a GUI can display a notification. Thus, application does not have to depend on HTTP to describe outcomes.

## 8. Testing Authentication, Authorization, and Business Decisions Separately

Three groups of tests should verify three different guarantees:

| Test Group | What to Verify | Example |
|---|---|---|
| Authentication | Valid credentials are recognized; missing, expired, or bad-signature credentials are rejected | MockMvc calls an endpoint with/without a valid JWT and asserts security context/status |
| Authorization | Valid principal only accesses permitted actions and resources | Tenant A user cannot read/cancel tenant B's order; user lacking `ORDER_CANCEL` is denied |
| Business decision | Action occurs only when domain state and rules allow | `PENDING` order can be cancelled; `DELIVERED` order is rejected even when actor has permission |
| End-to-end integration | Boundaries collaborate properly | Valid JWT request, matching tenant, and pending order produces cancellation; unauthorized request writes no data |

Several testing notes:

- Domain unit tests do not need to boot Spring Security; construct actors or domain data directly to verify rules.
- Application unit tests can fake `OrderAccessPolicy` and repositories to verify orchestration order, though integration/security tests are still needed to confirm the real configuration applies.
- Endpoint tests with MockMvc should verify `401`, `403`/`404`, business outcomes, and that the repository is not called when a request is rejected at an earlier layer.
- Test permissions on specific resources, not just coarse role checks.
- Test other entry points such as message handlers or CLIs if they can invoke the same use case; ensure they do not bypass required authorization.

## 9. How to Decide Where a Condition Belongs

When encountering an `if` condition involving a user or state, ask yourself:

1. Does this condition verify credentials or identity? Place it at the authentication boundary / identity provider.
2. Does this condition decide whether a principal may invoke an action or access a resource? Place it in security configuration, method policy, or an authorization policy at the application boundary, depending on scope.
3. Does this condition determine whether an action is valid according to state, workflow, limits, or business rules? Place it in domain or application policy according to rule ownership.
4. Must this condition apply across all channels calling the use case? If yes, enforce it at the shared point through which all channels pass—not only in the controller.
5. Does the condition depend on data that can change concurrently? If yes, consider transactions, versioning, locking, or atomic update conditions.

For example, with order cancellation: Spring Security authenticates the token and builds the principal; application derives the actor from the principal and checks the `ORDER_CANCEL` permission and tenant relationship via `OrderAccessPolicy`; the `Order` aggregate checks current state and cancellation reason. If the policy allows it yet the domain rejects it because the order is already delivered, that is a business rejection rather than an authentication failure or access denial.

## 10. Cross-Cutting Organization Principles

Authentication, authorization, and business decisions can all affect multiple layers, yet they should not be lumped into one undifferentiated responsibility. Keep authentication mechanisms near the credential-receiving boundary; supply verified identity to application; enforce authorization at action-execution and resource-access points; and protect business invariants in domain/application. Presentation may reflect permissions to improve user experience, yet the server remains the place where controls are enforced.

In a Java/Spring application, the security filter chain can verify a JWT/session; the controller converts the principal into a use-case actor; application invokes a policy to verify resource-level permission; and domain decides whether the action is valid given state. This structure allows a use case to be invoked from multiple channels while maintaining the same access and business rules, and lets each category of check be tested and evolved in its proper scope.
