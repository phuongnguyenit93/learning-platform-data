# Distinguishing Authentication, Authorization, and Access Control

In a web application, **logging in successfully does not mean being permitted to perform every operation**. A system may accurately identify the API caller, yet still leak data if it forgets to check whether that caller is authorized to view the requested resource. Conversely, a tightly written permission policy will not help if the application trusts a role sent directly by the browser.

This lesson belongs to the **Web Fundamentals** chapter of the **DEVSECOPS_SAST_DAST** module. We will distinguish three concepts—**authentication**, **authorization**, and **access control**—and then connect common mistakes to how they are detected and verified using **SAST** (Semgrep, CodeQL), **DAST** (OWASP ZAP), and context-aware API testing in CI/CD.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Explain the question each concept answers: *who the caller is*, *what they are allowed to do*, and *how the system enforces that decision*.
2. Distinguish **login session**, **identity credentials**, **role**, **permission**, **ownership**, and **tenant scope**.
3. Identify **Broken Access Control**, **IDOR/BOLA**, unauthorized function invocation, and incomplete object-attribute controls.
4. Write a permission matrix, implement server-side checks, and design tests with legitimate, unauthenticated, and under-privileged users.
5. Evaluate the limitations of Semgrep, CodeQL, and ZAP, and combine their findings with business-logic testing to triage alerts properly.

## 2. Three Concepts with Distinct Roles

### 2.1. Authentication (AuthN)

**Authentication** is the process of verifying credentials to establish or confirm **the identity of the subject interacting with the system**. The subject (*principal*) can be a human user, a service account, or a delegated application.

For example: a user logs in with a password and a multi-factor authentication code; a client sends a valid login session; an internal service presents a trusted certificate. The appropriate outcome is: "this request is bound to principal `user-42` in an authenticated state".

Authentication does **not** answer whether that principal is allowed to read order `ORD-501`, edit another account, or approve a refund. A real account, a valid session, and a verified identity can still issue **unauthorized** requests.

### 2.2. Authorization (AuthZ)

**Authorization** is the decision process determining **whether a specific subject may perform a specific action on a specific resource within a specific context**.

An authorization decision generally requires four components:

| Component | Example | Verification Question |
| --- | --- | --- |
| **Subject** | User A, support staff, service account | Is the subject authenticated, and are their permissions still valid? |
| **Action** | `read`, `create`, `update`, `delete`, `approve_refund` | Which action is being requested, even if the HTTP method stays the same? |
| **Resource** | Order `ORD-501`, payroll report, customer profile | Who owns the resource, which tenant does it belong to, and what state is it in? |
| **Context** | Time, tenant, order status, organizational policy | Are there any conditions restricting access at request time? |

A policy can be expressed conceptually as:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY

ALLOW when:
  subject is authenticated
  AND subject has permission to perform action
  AND resource is within the scope accessible to subject
  AND all applicable business conditions are satisfied
Otherwise: DENY
```

For example, a support agent has `orders.read` permission, but only for orders belonging to an assigned customer group. The "support" role is **one condition**, not the complete decision; you must still check the **object** and **scope**.

### 2.3. Access Control

**Access control** is the set of **policies, processes, and mechanisms** used to decide and enforce which subjects can access which resources or functions. Authorization is the **decision**, whereas access control encompasses **policy definition, enforcement, monitoring, and auditing of that decision**.

An access control system typically includes:

- **Policy Enforcement Point (PEP):** blocks or allows requests, such as middleware or a server-side data access layer.
- **Policy Decision Point (PDP):** evaluates roles, permissions, ownership, and conditions, returning `ALLOW`/`DENY`.
- **Attribute/policy sources:** permission lists, group memberships, tenants, resource states, and organizational policies.
- **Logging and verification:** auditing sensitive events, testing denials and grants, and tracking role changes.

These components may reside in the same application or be separated; the terminology helps pinpoint **where permissions must be enforced**. Merely hiding a "Delete" button in the UI does not create a trustworthy PEP, because a user can still send an HTTP request directly to the API.

### 2.4. Direct Comparison

| Criterion | Authentication (AuthN) | Authorization (AuthZ) | Access Control |
| --- | --- | --- | --- |
| Question | **Who is calling?** | **Are they allowed to do this on this resource?** | **How is the policy applied and enforced?** |
| Typical input | Password/MFA, session, verified token | Identity, permissions, action, resource, context | Policies, enforcement points, rules, audit |
| Output | Authenticated identity or rejection | `ALLOW`/`DENY` | Allow/block access per decision, log events as needed |
| Example flaw | Accepting an invalid-signature token | Letting customer B read A's order | Checking permission in UI while API skips it |
| Test evidence | Missing/invalid/expired tokens are rejected | Under-privileged roles/objects are denied | All access paths enforce a consistent policy |

## 3. Proper Handling Flow for a Web Request

Consider a `GET /api/orders/501` request sent with session credentials. A typical flow:

```mermaid
flowchart TD
    C[Browser / API client] --> R[Request reaches server]
    R --> I{Credentials valid?}
    I -->|No| U[401 Unauthorized]
    I -->|Yes| S[Verified principal identity]
    S --> P[Read action, resource, and policy]
    P --> A{Subject authorized for this object?}
    A -->|No| D[403 Forbidden or intentional 404]
    A -->|Yes| X[Execute action on server]
    X --> L[Return result and log auditable events]
```

This flow is a mental model, not a mandate that every application separate each step into distinct middleware. In many systems, object-level authorization is enforced directly inside the data query to **fetch only resources the subject is permitted to access**.

If a token verifies cleanly, the application knows which subject sent the request. However, `orderId=501` is **client input**, not proof that order 501 belongs to that caller. Access decisions must rely on **trusted server-side relationships**, such as the order record having `customer_id = subject.id` and `tenant_id = subject.tenant_id`.

### How Do HTTP 401, 403, and 404 Differ?

| Code | Common Situation | Practical Notes |
| --- | --- | --- |
| `401 Unauthorized` | No valid credentials or unacceptable session/token | The HTTP status name is misleading; in practice it indicates **authentication required**. With Bearer schemes, the response may include `WWW-Authenticate` per spec |
| `403 Forbidden` | Identity is known, but permission for the operation is denied | Do not turn this into `200` with "partially masked" sensitive data if policy forbids access |
| `404 Not Found` | Resource does not exist; sometimes returned intentionally to avoid disclosing unauthorized resource existence | Authorization tests must verify the resource actually exists using an authorized account, avoiding false conclusions from a wrong ID |

A `200` response on an endpoint **only proves that specific request was served**; it does not prove authorization checks are correct for all roles and objects.

## 4. Identity, Login Sessions, and Tokens: Do Not Confuse Credentials with Permissions

### 4.1. Session Cookies

Web applications often authenticate users and create a **server-side session**, then send a cookie holding the session identifier. On each request, the server looks up the session, checks validity, and binds it to a principal. Cookie flags like `Secure`, `HttpOnly`, and `SameSite` reduce certain risks; you still need **CSRF** protection tailored to the application and workflow, plus expiration, revocation, and *session fixation* controls.

A session cookie **does not** prove the subject has permission to access every order. Rotating, revoking, or expiring sessions also does not replace resource-level authorization checks on each request.

### 4.2. Bearer Access Tokens and JWTs

For APIs, clients may use **access tokens**; when using JWTs, the server must verify the signature and applicable claims such as **issuer (`iss`)**, **audience (`aud`)**, **expiration (`exp`)**, active status, allowed algorithms, and key lifecycle. The system must know which API a token was issued for; never trust JWT claims merely because they decode cleanly.

Claims like `sub`, `scope`, `roles`, and `tenant_id` can inform authorization decisions **after the token has been verified**. However:

- **A valid token does not grant every permission**: `scope=orders.read` may indicate the permitted operation type without deciding **which orders** can be read.
- **Claims can be stale**: if someone's permissions were just revoked, the system needs a token-lifetime policy, live permission checks, or revocation controls suited to sensitivity.
- **ID tokens and access tokens serve different purposes** in OpenID Connect/OAuth flows: do not by default use a client-facing ID token to call arbitrary APIs.
- **Client-supplied attributes are not an authority source**: `role=admin` or `tenantId=7` in body/query/headers cannot replace attributes established and verified by the server.

OAuth 2.0 is an **authorization** framework for delegating access to applications via defined flows; OpenID Connect adds an **identity authentication** layer. Having OAuth/OIDC does not automatically ensure object-level authorization inside your API.

### 4.3. Why CORS, Hidden Buttons, and HTTPS Are Not Enough

**HTTPS** protects data in transit between appropriate endpoints; **CORS** controls how browsers permit one origin to read cross-origin responses; **hiding buttons in the frontend** shapes UI experience. None of these three **replaces server-side authorization checks**. APIs must still handle direct requests from scripts, curl, mobile devices, or other clients properly.

Similarly, MFA increases confidence in identity, but **does not fix reading/editing another user's resources**. A strongly authenticated user can still lack permission for the requested action.

## 5. Common Authorization Models

Choosing a model depends on the structure of subjects, resources, and business policies. Real-world systems often combine multiple models.

| Model | Principle | Best Suited For | Limitations to Recognize |
| --- | --- | --- | --- |
| **RBAC — Role-Based Access Control** | Permissions attach to **roles**; subjects are assigned roles | `viewer`, `editor`, `support`, `admin`; distinct functionality per role | A role alone cannot express per-record or per-tenant ownership |
| **ABAC — Attribute-Based Access Control** | Decisions based on **subject, resource, action, and environment attributes** | Data scoped by region, department, status, time, or sensitivity | Complex policies require trusted attribute sources and thorough testing |
| **ReBAC — Relationship-Based Access Control** | Permissions derive from **relationships** such as owner, group member, or share recipient | Shared documents, project teams, org hierarchies, resource sharing | Must govern relationship changes, inheritance, and effective permissions |
| **ACL — Access Control List** | List of subjects/groups permitted actions on a resource | Sharing a document with A and B with different permissions | List synchronization grows harder as resources and subjects scale |

### 5.1. RBAC: Right Function, Wrong Data

Suppose roles are `customer`, `support`, and `admin`:

| Role | View Own Orders | View Other Customers' Orders | Refund | Manage Users |
| --- | --- | --- | --- | --- |
| `customer` | Yes | No | No | No |
| `support` | Per support account policy | Only within assigned scope | May require separate approval | No |
| `admin` | Per admin policy | Within managed organization scope | Per financial permission policy | Within admin scope |

Having `support` access to the order-viewing function **is not enough** to justify viewing every order. Additional checks on `assigned_team`, `tenant_id`, status, or task assignment are required. Broad roles paired with loose object controls are a frequent source of unauthorized access flaws.

### 5.2. ABAC and ReBAC: Decisions at the Resource Level

Example policy: "A member may read a document if they belong to the project's group, the project is in the current tenant, and the document is not locked for that group." This decision requires evaluating **group membership**, **project attributes**, and **document state**, not merely `role=member`.

```text
subject.id = U42
action = "documents.read"
resource = { id: D19, project_id: P7, tenant_id: T3, visibility: "team" }
context = { current_tenant: T3 }

ALLOW when:
  authenticated(U42)
  AND member_of(U42, P7)
  AND project_tenant(P7) == T3
  AND permitted_by_visibility(U42, D19)
```

**Core principle:** role structures simplify permission administration, but policies must capture the exact access conditions for the **requested action and object**. Default to denial (*deny by default*) when no explicit allow rule matches, and grant only necessary permissions (*least privilege*).

## 6. Common Vulnerabilities: Valid Authentication, Broken Access Control

### 6.1. IDOR and BOLA — Unauthorized Direct Object Access

**IDOR (Insecure Direct Object Reference)** is a well-known label for using a client-supplied resource identifier without corresponding permission checks; in API contexts, **BOLA (Broken Object Level Authorization)** emphasizes **object-level** authorization flaws. They are closely related, though not every API taking an ID is vulnerable.

For example, customer A logs in and sends:

```http
GET /api/orders/501 HTTP/1.1
Authorization: Bearer <A-token>
```

If order `501` belongs to customer B and the API still returns data, that is a clear sign of **unauthorized object access**. Changing sequential IDs is merely **how an access path is discovered**, not the root cause. Switching IDs to random UUIDs makes guessing harder, but **does not replace authorization checks**.

A similar flaw occurs in multi-tenant applications: an employee in organization X swaps `tenant_id` or `projectId` in a request to view organization Y's data. Checking only `user.role === 'admin'` while omitting tenant scope can cause **cross-tenant data leakage**.

### 6.2. BFLA — Unauthorized Function Execution

**Broken Function Level Authorization (BFLA)** happens when a subject accesses functionality reserved for a higher role or privilege. For example:

```text
POST /api/admin/users/42/disable
```

The application checks only that the caller is logged in, omitting `users.disable`, allowing regular customers to invoke an admin endpoint. This is a **function-level permission** check, even when no one else's resource ID is swapped.

### 6.3. Object Property Permissions and Mass Assignment

A profile-update API may intend to accept `displayName`, yet bind `req.body` wholesale to the record and inadvertently accept `role`, `isVerified`, `tenantId`, or `creditLimit` from the client. This illustrates missing controls over **which properties may be read or written**. Distinguish `profile.update` permission from permission to alter sensitive profile attributes.

```js
// Bad example: client controls every property in the payload.
await users.update(req.params.userId, req.body);

// Safer idea: map only permitted fields after authorization checks.
const allowedChanges = { displayName: req.body.displayName };
await users.update(authorizedUserId, allowedChanges);
```

The second snippet illustrates only an **attribute allowlist**; `authorizedUserId` must come from a sound server-side authorization decision. If you have not verified the user is allowed to edit that profile, filtering fields alone is not enough.

### 6.4. Flaws via Alternate Paths or Resource States

An application may enforce permissions on a read endpoint yet skip them on file downloads, CSV exports, image fetches, batch updates, background jobs, or webhook handlers. It may also check permissions when enqueuing a delayed task without re-verifying before execution if permissions changed in the meantime.

For example: only the order creator may cancel an order **before shipment**, yet the `cancel` API checks ownership without checking whether the order has shipped. That is missing an authorization/business condition on **resource state**, even when login and role are valid.

## 7. Code Example: Distinguishing Sound AuthN from Broken AuthZ

Suppose a Node.js/Express application uses PostgreSQL and a properly implemented `requireAuthenticated` middleware: it verifies the session or token, checks expiration, and sets `req.auth = { userId, tenantId }` from a **verified** source rather than reading arbitrarily from the request body. These snippets focus on **authorization when reading an order**, not on writing production auth middleware from scratch.

### 7.1. Code with BOLA Risk

```js
app.get('/api/orders/:orderId', requireAuthenticated, async (req, res) => {
  const result = await db.query(
    'SELECT id, customer_id, tenant_id, total FROM orders WHERE id = $1',
    [req.params.orderId]
  );
  if (result.rows.length === 0) return res.sendStatus(404);
  return res.json(result.rows[0]);
});
```

The request passes **AuthN**: `requireAuthenticated` identifies the caller. Yet the query filters solely by the **client-supplied ID**, so if the resource exists, the app returns it without checking **ownership or tenant**. This is an access control weakness that becomes an exploitable vulnerability once deployed if users can request orders that are not theirs.

Adding `WHERE id = $1` with a parameterized query properly fixes **SQL string concatenation**, but **does not fix missing authorization**. SQL injection and BOLA are two distinct weakness classes.

### 7.2. Code Checking Identity and Data Scope

Assume this endpoint is intended **exclusively for customers viewing their own orders**; support staff use a separate path with its own policies and tests:

```js
app.get('/api/orders/:orderId', requireAuthenticated, async (req, res) => {
  const orderId = Number(req.params.orderId);
  if (!Number.isSafeInteger(orderId) || orderId <= 0) {
    return res.sendStatus(400);
  }

  const { userId, tenantId } = req.auth; // Set by authentication middleware.
  const result = await db.query(
    `SELECT id, customer_id, tenant_id, total
       FROM orders
      WHERE id = $1 AND customer_id = $2 AND tenant_id = $3`,
    [orderId, userId, tenantId]
  );

  if (result.rows.length === 0) return res.sendStatus(404);
  return res.json(result.rows[0]);
});
```

In this version, authorization is bound directly into the **data retrieval query**: an order is fetched only when ID, owner, and tenant match the verified identity. If customer A supplies customer B's ID, the query returns no rows and the API returns `404` per a policy that avoids disclosing resource existence.

**Limitations and deployment requirements:** the code above assumes safe positive integer IDs and an illustrative schema; if the system uses UUIDs, input validation must adjust. If `tenantId` can be switched by a multi-tenant user, middleware and tenant-selection logic must **verify membership**, not blindly trust a query/header value. For concurrent write operations, enforce authorization checks and updates within a consistent operation/transaction; avoid checking permissions at the start only for state or rights to change before writing.

### 7.3. Authorization Is Part of System-Wide Access Control

Fixing only the `GET` route does not ensure these sibling paths are safe:

```text
GET    /api/orders/{id}          # read order
PATCH  /api/orders/{id}          # edit order
POST   /api/orders/{id}/cancel   # cancel order
GET    /api/orders/{id}/invoice  # invoice, may contain sensitive data
GET    /api/orders/export        # export multiple orders
POST   /api/orders/bulk          # batch operations
```

Each path requires policy enforcement for its **specific action and resource**. Export endpoints must constrain queries to the caller's permissions; batch endpoints must check permissions **on every individual item**, not just on the list endpoint in general; update endpoints must restrict editable properties and verify business state.

## 8. Building a Permission Matrix to Design Tests

A permission matrix describes **who may do what on which resource and under what conditions**. Consider a multi-tenant B2C order system with test accounts:

- `ANON`: unauthenticated.
- `A`: customer in tenant `T1`, owns order `O-A`.
- `B`: another customer in `T1`, owns order `O-B`.
- `C`: customer in tenant `T2`, owns order `O-C`.
- `SUPPORT-T1`: support agent in `T1`, authorized to view assigned orders.

| Subject | `GET O-A` | `GET O-B` | `GET O-C` | `PATCH O-A` | `POST /admin/users` |
| --- | --- | --- | --- | --- | --- |
| `ANON` | Denied due to missing auth | Denied | Denied | Denied | Denied |
| `A` | **Allow** | Denied | Denied | Per self-edit order policy | Denied |
| `B` | Denied | **Allow** | Denied | Denied | Denied |
| `C` | Denied | Denied | **Allow** | Denied | Denied |
| `SUPPORT-T1` | Only if assigned | Only if assigned | Denied | Per task permissions/conditions | Denied |

Entries marked "per policy" must be turned into **explicit rules** before writing assertions; never silently treat them as allowed. For `A` and `B`, even within the same tenant, users do not automatically have permission to read each other's orders. With `C`, test **tenant isolation** alongside ownership checks.

### 8.1. Combining Positive and Negative Testing

**Positive testing** confirms authorized subjects retain access: A reads `O-A` successfully. **Negative testing** confirms unauthorized callers are denied: B reads `O-A` and fails; C reads `O-A` and fails; ANON reads `O-A` and fails.

Checking only that "B receives `404`" is insufficient: the test might be using a non-existent ID. You must simultaneously prove **A can read that exact resource**. For mutating APIs, also verify **the original data remains unchanged** after a rejected request; checking HTTP status alone can miss "executed before returning error" bugs.

## 9. Hands-On: Multi-Identity API Testing

Example using Playwright's API client to run core cases against **staging with synthetic data**. All URLs, tokens, and resource IDs are injected via environment variables or CI secret management; never hardcode them in repositories or logs.

```js
// tests/security/order-authorization.spec.js
import { test, expect } from '@playwright/test';

const env = (name) => {
  const value = process.env[name];
  if (!value) throw new Error(`Missing environment variable ${name}`);
  return value;
};

test('only owner can view order', async ({ request }) => {
  const baseURL = env('STAGING_BASE_URL');
  const orderA = encodeURIComponent(env('TEST_ORDER_A'));
  const url = `${baseURL}/api/orders/${orderA}`;
  const headersA = { Authorization: `Bearer ${env('TEST_TOKEN_A')}` };
  const headersB = { Authorization: `Bearer ${env('TEST_TOKEN_B')}` };
  const headersC = { Authorization: `Bearer ${env('TEST_TOKEN_C')}` };

  // Positive: resource exists and A is authorized to view it.
  const own = await request.get(url, { headers: headersA });
  expect(own.status()).toBe(200);
  expect(String((await own.json()).id)).toBe(env('TEST_ORDER_A'));

  // Negative: same tenant different owner; different tenant.
  for (const headers of [headersB, headersC]) {
    const forbidden = await request.get(url, { headers });
    expect([403, 404]).toContain(forbidden.status());
  }

  // Unauthenticated: must not read data.
  const anonymous = await request.get(url);
  expect(anonymous.status()).toBe(401);
});
```

This is an illustrative test following an assumed API contract: `401` for missing auth and `403`/`404` for unauthorized access. If the API uses session cookies, setting up authenticated contexts differs from Bearer tokens and requires appropriate CSRF cases. If `TEST_ORDER_A` is not static or accounts expire, tests must refresh fixtures via a controlled setup step to avoid flaky results.

### 9.1. Additional Cases Not to Miss

| Test ID | Condition / Action | Result to Prove |
| --- | --- | --- |
| `AUTHN-01` | Send no cookie/token to an authenticated endpoint | No protected data returned; authentication-required response per design |
| `AUTHN-02` | Use invalid, expired, or wrong-audience token | Rejected as an invalid identity |
| `AUTHZ-01` | A reads valid object owned by A | Allowed, data matches object |
| `AUTHZ-02` | B reads A's object, same tenant | Denied; none of A's data returned |
| `AUTHZ-03` | C reads object belonging to another tenant | Denied; no cross-tenant data leaked |
| `AUTHZ-04` | Regular customer invokes staff/admin function | Denied; state unchanged |
| `AUTHZ-05` | Inject `role`, `isAdmin`, `tenantId` in profile update payload | Sensitive properties ignored/rejected per contract; never written illicitly |
| `AUTHZ-06` | Call API on a record in a state disallowing cancel/edit | Action violating business rules is not executed |
| `AUTHZ-07` | Revoke permissions then reuse session/token per revocation policy | Revocation takes effect within committed SLA |
| `ACCESS-01` | Access same data via export, download, bulk, or alternate API version | Same access control principles enforced |

## 10. What Can SAST and DAST Detect?

Access control clearly highlights the limits of automated scanning alone. SAST can point out risky code branches; DAST observes running responses; yet confirming **who owns a record and who may read it** usually requires a **permission matrix and concrete test data**.

### 10.1. SAST: Semgrep, CodeQL — Locating Enforcement Points in Source Code

Semgrep is useful for spotting patterns missing guards where code follows clear conventions; CodeQL supports data-flow analysis from HTTP inputs to queries, response writes, or sensitive operations. Where applications use centralized helpers like `authorize`, `requirePermission`, or `scopeToTenant`, custom rules can catch cases bypassing standard checks.

Example spot needing manual review during scanning:

```js
// Code path to inspect: query binds only the client-supplied ID.
const order = await orders.findById(req.params.orderId);
return res.json(order);

// Verify: does findById enforce policy and tenant scope?
```

You cannot conclude accurately from the name `findById` alone or merely because a route lacks `requirePermission`: checks may live inside `orders.findById`, upstream middleware, or database row-level security; conversely, seeing an `isAuthenticated` middleware **is not enough** to treat resource permissions as safe.

When triaging alerts, trace **ID/attribute source**, **query or action sink**, **identity authentication mechanism**, **action-level authorization rules**, **object/tenant scoping**, and **whether the code path ships in deployment**. Semgrep and CodeQL pinpoint spots to investigate, and cannot independently grasp every product business rule.

### 10.2. DAST: OWASP ZAP — Verifying Application Responses

ZAP can observe HTTP flows and probe entry points while the app runs. For access control, configure **scope**, **authentication**, **user sessions**, and **approved endpoints** accurately. Scanning solely as an admin account provides scant evidence on whether customer B can read A's order.

For flows needing multiple accounts or states, pair ZAP with scripted tests like Playwright, API tests, or ZAP's configured multi-session/role access testing features. Distinguish:

- **Passive scan:** analyzes observed traffic, catching configuration hints; does not by itself prove object-level authorization.
- **Active scan:** sends active test requests within approved scope; can alter data or state, so use staging and controlled fixtures.
- **Business authorization testing:** create accounts with known permission relationships, perform identical actions on the same objects, and compare responses plus post-action state.

A "no alerts" report from ZAP **does not** prove every action and role is safe. Endpoints may remain undiscovered, the scanner may have lost its session, fixtures may be missing, or threats may only surface across multi-step workflows.

### 10.3. Combined Coverage Matrix by Issue Type

| Issue Type | Semgrep / CodeQL (SAST) | ZAP (DAST) | Permission-Matrix API Testing |
| --- | --- | --- | --- |
| Broken token or session checks | Locates verification config/functions and flawed handling flows | Probes behavior with unauthenticated or invalid tokens | **Needs** explicit token, session, and expectation scenarios |
| Missing permissions on admin routes | Finds routes omitting policy calls per app convention | Can probe admin paths if endpoints and sessions are configured | **Ideal:** low-privilege account invokes admin functions |
| IDOR/BOLA reading others' orders | Helps trace ID flows, queries, and controls | Default scans struggle to know ownership semantics | **Requires context:** two principals and one known target object |
| Cross-tenant data leakage | Inspects tenant source, queries, and scoping | Can observe behavior with multiple sessions and datasets | **Ideal:** parallel tests with users from distinct tenants |
| Unauthorized `role` field writes | Finds mass assignment and allowlists | Can probe profile-update requests | Verifies actual attributes before/after request |
| Order-state permission flaws | Visible only if rules appear in code/queries | Hard to infer allowed state transitions | **Ideal:** fixtures per state and action |

## 11. Verifying Alerts and Avoiding False Positives and False Negatives

A "Missing Authorization" finding can be a **true positive**, a **false positive**, or **insufficient data**. Never label based on one line of code without inspecting the full execution path.

### 11.1. Finding Verification Workflow

1. **Confirm scope:** do the route, HTTP method, version, user group, and running environment match the alert?
2. **Locate authentication:** where does middleware/token/session establish the principal, and does it truly verify instead of trusting client input?
3. **Locate the permission decision:** which function permissions, ownership, tenant, attributes, and state conditions govern allow/deny?
4. **Locate enforcement:** do permission checks execute **before** fetching or modifying sensitive data; are there bypass paths?
5. **Create a control scenario:** use a real object and at least two identities; test allow and deny in an authorized environment.
6. **Observe side effects:** compare responses, before/after data, audit logs, and background state. Returning `403` alone does not prove data was unchanged if mutation occurred before responding.
7. **Record conclusion:** `confirmed`, `suspected / needs review`, `false positive`, `not tested`, or `risk accepted` per evidence and organizational process.

### 11.2. Common Faulty Conclusions

| Observation | What Cannot Be Inferred From It Alone | How to Verify |
| --- | --- | --- |
| Route has `requireAuthenticated` | Every logged-in user is authorized for the object | Check ownership, role, tenant, and state conditions |
| UI hides the "Delete" button | Delete API cannot be called directly | Send request from an under-privileged account on staging |
| ID is an unpredictable UUID | Unauthorized access is impossible once ID is known | Use a valid ID belonging to another account in authz tests |
| Scanner reports no BOLA | No authorization flaws exist | Check endpoint coverage, session validity, and two-account matrix |
| HTTP `404` on random IDs | Endpoint enforces object authorization | Create a valid ID for A; test with A and B |
| JWT token has `admin` role | All resources across all tenants are permitted | Check scope, effective permissions, tenant, and target object |
| SAST sees missing `authorize()` on a route | A vulnerability definitely exists | Check whether policy runs at another layer, reachability, and impact |

A **false positive** occurs when an alert flags an issue yet evidence shows it does not apply in the scanned context, such as a route protected by a trusted policy layer that SAST rules missed. A **false negative** is a real flaw missed due to rule limits, missing context, or gaps in coverage. A **hard-to-exploit** bug can still be a valid vulnerability; never mark it false positive simply because "ordinary users don't know the ID".

## 12. Integrating Checks into CI/CD

Effective checks derive from an **agreed permission policy**, then remain in the pipeline and re-run whenever code, roles, or data schemas change.

```text
Feature design / threat model update
    └─ Matrix: subject x action x resource x condition
Pull request
    ├─ Semgrep: route patterns, data access, and policy checks
    ├─ CodeQL: data flows and sensitive operations
    └─ Unit/integration tests for allow/deny policies
Build -> staging deployment
    ├─ Multi-identity API tests: ANON, A, B, C, support, admin
    ├─ ZAP with configured scope and authenticated sessions
    └─ State checks: no unauthorized updates occur
Pre-release
    └─ Reconcile findings against permission matrix; fix, verify, or triage
Post-fix
    └─ Run regressions, confirmation scans, and audit sibling API paths
```

Implementation principles:

- **Build reliable fixtures:** synthetic data with explicit owners and tenants; both authorized and unauthorized tests target the exact same valid resource ID.
- **Control secrets:** store test tokens in CI secret stores, never commit them or print them in logs; use least-privilege accounts and suitable lifetimes.
- **Verify execution, not just responses:** for edit/delete actions, query state afterward to confirm rejected requests made no changes.
- **Maintain traceability:** link security requirement and threat ID through test ID, finding, assignee, and verification run.
- **Define quality gates:** prioritize blocking when critical access-control tests fail or verified severe flaws appear; route ambiguous alerts to an owned triage workflow.
- **Do not miss alternate paths:** when adding exports, bulk updates, new APIs, or background jobs, update the permission matrix and corresponding tests.

### 12.1. Sample Test Case Specification

```text
Test ID: AUTHZ-02
Threat: user B reads A's order (BOLA)
API / version: GET /api/orders/{id} / specific staging build
Preconditions: A and B authenticated, O-A exists and belongs to A
Positive control: A calls GET O-A -> 200 and exact O-A data
Negative attempt: B calls GET O-A -> 403 or 404 per contract
Side effect check: no abnormal data/audit changes
Evidence: token-redacted response, test data, timestamp, commit
Result: PASS / FAIL / NEEDS REVIEW / NOT TESTED
Owner / retest: assignee, post-fix regression test
```

Never mark `PASS` when the test environment lacks account B or order A does not exist. When proving data is missing, the proper status is `NOT TESTED` or `NEEDS REVIEW`.

## 13. Practice Scenario: Profile Updates and Refund Approvals

A system exposes these endpoints:

```text
GET   /api/profile/{userId}
PATCH /api/profile/{userId}
POST  /api/orders/{orderId}/refund
```

Subjects include customers, customer support staff, and finance admins. Assumed business rules: customers view/edit **only their own profile** and only `displayName` and `phone`; support staff view only assigned profiles; only finance admins approve refunds within valid transaction limits and scope.

**Exercise:** for each scenario below, classify the broken layer and state the expected test result.

1. Customer B logs in cleanly, replaces `userId` with customer A's ID, and reads A's profile.
2. Customer A sends `PATCH` to their own profile with `{ "displayName": "A", "role": "finance_admin" }`, and the server saves `role` too.
3. The app lets any logged-in user call the `refund` endpoint, while the frontend shows the button only to finance staff.
4. The API rejects an expired token even though the user still exists in the database.
5. A staff member authorized to approve refunds for tenant T1 submits an `orderId` from tenant T2 and the operation succeeds.

### Reference Solutions

| Scenario | Assessment | Test Expectation |
| --- | --- | --- |
| **1** | AuthN **correct**; object-level AuthZ **broken** (IDOR/BOLA) | B is denied reading A; A can still read A's profile |
| **2** | Object-attribute control **broken**, risking privilege escalation | Only permitted fields change; `role` is never modified illicitly |
| **3** | Server-side function access control **missing**; hiding UI button is insufficient | Regular accounts are denied and no refund event occurs |
| **4** | Token **authentication behaves correctly** on expired token | Expired token requests are not accepted as valid sessions; client follows re-issue/login flow per design |
| **5** | **Tenant-scope** authorization broken despite valid finance role | Cannot act on tenant T2 orders; no unauthorized changes recorded |

Remember that **AuthN flaws and AuthZ flaws can exist independently**. In scenarios 1, 2, 3, and 5, callers may all be properly authenticated; vulnerabilities arise in permission decisions or enforcement. In scenario 4, the system must not accept expired authentication credentials as valid.

## 14. Checklist for Developers and Testers

- [ ] Have **subject** (including service accounts), **action**, **resource**, and **context** been defined for the endpoint?
- [ ] Are credentials verified server-side; are tokens/sessions checked for validity and usage scope?
- [ ] Are permission policies clearly articulated via roles, action permissions, ownership, relationships, and tenants?
- [ ] Are permission decisions enforced server-side across **all access paths**, including export, bulk, download, and background jobs?
- [ ] When a record is accessed via a client-passed ID, does the server verify ownership, tenant, and business conditions?
- [ ] Are sensitive properties like `role`, `isAdmin`, `tenantId`, `status`, and `amount` protected from mass assignment?
- [ ] Are under-privileged requests rejected **before producing side effects**?
- [ ] Are there **positive and negative** tests with at least two users, both same-tenant and cross-tenant where relevant?
- [ ] Are SAST/DAST alerts verified against execution paths, context, and authorized empirical data?
- [ ] When roles, tokens, policies, or APIs change, are the permission matrix, regression tests, and CI/CD checks updated?

**Takeaway:** **authentication** proves who the caller is; **authorization** decides what they may do to which resource; **access control** ensures the policy is enforced consistently. For DevSecOps, Semgrep and CodeQL help surface suspicious spots in source code, ZAP helps observe the running app, and **testing permissions across multiple identities and real objects** verifies the access boundaries required by the business.
