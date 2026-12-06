# Enforcing Authorization per Operation and per Resource

An application being able to call `GET /v1/orders/ord_2048` does not mean it is **permitted to view order `ord_2048`**. Likewise, a user permitted to view an order may not be permitted to edit its address, issue a refund, or cancel it; and an organization administrator does not automatically have access to another organization's data.

**Authorization must be decided for each operation on each resource within the current context.** Validating a token or checking a broad role at the endpoint boundary answers only part of the question. Ignoring resource identity, ownership, tenant, object relationships, field scope, and business state leaves an API vulnerable to data leaks or unauthorized actions.

This lesson belongs to the **Authorization, Data Isolation, and Privacy** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. Viewing an API as **a communication contract between systems**, we will build an authentication and authorization model, practice checks at the resource and operation levels, design HTTP errors properly, prevent leaks through lists/queries/caches, and consider performance, reliability, testing, and policy evolution.

Examples in this lesson use a multi-tenant order management API with hypothetical roles and rules for learning purposes. Specific permissions take effect only when a real system **defines and enforces** them.

After this lesson, you will be able to:

- Distinguish **authentication** (verifying identity) from **authorization** (deciding permissions), as well as scopes and permissions on a specific resource.
- Model authorization decisions by **subject, action, resource, and context**.
- Recognize **Broken Object Level Authorization (BOLA)**, **IDOR**, missing function-level authorization, and field-level authorization flaws.
- Design permission checks for GET by ID, collections, create, update, delete, workflow actions, bulk operations, and async jobs.
- Handle `401`, `403`, and `404` consistently without exposing sensitive resources.
- Combine authorization with tenant isolation, optimistic concurrency, auditing, caching, and contract tests.

## 1. Core Principle: Permissions Do Not Belong Solely to Endpoints

Suppose an API exposes these routes:

```http
GET    /v1/orders
GET    /v1/orders/{orderId}
POST   /v1/orders
PATCH  /v1/orders/{orderId}
POST   /v1/orders/{orderId}/cancel
POST   /v1/orders/{orderId}/refunds
```

A naive check says “authenticated users can GET, anyone with role `operator` can PATCH.” Yet the same route may be called with `orderId` values belonging to **different tenants**, or by callers with **different relationships to the order**.

For example:

- **Customer A** can view their own orders, but must not view Customer B's orders simply by swapping the ID in the URL.
- **Support agents** may view an order's status in the tenant they serve, but should not necessarily see full payment details or private addresses.
- **Finance staff** can create refunds if authorized, within limits and valid order states.
- **Tenant A administrators** cannot read Tenant B's orders.
- **Background services** may need permission to process a specific job; a service token should not grant blanket access to all orders.

The right decision is not merely:

```text
allow = isAuthenticated(actor)
```

but rather closer to:

```text
allow = policy(
  subject,        // who is acting, and on behalf of whom?
  action,         // read, edit, cancel, refund, export...?
  resource,       // which specific resource and who owns it?
  context         // tenant, permissions, relationships, state, time...
)
```

**Principle:** allow **the right operation, on the right resource, under the right conditions**; deny ungranted cases by default.

## 2. Authentication, Authorization, Scope, and Ownership Differ

| Concept | Question Answered | Example | What It Does Not Guarantee |
|---|---|---|---|
| **Authentication** | Who is the caller? | Valid token for `user_17` | User can view all orders |
| **Authorization** | What may the caller do in this context? | `user_17` can view `ord_2048` | Token remains valid forever |
| **OAuth scope/permission** | What capability range was granted to the credential? | `orders:read` | Every order belongs to the caller |
| **Role** | What set of responsibilities does the caller hold? | `support_agent`, `finance_operator` | Same role can view every tenant |
| **Ownership/relationship** | How is the caller related to the resource? | `order.customerId = user_17` | Allowed to perform every action |
| **Tenant isolation** | Which organizational boundary holds the data? | `order.tenantId = tenant_A` | Two users in a tenant share all permissions |
| **Business state** | In which states is the action valid? | Cancel only when `status = draft` | A role lets a user bypass state |

A token carrying `orders:read` means the credential has scope to read orders, but **does not specify which orders**. If the server checks only the scope and loads `orders/{orderId}` by global ID, that is an object-level authorization flaw.

### Multi-Layered Checking Mechanism

```mermaid
flowchart TD
    A["Request reaches API"] --> B{"Authenticated<br/>per contract?"}
    B -->|No| C["401 / appropriate challenge"]
    B -->|Yes| D{"Credential scoped to<br/>call this operation?"}
    D -->|No| E["403 or existence-hiding policy"]
    D -->|Yes| F["Load resource within allowed<br/>tenant/permission scope"]
    F --> G{"Resource exists and<br/>caller has valid relationship?"}
    G -->|No| H["403 / 404 per policy"]
    G -->|Yes| I{"State and attributes<br/>allow operation?"}
    I -->|No| J["403 / 409 or appropriate error"]
    I -->|Yes| K["Execute with<br/>field-level controls"]
```

This diagram separates the questions for clarity. In implementation, the check order must be coordinated so it **does not leak resource existence** and avoids race conditions when data changes.

## 3. The Subject – Action – Resource – Context Model

A practical policy model examines four groups of data:

**Subject (`subject`):** `userId`, `clientId`, active tenant, roles, token scopes, active membership status, account attributes, and delegation capabilities.

**Action (`action`):** `orders.read`, `orders.create`, `orders.changeAddress`, `orders.cancel`, `refunds.create`, `orders.export`. Action names should express **business meaning**, not just HTTP methods.

**Resource (`resource`):** specific ID, `tenantId`, `customerId`, state, sensitivity level, parent/child links, amount, version, and governing attributes.

**Context (`context`):** timestamp, transaction state, authentication channel, delegation scope, active support assignment, financial limits, and device type when truly required by policy.

Illustrative hypothetical policy:

> Customer support staff in Tenant A have `orders.read` on orders in Tenant A if assigned to the corresponding support case; they do not automatically have `refunds.create`. Customers who own an order may run `orders.cancel` while the order is in `draft` and no other constraints block it.

### Illustrative Decision Table

| Subject | Action | Resource | Additional Condition | Outcome |
|---|---|---|---|---|
| Customer `u17` | `orders.read` | `u17`'s order in Tenant A | Valid membership | Allow |
| Customer `u17` | `orders.read` | `u28`'s order in Tenant A | No delegation | Deny |
| Customer `u17` | `orders.read` | Any order in Tenant B | Wrong tenant | Deny |
| Customer `u17` | `orders.cancel` | Own order | `status = draft` and policy allows | Allow |
| Customer `u17` | `refunds.create` | Own order | No refund permission | Deny |
| Tenant A support | `orders.read` | Tenant A order | Assigned to case | Allow appropriate fields |
| Tenant A support | `orders.read` | Tenant B order | No relationship | Deny |
| Tenant A finance | `refunds.create` | Tenant A order | Permitted, within limit, valid state | Allow |
| Tenant A admin | `orders.read` | Tenant B order | No cross-tenant agreement | Deny |

**Deny by default** is the safe baseline: if no explicit allow rule matches, do not execute the operation. Simply “finding no deny rule” is not enough to allow.

## 4. Authorize per Operation, Not Solely by HTTP Method

HTTP methods describe **protocol semantics**, not business permissions.

| Illustrative Endpoint | Permission to Check | Specific Data Affected |
|---|---|---|
| `GET /orders/{id}` | `orders.read` | Tenant, order owner, support assignment, field sensitivity |
| `GET /orders` | `orders.list` | Organization scope, per-item visibility, returned columns |
| `POST /orders` | `orders.create` | Target tenant, customer being ordered for, linked line items |
| `PATCH /orders/{id}` | **Field/action**-specific permissions | Address, notes, status, amount, ownership |
| `DELETE /orders/{id}` | `orders.delete` | Record retention rules, state |
| `POST /orders/{id}/cancel` | `orders.cancel` | Order owner/authorized staff, state |
| `POST /orders/{id}/refunds` | `refunds.create` | Tenant, actor, amount, approval threshold |
| `GET /orders/{id}/audit` | `orders.audit.read` | Permission for audit logs containing sensitive data |
| `GET /orders/{id}/invoice` | `invoices.read` | Relationship to specific invoice, tenant, download permission |

**Permission to PATCH** must not mean permission to edit every field. **Permission to POST** must not mean permission to issue a refund action. Even when endpoints share an HTTP method, policy must distinguish **business behavior**.

### Function-Level vs. Object-Level Permissions

Two distinct flaw classes:

- **Broken Function Level Authorization (BFLA):** caller accesses an unauthorized function—for example, a customer calling `POST /admin/reconcile` simply because the endpoint lacks a policy.
- **Broken Object Level Authorization (BOLA):** caller is allowed to call the order-reading function, but swaps `orderId` to read an order they do not own.

An API must block **both**. Checking roles in the router helps mitigate BFLA, but **does not replace** object checks in the service/data-access layer.

## 5. BOLA/IDOR: Changing the ID in the URL Must Not Change Permissions

Suppose `u17` is allowed to view order `ord_2048`. Valid request:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Authorization: Bearer <valid-user-token>
Accept: application/json
```

A client can manually change the URL to:

```http
GET /v1/orders/ord_9999 HTTP/1.1
Authorization: Bearer <same-valid-user-token>
Accept: application/json
```

If `ord_9999` belongs to someone else, **the token is still valid, yet permission to read this resource is not**. The server must deny per policy. Even if IDs are hard-to-guess UUIDs, they are **not an authorization mechanism**; IDs can leak via logs, links, emails, caches, or third-party integrations.

### Anti-Pattern: Checking Only Route-Level Permissions

```typescript
// WRONG: checks role then loads order by system-wide ID.
async function getOrder(request: Request) {
  const actor = authenticate(request);
  if (!actor.scopes.includes("orders:read")) {
    throw forbidden();
  }

  return database.orders.findById(request.params.orderId);
}
```

The problem: `orders:read` does not tell you whether `orderId` belongs to **the actor's tenant** or **authorized scope**.

### Safer Approach

```typescript
// Pseudocode: check scope + load within tenant + check object relationship.
async function getOrder(request: Request) {
  const actor = authenticate(request);
  requireScope(actor, "orders:read");

  const order = await database.orders.findOne({
    id: request.params.orderId,
    tenantId: actor.activeTenantId
  });

  if (!order) {
    throw notFound(); // Policy conceals existence outside tenant.
  }

  authorize(actor, "orders.read", order);
  return projectAllowedFields(actor, order);
}
```

This snippet is a **design pattern**; it omits token validation, standardized error handling, membership freshness, SQL parameterization, and operational details. The key point is that **the resource is located and checked within the permitted boundary**, and then only fields visible to the caller are returned.

### Why Check Relationships Even Within the Same Tenant?

Within an organization that has multiple teams, an agent may only be assigned to Customer A's cases. Adding only `tenant_id = :tenantId` does not stop that agent from reading Customer B's orders **in the same tenant** if policy requires assignment. Tenant isolation is the **minimum boundary**, not complete object authorization.

## 6. Tenant Isolation: Never Trust a Client-Supplied `tenantId`

Suppose the server authenticates a token for a user active in Tenant A. Request:

```http
GET /v1/orders?tenantId=tenant_B HTTP/1.1
Authorization: Bearer <token-of-tenant-A>
```

The server must **not** treat `tenantId` from the query string as an authority source. Values in URLs or bodies are **untrusted input**, even though they may be useful to identify which resource the caller wants to access.

### Server-Side Tenant-Scoped Queries

Illustrative query:

```sql
SELECT id, customer_id, status, total_amount
FROM orders
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id;
```

`:authorized_tenant_id` must come from **verified membership/tenant context**, never verbatim from `request.query.tenantId`. Query parameters must be bound via driver/ORM, never concatenated into SQL.

For lists:

```sql
SELECT id, customer_id, status, created_at
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND customer_id = :authorized_customer_id
ORDER BY created_at DESC, id DESC
LIMIT :limit;
```

This illustrates a “view only your own orders” rule. If support staff can view assigned orders, the query must adjust or add the **exact assignment condition**.

### Members of Multiple Tenants

A user may belong to both Tenant A and Tenant B. Do not allow every request to read data from both tenants merely because the token lists multiple tenants:

1. Caller selects an **active tenant** via the published mechanism.
2. Server verifies the caller **still holds valid membership** and permissions in that tenant.
3. Resources must belong to the active tenant unless an explicit cross-tenant policy exists.
4. Caches, cursors, audits, and quotas must also bind to the right tenant context.

A tenant ID in a URI such as `/tenants/tenant_A/orders/ord_2048` **does not prove** the caller belongs to Tenant A. It is a routing/identification parameter that must be verified.

## 7. Collection Endpoints Must Return Only the Authorized Subset

An API may enforce permissions well on `GET /orders/{id}` while forgetting to filter `GET /orders`. The list output might then expose customer names, order statuses, or payment amounts outside the caller's authority.

**Rule:** collection authorization is not just “may the caller invoke the list endpoint?”, but also **which items and fields may appear**.

### Filter Permissions Before Pagination

**Do not:**

1. Query 100 orders across the tenant.
2. Apply `LIMIT 20`.
3. Filter in application code to keep only orders the caller may view.
4. Return 3 items and claim “end of page.”

This breaks pagination, makes page sizes erratic, and indirectly leaks information about hidden records. Instead:

- Push **tenant and authorization predicates** into the data query wherever possible.
- Sort and paginate over the **authorized subset**.
- If policy requires complex per-item checks, use a strategy that prevents data leaks, keeps `cursor`/`hasMore` valid, and avoids returning unauthorized counts.
- Never return raw data expecting the frontend to hide items.

```mermaid
flowchart LR
  A["Subject + active tenant"] --> B["Establish authorized data scope"]
  B --> C["Apply request filters only within data scope"]
  C --> D["Sort per contract"]
  D --> E["Paginate over permitted set"]
  E --> F["Field-level projection"]
  F --> G["Scope-bound response / cursor"]
```

The diagram shows logical order; the database may optimize steps into a single SQL query, but the **observable result must match** the permission-bounded dataset.

### Counts, Aggregations, Search, and Autocomplete Must Also Be Scoped

It is not only `items`: `totalCount`, total revenue, customer counts, facets, and search suggestions can all leak data. For instance, a user allowed to see 10 orders receiving `totalCount: 120000` across the whole tenant suffers a **statistical leak** if they lack permission to know that figure.

Search queries, external indexes, caches, and analytics systems must enforce an equivalent scope, or follow an **explicitly approved aggregate disclosure policy**.

### Cursors Must Embed or Bind to the Right Scope

A server-issued cursor does not grant the client new permissions. If the client changes tenants, roles, or permissions while paginating, the server must verify the cursor **remains valid for the subject/tenant/filter/sort or snapshot policy**. Never allow a cursor from Tenant B to be used just because its signature is valid.

## 8. Creating Resources: Check Permissions on Parents, Relationships, and Assigned Fields

Not only **existing resources** need checks. When `POST` creates an order:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{
  "tenantId": "tenant_B",
  "customerId": "u28",
  "items": [{"sku":"SKU-51","quantity":2}]
}
```

If the caller is active in Tenant A, the server **must not** trust `tenantId: tenant_B` sent by the client. Determine the target tenant from trusted context, or explicitly verify permission to create on behalf of the specified tenant.

For `customerId`, the server must verify:

- May the caller create an order for this customer?
- Does the customer belong to a permitted tenant/relationship?
- Are referenced products, prices, addresses, promo codes, or payment methods valid and authorized?
- Which fields (`createdBy`, `tenantId`, `status`, `totalAmount`) are client-supplied vs. server-computed?

### Do Not Let Clients Assign System Properties

**Dangerous example:**

```json
{
  "tenantId": "tenant_B",
  "createdBy": "admin",
  "status": "paid",
  "totalAmount": 1,
  "isApproved": true
}
```

Valid JSON syntax does not mean the caller has permission **to set those fields**. Use input DTOs with permitted fields only, populate system metadata server-side, and validate referenced resource relationships.

### Creating Subresources Also Requires Parent Checks

`POST /orders/{id}/refunds` requires not only `refunds.create`, but also verifying:

- Order `{id}` falls within the permitted scope.
- The actor may create a refund for **that specific order**.
- The order, payment, and transaction being refunded have valid relationships.
- State, time window, limits, and remaining refundable amount permit it.
- Duplicate retries do not cause double refunds.

The ID in the URL specifies the **target object**, not proof that the actor is authorized on it.

## 9. Reading and Updating Individual Fields: Field-Level Authorization

Even when permitted to view a resource, a user may **not be allowed to see every attribute**. And someone allowed to edit a note is not necessarily allowed to edit the amount.

Suppose the internal record contains:

```json
{
  "id": "ord_2048",
  "tenantId": "tenant_A",
  "customerId": "u17",
  "status": "draft",
  "shippingAddress": {"city":"Hanoi","street":"12 Le Loi"},
  "paymentTokenReference": "paytok_internal_123",
  "fraudRiskScore": 0.82,
  "internalNote": "High-risk review",
  "totalAmount": 250000
}
```

A customer may only view `id`, `status`, their own address, and total amount. Never return the full object and “hide fields with CSS” on the frontend.

### Illustrative Field-Level Matrix

| Field | Customer (Owner) | Assigned Support | Finance | Control Objective |
|---|---|---|---|---|
| `id`, `status` | Read | Read | Read | Public within order scope |
| `shippingAddress` | Read, edit in draft | Read-only if case needs | Not by default | Personal data |
| `customerNote` | Read, edit per state | Read/edit per policy | Not needed | Purpose limitation |
| `totalAmount` | Read | Read | Read | Prevent direct write |
| `fraudRiskScore` | No | Not by default | Only with special role | Sensitive data |
| `internalNote` | No | Possible per case | Not by default | Internal data |
| `paymentTokenReference` | No | No | No or masked | Payment secret/technical ref |

This is a **hypothetical matrix**. What matters is that **read permissions differ from write permissions** and can vary by field, user, and context.

### Permission-Based Projection

```typescript
function toCustomerOrderView(actor: Actor, order: Order) {
  authorize(actor, "orders.read", order);

  return {
    id: order.id,
    status: order.status,
    totalAmount: order.totalAmount,
    shippingAddress: order.shippingAddress
    // Omit internalNote, fraudRiskScore, token reference.
  };
}
```

This is just a projection example. For systems with many roles, use **policy-driven schemas/serializers** rather than scattering `delete secretField` after building response objects. Adding a new field to an internal model **must not automatically expose it in the API**.

### PATCH Permissions by Field/Path

Request:

```http
PATCH /v1/orders/ord_2048 HTTP/1.1
Content-Type: application/merge-patch+json
If-Match: "order-rev-7"

{"shippingAddress":{"city":"Da Nang"},"totalAmount":1}
```

Even if the caller has `orders.changeAddress`, they **must not modify `totalAmount`**. The server must reject the entire request or follow a documented partial-processing contract; for an HTTP resource PATCH, **never silently apply half the patch and report success**.

With JSON Patch, check both **`path` and `from`** on `move`/`copy`; allowing an internal field to be copied into a public field while checking only the target path leaks data via copy. Check read/write permissions, allowed path lists, and the resulting schema.

## 10. Business Actions: Permission and State Validity Are Separate

For example, customer `u17` is permitted to request cancellation of their order, but the order has already shipped. There are two questions:

1. **Authorization:** is `u17` authorized to invoke `orders.cancel` on this order?
2. **Business invariant:** does the current state allow cancellation?

These can lead to different responses:

- Unauthorized to cancel: `403 Forbidden` or `404` per existence-hiding policy.
- Authorized to cancel, but state disallows it: `409 Conflict` with a stable code like `ORDER_NOT_CANCELLABLE`.
- Authorized and valid state: apply the change per contract.

**Do not use `403` for every business error, and do not use `409` to mask missing permission if it leaks resource state.** Policy determines check order and what information may be disclosed.

### Illustrative Policy for Cancel Action

```typescript
function authorizeCancel(actor: Actor, order: Order): void {
  assertTenantMembership(actor, order.tenantId);

  const isOwner = order.customerId === actor.userId;
  const hasDelegation = hasExplicitPermission(
    actor, "orders.cancel", order
  );

  if (!isOwner && !hasDelegation) {
    throw forbidden();
  }
}

function validateCancelState(order: Order): void {
  if (!["draft", "confirmed"].includes(order.status)) {
    throw conflict("ORDER_NOT_CANCELLABLE");
  }
}
```

Both functions are **pseudocode**. In real systems, roles/scopes, delegation, cancellation windows, payment states, limits, and ownership can be far richer. Not every `confirmed` order is cancellable; domain policy defines that.

### State Updates Must Be Protected at Commit Time

If Request A sees `status = draft`, Request B transitions it to `shipped`, and Request A still commits a cancellation, that is a **time-of-check/time-of-use (TOCTOU)** flaw. Use transactions, locks, or conditional writes checking version/state so **permissions and business invariants cannot go stale between check and update**.

## 11. What Parts Do RBAC, ABAC, and ReBAC Solve?

No single authorization model fits every system. They can be combined:

| Model | Core Idea | Example | Limit If Used Alone |
|---|---|---|---|
| **RBAC** (Role-Based Access Control) | Permissions by role | `finance_operator` can create refunds | Does not tell which order can be refunded |
| **ABAC** (Attribute-Based Access Control) | Permissions by subject/resource/context attributes | Matching tenant and amount below limit | Policies can be hard to govern and rely on accurate data |
| **ReBAC** (Relationship-Based Access Control) | Permissions by relationships among entities | User owns order or agent is assigned to case | Requires managing relationships and change propagation |
| **ACL / explicit grants** | Specific grant list per object | Document shared with `u28` | Can bloat and requires revocation management |
| **Scope-based capability** | Credential granted action range | Token has `orders:read` | Insufficient for object-level policy on broad tokens |

A combined policy:

```text
ALLOW orders.read(order) IF
    credential_has_scope("orders:read")
AND actor_has_membership(order.tenantId)
AND (
      order.customerId == actor.userId
   OR actor_assigned_to_case(order.caseId)
   OR actor_has_tenant_role("order_auditor")
)
AND order_is_visible_under_privacy_policy(actor)
```

This is a **hypothetical expression**, not a standard policy language. Every organization needs concrete rules, trusted input sources, missing-attribute handling, and permission update policies.

### Least Privilege and Deny by Default

- **Least privilege:** grant only the capability needed for the task, limiting scope and lifetime.
- **Deny by default:** if no explicit allow policy matches, deny.
- **Separation of duties:** sensitive actions may require splitting proposer and approver.
- **Explicit revocation:** revoked permissions must take effect within an interval aligned with risk.
- **Defense in depth:** router, service, database, and downstream services all honor boundaries, backed by **one consistent policy source** so layers do not interpret rules differently.

## 12. Where Policy Is Enforced: PEP, PDP, and Trust Boundaries

A large architecture may separate:

- **PEP (Policy Enforcement Point):** intercepts requests and **enforces** allow/deny decisions at the gateway/service/resource layer.
- **PDP (Policy Decision Point):** evaluates policy from subject, action, resource, and context.
- **Policy data / relationship store:** source of memberships, permissions, relationships, and limits.

```mermaid
sequenceDiagram
    participant C as API consumer
    participant G as Gateway
    participant S as Order service (PEP)
    participant P as Policy engine (PDP)
    participant D as Database
    C->>G: Request + credential
    G->>G: Authenticate / block clearly forbidden routes
    G->>S: Verified subject context
    S->>D: Load resource in tenant scope
    D-->>S: Order + attributes
    S->>P: Can subject perform action on order?
    P-->>S: ALLOW / DENY + policy metadata
    alt ALLOW
      S->>D: Execute constrained operation
      S-->>C: Field-filtered response
    else DENY
      S-->>C: 403/404 per policy
    end
```

The diagram shows **one way of organizing components**, not a mandate that every request make a network call to an external PDP. Policies may be embedded in-process, cached safely, compiled into SQL rules, or run in a hybrid model.

### Why Is the Gateway Not Enough?

The gateway typically knows tokens, routes, and scopes; it **does not necessarily know `order.customerId`, order status, case assignments, or modified fields**. Route checks at the gateway are therefore **one screening layer**. The service close to the data must enforce object/action/field-level policies.

### Why Are Controller-Only Checks Not Enough?

A service may be invoked from:

- REST controllers.
- Job schedulers.
- Event consumers.
- Internal gRPC endpoints.
- Admin tools.
- Batch imports or webhooks.

If authorization lives only in one controller, other entry points can bypass it. Place **policy enforcement at the use-case/service/data boundary** shared by all paths, alongside outer route blocking.

### What If the PDP Is Unavailable?

Never default to **allow** just because the policy service timed out. For sensitive actions, default to **deny/fail closed** or a risk-assessed fallback such as a narrowly scoped, still-valid decision cache. Distinguish **policy infrastructure errors** from missing resources for proper monitoring and internal retry behavior.

## 13. Concurrency and TOCTOU: Permissions Can Change Mid-Flight

An update request may pass through several steps:

1. Read order `ord_2048`.
2. Check tenant, ownership, role, and state.
3. Calculate updated amounts.
4. Persist data and emit events.

Between step 2 and step 4:

- The user may be removed from the tenant.
- The support case may be reassigned to another agent.
- The order's owner/manager may change.
- Another request may ship or refund the order.
- The resource revision may change.

### Atomic Controls at Write Time

Example updating an order editable when `status = 'draft'` at the expected revision:

```sql
UPDATE orders
SET shipping_city = :new_city,
    revision = revision + 1
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND customer_id = :authorized_customer_id
  AND status = 'draft'
  AND revision = :expected_revision;
```

If affected rows equals 0, the resource may not exist in scope, permission/ownership/state may have changed, or the revision may be stale. **Do not guess the cause** solely from affected rows; use a clear error policy and safely re-read if differentiation is required.

`If-Match` with a strong ETag is a standard HTTP tool to prevent **lost updates**. However, it **does not replace authorization**. Even with a matching ETag, the actor must still be authorized. Preconditions and commits must be coordinated atomically.

### Revoking Permissions While Requests Are In Flight

There is no zero-cost way for every distributed system to revoke permissions **instantaneously** in all cases. Define rules by risk level:

- When tokens and memberships are revalidated.
- Which sensitive permissions require live reads or policy versioning.
- What TTL and invalidation govern authorization decision caches.
- At which checkpoints long-running jobs recheck permissions.
- How in-flight requests and previously generated artifacts are handled when permissions change.

These rules are part of the **security model and operational contract**, not mere implementation details.

## 14. Batch and Bulk APIs: Per-Item Authorization

Suppose a client wants to update the status of multiple orders:

```http
POST /v1/orders/bulk-actions HTTP/1.1
Content-Type: application/json

{
  "action": "cancel",
  "orderIds": ["ord_2048", "ord_3001", "ord_9999"]
}
```

The caller may be allowed to cancel `ord_2048`, forbidden from cancelling `ord_3001`, and barred from seeing `ord_9999`. **Never permit the entire batch just because the first item is valid.**

Two common policies:

1. **Atomic all-or-nothing:** check every item; if any item is invalid or unauthorized, **commit nothing**.
2. **Per-item result:** process each item independently, returning status/code per permitted ID and clearly reporting partial success.

Example per-item contract:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "results": [
    {"id":"ord_2048","result":"cancelled"},
    {"id":"ord_3001","result":"denied","code":"ACTION_NOT_ALLOWED"},
    {"id":"ord_9999","result":"not_found","code":"RESOURCE_UNAVAILABLE"}
  ]
}
```

This is just **one endpoint design**, not a rule that `200` suits every bulk API. **Do not disclose that an unauthorized item actually exists** if policy requires hiding existence; use a uniform `RESOURCE_UNAVAILABLE` in external responses.

For thousands of IDs, add item limits, cost controls, idempotency keys, quotas, and reconciliation when a batch times out mid-way. If all-or-nothing, rollback across the batch must genuinely hold, including event publication.

## 15. Subresources, Foreign Keys, and Multi-Resource Relationships

A nested URI such as:

```http
GET /v1/orders/ord_2048/payments/pay_9 HTTP/1.1
```

must verify:

- Can the caller read order `ord_2048`?
- Does payment `pay_9` **actually belong to order `ord_2048`**?
- Can the caller read **payment details**?
- Do both payment and order belong to a valid tenant/scope?
- Does the response contain sensitive fields visible only to finance?

**Do not check only the parent permission and then load the child by global ID.** If the payment ID belongs to another order, the response can leak data even though the route appears order-scoped.

SQL example:

```sql
SELECT p.id, p.status, p.amount
FROM payments p
JOIN orders o ON o.id = p.order_id
WHERE o.id = :order_id
  AND p.id = :payment_id
  AND o.tenant_id = :authorized_tenant_id
  AND p.tenant_id = :authorized_tenant_id;
```

This is baseline relationship scoping; accessing payments may require additional roles and policies. If the database lacks `p.tenant_id`, do not invent phantom columns—design constraints and relationships matching the real schema.

### Foreign Keys Do Not Replace Authorization

A database FK guarantees the referenced row exists and follows schema integrity, but **does not know whether the actor is allowed to link that reference**. When a client submits `paymentMethodId` or `shippingAddressId`, the server must verify permission to use it and corresponding ownership/tenant, not just existence.

## 16. Background Jobs, Exports, and Download URLs

Authorization does not end when an API returns `202 Accepted` or `201 Created` for a job.

Example:

```http
POST /v1/order-export-jobs HTTP/1.1
Content-Type: application/json
Authorization: Bearer <token>

{
  "filter": {"status":"confirmed"},
  "format": "csv"
}
```

At job creation, the server must check:

- Does the actor have `orders.export`?
- Are filters, sorts, and field selections constrained to permitted resources?
- Does exported data require redaction of sensitive columns?
- **Which scope** will the job use if the user's membership changes?
- Are quotas and data-processing purposes satisfied?

### Workers Must Never Run with “Whole-DB” Access and Forget Filters

A dangerous pattern is pushing raw filters onto a queue, then having a worker with broad service credentials use that filter to export an entire tenant or all tenants. The worker must enforce the **server-established authorized scope**, and recheck permissions if jobs are long-running or data is sensitive.

### Downloading Artifacts Also Requires Authorization

`GET /v1/order-export-jobs/job_72/download` must verify:

1. Job `job_72` belongs to the caller's tenant/scope.
2. The caller is allowed to view or download **that specific job's output**.
3. Permissions have not been revoked per policy; job status is completed.
4. File retention/expiry is respected.
5. Storage URLs cannot be used to bypass permissions.

A **signed URL** acts as a time-bounded bearer capability. Restrict expiration, object, method, and usage scope whenever possible; avoid logging or sharing publicly. **Having signed URLs does not remove the need for authorization** when creating URLs, serving pages that issue URLs, or managing revocation.

### Webhooks and Callbacks

When data is pushed to external systems via webhooks, verify tenant subscriptions, permitted event types, field filtering, and secret/destination protection. The service token used for delivery must never implicitly span **every tenant's data**.

## 17. Service-to-Service Calls and On-Behalf-Of Delegation

An integration often spans multiple hops:

```text
Mobile app → API Gateway → Order Service → Payment Service
```

Downstream, Payment Service may receive Order Service's service token. However, **which service is calling** and **who initiated the original action** are two distinct contexts.

### Three Questions to Clarify

1. Does Order Service have technical permission to call Payment Service?
2. Does the original user/tenant have permission to pay/refund **that specific order**?
3. Must Payment Service independently check ownership/amount/state and live permissions?

If Order Service merely forwards `userId` and `tenantId` in an HTTP body supplied by the initial client, Payment Service must not treat that as verified truth. Use **verifiable delegation context** (e.g., a downstream token with proper audience/claims/scopes or a clear trusted-service model), rather than promoting arbitrary client headers into authority.

### Tokens Must Be Verified in the Right Context

For bearer/JWT or OAuth tokens:

- Validate signature/trust source per configuration, issuer, audience, expiry, and relevant constraints.
- Reject algorithms or keys outside the trusted allowlist.
- Distinguish user tokens, service tokens, and delegation/on-behalf-of tokens.
- Never treat `role` or `tenantId` passed in body/query as verified claims.
- Even when a token carries broad scopes, **enforce object/action checks** per domain rules.

A token claim may grow stale after membership is revoked; depending on risk, use short-lived tokens, introspection, or server-side policy/membership checks.

## 18. `401`, `403`, or `404`? Errors Must Also Protect Privacy

Common HTTP responses:

| Status | Meaning | Illustrative Scenario |
|---|---|---|
| **`401 Unauthorized`** | Request lacks valid authentication credentials per scheme | Missing or invalid token |
| **`403 Forbidden`** | Server understands request but refuses to authorize it | Authenticated user lacks permission for the action |
| **`404 Not Found`** | No representation/resource found in disclosed scope | ID missing, or server **intentionally conceals** forbidden resource |
| **`409 Conflict`** | Resource state conflict when caller may know the state | Authorized order already shipped, cannot cancel |
| **`412 Precondition Failed`** | HTTP `If-Match` precondition failed | Order ETag changed |
| **`429 Too Many Requests`** | Caller exceeded API rate limit/quota | Rate limit; **does not replace** authorization |
| **`405 Method Not Allowed`** | Method unsupported for route per contract | No PATCH on that endpoint |

**`401` does not mean “token present but lacks permission.”** It concerns authentication and usually accompanies an appropriate `WWW-Authenticate` challenge per the HTTP authentication framework.

### `401` When Unauthenticated

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTHENTICATION_REQUIRED"
}
```

### `403` When Identified but Not Permitted

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/action-forbidden",
  "title": "Action not permitted",
  "status": 403,
  "code": "ACTION_NOT_ALLOWED"
}
```

### `404` to Avoid Confirming Resource Existence

If a Tenant A user sends `GET /v1/orders/ord_B` where the ID belongs to Tenant B, the server may deliberately return:

```http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/resource-unavailable",
  "title": "Resource not found",
  "status": 404,
  "code": "RESOURCE_UNAVAILABLE"
}
```

To an unauthorized client, this response **does not confirm whether the ID exists anywhere in the system**. This design choice reduces **resource enumeration**. Keep behavior consistent across GET/detail/list/count/actions and reasonably across timing/metadata; returning a generic 404 alone cannot eliminate every side channel.

### Distinguishing `403` and `409` Without Leaking State

If a user lacks permission on order `ord_B`, the server **must not** return `409 ORDER_ALREADY_SHIPPED`, inadvertently confirming the order exists and is shipped. Check permission/visibility before revealing business-state errors, or map errors according to a clear security policy.

## 19. Caching, CDNs, and Authorized Data

Even if a service enforces authorization properly, the system can still leak data if responses are cached incorrectly.

Example:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Authorization: Bearer <user-A-token>
```

If a CDN or cache keys solely on `/v1/orders/ord_2048` and serves the private body to User B, **origin authorization has been bypassed at the distribution layer**.

### Data-Safe Caching Policies

- For personal order data, use `Cache-Control: private, no-store` as appropriate; `no-store` instructs caches not to store the response.
- Never use `Cache-Control: public` on responses containing personal/tenant data just because GET is “safe.”
- If server-side caching is used, keys and invalidation must bind to **tenant, subject/permission or data scope**, representation, and policy version.
- `Vary: Authorization` is not a complete cure for every cache/proxy pitfall; caching behavior must still follow actual HTTP semantics and architecture.
- When permissions are revoked, define how long cached decisions/responses stay valid and provide invalidation.
- `ETag` and conditional GET must never return `304` confirming a forbidden resource without evaluating current permissions.

**Never turn a cache hit into an authorization bypass.** For sensitive data, skip shared caching if isolation cannot be proven.

## 20. Privacy, Data Minimization, and Auditing

Authorization asks “is access permitted?”, while privacy also asks “**should this data be processed, retained, and disclosed for the current purpose?**” Permission to read a record does not mean every field is needed for the operation.

### Minimization Principles

- Return only fields the client needs and is authorized to see; avoid defaulting to `SELECT *` and serializing everything.
- Never expose personal data in error `detail`, stack traces, analytics, or response headers.
- Constrain exports by purpose, scope, retention, and download permission.
- Define which sensitive fields are masked (`masking`), omitted (`omission`), or provided only in aggregate.
- For search/autocomplete endpoints, verify snippets and facets do not expose names, emails, or phone numbers outside authorized scope.

### What Should an Audit Trail Record?

An appropriate audit event might look like:

```json
{
  "occurredAt": "2026-11-27T07:20:00Z",
  "actorId": "u17",
  "activeTenantId": "tenant_A",
  "action": "orders.cancel",
  "resourceType": "order",
  "resourceId": "ord_2048",
  "decision": "DENY",
  "reasonCode": "NOT_OWNER",
  "requestId": "req_871",
  "policyVersion": "orders-policy-2026-11"
}
```

This is an example schema. Logs require proper access control and retention; **never log full request bodies, tokens, payment data, or unnecessary PII**. Avoid using high-cardinality IDs such as `resourceId`/`requestId` as metric labels. Record denial reasons using **stable internal codes** for operations investigation while keeping public error codes generic where needed.

### Audit Logs vs. Metrics vs. Traces

- **Audit log:** who requested what action on which resource, and the outcome—requires strict access control.
- **Metrics:** denied/allowed rates by route, action, and tenant tier—use low-cardinality labels.
- **Traces:** correlation IDs and cross-service latency—never substitute for proof of authorization.

## 21. Performance Without Compromising Authorization

Object-level authorization may require extra lookups for roles, memberships, and relationships. Checking thousands of items in a collection via individual RPCs causes **N+1 authorization** and high latency. Design for both correctness and speed.

### Common Techniques

1. **Push predicates down to data queries**: add tenant, owner, and assignment/ACL joins so the DB filters before pagination.
2. **Batch policy checks** for ID lists when supported by the policy engine with accurate scoping.
3. **Short-lived decision caching** keyed by subject/action/resource/policy version, with TTL and invalidation; avoid letting caches grant access after revocation.
4. **Scoped read models** safely updated when relationships/roles change; publish freshness bounds.
5. **Indexes on tenant + query predicates** to avoid full-table scans.
6. **Resource caps and quotas** on lists/exports so complex permission queries cannot become a DoS vector.

### Illustrative SQL: Membership/Assignment

```sql
SELECT o.id, o.status, o.created_at
FROM orders o
WHERE o.tenant_id = :authorized_tenant_id
  AND (
    o.customer_id = :actor_user_id
    OR EXISTS (
      SELECT 1
      FROM support_assignments a
      WHERE a.order_id = o.id
        AND a.assignee_user_id = :actor_user_id
        AND a.active = TRUE
    )
  )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :page_limit;
```

This is a hypothetical policy example, not SQL runnable against every schema. What matters: **queries use explicit permission predicates bound from authenticated context**, and policy semantics stay identical across detail GET, list, count, and export.

### Row-Level Security (RLS)

Some databases support **Row-Level Security** to enforce permission conditions at the storage layer. RLS provides an extra defense layer, provided you:

- Set the tenant session context/role properly and prevent connection reuse from mixing contexts.
- Enforce **operation/field** permissions, not only row visibility.
- Understand service-account privileges and policy bypass paths.
- Test tenant isolation across batch jobs and workers.

RLS does not handle full domain rules like “refund only when amount is under limit and payment is settled”; business policy is still required.

## 22. Policy Governance, Permission Changes, and Compatibility

Permissions are also part of a changeable contract. For instance, a new release requiring `refunds.approve` for large refunds can cause legacy clients to start receiving `403`, even when request schemas are unchanged.

### Managing Policy as Part of the Product

- Maintain an **action catalog** describing who can do what.
- Distinguish system-wide roles from tenant-scoped roles.
- Document who grants permissions, whether approval is required, and expiration rules.
- Test policies as rigorously as schemas and business invariants.
- Maintain **policy version/decision audits** to investigate behavioral changes.
- Roll out sensitive changes with observability and rollback plans.
- Keep docs current for `401`/`403`/`404`, scopes, and redacted fields.
- Never ask for or collect permissions clients do not need; avoid overly broad tokens “for convenience.”

### How OpenAPI Helps

Example:

```yaml
paths:
  /v1/orders/{orderId}:
    get:
      security:
        - OAuth2:
            - orders:read
      description: >
        Requires orders:read AND permission to read this specific order.
        Data visibility is tenant- and relationship-scoped.
      responses:
        '200':
          description: Order fields visible to the caller
        '401':
          description: Authentication required
        '403':
          description: Insufficient permission
        '404':
          description: Order not visible or not found
  /v1/orders/{orderId}/cancel:
    post:
      security:
        - OAuth2:
            - orders:cancel
      description: >
        Scope alone is insufficient. The caller must be allowed
        to cancel the specified order in its current state.
      responses:
        '409':
          description: Order state disallows cancellation
```

This is an **illustrative snippet**, not a complete OpenAPI contract (missing security schemes, parameters, schemas, responses, etc.). Crucially, `security` with scopes describes only **token preconditions**; **resource-specific policies** must be added in descriptions and tests.

## 23. Testing Authorization: Test Denial Cases Too

Testing “users can read their own orders” is necessary but insufficient. Severe bugs hide in **negative cases**.

### Contract Test Matrix

| Context | Request | Expected Result |
|---|---|---|
| No token | GET order | 401 + proper challenge |
| Expired / wrong-audience token | GET order | 401, no content leaked |
| Read scope, own order | GET detail | 200 with permitted fields |
| Read scope, someone else's order in same tenant | GET detail | Denied per policy |
| Read scope, order in another tenant | GET detail | Denied; existence not leaked |
| Swapped `orderId` in URL | GET detail | Object auth not bypassed |
| Missing refund scope | POST refund | 403 or existence-hiding response |
| Has scope, unassigned to case | GET another case's order | Denied |
| Can view status, not payment | GET order/payment | Sensitive fields/endpoint denied or redacted |
| Customer sends fake `tenantId` | POST create order | Resource never created in fake tenant |
| Customer PATCHes `totalAmount` | PATCH order | Rejected; never half-commits |
| Authorized order already shipped | POST cancel | State error per policy, e.g. 409 |
| Unauthorized AND shipped | POST cancel | Do not leak sensitive state |
| List in tenant | GET collection | Only permitted items/fields |
| Filter/count/facet on forbidden data | GET search/count | No leaked aggregates or metadata |
| Cursor switched across tenants | GET next page | Denied; no data leaked |
| Nested payment ID not belonging to order | GET subresource | Denied or 404 |
| Bulk with allowed and forbidden IDs | POST bulk | Atomic or per-item per policy; no privilege expansion |
| Export job created by another user | GET/download job | Denied even if job ID guessed |
| Permission revoked mid-job | Download output | Follows revocation policy |
| Cache holds User A's response | GET by User B | Never receives User A's data |
| Concurrent ownership/state update | PATCH/cancel | Policy never bypassed via TOCTOU |
| Internal service without valid end-user context | Refund/exports | Service token never implies full user access |
| PDP timeout error | Sensitive operation | Never defaults to allow |
| New field added to DB model | GET response | New field not automatically exposed |

### Negative Test Examples in Pseudocode

```typescript
test("cross-tenant access is denied", async () => {
  const tokenA = await tokenFor({ userId: "u17", tenantId: "tenant_A" });

  const response = await api.get("/v1/orders/ord_in_tenant_B", {
    authorization: tokenA
  });

  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toHaveProperty("shippingAddress");
  expect(response.body).not.toHaveProperty("paymentTokenReference");
});

test("read scope does not grant refund permission", async () => {
  const token = await tokenFor({
    userId: "u17",
    scopes: ["orders:read"],
    tenantId: "tenant_A"
  });

  const response = await api.post(
    "/v1/orders/ord_2048/refunds",
    { amount: 10000 },
    { authorization: token }
  );

  expect(response.status).toBe(403);
});
```

These are **test pseudocode** against a hypothetical API; in a real system, the contract should lock down exact `403` vs. `404` rather than letting tests accept both. Each test should seed independent fixtures and verify **no database/outbox side effects** after denial.

### Property-Based and Relational Testing

Across sets of users, tenants, orders, and actions, generate combinations to verify invariants:

- No user can read/modify another tenant's orders without an explicit cross-tenant grant.
- Removing a scope never increases permissions.
- Removing a membership never creates new permissions.
- Changing `orderId` to an unrelated object never flips deny to allow.
- Adding sensitive fields to internal models never leaks them into public responses.
- If a policy flips from allow to deny, new requests are blocked within the documented freshness window.
- REST, worker, and internal RPC paths do not yield conflicting decisions for the same actor/resource/action unless explicitly designed.

Combine policy-engine unit tests, HTTP/database integration tests, and load tests for complex authorized list queries. Unit-testing `authorize` alone misses cache or controller bypasses.

## 24. Scenario Exercises

Use this hypothetical model: Tenant A has customer `u17`, customer `u28`, and support agent `agentA`; Tenant B has order `ord_B`. `u17` owns `ord_2048`, `u28` owns `ord_3001`. Agents can view orders only while assigned to the case. Customers can read, edit address in draft, and request cancellation per policy; they cannot create refunds.

**Q1.** `u17` has a valid token with `orders:read` and calls `GET /orders/ord_3001`. Is checking scope sufficient? What else must be checked?

**Q2.** Tenant A's administrator sends `GET /orders/ord_B`, where `ord_B` belongs to Tenant B. Why is Tenant A admin permission insufficient?

**Q3.** A list endpoint filters by tenant but not by assignment. `agentA` can see colleagues' orders in the same tenant. What flaw is this?

**Q4.** `u17` is allowed to PATCH the address but also sends `"totalAmount": 1`. Why is a generic `orders.update` check insufficient?

**Q5.** An order owned by `u17` has moved to `shipped`. When can `409` be returned, and when must this state not be disclosed?

**Q6.** `GET /orders/{id}/payments/{paymentId}` checks order permissions but fetches the payment solely by `paymentId` without checking the relationship. What is the risk?

**Q7.** `u17` sends `POST /orders` with `tenantId = tenant_B`. From what source should the server determine the order's tenant?

**Q8.** A list endpoint filters items by permission after `LIMIT 20`. Why do pagination and counts break?

**Q9.** Some orders are denied, yet `GET /orders/count` still returns the tenant-wide total. What can leak?

**Q10.** Request A checks that the actor is still assigned to a case, then B revokes the assignment before A commits. What must the design prevent?

**Q11.** An export job was created while an employee had permission; hours later the permission is revoked, yet the download link still works. What policy is needed?

**Q12.** The gateway already checked the JWT and `orders:read`. Why does Order Service still need authorization?

**Q13.** A batch contains two permitted IDs and one forbidden ID. How should the server behave?

**Q14.** A CDN caches personal order responses solely by URI. Another user receives cached data. Where is the bug?

**Q15.** The API returns `409 “Order already shipped”` to an out-of-tenant customer trying to cancel a guessed order ID. Why is this a leak?

### Answers and Explanations

1. **No.** Verify `ord_3001` is in the permitted tenant/scope and that `u17` has an allowing relationship/policy. Scope does not grant access to every object.
2. Admin roles are **tenant-scoped** unless an explicit cross-tenant grant exists. Never treat `"admin"` as unconditional system-wide access.
3. **Incomplete object-level authorization** within the tenant; assignment filtering is part of the policy limiting which orders agents may view.
4. **Field-level authorization / mass assignment:** permission to edit an address differs from permission to edit total amount. Reject unauthorized changes; never half-commit a patch.
5. If `u17` has permission to view/act on the order, **`409`** indicates a non-cancellable state. If the caller lacks permission, do not reveal `shipped`; return deny/`404` per policy.
6. Risk of reading a **payment belonging to another order** (BOLA on nested resource). Verify the child belongs to the parent and check payment read permissions.
7. From the **verified tenant/membership context**, never trusting client-supplied `tenantId`. Creating on behalf of another tenant requires an explicit grant.
8. Because the system **paginates before filtering permissions**, pages lose valid items and `hasMore`/counts become inaccurate. Filter the permitted set before pagination.
9. **Statistical leakage** of order counts/existence the caller has no right to know. Counts and facets must enforce matching policy.
10. Prevent **TOCTOU** using transactions/conditional updates, risk-appropriate policy freshness/revalidation, and consistent commit boundaries.
11. Policies for **revocation, signed URL TTL, artifact download authorization, retention, and rechecks** at download; do not treat job creation permission as permanent download permission.
12. The gateway lacks **ownership, relationships, state, fields, and resource-specific rules**. The service must enforce policy where the resource is used.
13. Per contract: **all-or-nothing** or **per-item result**, always checking every ID and avoiding disclosing existence of unauthorized items. Never allow the whole batch because one item is valid.
14. Missing **cache isolation** by subject/tenant/permission or failure to prevent caching/serving private responses. Enforce proper cache controls and never bypass auth.
15. A `409` confirms **the order exists and is shipped** to an unauthorized caller; check visibility before returning state errors, or conceal with `404`/`403`.

## 25. Pre-Release Implementation and Testing Checklist

- [ ] Catalog of **business actions** and per-operation policies, not just method/route mapping.
- [ ] Tokens validated for issuer/audience/scope; authentication is not mistaken for authorization.
- [ ] Every request to a specific object enforces **tenant + ownership/relationship + action checks**.
- [ ] Lists, counts, search, aggregations, and exports operate strictly on the **permitted resource set**.
- [ ] Client-supplied object IDs, tenant IDs, and parent IDs never grant permissions.
- [ ] Creates check permissions on parents, foreign keys, and client-writable values.
- [ ] Read responses apply **field-level projection/masking**; new fields are not exposed automatically.
- [ ] PATCH/PUT check permitted fields/paths; unauthorized edits to metadata, amounts, or owners are blocked.
- [ ] Actions like cancel/refund enforce **dedicated permissions** and business state without conflating `403`/`409`.
- [ ] Permission, precondition, and state checks coordinate **atomically** on writes to prevent TOCTOU.
- [ ] Batch behavior (all-or-nothing or per-item) is documented; every ID is checked.
- [ ] Nested resources verify parent–child links and child permissions.
- [ ] Jobs, artifacts, signed URLs, and webhooks enforce tenant/privacy policies beyond creation.
- [ ] Internal services do not implicitly wield end-user authority; delegation context is trusted and properly scoped.
- [ ] `401`/`403`/`404` handled intentionally without disclosing unauthorized resources.
- [ ] Caches, cursors, and ETags cannot bypass authorization or leak data.
- [ ] PDP/permission caches define fail-closed policy, TTL/revocation, and infrastructure error observability.
- [ ] Audit records necessary actor/action/resource/decision without logging excessive PII/secrets.
- [ ] Negative tests cover **same role–different owner**, cross-tenant, fields, batch, nested, and concurrency.
- [ ] Plans exist for policy versioning, permission changes, consumer communication, and regression tests.

**Conclusion:** Proper API authorization checks **who** is asking, **what** they are doing, on **which resource**, in **what context**, and only reads/modifies/returns **permitted data**. Tokens, scopes, or roles are necessary in many designs, yet **they never replace object- and field-level permissions**. Applying deny-by-default, tenant/relationship scoping, action-specific checks, concurrency control, cache isolation, and negative testing prevents BOLA/BFLA, protects privacy, and keeps API contracts safe and reliable as integrations grow.
