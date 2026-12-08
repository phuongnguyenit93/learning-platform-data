# Broken Object Level Authorization (BOLA)

Broken Object Level Authorization (BOLA) is a vulnerability that occurs when an API allows a caller to access or act on a data object that they are not authorized for. It typically appears when an endpoint receives an object ID from a path, query, or request body, then looks up the record by ID without verifying the relationship between the caller and that record.

For example, Alice can view her own order `order-100`. If Alice replaces the ID in the request with `order-200` belonging to Bob and the API still returns the data, the endpoint has a BOLA vulnerability. Alice is logged in and allowed to call the view-order function, but that does not grant permission to view every order in the system.

In API Security design, authorization must be enforced per endpoint, per data object, and per business flow. BOLA is one of the most critical vulnerabilities at the object boundary: every request must verify whether the caller is permitted to perform the exact action on the exact record in the current context.

## 1. What Is BOLA and Why Does It Happen?

APIs commonly use identifiers to reference resources. Identifiers may be sequential numbers, UUIDs, order codes, slugs, filenames, object storage keys, or global IDs in GraphQL. Clients can send identifiers via:

- Path parameters, for example `GET /api/orders/{orderId}`.
- Query parameters, for example `GET /api/invoices?customerId=...`.
- Request bodies, for example `POST /api/orders/{orderId}/cancel` or `PATCH /api/profile`.
- Headers, cookies, nested fields, or lists of IDs in batch requests.
- Indirect references such as `attachmentId`, `accountId`, `projectId`, `documentKey`, or `parentId`.

BOLA occurs when an API relies on an identifier supplied by the client without checking permissions on the corresponding object. An attacker does not need to crack passwords or compromise an administrator account; a valid low-privilege account can still access other users' data if the endpoint performs insufficient checks.

Common causes include:

1. The controller only checks that the user is logged in, then calls `findById(id)` and returns the record.
2. The system checks permissions on the UI or gateway, but the backend does not re-check them on the object.
3. The API trusts `ownerId`, `tenantId`, `customerId`, or roles sent by the client.
4. Read endpoints are protected, while update, delete, file download, export, or bulk operation endpoints are overlooked.
5. Relationships between objects are not verified—for example, an `invoiceId` exists but does not belong to the `accountId` in the URL.
6. An internal call path or background job bypasses the policy enforced by the public endpoint.

## 2. Distinguishing BOLA from Authentication and Other Authorization Flaws

Authentication and authorization answer different questions:

| Control | Question | Example |
| --- | --- | --- |
| Authentication | Who is calling the API? | A valid access token representing Alice. |
| Function-level authorization | Is Alice allowed to invoke this function? | Alice has scope `orders:read`. |
| Object-level authorization | Is Alice allowed to read this specific order? | The order belongs to Alice, or Alice has appropriate support permissions. |
| Property-level authorization | Is Alice allowed to view or modify each field? | Alice may update the shipping address but must not change `totalPrice` or `ownerId`. |

BOLA focuses on permissions over an object. It is often mentioned alongside IDOR (Insecure Direct Object Reference), because both commonly manifest by swapping an object reference to access unauthorized data. In practice, IDOR describes the insecure direct reference pattern; BOLA emphasizes missing object-level authorization checks in APIs.

BOLA also differs from Broken Function Level Authorization (BFLA). If Alice can invoke the administrative endpoint `DELETE /api/users/{id}` despite lacking permission to use administrative functions, that is a function-level authorization issue. If Alice is permitted to delete certain documents but can change `documentId` to delete Bob's document, that is BOLA. A single request can suffer from both flaws if the system fails to check both the function and the object.

## 3. Object Permission Model

An object authorization decision should consider at least four factors:

- **Subject:** the authenticated user or client, tenant, roles, permissions, and trusted ownership relationships.
- **Action:** read, create, update, delete, share, download, refund, or state transition.
- **Resource:** the specific record, its owning tenant, owner, status, and sensitivity level.
- **Context:** time, workflow state, membership relationship, access purpose, or business conditions.

Example with an order:

| Subject | Action | Resource | Illustrative Outcome |
| --- | --- | --- | --- |
| Alice | Read | Alice's order in tenant A | Allow if `orders:read` permission is present. |
| Alice | Read | Bob's order in tenant A | Deny if Alice has no permission to read on behalf of others. |
| Alice | Read | Order in tenant B | Deny due to tenant mismatch. |
| Support agent | Read | Order in an assigned tenant | Allow if support permission and appropriate scope relationship exist. |
| Alice | Change address | Delivered order | Deny if business state does not allow modification. |
| Alice | Change owner | Alice's order | Deny if ownership transfer function is not granted. |

You should not rely on a simplistic rule like "logged-in users can read" or "having role `CUSTOMER` grants access to all orders." Decisions must evaluate the specific object and the specific action.

### 3.1. Ownership, Tenant, and Sharing Relationships

Object permissions can be based on direct ownership, organization membership, project role, shared permissions, or business relationships. Not every resource has a single `ownerId`.

For example, a document may be shared with a project group; group members can read it, while only the creator or project administrator can delete it. An invoice may belong to a corporate account and only accountants in the correct tenant can view it. Policies should define these relationships clearly and verify them from trusted data sources.

For multi-tenant systems, tenant isolation is the foundational boundary. Object queries should be scoped to the authenticated principal's tenant. If a role is permitted to access multiple tenants, the tenant scope must come from granted and verified permissions, not from an arbitrary `tenantId` in the request.

### 3.2. Action- and State-Dependent Permissions

A user may be allowed to read an object but not update it; update certain fields but not delete it; or modify it only when the object is in a particular state. Therefore, object-level checks must be tied to the action and state transition.

For example, a buyer can change the address while an order is in `CREATED` or `PROCESSING`, but not after it has been `SHIPPED`. A support agent can view orders within their assigned scope but cannot issue a refund without the `payments:refund` permission.

## 4. Example of BOLA in an API

Suppose an API exposes the endpoint:

```http
GET /api/orders/7b6d8f6e-ff2b-4c13-8b8c-61c8f3f1d002
Authorization: Bearer <alice-access-token>
```

Alice is allowed to read the order whose ID ends with `...0001`. If the API is implemented as follows, a request that swaps the ID can read Bob's order:

```java
@GetMapping("/orders/{id}")
public Order getOrder(@PathVariable UUID id) {
    return orderRepository.findById(id)
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
}
```

This code only checks whether the record exists. It does not know who is calling, which tenant owns the order, or whether the caller has read permission.

A safer implementation extracts the authenticated principal, scopes the query by tenant, and enforces object-level authorization:

```java
@GetMapping("/orders/{id}")
@PreAuthorize("hasAuthority('SCOPE_orders:read')")
public OrderView getOrder(
        @PathVariable UUID id,
        @AuthenticationPrincipal Jwt jwt) {
    ApiPrincipal principal = principalMapper.from(jwt);
    return orderService.getVisibleOrder(id, principal);
}

@Transactional(readOnly = true)
public OrderView getVisibleOrder(UUID orderId, ApiPrincipal actor) {
    Order order = orderRepository.findByIdAndTenantId(
            orderId, actor.tenantId())
        .orElseThrow(OrderNotFoundException::new);

    if (!orderPolicy.canRead(actor, order)) {
        throw new OrderNotFoundException();
    }

    return orderMapper.toView(order);
}
```

This example assumes `ApiPrincipal` is constructed from the authenticated identity and `tenantId` is not taken from the request body. `findByIdAndTenantId` restricts data within the tenant; `orderPolicy.canRead` further checks ownership, membership, or appropriate permissions. In the controller, `@PreAuthorize` checks function-level permission; the check inside the service protects the object when the same business logic is invoked from another endpoint or an internal component.

The repository can use a conditional query:

```java
public interface OrderRepository extends JpaRepository<Order, UUID> {
    Optional<Order> findByIdAndTenantId(UUID id, UUID tenantId);
}
```

If policy allows support staff to read all orders in an assigned tenant, `orderPolicy` must verify the specific permission and tenant scope. Do not bypass the tenant constraint simply because the caller has a generic role like `SUPPORT`.

### 4.1. Creating Objects: Deriving Owner from Identity

BOLA can start as early as resource creation if the client is allowed to choose the owner or tenant. For example, the API receives:

```json
{
  "tenantId": "tenant-b",
  "ownerId": "user-bob",
  "description": "New order"
}
```

If an endpoint lets Alice create orders in tenant A but trusts those two fields, Alice can create an object on behalf of Bob or another tenant. The server should derive owner and tenant from the principal or from an authorized delegation workflow:

```java
public Order createOrder(CreateOrderRequest request, ApiPrincipal actor) {
    Order order = Order.create(
        actor.tenantId(),
        actor.userId(),
        request.description()
    );
    return orderRepository.save(order);
}
```

The order creation DTO should contain only fields the caller is permitted to supply. If the business logic supports creating orders on behalf of someone else, that must be a separate action with explicit permissions, auditing, and object relationship validation.

## 5. Protecting Different Operations on the Same Object

Checking read permission does not automatically protect updates, deletes, or special actions. Each action requires its own authorization decision.

| Operation | Required Checks |
| --- | --- |
| Read | Can the caller view this object? Do any attributes need to be masked? |
| Update | Is the caller allowed to modify the object and the submitted fields? Does the current state allow modification? |
| Delete | Is the caller allowed to delete the object? Are there dependent relationships or state restrictions? |
| Download | Is the caller allowed to access the file attached to the object? Does the download URL have an appropriate expiration and scope? |
| Share | Is the caller allowed to share the object, with whom, and at what permission level? |
| Export/Search | Is every object in the results within the caller's access scope? |
| Bulk action | Is every ID in the list checked and processed according to policy? |

### 5.1. Update and Mass Assignment

Update endpoints often suffer from both BOLA and Broken Object Property Level Authorization (BOPLA) if they bind directly to entities from client input. For example, Alice is allowed to change the shipping address but must not change `ownerId`, `tenantId`, `totalPrice`, or `status`.

Use a field-restricted request DTO, load the object within the tenant scope, verify update permission, and apply the state transition in the domain:

```java
public record ChangeAddressRequest(
    @NotBlank @Size(max = 200) String address
) {}

@Transactional
public OrderView changeAddress(
        UUID orderId,
        ChangeAddressRequest request,
        ApiPrincipal actor) {

    Order order = orderRepository.findByIdAndTenantId(
            orderId, actor.tenantId())
        .orElseThrow(OrderNotFoundException::new);

    if (!orderPolicy.canChangeAddress(actor, order)) {
        throw new OrderNotFoundException();
    }

    order.changeShippingAddress(request.address());
    return orderMapper.toView(order);
}
```

The domain method `changeShippingAddress` should validate allowed states or invoke the corresponding business policy. Do not bind the entire request onto the entity and do not allow clients to set administrative fields.

### 5.2. Bulk Operations

An endpoint such as `POST /api/orders/archive` might accept a list of hundreds of IDs. Checking only that the caller is allowed to use the archive function is insufficient. The server must verify permissions on every order, bound the number of items, and define the behavior when the list contains both permitted and unpermitted objects.

You may choose atomic processing (all succeed or all fail) or partial results, but the contract must clearly specify the behavior. Do not return information that helps attackers enumerate unauthorized object IDs. Avoid querying by ID without a tenant or policy scope.

### 5.3. Files, Exports, and Object Storage

Filenames or storage keys are also object references. Users must not be allowed to download `https://storage/.../tenant-b/private.pdf` simply because they know the path. The backend must verify permissions on the record linked to the file before generating a signed URL or streaming data.

Signed URLs should have a short lifetime, be restricted to the exact object and exact operation (read or write), be revocable through an appropriate mechanism, and not be written to public logs. If a user's permissions are revoked, the system must consider the remaining lifetime of previously issued URLs.

## 6. Measures to Prevent BOLA

### 6.1. Server-Side Authorization on Every Request

Every endpoint that accepts or derives an object reference must perform server-side authorization. Checks must run across all access paths: REST controllers, GraphQL resolvers, gRPC handlers, message consumers, scheduled jobs, and internal service methods. Hiding buttons on the frontend or checking at an API gateway cannot replace enforcement in the service that owns the data.

### 6.2. Use Trusted Principal and Resource Data

Identity must come from verified credentials. Tenant, owner, membership, and object state must come from trusted server-side data sources. Never use client-supplied `userId`, `tenantId`, `ownerId`, roles, or permissions as the basis for granting access.

### 6.3. Scope Queries at the Repository Layer

In multi-tenant systems, prefer queries scoped by tenant or permission boundaries right at the repository/database layer. For example, `findByIdAndTenantId` reduces the risk of accidentally loading cross-tenant objects. For complex permissions, combine scoped queries with explicit policy checks.

Do not rely on hard-to-guess UUIDs instead of authorization. Random IDs only reduce guessing; IDs can appear in logs, emails, URLs, browser history, responses, or shared data. Anyone holding an ID must still pass authorization checks.

### 6.4. Enforce Consistently Across All Endpoints and Nested Relationships

If an API exposes `/projects/{projectId}/documents/{documentId}`, verify that the document truly belongs to the specified project and that the caller has permission over that relationship. Do not verify `projectId` and then load `documentId` independently. Likewise, `accountId` and `invoiceId` in the same request must have a valid relationship.

Review less-used endpoints as well, such as export, download, bulk update, history, attachment, search, report, and GraphQL node lookups. These endpoints often use different repositories or services than the primary path.

### 6.5. Protect Caches and Asynchronous Jobs

Caching responses solely by URL can serve Alice's data to Bob if the content depends on identity or tenant. Cache keys must include the appropriate security scope, or sensitive shared data must not be cached. Always check permissions before serving cached data; ETags and conditional requests must not bypass authorization.

When creating a background job, store the necessary trusted context and clearly define on whose behalf the job runs. At execution time, you may need to re-verify permissions and object state because membership or access rights might have been revoked after enqueueing. Do not treat an ID passed in a message as proof of permission.

### 6.6. Fail Closed and Handle Errors Consistently

If the principal cannot be determined, the policy cannot be loaded, required attributes are missing, or ownership cannot be verified, the sensitive operation must be denied. Do not allow access merely because an authorization service times out or permission data is missing.

You may return `403 Forbidden` when you want to indicate that the object exists but the caller lacks permission. You may return `404 Not Found` to conceal the object's existence, especially for private or cross-tenant resources. Choose an appropriate policy and apply it consistently to avoid creating an ID enumeration side channel.

## 7. Testing for BOLA

Testing should use at least two users and, for multi-tenant systems, at least two tenants. Create objects with clear ownership relationships to test swapping IDs in every possible location.

Suppose there are three principals:

- Alice belongs to tenant A and owns `order-A1`.
- Bob belongs to tenant A and owns `order-A2`.
- Carol belongs to tenant B and owns `order-B1`.

Example test matrix:

| Caller | Request | Expected Result |
| --- | --- | --- |
| Alice | Read `order-A1` | Allow. |
| Alice | Read `order-A2` | Deny if Alice has no permission to read Bob's order. |
| Alice | Read `order-B1` | Deny due to tenant mismatch. |
| Alice | Update address of `order-A2` | Deny; data remains unchanged. |
| Alice | Delete `order-A2` | Deny; object still exists. |
| Alice | Download file attached to `order-B1` | Deny; no signed URL issued. |
| Support A | Read `order-A2` | Allow if granted permission to read all orders in tenant A. |
| Support A | Read `order-B1` | Deny if lacking tenant B scope. |
| Alice | Send `ownerId=Bob` when creating an order | Server still assigns Alice as owner or rejects the disallowed field. |

### 7.1. Automated API-Level Testing

An integration test can demonstrate checking object ownership:

```java
@Test
void userCannotReadAnotherUsersOrder() throws Exception {
    UUID bobsOrderId = orderFixture.createOrder(
        tenantA, bobUserId);

    mockMvc.perform(get("/api/orders/{id}", bobsOrderId)
            .with(jwt().jwt(jwt -> jwt
                .subject(aliceUserId.toString())
                .claim("tenant_id", tenantA.toString()))
                .authorities(new SimpleGrantedAuthority("SCOPE_orders:read"))))
        .andExpect(status().isNotFound());
}
```

This is an illustrative example using Spring Security MockMvc; the fixture must create an object owned by Bob and the test JWT represents authenticated Alice. The controller converts the verified JWT into an internal principal via `principalMapper`. The test must also verify that there are no side effects and the response contains none of Bob's data. In a real project, test JWT configuration, claim mapping, and fixtures must match the application.

### 7.2. Verify Both Side Effects and Bypass Paths

For updates and deletes, checking the status code alone is not enough. Re-read the database to ensure the object was neither modified nor deleted. For bulk actions, verify each object. For signed URLs, verify that no URL is issued for unauthorized objects.

Tests should cover both calling through the gateway and calling the service directly in a test environment if the architecture permits. This helps catch cases where the gateway checks permissions while the backend blindly trusts insecure internal requests. Tests do not need random IDs; easily recognizable IDs help clearly verify that the API does not rely on identifier unpredictability.

## 8. Monitoring and Responding to BOLA Detection

Security logs should record the route template, action, subject ID in an appropriate format, tenant, resource ID, allow/deny decision, policy version, and correlation ID. Do not log access tokens, passwords, or raw sensitive payloads.

Signals worth monitoring:

- One principal trying many consecutive IDs or accessing multiple objects outside their scope.
- An unusual spike in `403` or `404` rates on an endpoint that accepts object IDs.
- An account reading or downloading files from multiple tenants within a short period.
- Bulk requests containing many IDs unrelated to the principal.
- A sudden surge in access to an object after an ID appears in a response, email, or log.

When BOLA is suspected, identify the affected objects and tenants, timeframe, principal, action, and data that was read or modified. Revoke affected sessions/tokens or permissions as needed; inspect signed URLs, caches, and background jobs; assess accessed data; fix the policy; and add regression tests. Incident handling must preserve audit evidence according to organizational procedures.

## 9. BOLA-Resistant Endpoint Design Checklist

- [ ] Does the endpoint accept or derive an object ID, file key, parent ID, or list of IDs?
- [ ] Is the principal derived from verified credentials, without taking tenant/owner from untrusted input?
- [ ] Are permissions checked per action on each object and business state?
- [ ] Are nested relationships such as project-document or account-invoice verified?
- [ ] Do repositories/queries restrict data by tenant or appropriate permission scope?
- [ ] Are read, update, delete, download, share, export, search, and bulk actions all protected?
- [ ] Do DTOs allow modifying only the fields the caller is permitted to update?
- [ ] Do caches, signed URLs, and background jobs preserve the proper permission scope?
- [ ] When policies or permission data are unavailable, is the operation safely denied?
- [ ] Are there cross-user/cross-tenant tests covering both responses and side effects?
- [ ] Can logs and alerts detect object enumeration without exposing sensitive data?

BOLA is not fixed by making IDs hard to guess or merely requiring login. The API must verify the authenticated subject's permission on the exact object, exact action, and exact context on the server side. When this rule is applied consistently across every endpoint and data-processing path, changing an object ID will not let a caller exceed their granted scope.
