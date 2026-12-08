# Attacks via Object ID, Field, Function, and Workflow

In API threat modeling, caller authentication only answers **who is sending the request**. It does not prove that the caller is allowed to read a specific object, view or modify individual properties, invoke a sensitive function, or execute a step in a business workflow. An API with HTTPS, valid tokens, and login checks can still leak data or allow unauthorized actions if these control layers are missing.

Within the scope of `SECURITY_API_SECURITY`, security must be designed per endpoint, data object, and business flow. This lesson focuses on four frequently exploited surfaces: **object ID**, **field/property**, **function/action**, and **workflow**. They can appear individually or combined within a single request.

## 1. Four Questions Every Request Must Answer

When a request enters the system, check each in turn:

1. **Who?** Has the identity been authenticated, is the token still valid, and from which trusted source is the caller's tenant/organization determined?
2. **Which object?** Does the caller have permission on the exact record, parent resource, and related resources referenced by the request?
3. **Which properties and which action?** Which fields is the caller allowed to read or modify, and which action are they allowed to perform on that object?
4. **In what state?** Is the action valid at the current time, in the right order, meeting conditions, and within business limits?

An authorization check at the gateway or controller often covers only part of this. Access permissions need to be checked where there is sufficient context about the caller, resource, action, and business state; every entry path into the same business logic must obey that policy.

## 2. Object ID Attacks: Broken Object Level Authorization (BOLA)

### 2.1. How the Attack Works

APIs commonly receive resource identifiers via path, query, body, or nested structures:

```http
GET /api/orders/4812
GET /api/accounts?accountId=4812
PATCH /api/orders/4812
POST /api/orders/4812/attachments
```

An attacker replaces an ID in the request with the ID of another user or tenant. If the server only checks that the token is valid and then queries `findById(id)`, the system may return or update a resource that the caller does not own and has not been granted access to.

For example, Alice is authorized to view order `4812`. She changes the ID to `4813`, which is Bob's order. If the API returns Bob's data, that is an object-level authorization flaw. If the API allows updating or deleting order `4813`, the impact is even more severe.

Sequential IDs make enumeration easier, but switching to UUIDs or hard-to-guess IDs does not fix an authorization flaw. Hard-to-guess IDs only reduce discoverability; an ID leaked via logs, URLs, share links, or other data can still be used.

### 2.2. Locations to Check

- IDs in URL paths and query strings, including read, update, delete, download, and export endpoints.
- IDs inside the JSON body, such as `ownerId`, `accountId`, `projectId`, or `tenantId`.
- Nested resources, for example `/projects/{projectId}/tasks/{taskId}`. You must verify that the task actually belongs to the specified project and the caller has permission across that relationship.
- Lists of IDs in bulk requests, imports, exports, reports, or batch operations. Do not check permission on the first item and assume the entire list is valid.
- GraphQL arguments, resolvers, subscriptions, and references passed across multiple services.
- Asynchronous jobs. Permissions must be clearly determined at command submission time and when the worker executes; do not trust a client-supplied ID simply because it is already in a queue.

### 2.3. Defenses

**Scope queries at the data-access boundary.** If data belongs to a tenant, queries must bind the tenant taken from the authenticated identity, not an arbitrary `tenantId` from the body:

```java
public Invoice getInvoice(UUID invoiceId, CurrentUser actor) {
    Invoice invoice = invoiceRepository
        .findByIdAndTenantId(invoiceId, actor.tenantId())
        .orElseThrow(NotFoundException::new);

    authorization.requireCanReadInvoice(actor, invoice);
    return invoice;
}
```

Tenant-scoped queries prevent accidentally fetching records outside the tenant. Subsequent policies can further check ownership, project membership, sharing relationships, or specific roles. If the data model has no tenant, query by the appropriate ownership or membership relationship.

**Validate resource relationships.** For `projectId` and `taskId`, do not merely check that both IDs exist. Verify that the task belongs to the right project and that the actor has permission on the project/task per policy. Similarly, when downloading an attachment, check permission on both the parent record and the referenced file.

**Apply to all operations and every item.** GET, PATCH, DELETE, download, export, batch, and auxiliary endpoints all need the same authorization principles. Placing checks in the service layer or a shared policy layer reduces the risk of a new controller forgetting a check, while still requiring full context to be passed and preventing bypasses on other execution paths.

**Reduce information leakage.** For resources outside the caller's access scope, the system can return `404 Not Found` to conceal existence or `403 Forbidden` to explicitly indicate denial. Choose a consistent convention per product policy; avoid differences in error messages, response times, or status codes that unintentionally disclose sensitive data.

## 3. Field/Property Attacks: Broken Object Property Level Authorization

Object-level authorization answers which records a caller can access. It does not automatically grant permission to every property within that record. A profile may contain display name, email, phone number, role, verification status, limits, payment info, or internal flags. Each field can have different read and write rules.

### 3.1. Field Exposure in Responses

An API that returns a raw entity or serializes an entire model can inadvertently expose internal properties:

```json
{
  "id": "inv-4812",
  "customerName": "Alice",
  "total": 1250000,
  "internalRiskScore": 87,
  "reviewNotes": "Manual review required",
  "paymentToken": "..."
}
```

The client only needs to view an invoice, yet receives the risk score, internal review notes, or payment data. The UI not displaying a field does not protect data already sent to the browser.

**Defense:** create purpose-built response DTOs and include only the fields needed. Permission to view sensitive fields must be checked on the server based on the actor, object, and context. Avoid returning ORM entities directly or relying on hiding fields in the frontend.

### 3.2. Unauthorized Field Writes and Mass Assignment

A profile update endpoint may intend for users to edit `displayName`, but if it binds the entire JSON payload to the entity, a client can add properties such as `role`, `tenantId`, `isVerified`, `balance`, or `ownerId`:

```http
PATCH /api/users/me
Content-Type: application/json

{
  "displayName": "Alice",
  "role": "ADMIN",
  "isVerified": true
}
```

If the framework automatically binds matching fields onto the entity without an allowlist, this is a mass assignment / property authorization flaw. Requiring login on the endpoint or restricting to the user's own object still does not prevent modifying unauthorized fields.

**Defense:**

- Use dedicated request DTOs per use case; declare only the fields the client is permitted to send.
- Assign fields explicitly in the service layer. Do not copy an entire map or request object onto an entity.
- Fields such as `id`, `tenantId`, `ownerId`, `role`, `balance`, `status`, `createdAt`, `verifiedAt`, and control flags must be managed by the server unless there is a dedicated function with an explicit authorization policy.
- For fields whose permissions vary by role, tenant, or state, check each field before applying changes.
- Clearly define PATCH semantics: omitted fields, `null`-valued fields, and cleared fields must have distinct meanings to avoid accidentally erasing or overwriting data.

Illustrative example with a DTO containing only two editable properties:

```java
public record UpdateProfileRequest(
    @Size(max = 80) String displayName,
    @Size(max = 30) String phoneNumber
) {}

public ProfileResponse updateProfile(
        UUID userId,
        UpdateProfileRequest request,
        CurrentUser actor) {
    User user = userRepository.findById(userId)
        .orElseThrow(NotFoundException::new);

    authorization.requireCanEditProfile(actor, user);

    if (request.displayName() != null) {
        user.setDisplayName(request.displayName());
    }
    if (request.phoneNumber() != null) {
        user.setPhoneNumber(request.phoneNumber());
    }

    return profileMapper.toResponse(user, actor);
}
```

This example needs additional validation and `null`-update rules tailored to the actual API. The core point is that the DTO restricts input, the service checks object-level permission and assigns only allowed fields, and `ProfileResponse` also filters fields based on read permissions.

### 3.3. Read Permissions and Write Permissions Are Not the Same

Someone may be allowed to view an order's status without being allowed to modify it; support staff may view part of a customer's information without seeing payment data; a report creator may view aggregate metrics without accessing individually identifiable data.

Therefore, the authorization model should distinguish at least:

| Scope | Example | Required Controls |
|---|---|---|
| Object read | Viewing a customer's invoice | Read permission on the specific invoice |
| Property read | Viewing moderation notes | Field-level read permission by role/context |
| Object update | Editing invoice details | Update permission on the specific invoice |
| Property update | Editing payment due date | Allowlist and specific field write permission |
| Sensitive operation | Changing payout account | Function permission, additional verification, and business conditions |

## 4. Function/Action Attacks: Broken Function Level Authorization (BFLA)

BFLA occurs when a caller can access a function that their role or context does not permit. This flaw often appears when systems enforce permissions in UI menus or protect only a few common routes.

For example, a regular user interface only shows order-reading features. Yet the API still exposes `POST /api/orders/{id}/approve`, `DELETE /api/users/{id}`, or `GET /api/admin/export`. A user with a valid token can craft requests directly to these endpoints. Not seeing a button is not a security layer.

Common variants:

- Regular users calling admin or internal endpoints.
- Having read permission yet being able to invoke update, delete, approve, refund, or export functions.
- An endpoint supporting multiple HTTP methods where only one method is protected.
- Old API version routes, auxiliary routes, debug endpoints, or GraphQL mutations missing checks.
- A function invoked indirectly via a job, webhook, or service-to-service call without verifying service identity and the original command's permissions.

**Defense:** define permissions by business action, such as `invoice:read`, `invoice:update`, `invoice:approve`, `payment:refund`, and `user:manage`. Enforce server-side authorization on every route, method, resolver, and message handler. Function permissions must still be combined with object permissions: having `invoice:approve` does not mean being allowed to approve every invoice in every tenant.

Example with Spring Security:

```java
@PreAuthorize("hasAuthority('invoice:approve')")
public void approveInvoice(UUID invoiceId, CurrentUser actor) {
    Invoice invoice = invoiceRepository
        .findByIdAndTenantId(invoiceId, actor.tenantId())
        .orElseThrow(NotFoundException::new);

    authorization.requireCanApproveInvoice(actor, invoice);
    invoiceWorkflow.approve(invoice, actor);
}
```

The annotation expresses function-level permission. The tenant-scoped query and invoice-level policy are still required to prevent someone authorized to approve one invoice from accessing invoices outside their scope. Specific permission names and configurations must align with the authorization system in use.

## 5. Workflow Attacks: Bypassing or Reordering Steps

Some functions are only safe when steps occur in the proper sequence and under valid conditions. Attackers can call a later step's endpoint directly, replay an old request, alter data between two steps, or send multiple concurrent requests to bypass limits.

Example of a payment workflow:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_REVIEW: submit
    PENDING_REVIEW --> APPROVED: approve
    PENDING_REVIEW --> REJECTED: reject
    APPROVED --> PAID: capture payment
    REJECTED --> [*]
    PAID --> [*]
```

If the API only checks that the caller has `payment:capture` without checking the current state, a user could capture payment while the order is still `DRAFT`, or capture a second time after it is already paid. If the `approve` endpoint does not verify that the approver differs from the creator when separation of duties is required, one person could create and self-approve a transaction.

### 5.1. Common Workflow Bypass Patterns

- **Skipping steps:** calling the completion endpoint without passing verification, approval, or payment.
- **Reordering steps:** executing step B before step A even though the workflow requires A to succeed first.
- **Replay:** resending a valid request to trigger multiple payments, code issuances, coupon redemptions, or notifications.
- **Modifying data between steps:** the approved object differs from the executed object because data or permissions changed after the initial check.
- **Race conditions:** two concurrent requests both read the old state and both perform the state transition, exceeding limits or processing twice.
- **Volume/frequency abuse:** creating excessive requests, promo codes, OTP attempts, or bookings to exceed business limits.

### 5.2. Defending with State Machines and Invariants

Model states and valid transitions explicitly. Each command must check:

1. Is the actor permitted to invoke this action?
2. Does the actor have permission on the exact object?
3. Does the current state permit the transition?
4. Do the business invariants still hold at the moment of writing data?
5. Has the command already been processed, and is execution safe on retry?

Example:

```java
@Transactional
public void capturePayment(UUID orderId, CurrentUser actor, String idempotencyKey) {
    Order order = orderRepository.findByIdForUpdate(orderId)
        .orElseThrow(NotFoundException::new);

    authorization.requireCanCapturePayment(actor, order);

    if (order.status() != OrderStatus.APPROVED) {
        throw new InvalidStateTransitionException();
    }

    idempotency.requireFirstUse(idempotencyKey, orderId, "capture-payment");
    paymentGateway.capture(order);
    order.markPaid();
}
```

This is a conceptual example: `findByIdForUpdate` requires appropriate database locking, and calling the payment gateway must be designed to handle timeouts/retries safely. Do not rely on in-memory locks of a single application instance. Depending on load and consistency requirements, use optimistic locking with a version field, pessimistic locking, or conditional database updates. Idempotency keys should be bound to the actor/tenant, action, and resource; store the key together with the processing result atomically.

For multi-service workflows, consider transactional outbox, saga, or equivalent orchestration patterns so business state and messages do not drift apart. Each consumer must authenticate the message source, validate command scope, prevent duplicate processing, and accept only valid state transitions.

## 6. Combining Control Layers into One Policy

A complete access decision can be expressed as:

```text
ALLOW when:
  identity is valid
  AND actor belongs to the appropriate tenant/scope
  AND actor has permission on the object
  AND actor is allowed to perform the action
  AND read/written fields are within allowed permissions
  AND workflow state and conditions are valid
  AND resource/context limits are satisfied
```

This is a composite check, not necessarily residing in a single function. You can use RBAC for function permissions, ABAC for actor/resource/context attributes, and relationship-based access control for ownership, membership, or sharing relationships. Whichever model is chosen, policies must be enforced on the server and applied consistently across REST, GraphQL, background jobs, webhooks, and internal APIs.

Example policy matrix for an invoicing system:

| Actor | Object | Action | Field | Workflow Condition |
|---|---|---|---|---|
| Customer | Their own invoice | Read | Customer-facing fields | No special state required |
| Customer | Their own invoice | Update | Billing address before issuance | Not yet issued |
| Accountant | Assigned tenant's invoices | Read/update | Granted accounting fields | According to assigned tasks |
| Approver | Pending invoices in scope | Approve/reject | Approval-related fields | Not yet approved; satisfies separation of duties |
| Tenant admin | Data within tenant | Scoped admin actions | Granted admin fields | Follows change control and audit |

This matrix is a starting point for discussions with business owners. Exceptions, shared permissions, temporary delegations, sensitive data, and state-specific rules must be added before implementation.

## 7. Endpoint Threat Modeling Process

For each endpoint or endpoint group, perform the following steps:

### Step 1: Identify Assets and Impact

List valuable data, high-consequence actions, and limited resources: personal profiles, invoices, files, money, admin privileges, quotas, bookings, OTPs, or infrastructure resources. Assess the impact when data is read, modified, deleted, exposed, or processed multiple times.

### Step 2: Map Data Flows and Trust Boundaries

Document clients, gateways, API services, databases, object storage, queues, workers, and external services. Mark client-controlled data, token claims, internal data, and third-party data. IDs, tenant IDs, roles, URLs, and statuses sent by the client must all be treated as inputs requiring verification.

### Step 3: List Authorization Decision Points

For each operation, specify the actor, object, action, field, and state. Identify where checks are enforced, which data source informs the decision, and the behavior when information is insufficient. Deny by default when no explicit allow policy exists.

### Step 4: Test Request Variants

Swap IDs with another user's or another tenant's resources; add fields outside the DTO; change HTTP methods; call admin routes; send mismatched nested IDs; call the final workflow step directly; send repeated and concurrent requests. Test primary endpoints as well as exports, downloads, batches, GraphQL, and async jobs.

### Step 5: Evaluate Controls and Evidence

Document policies, tests proving policies are enforced, and logs supporting investigation. Each risk needs an owner, impact level, mitigation, and risk acceptance criteria if it cannot yet be resolved.

## 8. Systematic Security Testing

Do not test only one admin account and one user account. Create a matrix of actors, tenants, objects, actions, fields, and states. Minimum example:

| Scenario | Test Request | Expected Result |
|---|---|---|
| Read another user's object | Change ID on GET | Denied or object not disclosed |
| Modify cross-tenant object | Change ID in PATCH/DELETE | No data changes occur |
| Access mismatched nested objects | Combine mismatched `projectId` and `taskId` | Denied |
| Read sensitive field | Call endpoint with a regular role | Field omitted from response |
| Write admin field | Add `role`, `tenantId`, `isVerified` to JSON | Field rejected or ignored per API contract; data unchanged |
| Call privileged function | Regular user calls approve/refund/export | Denied on the server |
| Call via another HTTP method | Try GET/POST/PATCH/DELETE on the same resource | Each method enforces the proper policy |
| Bypass workflow | Call capture when order is not approved | Denied, no transaction created |
| Replay | Resend the same idempotency key | No duplicate business side effect |
| Concurrent submission | Two requests simultaneously transition state or consume quota | Invariant still holds |

Test both directions: unauthorized callers must be denied, and authorized callers must still be able to perform valid operations. Overly broad negative rules can accidentally break legitimate product flows; positive tests help catch that.

Appropriate test layers include:

- Unit tests for policies and state transitions, including missing claims or incomplete relationship data.
- Integration tests across HTTP/controller/service/database to verify authorization checks are actually invoked and produce no side effects when denied.
- Multi-actor and multi-tenant matrix tests, including inherited permissions, sharing, and permission revocation.
- API security testing/fuzzing to vary IDs, fields, methods, content types, step ordering, and request rates.
- Concurrency and retry tests for payments, bookings, resource allocation, or limited operations.

## 9. Monitoring and Impact Mitigation

Security logs should record actor/service identity, tenant, action, object type, decision outcome, correlation ID, and denial reason at a level sufficient for investigation. Avoid logging access tokens, passwords, payment data, secret contents, or full sensitive payloads. For sensitive fields, log the field name or operation type instead of the value.

Monitor signals such as an actor probing multiple object IDs, cross-tenant access attempts, unusual admin field submissions, rare action calls, state transition failures, idempotency key replays, or spikes in bulk requests. Combine rate limits, page/file size limits, timeouts, quotas, and attempt limits to curb resource abuse. Rate limiting does not replace authorization: a rate-limited user can still gain unauthorized access if the policy is wrong.

If a workflow accepts URLs for imports, file downloads, or callbacks, apply SSRF controls in the fetch flow: allow only necessary schemes/hosts, block loopback/private/link-local addresses and re-validate destinations after DNS resolution, and limit redirects, timeouts, response sizes, and content types. The caller having permission to trigger the workflow does not mean the URL they provide is safe for the server to access.

When an incident is detected, you must be able to revoke tokens or permissions, disable pending links/jobs, lock or reverse business states per procedure, and trace which objects were read or modified. Audit trails must be trustworthy enough to determine who performed an action, on which resource, and what data informed the authorization decision.

## 10. API Review Checklist

- [ ] Identity and tenant are taken from authenticated sources; client-asserted IDs or roles are not trusted.
- [ ] Every object ID is checked for access permission; queries are properly scoped to tenant/owner/relationship.
- [ ] Nested resources and every item in bulk requests have their relationships and permissions validated.
- [ ] Responses contain only necessary fields; sensitive fields have dedicated read policies.
- [ ] Request DTOs and allowlists restrict writable fields; server-managed fields are protected from mass assignment.
- [ ] Every function/action is protected on the server across all routes, methods, resolvers, and message handlers.
- [ ] Function permissions are combined with object-level and field-level permissions.
- [ ] Workflows validate state, step order, invariants, idempotency, and concurrent race conditions.
- [ ] Validation, rate limits, quotas, timeouts, and size limits match resource risks.
- [ ] Tests cover other users, other tenants, unauthorized fields, privileged functions, and workflow shortcuts.
- [ ] Logs/audits support investigation without exposing tokens or sensitive data.

A secure API must correctly answer all four questions: who the caller is, which object they can access, which fields/functions they can operate on, and in which state they can perform that action. When these decisions are clearly modeled, consistently enforced on the server, tested with adversarial scenarios, and monitored after deployment, the risks of BOLA, property-level authorization flaws, BFLA, and workflow abuse drop significantly.
