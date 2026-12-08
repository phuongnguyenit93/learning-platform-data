# Where to Place Permission Checks to Protect Multiple Interfaces

An MVC application can receive operations from many kinds of interfaces: HTML pages, REST APIs, mobile apps, background jobs, message consumers, or real-time connections. Regardless of the entry point, rules about who is permitted to view or modify data must be enforced consistently.

If permissions are checked only in the Controller of a web page, another API or background task may accidentally bypass that check. If buttons are merely hidden in the UI, users can still submit direct requests. Therefore, policies and enforcement points must be placed at the proper boundaries so every invocation path is protected.

This lesson explains how to separate authentication from authorization, where to place permission checks in MVC, how to protect resources by owner and tenant, and how to test authorization across multiple interface types.

## 1. Objectives

After this lesson, you will be able to:

- Distinguish authentication from authorization.
- Explain why checking permissions only in the View or Controller is insufficient.
- Determine authorization enforcement points in the HTTP layer, application service, and Domain Model.
- Design policies based on roles, permissions, attributes, and resource context.
- Protect data by owner and tenant to prevent cross-boundary access.
- Apply method security in Spring Security when appropriate.
- Keep authorization rules consistent across HTML, APIs, background jobs, and real-time channels.
- Test both allowed and denied cases.

## 2. Authentication and Authorization Are Two Separate Concerns

**Authentication** answers the question: who is the caller? The system can authenticate via session cookies, passwords, tokens, certificates, or another identity mechanism.

**Authorization** answers the question: is the caller permitted to perform this action on this specific resource in the current context?

Examples:

- The logged-in user is an employee.
- The employee has permission to view orders assigned to them.
- The employee may not view orders belonging to another department.
- A manager can approve orders within the unit they oversee.
- Only certain authorized users may cancel confirmed orders.

Logging in successfully does not imply permission to access every resource. A request with a valid identity must still be authorized for the specific action and object.

| Concept | Question | Example |
|---|---|---|
| Authentication | Who is calling? | User ID 42 is logged in |
| Authorization | What are they allowed to do? | Holds permission `order:read` |
| Resource scope | Which resources are they allowed on? | Only orders belonging to user 42 or their tenant |
| Business rule | Does the state allow the action? | Delivered orders cannot be canceled |

Authorization and business rules are related but not identical. Permissions may allow a user to request canceling an order; the Domain Model still needs to confirm the order is in a cancelable state.

## 3. Why Can't Checks Live Only in the UI?

Hiding buttons, disabling fields, or omitting links helps usability. Users are not steered toward operations they lack permission for. However, UI changes do not establish a security boundary.

Users can:

- Enter URLs directly.
- Modify requests using browser developer tools.
- Call the REST API without opening the HTML page.
- Swap IDs in path or query parameters.
- Replay an old request after permissions have been revoked.
- Invoke the same business logic from a mobile app or another client.

Therefore, the server must enforce permissions whenever a protected request arrives. The View should only reflect permissions to improve usability, such as hiding an edit button or showing an unauthorized message.

An important principle is **deny by default**: if no explicit policy allows an action, the system must deny it. Never treat missing permission info as permitted.

## 4. Protection Layers in an MVC Application

No single checkpoint suits every kind of authorization. A sound design typically combines protection layers with distinct responsibilities.

~~~mermaid
flowchart TD
    Client["HTML / REST API / Mobile / Job / Message"]
    Edge["HTTP Security Filter / Authentication"]
    Controller["Controller / Adapter"]
    App["Application Use Case"]
    Policy["Authorization Policy"]
    Domain["Domain Model"]
    Data["Repository / Database"]

    Client --> Edge
    Edge -->|"Authenticated identity"| Controller
    Controller --> App
    App --> Policy
    Policy -->|"Permitted in context"| Domain
    App --> Data
    Domain --> App
    App --> Controller
~~~

These layers have different responsibilities:

- **Security filter / HTTP boundary:** authenticates, checks URL- or endpoint-level access, and blocks invalid requests before reaching the Controller.
- **Controller:** translates the request into an application call; may check endpoint-level permissions or coordinate flow, but should not be the sole defender of business operations.
- **Application service / use case:** verifies whether the caller is permitted to execute the business goal on the specific resource.
- **Authorization policy:** encapsulates shareable permission rules, especially rules depending on caller, resource, and context.
- **Domain Model:** protects business invariants and valid states; can reject invalid actions even if the caller holds general permission.
- **Repository / database:** supports scoped queries, tenant isolation, and data constraints; does not replace application-level authorization policies.

Not every operation needs a separate policy service call. For simple rules, a method security annotation or a check inside the use case may suffice. When rules are reused across multiple entry points or depend on many attributes, extracting a policy avoids duplication and eases testing.

## 5. Placing Authorization at the HTTP and Controller Layers

The HTTP layer suits policies tied directly to endpoints, such as:

- Only authenticated users can access `/account/**`.
- Only administrators can enter `/admin/**`.
- Management APIs require the `orders:write` scope.
- Public endpoints permit reading only published resources.

Spring Security can configure permissions via request matchers:

~~~java
@Bean
SecurityFilterChain securityFilterChain(HttpSecurity http)
        throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/login", "/assets/**").permitAll()
            .requestMatchers("/admin/**").hasRole("ADMIN")
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("order:read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("order:create")
            .anyRequest().authenticated()
        )
        .build();
}
~~~

This is an illustrative example. Applications must configure authentication, CSRF, sessions, or tokens appropriate for their client types and threat model.

Request-level authorization offers early, consistent rejection without forcing every Controller to repeat common conditions. However, URL matchers rarely have enough information to decide access for a specific record. For example, `order:read` does not automatically allow reading every order.

In Spring Security, `hasRole("ADMIN")` typically checks for an authority prefixed with `ROLE_` (i.e., `ROLE_ADMIN`), whereas `hasAuthority` matches the exact configured authority string. Keep role and permission naming consistent to avoid mischecks.

Controllers can use method security for specific actions:

~~~java
@PreAuthorize("hasAuthority('order:read')")
@GetMapping("/orders")
public String list(Model model) {
    model.addAttribute("orders", orderQueries.listVisibleToCurrentUser());
    return "orders/list";
}
~~~

This check guards access to the listing feature. The query still needs to restrict data by user or tenant if the user is only allowed to view a subset of the list.

## 6. Placing Authorization in the Application Service or Use Case

The application service is the right place to protect business goals because multiple interface types can call it.

For instance, canceling an order might be triggered from:

- A button on the order detail page.
- A mobile app's REST API.
- An internal operations task.
- A workflow triggered by another system.

If each Controller checks independently whether the caller owns the order, entry points can drift in implementation. Placing authorization checks inside the use case forces every adapter through the same rules.

~~~java
public class CancelOrderService implements CancelOrderUseCase {
    private final OrderRepository orders;
    private final OrderAuthorization authorization;
    private final CurrentActor currentActor;

    public CancelOrderService(
            OrderRepository orders,
            OrderAuthorization authorization,
            CurrentActor currentActor) {
        this.orders = orders;
        this.authorization = authorization;
        this.currentActor = currentActor;
    }

    @Override
    public void handle(CancelOrderCommand command) {
        Actor actor = currentActor.requireActor();

        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        authorization.requireCanCancel(actor, order);
        order.cancel();
        orders.save(order);
    }
}
~~~

Interfaces like `CurrentActor`, `OrderAuthorization`, `OrderRepository`, and the command/domain types are illustrative. The application does not need to know whether identity came from a session, JWT, or message header; authentication adapters supply the actor context per an internal contract.

The application service must execute permission checks before changing state or writing data. Do not assume the Controller already checked, because the use case can be called from another adapter.

### 6.1. When to Use Method Security?

Spring Security supports method authorization via annotations such as `@PreAuthorize`, `@PostAuthorize`, and `@Secured` when properly enabled.

Example:

~~~java
@Configuration
@EnableMethodSecurity
class MethodSecurityConfiguration {
}
~~~

A service can be protected as:

~~~java
@Service
public class ReportService {
    @PreAuthorize("hasAuthority('report:read')")
    public ReportData loadReport(ReportId id) {
        // Load report data.
        return reportRepository.load(id);
    }
}
~~~

Method security is useful for straightforward, clear permissions. For rules depending on ownership, tenant, state, or multiple attributes, you can call a policy service inside the use case or reference a bean inside the method security expression.

Note that method security relies on proxies in standard Spring configurations. Internal calls between methods on the same instance may bypass the proxy and skip the interceptor unlike calls from another bean. Do not treat annotations as automatically protecting every call path; test how services are actually invoked.

## 7. Resource-Level Checks (Object-Level Authorization)

A common mistake is checking only a general role or authority while forgetting to check the specific resource. This is a frequent cause of IDOR/BOLA: a user swaps an ID in the request and accesses another user's data.

Endpoint example:

~~~text
GET /api/orders/1001
~~~

A user holds `order:read`, yet order `1001` may belong to another account. If the Controller checks only the authority and calls `findById(1001)`, the system can leak data.

Authorization should evaluate both the actor and the resource:

~~~java
public void requireCanRead(Actor actor, Order order) {
    boolean isOwner = order.customerId().equals(actor.customerId());
    boolean isSupport = actor.hasAuthority("order:support:read");

    if (!isOwner && !isSupport) {
        throw new AuthorizationDeniedException("Not allowed to read this order");
    }
}
~~~

Do not rely solely on hard-to-guess UUIDs or sequential IDs to protect resources. Identifiers are not an authorization mechanism.

### 7.1. Loading Resources Within Permitted Scope

A helpful technique is scoping the query from the start:

~~~java
public interface OrderRepository {
    Optional<Order> findByIdAndCustomerId(
        OrderId orderId,
        CustomerId customerId
    );
}
~~~

The use case reads the customer ID from the authenticated actor and queries with both conditions:

~~~java
Order order = orders.findByIdAndCustomerId(
        command.orderId(),
        actor.customerId())
    .orElseThrow(OrderNotFoundException::new);
~~~

This reduces the risk of forgetting an ownership check after loading data. However, if support or admin roles are allowed to access outside owner scope, design dedicated policies and queries for those privileges.

Depending on security policy, nonexistent resources and resources the caller lacks permission to view can both return HTTP `404` to avoid leaking existence. Alternatively, the system may return `403` if the contract needs to distinguish them clearly. The decision must be consistent and avoid unintended information disclosure.

## 8. Tenant Permissions and Data Scope

In multi-tenant systems, a single application serves multiple organizations or customers. Every query and operation must be restricted to the tenant the actor is currently operating in.

For instance, an actor belonging to tenant A must not view orders from tenant B even if they hold `order:read` in tenant A.

A command may carry a resource identifier, yet it should not trust a client-supplied tenant ID:

~~~java
public record ViewOrderCommand(OrderId orderId) {}
~~~

The application retrieves the tenant from the authenticated context:

~~~java
TenantId tenantId = currentActor.requireActor().tenantId();

Order order = orders.findByIdAndTenantId(
        command.orderId(),
        tenantId)
    .orElseThrow(OrderNotFoundException::new);
~~~

Safeguards include:

- Obtaining the tenant from a server-verified identity or context.
- Applying tenant predicates in read and write queries.
- Checking tenant alignment when referencing related objects.
- Never letting clients pick a tenant solely via a query parameter or hidden field.
- Using database constraints or row-level security when suited to the architecture.
- Testing cross-tenant access across all sensitive data features.

Do not filter by tenant only on list screens. Detail endpoints, exports, updates, deletions, reports, and background jobs all need the same data scoping.

## 9. Policies: RBAC, ABAC, and Relationship-Based Permissions

An application can use one or combine multiple authorization models.

### 9.1. RBAC — Role-Based Access Control

RBAC assigns permissions to roles; users are assigned one or more roles.

Example:

| Role | Permissions |
|---|---|
| `CUSTOMER` | `order:read-own`, `order:create`, `order:cancel-own` |
| `SUPPORT` | `order:read`, `customer:assist` |
| `MANAGER` | `order:read-team`, `order:approve` |
| `ADMIN` | `user:manage`, `policy:manage` |

RBAC is easy to manage when permissions are relatively stable and grouped. However, a `MANAGER` role should not automatically grant access to every order; team or tenant scope still needs verification.

### 9.2. ABAC — Attribute-Based Access Control

ABAC evaluates attributes of the actor, resource, action, and environment.

For instance, a manager can approve an order when:

- The actor holds the manager role.
- The order belongs to the department the actor oversees.
- The order total does not exceed the actor's approval limit.
- The order is currently pending approval.
- The operation time falls within allowed policy windows if applicable.

The policy can be expressed in code:

~~~java
public boolean canApprove(Actor actor, Order order) {
    return actor.hasAuthority("order:approve")
        && actor.departmentId().equals(order.departmentId())
        && order.status() == OrderStatus.PENDING_APPROVAL
        && order.total().compareTo(actor.approvalLimit()) <= 0;
}
~~~

This is illustrative; real policies may require more conditions and centralized management.

### 9.3. Relationship-Based Permissions

Some systems decide permissions based on relationships between the actor and the resource:

- The creator of a record can edit it while in draft state.
- Project members can view project documents.
- The assignee of a ticket can update that ticket.
- A manager can view members within their reporting hierarchy.

This style often requires querying relationships or a policy service. Avoid turning every relationship into static roles when relationships vary per resource.

## 10. Separating Functional Permissions from State Rules

Having permission to perform a type of action does not mean the action is always valid.

For example, a user holds authority `order:cancel`, yet:

- The order has already been delivered.
- The order is being refunded.
- The order is already canceled.
- The cancellation deadline has passed.

The application policy determines whether the caller has permission to request cancellation. The Domain Model determines whether the order's state allows transitioning to `CANCELLED`.

~~~java
public void cancel() {
    if (status != OrderStatus.DRAFT
            && status != OrderStatus.CONFIRMED) {
        throw new OrderStateException(
            "Order cannot be cancelled in its current state"
        );
    }

    status = OrderStatus.CANCELLED;
}
~~~

This separation ensures:

- Policies focus on identity and access scope.
- The Domain focuses on invariants and business lifecycles.
- The Controller simply converts outcomes into appropriate responses.

Do not pass HTTP privileges or Spring roles directly into the Domain Model. The Domain can receive a decision or data required by the business contract, but should not depend on `Authentication`, `GrantedAuthority`, or the Servlet API.

## 11. Protecting Multiple Interfaces and Entry Points

A single use case can be called from multiple adapters. All entry points must flow through the same policy.

| Entry Point | Boundary Checks | Business/Resource Checks |
|---|---|---|
| HTML Controller | Session, endpoint access, CSRF | Use case checks actor and resource permissions |
| REST API | Token, scope, route access | Use case/policy checks permissions and tenant |
| Mobile API | Token and endpoint permissions | Same use case and policy as web |
| Scheduled job | Service identity or system privileges | Use case receives a least-privilege system actor |
| Message consumer | Verify message origin and service identity | Check tenant, resource, and originating actor permissions |
| WebSocket/STOMP | Connection auth and destination permissions | Check permissions per subscription or sensitive message |
| CLI/admin tool | Authentication and operational privileges | Invokes the same application service |

Never assume requests originating from background jobs or message brokers are implicitly trusted. These adapters require explicit system or actor identities, least privilege, and data-scope verification.

For certain system jobs, there may be no end user. In those cases, the use case should receive a service/system actor with well-defined permissions rather than skipping all checks by passing `null` or an arbitrary `isAdmin` flag.

### 11.1. Sharing a Use Case While Preserving Actor Context

For example, two Controllers can call the same use case:

~~~java
@PostMapping("/orders/{id}/cancel")
public String cancelFromWeb(@PathVariable UUID id) {
    cancelOrder.handle(new CancelOrderCommand(new OrderId(id)));
    return "redirect:/orders";
}
~~~

~~~java
@PostMapping("/api/orders/{id}/cancel")
public ResponseEntity<Void> cancelFromApi(@PathVariable UUID id) {
    cancelOrder.handle(new CancelOrderCommand(new OrderId(id)));
    return ResponseEntity.noContent().build();
}
~~~

Both adapters invoke the same application service. The actor is supplied via an abstraction reading from the authenticated security context or passed explicitly in the command/context. Which approach fits depends on the system, as long as no entry point can accidentally omit the actor or use a spoofed actor.

## 12. Queries and Authorization Must Be Consistent

Authorization does not apply solely to write commands. Queries can also disclose sensitive data.

Features to review:

- Lists and search.
- Record detail views.
- CSV/PDF exports.
- Reports and dashboards.
- Autocomplete or lookups.
- Attachment downloads.
- History and audit logs.

For example, a list page filters by tenant, yet an export endpoint invokes a query without the tenant predicate. Users could download out-of-scope data even though they do not see it in the UI.

Define queries with explicit scope:

~~~java
public interface OrderQueries {
    PageResult<OrderSummary> searchVisibleTo(
        ActorId actorId,
        TenantId tenantId,
        OrderSearchCriteria criteria
    );
}
~~~

Depending on the architecture, the query service can consult a policy first, execute a scoped repository query, or combine both. Ensure filters cannot be overridden by a client passing a different tenant ID.

For multi-tiered access rules, do not filter solely by an `owner` column if policy also depends on teams, support roles, statuses, or sharing relationships. Model the policy explicitly and test against a permission matrix.

## 13. Permissions and Transactions: Avoiding TOCTOU

TOCTOU (time-of-check to time-of-use) occurs when a condition is verified at one point in time, yet state changes before the operation actually executes.

Example:

1. The use case verifies the user owns the order.
2. Ownership or assignment changes via another concurrent request.
3. The use case proceeds to update based on stale data.

For sensitive operations, authorization checks and updates should sit inside an appropriate consistency boundary. Depending on the system, you can use:

- Transactions wrapping read, check, and write.
- Optimistic locking to detect version changes.
- Pessimistic locking when short-lived resource locks are needed.
- Conditional update queries scoped by owner/tenant/version.
- Database constraints to protect critical invariants.

Transactions alone do not resolve every TOCTOU issue if authorization or state data lives in another system. Identify the source of truth and an appropriate consistency strategy.

## 14. Mapping Authorization Errors to Responses

When access is denied, responses must fit the client type without leaking information.

| Situation | Typical HTTP | Meaning |
|---|---|---|
| Unauthenticated | `401 Unauthorized` or login redirect for web sessions | Authentication required |
| Authenticated without permission | `403 Forbidden` | Not permitted to perform action |
| Nonexistent or policy-hidden resource | `404 Not Found` | Resource existence not disclosed |
| Request conflicts with current state | `409 Conflict` | Refresh or handle state conflict |

Never return stack traces or internal policy details. For HTML, render an access-denied or not-found page. For APIs, return a stable error code and message matching the contract.

Do not turn every error into `403`. Validation errors, business state conflicts, and system failures should be categorized separately so clients know how to proceed.

## 15. Designing Reusable Policies

When multiple use cases share a rule, extract a policy to avoid duplicating conditions.

~~~java
public interface OrderAuthorization {
    void requireCanRead(Actor actor, Order order);
    void requireCanCancel(Actor actor, Order order);
    void requireCanApprove(Actor actor, Order order);
}
~~~

Implementation:

~~~java
public class DefaultOrderAuthorization implements OrderAuthorization {

    @Override
    public void requireCanRead(Actor actor, Order order) {
        if (actor.isAdministrator()) {
            return;
        }

        if (!actor.customerId().equals(order.customerId())) {
            throw new AuthorizationDeniedException("Not allowed");
        }
    }

    @Override
    public void requireCanCancel(Actor actor, Order order) {
        if (actor.isAdministrator()) {
            return;
        }

        boolean isOwner = actor.customerId().equals(order.customerId());
        boolean hasCancelPermission =
            actor.hasAuthority("order:cancel");

        if (!isOwner || !hasCancelPermission) {
            throw new AuthorizationDeniedException("Not allowed");
        }
    }

    @Override
    public void requireCanApprove(Actor actor, Order order) {
        boolean hasPermission = actor.hasAuthority("order:approve");
        boolean sameDepartment =
            actor.departmentId().equals(order.departmentId());

        if (!hasPermission || !sameDepartment) {
            throw new AuthorizationDeniedException("Not allowed");
        }
    }
}
~~~

In the example, `AuthorizationDeniedException` is a project-defined application exception:

~~~java
public final class AuthorizationDeniedException extends RuntimeException {
    public AuthorizationDeniedException(String message) {
        super(message);
    }
}
~~~

The web adapter maps this exception to `403` or a resource-hiding response per policy. Do not tie the Domain or Application layers directly to Spring Security if the goal is keeping them independent.

### 15.1. Avoiding Overly Generic Policies

A method like `hasAccess(actor, resource, action)` can be helpful if the system has an explicit policy engine. However, forcing every rule into an action string or giant switch makes code hard to understand.

Prefer domain-language method names such as `requireCanCancel`, `requireCanApprove`, or `canViewSensitiveReport`. Build a generic policy engine only when rule volume and administrative requirements genuinely demand it.

### 15.2. Permissions Changing Over Time

Permissions can be revoked or changed when:

- A user leaves a group.
- A role is removed.
- A resource changes owner.
- A contract or access period expires.
- A tenant is locked.

Never cache permissions indefinitely. If caching authorization decisions, define TTL, invalidation rules, and acceptable revocation latency.

## 16. Testing Authorization

Tests must prove both permitted paths and denied paths. A test verifying only that an administrator succeeds does not prove regular users are properly blocked.

### 16.1. Policy Unit Tests

Example:

~~~java
@Test
void ownerCanReadOwnOrder() {
    Actor owner = actorForCustomer("customer-1");
    Order order = orderForCustomer("customer-1");

    assertDoesNotThrow(
        () -> authorization.requireCanRead(owner, order)
    );
}

@Test
void differentCustomerCannotReadOrder() {
    Actor other = actorForCustomer("customer-2");
    Order order = orderForCustomer("customer-1");

    assertThrows(
        AuthorizationDeniedException.class,
        () -> authorization.requireCanRead(other, order)
    );
}
~~~

Helper methods are test fixtures. Add cases for admin, support, different tenants, different states, and revoked permissions.

### 16.2. Application Service Tests

Use fake repositories and actors to verify:

- The use case invokes the policy before mutating state.
- Unauthorized actors cannot alter data.
- Queries are scoped by actor or tenant.
- Repository `save` is not called when the policy denies access.
- Domain state rules still execute after the policy allows access.

### 16.3. HTTP and Controller Tests

With Spring Security and MockMvc, verify:

- Unauthenticated callers receive `401` or a configured redirect.
- Authenticated callers lacking an authority receive `403`.
- Callers with a general authority who do not own a resource cannot read that resource.
- Tenant A users cannot read or modify tenant B resources.
- HTML and API endpoints enforce equivalent policies.
- CSRF is required for state-changing requests when using sessions/cookies.

High-level example:

~~~java
mockMvc.perform(get("/api/orders/{id}", orderId)
        .with(user("customer-2").authorities(
            new SimpleGrantedAuthority("order:read")
        )))
    .andExpect(status().isForbidden());
~~~

This test checks only a case where the authority is present but the actor lacks permission on the resource. Actual test setup must match how the application authenticates and how policies load actors.

### 16.4. Testing Every Entry Point

If a use case is called from REST, web, jobs, and message consumers, test each adapter or prove they all invoke the same policy-enforcing use case. Pay special attention to internal flows that may call services without passing through HTTP security filters.

### 16.5. Permission Matrix

A simple matrix helps uncover missed cases:

| Actor | View Own Order | View Others' Orders | Cancel Own Order | Approve Order |
|---|---:|---:|---:|---:|
| Customer | Yes | No | Per state | No |
| Support | Per support scope | Per support scope | Per policy | No |
| Manager | Per team | Per team | Per policy | Per limit |
| Admin | Yes | Yes | Per policy | Per policy |

Make the matrix concrete with the tenants, states, relationships, and data limits of your real system.

## 17. Common Design Mistakes

### Hiding Only Buttons or Menus

Hiding buttons does not block direct requests. The server must check permissions at endpoints and application services.

### Checking Only a General Role

Having role `USER` or authority `order:read` does not grant access to read every order. Check owner, tenant, team, or resource relationships.

### Checking Only in the Controller

A use case may be invoked by another API, job, or message consumer. Place critical enforcement in the application service or policy every entry point must use.

### Trusting Client-Supplied Tenant IDs or Owner IDs

Clients can modify path, query parameters, or hidden fields. Derive scope from verified identity and re-verify resource references on the server.

### Mixing Permissions with Business State

Having permission to cancel does not mean the order is in a cancelable state. The policy and Domain Model must check these two conditions separately.

### Using One Full-Privilege System Account for All Jobs

Background jobs need least privilege per function. Record the explicit system actor, tenant scope, and permitted actions.

### Using Method Security Without Checking Call Paths

Proxies, self-invocation, and method security settings can affect whether annotations execute. Test via real calls from other beans rather than assuming annotations apply.

### Caching Permissions for Too Long

Revoked permissions paired with unexpired caches create unintended access windows. Define invalidation policies and TTLs.

### Testing Only Happy Paths

Test cross-user, cross-tenant, cross-role, state variations, and different adapters. Denied paths are part of the security contract.

## 18. Process for Designing Permission Check Placement

When adding an MVC feature, follow this sequence:

1. **Identify the actor.** User, service account, or internal system?
2. **Identify the action and resource.** Who wants to do what on which object?
3. **Define the scope.** By owner, tenant, team, relationship, or data boundary?
4. **Place checks at the HTTP boundary.** Block endpoints requiring authentication or general authorities early.
5. **Enforce in the use case.** Ensure every adapter invoking the workflow is checked.
6. **Extract shared policies.** Use a policy/service when rules have multiple attributes or are reused.
7. **Protect invariants in the Domain.** Check state and business preconditions before mutating.
8. **Scope queries.** Apply owner/tenant predicates for reads, writes, exports, and downloads.
9. **Address concurrency and caching.** Handle TOCTOU, versioning, and permission revocation.
10. **Test both allow and deny.** Cover HTML, API, jobs, messages, and real-time connections where present.

Before wrapping up, ask:

- If the UI is bypassed, does the server still reject unauthorized requests?
- Can another API or job call the same use case while skipping the policy?
- Can a user with a general permission access another user's resource?
- Where is the tenant ID obtained from?
- Do list, detail, export, and download queries share the same scope?
- Are permissions and business state checked separately?
- Do revoked permissions take effect within an appropriate timeframe?
- Are there tests for both allowed and denied users at every entry point?

## 19. Conclusion

In MVC applications, permission checks must be placed at multiple boundaries with clear purposes. HTTP security protects endpoints and authenticates requests; application services or policies guard business goals on specific resources; the Domain Model protects state and invariants; and repository queries help scope data by owner or tenant.

The View may hide unauthorized actions to improve user experience, but security decisions must always be enforced on the server. When all interface types pass through a consistent application policy, the system lowers the risk of missing checks in APIs, background jobs, message consumers, or real-time connections. Combining authorization tests by actor, action, resource, and scope lets MVC protect data while maintaining clear boundaries of responsibility.
