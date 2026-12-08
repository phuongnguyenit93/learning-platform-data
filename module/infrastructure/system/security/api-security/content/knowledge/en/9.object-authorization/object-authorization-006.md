# Checking Read, Update, Delete, and Actions on Objects

Object authorization is deciding whether a specific principal is permitted to perform an operation on a specific data object. In an API, checking that a user is logged in or holds a generic role is not enough to protect objects. A user may be permitted to read their own orders but not someone else's orders; to edit the shipping address but not change the owner or payment status; to cancel an order while it is pending, but not after it has shipped.

Each operation on an object must be evaluated separately: read, update, delete, and business actions such as approve, cancel, refund, publish, assign, or archive. Permissions can depend on the owner, tenant, sharing relationships, role, object attributes, current state, requested changes, and business context.

Missing this check is commonly known as Broken Object Level Authorization (BOLA), historically often described as IDOR. An API caller swaps an object ID in the path, query, or body to access or manipulate someone else's data. Unpredictable IDs can reduce discovery, but they do not replace server-side authorization.

## 1. Building a Permission Policy by Object and Operation

Before implementing endpoints, define who can do what on which object type and under what conditions. Avoid collapsing all permissions into a generic question like "does the user have role `USER`?"

A policy typically evaluates:

- **Principal:** authenticated identity, tenant, roles, groups, or trusted attributes from the security context.
- **Action:** specific operation such as read, update, delete, approve, refund, or export.
- **Object:** object type, ID, owner, tenant, state, classification level, and related relationships.
- **Context:** time, access channel, workflow state, delegated relationships, or additional control conditions.
- **Requested change:** the fields the client wants to modify and their proposed new values.

Multiple models can be combined:

| Model | How Decisions Are Made | Example |
|---|---|---|
| RBAC | Based on roles or permissions assigned to the principal | Support agents have permission to view support tickets |
| Ownership | Compares principal against object owner | Customers read only their own profiles |
| Tenant isolation | Scopes objects to the principal's tenant | Tenant A cannot access tenant B's invoices |
| ABAC | Based on attributes of principal, object, action, and context | Managers approve only expenses in their unit and under their limit |
| Relationship-based access | Based on relationships between principal and object | Members shared on a document can read that document |

Models can work together. For example, an employee with role `SUPPORT` can read tickets only when the ticket belongs to an assigned tenant; certain fields are visible only when the agent is assigned to the ticket. Roles answer broad functional capabilities, whereas object policies define specific data boundaries.

### 1.1. Drafting a Permission Matrix Before Writing Endpoints

A simple matrix helps uncover operations that lack clear rules:

| Principal | Read | Update | Delete | Action |
|---|---|---|---|---|
| Owner | Read objects within view scope | Edit permitted fields when state allows | Delete when policy and state allow | Perform business-permitted actions |
| Same-tenant user | Read only with granted relationship or permission | Edit only when assigned responsibility | Usually no default permission | Perform only granted actions |
| Support agent | Read assigned objects | Edit support-related fields | Usually requires separate permission | Add notes or reassign |
| Business admin | Read within admin scope | Edit per policy and audit | May require additional approval | Granted admin actions, audited |
| Out-of-tenant principal | Deny | Deny | Deny | Deny |

This is only an example. Actual permissions must come from business requirements and data classification. Never infer that everyone in the same tenant can read or edit every object in that tenant.

## 2. Identifying Objects and Principals from Trusted Sources

Object IDs commonly appear in multiple places:

- Path parameters, e.g., `/orders/{orderId}`.
- Query parameters, e.g., `?accountId=...`
- Request bodies, e.g., `orderId`, `ownerId`, or `documentId`.
- Nested objects, e.g., `/projects/{projectId}/members/{memberId}`.
- Lists of IDs in batch requests.
- Headers or tokens referencing a resource.

Every ID sent by the client is only identifying data used to look up an object. The ID does not prove the client has permission on that object. UUIDs, random numbers, or hard-to-guess IDs are not an authorization mechanism.

The principal must be obtained from verified authentication info, such as a security context produced by authentication middleware. Never take `userId`, `tenantId`, role, or permissions from the request body to decide access. If the client sends `ownerId` or `tenantId`, the server must ignore it, reject it, or use it only within an explicitly authorized administrative workflow.

For nested relationships, verify the parent-child relationship as well. For example, a caller having access to a project does not mean they have access to every invoice referenced in that project. Likewise, permission on an order does not automatically grant permission on the related payment, shipment, or customer profile.

## 3. Checking Read Permissions

Read authorization must be applied to every way data is read: fetching a single object, listing, searching, viewing details, exporting, downloading, statistics, autocomplete, and endpoints returning derived data.

### 3.1. Reading a Single Object Within Permitted Scope

A common flaw is looking up an object solely by ID and returning it without checking owner or tenant:

~~~java
Order order = orderRepository.findById(orderId)
    .orElseThrow(NotFoundException::new);
return orderMapper.toResponse(order);
~~~

If the ID belongs to another user, the endpoint can become BOLA. Scope the query to the principal's boundary or verify object policy before returning data.

Example query scoped by tenant and owner:

~~~java
Order order = orderRepository
    .findByIdAndTenantIdAndOwnerId(orderId, caller.tenantId(), caller.userId())
    .orElseThrow(NotFoundException::new);

return orderMapper.toResponse(order);
~~~

This example fits when policy allows only the owner to read. If support staff or share recipients also have access, the repository can return the object within the tenant scope and a policy service then evaluates the corresponding relationship. What matters is that every successful branch performs an explicit permission check.

### 3.2. Restricting List and Search Results

You cannot protect detail endpoints while overlooking list endpoints. List, search, count, autocomplete, and export queries must apply the same access scope:

- Filter by tenant and granted data scope.
- Enforce owner, assignment, or sharing relationships if policy requires.
- Return only the fields the principal is permitted to view.
- Calculate total counts over the permitted dataset to avoid leaking out-of-scope counts.
- Apply permissions before pagination and aggregation so nothing leaks via ordering, page counts, or statistics.

For example, querying invoices by tenant must include the tenant condition in the database query instead of loading all invoices and filtering afterward in memory. Post-filtering wastes resources and risks missing a return path.

### 3.3. Field-Level Read Authorization

Being allowed to read an object does not mean being allowed to view every field on it. A customer profile may contain contact info, identity details, internal notes, and risk scores. Responses must be constructed via an allowlist or projection matching policy.

For example:

- Customers view their own contact information.
- Support agents view information needed to handle assigned tickets.
- Risk analysts view risk assessment data for assigned tasks.
- Principals lacking sufficient permission do not receive sensitive fields in JSON, even if the client UI hides them.

Never send the full object and rely on JavaScript or a mobile app to hide data. Once the response reaches the client, users can inspect the payload via network tools or debuggers.

### 3.4. Caches, Files, and Derived Data

Caches must include the principal or authorization scope in cache keys whenever responses depend on user, tenant, or role. If cached solely by object ID, a response generated for a high-privilege staff member could be served to an ordinary user.

File downloads, images, documents, and signed URLs are also part of read authorization. Verify permissions before issuing a URL or streaming content; URLs must have short lifetimes and narrow scopes, and guessable URLs must never serve as the sole control.

Derived data such as dashboards, reports, totals, suggestions, and exports must obey the source data's scope. An endpoint not returning raw objects does not mean aggregated results cannot disclose another tenant's information.

## 4. Checking Update Permissions

Update is more complex than read because the permission decision depends on both the current object and the changes proposed by the client. Verify:

1. Does the principal have permission to update this object?
2. Does the principal have permission to modify each submitted field?
3. Are the new values valid under current state and business rules?
4. Does the change impact other objects or tenants?

### 4.1. Allow Only Permitted Fields to Be Updated

Do not bind requests directly onto entities containing internal fields. A request could include `ownerId`, `tenantId`, `role`, `status`, `approvedBy`, `balance`, or `isAdmin` to attempt altering sensitive data.

Use an operation-specific DTO and field allowlist:

~~~java
public record UpdateShippingAddressRequest(
    @NotBlank String recipient,
    @NotBlank String address,
    @NotBlank String phone
) {}
~~~

~~~java
@Transactional
public void updateShippingAddress(
        String orderId,
        UpdateShippingAddressRequest request,
        Caller caller) {
    Order order = orderRepository
        .findByIdAndTenantId(orderId, caller.tenantId())
        .orElseThrow(NotFoundException::new);

    authorization.requireCanUpdateShippingAddress(caller, order);
    order.requireShippingAddressEditable();

    order.updateShippingAddress(
        request.recipient(),
        request.address(),
        request.phone()
    );
}
~~~

In this example, `caller` comes from the security context; the DTO contains no `ownerId` or `tenantId`; the service checks permissions and state before mutating data. Policies may let recipients or operations staff update the address under different conditions.

### 4.2. Update Permissions Can Differ by Field

Avoid using one generic update permission for all properties. For example:

| Field | User | Support Agent | Business Admin |
|---|---|---|---|
| Display name | May edit | Not by default | Within scope |
| Shipping address | May edit before packing | May edit when assigned | Per policy |
| Order status | Cannot set arbitrarily | Only via granted actions | Per workflow |
| Owner/tenant | No | No | Only via special admin workflow |
| Internal risk note | No | Only when assigned task requires | Per specialized permission |

If a client sends a disallowed field, the API should reject it clearly or handle it per the documented contract. Never silently accept sensitive fields or ignore them inconsistently across endpoints.

### 4.3. Checking State and Transitions

A principal may have permission to edit a field, but only in certain states. For example, a customer can edit the shipping address while an order is in `DRAFT` or `PENDING`, but not after it is `SHIPPED`.

Update policies should check:

- Current state of the object.
- Proposed new state or value.
- Business deadlines, such as order cutoff times.
- Relationship between principal and object at update time.
- Synchronization conditions with related objects.

Sensitive state transitions like `PAID`, `APPROVED`, or `CLOSED` should generally be performed via dedicated actions rather than letting clients update a `status` field arbitrarily.

### 4.4. Preventing Race Conditions and Checking Permissions Inside Transactions

If permissions are checked at one point in time and the object is updated at another, state or relationships may have changed in between. This is a time-of-check to time-of-use (TOCTOU) risk.

For sensitive operations, perform checks and updates in the same transaction using optimistic locking, row locks, or appropriate atomic update conditions. For instance, an update query can constrain simultaneously by ID, tenant, owner, and current state:

~~~sql
UPDATE orders
SET shipping_address = :address,
    version = version + 1
WHERE id = :orderId
  AND tenant_id = :tenantId
  AND owner_id = :callerId
  AND status IN ('DRAFT', 'PENDING')
  AND version = :expectedVersion;
~~~

If the updated row count is 0, never assume the update succeeded. The application must determine per policy whether the object is missing, out of scope, in a changed state, or stale in version; responses must avoid disclosing unnecessary details.

Not every update requires pessimistic locking. Choose mechanisms based on contention and business impact, while ensuring policies are evaluated over consistent data and no update path bypasses checks.

## 5. Checking Delete Permissions

Delete is a high-impact operation and requires its own permission. Read or update permissions do not automatically include delete permission.

### 5.1. Checking Scope and Delete Conditions

Before deleting, verify:

- Does the principal have delete permission on this exact object?
- Does the object belong to a tenant or scope the principal manages?
- Is the object in a deletable state?
- Are there dependent relationships, retention obligations, or audit requirements?
- Will deleting the object affect objects belonging to another principal or tenant?

For example, a user may delete their own draft but cannot delete an issued invoice. A support agent may close a ticket but lacks permission to delete processing history. System administrators should not implicitly have permission to delete business data if that task requires a separate role.

### 5.2. Soft Delete, Hard Delete, and Cascade

Soft delete marks an object as deleted or hidden; hard delete removes data from storage according to policy. Clarify:

- Can soft-deleted objects still be read by admins or auditors?
- Is restoration allowed, and who can restore?
- Could cascading deletes remove related data belonging to other users or tenants?
- What data must be retained for legal, accounting, or investigative requirements?
- How are caches, search indexes, files, and data replicas handled?

Do not rely on default ORM cascades without understanding every relationship. Deleting a project can affect tasks, invoices, comments, or shared files; every relationship needs explicit policies and behavior.

### 5.3. Bulk Delete and Repeated Operations

Bulk delete endpoints must check permissions on every object or execute scoped queries ensuring all objects fall inside the permitted set. Never check permission only on the first object and then delete the whole client-supplied ID list.

For requests mixing valid and invalid IDs, the contract must clearly specify behavior: reject the whole request, process partially with per-item results, or create a reporting job. Avoid ambiguous responses that lead clients to think all objects were deleted.

Delete often requires business-level idempotency. Repeating the same operation must not cause unintended side effects. However, whether an already-deleted object returns `404`, `204`, or another idempotent result must match the contract and avoid revealing out-of-scope object existence.

## 6. Checking Permissions on Business Actions

Many operations cannot be safely represented by ordinary field updates. Approve, reject, cancel, refund, transfer, publish, archive, assign, lock, and reopen are actions with distinct business semantics.

An action must verify at minimum:

- Does the principal have permission to perform the action?
- Does the principal have permission on the specific object?
- Is the object in a state that allows the action?
- Are business constraints such as limits, timing, approvers, or related states satisfied?
- Does the action require dual approval or separation of duties?
- Is the request duplicated or replayed?

### 6.1. Separating Actions from Arbitrary Updates

Never let clients send `PATCH status=APPROVED` if approval requires checking roles, limits, and workflows. Design explicit action endpoints, such as:

~~~http
POST /expenses/{expenseId}/approve
POST /orders/{orderId}/cancel
POST /payments/{paymentId}/refund
~~~

Dedicated endpoints express intent, bind specific permissions, support auditing, and validate state transitions. They do not automatically ensure safety; the server must still verify the object and business conditions.

### 6.2. Checking Actions Based on State and Limits

For instance, an expense can be approved only if:

- The approver belongs to the expense's management unit.
- The approver has the `APPROVE_EXPENSE` permission.
- The expense creator is not also the approver when policy requires separation of duties.
- The expense is in `SUBMITTED` state.
- The amount does not exceed the approver's limit.
- Required supporting documents have been verified.

If the amount exceeds the limit, the workflow may require a higher approval tier. Never rely solely on an `ADMIN` role or a client-sent field.

### 6.3. Service Example for an Approve Action

~~~java
@Transactional
public void approveExpense(String expenseId, Caller caller) {
    Expense expense = expenseRepository
        .findByIdAndTenantIdForUpdate(expenseId, caller.tenantId())
        .orElseThrow(NotFoundException::new);

    authorization.requireCanApprove(caller, expense);
    expense.requireState(ExpenseState.SUBMITTED);
    expense.requireApproverIsNotCreator(caller.userId());
    approvalPolicy.requireWithinLimit(caller, expense.amount());

    expense.approve(caller.userId(), clock.instant());
    audit.recordExpenseApproved(expense, caller);
}
~~~

This is a structural example. The repository must use appropriate locking or version control; policies must read verified principal attributes; audit events should be written in the same transaction or via a transactional outbox if synchronizing with other systems.

### 6.4. Refunds, Transfers, and Financially Impactful Actions

For financial actions, additionally verify:

- Both source and target objects lie within authorized scopes.
- The caller has permissions on both sides of the transaction.
- Amounts, currencies, limits, and balances are validated server-side.
- Do not trust client-supplied amounts, account owners, or fees.
- Idempotency keys or business reference codes prevent duplicate execution.
- Transactions are atomic and audited.

For example, transferring funds requires authorization on the source account, checking the target account per policy, and verifying the state of both. Having permission on the source account does not mean permission to transfer funds into any target account.

## 7. Placing Authorization in the Right Layer

Controllers can check login and broad functional permissions, while object authorization should be enforced in the service or domain layer where full object and business context reside. If enforced only at the controller, a service could be invoked from a scheduled job, message consumer, or another endpoint and bypass policy.

A reference flow:

~~~mermaid
flowchart TD
    A[HTTP request] --> B[Authenticate principal]
    B --> C[Validate request shape]
    C --> D[Load object within allowed scope]
    D --> E[Evaluate action and object policy]
    E --> F[Check state and business constraints]
    F --> G[Apply change in transaction]
    G --> H[Write audit event]
    H --> I[Build permitted response]
~~~

Layers have distinct responsibilities:

- **Gateway/filter:** validate tokens, apply request limits, and enforce coarse permissions if appropriate.
- **Controller:** map endpoints, validate input format, pass principal and request to the service.
- **Service/domain:** enforce object, field, state, and business-flow policies.
- **Repository/query:** scope queries by tenant, owner, or access boundary wherever possible.
- **Audit:** record sensitive actions, actor, object, timestamp, and outcome per policy.

Never rely on clients hiding buttons or omitting endpoints from the UI. Users can craft requests directly. Likewise, do not rely only on controller annotations like `@PreAuthorize` checking generic roles while ignoring object permissions; annotations can act as an extra defense layer, while policies must still evaluate the specific object.

## 8. Handling Responses When Unauthorized

When denying access, the API must respond consistently:

| Case | Possible Response | Notes |
|---|---|---|
| Authenticated but lacks permission on object | 403 Forbidden | Indicates principal is not permitted to perform the action |
| Object does not exist or is intentionally hidden | 404 Not Found | Can be used to avoid confirming object existence |
| Unauthenticated or invalid credentials | 401 Unauthorized | Do not disclose object details |
| Malformed request or missing contract preconditions | 400 Bad Request or 422 per contract | Never replaces authorization checks |

Choose `403` or `404` according to your information-protection policy and maintain consistent behavior across endpoints. If using `404` to conceal out-of-scope objects, also watch response timing, result counts, error messages, and logs to avoid side channels confirming existence.

Never return messages such as "object exists but belongs to another user" to an unauthorized principal. Internal logs may record detailed reasons with restricted access, but never include that information in public responses.

## 9. Matrix-Based Testing for Object Authorization

Tests must cover principals, objects, actions, and states. Testing a single account accessing its own object is insufficient.

### 9.1. Principal and Object Matrix

At minimum, create test data for:

- User A and object A belonging to user A.
- User B and object B belonging to user B.
- Two users in the same tenant without a sharing relationship.
- A user from a different tenant.
- Staff with specific assignments or support permissions.
- Business admins with bounded scope.

Then verify combinations:

| Principal | Object | Expected |
|---|---|---|
| User A | Object A | Allow per policy |
| User A | User B's Object B in same tenant | Deny if no granted relationship |
| User A | Object in another tenant | Deny |
| User B | Object A | Deny if no sharing permission |
| Assigned support agent | Assigned ticket | Allow exact permitted operations |
| Unassigned support agent | Someone else's ticket | Deny |

### 9.2. Testing Each Action Separately

For each object type, test separately:

- **Read:** detail view, list, search, export, download, and sensitive fields.
- **Update:** editing allowed fields, sending forbidden fields, changing owner/tenant, editing out-of-scope objects, and updating in invalid states.
- **Delete:** deleting another user's object, deleting objects with dependencies, mixed-ID bulk delete, and repeated calls.
- **Action:** approve, cancel, refund, publish, assign, or other actions with under-privileged principals, invalid states, and exceeded limits.

An update permission must never serve as proof for delete or approve permissions. Each action needs its own assertions in tests.

### 9.3. Testing IDs Sent in Every Position

Try swapping IDs in:

- Path parameters.
- Query parameters.
- Request bodies.
- Nested objects and ID lists.
- Headers or references supported by the API.

Do not check only `/orders/{id}`; a batch endpoint or nested route may harbor the same vulnerability. For nested routes, send a child ID belonging to a different parent to verify parent-child validation.

### 9.4. Testing Concurrent Updates and Actions

For sensitive operations, test two concurrent requests or state changing between check and write:

- Two users approving the same expense concurrently.
- One user cancelling an order while a worker marks the order shipped.
- Assignment permission revoked while a user is updating a ticket.
- Two requests using the same idempotency key or same version.

Outcomes must respect transactions and the state machine; two conflicting transitions must never both succeed, and a request must not continue using revoked permissions when policy requires re-verification.

### 9.5. Service Test Example

~~~java
@Test
void userCannotUpdateAnotherUsersOrder() {
    Caller caller = caller("user-a", "tenant-a");
    Order order = orderOwnedBy("user-b", "tenant-a");

    when(orderRepository.findByIdAndTenantId(order.id(), "tenant-a"))
        .thenReturn(Optional.of(order));

    assertThrows(
        AccessDeniedException.class,
        () -> orderService.updateShippingAddress(
            order.id(),
            validAddressRequest(),
            caller
        )
    );

    verify(orderRepository, never()).save(any());
}
~~~

Illustrative examples must be adapted to actual repositories and services. Alongside policy unit tests, add HTTP integration tests to confirm principals are constructed from tokens, object IDs bind properly, and responses leak no data.

## 10. Auditing and Monitoring Object Operations

Sensitive operations need an audit trail for investigation and traceability:

- Actor/principal performing the operation.
- Action and object type.
- Object ID or reference permitted for logging.
- Relevant tenant or business scope.
- Timestamp, allow/deny outcome, and request correlation ID.
- Changed fields at a level aligned with data policy.

Never log tokens, passwords, secrets, or entire objects in audit logs. For personal data, restrict logged fields, retention duration, and log read access.

Useful metrics include authorization denials by endpoint/action, cross-tenant access attempts, policy error rates, sensitive actions by state, and requests rejected because objects were out of scope. Avoid metric labels containing arbitrary user or object IDs due to high cardinality and data exposure risks.

A spike in `403`/`404` on object-read endpoints, repeated ID swapping, or numerous denied requests on financial actions may signal probing or abuse. Alerts need thresholds, context, and triage procedures to distinguish attacks from broken clients or legitimate permission changes.

## 11. Common Mistakes

- **Authentication only:** a valid token does not prove the principal has permission on the requested object.
- **Role checks only:** roles like `USER` or `ADMIN` do not fully capture ownership, tenant, assignment, and state.
- **Trusting unpredictable IDs:** UUIDs do not stop users from calling an ID they already know or obtained elsewhere.
- **Checking read only:** update, delete, and actions may lack dedicated policies.
- **Checking only the parent object:** child or referenced objects may belong to another tenant.
- **Client-side list filtering:** data has already been sent over the wire, and counts/searches can still leak info.
- **Direct entity binding:** clients can modify sensitive fields or internal properties.
- **Using update for every action:** clients can bypass workflows, limits, or separation of duties.
- **Checking permissions outside transactions:** state or relationships can change before data is written.
- **Protecting only controllers:** services called from jobs or consumers may bypass checks.
- **Forgetting caches and exports:** data filtered properly on main endpoints can still leak via caches or derived flows.
- **Returning overly detailed errors:** responses confirm object existence or reveal owner and tenant.
- **No auditing:** makes it hard to determine who read, modified, deleted, or acted upon an object.

## 12. Pre-Release Endpoint Checklist

- [ ] Define principal, action, object, context, and requested change in the policy.
- [ ] Derive principal and tenant from the verified security context.
- [ ] Verify permissions for every object ID from path, query, body, nested objects, and batches.
- [ ] Scope reads by owner, tenant, sharing, or assignment.
- [ ] Apply the same authorization scope to lists, search, counts, exports, downloads, and caches.
- [ ] Include sensitive fields in responses only when policy allows.
- [ ] Use allowlist DTOs for updates and enforce field-level permissions.
- [ ] Verify state, relationships, and business transitions on updates.
- [ ] Protect permission checks and writes against race conditions inside transactions.
- [ ] Give delete its own permission and control cascades, soft deletes, restores, and bulk operations.
- [ ] Give business actions explicit endpoints/commands, dedicated policies, state checks, and auditing.
- [ ] Verify both sides, limits, idempotency, and atomicity on financial actions.
- [ ] Use `401`, `403`, `404`, and validation errors consistently per contract.
- [ ] Include tests with same-tenant, cross-tenant, owner, non-owner, and assigned principals.
- [ ] Test read, update, delete, and each object action separately.
- [ ] Test IDs in path, query, body, nested objects, and batches.
- [ ] Include concurrency, version conflict, or replay tests for sensitive operations.
- [ ] Ensure audits and metrics do not store tokens or unnecessary sensitive data.

Object authorization must be treated as an integral part of every business operation. When read, update, delete, and actions are verified independently on the right object, right principal, and right state, the API reduces BOLA/IDOR risk and maintains data boundaries even when clients know or tamper with object IDs.
