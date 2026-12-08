# Checking Permissions on Every Object ID from the Request

An API can authenticate users completely accurately and still leak data if a user swaps an object ID in a request. For example, customer A logs in validly and calls `GET /api/orders/1001`. When changing the ID to `1002`, the API returns customer B's order because it only checks that the token is valid without checking permissions on the requested order. This is **Broken Object Level Authorization (BOLA)**, often referred to as **IDOR** when manifested through direct object references.

In API Security, every object ID sent by a client must be treated as a request to access a specific object. The server must verify that the caller is permitted to perform the exact action on that exact object in the current context. Having an unpredictable UUID, a logged-in user, a permission annotation on the endpoint, or HTTPS in transit does not replace this check.

After this lesson, the reader will be able to:

- Identify BOLA/IDOR when an API receives object IDs from path, query, body, nested resources, or batch requests.
- Distinguish function-level permissions from object-level permissions.
- Build authorization decisions based on the caller, action, object, and context.
- Scope data queries by tenant, owner, or authorized relationship.
- Enforce permissions consistently for read, update, delete, search, file download, and asynchronous processing.
- Design tests to detect cross-user access, cross-tenant access, and ID tampering cases.

## 1. What Problem Does Object Authorization Solve?

An object is a data entity managed or referenced by an API, such as an order, profile, invoice, document, shipping address, attachment, or transaction. An object ID is the identifier the server uses to locate that object. The ID may be a sequential integer, a UUID, a business code, or an externally issued string.

When a request contains an ID, the API typically performs two distinct steps:

1. Identify which object the client wants to act upon.
2. Decide whether the caller is allowed to perform the action on that object.

The flaw occurs when the application handles the first step well but skips or misimplements the second step. For example, a controller calls `orderRepository.findById(id)` and immediately returns the data to any logged-in user. The caller can swap the ID to access someone else's data.

### 1.1. BOLA and IDOR

**BOLA** is an object-level access control flaw: a caller can access an object that policy forbids. The flaw can occur during read, update, delete, download, or action triggers on the object.

**IDOR (Insecure Direct Object Reference)** describes an error-prone implementation pattern: the application uses a direct reference such as an ID in the URL or request to load an object without checking the corresponding permissions. IDOR is often a manifestation of BOLA; swapping an ID is not the only condition for BOLA, because the flaw can also occur via reference codes, natural keys, filenames, or nested relationships.

Example:

```http
GET /api/invoices/INV-2026-0018
Authorization: Bearer <token-of-customer-A>
```

If invoice `INV-2026-0018` belongs to customer B and the API still returns the data to customer A, token authentication succeeded but object authorization failed.

### 1.2. Distinguishing from Function-Level Authorization

Broken Function Level Authorization (BFLA) occurs when a caller invokes a function that their role or permissions do not allow—for example, a customer calling the admin endpoint `GET /api/admin/users`.

BOLA occurs when a caller is allowed to use the function but is not allowed to act on the specific object—for example, a customer has the `order:read` permission but may only read their own orders. A single endpoint can suffer from both flaws at once.

| Check Layer | Question | Example |
|---|---|---|
| Authentication | Who is calling? | Is the token valid and belonging to user A? |
| Function permission | Is the caller allowed to use this action? | Does user A have `order:read`? |
| Object permission | Does the caller have permission on this object? | Is order 1002 within A's scope? |
| Property permission | Which fields can the caller read or modify? | Can A view the shipping address or edit notes? |
| Business rules | Is the action valid in the current state? | Can a delivered order still be cancelled? |

These check layers complement one another. Having `order:read` does not imply permission to read every order; having permission on an order does not imply permission to modify every field or perform every action on it.

## 2. Identifying Where Object IDs Can Come From

It is not only path parameter IDs that require checking. Any value used to look up, select, or affect an object can become an attack vector.

| Location in Request | Example | What Must Be Verified |
|---|---|---|
| Path parameter | `/orders/1002` | Does the caller have permission on order 1002? |
| Query parameter | `/documents?folderId=F-8` | Does the caller have permission to view folder F-8? |
| Request body | `{"invoiceId":"I-9"}` | Does the caller have permission to act on invoice I-9? |
| Nested resource | `/users/17/orders/1002` | Does order 1002 truly belong to user 17, and does the caller have permission over that relationship? |
| Client-sent header or custom claim | `X-Account-Id: A-7` | Is the value a trusted identity source, or merely a client-declared selection? |
| Batch/list | `{"ids":["1001","1002"]}` | Is every object in the list permitted to be processed? |
| GraphQL variable | `{"orderId":"1002"}` | Does the resolver verify permissions on the fetched object? |
| File key or attachment ID | `/files/FILE-92/download` | Does the caller have permission on the file and its parent resource? |

IDs in the body may be nested deeply, such as `shippingAddressId`, `ownerId`, `projectId`, `paymentMethodId`, or a `memberIds` list. Never assume a request has only one object to check.

Sequential IDs are easy to guess, but switching to UUIDs or random IDs only reduces discoverability. If someone obtains an ID from logs, emails, shared URLs, other responses, or leaks, they can still exploit the API if authorization is missing. **Unpredictable identifiers are not an access control mechanism.**

## 3. Object Authorization Decision Model

An object authorization decision should evaluate at least four components:

- **Subject:** the authenticated user or service principal, along with trusted attributes such as user ID, tenant, roles, groups, and assigned scopes.
- **Action:** the requested operation, such as `read`, `update`, `delete`, `download`, `approve`, or `refund`.
- **Resource:** the target object, object type, owner, tenant, state, and related relationships.
- **Context:** timestamp, session state, call source, assignment relationship, business state, or risk conditions to apply.

The decision can be expressed as:

```text
ALLOW if:
  subject is authenticated
  AND subject has function permission for action
  AND subject has an authorized relationship with resource
  AND resource belongs to the appropriate tenant/owner scope
  AND context and business state satisfy the policy
Otherwise: DENY
```

For example, a customer can read an order if it belongs to their account; a support agent can read an order if it falls within their assigned group; a manager can approve an order if it belongs to their managed region and is in an approvable state. The same object may have different policies for each action and each subject.

### 3.1. Ownership

The simplest policy allows only the owner to act on the object. For instance, a document has `ownerId` equal to the caller's user ID. This condition fits personal profiles or private documents, but is insufficient for systems with sharing, teams, support agents, or managers.

Never take `ownerId` from the request body to decide who the caller is. The current owner must be read from authoritative server-side data. If users are allowed to transfer ownership, that must be a separate action with specific permissions and validation rules.

### 3.2. Tenant-Scoped Permissions

In multi-tenant systems, an object typically belongs to a tenant. Every data access query must be scoped to the principal's trusted tenant or a verified service context. Do not use a client-sent `tenantId` as proof of authorization.

For example, a user in tenant A sends `GET /api/invoices/500`. Even though invoice 500 exists in tenant B, a query scoped to tenant A must not return that object. This reduces cross-tenant access risk right at the query layer.

### 3.3. Relationship-Based Permissions

An object can be accessed via granted relationships: project member, ticket assignee, document share recipient, or regional manager. Policies must verify the current relationship in authoritative data rather than merely comparing a client-supplied ID.

For systems with rich relationships, you can combine RBAC with ABAC or use a relationship model like ReBAC. Regardless of the model, the API must maintain a consistent policy enforcement point and deny by default when permission cannot be established.

## 4. Enforcing Permissions at Object Retrieval

A safe pattern is to constrain queries by the caller's scope directly in the repository or query. Instead of loading an object solely by ID and forgetting to check permissions, query for objects the caller is allowed to see.

Illustrative example with Spring Boot and Spring Data:

```java
@GetMapping("/orders/{id}")
@PreAuthorize("hasAuthority('order:read')")
public OrderResponse getOrder(
        @PathVariable UUID id,
        @AuthenticationPrincipal ApiPrincipal principal) {

    Order order = orderRepository
            .findByIdAndTenantIdAndOwnerId(
                    id,
                    principal.tenantId(),
                    principal.userId())
            .orElseThrow(OrderNotFoundException::new);

    return orderMapper.toResponse(order);
}
```

In this example:

- `@PreAuthorize` checks the `order:read` function permission.
- `ApiPrincipal` is built from verified authentication info; `tenantId` and `userId` do not come from request body or query parameters.
- The query requires matching object ID, tenant, and owner simultaneously.
- When the object is outside the caller's scope, the repository returns nothing to the controller.

The repository method can be declared as:

```java
Optional<Order> findByIdAndTenantIdAndOwnerId(
        UUID id,
        UUID tenantId,
        UUID ownerId);
```

This is an example for an owner-only policy. If support staff or managers also have access, extend the criteria with allowed relationships—such as an `exists` check on an assignment table or an explicit query policy. Do not drop the owner condition and let every user in the same tenant view all objects if business rules forbid it.

### 4.1. When You Need to Load the Object Before Checking Policy

Some complex policies need object data to decide—for instance, checking whether an agent belongs to the ticket's assigned group or whether a manager oversees the order's region. You can load the object within the tenant scope, then invoke a policy service:

```java
@Transactional(readOnly = true)
public OrderResponse getOrder(UUID orderId, ApiPrincipal actor) {
    Order order = orderRepository
            .findByIdAndTenantId(orderId, actor.tenantId())
            .orElseThrow(OrderNotFoundException::new);

    authorizationService.requireCanReadOrder(actor, order);
    return orderMapper.toResponse(order);
}
```

`requireCanReadOrder` must verify ownership, assignment, roles, and contextual conditions according to policy. Do not return the object or partial data before the authorization decision completes. For highly sensitive data or strict tenant isolation, prefer scoped queries from the start and select only needed columns.

### 4.2. Why Enforcing at the Repository Helps

Scoped queries help prevent several common mistakes:

- A controller forgets to call the authorization service after `findById`.
- An error-handling branch or secondary response returns the object before checking permissions.
- Another tenant's data is loaded and accidentally placed into caches or logs.
- Pagination, total record counts, or filters are calculated over all data before enforcing permissions.

Query scoping does not solve every policy on its own. For permissions based on relationships or business state, express the full conditions or add a policy check. The key is that every data access path enforces the same rules.

## 5. Checking Object Authorization for Every Operation Type

GET is not the only operation at risk for BOLA. Attackers can swap IDs in PUT, PATCH, DELETE, or commands such as approve, cancel, refund, download, and share.

### 5.1. Reading Objects

For `GET /orders/{id}`, the query must be restricted by owner, tenant, or allowed relationship. The response DTO should contain only fields the caller is permitted to read. Never serialize entities directly, as entities may expose internal fields or sensitive relationships.

### 5.2. Updating Objects

For `PATCH /orders/{id}`, verify that the caller has permission to update that specific order and allow modifying only permitted properties. The request DTO should contain only fields like delivery notes; fields such as `ownerId`, `tenantId`, `total`, `approvedBy`, or `status` must not be updatable through arbitrary binding.

Example:

```java
@Transactional
public OrderResponse updateNote(
        UUID orderId,
        UpdateOrderNoteRequest request,
        ApiPrincipal actor) {

    Order order = orderRepository
            .findByIdAndTenantId(orderId, actor.tenantId())
            .orElseThrow(OrderNotFoundException::new);

    authorizationService.requireCanUpdateOrder(actor, order);
    order.changeDeliveryNote(request.deliveryNote());

    return orderMapper.toResponse(order);
}
```

In this example, function-level permissions can be checked at the controller or service; object permissions are checked via the policy service. The entity changes only through allowed business methods. If updating status, price, or ownership, design separate actions with stricter policies.

### 5.3. Deleting Objects

For `DELETE /documents/{id}`, verify delete permission on the exact document, tenant, retention status, and dependent relationships. Read or update permissions do not implicitly grant delete permission. If deletion is a soft delete, read and file download queries must also respect the deleted state.

### 5.4. Business Actions on Objects

Endpoints like `POST /orders/{id}/approve`, `POST /orders/{id}/refunds`, or `POST /tickets/{id}/assign` must check both permission on the object and permission to execute the action. For example, a user may view an order but not approve it; a manager may approve orders, but only for orders in their assigned region.

Avoid using a single generic `order:write` permission for all updates, approvals, and refunds if the impact and authorized actors differ. Model actions granularly enough so policies can make clear decisions.

## 6. Checking Object Relationships in Nested Resources

A nested endpoint can give the false impression that checking permission on the parent object is enough:

```http
GET /api/users/17/orders/1002
```

However, the server must verify all necessary conditions:

1. Does the caller have permission to access user or account 17 according to policy?
2. Does order 1002 actually belong to user 17?
3. Does the caller have permission to read order 1002 in that relationship?

If the API checks that the caller can access user 17 and then queries order 1002 independently, an attacker can mix IDs from two unrelated objects to bypass controls.

An appropriate query should check the relationship within the same query, for example:

```sql
SELECT o.*
FROM orders o
JOIN users u ON u.id = o.user_id
WHERE o.id = :orderId
  AND u.id = :userId
  AND u.tenant_id = :trustedTenantId;
```

This only illustrates the join condition; caller permissions on the user and order must still be enforced by policy. If objects have a many-to-many relationship, verify the active relationship rather than trusting a client-chosen parent ID.

The same principle applies to:

- `GET /projects/{projectId}/files/{fileId}`: the file must belong to the specified project and the caller must be allowed to read the file.
- `PATCH /teams/{teamId}/members/{memberId}`: the member must belong to that team; the caller must have member management permission.
- `GET /accounts/{accountId}/transactions/{transactionId}`: the transaction must belong to the account and the caller must be allowed to view the transaction.

## 7. Lists, Search, Batch, and Indirect Access Paths

### 7.1. Lists and Search

For `GET /orders`, the API must restrict the dataset directly in the query to the caller's scope before pagination and total calculations. Fetching all records and filtering in memory can leak total counts, produce incomplete pages, skip valid objects on later pages, or waste excessive resources.

Tenant, owner, or assignment conditions must apply consistently across:

- Lists and paginated results.
- `totalElements`, counts, aggregations, and facets.
- CSV/Excel/PDF exports.
- Filters, autocomplete, and search endpoints.
- Object-based statistics or summary dashboards.

Never let the API return a list of IDs or counts of objects the caller is not allowed to see. Metadata such as customer names, statuses, totals, or record counts can also disclose information.

### 7.2. Batch Requests

A single request can contain multiple IDs:

```json
{
  "orderIds": ["1001", "1002", "1003"]
}
```

Permissions must be checked on every object. Do not check only the first ID and then process the entire list. The API must clearly specify:

- **All-or-nothing:** if one object is invalid or unauthorized, reject the entire batch and leave no partial changes.
- **Partial result:** process each object and return per-item results without overly disclosing the existence or details of denied objects.

Limit the number of IDs, deduplicate IDs according to the contract, validate request size, and ensure each operation runs within an appropriate transaction or consistency mechanism. Batch endpoints are easy places to miss object authorization because code often iterates over multiple records.

### 7.3. GraphQL, Files, and Background Jobs

In GraphQL, resolvers must verify permissions on the objects they retrieve, including objects fetched via nested fields or DataLoaders. Being authenticated at the GraphQL context layer does not mean every resolver is authorized to return data.

For files, verify permissions on the file ID and parent resource (if any) before generating a download URL or streaming content. Time-limited signed URLs should be issued only after authorization checks; lifetime, scope, and revocation capabilities must match file sensitivity.

For asynchronous jobs, persist the verified actor, tenant, and permission scope at initiation. When the worker executes, re-verify conditions that may have changed, such as assignment, object state, or revoked permissions. The service account running the worker must not accidentally become unrestricted access to all objects. Audit logs should link the job to both the initiator and the executing service identity.

## 8. Avoiding Error-Prone Permission Checks

### 8.1. Checking Login Only

```java
@PreAuthorize("isAuthenticated()")
public OrderResponse getOrder(UUID id) {
    return orderRepository.findById(id)
            .map(orderMapper::toResponse)
            .orElseThrow(OrderNotFoundException::new);
}
```

This code only proves the caller has an authenticated identity. It does not check permissions on the requested order.

### 8.2. Trusting Client-Sent IDs or Tenant

```json
{
  "tenantId": "tenant-B",
  "ownerId": "user-B",
  "deliveryNote": "Leave at door"
}
```

Do not use these fields to determine which tenant or owner the caller belongs to. Derive subject information from the principal created after authentication; read relationship data from an authoritative database.

### 8.3. Assuming UUIDs Are Sufficiently Secure

UUIDs make IDs harder to guess than sequential integers, but they do not stop users from accessing an exposed ID. Object-level permissions must still be checked on every request.

### 8.4. Checking Only on the UI or API Gateway

Hiding buttons, locking frontend routes, or checking roles at the gateway is not enough to protect individual objects. Clients can call the API directly, gateways may not understand data relationships, and multiple endpoints may access the same object. Authorization decisions must be enforced in the application/service layer that owns the data; the gateway is an additional layer.

### 8.5. Checking Only Once in an Earlier Flow

Never assume that because a caller passed an authorization check at one endpoint, all subsequent requests are valid. Permissions can be revoked, objects can change owner, assignment, or tenant, and new requests can carry different IDs. Every access must re-check against current state and applicable policy.

## 9. Handling Access Denial and Avoiding Information Leakage

When a caller is not permitted to access an object, the API must return a consistent error without exposing sensitive data.

- `401 Unauthorized`: valid authentication credentials are missing or invalid.
- `403 Forbidden`: the caller is authenticated, but policy forbids performing the action.
- `404 Not Found`: can be used when policy requires hiding the object's existence from unauthorized callers.

Choosing between `403` and `404` should balance security policy and API experience. If using `404` to hide objects, apply it consistently across related endpoints; do not have one endpoint return `404` while another reveals existence via `403`, error messages, counts, or noticeably different processing times.

Responses should not contain owner, tenant, customer name, status, or any attribute of the denied object. Generic messages such as `Resource not found` or `Resource is unavailable` are usually safer than explaining that the object belongs to another user. Never return stack traces or internal queries.

## 10. Concurrent Updates and Execution-Time Permission Checks

Object authorization can fail if an application checks permissions, and then another process changes the owner or state before the request writes data. This is a race condition or time-of-check-to-time-of-use (TOCTOU) issue.

Example: the service verifies that agent A is assigned to ticket 88. Before A updates it, a manager reassigns the ticket to agent B. If A's request still writes without re-checking or version control, A can update the object after permission was revoked.

Ways to mitigate the risk:

- Place the relationship check and update within the same transaction using an appropriate isolation level.
- Use optimistic locking (`@Version`) or ETag/`If-Match` to detect concurrent object changes.
- For simple operations, use conditional update statements matching ID, tenant, owner/assignment, and state; verify the affected row count.
- Perform state transition validation and updates atomically in the business layer.
- For asynchronous jobs, re-verify required permission conditions at worker execution time.

Illustrative SQL for an owner-only policy and allowed update state:

```sql
UPDATE orders
SET delivery_note = :deliveryNote,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :trustedTenantId
  AND owner_id = :trustedUserId
  AND status = 'CREATED';
```

If the updated row count is 0, the object may not exist, may not belong to the caller's scope, or may no longer be in an allowed state. The API handles the outcome according to its documented `404`, `403`, or `409` policy. Do not return details on which condition failed if doing so leaks information.

## 11. Caching, Logging, and Monitoring Object Authorization

### 11.1. Caches Must Not Bypass Permission Scope

If a response depends on the user or tenant, cache keys must reflect the access scope or the cache must be configured not to share across callers. Never cache private responses under a URL-only key if the URL can be requested by users with different permissions.

Verify authorization before serving data from cache. For data with frequently changing permissions, consider invalidating cache entries when owner, tenant, assignment, or sharing state changes. Sensitive responses can use `Cache-Control: private, no-store`.

### 11.2. Auditing and Logging

For critical object accesses, record at minimum:

- Request ID and timestamp.
- Authenticated actor (appropriate internal identifier; do not log tokens).
- Requested action and object type/object ID.
- Tenant or applicable scope where relevant.
- Allow/deny decision and controlled internal reason code.
- Outcome and call source needed for investigation.

Do not log full request bodies if they contain personal data, payment details, or secrets. Audit logs must be protected against unauthorized modification/deletion and restricted to authorized personnel.

### 11.3. Signals to Monitor

Monitor patterns such as an actor probing sequential object IDs, a user accessing multiple tenants, sudden spikes in `403`/`404` rates, batch requests with many denied objects, or file downloads outside normal patterns. Alerts can be configured by actor, tenant, endpoint, and time window. A single denied access may be normal user error; repeated sequences help detect scanning.

## 12. Testing Object Authorization

Tests must prove that legitimate callers can access objects within their scope and that other callers are denied. Create at least two users across two different tenants or owners, along with objects having clear relationships.

| Scenario | Request / Operation | Expected Result |
|---|---|---|
| Owner reads own object | A reads order A | Allow |
| Another user reads A's object | B swaps ID to order A | Deny per policy |
| Same-tenant user with no relationship | C reads unassigned ticket | Deny if policy requires assignment |
| Cross-tenant access | Tenant B sends tenant A's ID | Deny; no data leaked |
| Swapping ID in body | A sends B's `invoiceId` | Deny |
| Mismatched nested ID | `/users/A/orders/order-of-B` | Deny |
| Modifying someone else's object | B PATCHes order A | Deny; data unchanged |
| Deleting out-of-scope object | B DELETEs document A | Deny; data not deleted |
| Invoking sensitive action | Read-only user calls approve/refund | Deny |
| Batch with valid and invalid IDs | A sends `[orderA, orderB]` | Follows all-or-nothing or partial contract; no unauthorized processing |
| Search/export | A searches or exports B's data | Returns no out-of-scope objects or metadata |
| Permission revoked mid-processing | Assignment changes before write | Stale request must not perform unauthorized write |

Test layers should include:

- **Unit tests:** verify policy logic per action and relationship type.
- **Integration tests:** verify query scoping, repositories, transactions, and error mapping.
- **API tests:** send requests with multiple identities and tamper with IDs in path, query, body, nested resources, and batches.
- **Regression tests:** retain tests for every discovered BOLA/IDOR flaw to prevent recurrence.

Tests must verify both the response and system state after denied requests. For example, a denied PATCH must not silently modify a field; a denied DELETE must not remove the object; a denied batch must not leave partial effects outside the contract.

### 12.1. Testing by Swapping Object IDs

A simple BOLA test can follow these steps:

```text
1. Log in as Alice and obtain access token A.
2. Use token A to call GET /api/invoices/invoice-A.
   Expectation: succeeds per policy.
3. Replace ID with invoice-B, belonging to Bob, keeping token A.
   Expectation: denied, returning none of Bob's data.
4. Use Bob's token B to call invoice-B.
   Expectation: succeeds per policy.
5. Use token A to call PATCH/DELETE invoice-B.
   Expectation: denied and data remains unchanged.
```

Do not test only with random IDs. Tests must use real objects owned by another principal to prove the API enforces authorization rather than merely returning 404 because nothing was found.

## 13. Logging and Monitoring Object Authorization Decisions

To detect object enumeration or cross-tenant access, security logs must provide sufficient context for investigation:

- Authenticated principal and principal type.
- Action and route template, without necessarily logging raw URLs containing sensitive IDs.
- Object type and internal identifier handled according to data policy.
- Verified tenant/access scope.
- `ALLOW`/`DENY` outcome and reason codes such as `NOT_OWNER`, `TENANT_MISMATCH`, `ACL_DENIED`, or `STATE_NOT_ALLOWED`.
- Request ID, trace ID, timestamp, client, and HTTP result.

Do not log access tokens, cookies, secrets, or full object data. Protect logs from tampering, restrict read access, and set appropriate retention periods.

Indicators that can trigger alerts:

- One principal attempts to access many consecutive object IDs with most denied.
- One client repeatedly changes `userId`, `tenantId`, `projectId`, or `invoiceId` across requests.
- Sudden spike in `403`/`404` rates on endpoints accepting object IDs.
- One principal reads a large number of objects or exports data beyond normal baselines.
- Successful requests with unusual tenant/owner relationships or access from deprecated API versions.

Alerts should rely on baselines and context. Legitimate users can encounter errors when opening stale links; a burst of denials alone does not automatically prove an attack. Combine frequency, object type, principal, client, and action outcomes.

## 14. Pre-Release Checklist for Object-Access Endpoints

- [ ] The endpoint clearly defines the object type and action it exposes.
- [ ] The principal is built from verified authentication; identities are not taken from arbitrary headers/bodies.
- [ ] Every object ID in path, query, body, and nested routes is bound to the proper object/tenant.
- [ ] Permissions are checked on the principal-action-object-context tuple, not merely role or object existence.
- [ ] Read, update, delete, approve, share, and download permissions are distinguished where business rules require.
- [ ] Owner, tenant, and relationships come from trusted data; clients cannot self-assign permissions via mass assignment.
- [ ] List/search/count/export queries filter objects by permission before pagination and aggregation.
- [ ] Batch endpoints process each object individually and define clear partial/atomic semantics.
- [ ] Child resources verify their relationship with the parent in the URL.
- [ ] Files, signed URLs, caches, GraphQL, event streams, and background jobs enforce equivalent permissions.
- [ ] The `403`/`404` choice matches the existence-disclosure policy and is consistent across endpoints.
- [ ] Sensitive operations handle TOCTOU via transactions or atomic conditional updates.
- [ ] Negative tests exist using real objects from other users/tenants and verify no side effects occur.
- [ ] Logs and alerts are sufficient to detect object enumeration, cross-tenant access, and anomalous behavior.

## 15. Key Principles to Remember

Object existence only means the system found data. It does not prove the caller is the owner, belongs to the right tenant, has a shared relationship, or is permitted to perform the action. Every request must be evaluated against the authenticated principal, specific action, specific object, and current context.

UUIDs, hard-to-guess URLs, hidden buttons, or a one-time login check do not replace object authorization. Permissions must be checked on detail views, nested resources, lists, searches, batches, exports, files, and asynchronous flows. When concealing existence with `404`, apply it consistently and inspect side channels; when permissions or state can change, avoid reusing stale decisions for new operations.

A simple self-check is to keep Alice's token, swap the ID to Bob's real object, and test every critical action. If the API still returns data or causes side effects, the endpoint does not properly protect the object. This is a basic yet highly effective check for finding BOLA in APIs.

## References

- OWASP API Security Top 10 (2023) — API1:2023 Broken Object Level Authorization.
- OWASP Authorization Cheat Sheet — deny-by-default principle and per-request permission checks.
- OWASP Insecure Direct Object Reference Prevention Cheat Sheet.
- OWASP Access Control Cheat Sheet — access control by object and action.
- RFC 9110 — HTTP Semantics: semantics of `403 Forbidden` and `404 Not Found`.
