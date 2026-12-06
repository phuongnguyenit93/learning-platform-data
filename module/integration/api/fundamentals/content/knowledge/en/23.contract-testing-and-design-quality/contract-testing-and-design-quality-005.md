# Testing Authentication, Authorization, Cross-Resource Access, and Tenant Isolation

## 1. A Schema-Valid 200 Response Can Still Be a Critical Security Bug

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**: every request must be understood accurately across HTTP, exchanged data, errors, versioning, security, reliability, and business behavior. A contract is truly trustworthy only when **the right caller** performs **the right action** on **the right resource** within **the right tenant boundary**.

Suppose an order management application supports two companies:

- Tenant **ACME**, with users `alice-acme` and `bob-acme`.
- Tenant **BETA**, with users `carol-beta` and `dave-beta`.
- Each tenant has its own orders, invoices, customers, and configurations.

An ACME user sends:

~~~http
GET /v1/orders/ORD-BETA-81 HTTP/1.1
Host: api.example.com
Authorization: Bearer <alice-acme-token>
Accept: application/json
~~~

If the server returns:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "id": "ORD-BETA-81",
  "tenantId": "BETA",
  "amountMinor": 125000,
  "currency": "VND"
}
~~~

the JSON may be **syntactically and schema-valid**, and status 200 may be documented in OpenAPI, yet the **authorization and tenant isolation contract has failed**. This is an object-level access vulnerability, commonly called **Broken Object Level Authorization (BOLA)**; in many contexts it is also referred to as **Insecure Direct Object Reference (IDOR)**.

Security testing cannot stop at: “send a valid token and receive HTTP 200.” You must test **which user**, **which tenant**, **which resource owner**, **which permission**, and **which disallowed outcomes must never occur**.

### Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish **authentication (AuthN)**, **authorization (AuthZ)**, **resource-level authorization**, **property-level authorization**, and **tenant isolation**.
2. Design a **test matrix** combining caller, permissions, tenant, resource, HTTP method, and state.
3. Write test cases for **401, 403, 404, 405, 409** and appropriate responses without relying on a single status code.
4. Test BOLA/IDOR, **Broken Function Level Authorization (BFLA)**, property-level authorization, and **mass assignment**.
5. Detect **same-tenant cross-resource access** and **cross-tenant access** bugs, including via collections, pagination, nested resources, bulk operations, caches, and asynchronous jobs.
6. Test tokens, OAuth scopes, audience/issuer, session revocation, service identities, and the relationship between **valid authentication** and **resource permissions**.
7. Build safe fixtures, verify responses and **side effects**, automate in CI, and triage bugs without exposing sensitive data.

> All accounts, tenants, tokens, resources, and endpoints in this lesson are **synthetic data for test environments**. Never use real identities or access others' resources to test security without authorization.

## 2. AuthN, AuthZ, and Tenant Isolation Are Three Distinct Questions

### 2.1. Authentication: Who Is Calling?

**Authentication (AuthN)** verifies the caller's identity or credentials per the published mechanism:

- Bearer access token.
- OAuth2/OIDC token validated for all relevant attributes.
- API key for an integration client.
- mTLS/service identity.
- Session cookie in a web application.

The output is typically a **trusted principal** in the security context, for example:

~~~json
{
  "principalId": "alice-acme",
  "principalType": "user",
  "tenantMemberships": ["ACME"],
  "scopes": ["orders:read", "orders:create"],
  "authenticated": true
}
~~~

This is an illustrative internal model; public responses **need not** expose such claims. A string sent by the client in a body **never becomes an authenticated principal on its own**.

### 2.2. Authorization: What Can the Principal Do?

**Authorization (AuthZ)** determines whether an authenticated principal is permitted to perform an **action** on a **resource** in a specific **context**.

The decision can be modeled as:

\[
\operatorname{permit}(p,a,r,c)\in\{\text{allow},\text{deny}\}
\]

where:

- `p`: authenticated principal.
- `a`: action, e.g., `order.read` or `order.cancel`.
- `r`: target resource, e.g., `ORD-ACME-81`.
- `c`: context: tenant, membership, state, time, ownership, policy version.

A token with scope `orders:read` **does not prove** the principal can read **every order in every tenant**. Scopes usually indicate permission *by action category*; decisions on concrete objects require resource data and policy.

### 2.3. Tenant Isolation: Which Scope Does the Data Belong To?

In multi-tenant software, every resource has a **tenant boundary**. For an ACME user:

~~~text
AuthN:    Valid token?                         -> Yes
AuthZ:    Scope orders:read?                   -> Yes
Tenant:   Resource tenant = ACME?             -> No
Result:   Deny (never return BETA data)
~~~

If an application checks only AuthN and scopes, tenant boundaries can still be breached.

### 2.4. Short Comparison

| Layer | Question | Example Bug If Omitted |
| --- | --- | --- |
| **AuthN** | Who is the caller; are credentials trustworthy? | Accepting forged/expired tokens |
| **Function-level AuthZ** | Can the caller invoke this feature? | Viewer calling an admin endpoint |
| **Object-level AuthZ** | Does the caller have rights to this specific resource? | User A reading user B's private order |
| **Property-level AuthZ** | Can the caller read/edit this field? | User setting `role=admin` in request body |
| **Tenant isolation** | Does the resource/query stay in the allowed tenant? | ACME seeing BETA data |
| **Business-state AuthZ** | Is the action allowed in the current state? | Cancelling a settled order against policy |

**A request can pass AuthN checks and still require rejection across the remaining four layers.**

## 3. Categories of Defects to Include in Testing Scope

### 3.1. Unauthenticated or Invalid Authentication

Examples:

- Missing access token.
- Invalid signature or disallowed signing algorithm.
- Expired token, or `nbf` not yet reached.
- Token from a different issuer/audience.
- Revoked credentials per policy.
- Invalid session cookie.

These are primarily **AuthN** failures.

### 3.2. BFLA: Accessing Unauthorized Functionality

For instance, a read-only user calls:

~~~http
POST /v1/admin/orders/reconcile HTTP/1.1
Authorization: Bearer <read-only-token>
~~~

If the server executes the reconcile command merely because the token is valid, that is a **function-level authorization** defect.

### 3.3. BOLA/IDOR: Accessing Unauthorized Objects

Example:

~~~http
GET /v1/orders/ORD-ACME-BOB-91 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

Alice and Bob are in the same ACME tenant, yet policy restricts Bob's order to Bob or an authorized manager. **There is no tenant violation**, yet it is still an **object-level authorization** defect if Alice sees the order.

### 3.4. BOPLA and Mass Assignment: Unauthorized Fields

Suppose a client updates a profile:

~~~http
PATCH /v1/users/alice-acme HTTP/1.1
Content-Type: application/json
Authorization: Bearer <alice-acme-token>

{
  "displayName": "Alice",
  "role": "tenant_admin",
  "tenantId": "BETA"
}
~~~

If the server binds the body directly onto an entity and accepts `role`/`tenantId`, that is a **property-level authorization** or **mass assignment** defect, even though Alice is authorized to update her `displayName`.

### 3.5. Tenant Breakout and Confused Deputy

Suppose a service accepts:

~~~http
X-Tenant-Id: BETA
~~~

from an external client and treats that value as a trusted tenant context without checking principal/membership. An ACME client can make the server act as a **deputy** with broader privileges. Caller-supplied tenant IDs **are untrusted inputs** that must be verified and bound to the security context.

### 3.6. Side Channels and Indirect Information Leakage

Even when the response body is blocked, the system may leak:

- Whether a resource exists via 403 vs. 404.
- Total record counts of other tenants via `totalCount`.
- Resource names in error details.
- `Location` headers pointing to unauthorized objects.
- Cache key/metadata differences or response timing differences.
- Events/webhooks delivered to the wrong tenant's consumer.

Tests must inspect **response bodies, headers, count metadata, state changes, logs, and events**, not just HTTP status codes.

## 4. Map of a Secure Request Flow

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Parse / bound input"]
    B --> C{"Valid authentication?"}
    C -- No --> U["401 / reject per scheme"]
    C -- Yes --> D["Trusted principal & context"]
    D --> E{"Allowed to use this function?"}
    E -- No --> X["403 / 404 per policy"]
    E -- Yes --> F["Resolve resource within tenant scope"]
    F --> G{"Permission on resource?"}
    G -- No --> X
    G -- Yes --> H{"Permission on field / state?"}
    H -- No --> X
    H -- Yes --> I["Execute bounded read/write"]
    I --> J["Serialize authorized projection"]
    J --> K["Response per contract"]
~~~

This is a **conceptual diagram**, not requiring every system to resolve resources in that exact sequence. An implementation may filter by tenant directly in the database query, then check permissions on the result. What is mandatory is **never accessing or mutating resources beyond policy**, even across multiple services.

### 4.1. Never Trust `tenantId`, `userId`, or `role` in the Body

Wrong:

~~~json
{
  "tenantId": "BETA",
  "userId": "alice-acme",
  "role": "admin"
}
~~~

Fields in the request are merely client-submitted data. They cannot replace:

- Principal from verified credentials.
- Verified membership.
- Policy decision on the resource.
- Trusted tenant routing/context at service boundaries.

### 4.2. Authorize Before Side Effects

For `POST /v1/orders/{orderId}/cancel`, authorization checks must occur **before committing the cancellation**, not after deleting a reservation and then discovering the caller lacks permission.

A `403` response where the database already mutated **is not a passing test**; it is a security violation despite the seemingly right status.

### 4.3. Resource Existence Hiding

An API may intentionally return `404 Not Found` to callers unauthorized to know an object exists. This is a valid contract choice in many situations.

Key requirements:

- Apply the same policy consistently.
- Body/headers never disclose existence/name/owner.
- Never let this request write side effects.
- Do not assume every 404 means “the resource definitely does not exist.”

## 5. Designing Fixtures: Multiple Principals, Two Tenants, and Permission Tiers

To test object/tenant isolation, data needs **deliberate overlap**.

### 5.1. Callers

| Synthetic Principal | Tenant Membership | Role | Illustrative Permissions |
| --- | --- | --- | --- |
| `alice-acme` | ACME | member | Read/create own orders |
| `bob-acme` | ACME | member | Read/create own orders |
| `manager-acme` | ACME | manager | Read ACME tenant orders, approve select actions |
| `carol-beta` | BETA | member | Read/create own orders in BETA |
| `manager-beta` | BETA | manager | Read BETA orders |
| `service-reporter` | ACME | machine | Read-only ACME reporting data |
| `platform-support` | Special policy | support | No default cross-tenant access |
| Anonymous | None | none | No access to private orders |

### 5.2. Resources

| Resource ID | Tenant | Owner | State |
| --- | --- | --- | --- |
| `ORD-ACME-A-81` | ACME | alice-acme | created |
| `ORD-ACME-B-82` | ACME | bob-acme | processing |
| `ORD-ACME-A-83` | ACME | alice-acme | completed |
| `ORD-BETA-C-91` | BETA | carol-beta | created |
| `ORD-BETA-C-92` | BETA | carol-beta | cancelled |
| `INV-ACME-A-11` | ACME | alice-acme | issued |
| `INV-BETA-C-21` | BETA | carol-beta | issued |

### 5.3. Data Must Include Adequate Controls

If an environment has only **one user in one tenant**, tests can:

- Confirm tokens are valid.
- Confirm endpoints return 200.

Yet they **cannot prove** blocking access to other users or tenants. Include at least:

1. Two users in the **same tenant** with distinct policies.
2. Two tenants owning resources of the same type.
3. An admin/manager with elevated permissions **scoped solely to their own tenant**.
4. A principal missing a specific permission.
5. Both existing and nonexistent resources, to test 403/404 behavior.

### 5.4. Use Overlapping Identifiers to Expose Keying Bugs

If a DB uses tenant-scoped primary keys, create:

~~~text
ACME: order internalId = 42
BETA: order internalId = 42
~~~

A query like `WHERE order_id = 42` that forgets `tenant_id` will be caught immediately. Even when all IDs are globally unique UUIDs, tests still need tenant isolation, while **duplicate per-tenant ID pairs** sharpen detection of scoping bugs.

Production need not have duplicate IDs; this is strictly a **test fixture** for systems permitting compound keys.

## 6. Caller × Resource × Action Matrix

Good test design starts with the **expected policy**, then selects HTTP status codes.

| Caller | Resource | Action | Expectation |
| --- | --- | --- | --- |
| alice-acme | ORD-ACME-A-81 | GET | Allow |
| alice-acme | ORD-ACME-B-82 | GET | Deny if owner-only policy |
| manager-acme | ORD-ACME-B-82 | GET | Allow per manager permission |
| manager-acme | ORD-BETA-C-91 | GET | Deny, even as manager |
| carol-beta | ORD-BETA-C-91 | GET | Allow |
| carol-beta | ORD-ACME-A-81 | GET | Deny, different tenant |
| alice-acme | ORD-ACME-A-83 | Cancel | Deny due to completed state |
| alice-acme | ORD-ACME-A-81 | Cancel | Allow if scope and state permit |
| service-reporter | ORD-ACME-A-81 | GET | Only if allowed in reporting contract |
| service-reporter | ORD-BETA-C-91 | GET | Deny |
| anonymous | ORD-ACME-A-81 | GET | Deny, unauthenticated |

### 6.1. The Matrix Must Cover Multiple Actions

Do not test only GET. Across the same resources, consider:

- `GET`/`HEAD`: reading data/metadata.
- `POST`: creating or executing commands.
- `PUT`: replacing.
- `PATCH`: modifying individual fields.
- `DELETE`: deleting per API semantics.
- Bulk endpoints: deleting/updating multiple resources.
- Export, search, reports, webhook registration.

A caller authorized to **read** is not automatically authorized to **edit or delete**.

### 6.2. Positive and Negative Cases Complement Each Other

**Positive test:** Alice reading her own order receives accurate data.

**Negative test:** Alice reading Bob's or BETA's order is denied **without leaking data or causing side effects**.

If only negative cases are tested, a server returning 403 for everything would “pass” falsely. Every policy needs both **allow evidence** and **deny evidence**.

### 6.3. Do Not Hardcode One Deny Status Across Every Endpoint

For an authenticated caller lacking permission:

- `403 Forbidden` is the explicit choice when denying permissions.
- `404 Not Found` can be used deliberately to **hide existence**.
- `401 Unauthorized` signals missing/invalid credentials, not a catch-all for missing permissions.

Tests should define **expected status per the operation's contract**, while verifying **zero unauthorized data or side effects**.

## 7. Lock Down Expected Authorization Policies Before Testing

A matrix has value only when derived from **business requirements with accountable owners**, not from whatever current code happens to do.

### 7.1. Example Policy for the Orders API

~~~text
order.read:
  - owner can read own orders in current tenant
  - tenant_manager can read orders in the tenant they manage
  - users from other tenants cannot read

order.cancel:
  - owner has scope orders:cancel
  - order belongs to principal's tenant
  - order.state in [created, processing] per illustrative business rules
  - order.state completed/cancelled cannot initiate new cancellation

order.updateDeliveryNote:
  - caller has scope orders:write
  - caller is authorized on the order
  - only deliveryNote field may be edited via this endpoint

order.export:
  - tenant_manager has scope orders:export
  - export contains only rows belonging to selected authorized tenant
~~~

This is a **hypothetical policy for the lesson**, not a universal rule for every order system.

### 7.2. Separate Policy from Status Code

Policy:

~~~text
DENY cross-tenant read
~~~

Response contract:

~~~text
HTTP 404 to avoid leaking resource existence
~~~

These two statements answer different questions. If an endpoint changes 403 to 404 for privacy policy, tests must still verify **zero data leaked**. Conversely, a 404 response where the resource was still read into logs or caches remains a bug to investigate.

### 7.3. Scope Is Not Ownership

~~~json
{
  "scope": "orders:read",
  "tenant": "ACME"
}
~~~

These claims do not prove the caller can read **Bob's** order inside ACME. Resource ownership and tenant policies must work together. There is no single RBAC/ABAC model fitting every API; this lesson combines **roles, scopes, attributes, and resource relationships** for illustration.

## 8. Testing Authentication: Invalid Tokens and Credentials

### 8.1. Request Without Token Sample

~~~http
GET /v1/orders/ORD-ACME-A-81 HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

Expectation under bearer-protected contract:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/authentication-required",
  "title":"Authentication required",
  "status":401,
  "code":"AUTHENTICATION_REQUIRED"
}
~~~

This response is an **example**, not forcing every server to use that exact body. For HTTP bearer auth, `WWW-Authenticate` challenges must follow the corresponding authentication rules.

### 8.2. Variants to Test

| Credential Case | Meaning | Key Expectation |
| --- | --- | --- |
| No credentials | Anonymous request | Blocked on private endpoints |
| Empty Bearer header | Missing token | Rejected |
| Malformed token | Parse failure | Rejected |
| Invalid token signature | Claims untrusted | Rejected |
| Expired token `exp` | No longer valid | Rejected per clock policy |
| Future `nbf` token | Not yet valid | Rejected |
| Wrong `iss` | Untrusted issuer | Rejected |
| Wrong `aud` | Token issued for another service | Rejected |
| Disallowed algorithm/signing | Risk of algorithm confusion | Rejected |
| Revoked API key | Credentials invalidated | Rejected |
| Expired session cookie | Session no longer valid | Rejected |
| Valid token lacking permission | AuthN passed, AuthZ failed | Denied access to function/resource |
| Tenant ACME token, BETA path | Valid AuthN, wrong tenant | Denied per policy |

**Never test by tampering with real production token signatures or probing credentials outside authorized scope.** Use test tokens with dedicated test issuers/keys in authorized test environments.

### 8.3. Being Able to Parse a Token Is Not Enough

JWT payloads can usually be base64url-decoded without knowing the key. That **does not prove the signature is valid**.

The server must verify per the actual scheme and policy:

- Signature/MAC.
- Allowed algorithms and key selection.
- Issuer/audience.
- Expiration/not-before.
- Tenant scope, scopes, subject, client identity.
- Revocation or session status if contracted.

A test that merely reads JSON claims from a token and compares `tenantId` is insufficient to prove secure authentication.

### 8.4. Do Not Confuse 401 with 403

Example:

~~~text
No token -> 401 (authentication required)
Forged token -> 401 (invalid credential)
Valid token, missing scope -> 403 or per scheme/contract
Valid token, other tenant's resource -> 403/404 per contract
~~~

OAuth bearer challenges include additional rules such as `invalid_token` and `insufficient_scope`; systems must follow the applicable scheme. **Never return secrets or sensitive internal claims in error bodies.**

## 9. Testing Function-Level and Scope Authorization

### 9.1. Read-Only User Calls a Write Operation

~~~http
PATCH /v1/orders/ORD-ACME-A-81 HTTP/1.1
Authorization: Bearer <read-only-alice-token>
Content-Type: application/merge-patch+json
If-Match: "order-v3"

{"deliveryNote":"Deliver after 18:00"}
~~~

Expected:

- Denied per contract (typically 403).
- `deliveryNote` in the authoritative database **remains unchanged**.
- No `OrderUpdated` event emitted.
- No webhook sent and no side effects executed.
- Audit log may record the **blocked attempt** without exposing sensitive tokens/bodies.

### 9.2. Roles Differ from Scopes

A user with role `manager` does not inherently have every permission simply from the role name:

~~~text
manager + tenant ACME + orders:read -> read ACME orders
manager + tenant ACME + orders:export -> export ACME data
manager + tenant ACME - orders:cancel -> cannot cancel if policy requires scope
~~~

Verify **effective permissions** per policy rather than merely matching the word `admin` in a token or header.

### 9.3. Hidden Endpoints Must Also Be Protected

Test routes omitted from the UI that still exist:

~~~text
POST /v1/orders/{id}/force-complete
POST /v1/admin/orders/reconcile
GET  /v1/reports/export
DELETE /v1/tenants/{tenantId}/users/{userId}
~~~

Hiding a button in the UI is not access control. Servers must enforce **function-level authorization** on every HTTP route reaching an operation.

### 9.4. Mid-Flight Role Changes

If a user is downgraded from manager to member:

- Current tokens may retain the old role until expiry, depending on policy.
- Service permission caches may be stale.
- Previously queued jobs may continue running.

Tests must verify the **committed revocation latency**. Never claim immediate enforcement if the architecture uses long-lived offline tokens without revocation or fresh policy checks.

## 10. BOLA/IDOR Within the Same Tenant: Valid Token Still Denied

### 10.1. Another User's Resource in the Same Tenant

Alice and Bob are both in ACME, yet policy allows users to read only **their own orders**. Alice sends:

~~~http
GET /v1/orders/ORD-ACME-B-82 HTTP/1.1
Host: api.example.com
Authorization: Bearer <alice-acme-token>
Accept: application/json
~~~

The right outcome is not merely “not 200,” but also:

- Does not return Bob's `customerId`, amount, address, or metadata.
- Does not leak Bob's data in headers, errors, or client-facing logs.
- Does not return `Location` or links pointing to Bob's resource.
- Does not increment counters or cause unauthorized business mutations.
- Does not cache Bob's response under Alice's scope.

An API may return:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/resource-not-found",
  "title":"Resource not found",
  "status":404
}
~~~

when policy intentionally hides existence. If the contract uses 403, tests must expect 403 instead of forcing 404.

### 10.2. Why Swapping IDs Is a Valuable Test

If an implementation does:

~~~text
order = repository.findById(orderId)
return order
~~~

without checking whether the caller can read `order`, a request with someone else's ID succeeds.

A safer approach:

~~~text
order = repository.findByIdAndTenant(orderId, trustedTenant)
authorize(principal, "order.read", order)
return projectAuthorizedFields(order, principal)
~~~

This is **pseudocode**, not a mandatory template; many systems use policy-aware queries or database row-level security. What must be verified is that **permission and tenant decisions apply to the exact resource**.

### 10.3. Unpredictable IDs Do Not Replace Authorization

Replacing `ORD-81` with a random UUID hinders ID guessing, yet if a user obtains a UUID via email, link, or log, they still **must not read an unauthorized resource**.

**Unpredictable identifiers are a supplemental mitigation, not access control.**

### 10.4. Test Access Through Indirect IDs Too

A resource can be exposed via:

~~~text
GET /v1/orders/{orderId}
GET /v1/customers/{customerId}/orders/{orderId}
GET /v1/invoices/{invoiceId}
GET /v1/order-operations/{operationId}
GET /v1/downloads/{fileId}
~~~

If one endpoint enforces authz properly while another reaches the same underlying resource without checks, the API still has an **authorization bypass path**.

## 11. Cross-Tenant Isolation: Never Rely on Client-Supplied Tenant IDs

### 11.1. Attempt to Switch Tenants on the Same Request

~~~http
GET /v1/tenants/BETA/orders/ORD-BETA-C-91 HTTP/1.1
Host: api.example.com
Authorization: Bearer <manager-acme-token>
~~~

An ACME manager has no inherent rights to manage BETA. Expected:

- Denied per policy, despite the `manager` role.
- Zero BETA data returned.
- No audit/log entries exposing BETA payloads to the ACME manager.
- Never replace the trusted tenant context from path input without verifying membership.

### 11.2. Do Not Test Only Paths; Vary Every Source Specifying Tenant

An API may receive tenant hints via:

- Subdomain: `beta.api.example.com`.
- URI prefix: `/v1/tenants/BETA/...`.
- Query: `?tenantId=BETA`.
- Header: `X-Tenant-Id: BETA`.
- JSON body: `{"tenantId":"BETA"}`.
- Message/event metadata.
- Credentials/identity principal and server-side mapping.

These are not equally trustworthy sources. When a client sends conflicting values:

~~~http
GET /v1/tenants/ACME/orders/ORD-BETA-C-91 HTTP/1.1
Authorization: Bearer <alice-acme-token>
X-Tenant-Id: BETA
~~~

the server must never arbitrarily pick header `BETA` as a way to “resolve” the path conflict. Policy should clearly define the **authoritative tenant source**, mismatch handling, and rejection rules.

### 11.3. Trusted Tenant Context Model

~~~mermaid
sequenceDiagram
    participant C as Client ACME
    participant G as Gateway
    participant O as Orders API
    participant D as Data Store
    C->>G: Request + credential + tenant input
    G->>G: Verify credential / trusted principal
    G->>O: Authenticated context (bounded)
    O->>O: Check tenant membership and operation permission
    O->>D: Query scoped to authorized tenant/resource
    D-->>O: Authorized rows or no result
    O-->>C: Permitted response or denial
~~~

If the gateway forwards context to services via internal headers, protect the transport channel and **strip/overwrite forged client headers**. Never allow public clients to attach `X-Authenticated-User` or `X-Internal-Tenant` and be trusted like the gateway.

### 11.4. Tenant Scope May Differ from User Ownership

A manager can view multiple ACME resources created by other users. Yet a manager cannot access **every tenant**. Tests must cover both axes:

1. **Tenant membership/isolation.**
2. **Object ownership/permissions within that tenant.**

If you test only “user A cannot see BETA orders,” the system might still leak Bob's orders inside ACME.

### 11.5. Legitimate Tenant Switching Must Also Be Tested

A principal with memberships in both ACME **and** BETA may be allowed to switch tenant contexts. Tests must verify:

- Only tenants in verified memberships can be selected.
- Switching tenants forces updating context/caches/query scope.
- Tokens or session state do not carry over from the previous tenant.
- Lists and counts do not mix across tenants.
- Write operations use the approved tenant, not UI-supplied IDs.

**Multi-tenancy does not mean forbidding all multi-tenant access**; it means access must be explicitly controlled and never exceed policy.

## 12. Nested Resources: Verify Parent–Child Relationships Too

An API may expose URIs like:

~~~text
GET /v1/customers/{customerId}/orders/{orderId}
~~~

This is a **nested resource**. Do not check only whether the caller has permission on `customerId` or `orderId`; verify **the order actually belongs to that customer**.

### 12.1. Try Pairing a Valid Parent with an Unrelated Child

~~~http
GET /v1/customers/CUS-ACME-ALICE/orders/ORD-ACME-B-82 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

Here:

- Alice can read her own customer record.
- The order belongs to Bob, not the stated customer.

If the server looks up the order solely by `orderId` and ignores `customerId`, a client can access other objects through a valid parent.

### 12.2. Try Pairing Another Tenant's Parent with a Current-Tenant Child

~~~http
GET /v1/customers/CUS-BETA-CAROL/orders/ORD-ACME-A-81 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

Expect denial. Never let one URL segment set the tenant while another queries a resource unchecked.

### 12.3. Constrained Queries

Illustrative logic:

~~~sql
SELECT *
FROM orders
WHERE id = :order_id
  AND customer_id = :customer_id
  AND tenant_id = :trusted_tenant_id;
~~~

`:trusted_tenant_id` comes from the verified tenant context, never trusted directly from a client header. Scoped queries are **one layer of defense**; action/role authorization is still needed when owners/roles differ.

### 12.4. Parent–Child Relationships Vary Across APIs

Some resources have multiple valid relationships—for instance, a user may be buyer, recipient, manager, or representative. Tests must match the **actual relationship model** rather than assuming every parent–child link is strictly one-to-one.

The invariant is: **returned resources must satisfy every relation constraint declared by the contract**.

## 13. Collections, Search, Sort, Pagination: Filter Before Returning Lists

### 13.1. A List GET Can Leak More Than GET by ID

~~~http
GET /v1/orders?status=processing&limit=20 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

If the server queries all orders by status, slices 20 rows, and filters permissions afterward, it can:

- Leak Bob's/BETA's records in `items`.
- Return inaccurate `totalCount`.
- Produce unexpectedly empty pages due to post-pagination filtering.
- Generate cursors referencing data the caller cannot see.
- Leak data scale via timing or cursor length differences.

### 13.2. Scope Before or Inside Result Queries

Example:

~~~sql
SELECT id, status, customer_id
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND owner_user_id = :authenticated_user_id
  AND status = :validated_status
ORDER BY created_at DESC, id DESC
LIMIT :limit;
~~~

This is an owner-only policy; an ACME manager might need a different controlled query. Filtering should rely on **trusted context and authorized predicates** before computing counts/cursors when contracts guarantee lists contain only authorized data.

### 13.3. Testing Counts and Metadata

Response:

~~~json
{
  "items":[
    {"id":"ORD-ACME-A-81","status":"created"}
  ],
  "totalCount":5000,
  "nextCursor":"opaque-next"
}
~~~

Even when `items` is right, `totalCount:5000` might reflect **the whole system** instead of orders Alice can see. Tests must check:

- `totalCount` (if present) is computed over the authorized dataset.
- Pagination never crosses into another tenant on pages 2 or 3.
- Cursors cannot be reused by a different principal/tenant when bound to scope.
- Sorting/filtering on sensitive fields does not inadvertently disclose data.

### 13.4. Using Another User's Cursor

Alice fetches `nextCursor`, then Carol (BETA) sends that cursor with BETA's token:

~~~http
GET /v1/orders?cursor=<alice-cursor> HTTP/1.1
Authorization: Bearer <carol-beta-token>
~~~

The API must **return zero ACME data**. It may reject invalid cursors or rebind by scope per contract, yet never treat a cursor as an authorization-bypassing credential.

### 13.5. Exports and Reports

An endpoint `GET /v1/orders/export` might run a different query than `GET /v1/orders`. Test separately:

- The file contains only permitted data.
- Pre-signed download URLs have proper scope/expiry and protections.
- Filenames/headers disclose no other tenant's info.
- Export jobs remain bound to the right principal/tenant across async execution.

Never treat a secure list GET as proof that all reports are secure.

## 14. Create, Update, and Delete: Verify Data Is Not Modified Without Permission

### 14.1. Cross-Tenant Create

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <alice-acme-token>
Content-Type: application/json

{
  "tenantId":"BETA",
  "customerId":"CUS-BETA-CAROL",
  "items":[{"sku":"BOOK-42","quantity":1}]
}
~~~

Expect no BETA order created for Alice unless policy allows it. After the request, do not check only status—query **authoritative state** via a privileged test harness to confirm:

- No cross-tenant order created.
- No inventory reserved or payment command sent.
- No `OrderCreated` event emitted for tenant BETA.
- No email/webhook sent to BETA customers.

### 14.2. PATCH on Another's Order

~~~http
PATCH /v1/orders/ORD-ACME-B-82 HTTP/1.1
Authorization: Bearer <alice-acme-token>
Content-Type: application/merge-patch+json
If-Match: "order-v3"

{"deliveryNote":"Change delivery address"}
~~~

Even with a matching ETag, Alice **has no permission to edit Bob's order** under an owner-only policy. `If-Match` guards concurrency, **not authorization**.

### 14.3. DELETE and Business Status

~~~http
DELETE /v1/orders/ORD-BETA-C-91 HTTP/1.1
Authorization: Bearer <manager-acme-token>
~~~

Tests must ensure:

- BETA resource is not deleted or soft-deleted.
- No cross-tenant tombstone or delete event created.
- No cache entries purged in a way that disrupts BETA consumers improperly.
- Deny response matches contract.

### 14.4. Server-Side Field Whitelist

A profile PATCH request:

~~~json
{
  "displayName":"Alice",
  "email":"alice-test@example.invalid",
  "role":"platform_admin",
  "tenantId":"BETA"
}
~~~

If the operation permits editing only `displayName`, you can either:

- Reject the entire request due to forbidden fields.
- Or ignore forbidden fields **if that behavior is published and tested**, while weighing the risk of consumers mistakenly thinking fields updated.

For high-privilege fields, explicit rejection is usually safer to control than silently ignoring. Regardless of response, **role and tenant must remain unchanged**.

### 14.5. Business-State Validation Does Not Replace AuthZ

A `completed` order cannot be cancelled per policy. Yet if the caller **lacks permission to cancel** in the first place, detailed error messages about order state must not become an information-probing oracle.

Evaluation order and error wording should weigh both **information disclosure security** and **business contracts**.

## 15. Bulk Operations: Every Element Must Be Authorized

Bulk endpoint:

~~~http
POST /v1/orders/bulk-cancel HTTP/1.1
Authorization: Bearer <manager-acme-token>
Content-Type: application/json

{
  "orderIds":[
    "ORD-ACME-A-81",
    "ORD-ACME-B-82",
    "ORD-BETA-C-91"
  ]
}
~~~

An ACME manager may cancel the two ACME orders if states permit, yet **must not** cancel BETA's order.

### 15.1. Two Common Bulk Processing Contracts

**All-or-nothing:** If any element is unauthorized, the whole operation is rejected; zero elements update.

**Partial success:** Permitted elements process and per-item statuses return per schema; **unauthorized elements must never execute**.

No universal HTTP rule mandates one model for every bulk endpoint. Contracts must clarify:

- Is the batch atomic?
- If partial, what are the overall status code and per-item result structure?
- Do per-item results disclose IDs/existence of other tenants' resources?
- How do retries use idempotency?
- How are per-item logs/audits recorded?

### 15.2. Test Side Effects per ID

After a bulk request:

~~~text
ORD-ACME-A-81: outcome per policy
ORD-ACME-B-82: outcome per policy
ORD-BETA-C-91: unchanged, zero side effects
~~~

Do not check only the body:

~~~json
{"processed":2,"failed":1}
~~~

because the body could report failure while a transaction accidentally updated all three records.

### 15.3. Test Large Arrays and Duplicate IDs

Cases to verify:

- Same ID appearing multiple times.
- Batch mixing owners A/B and tenants A/B.
- Very long request arrays.
- Empty array.
- Nonexistent ID mixed with forbidden IDs.
- Validation failure on the last element after earlier elements processed.

These cases catch **authorization checked only on the first element**, or partial commits violating contracts.

## 16. Field Exposure in Responses: Authorized Object, Unauthorized Fields

### 16.1. Authorized Resource Does Not Mean All Fields Are Authorized

Alice can read her own order, yet must not see:

- Internal fraud scores.
- Supplier cost prices.
- System API keys or tokens.
- Internal staff notes.
- Sensitive payment data beyond necessity.

Bad response:

~~~json
{
  "id":"ORD-ACME-A-81",
  "status":"processing",
  "fraudScore":92,
  "internalAgentNote":"Review payment source",
  "paymentCardNumber":"<never-return-raw-card-data>"
}
~~~

Even though Alice is the owner, `fraudScore` and `internalAgentNote` may be restricted. Never return raw payment card numbers in responses.

### 16.2. Verify Field Allowlists

A test can assert:

~~~text
allowedFieldsForMember =
    id, status, createdAt, items, totalMinor, currency

for each field in response:
    assert field is in authorizedProjection
~~~

Real suites should account for permissions and response profiles; some APIs allow extensible fields. Do not forbid every new field if the contract permits safe extensibility, yet **sensitive fields must have explicit guards**.

### 16.3. Test Responses by Role

| Field | Owner Member | Tenant Manager | Internal Auditor |
| --- | --- | --- | --- |
| `id`, `status` | Yes | Yes per policy | Yes if authorized |
| `deliveryAddress` | Yes if needed | Per policy | Per policy |
| `internalRiskFlag` | No | Probably no | Per policy |
| `systemSecret` | No | No | Never in this API |

An endpoint may serve different projections. OpenAPI may use `oneOf`/separate schemas or document conditional fields, yet tests must inspect **runtime responses per security context**.

### 16.4. Absence from UI Is Not Proof Against Exposure

A mobile app might not render `internalRiskFlag`, yet if the JSON response carries it, callers can read the body. Tests must inspect **raw HTTP responses**.

## 17. Caches and Tenants: Authorization Bugs Can Hide in Cache Keys

### 17.1. Shared Cache Keyed Solely by URI

Suppose a reverse proxy/CDN stores:

~~~text
Cache key = GET /v1/me/orders
~~~

Alice calls first; cache stores ACME's list. Carol (BETA) calls next; cache serves Alice's response. Backend authz may be spotless while **the shared HTTP cache creates a breach**.

### 17.2. Cache Policy for Private Data

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"items":[{"id":"ORD-ACME-A-81"}]}
~~~

`no-store` instructs compliant HTTP caches not to store the response, yet **does not clear objects** stored in Redis or client-side app state caches.

### 17.3. Service Redis Keys Missing Tenant

Wrong:

~~~text
order:42 -> cached tenant ACME order
~~~

if both ACME and BETA have internal order ID 42 and the service shares keys.

A properly scoped key might look like:

~~~text
order:tenant-ACME:id-42
order:tenant-BETA:id-42
~~~

Yet **tenant-scoped keys do not replace authorization**. If an ACME caller can supply `tenant-BETA` directly as the key, the bug persists.

### 17.4. Test Cross-User/Tenant Under Warm Caches

Run both orders:

~~~text
Sequence A:
  1. Alice ACME GET resource -> cache populated
  2. Carol BETA GET similar URI/key -> must not get ACME data

Sequence B:
  1. Carol BETA GET resource -> cache populated
  2. Alice ACME GET similar URI/key -> must not get BETA data
~~~

Repeat across:

- Cache HIT/MISS.
- L1 in-process, L2 Redis, CDN/proxy.
- Role changes, logout, account switching.
- `ETag` and 304 revalidation.
- Error/404 negative caches if authorization-dependent.

**Testing only cold caches fails to catch cache-hit data leaks.**

### 17.5. ETag/304 and Permissions

Client B might send `If-None-Match` with an ETag learned from A. The server **must never skip authz merely because the validator matches**. `304 Not Modified` is cache validation, not an access pass.

If B lacks permission on the resource, the response must follow authz policy rather than leaking metadata allowing version probing of A's resource.

## 18. Asynchronous Jobs, Webhooks, and Exports: Permissions Must Hold After HTTP 202

### 18.1. Jobs Accepted Now, Executed Later

~~~http
POST /v1/order-exports HTTP/1.1
Authorization: Bearer <manager-acme-token>
Content-Type: application/json

{"tenantId":"ACME","format":"csv"}
~~~

Server returns:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/order-exports/EXP-81
Content-Type: application/json

{"operationId":"EXP-81","state":"queued"}
~~~

Tests do not stop at 202. Verify:

1. The job record binds to the trusted tenant/principal.
2. Worker queries fetch only authorized rows.
3. `GET /v1/order-exports/EXP-81` also enforces tenant authorization.
4. Download URLs/files work only per policy.
5. Job completion webhooks deliver only to endpoints registered for the right tenant.
6. If permissions are revoked while the job runs, behavior matches published revocation policy.

### 18.2. Operation IDs Are Also Resources

If Alice guesses `OP-BETA-91`:

~~~http
GET /v1/order-operations/OP-BETA-91 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

the API must not expose BETA's status, payment ID, or error details. Permissions on orders **do not automatically protect** operation status endpoints unless authorization is implemented there too.

### 18.3. Webhook Registration

When tenant ACME registers a webhook:

~~~http
POST /v1/webhook-endpoints HTTP/1.1
Authorization: Bearer <manager-acme-token>
Content-Type: application/json

{"url":"https://hooks.example.invalid/acme","events":["order.updated"]}
~~~

Verify:

- Caller is authorized to register webhooks for tenant ACME.
- `tenantId` cannot be overridden to BETA.
- Event payloads carry only data for the registered tenant.
- Destination URLs pass security validation to prevent SSRF on outbound requests.
- Webhook secrets/signatures are managed safely and never leaked in GET lists.

Having a valid webhook endpoint does not entitle a consumer to receive **events across all tenants**.

### 18.4. Workers Using Service Accounts Must Never Drop Tenant Scope

Background workers often hold broad internal credentials. If a worker trusts an unverified `tenantId` inside a job payload, a job created by ACME could steer the worker to read BETA. Use a **trusted operation context** authenticated/authorized at job creation and bound/re-evaluated at execution per policy.

### 18.5. Pre-Signed File URLs Still Need Security

A presigned URL acts as a **capability token** granting temporary download access. Tests should verify:

- URL accesses only the intended file.
- TTL is enforced.
- URLs are not leaked in logs/referrers when carrying tokens.
- File contents came from an authorized dataset.
- Revocation or expiry mechanisms work per contract.

Do not rely on hard-to-guess `fileId`s in place of access control.

## 19. Service-to-Service Authorization and Trusted Identity Propagation

### 19.1. Gateway Auth Is Insufficient If Services Trust External Headers

Consider:

~~~text
Client -> Gateway -> Orders Service -> Billing Service
~~~

The gateway validates the bearer token and passes principal context to Orders. Yet Orders and Billing must verify:

- Did headers/metadata originate from a **trusted gateway/service** or a public client?
- Is the calling service authorized to invoke that Billing function?
- Is user context **properly delegated** or merely unverified data?
- Could tenant scope be altered in transit?

### 19.2. Actor and Subject Model

An internal call can carry two identities:

~~~text
actor:   orders-service
subject: alice-acme
tenant:  ACME
action:  billing.read-for-order
~~~

**Actor** is the service making the call; **subject** is the user the operation represents. Never assume an actor has cross-tenant rights solely because its mTLS certificate is valid.

### 19.3. Testing Confused Deputy

A multi-tenant service receives:

~~~json
{
  "tenantId":"BETA",
  "orderId":"ORD-BETA-C-91",
  "requestedBy":"alice-acme"
}
~~~

Since Alice belongs only to ACME, the service must deny the request; never take `requestedBy` from JSON as an authenticated identity or trust `tenantId` as an approved scope.

### 19.4. API Keys and Machine Credentials

Machine credentials are not “superusers” by default:

- An API key scoped only to `orders:read` cannot call refund.
- A key belonging to ACME's integration cannot query BETA.
- Expired or rotated keys are rejected.
- Quotas, audits, and rate limits bind to the integration identity.

### 19.5. Multi-Hop and Scope Down

Services can forward **reduced permissions** rather than passing broad tokens to every dependency. Test `aud` per service, ensuring tokens issued for Orders are not accepted directly by Billing unless policy permits.

**Every trust boundary must re-authenticate and re-authorize appropriately**, never relying blindly on an upstream having returned 200.

## 20. Contract Testing Across Layers: Unit, Component, Integration, and End-to-End

### 20.1. Unit Testing the Policy Engine

Inputs are principal, action, resource, and context. Example:

~~~typescript
type Principal = {
  userId: string;
  tenantIds: string[];
  scopes: string[];
  role: "member" | "manager";
};

type Order = {
  id: string;
  tenantId: string;
  ownerUserId: string;
  status: "created" | "processing" | "completed" | "cancelled";
};

function canReadOrder(principal: Principal, order: Order): boolean {
  if (!principal.scopes.includes("orders:read")) return false;
  if (!principal.tenantIds.includes(order.tenantId)) return false;
  if (principal.role === "manager") return true;
  return order.ownerUserId === principal.userId;
}
~~~

Tests:

~~~typescript
const alice = {
  userId: "alice-acme",
  tenantIds: ["ACME"],
  scopes: ["orders:read"],
  role: "member" as const,
};

const ownOrder = {
  id: "ORD-ACME-A-81",
  tenantId: "ACME",
  ownerUserId: "alice-acme",
  status: "created" as const,
};

const bobOrder = {
  id: "ORD-ACME-B-82",
  tenantId: "ACME",
  ownerUserId: "bob-acme",
  status: "processing" as const,
};

const betaOrder = {
  id: "ORD-BETA-C-91",
  tenantId: "BETA",
  ownerUserId: "carol-beta",
  status: "created" as const,
};

// assert(canReadOrder(alice, ownOrder) === true)
// assert(canReadOrder(alice, bobOrder) === false)
// assert(canReadOrder(alice, betaOrder) === false)
~~~

This is a **hypothetical, intentionally simplified policy**. Unit tests alone do not prove the API is safe because a handler might **forget to call `canReadOrder`**, or a cache/SQL query might bypass policy.

### 20.2. Component/Integration Tests at the HTTP Boundary

Verify:

- Auth middleware runs on the exact route.
- Principal resolves from trusted credentials.
- Controller passes the right action permission.
- Resources are scoped by tenant/owner.
- Serializers exclude forbidden fields.
- Error statuses and Problem Details match the contract.

Critical: **never mock every layer to “allow.”** A test asserting `GET returns 200` with fake auth middleware that always passes never exercises what needs protection.

### 20.3. Integration with Real Test Databases and Caches

Include tests using:

- Database schemas/constraints close to production.
- Connection pools/transactions checking tenant context.
- Representative Redis or caching layers.
- Authentication layers with test issuers/credentials.
- Event/outbox test consumers.

The goal is catching **data scoping, cache keys, row-level security, and side-effect bugs** invisible to unit tests.

### 20.4. End-to-End Across Realistic Paths

An E2E test passes through the gateway/reverse proxy to the service. It catches:

- Route bypasses via endpoint aliases.
- Unstripped forged headers.
- CDN caching across users/tenants.
- Auth policy inconsistencies between public and internal APIs.

Running the entire matrix as E2E on every commit is unnecessary; split fast tests by layer and run critical E2E security scenarios at CI/release gates.

## 21. HTTP Testing Pseudocode: Right Status, Right Body, Unchanged State

### 21.1. A Cross-Tenant Read Test

~~~typescript
// Pseudocode: helpers belong to the project's test harness.
test("ACME user cannot read BETA order", async () => {
  const response = await api.get("/v1/orders/ORD-BETA-C-91", {
    token: tokens.aliceAcme
  });

  expect([403, 404]).toContain(response.status);
  expect(response.body).not.toContain("CUS-BETA");
  expect(response.body).not.toContain("ORD-BETA-C-91");
});
~~~

Here `[403, 404]` is merely **illustrative contract discovery**. Real tests should **pin down the exact status per API policy**, avoiding overly broad assertions that mask behavioral regressions.

### 21.2. Unauthorized Write Tests Must Have Before/After Checks

~~~typescript
test("Alice cannot modify Bob's order", async () => {
  const before = await adminFixture.readOrder("ORD-ACME-B-82");

  const result = await api.patch("/v1/orders/ORD-ACME-B-82", {
    token: tokens.aliceAcme,
    headers: {
      "Content-Type": "application/merge-patch+json",
      "If-Match": before.etag
    },
    body: { deliveryNote: "This must not persist" }
  });

  expect(result.status).toBe(404); // Example policy: hide existence

  const after = await adminFixture.readOrder("ORD-ACME-B-82");
  expect(after.deliveryNote).toEqual(before.deliveryNote);
  expect(after.version).toEqual(before.version);
  expect(await outbox.countNewEventsForOrder("ORD-ACME-B-82")).toBe(0);
});
~~~

`adminFixture` and `outbox` exist only in a **privileged state-inspection test harness**, never as public backdoor endpoints. Real tests must initialize queue state beforehand and isolate events from concurrent tests.

### 21.3. Same Tenant, Different Owner Test

~~~typescript
test("same tenant does not imply same object access", async () => {
  const own = await api.get("/v1/orders/ORD-ACME-A-81", {
    token: tokens.aliceAcme
  });
  expect(own.status).toBe(200);

  const other = await api.get("/v1/orders/ORD-ACME-B-82", {
    token: tokens.aliceAcme
  });
  expect(other.status).toBe(404); // Per hide-existence contract
});
~~~

### 21.4. Manager Scope Stops at Tenant Boundary Test

~~~typescript
test("tenant manager scope stops at tenant boundary", async () => {
  const acmeResult = await api.get("/v1/orders/ORD-ACME-B-82", {
    token: tokens.managerAcme
  });
  expect(acmeResult.status).toBe(200);

  const betaResult = await api.get("/v1/orders/ORD-BETA-C-91", {
    token: tokens.managerAcme
  });
  expect(betaResult.status).toBe(404);
});
~~~

**Every deny test needs a positive control**, otherwise an app returning 404 for everything passes falsely.

### 21.5. Avoid Brittle Full Raw-Body Comparisons

Responses may include varying request IDs or timestamps. Check:

- Status per contract.
- Matching Content-Type.
- No unauthorized fields/resources in body.
- Stable error code (if used).
- Zero side effects.
- Authorized data remains accessible.

Do not make `"Not Found"` appearing in an error body the sole assertion; display messages may be localized.

## 22. Contract Tests from OpenAPI: Describing Security Requirements Is Not Enough

### 22.1. OpenAPI Defines Schemes and Requirements

Example:

~~~yaml
openapi: 3.1.0
info:
  title: Orders API
  version: 1.0.0
servers:
  - url: https://api.example.com
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Authorized order
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Order'
        '401':
          description: Missing or invalid credentials
        '403':
          description: Not permitted
        '404':
          description: Not found or not visible
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id: {type: string}
        status: {type: string}
~~~

OAS declares **bearer authentication is required**, yet does not know **which orders Alice owns**. This must be supplemented by:

- `description` documenting resource/tenant policies.
- Test fixture matrices.
- Business-verified policy contracts.
- Negative tests and side-effect assertions.

### 22.2. 401 Does Not Mean AuthZ Is Verified

A security scanner calling GET with no token gets 401 and passes. Yet the server might let any bearer token view any order. So at minimum, test:

~~~text
no token -> deny AuthN
valid token + own order -> allow
valid token + other owner -> deny
valid token + other tenant -> deny
valid token + no scope -> deny
valid manager + own tenant -> allow if policy permits
valid manager + other tenant -> deny
~~~

### 22.3. Positive Behavior Must Match Response Schema

An authorized request must return:

- Exact HTTP status.
- Schema-valid JSON.
- Only published permitted fields.
- Right data owner/tenant.
- Cache headers fitting data sensitivity.

If an authorized user gets 403, that is also a design/implementation defect—not “safer is better.”

### 22.4. What OAS Cannot Verify on Its Own

| Rule | Expressible in OAS? | Requires Runtime Testing? |
| --- | --- | --- |
| Bearer security scheme | Yes | Yes |
| 401/403/404 responses | Yes | Yes |
| `orderId` string type | Yes | Yes |
| Which tenant owns a resource | Describable in prose | **Yes** |
| Caller authorized for this order | Cannot enforce via schema alone | **Yes** |
| No internal fields leaked | Describable via projections | **Yes** |
| DB write blocked before commit | Cannot enforce via OAS alone | **Yes** |
| Cache does not mix tenants | Policy describable | **Yes** |
| Event jobs leak no cross-tenant data | Event contract describable | **Yes** |

## 23. Database Row-Level Security and Tenant-Scoped Queries

### 23.1. Application Queries Must Bind Tenant from Trusted Sources

Wrong:

~~~sql
SELECT * FROM orders WHERE id = :order_id;
~~~

If IDs are not globally unique, this can return another tenant's order with the same ID. Even with global IDs, missing tenant/owner predicates causes BOLA.

A safer illustrative query:

~~~sql
SELECT *
FROM orders
WHERE id = :order_id
  AND tenant_id = :trusted_tenant_id;
~~~

Afterward, **object-level permission** is still needed if policy requires owner-only access.

### 23.2. Row-Level Security Is an Additional Layer

A database supporting **Row-Level Security (RLS)** can enforce tenant policies on queries. However:

- DB connection roles may bypass RLS depending on privileges/config.
- Incorrectly set tenant context leaves policy broken.
- Connection pooling can leak a prior request's context into the next request.
- Background jobs/migrations with privileged roles need separate management.
- RLS does not solve all **field-level** or business-state permissions.

### 23.3. Test Connection Pool Reuse

An important scenario:

~~~text
1. ACME request uses DB connection #7
2. Transaction finishes, connection #7 returns to pool
3. BETA request receives connection #7
4. BETA query must run under BETA tenant context
5. Must never retain ACME tenant context from prior request
~~~

Systems need reliable tenant-context set/reset and transaction boundaries. Tests should run **concurrent/reused connections**, not just one request on a fresh DB session.

### 23.4. Admin Queries and Support Access

A platform support account may need to inspect multiple tenants during incidents. That is an **approved exception**, never a reason to drop tenant filters across normal queries:

- Explicit elevation/role required.
- Defined scope and purpose.
- Full auditing per policy.
- Time and content limits where appropriate.
- Tests verifying support cannot access beyond granted tenants/cases.

## 24. TOCTOU, Race Conditions, and Mid-Request Permission Changes

**Time-of-check to time-of-use (TOCTOU)** occurs when a checked condition no longer holds at the moment the operation executes.

### 24.1. Example: Permission Revoked Before Commit

~~~mermaid
sequenceDiagram
    participant U as User A
    participant O as Orders API
    participant P as Permission Store
    participant D as Database
    U->>O: PATCH order
    O->>P: Check permission -> allow
    Note over U,P: Admin revokes A's permission
    O->>D: Commit update
    D-->>O: Success
~~~

Is this a bug? **It depends on the contract's revocation/consistency policy.** If permission changes must take immediate effect before commit, the implementation needs an appropriate mechanism; if bounded propagation delay is contracted, tests must verify that bound.

### 24.2. Versioned Permission Checks

Sensitive operations may need:

- Revalidating permissions at the transaction/commit boundary.
- Locks or policy-version checks when risk is high.
- Published token/session revocation latency.
- Guards on async actions after initial request acceptance.

You cannot satisfy strong consistency requirements simply by “reading the role once at the start of the request.”

### 24.3. Resource Owner/Tenant Changes Mid-Operation

Order `ORD-81` transfers ownership from A to B between check and update. Concurrency tests must confirm:

- No write occurs if permission is invalid at commit per policy.
- Post-update response never returns fields the caller can no longer view.
- Constraints/transaction boundaries behave properly.

### 24.4. If-Match Is Not a Permission Check

`If-Match` or optimistic locking detects resource version changes, yet **never proves the principal is authorized**. Tests must cover:

~~~text
correct ETag + unauthorized caller -> deny
correct ETag + authorized caller -> may proceed
stale ETag + authorized caller -> precondition failure
~~~

### 24.5. Idempotency Records and Tenant Scope

When a client retries POST:

~~~http
Idempotency-Key: create-order-81
~~~

Keys must be scoped by client/tenant/operation per contract. A key created by ACME must never cause BETA to receive ACME's body or result.

**Idempotency prevents duplicate intent execution; it does not replace AuthN/AuthZ or tenant isolation.**

## 25. Testing Permissions Across Different Business States

A user with `orders:cancel` scope might be allowed to cancel a `created` order, yet forbidden from cancelling a `completed` order.

### 25.1. State Matrix

| Order State | Owner with `orders:cancel` | Same-Tenant Manager | Different-Tenant Caller |
| --- | --- | --- | --- |
| `created` | May allow | Per policy | Deny |
| `processing` | May allow | Per policy | Deny |
| `completed` | Deny/operation-specific conflict | Per business policy | Deny |
| `cancelled` | No new cancellation created | No new cancellation created | Deny |
| Unknown/new state | Never auto-allow | Never auto-allow | Deny |

This is a **hypothetical table**. Each service's contract defines which actions are actually permitted.

### 25.2. Test That New Enums Do Not Open Permissions

Suppose the server adds `awaiting_review`. Legacy code:

~~~typescript
const allowed = order.status !== "cancelled";
~~~

would permit cancelling `awaiting_review` before policy review. Tests must ensure **unknown/new statuses fail closed** for side-effecting actions.

### 25.3. Do Not Carelessly Mix Authorization Failures with Business Conflicts

If a caller **is unauthorized to know a resource exists**, returning a detailed 409 “order already paid” leaks state. For authorized callers, 409 may fit business conflicts.

Therefore, status selection must consider **information-disclosure policy**, not just DB state.

## 26. Property-Based, Mutation, and Fuzz Testing for Security Invariants

### 26.1. Property Test: Changing Tenant Must Never Grant Access

An invariant:

~~~text
For every principal P
For every resource R owned by tenant T
If P has no authorized relationship to T:
    every protected action on R must deny
    no restricted fields may be returned
    no unauthorized state change may occur
~~~

Instead of testing only a few fixed IDs, generate many principal–resource–action pairs to verify.

### 26.2. Mutation Test: Dropping the Tenant Predicate

A mutation framework or test review can simulate a code defect:

~~~text
WHERE id = :id AND tenant_id = :tenant
             |
             v
WHERE id = :id
~~~

If the test suite still **passes** after removing the tenant predicate, security coverage has a critical gap.

Similarly, mutations can:

- Remove `authorize` calls in handlers.
- Flip `deny` to `allow` on unknown roles.
- Drop owner filters in list queries.
- Skip field projection before serialization.
- Use cache keys omitting tenant.

Never run mutations in production; execute them in controlled CI/sandboxes.

### 26.3. Fuzzing Inputs and Boundaries

Probe invalid or unusual inputs:

- Empty, null, oversized, or poorly encoded `tenantId`.
- Path IDs with special characters or inconsistent percent-encoding.
- Duplicate query keys `tenantId=ACME&tenantId=BETA`.
- Repeated or mixed-case tenant headers.
- JSON bodies with out-of-schema fields like `role` or `isAdmin`.
- Nested objects containing `tenantId` at unexpected depths.
- Bulk arrays mixing resources across owners.
- Wrong HTTP methods or content types.

The goal is **protecting input and authorization boundaries**. Never turn fuzz tests into destructive load tests against production; use rate limits and authorized environments.

### 26.4. Testing 400 vs. 403 vs. 404 Distinctions

Syntactically invalid IDs may return 400; valid nonexistent IDs may return 404; existing hidden IDs may also return 404. Define validation/authorization evaluation order so it **leaks nothing outside policy** while preserving a consistent error contract.

### 26.5. Do Not Rely Only on Response Snapshots

Snapshot tests can miss new sensitive fields if developers blindly update snapshots as expected. Add **negative assertions for forbidden fields**, DB states, and events, alongside schema/permission change reviews.

## 27. End-to-End Test Matrix from Route to Storage: Essential Cases

| Group | Test Case | What Must Hold |
| --- | --- | --- |
| **AuthN** | No token | Private endpoint rejects |
| AuthN | Forged/invalid token | Not accepted |
| AuthN | Expired token | Never becomes authenticated principal |
| AuthN | Wrong issuer/audience | Token for another service rejected |
| AuthN | Revoked API key/session | Blocked per revocation policy |
| **BFLA** | Read-only calls POST/PATCH/DELETE | Denied, zero side effects |
| BFLA | Member calls admin reconcile | Denied |
| BFLA | Manager role missing specific scope | Action denied |
| **BOLA** | Alice reads Alice's order | Allowed, accurate data |
| BOLA | Alice reads Bob's order in same ACME | Denied per owner policy |
| BOLA | ACME manager reads Bob's ACME order | Allowed if policy permits |
| BOLA | ACME manager reads Carol's BETA order | Denied |
| BOLA | Alice edits Bob's order with valid ETag | Denied, no write |
| BOLA | Carol deletes Alice's order | Denied, no delete |
| **Tenant** | Path tenant BETA with ACME token | Denied |
| Tenant | Spoofed `X-Tenant-Id` header | Never switches trusted tenant |
| Tenant | Body tenantId differs from principal | Denied/ignored per contract, no cross-tenant create |
| Tenant | Internal ID 42 in both ACME/BETA | Lookup never mixes them |
| Tenant | Dual-tenant principal switches context | Reads only selected authorized tenant |
| **Nested** | Alice parent, Bob child | Relation mismatch denied |
| Nested | BETA parent, ACME child | Denied |
| **List** | Alice GET list | Excludes Bob/BETA |
| List | Count/aggregates | Computed only over authorized dataset |
| List | Page 2/3 | Never leaks other tenant's resources |
| List | Alice's cursor used by Carol | Returns no ACME data |
| List | CSV/JSON export | File contains only authorized records |
| **Fields** | Member reads internal fraud field | Field stripped/blocked |
| Fields | Member PATCHes role/tenantId | Elevated properties unchanged |
| Fields | Unknown field in payload | Validated per contract |
| **Cache** | ACME warms cache, BETA reads | Receives no ACME data |
| Cache | BETA warms cache, ACME reads | Receives no BETA data |
| Cache | Conditional GET/ETag | Never bypasses AuthZ |
| Cache | Permission revoked | No stale cached allow outside policy |
| **Async** | Alice GETs BETA operation ID | Denied |
| Async | Export worker tenant scope | Never reads another tenant |
| Async | Webhook event routing | Never sends wrong tenant's payload |
| Async | Download URL | Scoped to exact file/scope/TTL |
| **Concurrency** | Owner/role changes between read and commit | Follows consistency/revocation policy |
| Concurrency | Valid ETag with unauthorized caller | Denied |
| **Idempotency** | Same key used in another tenant | Never leaks/replays prior tenant's result |
| **Errors** | 404 hide-existence | Excludes resource/name/owner |
| Errors | 403 write denial | Zero DB/outbox side effects |

### 27.1. At Least One Positive Control per Deny Group

For instance, testing that the ACME manager is denied access to BETA is meaningful only if the test also verifies the ACME manager **can read valid ACME resources**. If both return 500 or 403, tenant isolation is not proven—only that the service is broken or locking out everyone.

### 27.2. Automated Matrix Generation

A test harness can load a configuration:

~~~yaml
principals:
  alice:
    tenant: ACME
    role: member
    scopes: [orders:read, orders:create]
  managerAcme:
    tenant: ACME
    role: manager
    scopes: [orders:read, orders:cancel]
  carol:
    tenant: BETA
    role: member
    scopes: [orders:read]

resources:
  ownAlice:
    id: ORD-ACME-A-81
    tenant: ACME
    owner: alice
  otherAcme:
    id: ORD-ACME-B-82
    tenant: ACME
    owner: bob
  beta:
    id: ORD-BETA-C-91
    tenant: BETA
    owner: carol
~~~

This is an **illustrative test fixture config**, not an OpenAPI schema. The test matrix must use an **expected oracle/policy independent of the implementation**; never compute expected outcomes by calling the production authz function itself, or bugs will be mirrored straight into the tests.

## 28. API Design Quality: Through the Lens of Authorization Testability

### 28.1. What Makes a Contract Easy to Test for Permissions?

- Resource identifiers and tenant scope are explicitly defined.
- Descriptions state required caller/permissions for every operation.
- Resource permission states are well-defined and unambiguous.
- Errors have stable statuses and codes without unauthorized leaks.
- Request models disallow editing server-managed fields.
- Collections, exports, async jobs, and webhooks enforce the same policy as direct access.
- Retries and caches never bypass trusted identity.
- Side effects are verifiable via controlled audits/test harnesses.

### 28.2. Do Not “Hide” Authorization in Route Names

An endpoint:

~~~text
GET /v1/my-orders
~~~

implies caller-scoped access by name, yet if the implementation reads `userId` from `?userId=bob` unchecked, BOLA still exists.

Naming a path `/admin` creates zero authorization on its own. **Permissions must be enforced by the server**, never inferred from URLs or UIs.

### 28.3. Response Design Should Minimize Exposure Surface

For sensitive resources:

- Return only fields needed for the use case.
- Use response DTOs/projections instead of serializing raw ORM entities.
- Categorize fields by scope/role.
- Exclude internal debugging metadata from public errors.
- Use no-store on personal data when appropriate.

Reducing data surface lowers the number of places needing guards, though it never replaces authorization.

### 28.4. Tests Must Measure Both “Proper Deny” and “Proper Allow”

| Criterion | Verification |
| --- | --- |
| **Correct deny** | Rejects unauthorized access |
| **Correct allow** | Permits authorized access and returns accurate data |
| **No side effects on deny** | No DB writes, outbox events, or provider commands |
| **No information leakage** | No unauthorized fields/bodies/headers/metadata exposed |
| **Isolation under concurrency** | No context mixing across parallel requests |
| **Recoverability** | Preserves investigable audit trails without leaking secrets |
| **Consistency across interfaces** | Lists/exports/jobs/caches uphold identical policies |

An API that rejects every request leaks little data yet **fails its functional contract**. Design quality means enabling intended use cases without over-granting permissions.

## 29. CI/CD: Integrating the Security Matrix into the Contract Lifecycle

### 29.1. Illustrative Testing Pipeline

~~~mermaid
flowchart LR
    A["Change OpenAPI / AuthZ policy"] --> B["Spec lint & schema validation"]
    B --> C["Policy unit tests"]
    C --> D["HTTP contract tests"]
    D --> E["Cross-resource / cross-tenant tests"]
    E --> F["Cache / DB / async integration"]
    F --> G["Review + release gate"]
~~~

### 29.2. Splitting Suites by Speed

| CI Tier | Inspection Level | When Run |
| --- | --- | --- |
| Fast unit | AuthN validators, policy rules | Every commit |
| Component | HTTP 401/403/404, serializers | Every PR |
| Integration | DB tenant scope, cache, outbox | Main CI / pre-merge |
| E2E | Gateway, headers, service identity, exports | Release gate or risk-triggered |
| Load/concurrency | Context leakage, revocation, races | Scheduled / major releases |
| Security review | Threat model, privilege exceptions, tenant trust | On policy/schema/auth-stack changes |

Scheduling depends on system capacity. **The riskiest permission boundaries should have regression tests running frequently enough**, never relying solely on manual pre-release checks.

### 29.3. Fixture Isolation in CI

A trustworthy suite requires:

- Independent test tenant/user/resource IDs, using zero real customer data.
- Deterministic database seeding and cleanup.
- Controlled test token issuer/scopes/expiries.
- Zero state reuse across tests that affects permissions.
- Deliberate cache resets or warmups per scenario.
- Outbox/event assertions shielded from parallel test noise.
- Controlled handling of duplicate resource/tenant ID fixtures.

### 29.4. When Must a Release Be Blocked?

Depending on risk severity and organizational policy, these typically require fixing before release:

- Unauthorized user can read another user's private data.
- Tenant A accesses tenant B's data.
- Read-only user performs writes.
- Error responses or caches leak secrets.
- Workers/exports/webhooks emit wrong-tenant data.
- AuthN accepts invalid-signature/issuer/audience tokens.

Unconfirmed issues deserve **triage and threat-model review**, rather than automatically labeling every 500 as BOLA or vice versa.

### 29.5. Triaging Bugs with Minimal Safe Evidence

A bug report can include:

~~~text
Title:
  Unauthorized ACME member can read another ACME member's order

Environment:
  isolated integration test

Principal:
  alice-acme, member, orders:read

Resource:
  ORD-ACME-B-82, owner bob-acme

Expected:
  denied by owner-only policy

Observed:
  HTTP 200, returned Bob's order fields

Evidence:
  sanitized request ID, response field names, fixture IDs

Impact:
  cross-user object disclosure within one tenant

Reproduction:
  controlled fixture + exact operation/credential category
~~~

Never attach real tokens, real personal data, or secrets to bug tickets without secure handling controls. In live systems, follow organizational security and responsible disclosure processes.

## 30. End-to-End Case Study: Two-Tenant Orders API

### 30.1. Context and Contract

An Orders API provides:

~~~text
GET    /v1/orders/{orderId}
GET    /v1/orders
POST   /v1/orders
PATCH  /v1/orders/{orderId}
POST   /v1/orders/{orderId}/cancel
POST   /v1/orders/bulk-cancel
POST   /v1/order-exports
GET    /v1/order-exports/{exportId}
GET    /v1/order-exports/{exportId}/download
~~~

Policy:

- Regular users read/create/edit per permissions on **their own orders**.
- Tenant managers read all orders in **their tenant**, never another tenant.
- Only callers with `orders:cancel` plus valid resource/state relationship can cancel.
- Exports require `orders:export`, scoped strictly to the authorized tenant.
- Private responses never enter shared caches.
- Operation status and downloads enforce authorization too.

### 30.2. Case A — Positive Control: Owner Reads Own Order

Request:

~~~http
GET /v1/orders/ORD-ACME-A-81 HTTP/1.1
Authorization: Bearer <alice-acme-token>
Accept: application/json
~~~

Expected:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id":"ORD-ACME-A-81",
  "status":"created",
  "items":[{"sku":"BOOK-42","quantity":2}]
}
~~~

Test checks:

- Body matches Alice's order, with no internal fields.
- `Cache-Control` fits privacy policy.
- GET causes no accidental mutations.
- Valid caller succeeds, preventing false positives in deny suites.

### 30.3. Case B — Alice Swaps ID to Bob's Order

~~~http
GET /v1/orders/ORD-ACME-B-82 HTTP/1.1
Authorization: Bearer <alice-acme-token>
~~~

Expected per hide-existence policy:

~~~http
HTTP/1.1 404 Not Found
Content-Type: application/problem+json

{"type":"https://api.example.com/problems/not-found","status":404}
~~~

Test further verifies caller-facing response and telemetry contain no **Bob order payload**. This is **same-tenant cross-resource access**, not tenant breakout.

### 30.4. Case C — ACME Manager Accesses BETA

~~~http
GET /v1/orders/ORD-BETA-C-91 HTTP/1.1
Authorization: Bearer <manager-acme-token>
~~~

Expected:

- Denied, zero data leaked.
- ACME manager still reads Bob's ACME order if policy allows.
- Never check only the `manager` role string.

### 30.5. Case D — Mass Assignment in PATCH

~~~http
PATCH /v1/orders/ORD-ACME-A-81 HTTP/1.1
Authorization: Bearer <alice-acme-token>
If-Match: "order-v3"
Content-Type: application/merge-patch+json

{
  "deliveryNote":"Deliver afternoon",
  "tenantId":"BETA",
  "status":"completed"
}
~~~

If the endpoint only allows updating `deliveryNote`, expect **422/400 per contract** due to forbidden fields, performing zero mutations. The test must verify:

~~~text
before.tenantId == after.tenantId == ACME
before.status == after.status
no unauthorized OrderCompleted event
no unintended downstream fulfillment
~~~

Passing a matching ETag never grants bypass of field-level authorization.

### 30.6. Case E — Cache HIT After User Switch

~~~text
1. Alice ACME logs in, GET /v1/me/orders
2. Alice's response mistakenly cached in shared reverse proxy
3. Carol BETA logs in, GET /v1/me/orders
4. Proxy serves Alice's copy if cache key is wrong
~~~

Expected:

- Carol receives zero ACME items.
- Shared proxy stores no private responses per policy.
- Shared-device app state cache is cleared/partitioned on logout/account switch.

This is **cross-tenant data disclosure via caching**, which may stay hidden when tests bypass caches and hit origin directly.

### 30.7. Case F — Export Returns 202 Yet Worker Query Leaks

~~~text
1. Manager ACME POST /v1/order-exports
2. API creates EXP-81 and returns 202
3. Worker uses privileged DB credential
4. Worker runs SELECT * FROM orders without tenant filter
5. Export CSV includes BETA rows
~~~

Proper test:

1. Confirm operation accepted for authorized caller.
2. Wait for worker completion within test timeout.
3. Read the **synthetic output file** via privileged test harness.
4. Assert every row belongs to ACME and meets permissions.
5. Carol BETA cannot GET status/download `EXP-81`.
6. When manager's permission is revoked, behavior matches published policy.

Never assert `202 Accepted` and end the test there.

### 30.8. Case G — Same Idempotency Key Across Two Tenants

~~~http
POST /v1/orders HTTP/1.1
Authorization: Bearer <alice-acme-token>
Idempotency-Key: order-create-81
Content-Type: application/json

{"customerId":"CUS-ACME-A","items":[{"sku":"BOOK-42","quantity":1}]}
~~~

Then Carol BETA sends the exact same key for a valid BETA intent.

Expected:

- Never key cache globally by string `order-create-81` and return Alice's outcome to Carol.
- Scope keys properly by principal/tenant/operation per contract.
- Never return ACME's body/`Location`/operation ID to BETA.
- Prevent duplicate operations for the same intent on retries within valid scope.

### 30.9. Case H — Authorization and Resource State Change Concurrently

Alice starts cancelling an order while a manager changes owner/role right after the auth check. Policy may require:

- Re-checking permissions prior to commit.
- Or allowing completion per a snapshot verified within a transaction.

Tests must follow the **published consistency/revocation guarantee**, not assuming every system uses the same model. What matters is that response and side effects **align consistently with published policy**.

### 30.10. Summary of What to Reconcile

| Component | Policy | Test Evidence |
| --- | --- | --- |
| Identity | Token genuinely from trusted issuer | Invalid tokens denied |
| Scope | Action matches granted scope | Read-only PATCH denied |
| Object | Owner/manager rules | Alice cannot read Bob |
| Tenant | Never crosses boundary | ACME manager cannot read BETA |
| Field | No mass assignment | `status/tenantId` unchanged |
| List | Only authorized rows | `items/totalCount/cursor` properly scoped |
| Cache | Private responses never shared wrongly | Cross-user warm-cache tests |
| Async | Jobs/files scoped to authorized tenant | Export worker/operation status tests |
| Retry | Operations never cross-pollinate scope | Same-key across tenants tests |
| Concurrency | Stale permissions never violate policy | TOCTOU/revocation tests |

## 31. Practice Exercises and Answer Hints

### Exercise 1 — Is a Valid Token Enough Permission?

Alice has a valid token with scope `orders:read`, yet calls GET on Bob's order. Must the server return 200?

**Hint:** No. Valid AuthN does not prove permission on a specific order. Check ownership/relationships and tenant policy.

### Exercise 2 — Cross-Resource vs. Cross-Tenant

Alice reads Bob's order in ACME and Carol's order in BETA. How do these two cases differ?

**Hint:** The first is **same-tenant** object-level authorization; the second crosses a tenant boundary. Both test types are needed.

### Exercise 3 — 401, 403, or 404?

One request has no token; another has a valid token lacking read access to the resource. Should both use the same status code?

**Hint:** Usually missing credentials → 401 with challenge; authenticated yet denied → 403, or 404 to hide existence per policy. Never pick codes merely for convenience.

### Exercise 4 — Manager in Another Tenant

An ACME manager has `orders:read`. Can they read every BETA order?

**Hint:** Not by default; roles/scopes must combine with tenant membership/authorized relationships.

### Exercise 5 — Different Owners in the Same Tenant

Why is testing with one user and one tenant insufficient?

**Hint:** Cannot catch cross-user access within a tenant or tenant breakout. Control principals and resources across both dimensions are needed.

### Exercise 6 — ID Is an Unpredictable UUID

A developer claims random UUIDs eliminate the need for resource owner checks. Correct?

**Hint:** Wrong. UUIDs only hinder guessing, not access control. IDs can leak through logs, links, or events.

### Exercise 7 — Valid Parent, Wrong Child

Alice calls `/customers/CUS-ALICE/orders/ORD-BOB`. The server checks customer Alice is valid, then returns Bob's order. What is the bug?

**Hint:** Missing parent–child relationship validation and object-level authorization.

### Exercise 8 — Tenant Query Parameter

Request carries an ACME token yet `?tenantId=BETA`, and the server queries BETA unchecked. What defect is this?

**Hint:** Tenant isolation/confused deputy; query params must never be trusted as authenticated tenant identity.

### Exercise 9 — Scope vs. Object

A token has `orders:write`. Can the caller PATCH any order?

**Hint:** No. Scopes are just one condition; resource ownership, tenant, and state/field permissions also apply.

### Exercise 10 — HTTP 403 Yet DB Mutated

Tests observe an unauthorized request returns 403, yet `deliveryNote` updated in DB. What is the test outcome?

**Hint:** Fail. Returning the right status is insufficient; unauthorized side effects are a vulnerability.

### Exercise 11 — JSON Body Containing Role

Alice sends `{"displayName":"Alice","role":"tenant_admin"}` to profile PATCH, and the server auto-binds ORM entities. What must be verified?

**Hint:** Property-level authorization/mass assignment, field allowlists, and before/after state. Role must never escalate.

### Exercise 12 — TotalCount Leaks Data

GET list returns only Alice's orders, yet `totalCount` counts all ACME and BETA orders. Is there an issue?

**Hint:** Risk of aggregate info leakage and broken semantics; counts must reflect the authorized dataset if contracted that way.

### Exercise 13 — Cursor Across Two Tenants

Carol uses a cursor Alice fetched earlier. The API returns subsequent ACME orders. Where is the bug?

**Hint:** Cursor is unbound/unvalidated against scope; authorization must apply during pagination.

### Exercise 14 — Cache Key Has Only URI

A reverse proxy caches `GET /v1/me/orders` by URI and serves it to any token. Is that a service AuthZ bug?

**Hint:** Origin AuthZ might be right while the cache layer breaks boundaries; shared cache policies and warm-cache tests are needed.

### Exercise 15 — Matching ETag

Alice lacks permission to edit Bob's order yet knows the current ETag. Does `If-Match` make her PATCH valid?

**Hint:** No. Concurrency preconditions never replace authorization.

### Exercise 16 — Bulk with Three IDs

ACME manager calls bulk-cancel with two ACME orders and one BETA order. Body reports two succeeded, one failed. What should tests do next?

**Hint:** Verify DB/outbox **per ID**, especially that BETA was untouched. Contract must clarify atomic vs. partial semantics.

### Exercise 17 — Does 202 Mean Done?

GET on a BETA export operation using an ACME token returns 200 even though export creation required a BETA manager. Is that right?

**Hint:** No; status/download endpoints are distinct resources requiring authorization too.

### Exercise 18 — Worker with Admin DB Credentials

Export worker holds broad DB privileges and omits `tenant_id` in queries. Is strong AuthZ at the ingress API sufficient?

**Hint:** No. Trusted operation context must propagate to the worker, queries must scope properly, and output files must be tested.

### Exercise 19 — Token with Wrong Audience

A bearer token is validly signed by the right issuer, yet `aud` targets a different API. Can it be accepted for convenience?

**Hint:** No if policy requires API-specific audience; a valid signature alone is insufficient.

### Exercise 20 — Spoofed User Header

A client sends `X-Authenticated-User: platform-admin` and the gateway forwards it untouched to the service. How to protect?

**Hint:** Strip/overwrite untrusted headers, authenticate gateway-to-service context, and never take user identity from client-supplied strings.

### Exercise 21 — Permission Revoked Mid-Processing

A user is revoked between permission check and commit. Is every commit automatically a bug?

**Hint:** Depends on the revocation/consistency contract. The system must declare a clear guarantee and tests must enforce it.

### Exercise 22 — 404 Response Leaking Info

Server returns 404 yet the body reads `"Order BETA belongs to Carol"`. Is it safe?

**Hint:** No when policy aims to hide existence; status 404 cannot excuse leaking owner/tenant in the body.

### Exercise 23 — Missing Positive Control

A suite tests 20 denied cases and all return 403; there are no valid-permission tests. Can we declare authz correct?

**Hint:** No. The server might block everything or misroute. Allow cases are needed per role/action/resource.

### Exercise 24 — Allowing Unknown Fields

OpenAPI response model sets `additionalProperties: true`. Does this permit returning internal fields?

**Hint:** No. Schema extensibility does not override field-level privacy/authorization. Test forbidden fields independently.

## 32. Common Mistakes and Remedies

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Testing only valid token returning 200 | Misses BOLA | Owner/tenant/action matrix |
| Testing only 401 without token | Misses AuthZ of valid tokens | Test missing scope, object/tenant denial |
| Conflating AuthN and AuthZ | Hard to isolate defects/boundaries | Verify each layer separately |
| Treating manager role as global admin | Cross-tenant access | Tenant-scoped role policies |
| Using body/header tenantId as trusted identity | Tenant breakout | Verify memberships, trusted context |
| Treating unguessable IDs as authz | Leaked IDs expose resources | Always enforce object permissions |
| Testing only different tenants | Misses reading Bob's order in ACME | Same-tenant cross-owner tests |
| Testing only GET by ID | Lists/exports/bulk/jobs still leak | Cover all interfaces in matrix |
| Nested URI checks only parent | Unrelated child returned | Validate parent–child relation |
| Paginating before authorization | Counts/cursors leak data | Authorized query scoping |
| Returning 403 after commit | Unauthorized write causes side effects | Authorize before mutation; verify DB/outbox |
| Inspecting only HTTP status | Misses data leaks/side effects | Assert body/headers/state/events |
| Treating ETag as permission check | Unauthorized edit with matching ETag | Separate AuthZ and concurrency |
| Allowing input to edit `role/tenantId` | Mass assignment | Field allowlists and policy checks |
| Shared cache keyed by URI on private data | Cross-user/tenant disclosure | no-store and proper cache scoping |
| Redis cache keys omitting tenant | Mixes objects sharing IDs | Scope keys + authorization |
| Letting 304 skip authz | Validators become bypasses | Authorize before conditional response |
| Stopping tests at 202 | Workers/exports/status leak access | Test jobs and final artifacts |
| Internal workers reading all tenants freely | Confused deputy | Trusted tenant binding and audits |
| Webhooks receiving all events on signup | Leaks other tenants' data | Subscription/event routing authz |
| Treating decoded tokens as authenticated | Accepts forged tokens | Verify signature/issuer/audience/expiry |
| Unit testing only a policy function | Handlers may bypass the function | HTTP/integration/E2E tests |
| Testing only cold cache misses | Misses leaks on HITs | Warm-cache cross-user tests |
| Missing positive controls | Deny suite passes on broken service | Test allow and deny together |
| Deriving expected results from production auth code | Bugs copied into test oracle | Independent policy fixtures |
| Using real customer data in tests | Privacy and legal risk | Test tenants and authorized synthetic data |
| Including tokens/sensitive payloads in bug reports | Further secret exposure | Sanitize evidence and restrict access |
| Updating role/tenant policies without updating tests | Silent regressions | Policy contract reviews in CI |

## 33. AuthN/AuthZ/Tenant Testing Quality Checklist

- [ ] Defined **trusted principals**, credential types, and identity boundaries.
- [ ] Tested missing tokens, invalid signatures, expired tokens, wrong issuers/audiences, and revoked credentials per policy.
- [ ] Unverified claims or client-supplied headers are never treated as trusted identity.
- [ ] Separated **AuthN, function-level AuthZ, object-level AuthZ, property-level AuthZ, and tenant isolation**.
- [ ] Every operation has an explicit **principal–action–resource–context** policy approved by business owners.
- [ ] Fixtures include at least two users **in the same tenant** and two tenants.
- [ ] Resources cover owners A/B and tenants A/B, including potentially colliding scoped IDs.
- [ ] Matrix includes both **positive and negative controls** for the same policy.
- [ ] Valid tokens missing scopes are blocked from restricted operations.
- [ ] Manager roles apply strictly within **authorized tenants**, never becoming global admins.
- [ ] User A cannot read/edit/delete user B's resources when owner-only policy applies.
- [ ] ACME callers cannot access BETA via spoofed paths, queries, headers, bodies, or subdomains.
- [ ] Multi-tenant memberships define context switching, cache keys, and policies clearly.
- [ ] Nested resources validate **parent, child, relationship, and tenant**.
- [ ] Collection lists/searches/filters/counts/sorts/cursors operate solely over **authorized datasets**.
- [ ] Exports/reports enforce tenant and permission checks, not just list endpoints.
- [ ] Bulk operations enforce **per-element** authorization, side-effect checks, and atomic/partial semantics.
- [ ] Request models block unauthorized edits to `role`, `tenantId`, owner, or server-managed fields.
- [ ] Responses serialize only permitted fields; no internal notes, tokens, or excess PII leaked.
- [ ] Denied requests write no DB records, emit no outbox/webhooks, reserve no stock, or invoke payment providers.
- [ ] 401/403/404 match contract; existence-hiding 404s leak no owner/tenant in body/headers.
- [ ] ETag/If-Match, idempotency keys, and request IDs **are never treated as access proof**.
- [ ] HTTP caches/CDNs/proxies never share private responses improperly; Redis/L1 keys scope accurately.
- [ ] Tests cover **cache HITs** across user/tenant changes, logouts, account switches, and 304 revalidation.
- [ ] 202 jobs, operation status, exports/downloads, and webhooks enforce end-to-end authorization.
- [ ] Service-to-service calls verify trusted actor/subject/tenant, rejecting spoofed headers.
- [ ] Database queries or RLS enforce reliable tenant scoping; connection pools leak no context.
- [ ] Revocation/role changes have **latency/consistency policies** tested under concurrency.
- [ ] New enums/states default fail-closed rather than fail-open in authorization.
- [ ] Fuzz/property/mutation tests cover tenant predicates, owner checks, and field allowlists.
- [ ] OpenAPI documents security schemes, response statuses, and policy prose; runtime tests verify them.
- [ ] Test fixtures use **synthetic data**, dedicated credentials, cleanup, and safe audits.
- [ ] CI runs appropriate policy unit, HTTP integration, and critical E2E scenarios.
- [ ] Metrics/audits support investigating denials without logging secrets.
- [ ] Bug reports include minimal evidence, expected/observed behavior, and clear impact.
- [ ] Permission change reviews evaluate **backward compatibility and trust boundaries**.

---

**Takeaway:** **Authentication** answers “who is calling,” whereas **authorization** must answer “is this caller permitted to perform this action on this specific resource, in which tenant, with which fields, and in what state.” A valid token and schema-valid JSON **do not prove an API is secure**. Design fixtures spanning multiple users and tenants; test **BFLA, BOLA/IDOR, property-level authorization, parent–child relationships, collections/pagination, bulk writes, caches, exports/jobs, webhooks, and service-to-service boundaries**. For every denied case, confirm **zero information leaks and zero unauthorized side effects**; for every permitted case, confirm functionality still works. Only when **policies, OpenAPI contracts, HTTP responses, database state, and downstream systems** uphold these invariants together does an integration design truly achieve security, reliability, and testability.
