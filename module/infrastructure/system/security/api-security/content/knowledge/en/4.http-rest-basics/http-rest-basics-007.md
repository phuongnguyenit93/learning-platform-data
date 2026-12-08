# Do Not Treat REST Conventions as Authorization Controls

An API that follows REST conventions can name resources cleanly, use the right HTTP methods, and return sensible status codes while still letting users read or modify someone else's data. `GET /orders/{id}` does not guarantee that callers can only read their own orders. `PATCH /users/{id}` does not automatically restrict which fields a user may update. A route that looks administrative does not automatically verify that the caller holds admin privileges.

In the `SECURITY_API_SECURITY` module, API security must be designed per endpoint, data object, and business flow. REST conventions give the API a consistent, understandable contract; authorization must be enforced through independent access-control policies based on identity, action, object, property, and business context.

## Learning Objectives

After this lesson, the learner will be able to:

- Distinguish REST/HTTP design conventions from authentication and authorization mechanisms.
- Explain why HTTP methods, URLs, UUIDs, status codes, HTTPS, or hiding UI buttons do not replace authorization.
- Build an authorization matrix by endpoint, action, role, tenant, and data type.
- Enforce permissions at the functional, object, property, and business-state levels.
- Identify bypass paths across alternate methods, route aliases, API versions, batch endpoints, or data exports.
- Write negative tests to uncover cross-user/cross-tenant access and privilege escalation flaws.

## 1. REST Conventions and Authorization Solve Different Problems

REST is an architectural style for distributed systems. In typical HTTP APIs, resources are represented by URIs and operations are expressed via methods. Examples:

| Request | Meaning Under the HTTP/API Contract |
|---|---|
| `GET /orders/42` | Retrieve the representation of order 42 |
| `POST /orders` | Create an order or initiate an operation per endpoint contract |
| `PUT /orders/42` | Replace the representation of order 42 per published contract |
| `PATCH /orders/42` | Partially update order 42 |
| `DELETE /orders/42` | Request deletion of order 42 |

These conventions help clients and servers agree on what a request means. They do not answer whether the caller is allowed to execute that operation.

Authorization is the decision of whether a principal is permitted to perform an action on a resource within a specific context. That decision can be modeled as:

```text
authorize(subject, action, resource, context) -> allow | deny
```

Where:

- **Subject:** the user, service account, or workload making the request.
- **Action:** the business operation such as reading, editing a shipping address, cancelling an order, or issuing a refund.
- **Resource:** the specific object such as an order, profile, invoice, or file.
- **Context:** tenant, ownership relationship, role, order status, timestamp, verification level, or business conditions.

For example, two users can both authenticate and call `GET /orders/42`. User A owns order 42 and is allowed to read it; User B has no relationship to the order and is denied. The exact same URL and method yield two different outcomes because the resource and context bound to each principal differ.

## 2. Why Conventions Do Not Create Security Boundaries

### 2.1. HTTP Methods Describe Semantics, Not Permissions

HTTP defines certain methods as *safe* or *idempotent* so clients, proxies, and caches handle requests properly. Those properties do not equate to access permissions:

- `GET` is designed to fetch data and is safe under HTTP semantics. Yet the returned data may be personal profiles, payment details, internal reports, or data from another tenant. The server must still check read permissions.
- `POST` typically creates resources or triggers processing. A user may be permitted to submit their own request, but must not submit requests on behalf of another tenant or execute administrative actions.
- `PUT` and `PATCH` can mutate data. Knowing a resource's URI does not prove the client is authorized to update the resource or every property in the payload.
- `DELETE` carries deletion semantics under the API contract, but only an authorized principal meeting business preconditions may delete.
- `HEAD` can expose metadata such as size, last-modified time, or resource existence. Review permissions and metadata sensitivity accordingly.
- `OPTIONS` typically supports capability discovery or CORS preflight. Avoid exposing unnecessary internal details in responses, and remember CORS is not an authorization control.

You cannot infer that `GET` is always public, `POST` always requires an admin role, or `DELETE` is safe simply because a route is obscure. Permissions must be defined by business rules and enforced on the server.

### 2.2. Unpredictable URLs and IDs Do Not Prove Ownership

Changing `/orders/42` to `/orders/550e8400-e29b-41d4-a716-446655440000` makes the ID harder to guess, yet a UUID is still just an identifier. If the server fetches the object by ID and returns data without checking the relationship between the principal and the object, BOLA/IDOR vulnerabilities remain.

Example request:

```http
GET /api/orders/550e8400-e29b-41d4-a716-446655440000
Authorization: Bearer <user-B-access-token>
```

If the order belongs to User A and User B still receives the data, the API suffers from broken object-level authorization even though the ID is long and unpredictable. ID secrecy may slow enumeration, but it is never proof of authorization.

### 2.3. Hiding UI Features Is Only User Experience

A frontend can hide a delete button or omit admin links for regular users. Users can still send HTTP requests via DevTools, curl, scripts, or custom clients. If the server relies solely on the button not appearing in the UI, the endpoint can still be invoked directly.

The UI may hide or disable controls to avoid user confusion. The server must still enforce authorization on every request, including requests originating from official clients.

### 2.4. HTTPS, CORS, and Status Codes Serve Distinct Purposes

HTTPS protects confidentiality and integrity in transit while authenticating the server via TLS. HTTPS does not decide which profile a user is allowed to read. CORS is a browser policy governing which origins' JavaScript may read responses; it does not prevent non-browser clients from calling the API and does not replace server-side authorization.

Status codes like `401`, `403`, or `404` merely describe the HTTP outcome returned by the server. Returning `403` does not mean an endpoint is fully protected; the server must run checks before returning data or triggering side effects. Returning `404` for inaccessible resources can reduce information leakage, but the denial decision must execute before any content is exposed.

## 3. Authorization Flaws Commonly Hidden Behind REST Conventions

### 3.1. BOLA: Calling the Right Endpoint, Accessing the Wrong Object

A `GET /orders/{orderId}` endpoint may be protected at the login layer so only users with an access token can call it. However, if the server merely checks token validity and runs `findById(orderId)`, users can swap IDs to read other people's orders.

Insecure design:

```java
Order order = orderRepository.findById(orderId)
    .orElseThrow(NotFoundException::new);
return mapper.toResponse(order);
```

This code enforces no relationship between the principal and the order. Query within the tenant scope or evaluate a policy on the loaded object:

```java
Order order = orderRepository
    .findByIdAndTenantId(orderId, currentUser.tenantId())
    .orElseThrow(NotFoundException::new);

if (!orderPolicy.canRead(currentUser, order)) {
    throw new AccessDeniedException("Not allowed to read this order");
}

return mapper.toResponse(order);
```

This is an illustrative example. Repository and policy names should match your actual data model. If a support role is permitted to read orders across tenants, the policy must explicitly model that support permission, granted tenant scope, and access justification—never skip ownership checks for everyone.

### 3.2. BFLA: Accessing Unauthorized Functions

An API might enforce order ownership checks while still allowing any user to call `POST /orders/{id}/refund`. This is Broken Function Level Authorization: the principal is authenticated and allowed to read the resource, but is not allowed to issue refunds.

For instance, reading, updating an address, cancelling an order, and refunding should be treated as separate actions. Having `order:read` must not imply `order:refund`. A support agent may view statuses while only a manager may approve refunds above a threshold.

### 3.3. Property-Level Authorization: Reading or Writing Disallowed Fields

`PATCH /users/{id}` may verify the logged-in user and even confirm they own the account. Still, the payload might contain sensitive properties:

```http
PATCH /api/users/1001
Content-Type: application/json

{
  "displayName": "Minh",
  "role": "ADMIN",
  "tenantId": "tenant-other",
  "emailVerified": true
}
```

If the server binds the entire JSON directly into the entity, the user can alter their role, tenant, or verification status even though they are only supposed to edit their display name. This is mass assignment and missing property-level authorization.

The server should use an input DTO containing only fields allowed for that use case, and check permissions on sensitive fields. Responses must also be filtered by permission: never return internal notes, tokens, payment fields, or administrative properties simply because the entity has those columns.

### 3.4. Workflow Bypass: Calling the Right Route in the Wrong Business State

Suppose an order workflow progresses `DRAFT -> SUBMITTED -> PAID -> SHIPPED`. If the API exposes `PATCH /orders/{id}` and lets clients directly send `status: SHIPPED`, a user could skip payment or approval steps.

Authorization must combine permissions with current state. For example, a user may cancel an order while it is `DRAFT` or `SUBMITTED`, but not after it has shipped; warehouse staff may transition to `SHIPPED` only with valid packing confirmation. Never let clients pick arbitrary target states without transition checks.

## 4. Building an Endpoint Authorization Matrix

Inventory all routes and actual actions supported by the server. For each endpoint, document permitted principals, resource scope, readable/writable fields, and business preconditions.

Illustrative example for an order management system:

| Endpoint | Action | Minimum Permission / Policy | Additional Checks |
|---|---|---|---|
| `GET /orders/{id}` | Read order | `order:read` | Order belongs to allowed tenant; filter response fields |
| `POST /orders` | Create order | `order:create` | Derive tenant from principal; ignore arbitrary `tenantId` in body |
| `PATCH /orders/{id}/shipping-address` | Update address | `order:update-address` | Caller is owner or authorized principal; order not locked for shipping |
| `POST /orders/{id}/cancel` | Cancel order | `order:cancel` | Appropriate owner/role; state permits cancellation |
| `POST /orders/{id}/refund` | Issue refund | `order:refund` | Role, monetary limits, payment status, and approvals |
| `GET /admin/orders` | System-wide search | `order:admin-read` | Granted tenant scope and support justification |
| `GET /orders/export` | Export data | `order:export` | Tenant scoping, filters, record limits, and sensitive fields |

Matrices should not list coarse roles like `USER` and `ADMIN` alone. Roles are often too coarse to capture ownership, tenancy, field permissions, and business state. Combine roles/permissions with attribute-based policies or resource relationships.

A complete matrix should answer:

1. Does the endpoint allow anonymous callers, users, service accounts, or only operations staff?
2. Which permission does the principal need for each action?
3. Which tenant must the resource belong to, or what relationship must exist with the principal?
4. Which properties may be read, created, updated, or deleted?
5. Which business states and conditions permit the operation?
6. Are there legacy routes, aliases, API versions, or batch endpoints performing the same action?

## 5. Bypass Paths to Audit

Enforcing permissions on one route is insufficient if the same action is exposed via another path. Audit the entire API surface, including:

| Bypass Path | Example | Control |
|---|---|---|
| Alternate HTTP method | `GET /users/{id}` is checked, but `HEAD /users/{id}` leaks metadata | Audit all enabled methods and enforce matching permissions |
| Route aliases or old API versions | `/v1/admin/users` is protected, but `/legacy/users/update` lacks a policy | Maintain a route inventory; apply uniform policies and decommission retired endpoints |
| Method override | Proxy or framework allows `_method=DELETE` or `X-HTTP-Method-Override` | Enable only if truly needed; normalize method before authorization and test through real proxies |
| Batch/bulk endpoints | `POST /orders/bulk-update` accepts IDs spanning multiple tenants | Check permissions per individual object and bound batch sizes |
| Exports/downloads | CSV or file download endpoint skips detail-view policies | Apply identical row-level and field-level permissions to exported output |
| Nested resources | `/customers/{customerId}/orders/{orderId}` only checks `orderId` | Verify relationships among customer, order, tenant, and principal |
| Content negotiation | JSON responses are filtered, but CSV/XML serializes the full entity | Enforce property-level filtering across all representations |
| Background jobs | API enqueues an export job and a worker runs under a broad service account | Persist principal, tenant, and granted scope, and re-verify when the worker executes |

Batch operations and background tasks are especially prone to privilege gaps between the initiator and the executing principal. Never let a system-wide service account turn a user's scoped request into an unrestricted operation.

## 6. Placing Checks at the Right Layers

### 6.1. Authenticate First, Authorize Second

Authentication answers who the principal is and whether credentials are valid. Authorization answers what that principal is allowed to do. If the principal cannot be established or no policy explicitly permits the action, deny by default.

Typical processing flow:

```mermaid
flowchart TD
    A[Receive HTTP request] --> B[Normalize route and method]
    B --> C[Authenticate principal]
    C --> D{Valid credentials?}
    D -- No --> E[401 Unauthorized]
    D -- Yes --> F[Check functional permission]
    F --> G{Action permitted?}
    G -- No --> H[403 or 404 per policy]
    G -- Yes --> I[Load resource in appropriate scope]
    I --> J[Check tenant, ownership, and properties]
    J --> K{Resource access permitted?}
    K -- No --> H
    K -- Yes --> L[Check business state and conditions]
    L --> M{Valid transition?}
    M -- No --> N[409 Conflict or appropriate business error]
    M -- Yes --> O[Execute and record audit]
```

This diagram shows the conceptual order. Resources may be loaded before object-level checks when policies require resource attributes; in such cases, avoid returning or logging sensitive data prior to the decision. In some systems, tenant-scoped queries prevent out-of-scope objects from ever being loaded.

### 6.2. Gateways Are a Supplementary Defense Layer

An API gateway can validate tokens, enforce rate limits, block internal routes, and apply coarse-grained policies. However, gateways typically lack the business context to know whether a user owns a specific order or may edit the `refundAmount` field.

The service that owns the data must enforce final authorization on its own endpoints, resources, and properties. Relying solely on the gateway leaves the system exposed to internal requests, leaked routes, or direct calls from other services bypassing gateway checks.

### 6.3. Enforcing Checks at Both Service and Data Layers

Include tenant or ownership predicates in queries to reduce the risk of returning unintended records:

```sql
SELECT id, status, total_amount, shipping_address
FROM orders
WHERE id = :order_id
  AND tenant_id = :authenticated_tenant_id;
```

`authenticated_tenant_id` must come from the verified principal or trusted context, never directly from client query parameters or request bodies. For complex policies, the service layer must still evaluate relationship and action permissions. Scoped queries narrow the result set but do not automatically enforce rules such as support access, workflow state, or field-level permissions.

### 6.4. Never Let Configuration Errors Grant Default Access

Common pitfalls include new routes missing policies, forgotten annotations, middleware attached to only one router, misordered rules, or failing open when a policy service errors. Enforce deny-by-default policies, validate configurations at startup, and test sensitive routes. If the authorization system is unavailable, never fall back to allowing access.

## 7. Implementation Example in Spring Security

Suppose an order retrieval endpoint requires two layers of checks: the principal holds order-read permission, and the order belongs to a scope the principal may access.

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService orderService;

    OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping("/{orderId}")
    @PreAuthorize("hasAuthority('order:read')")
    OrderResponse getOrder(
            @PathVariable UUID orderId,
            Authentication authentication) {
        return orderService.getVisibleOrder(authentication, orderId);
    }
}
```

Here `@PreAuthorize` checks functional permission. The service then verifies resource access:

```java
@Service
class OrderService {
    private final OrderRepository orderRepository;
    private final OrderPolicy orderPolicy;
    private final OrderMapper orderMapper;

    OrderResponse getVisibleOrder(Authentication authentication, UUID orderId) {
        CurrentUser actor = currentUser(authentication);
        Order order = orderRepository
            .findByIdAndTenantId(orderId, actor.tenantId())
            .orElseThrow(NotFoundException::new);

        if (!orderPolicy.canRead(actor, order)) {
            throw new AccessDeniedException("Order access denied");
        }

        return orderMapper.toResponse(order, actor);
    }
}
```

This is a condensed example illustrating the boundary between functional and object-level permissions. Production applications must configure method security, map principals from trusted sources, standardize exception handling, and ensure the mapper only returns fields the principal is allowed to see.

For updates, use dedicated command/DTO types per use case:

```java
record ChangeShippingAddressRequest(String address, String postalCode) {}

@PatchMapping("/{orderId}/shipping-address")
@PreAuthorize("hasAuthority('order:update-address')")
OrderResponse changeAddress(
        @PathVariable UUID orderId,
        @Valid @RequestBody ChangeShippingAddressRequest request,
        Authentication authentication) {
    return orderService.changeShippingAddress(authentication, orderId, request);
}
```

The DTO contains only the two address fields modifiable in this use case. The service must still verify order ownership, tenant, delivery status, and business rules. Never accept JPA entities directly as request bodies.

## 8. Status Codes and Error Information

HTTP status codes should reflect processing outcomes consistently:

| Scenario | Typical Response | Notes |
|---|---|---|
| Missing or invalid credentials | `401 Unauthorized` | May include `WWW-Authenticate` per auth scheme |
| Valid principal lacking permission | `403 Forbidden` | Use when revealing resource existence is acceptable per policy |
| Resource absent or intentionally concealed | `404 Not Found` | Useful to avoid confirming resources belong to other users |
| Syntactically valid request conflicting with state | `409 Conflict` | E.g., order already shipped and cannot be cancelled |
| Invalid payload | `400 Bad Request` or `422 Unprocessable Content` | Per API convention; avoid exposing sensitive data in validation errors |

Do not use status codes as a security layer instead of authorization checks. Be consistent when choosing `403` vs. `404`, and never leak the name, state, owner, or properties of a resource the caller is not allowed to view.

## 9. Testing Authorization per Endpoint and Object

Every endpoint needs tests for both authorized and unauthorized callers. Do not stop at testing one `USER` and one `ADMIN`; test principals across different tenants, resources owned by different users, and varying business states.

| Test Category | Probe | Expected Result |
|---|---|---|
| Authentication | Missing token, expired token, wrong issuer/audience | No business logic executed |
| Function-level | User with only `order:read` calls refund endpoint | Denied |
| Object-level | User B swaps ID to read or edit User A's order | Cannot read or modify A's resource |
| Tenant isolation | Tenant A user submits Tenant B's `tenantId` in body/query | Server stays scoped to authenticated tenant |
| Property-level read | Regular user calls profile API containing admin fields | Response omits disallowed fields |
| Property-level write | Add `role`, `tenantId`, `ownerId`, or `status` to PATCH | Rejected or ignored per explicit contract; sensitive data unchanged |
| Workflow | Call cancel after shipping or mark paid from client | Transition denied |
| Alternate routes | Probe old API versions, aliases, HEAD, batch, and exports | Identical authorization policy enforced |
| Direct API calls | Call endpoint directly when UI hides the action button | Server still denies unauthorized callers |
| Failure mode | Policy engine or permission store unavailable | Fail closed; never allow by default |

Tests must check both responses and side effects. For example, a `PATCH` returning `403` while still mutating the database is a critical bug. For creations, refunds, or notifications, inspect databases, events, and downstream systems to confirm no unintended changes occurred.

## 10. Auditing, Logging, and Monitoring

For sensitive endpoints, audit logs should capture principal, action, resource ID, tenant, allow/deny outcome, correlation ID, and policy reason safely. Never log access tokens, secrets, or full payloads containing personal data. Monitor for:

- A principal repeatedly cycling IDs to probe out-of-scope resources.
- Unusual spikes in `403`/`404` rates on an endpoint.
- Regular users calling administrative, export, or batch routes.
- A service calling non-allowlisted endpoints or exercising previously unused permissions.
- Sudden spikes in exported record counts or abnormal page sizes.
- Requests attempting to update sensitive attributes or perform invalid state transitions.

Logs must retain enough context for investigation while adhering to data protection policies, log access controls, and retention limits. Never treat client-supplied correlation IDs or user IDs as proof of identity; these values are only for tracing once validated or bound to trusted context.

## 11. Pre-Release API Checklist

- [ ] All routes, HTTP methods, API versions, aliases, and internal endpoints are inventoried.
- [ ] Every endpoint defines allowed principals and permissions, denying by default when no policy exists.
- [ ] `GET`, `HEAD`, exports, and downloads are reviewed for read and metadata permissions.
- [ ] All ID-based operations check tenant, ownership, or authorized relationships.
- [ ] Functional permissions such as read, update, delete, cancel, approve, and refund are separated.
- [ ] Request DTOs accept only necessary fields; responses return only fields the caller is permitted to view.
- [ ] Business state and transitions are verified server-side.
- [ ] Batch endpoints, nested resources, background jobs, and webhooks preserve required authorization context.
- [ ] Gateways may block early, yet data-owning services still enforce final authorization.
- [ ] CORS, HTTPS, and hidden UI elements are never treated as authorization.
- [ ] Negative tests cover cross-user/tenant access, mass assignment, route aliases, and workflow bypasses.
- [ ] Audit logs support investigation without recording tokens, secrets, or unnecessary sensitive data.

## Conclusion

REST conventions make APIs predictable and consistent, whereas authorization determines which principal may perform which actions on which objects and data. A well-named route using the right HTTP method, UUIDs, HTTPS, or hidden UI buttons can still be abused if the server omits permission checks. Design your authorization matrix across endpoints, resources, properties, and business states; enforce it inside data-owning services; and test direct calls, alternate routes, and actual side effects.
