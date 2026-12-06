# Designing Authorization by Role, Scope, and Access Context

A valid access token does not mean the caller is allowed to view every order. An employee with the `sales-manager` role is not necessarily permitted to edit orders for every organization. And an application granted the `orders:read` scope may only be allowed to read **a specific set of resources** within the agreed boundary.

In integration APIs, an access decision usually depends **simultaneously** on multiple factors: subject, application, operation, resource, tenant, ownership relationship, business state, timing, and trusted context sources. If a design stops at asking “does the token have the right role or scope?”, the system is prone to **cross-tenant access**, **broken object-level authorization**, and **data leakage** through lists, aggregations, or caches.

The lesson **“Designing Authorization by Role, Scope, and Access Context”** belongs to the **Authorization, Data Isolation, and Privacy** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. The goal is to treat authorization as **part of the API communication contract**, alongside HTTP methods, resources, status codes, error schemas, performance, and reliability.

Running scenario: organization `org_a` uses Sales Portal to manage orders. Employee `usr_17` can view and confirm certain orders; `usr_28` is an accountant and may only view payment-related data; the `partner-erp` service is allowed to synchronize data as permitted by the B2B contract. Data belonging to `org_b` must be isolated from `org_a`.

After this lesson, you will know how to:

1. Distinguish roles (RBAC), token scopes, attributes/context (ABAC), and resource relationships (ReBAC).
2. Build an authorization decision from **subject + action + resource + context**, instead of checking only a permission string.
3. Design authorization enforcement points at the gateway, service, and data-access layer.
4. Apply authorization consistently across single-object reads, lists, search, exports, and write operations.
5. Avoid data leaks via response bodies, headers, errors, caches, logs, or record counts.
6. Publish, test, and evolve authorization policies without breaking integrations.

## 1. An Authorization Decision Must Answer Multiple Questions

Suppose we receive a request:

~~~http
PATCH /v1/organizations/org_a/orders/ord_517 HTTP/1.1
Host: api.example.com
Authorization: Bearer <redacted-access-token>
Content-Type: application/merge-patch+json
If-Match: "order-8"

{
  "deliveryNote": "Deliver before 5 PM"
}
~~~

The Orders API needs to evaluate at least:

| Component | Question |
| --- | --- |
| **Subject/principal** | Which user or service has been authenticated? |
| **Client** | Which application is making the call? |
| **Action** | Does this require read permission, updating the delivery note, or changing state? |
| **Resource** | Who does order `ord_517` belong to, and what attributes does it have? |
| **Tenant** | Is the caller validly active in `org_a`? |
| **Relationship** | Is the caller assigned to the order or in an allowed team? |
| **State** | Is the order still in a state that allows editing the delivery note? |
| **Context** | Are there constraints on time, authentication session, assurance level, access source, or approval workflow? |
| **Effect** | If permitted, which fields may the response contain? |

Checking `scope=orders:write` alone is not enough. Scope typically indicates **the range of access granted to the token/client**, while actual permission for a given order depends on the resource and policy at the resource server.

### Thinking in a Four-Tuple

A simple way to model this:

~~~text
Decision = authorize(subject, action, resource, context)
~~~

For example:

~~~text
subject  = user usr_17, tenant org_a, client sales-portal
action   = order.update_delivery_note
resource = ord_517, ownerTenant org_a, assignedTeam sales-north
context  = activeMembership, freshPolicy, orderStatus confirmed
result   = PERMIT or DENY
~~~

This result is the **authorization decision**, not the complete HTTP response. After evaluation, the API still must execute business logic, record audit entries, choose the appropriate status/headers/body, and protect returned data.

## 2. Authentication, Authorization, Scope, and Role Are Not the Same

| Concept | Meaning | Example |
| --- | --- | --- |
| **Authentication** | Proving identity or credentials under the chosen mechanism | Valid JWT access token, mTLS workload |
| **Authorization** | Deciding whether a subject may perform an action on a resource | `usr_17` is allowed to view `ord_517` |
| **Role** | A group of permissions by function/responsibility, usually within a scope | `sales-operator` of `org_a` |
| **Scope** | The range of access granted to a token/client under the OAuth/API contract | `orders:read` |
| **Relationship** | The link between a subject and a resource | Order handler, record owner |
| **Context** | Specific conditions when the request is evaluated | Active tenant, order status, timestamp |
| **Privacy rule** | Limits on purpose, data fields, and information usage | Accountants see only necessary data |

**Authentication is an essential prerequisite, but it does not guarantee authorization.** A token for `usr_17` may be completely valid, yet accessing `ord_901` belonging to `org_b` must still be denied.

Similarly, a person's role in `org_a` does not necessarily apply in `org_b`. An unscoped string `"admin"` can be ambiguous: is this system-wide admin, organization admin, or team admin?

## 3. RBAC: Role-Based Access Control

**Role-Based Access Control (RBAC)** groups permissions by role, then assigns roles to subjects within the corresponding scope.

~~~mermaid
flowchart LR
    U["User usr_17"] --> M["Membership in org_a"]
    M --> R["Role sales-operator"]
    R --> P1["orders.read"]
    R --> P2["orders.update_delivery_note"]
    R --> P3["orders.request_confirmation"]
~~~

Instead of assigning individual permissions to thousands of employees, the system defines:

| Illustrative Role | Typical Permissions |
| --- | --- |
| `sales-viewer` | Read permitted orders |
| `sales-operator` | Read orders, edit delivery notes within assigned scope |
| `sales-manager` | Read team orders, assign staff, approve operations within limits |
| `finance-viewer` | View permitted financial data |
| `tenant-admin` | Manage members and certain settings of **that tenant** |

This table is only an initial **role-to-permission mapping**. “Having a permission” does not prove every resource of that type is allowed: you still must check organization, assigned team, state, and object relationship.

### Roles Must Be Scoped

Do not store only:

~~~json
{"userId":"usr_17","roles":["admin"]}
~~~

in a multi-tenant system. A clearer model:

~~~json
{
  "userId": "usr_17",
  "memberships": [
    {
      "organizationId": "org_a",
      "roles": ["sales-operator"]
    }
  ]
}
~~~

Even if memberships are stored in a token, the Orders API must still verify the token and enforce rules for validity, revocation, lifetime, and current state. A membership sent by the client in the request body **cannot serve as an authorization source**.

### Strengths and Limits of RBAC

**Strengths:** easy to explain business roles, supports group provisioning/revocation, convenient for administration and auditing.

**Limits:** relying solely on RBAC tends to create hundreds of roles like `sales-team-north-only-orders-under-50m` or grant overly broad access because roles do not express per-resource conditions.

Therefore, RBAC is usually **one input layer to a policy**, not the entire decision.

## 4. Scope: Permissions Granted to a Token or Client

In OAuth 2.0, scopes describe the access boundaries granted by the authorization system. For example:

~~~text
orders:read
orders:write
orders:confirm
inventory:reserve
reports:export
~~~

These names are **illustrative API conventions**, not a mandatory standard set of OAuth scopes.

For example, an access token for the Orders API might contain:

~~~json
{
  "iss": "https://identity.example.com",
  "sub": "usr_17",
  "aud": "orders-api",
  "client_id": "sales-portal",
  "scope": "orders:read orders:confirm",
  "tenant_id": "org_a",
  "exp": 1796000000
}
~~~

This is only an **illustrative payload**; access tokens do not have to be JWTs, actual claims depend on the issuer/profile, and a token must not be trusted merely because it decoded cleanly.

### Scopes Constrain Access; They Do Not Automatically Grant All Business Permissions

Think of it as an intersection of policies:

~~~text
Allowed operation ⊆
    token scopes
    ∩ application/client policy
    ∩ subject permissions within tenant
    ∩ permissions on the specific resource
    ∩ contextual conditions
~~~

The set notation above is illustrative only. Policies can be more complex than a simple set intersection, especially when deny rules, delegation, state, relationships, or additional obligation checks apply.

For example, a token has `orders:read` but the order belongs to another tenant: **DENY**. A user has the `sales-manager` role, but the issued token only has `orders:read`: the role cannot override the scope granted to the token.

### Scope, Role, and Action Must Map Clearly

| Request | Required Scope (Example) | Additional Permission / Context |
| --- | --- | --- |
| `GET /orders/{id}` | `orders:read` | Allowed to view this ID in the tenant |
| `PATCH /orders/{id}` editing note | `orders:write` | Allowed to edit the field and valid state |
| `POST /orders/{id}/confirmations` | `orders:confirm` | Approval permission, state, and amount limit |
| `POST /reports/export-jobs` | `reports:export` | Data scope and exportable data types |
| `POST /inventory-reservations` | `inventory:reserve` | Valid workload/user delegation and permitted warehouse |

A **client credentials token** in a machine-to-machine flow may represent an application/workload rather than a user. Do not require every token to carry an end-user role; specify whether each operation accepts **delegated**, **application-only**, or both.

## 5. ABAC: Attribute- and Context-Based Access Control

**Attribute-Based Access Control (ABAC)** evaluates attributes of the subject, resource, action, and environment.

For example:

~~~text
PERMIT update_delivery_note IF
  principal.active == true
  AND principal.tenantId == order.tenantId
  AND principal.permissions contains "orders.update_delivery_note"
  AND order.status in ["draft", "confirmed"]
  AND order.assignedTeam in principal.allowedTeams
~~~

This is policy pseudocode, not the syntax of a specific framework.

Common attributes:

| Source | Usable Attributes | Where Verified |
| --- | --- | --- |
| Subject | ID, membership, role, employee status | Authoritative identity/membership service |
| Client | Client ID, application type, grant | Issuer or trusted client configuration |
| Resource | Tenant, owner, assigned team, sensitivity, status | Resource-owning database or service |
| Action | Read, update, approve, export | Operation definition at the resource server |
| Environment | Time, login assurance level, access session | Trusted component by design |
| Workflow | Approval state, limits, separation of duties | Business system / policy engine |

### Context Must Come from a Trusted Source

If a policy requires `principal.allowedTeams`, that value must come from a verified source. Do not trust:

~~~http
X-Allowed-Teams: sales-north,sales-all
~~~

simply because the client sent that header. Likewise, `order.tenantId` must come from the actual resource record, not just `organizationId` in the path without verifying the association.

ABAC is powerful when flexible conditions are needed, but **hard to test and audit** if there are too many attributes, unclear data sources, or policies scattered throughout the codebase.

## 6. ReBAC and Relationship-Based Resource Permissions

**Relationship-Based Access Control (ReBAC)** expresses permissions through relationships between subjects and resources:

~~~text
usr_17 --member_of--> org_a
usr_17 --assigned_to--> ord_517
team_sales_north --manages--> ord_517
org_a --owns--> ord_517
~~~

For example, a user with the `sales-operator` role may edit an order's delivery note when **assigned to handle that order**. Checking only the role would let the employee edit orders belonging to other teams in the same tenant.

An illustrative rule:

~~~text
CanEditDeliveryNote(user, order) =
    ActiveMember(user, order.tenantId)
    AND HasPermission(user, "orders.update_delivery_note")
    AND (
        AssignedTo(user, order)
        OR ManagesTeam(user, order.assignedTeam)
    )
    AND order.status in {"draft", "confirmed"}
~~~

Relationships can be stored in a business DB, an authorization graph, or a dedicated service. What matters is ensuring **relationships come from a trusted data source and are checked at the right time**.

### Roles Differ from Relationships

- Role: the user is a `sales-operator` in `org_a`.
- Relationship: the user is assigned to **order `ord_517`**.
- Attribute: the order is `confirmed` and not locked.

A request may require **all three**. ReBAC does not automatically replace RBAC or ABAC; these are ways of structuring authorization data that can be combined as needed.

## 7. Writing Policies in an Explainable Order

An endpoint can evaluate requests in sequence:

1. **Authenticate:** are the credentials valid?
2. **Select principal:** is this user-delegated or workload/application-only?
3. **Validate token use:** are issuer, audience, timestamps, and scope/profile valid?
4. **Resolve context:** which tenant, membership, and policy data sources apply?
5. **Load resource safely:** fetch the resource within the permitted boundary.
6. **Evaluate policy:** is the subject allowed to perform this action on this resource?
7. **Enforce field/state rules:** which fields may be updated, and what data may be returned?
8. **Execute & audit:** perform the operation with necessary concurrency checks; record the decision and outcome.
9. **Respond safely:** use appropriate status, headers, and body without leaking data.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B{"Valid authentication?"}
    B -->|"No"| C["401 + appropriate challenge"]
    B -->|"Yes"| D{"Token issued for API and operation?"}
    D -->|"No"| E["403 or contract error"]
    D -->|"Yes"| F["Load resource within tenant scope"]
    F --> G{"Authorized on the object?"}
    G -->|"No"| H["403 or hiding 404"]
    G -->|"Yes"| I{"State/fields allow it?"}
    I -->|"No"| J["409 / 403 / 422 depending on cause"]
    I -->|"Yes"| K["Execute, audit, respond"]
~~~

This flowchart is **a conceptual organization**. Specific HTTP status codes depend on policy and failure cause: `403` may relate to scope or object permission; `409` is a business conflict, not another name for missing permission. The system must avoid disclosing resource existence before applying concealment policy.

## 8. Deny by Default and Rule Precedence

A safe policy typically starts from **DENY** and switches to PERMIT only when all permitting conditions are proven.

~~~text
DEFAULT = DENY

PERMIT IF
  principal is authenticated
  AND principal is active
  AND tenant membership is valid
  AND operation is allowed by token/client scope
  AND resource tenant matches authorized context
  AND resource-level policy permits
  AND state and field rules permit
~~~

Never use a rule like “permit if no error occurred.” When required information **cannot be retrieved**, deny under a *fail-closed* policy instead of guessing the caller is authorized.

### Deny Rules and Permission Inheritance

Some systems support:

- Role inheritance: `manager` may include `viewer` permissions.
- Allow rules: permit when membership is valid.
- Explicit deny: temporary block on suspended users.
- Separation of duties: the order creator cannot self-approve orders above a threshold.
- Step-up conditions requiring stronger authentication for sensitive actions.

There is no single universal precedence order between allow and deny across all policy engines. **The internal contract must define how rules combine** so two components do not produce conflicting outcomes.

For example, when a user is suspended, previously holding the `tenant-admin` role must not automatically override the suspension if policy prioritizes deny in that situation.

## 9. Who Checks Permissions? PEP and PDP

Two architectural roles are commonly referenced:

- **Policy Enforcement Point (PEP):** the component that blocks or allows a request to proceed based on the authorization decision.
- **Policy Decision Point (PDP):** the component that evaluates policy and returns a decision for given inputs.

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway PEP<br/>coarse token/scope checks"]
    G --> A["Orders API PEP<br/>object/field checks"]
    A --> D["Policy Decision<br/>role + scope + context"]
    D -->|"permit / deny"| A
    A --> R[("Orders DB")]
~~~

A small system may embed authorization logic directly inside the service rather than a separate PDP. A large system may use a policy service or shared library. You do not need “one specific technology” to design this properly.

### What Is the Gateway's Role?

A gateway is well suited for:

- Validating tokens by issuer/audience.
- Checking coarse scopes and routes.
- Rate limiting per client/principal.
- Normalizing trusted metadata and writing access logs.
- Rejecting invalid requests before they reach the backend.

However, a gateway usually **does not know full order state, assigned teams, or sensitive fields**. Object-level authorization must be enforced by the data-owning service or a policy engine with sufficient trusted context.

### Do Not Leave a PEP Bypass Gap

If the backend relies on the gateway for authentication, you must prevent direct calls to the backend via an exposed internal endpoint. Also strip or overwrite client-supplied headers such as `X-User-Id`, `X-Roles`, or `X-Tenant-Id` if those headers are used as trusted context.

A self-declared header is not proof of identity. You need authenticated internal connections, signed context, or another trust mechanism suited to the architecture.

## 10. Multi-Tenant Data Isolation on Every Operation

Suppose there are two organizations:

~~~text
org_a:
    usr_17
    ord_517
    ord_518

org_b:
    usr_91
    ord_901
    ord_902
~~~

If `usr_17` calls:

~~~http
GET /v1/organizations/org_b/orders/ord_901 HTTP/1.1
Authorization: Bearer <token-for-org_a>
~~~

The API must **deny** the request even though the token is valid and has scope `orders:read`.

### Three Sources of Information Must Be Consistent

1. **Principal:** which tenants is the caller allowed to act in?
2. **URI/request:** which tenant/resource is the caller requesting?
3. **Resource record:** which tenant does the actual record belong to?

Do not trust a single caller-controlled source on its own. A tenant in the URL is **an input for selection**, not proof of authorization. Likewise, a resource ID is not a credential.

### Single-Object Queries Must Include the Tenant Condition

Illustrative SQL example:

~~~sql
SELECT id, tenant_id, status, customer_id
FROM orders
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id;
~~~

`authorized_tenant_id` must come from verified context and policy, never directly from a query parameter treated as authority.

If a caller may operate across multiple tenants, verify the selected tenant is in the permitted set, then continue evaluating resource-level permissions.

### Globally Unique IDs Still Require Tenant Checks

Even if `orderId` is an unpredictable, globally unique UUID, the server must still check object permissions. **Do not rely on ID unpredictability as an authorization mechanism.**

## 11. BOLA and BFLA: Object-Level vs. Function-Level Flaws

Two distinct risk categories:

| Flaw Category | Example | Required Check |
| --- | --- | --- |
| **Broken Object Level Authorization (BOLA)** | User can read their own order, swaps ID to another tenant's order | Check permission for **each specific resource** |
| **Broken Function Level Authorization (BFLA)** | Regular user can invoke an admin endpoint such as system-wide export | Check permission for the **operation/function** |

A single endpoint can suffer from both:

~~~http
POST /v1/organizations/org_b/orders/ord_901/confirmations HTTP/1.1
Authorization: Bearer <token-user-org_a>
~~~

Even if the caller has scope `orders:confirm`, the server must verify:

- Is the `confirm-order` function allowed for this principal type?
- Is the caller validly active in `org_b`?
- Does the caller have permission to confirm `ord_901`?
- Is the order in a state that allows confirmation?

**Do not compare only HTTP method and route.** Two requests both calling `PATCH /orders/{id}` may modify fields with very different sensitivity levels.

## 12. List Authorization Must Happen Before Pagination

A common mistake:

~~~text
1. SELECT any 20 orders
2. Apply LIMIT/OFFSET pagination
3. Filter out orders not in the tenant at the application layer
4. Return response
~~~

This can return strangely few records, omit valid orders, leak information via totals, or produce inconsistent cursors. If the application layer forgets to filter, cross-tenant data is returned directly.

The right mental model:

~~~mermaid
flowchart TD
    A["Records"] --> B["Enforce tenant/permission scope"]
    B --> C["Apply business filters"]
    C --> D["Deterministic sort"]
    D --> E["Pagination"]
    E --> F["Permitted field projection"]
    F --> G["Response and metadata"]
~~~

### Permission-Scoped Collection Queries

~~~sql
SELECT
    o.id,
    o.status,
    o.created_at,
    o.customer_id
FROM orders AS o
WHERE o.tenant_id = :authorized_tenant_id
  AND o.status = :requested_status
  AND (
        :can_view_all_orders = TRUE
        OR o.assigned_user_id = :principal_user_id
      )
ORDER BY o.created_at DESC, o.id DESC
LIMIT :limit;
~~~

This is illustrative SQL; in a real application **never let the client supply `can_view_all_orders`**. That value must be derived from a trusted policy. If permissions depend on complex teams/relationships, a JOIN/subquery or suitable policy service may be required.

### Totals and Aggregations Also Require Authorization

Wrong:

~~~json
{
  "data": [
    {"id":"ord_517"}
  ],
  "totalCount": 1842
}
~~~

if `totalCount` counts **every order in the tenant or entire system** while the caller can only see one order. The client can infer scale or activity it is not authorized to know.

The contract must make clear:

- Does `totalCount` count **the record set the caller is allowed to access** or another documented set?
- Is the total exact, approximate, or omitted?
- Are filters and permissions applied consistently to counts, facets, aggregations, and autocomplete?
- Are cursors and cache keys bound to the permission/tenant scope?

**List authorization is not just read permission on individual records.** Metadata such as counts, maximums, histograms, and sort orders can also disclose data.

## 13. Field-Level Authorization and Privacy

An order record may contain:

~~~json
{
  "id": "ord_517",
  "status": "confirmed",
  "customerName": "Nguyen An",
  "customerPhone": "+84...",
  "deliveryAddress": "Delivery address",
  "totalAmountMinor": 350000,
  "internalMarginMinor": 42000,
  "fraudRiskScore": 0.81
}
~~~

Not every caller allowed to view an order should see **every field**.

For example:

| Principal / Context | Visible Fields Under Illustrative Policy |
| --- | --- |
| Assigned sales operator | ID, status, delivery info needed to process |
| Finance viewer | ID, amounts, payment data needed for reconciliation |
| Warehouse service | SKU, quantity, destination needed for fulfillment |
| Partner ERP | Fields covered by B2B contract, excluding internal and unnecessary personal data |
| Tenant admin | Per specific admin permissions, not all sensitive data by default |

**Object access permission and field visibility permission are two separate decisions.**

### Policy-Driven Projection

An API may define distinct response schemas or a superset with permission-dependent optional fields. Either way, the contract must clarify:

- Are unauthorized fields omitted or returned as `null`?
- Can clients distinguish `null` meaning missing data from `null` meaning withheld?
- Are filtering/sorting on hidden fields disallowed?
- Do exports, logs, and internal messages follow the same data-minimization rules?

Do not return sensitive fields and expect the frontend to “hide them with CSS.” **Authorization decisions must be enforced on the server before data leaves the trust boundary.**

### Privacy Is Broader Than Access Control

An employee may be authorized to view a phone number for delivery, but that does not permit using the number for advertising or sending it into analytics logs. Privacy policy may govern **purpose of use, data minimization, retention periods, consent/legal basis for processing, and data subject rights**, depending on the system and applicable law.

Do not treat “authorized for GET” as proof that every reuse of the information is valid.

## 14. Update Contracts Must Enforce Field-Level and State-Transition Permissions

Consider an endpoint:

~~~http
PATCH /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/merge-patch+json

{
  "deliveryNote": "Deliver after 5 PM",
  "totalAmountMinor": 1000
}
~~~

If the caller is only allowed to edit the delivery note, the server must **reject or handle per the published contract** when the body also attempts to change the total amount. Do not apply every field simply because the general endpoint uses permission `orders:write`.

Design options:

- **Field-level permission:** check the exact set of fields being modified.
- **Operation-specific endpoint:** separate updating delivery notes, confirming orders, and adjusting payments when business semantics differ.
- **State transition policy:** allow only specific state transitions per actor, condition, and approval workflow.
- **Schema allowlist:** prevent clients from writing server-managed fields such as `tenantId`, `ownerId`, and `approvedBy` without explicit rules.

### Preventing Mass Assignment

An update request might include:

~~~json
{
  "deliveryNote": "Contacted customer",
  "tenantId": "org_b",
  "approved": true,
  "internalMarginMinor": 0
}
~~~

If the backend blindly maps the entire JSON payload onto an entity without checks, the caller can modify disallowed attributes. Parse into an **operation-specific DTO/request schema**, validate permitted fields against policy, and consistently ignore or reject out-of-contract data.

For sensitive resources, **rejecting disallowed fields** surfaces integration bugs much faster than silently ignoring them and returning 200, though the choice must be documented.

## 15. Resource State and Permission Checks Must Stay Consistent at Execution

Suppose a user is allowed to confirm an order when `status=ready` and the amount is below an approval limit. Between the check and the write, another request may modify the order:

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant S as Orders Service
    participant B as Request B
    participant D as Database
    A->>S: Confirm ord_517
    S->>D: Read status=ready, amount=300000
    B->>D: Change status=cancelled
    S->>D: Write confirmed if not rechecked
    Note over D: Risk of applying decision on stale state
~~~

This is a **time-of-check/time-of-use (TOCTOU)** bug, not merely a “missing role” bug.

Mitigations include:

- Appropriate transactions and locking.
- Conditional updates checking `tenant_id`, status, and version right at the write step.
- Optimistic concurrency with `ETag`/`If-Match` when supported by the API.
- Evaluating policy at the point of execution where conditions still hold.
- Accounting for permissions and state changing between steps, with clear conflict handling.

Illustrative conditional update SQL:

~~~sql
UPDATE orders
SET status = 'confirmed',
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'ready'
  AND version = :expected_version;
~~~

If affected rows equals 0, the server must determine the cause per policy to return the right status (`404`, `403`, `409`, `412`, etc.). **Never automatically assume a `500` server error or force a success response.**

Role/relationship permissions can also be revoked mid-flight. For high-risk operations, consider synchronizing permission data within the transaction or revalidating before commit.

## 16. Context-Based Authorization Must Not Rely on Spoofable Signals

Some systems restrict access by IP, time, device, or authentication level. These conditions can be useful, but data sources must be vetted.

| Condition | Data Source | Caution |
| --- | --- | --- |
| Current tenant | Verified membership and valid tenant selection | Do not trust `?tenant=...` alone |
| Authentication assurance | Verified claim/session with matching profile | Do not trust `mfa=true` in request body |
| Time | Server clock or trusted source | Clock skew, timezones |
| IP/region | Network metadata from trusted proxies | NAT/VPN, spoofed forwarded headers |
| Device | Verified attestation or trusted device signals | `User-Agent` does not prove identity |
| Resource state | Source of truth at owning service | Write races, stale caches |
| Team ownership | Trusted assignment database/service | Membership changes mid-request |

### `X-Forwarded-For` Is Not Independent Proof of Authorization

A client can send its own `X-Forwarded-For` header. If the backend uses it to decide “coming from the corporate office” without a trusted proxy model, the policy can be bypassed.

Define **which proxies may add/overwrite headers, hop ordering, connection authentication**, and IP-based limits. Never turn a weak monitoring signal into the sole authorization factor for sensitive data.

### Time- and Timezone-Based Authorization

For example, “only allow approvals before 18:00” requires specifying which organization's timezone 18:00 refers to and where the clock comes from. Never use browser-submitted time to grant access. If data spans regions, store canonical timestamps and convert to the business timezone before evaluating conditions.

## 17. Delegated Access, App-Only, and Least Privilege

An endpoint may be called by a user or a machine-to-machine application. Policy must specify which principal types are accepted.

### User-Delegated

~~~text
User usr_17
   ↓ via Sales Portal
Access token for Orders API
   ↓
Orders API: auth + scope + role in org_a
   ↓
Check relationship/conditions of ord_517
~~~

Effective permissions must not exceed what was granted to both the client and the user under the contract.

### Application-Only

~~~text
Partner ERP workload
   ↓ client/workload authentication
Token for Orders API
   ↓
Orders API: app permission + org_a scope
   ↓
Only data covered by partner contract
~~~

Here **there is no end user**. Do not fabricate a fake user with role `admin` just to pass user-oriented authorization checks.

### Service-to-Service Calls

When Orders Service calls Inventory Service, it must use credentials/tokens issued for the **Inventory API**; do not forward a token meant only for Orders API and expect Inventory to ignore `aud`.

If Inventory needs the original user's permissions, use a proper **on-behalf-of delegation** mechanism, such as token exchange when supported by the architecture. If Inventory only needs workload permissions, it must still check service permissions, tenant, and resource context.

**Principle of least privilege:** grant only the operations, data, tenant scope, and lifetime required—do not copy all upstream permissions downstream.

## 18. Policies Protect Async Jobs and Queues Too, Not Just Sync HTTP

An export operation might look like:

~~~http
POST /v1/export-jobs HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "reportType": "orders",
  "organizationId": "org_a"
}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/export-jobs/job_91
Content-Type: application/json

{
  "id": "job_91",
  "status": "queued"
}
~~~

The job might run 30 minutes later after the initiator has logged out or had permissions revoked.

The contract must decide:

1. **At job creation:** is the user allowed to request this export type/scope?
2. **At execution:** must permissions or data state be rechecked?
3. **At result download:** who may fetch the file? Only the creator, anyone with the current role, or a permitted group?
4. **During file storage:** is the file tenant-isolated, encrypted/protected, and given a TTL?
5. **Audit:** who requested it, which service ran it, and what data scope was accessed?

Do not store user bearer tokens in queues for workers to reuse arbitrarily. Workers can use their own workload identity, carry **verified business context**, and enforce authorization checks at the appropriate milestones.

### Do Not Assume the Job Creator Owns All Data in the Output

A report may span multiple customers. Even if a user was allowed to create the job, the download API must still **verify permissions and scope**. If exporting to a file on object storage, download URLs need appropriate expiration and access conditions; file paths are not authorization guarantees.

## 19. HTTP Errors Related to Authorization Must Be Classified Properly

Common outcome categories:

| Scenario | Typically Appropriate Status | Notes |
| --- | --- | --- |
| No valid credentials for protected resource | `401 Unauthorized` | Must include appropriate `WWW-Authenticate` challenge |
| Valid credentials, insufficient scope/permission | `403 Forbidden` | Not a plain login failure |
| Resource hidden by policy | `404 Not Found` | Do not leak existence via body or count |
| ID genuinely does not exist | `404 Not Found` | May be indistinguishable from hidden case |
| Resource state disallows operation | `409 Conflict` | Business error, not automatically missing permission |
| `If-Match` failed | `412 Precondition Failed` | Distinguish from 409 |
| Invalid request fields or values | `400`/`422` per contract | Do not use to grant access |
| Async operation accepted | `202 Accepted` | Does not guarantee job completion |
| Temporary gateway/service error | `503`/`504` as appropriate | Do not infer business write did not occur |

### Example `401`

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/authentication-required",
  "title": "Authentication required",
  "status": 401
}
~~~

### Example `403`

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/access-denied",
  "title": "Not authorized to perform operation",
  "status": 403,
  "code": "INSUFFICIENT_PERMISSION"
}
~~~

In Problem Details, `code` is an application extension. An API may return `404` to conceal resource existence when required; **never return `404` and leak the tenant name or resource owner in `detail`**.

### Do Not Return Overly Detailed Internal Errors

Wrong:

~~~json
{
  "error": "User usr_17 is not a member of org_b which owns order ord_901",
  "debugSql": "SELECT ..."
}
~~~

If the caller is not allowed to know `org_b` or that `ord_901` exists, this information leaks data. Public responses should give clients enough information to act while protecting resource existence and internal details.

## 20. Privacy and Data Minimization in Responses

Authorization asks **who can do what**; privacy also asks **which data needs to be processed, for what purpose, and for how long**.

For example, Shipping Service needs the delivery address but does not need `fraudRiskScore`. Finance Service needs the amount but does not necessarily need private customer notes.

Purpose-built schema design:

~~~json
{
  "orderId": "ord_517",
  "shipping": {
    "recipientName": "Nguyen An",
    "address": "Delivery address",
    "phone": "+84..."
  },
  "items": [
    {"sku":"SKU-RED-01","quantity":2}
  ]
}
~~~

If this response is for fulfillment, do not attach `internalMarginMinor`, payment card info, fraud flags, or customer data unrelated to delivery.

### Data Minimization Must Apply Across All Channels

- API responses and export files.
- Message queues, events, and webhooks.
- Debug logs, tracing tags, and analytics.
- Caches/CDNs and snapshots.
- Backups or operational replicas.

Do not treat “internal-only” data as an excuse to skip authorization. An event bus with multiple subscribers is also a **data distribution boundary** that must be controlled.

### Field Redaction Must Be Consistent

If viewing `customerPhone` is not permitted, choose one documented approach:

- Omit the field via projection.
- Use a separate representation/schema per role.
- Return a partially masked value if there is a clear business reason and policy.

Do not overload `null` to mean both “customer has no phone number” and “caller is not allowed to see it” without a rule, as clients can misinterpret it.

## 21. Caching and Authorization: Easy to Leak Data Even When Handlers Are Right

Consider a request:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Authorization: Bearer <token-usr_17>
~~~

It may return private data. If a CDN or gateway caches the response and serves it to another caller without separating by permission scope, data is leaked **after the backend enforced authorization properly**.

### Cache Policies to Consider

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_517",
  "status": "confirmed"
}
~~~

`no-store` is used here when responses must not be cached; `private` indicates the response is for a private cache, not a shared cache. Choose headers based on actual requirements rather than slapping both onto every endpoint mechanically.

If an API uses shared caching for authorized data, you must understand HTTP caching rules for `Authorization`, cache directives, keys, and variants. **Do not allow shared caching merely because all responses return `200`.**

### Cache Keys Must Reflect Data Scope

Factors that can affect content:

- Active tenant.
- Subject/role/permission or verified policy.
- Query, sort, cursor, language, content negotiation.
- Policy or data version when invalidation is needed.

Do not stuff raw sensitive info into plaintext URLs or cache keys. Instead, design keys/scopes and invalidation around trusted mechanisms. For sensitive data that is hard to cache safely, **not caching** is a reasonable choice.

### Revoked Permissions vs. Cached Responses

If a user's membership is revoked, private caches on the user's device may still hold previously received data. Server-side authorization cannot recall every downloaded copy. Sensitive data therefore needs appropriate retention, TTL, cache directives, and lifecycle controls; do not equate revoking a token with deleting data everywhere.

## 22. Stale Authorization Decisions: Revocation and Policy Caches

To reduce latency, an API might cache:

~~~text
usr_17 memberOf org_a
usr_17 hasRole sales-operator
ord_517 assignedTo usr_17
~~~

However, roles or assignments may change while tokens and caches are still valid.

An operational contract must answer:

- **How soon** must revoked permissions take effect?
- Will unexpired access tokens continue to be accepted?
- Are memberships/roles read from the token or queried from the live source?
- What TTL/invalidation governs the policy cache?
- Do sensitive actions require fresher permission data than reads?
- When the authorization source is temporarily unavailable, does the system choose deny, error status, or a fallback?

There is no single universal answer. A low-sensitivity list page may tolerate a short policy cache; approving large amounts may require stronger checks.

**“User lost a role” and “token was revoked” are two separate mechanisms.** Do not assume updating a role automatically expires every issued JWT immediately. Know your actual token, session, and permission data policies.

## 23. Optimizing Performance Without Weakening Authorization

Checking each record via a separate RPC to a policy service can trigger hundreds of calls for a page of 100 orders, increasing latency and load. Still, skipping permission checks for speed is wrong.

Approaches to consider:

1. **Push safely expressible permission predicates into DB queries**, e.g., tenant/team/owner.
2. **Batch policy evaluation** when many resources need complex relationship checks.
3. **Cache authorization decisions** with appropriate scope/TTL, invalidation, and tenant isolation.
4. **Materialize permitted relationships** with proper data design and update mechanisms.
5. **Database Row-Level Security (RLS)** as defense in depth if supported and safely configured.
6. **Inspect query plans and indexes** for tenant, principal, resource, and relationship filters.

### RLS Does Not Remove Application Responsibility

If the database supports Row-Level Security, it can restrict visible rows according to security context. Still, the application must:

- Authenticate the principal and pass the right context into the DB connection.
- Guard against connection pooling retaining the previous request's context.
- Enforce operation/field checks and business rules.
- Protect paths that bypass that database (cache, search, export, events).
- Test privileged/bypass DB roles and migrations.

RLS is **one defense layer**, not an excuse to stop enforcing authorization in the API.

## 24. Python Example: Authorization by Subject, Scope, Tenant, and Relationship

A conceptual snippet:

~~~python
from dataclasses import dataclass
from enum import Enum

class Decision(Enum):
    PERMIT = "permit"
    DENY = "deny"

@dataclass(frozen=True)
class Principal:
    user_id: str
    active: bool
    allowed_tenant_ids: frozenset[str]
    scopes: frozenset[str]
    permissions_by_tenant: dict[str, frozenset[str]]

@dataclass(frozen=True)
class Order:
    order_id: str
    tenant_id: str
    assigned_user_id: str
    status: str

def can_update_delivery_note(
    principal: Principal,
    order: Order,
) -> Decision:
    # Principal data must be built from authenticated context.
    # Order data must come from a trusted resource source.
    if not principal.active:
        return Decision.DENY

    if "orders:write" not in principal.scopes:
        return Decision.DENY

    if order.tenant_id not in principal.allowed_tenant_ids:
        return Decision.DENY

    tenant_permissions = principal.permissions_by_tenant.get(
        order.tenant_id, frozenset()
    )
    if "orders.update_delivery_note" not in tenant_permissions:
        return Decision.DENY

    if order.assigned_user_id != principal.user_id:
        return Decision.DENY

    if order.status not in {"draft", "confirmed"}:
        return Decision.DENY

    return Decision.PERMIT
~~~

This code **only illustrates a simple policy for a delegated user**. It does not validate tokens, fetch resources safely, handle manager roles, cover concurrency, app-only tokens, policy versions, or HTTP responses. Do not use it directly as a production authorization framework.

### What Matters Is the Data Source

Security does not come from having many `if` statements; it comes from:

- `principal` built after credential verification, not client-submitted JSON.
- `allowed_tenant_ids` and permissions from an authoritative source.
- `order` retrieved via a non-leaking access path.
- `action` explicitly defined, not just “write.”
- Policies tested and re-enforced at the right point when data changes.

Meaningful test examples:

~~~python
p = Principal(
    user_id="usr_17",
    active=True,
    allowed_tenant_ids=frozenset({"org_a"}),
    scopes=frozenset({"orders:read", "orders:write"}),
    permissions_by_tenant={
        "org_a": frozenset({"orders.update_delivery_note"})
    },
)

own_order = Order("ord_517", "org_a", "usr_17", "confirmed")
other_tenant = Order("ord_901", "org_b", "usr_91", "confirmed")
other_owner = Order("ord_518", "org_a", "usr_28", "confirmed")
completed_order = Order("ord_519", "org_a", "usr_17", "fulfilled")

assert can_update_delivery_note(p, own_order) == Decision.PERMIT
assert can_update_delivery_note(p, other_tenant) == Decision.DENY
assert can_update_delivery_note(p, other_owner) == Decision.DENY
assert can_update_delivery_note(p, completed_order) == Decision.DENY
~~~

In a real system, add tests for missing permissions and scopes, suspended users, revoked roles, service tokens misused on user-only endpoints, and other failure branches.

## 25. OpenAPI and Contracts Must Also Document Permission Boundaries

OpenAPI can declare security schemes and scopes, but **does not automatically express full object-level policies**. Illustrative excerpt:

~~~yaml
openapi: 3.0.3
info:
  title: Orders Integration API
  version: 1.0.0

components:
  securitySchemes:
    OAuth2:
      type: oauth2
      flows:
        authorizationCode:
          authorizationUrl: https://identity.example.com/authorize
          tokenUrl: https://identity.example.com/token
          scopes:
            orders:read: Read orders within permitted scope
            orders:write: Update orders within permitted scope

paths:
  /v1/orders/{orderId}:
    get:
      summary: Read a single order
      description: >
        Requires a token for Orders API and scope orders:read.
        Caller can only view orders within the tenant/relationship scope
        granted to the principal. May return 404 instead of 403
        when concealing resource existence is required.
      security:
        - OAuth2: [orders:read]
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Order representation within permitted scope
        '401':
          description: Valid authentication required
        '403':
          description: Not authorized under policy
        '404':
          description: Resource not found or concealed
~~~

This excerpt is **incomplete**: it omits schemas, Problem Details, tenant context, permission lifecycle, token audience profiles, and edit/approval operations. It illustrates that `security: OAuth2[orders:read]` is **one condition**, not a substitute for documenting per-resource rules.

### What Should Be Documented Outside OpenAPI?

- Whether an operation accepts user-delegated or application-only access.
- Where tenant context is derived from; whether another tenant may be specified.
- Which roles/permissions and relationships apply.
- Which fields are returned or hidden per principal type.
- How expired or revoked permissions are handled.
- When `401`, `403`, and `404` are used.
- Which scopes are required vs. optional, and who grants them.
- How auditing/privacy applies to exports or async jobs.
- How clients detect insufficient permissions without relying on free-form error messages.

## 26. Comprehensive Authorization Test Matrix

A secure API cannot rely solely on tests where “admin gets 200.” You must **test denied paths** and **indirect channels that could leak data**.

| Test Case | Principal / Context | Expected Outcome |
| --- | --- | --- |
| Valid order read | User `org_a` with role/scope and relationship | `200` with proper projection |
| Missing token | No valid credentials | `401` with proper challenge |
| Wrong token audience | Inventory token used on Orders | Rejected |
| Insufficient scope | Token with only `orders:read` calls PATCH | `403` per contract |
| Missing role | Has scope but user lacks permission | Rejected |
| Cross-tenant | User `org_a` reads `org_b` order | `403`/`404`, no data leaked |
| Wrong relationship | Has operator role but not assigned to order | Rejected |
| Revoked role | User suspended/revoked | Denied per freshness policy |
| Edit sensitive field | Caller may edit note, sends `internalMarginMinor` | Rejected or handled per field policy |
| Multi-tenant list | GET list with broad filters | Returns only permitted records |
| `totalCount` | User sees only one team | Count stays within permitted scope |
| Sort by hidden field | Caller cannot view `fraudRiskScore` | Cannot sort to infer hidden info |
| Search/autocomplete | Keyword matches another tenant's data | No leaked records or suggestions |
| Cross-tenant cursor | Cursor from `org_a` used in `org_b` | Rejected or blocked from cross-access |
| Cross-user cache | Two callers hit same URI with different permissions | Never receive each other's responses |
| Gateway header spoof | Client sends `X-User-Id: admin` | Never grants permissions |
| Direct backend access | Bypassing gateway if backend is reachable | Cannot bypass auth/policy |
| App-only on user-only endpoint | Token has no end user | Rejected properly |
| Export job after revocation | Permission changes between enqueue/execute/download | Follows check-time policy |
| Concurrent requests | Permission/state changes before commit | Never applies stale decision |
| Concealed object error | Caller guesses cross-tenant ID | Body/headers/metadata leak nothing |
| Audit | Permitted or denied operation | Actor, resource, decision logged per privacy rules |

### Testing with Intentionally Conflicting Datasets

Do not use just one tenant. Create two tenants with similar IDs, names, or order sequences, with the same user holding different roles in each tenant, and records belonging to different teams in the same tenant. This catches code that checks tenant but forgets relationship, or checks role but forgets tenant.

Tests must run through the **public entry path** with real gateway/cache layers, not only by calling `authorize()`. Unit testing the policy function alone cannot catch bugs in SQL queries, response projections, or caching.

## 27. Role, Scope, and Policy Changes Are Behavioral API Changes

An API can keep the exact same URLs and JSON schemas while changing permissions. To clients, this can still be a major change:

- Yesterday `sales-viewer` could export reports; today they can only view the list page.
- Previously an `orders:write` token could confirm orders; now `orders:confirm` is required.
- Previously `tenant-admin` could view phone numbers; now the field is restricted.
- Previously `404` only meant non-existent; now it also conceals unauthorized resources.
- Previously an app used an app-only token; now the endpoint accepts only user-delegated tokens.

These changes can be **breaking behavioral changes**, even without bumping the endpoint version.

### Responsible Transition Policy

1. Inventory current policies, permission sources, and active clients.
2. Evaluate changes against **least privilege** and new security requirements.
3. Document new scopes/roles, grant request paths, and error distinctions.
4. Test legacy clients with minimal permissions and multi-tenant data.
5. Provide a notice/migration window when safe and permitted.
6. Monitor `401`/`403`/`404`, denied decisions, and integration errors post-rollout.
7. Maintain rollback or support procedures—without restoring dangerously broad permissions purely for convenience.

**Changes required to fix severe security vulnerabilities may need immediate rollout**; compatibility plans must be balanced against risk and never promise to preserve insecure behavior.

## 28. Case Study: Order Management in a Multi-Tenant System

**Scenario:** Sales Portal serves `org_a` and `org_b`. Employee `usr_17` is an operator in `org_a`, but only a viewer in `org_b`. `ord_517` belongs to `org_a` and is assigned to `usr_17`. `ord_901` belongs to `org_b` and is handled by another employee.

### Chosen Contract

- Access tokens must be valid for Orders API; scopes bound allowed actions.
- Memberships/roles are evaluated **within the requested tenant**.
- `orders:read` permits reads if the user has the appropriate relationship or management permission.
- `orders:write` permits updates only to allowed fields and valid states.
- `orders:confirm` is restricted to approvers within limits, potentially requiring separation from the creator.
- Lists filter by tenant and visibility before sort/page/count.
- Responses apply role/purpose field projection; internal data is never returned to partners.
- Export jobs verify data scope at creation, execution, and download per published policy.
- Private caches never serve responses across principals.
- Audit records initiating user, client, executing workload, and decision.

### Example Authorization Decisions

| Principal | Action | Resource | Outcome and Reason |
| --- | --- | --- | --- |
| `usr_17`, operator `org_a` | View | `ord_517` | Permitted by tenant/relationship |
| `usr_17`, operator `org_a` | Edit note | `ord_517` (confirmed) | Permitted if scope and field valid |
| `usr_17`, viewer `org_b` | Confirm | `ord_901` | Denied for missing permission |
| `usr_17`, operator `org_a` | View | `ord_901` without `org_b` permission | Denied by tenant |
| `partner-erp`, app-only `org_a` | Export internal fields | `ord_517` | Denied sensitive fields/dataset |
| `warehouse-service` | Read delivery data needed for processing | `ord_517` | Narrow projection per workload permission |

### Flow of a Permitted Request

~~~mermaid
sequenceDiagram
    participant U as Sales Portal / usr_17
    participant G as Gateway
    participant O as Orders API
    participant D as Orders DB
    participant P as Policy evaluation
    U->>G: PATCH /org_a/orders/ord_517 + token
    G->>G: Validate issuer/audience/scope
    G->>O: Protected context
    O->>D: Fetch ord_517 in org_a
    D-->>O: owner=org_a, assigned=usr_17
    O->>P: subject, action, resource, context
    P-->>O: PERMIT (deliveryNote only)
    O->>D: Conditional update + tenant/version
    D-->>O: Success
    O-->>G: 204 No Content
    G-->>U: 204 No Content
~~~

Key takeaways: **gateway authentication does not replace Orders API resource checks**; field decisions are enforced only against a valid body; conditional updates prevent acting on stale state; and audit never reads roles from client-declared fields.

## 29. Common Misconceptions

| Misconception | Why It Is Wrong | How to Fix |
| --- | --- | --- |
| “A valid token means data can be read” | Authentication is not object authorization | Check action/resource/context |
| “Admin role doesn't need scopes” | Roles do not expand token scopes | Enforce all granted constraints |
| “Scope orders:read allows reading all orders” | Scopes do not prove tenant/ownership | Check relationships and boundaries |
| “Roles are global” | A user may have different roles per tenant | Scope roles by organization |
| “Tenant ID in path proves permission” | Path is caller-selected input | Cross-check membership and record |
| “Unpredictable IDs replace authorization” | IDs can leak or be obtained elsewhere | Check every object |
| “Gateway already checked permissions” | Gateways rarely know record/state details | Enforce checks at resource server |
| “Header X-User-Id must be from gateway” | Clients can send it directly | Strip/overwrite and enforce trust boundaries |
| “Filter permissions after LIMIT” | Breaks pagination and leaks counts | Filter permissions before pagination |
| “Just hide fields in the frontend” | Response still carries sensitive data | Server-side projection |
| “Sorting on hidden fields is fine” | Ordering can leak values | Control sort/filter permissions |
| “Shared cache all 200 responses” | May serve across tenants/users | Proper cache policy/keys or no-store |
| “Revoked role immediately invalidates JWTs” | Tokens have independent lifetime and strategy | Define revocation/cache policy |
| “Jobs always keep creator's permissions” | Permissions can change over time | Specify check milestones |
| “401 and 403 are the same” | Clients mishandle login vs. permission errors | Use proper HTTP semantics |
| “Write scope allows editing all fields” | Mass assignment and field-level privilege flaws | DTO/field allowlist, per-action policy |
| “RLS solves all API security” | Cache, exports, fields, workflows still carry risk | Defense in depth |
| “Privacy is just whether GET is allowed” | Data use also covers purpose and retention | Data minimization and lifecycle |
| “Changing role/scope isn't breaking” | Old clients may lose operational capability | Migration plan and testing |

## 30. Checklist Before Publishing an Authorized API

- [ ] Principal types defined: user-delegated, app-only, and workload.
- [ ] Roles explicitly scoped to tenant/organization.
- [ ] Token scopes validated against **issuer, audience, expiry, profile, and action**.
- [ ] Operation permissions are not conflated with permission on all resources.
- [ ] Owner, assigned team, and membership relationships come from trusted sources.
- [ ] Default deny when permission data/basis is missing.
- [ ] PEP/PDP and boundaries between gateway, backend, and policy service are defined.
- [ ] Client-supplied user/role/tenant in headers/body are never trusted.
- [ ] Single-object reads enforce tenant and object permissions.
- [ ] Lists/filters/sorts/counts/cursors/exports enforce the same permission scope.
- [ ] Field-level read/write policies enforced on the server, not only UI.
- [ ] Protection against mass assignment and internal field modification.
- [ ] State- and limit-based permissions checked consistently near commit time.
- [ ] Policy caches have appropriate TTL, invalidation, revocation, and fail-closed behavior.
- [ ] HTTP caching never serves private data across users/tenants.
- [ ] Async jobs define authorization policies at enqueue, execution, and download.
- [ ] APIs send only data needed for the caller's and workload's purpose.
- [ ] `401`/`403`/`404`, Problem Details, and headers do not disclose concealed resources.
- [ ] Audit logs record principal, client, tenant, resource, decision, and correlation ID per privacy policy.
- [ ] Tests cover positive, negative, cross-tenant, role changes, hidden fields, caching, and gateway bypass.
- [ ] Role/scope/policy changes are managed as behavioral API contract changes.

## 31. Practice Exercises

**Scenario A — token has scope but wrong tenant.**

`usr_17` holds a valid token with `orders:read` for Orders API. The caller requests `GET /organizations/org_b/orders/ord_901`, but membership exists only in `org_a`. Can the API return 200?

**Hint:** No. Scope does not prove permission in `org_b`; membership and resource relationships must be checked. Deny with `403`/`404` per policy without leaking data.

**Scenario B — right role, wrong relationship.**

`usr_17` is a `sales-operator` in `org_a` and tries to edit the note on `ord_518` in the same tenant, which is assigned to someone else. Policy allows editing only assigned orders. Decision?

**Hint:** DENY. RBAC grants role-based capability; relationships determine which objects are allowed.

**Scenario C — frontend hides a field.**

The API returns `internalMarginMinor` to every user, and the UI shows this field only to finance viewers. Is this safe?

**Hint:** No. Any client receiving the response gets the data. Field permissions and projection must be enforced on the server.

**Scenario D — wrong pagination/filtering order.**

A query fetches 20 orders and then drops orders from other teams, leaving 2 items on the page while `totalCount` still reflects the whole system. What is wrong?

**Hint:** Permission filtering must happen before sort/page/count; metadata can also leak out-of-scope information.

**Scenario E — gateway-injected headers.**

A client sends `X-Roles: tenant-admin`. The backend trusts the header behind the gateway because it is “internal.” How do you fix this?

**Hint:** Establish a trust boundary, strip/overwrite headers at the gateway, and accept only authenticated/protected context. Never rely on header names.

**Scenario F — permission change while job is queued.**

A user creates an export job and then has their permissions revoked before the job runs. Must the job always be cancelled?

**Hint:** There is no universal answer; you must define when permissions are evaluated for enqueue, execute, and download based on sensitivity and business rules. Do not blindly reuse stale user tokens.

**Scenario G — wrong claim, valid signature.**

A token has a valid signature, `aud=inventory-api`, and is sent to Orders API. Should it be allowed if it has `scope=orders:read`?

**Hint:** No. The API must validate its own audience/profile; scope cannot override a mismatched audience.

**Scenario H — concurrent update.**

The API checks that an order is `ready`, but another request changes it to `cancelled` before the `UPDATE` runs. Is checking the role enough?

**Hint:** No. Check state/version near commit using transactions, conditional updates, or equivalent concurrency controls.

**Scenario I — admin and private data.**

A tenant admin is allowed to manage users. Does that mean the admin can download personal data and fraud scores for every user?

**Hint:** Not by default. Administrative permissions and access to sensitive data can be separated; apply least privilege, purpose limitation, and projection.

**Scenario J — rate limit is not authorization.**

A client receives `429 Too Many Requests`. If it waits 30 seconds and retries, is the request guaranteed to be permitted?

**Hint:** No. Rate limiting controls traffic; tenant/resource permissions must still be evaluated. Retry only when safe for write operations.

## Summary

**Roles, scopes, and context complement each other; they do not replace one another.** RBAC structures permissions by function; scopes bound permissions granted to a token/client; ABAC and ReBAC bring concrete attributes, relationships, and state into the decision. A request is permitted only when **the subject is authenticated, the operation is granted, the resource falls within allowed scope, and business conditions are satisfied**.

Authorization must be enforced at **the right trust boundaries and data-access points**: never trust client-supplied headers or tenants; filter lists before pagination; never leak fields, counts, caches, or exports; and never let jobs or intermediary services exercise excessive privileges. When policies are documented in the API contract, verified with cross-tenant tests, and governed across changes, systems stay both **secure** and **easy to integrate and explain**.
