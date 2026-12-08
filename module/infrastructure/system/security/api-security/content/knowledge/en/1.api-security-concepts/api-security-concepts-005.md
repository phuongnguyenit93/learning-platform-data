# Every endpoint, method, and object is an attack surface

An API can use HTTPS, authenticate users with tokens, and still expose data or allow unauthorized actions. The root cause often lies in checking only whether the caller is logged in, without adequately verifying **which endpoint** they may call, using **which HTTP method**, and operating on **which object and properties**.

In API Security, every request must be viewed as a combination of path, method, identity, input data, referenced object, and business state. Each component can become an attack vector. Security design must therefore address each endpoint, operation, and object individually; HTTPS and login are only initial protective layers.

## 1. Viewing the attack surface across three layers

### Endpoint: what capability is the API exposing?

An endpoint is an entry point to a system capability, typically identified by path and API version, such as:

```http
GET /api/v1/orders
GET /api/v1/orders/{orderId}
POST /api/v1/orders
GET /api/v1/admin/users
POST /api/v1/files/import
```

Each endpoint can expose a distinct capability: listing records, reading details, creating orders, looking up users, or importing files. Public endpoints, internal endpoints, admin endpoints, webhooks, callbacks, health checks, and documentation endpoints must all be inventoried. Even an endpoint rarely invoked by the primary UI can be called directly as long as it remains deployed and reachable.

Do not inventory only the paths called by the frontend. Audit legacy API versions, mobile app routes, partner APIs, experimental endpoints, admin functions, and routes enabled by environment configuration. A forgotten endpoint remains an attack surface as long as the server serves it.

### HTTP method: what action is the caller permitted to take?

The same path can support multiple actions. For example:

| Request | Meaning | Risk to control |
|---|---|---|
| `GET /orders/{id}` | Read order | Exposing another user's or another tenant's order |
| `PATCH /orders/{id}` | Partial update | Modifying disallowed properties such as `ownerId`, `status`, or `total` |
| `DELETE /orders/{id}` | Delete order | Regular users deleting data or deleting unintended out-of-scope objects |
| `POST /orders` | Create order | Tampering with price, owner, status, or creating orders in bulk |

Enforcing permissions solely at the path level is insufficient. Permission to read an order does not imply permission to edit or delete it. Similarly, permission to update a personal profile does not automatically grant permission to change roles, account status, or payment details.

Common HTTP methods carry distinct security implications:

- `GET` and `HEAD` are typically read operations. They can still leak sensitive data, trigger expensive queries, or cause side effects if the application is poorly designed.
- `POST` typically creates a resource or executes an action. Verify creation permissions, allowed input fields, quantity limits, and duplicate submission handling.
- `PUT` typically replaces a resource representation; `PATCH` typically performs a partial update. Both must define explicitly which properties the caller may modify.
- `DELETE` requires verifying delete permission on the specific object, state preconditions, and cascading effects on related data.
- `OPTIONS` and `HEAD` must also be configured intentionally. CORS preflight handling or omitting a method from API documentation does not replace authorization checks on real requests.

Never treat the absence of a UI button or omission of a method from API docs as protection. The server must reject unsupported methods and enforce server-side authorization for every supported method. If the system supports method override headers or query parameters, include that mechanism when evaluating the attack surface.

### Object: what data is being accessed or modified?

An object is the specific resource targeted by a request—for instance, order `orderId=8f...`, a user profile, invoice, file, account, or organization record. Objects also have properties and relationships: owner, tenant, status, payment amount, line items, roles, and nested objects.

A user may be allowed to call `GET /orders/{orderId}` yet only for their own orders. That same user may be allowed to update a shipping address yet prohibited from altering `customerId`, `paymentStatus`, or `totalAmount`. Authorization checks must therefore cover both the specific object and each readable or writable property.

Objects are not passed solely via path parameters. They can appear in query strings, JSON bodies, headers, cookies, filenames, nested fields, or lists of IDs in a batch request. Every client-supplied object reference must be treated as untrusted input.

## 2. Authentication does not equal authorization

Authentication answers the question: **Who is sending the request?** For instance, a valid token indicates the request belongs to an authenticated account.

Authorization answers the question: **What actions is that identity allowed to perform on which resources?** A sound authorization decision typically combines at least three factors:

1. **Identity and scope:** which user, service account, tenant, or organization is calling?
2. **Function:** does that identity hold permission for actions such as `orders:read`, `orders:update`, or `users:delete`?
3. **Object and context:** does the object fall within the identity's management scope, does the current state allow the action, and are all business preconditions met?

Roles such as `USER`, `MANAGER`, or `ADMIN` can be useful, yet broad roles rarely capture per-object permissions. In multi-tenant systems, resolve the tenant from the verified identity and apply it to data queries. Never trust client-sent `tenantId`, `ownerId`, or `userId` to determine access scope.

A request should only proceed when all required conditions pass. Holding a valid token does not grant access to every endpoint; holding permission to call a function does not grant access to every object; and holding permission to edit an object does not grant permission to edit all of its properties.

## 3. Enforcing object-level authorization: preventing BOLA and IDOR

BOLA (Broken Object Level Authorization), often discussed alongside IDOR (Insecure Direct Object Reference), occurs when an application identifies the caller yet fails to verify they have permission for the requested object.

Suppose User A can view their own order:

```http
GET /api/v1/orders/1001
Authorization: Bearer <token-of-A>
```

If User A changes `1001` to `1002` and the server returns User B's order, the endpoint lacks object-level authorization. Hard-to-guess IDs, UUIDs, or encoded IDs do not fix this flaw. Attackers can obtain IDs from history, client-side logs, shared links, or other endpoints.

An error-prone implementation looks up the object first while checking only the token:

```java
// Insufficiently secure if only verifying that the caller is logged in.
Order order = orderRepository.findById(orderId)
    .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));
return orderMapper.toResponse(order);
```

Constrain queries to the caller's authorized scope. The Spring Boot example below extracts the principal from a verified JWT and queries orders by both ID and owner:

```java
@GetMapping("/api/v1/orders/{orderId}")
public OrderResponse getOrder(
        @PathVariable UUID orderId,
        @AuthenticationPrincipal Jwt jwt) {

    UUID customerId = UUID.fromString(jwt.getSubject());

    Order order = orderRepository
        .findByIdAndCustomerId(orderId, customerId)
        .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND));

    return orderMapper.toResponse(order);
}
```

`findByIdAndCustomerId` illustrates a query scoped to the owner. In multi-tenant systems, queries generally require an additional tenant filter; for administrators or support agents, a separate policy should verify role, scope, and access purpose. Avoid adding a blanket `ADMIN` bypass that skips all constraints without explicit rules.

Apply the same principle to updates and deletions. Verify permissions before altering state, and execute checks and updates inside an appropriate transaction so permissions or object state cannot shift between steps. For batch operations, validate every object in the ID list; never assume permission on one element implies permission on the whole list.

## 4. Enforcing function-level authorization: preventing BFLA

BFLA (Broken Function Level Authorization) occurs when a user can invoke functionality beyond their granted privileges. For example, a regular account successfully calls `DELETE /api/v1/users/{id}` or accesses `GET /api/v1/admin/reports` even though the UI does not expose those features.

Every endpoint and method must be bound to specific functional permissions. In Spring Security, you can enforce rules at the HTTP layer or via annotations on services/controllers depending on architecture:

```java
@PreAuthorize("hasAuthority('users:delete')")
@DeleteMapping("/api/v1/users/{userId}")
public void deleteUser(@PathVariable UUID userId) {
    userService.deleteUser(userId);
}
```

This snippet demonstrates function-level permission checking. The service still needs to verify whether the caller is allowed to delete that **specific userId**, along with business rules such as preventing deletion of the last admin account. Function-level and object-level permissions solve different questions and usually both must exist.

Audit every HTTP method on an endpoint. For example, `orders:read` must not accidentally permit `PATCH` or `DELETE`; `users:read` must not substitute for `users:export`. Where scoped permissions exist, clearly distinguish viewing a single record, listing records within an organization, exporting data, and global administration.

## 5. Protecting properties: preventing BOPLA and mass assignment

BOPLA (Broken Object Property Level Authorization) occurs when an application fails to properly control which properties a caller may read or write. A common form is mass assignment: the application binds client JSON directly to an entity or domain object, allowing clients to inject unexpected fields.

For example, a normal profile update request should only permit changing the display name:

```http
PATCH /api/v1/profile
Content-Type: application/json

{
  "displayName": "An Nguyen",
  "role": "ADMIN",
  "enabled": true
}
```

If the controller binds JSON directly into a `User` entity, `role` or `enabled` could be modified unintentionally. A safer approach uses a DTO containing only permitted input fields:

```java
public record UpdateProfileRequest(
    @NotBlank
    @Size(max = 80)
    String displayName
) {}
```

```java
@PatchMapping("/api/v1/profile")
public ProfileResponse updateProfile(
        @Valid @RequestBody UpdateProfileRequest request,
        @AuthenticationPrincipal Jwt jwt) {

    UUID userId = UUID.fromString(jwt.getSubject());
    User user = userService.updateDisplayName(userId, request.displayName());
    return profileMapper.toResponse(user);
}
```

The service updates only the permitted property after resolving the user from the verified identity. Sensitive properties such as `role`, `ownerId`, `tenantId`, `balance`, `price`, `status`, and `isVerified` need dedicated business flows, dedicated permission checks, or system-only assignment.

Property control on **reads** is just as important as on writes. Do not return an entire entity simply because the caller is allowed to view the object. Use response DTOs or projections to expose only necessary fields. For instance, a buyer may view an order's status without needing internal notes, full payment metadata, or the handling staff member's personal details.

For nested objects, validate every reference and property. An order update request might contain `shippingAddress`, `items`, `discountCode`, and `paymentMethod`; permission to update the address does not automatically grant permission to modify item prices or order ownership.

## 6. Input validation and SSRF controls

Paths, query strings, headers, cookies, JSON bodies, multipart forms, and file contents can all be externally controlled. Validation must check both format and semantics:

- Data types, lengths, value ranges, formats, and element count limits.
- Whether IDs exist and referenced objects fall within permitted access scope.
- Whether current state permits transitioning to a new state.
- Whether prices, quantities, currencies, timestamps, and calculated values obey business rules.
- Whether Content-Type, file size, actual file format, and uploaded content are appropriate.

Validation does not replace authorization. A properly formatted `orderId` can still belong to another user; a valid `role` value can still be a privilege the user is not allowed to assign.

Pay special attention to endpoints accepting URLs to fetch images, import data, verify webhooks, or generate previews. If the server connects to client-supplied URLs itself, that feature can become SSRF (Server-Side Request Forgery). Attackers may try to force the server to reach internal addresses, admin services, or cloud infrastructure metadata endpoints.

To reduce SSRF risk:

1. Prefer an allowlist of approved destination hosts or services rather than accepting arbitrary URLs.
2. Allow only required schemes, typically `https`; reject schemes that serve no business purpose.
3. Resolve DNS and inspect destination IP addresses, blocking loopback, private, link-local, and sensitive infrastructure ranges per deployment policy.
4. Re-verify destinations after redirects and handle DNS changes carefully so you do not validate one IP and connect to another.
5. Enforce timeouts, response size limits, and redirect caps; restrict the service's outbound network permissions.

Do not rely solely on URL string checks. Validation must apply to the actual network address the server connects to.

## 7. Preventing resource abuse and bulk requests

Even a properly authorized endpoint can be abused to exhaust CPU, memory, database connections, bandwidth, or external service costs. Commonly overlooked areas include:

- List APIs allowing huge `limit` values or unbounded pagination.
- Filters, searches, sorting, or nested queries generating prohibitively expensive database queries.
- File-processing endpoints allowing oversized uploads or unbounded archive decompression.
- Batch APIs accepting thousands of IDs and executing heavy operations in a single request.
- OTP, email, SMS, report generation, or third-party API calls being triggered repeatedly.
- Requests holding connections open too long, spawning excessive concurrent tasks, or triggering catastrophic regular expressions.

Enforce limits per resource dimension: request size, element count, maximum page size, timeouts, query depth, concurrency caps, quotas, and rate limits. Rate limits should consider identity, tenant, endpoint, and source address; limiting solely by IP can impact legitimate users behind shared NAT, while limiting solely by account misses unauthenticated requests.

For payment creation, order placement, or retryable actions, design idempotency keys and duplicate-prevention rules. Idempotency makes retries safe but does not replace rate limits or authorization checks. Define key retention duration, key scope, and behavior when the same key arrives with a different payload.

## 8. Protecting business flows, not just isolated requests

Attackers can send individually valid requests in unexpected sequences to break workflows. For example:

1. Creating an order with a large quantity.
2. Sending a request to alter prices or promo codes after the total was calculated.
3. Calling a payment confirmation endpoint without valid payment proof.
4. Replaying refund requests repeatedly or concurrently across multiple sessions.

Each individual request might pass basic validation, yet the sequence produces an invalid outcome. Model valid states and state transitions on the server. For example, an order may only transition from `PENDING_PAYMENT` to `PAID` after verifying payment gateway confirmation; never accept `status: "PAID"` from a generic client update request.

Critical rules belong in the service/domain layer and within appropriate database transactions. For inventory, account balances, coupons, and refunds, handle concurrency contention so two requests cannot consume the same resource or execute an action twice. For webhooks, verify signatures, sender identity, timestamps, and replay protections per the provider's protocol.

## 9. Protecting data in requests, responses, and logs

HTTPS protects data on the wire, yet does not stop an API from returning the wrong data to an authenticated caller. Every response must adhere to returning only the data needed for the task and recipient. Watch out for personal data, tokens, secret keys, payment details, internal data, and technical fields that should not be exposed.

Never log access tokens, passwords, API keys, or full sensitive payloads. Diagnostic logs should capture necessary facts such as request ID, route template, appropriate identity/tenant identifiers, action, authorization outcome, and error code. If object IDs or inputs must be logged, apply masking, truncation, and retention policies.

Error messages must also be controlled. Never return stack traces, SQL queries, internal paths, or system configurations to clients. You can return `403 Forbidden` when an authenticated caller lacks permission, or `404 Not Found` when policy requires concealing object existence; what matters is consistent enforcement and ensuring error content never inadvertently confirms sensitive data.

## 10. Building an endpoint–method–object matrix

A practical way to turn these principles into action is building a security matrix for your API. For example:

| Endpoint | Method | Object/property | Who is permitted? | Required checks |
|---|---|---|---|---|
| `/orders/{id}` | `GET` | Order, address, status | Order owner; support staff within scope | Read function permission, owner/tenant, allowed response fields |
| `/orders/{id}` | `PATCH` | Shipping address | Order owner while order remains editable | Update permission, owner/tenant, status, DTO allowlist |
| `/orders/{id}` | `DELETE` | Order | Role authorized by policy | Delete permission, owner/tenant, business preconditions, cascading effects |
| `/admin/users/{id}` | `DELETE` | User account | Authorized administrator | Function permission, admin scope, special-account safeguards |
| `/files/import` | `POST` | Uploaded file and imported data | User with import permission in tenant | Function permission, file type/size, content checks, and resource limits |
| `/previews` | `POST` | URL fetched by server | Role permitted to use preview feature | Function permission, destination allowlist, DNS/IP check, timeout, and response limits |

For each row, document identity source, tenant scope, readable/writable properties, state preconditions, resource limits, and permitted response fields. Update the matrix whenever new endpoints, methods, fields, or business flows are added.

## 11. Layered security testing

Testing must not merely verify that valid requests return `200 OK`. Test denied scenarios and combinations of identity–method–object–property.

| Layer | Recommended test cases |
|---|---|
| Endpoint | Unauthenticated caller hitting login-protected endpoints; regular user calling admin endpoints; legacy or internal routes still reachable |
| Method | Same endpoint with `GET`, `POST`, `PATCH`, `DELETE`; unsupported methods; method override if enabled |
| Object | User A reading, modifying, and deleting User B's object; accessing objects in another tenant; sending ID lists mixing authorized and unauthorized objects |
| Property | Injecting `role`, `ownerId`, `tenantId`, `status`, `balance`; attempting to read internal fields in responses; attempting to update nested objects |
| Validation/SSRF | Malformed IDs, out-of-bounds inputs, URLs pointing to internal addresses, redirects to blocked targets, oversized or slow responses |
| Resources | Huge page sizes, large batches, oversized uploads, repeated calls to expensive endpoints, concurrent requests and retries |
| Business flow | Skipping steps, reordering state transitions, replaying payments/refunds, reusing discount codes, concurrent updates |

Automate tests for key authorization rules, especially object-level and property-level permissions. Set up test fixtures with two users across two tenants, multiple roles, and objects in varied states. Assert on response bodies, mutated record counts, and side effects; a request returning `403` that still writes data is a critical security bug.

When adding a new endpoint or method, require reviewing the permission matrix and adding corresponding tests during pull request review. Dynamic testing, fuzzing, and configuration audits complement application tests, though they do not replace defining accurate business policies.

## 12. Monitoring and responding to API abuse

Monitoring should detect indicators such as an account probing many object IDs, repeated denied requests on admin endpoints, unusual traffic spikes, large batches, excessive payment retries, or services repeatedly reaching out to non-policy network targets. Depending on sensitivity, alert by user, tenant, route template, and action type.

Combine structured logs, metrics, traces, and audit events for critical actions. Include request/correlation IDs to trace steps across a flow; protect logs from unauthorized access and keep secrets out of observability data. When anomalies occur, operational runbooks should support throttling traffic, revoking credentials, disabling features, or isolating services.

## 13. Checklist for designing or reviewing an API

- [ ] Endpoints are inventoried, serve a clear purpose, and no unused test routes or legacy versions remain exposed.
- [ ] Each supported HTTP method has explicit functional permissions and well-defined behavior.
- [ ] Identity and tenant are derived from trusted authentication context, never from client-asserted IDs.
- [ ] Every object is checked for access permissions by owner, tenant, relationship, and business context.
- [ ] Input DTOs allowlist editable properties; responses return only readable properties.
- [ ] Paths, queries, headers, bodies, files, and external URLs are validated for type, range, and semantics.
- [ ] Endpoints capable of server-side URL fetching enforce anti-SSRF controls and outbound connection restrictions.
- [ ] Request size, pagination, batch size, upload size, processing duration, concurrency, and rate limits are enforced.
- [ ] Business flows control state transitions, retries, replays, and concurrent contention.
- [ ] Tests cover valid access as well as cross-user/cross-tenant access, disallowed methods, forbidden properties, and resource abuse.
- [ ] Logs, metrics, and audit events suffice for incident detection without exposing secrets or sensitive data.

## Conclusion

Every endpoint exposes a capability, every HTTP method defines an action, and every object and property defines the data that action affects. API Security is only complete when the server verifies all three layers in the context of each request while enforcing validation, business flow integrity, resource limits, and output minimization. HTTPS protects data in transit and authentication identifies the caller; fine-grained authorization policies decide what that caller may do on which resources.
