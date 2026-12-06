# Principle of Least Privilege and Denying When Authorization Information Is Missing

> **Chapter:** Authorization, Data Isolation, and Privacy  
> **Module:** `INTEGRATION_API_FUNDAMENTALS`

## Learning Objectives

A training management system sends `GET /v1/certificates/cert_123` with a still-valid access token. The token carries `certificates.read`, yet this certificate belongs to a different organization. **Holding a valid token does not mean permission to view that certificate.** In another scenario, the gateway fails to retrieve the caller's tenant info because the authorization system is down. If the API defaults to reading all tenants when tenant info is missing, an infrastructure outage turns into a data-leakage vulnerability.

Two principles must be applied together:

- **Least privilege:** every subject, application, and component receives only the permissions it needs, bounded by the required objects, actions, and duration.
- **Deny by default / fail closed:** permit an operation only when sufficient evidence and valid policy exist to yield a **Permit** decision; when essential information is missing, permissions are lacking, or a decision cannot be verified, **grant no access**.

In the `INTEGRATION_API_FUNDAMENTALS` module, APIs are designed as **inter-system communication contracts**, spanning request–response, data representation, and HTTP through errors, versioning, compatibility, security, reliability, and performance. Consequently, the authorization contract must state **who may do what on which resources, under what conditions, where authorization data comes from, how the system behaves when data is missing, and what response the client receives**.

After this lesson, you will be able to:

1. Explain the differences between **authentication**, **authorization**, **least privilege**, **deny by default**, and **fail closed**.
2. Identify the minimum attributes for an authorization decision: **subject, action, resource, and context**, along with trusted data sources.
3. Distinguish API/scope-level permissions from permissions on individual **objects, tenants, fields, and business states**.
4. Evaluate how to combine **RBAC, ABAC, ReBAC**, and resource-state conditions without defaulting to broad access.
5. Design authorization checks across gateways, resource servers, policy services, and data stores.
6. Choose appropriate `401`, `403`, `404`, and infrastructure error semantics without turning verification failures into Permit.
7. Prevent data leaks across collections, filters, pagination, batches, caches, exports, async jobs, and webhooks.
8. Write tests, logs/audits, and compatibility policies for a multi-tenant API.

## 1. Least Privilege Is an API Contract Invariant

Least privilege requires granting **the exact minimum capability needed**, instead of handing out full permissions and hoping clients call only appropriate endpoints.

Example roles in a learning platform:

| Subject | Actual Need | Appropriate Permission Under Illustrative Contract | What Must Not Be Granted by Default |
| --- | --- | --- | --- |
| **Learner** | View their own certificates | `certificates.read_self` within granted tenant and scope | Reading every learner's certificates. |
| **Instructor** | View learner results in assigned courses | `certificates.read_course` plus valid teaching assignment | Viewing all courses or modifying certificates. |
| **Certificate issuer service** | Issue certificates for approved completions | `certificates.issue` with explicit source/tenant and conditions | Issuing certificates for arbitrary IDs, or managing users. |
| **Support team** | Investigate a specific incident | Restricted view by ticket, tenant, time, and audit trail | Raw access to all production profiles/tokens. |
| **Sync worker** | Read changes needing synchronization | Read access scoped to registered integration and tenant | Admin permissions or out-of-scope exports. |

Scope/role names in the table are **examples**. An API may use different names, yet **effective permission scope** must be enforced by action and object, not just character strings.

### 1.1. Authorization Is Not a Single Global Boolean Flag

A check like:

```js
if (user.isAdmin) {
  // Allow every operation.
}
```

is hard to govern and creates “super-privileges.” Instead, ask specifically:

> May **Subject S** perform **Action A** on **Resource R** at **time and context C**, under **policy version P**?

The same instructor may view certificates for the class they teach, yet not for another class; they may read results yet not revoke issued certificates.

### 1.2. Least Privilege Also Considers Time and Conditions

A support account can receive temporary access for the duration of a ticket rather than permanent access. A certificate issuance workflow might only run when the learner has **completed**, the course is active, and the organization has not revoked issuance rights. Least privilege should not be reduced to “fewer scopes”; it also encompasses **object scope, duration, business conditions, and returned data scope**.

## 2. Distinguishing Authentication from Authorization and Layer-by-Layer Checks

Consider a request:

```http
GET /v1/certificates/cert_123 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

To return data, independent questions apply:

1. **Is the token valid for this API?** Check issuer/audience, signature or introspection, expiration, and status per token profile.
2. **Who or which application does the token represent?** Are subject and client identities reliably established?
3. **Is the token/client permitted to invoke this operation type?** For example, `certificates.read`.
4. **Which tenant and owner does `cert_123` belong to?**
5. **Does the subject have the relationship or permission to read that specific object?**
6. **Which fields in the response may be returned?** Must sensitive fields be hidden?
7. **Is the policy still in effect at execution time?** Has the account been locked, permission revoked, or resource state changed?

If the first question passes yet the fifth fails, the system must still **deny**. That is the root cause of **Broken Object Level Authorization (BOLA)** when APIs validate a token and then query resources directly by client-supplied ID.

### 2.1. Scope Is a Prerequisite, Not Permission Over Every Record

`certificates.read` may permit using the read endpoint, yet does not mean the caller may read **every** certificate. Resource-level authorization requires authoritative data: tenant, ownership, enrollment, course assignment, organizational relationships, and resource state.

### 2.2. Do Not Trust Caller-Declared Roles or Tenants

Headers such as:

```http
GET /v1/certificates/cert_123 HTTP/1.1
X-Tenant-Id: tenant_B
X-User-Role: ADMIN
Authorization: Bearer ACCESS_TOKEN_REDACTED
```

do not prove the caller belongs to `tenant_B` or holds role ADMIN. If an API allows choosing a tenant via header, it must **verify the caller is allowed to choose that tenant** and constrain scope accordingly. External headers must never serve as an authority source just because their names resemble internal gateway headers.

## 3. “Missing Information” Must Be Defined Precisely

Not every absent piece of data is an error. An optional filter parameter can safely be omitted; **information essential to prove permission** cannot.

| Missing Information | Example | Safe Action |
| --- | --- | --- |
| Required **access token** | Caller omits `Authorization`. | Do not grant access; typically `401` with proper challenge. |
| **Trusted identity** | Token lacks required subject/client identity per profile. | Do not grant access; reject non-conforming token. |
| **Tenant scope** | API requires a tenant, yet identity context identifies no valid tenant. | Never query all tenants; deny or return dependency error depending on cause. |
| **Object relationship** | Cannot retrieve trusted enrollment/ownership. | Do not Permit if policy requires that relationship. |
| **Required role/scope** | Caller lacks `certificates.issue`. | Do not Permit; typically `403` when authenticated. |
| **State attribute** | Policy allows cancellation only when `PENDING`, yet status cannot be verified. | Block cancellation until valid status is verified. |
| **Policy service result** | PDP call times out or dependency fails. | Never auto-grant access; classify infrastructure error accurately. |
| **Display option** | `includeDetails` omitted. | May use restricted default per contract. |
| **Optional filter** | `status` omitted on list request. | Apply **mandatory permission scope**; omit only business status filter if contract allows. |

**Rule:** if there is not enough trusted evidence to prove an allowing condition, the outcome **is not Permit**. That does not mean every omission returns the same HTTP status.

### 3.1. Never Default Permission Attributes to “System-Wide”

This logic is unsafe:

```js
const tenantId = request.headers["x-tenant-id"] || "*";
const records = await db.query("allCertificates", { tenantId });
```

When the header is missing, wildcard `*` widens data access. If a caller holds a multi-tenant admin role, that scope must be **explicitly authorized** from a trusted source and stated in policy—never a side effect of missing data.

## 4. How Deny by Default, Fail Closed, and Least Privilege Differ

| Principle | Core Question | Example |
| --- | --- | --- |
| **Least privilege** | **How much** permission should be granted to do the job? | Worker gets read scope for one tenant only. |
| **Deny by default** | When **no allowing policy exists**, what is the outcome? | New endpoint lacking permission mapping → deny. |
| **Fail closed** | When **permissions cannot be checked** due to an error, is access granted? | PDP timeout → block data read. |
| **Separation of duties** | Should proposer and approver be distinct? | Staff requesting a large refund cannot self-approve it. |
| **Defense in depth** | If one control layer fails, do others still protect? | Gateway validates token; service still enforces object checks. |

An application can configure least privilege yet **fail open** when the authorization service goes down. Or it can deny by default yet have an overly broad ADMIN role violating least privilege. All principles must work together.

### 4.1. Fail Closed Does Not Mean “Return 403 for Every Failure”

If the policy engine stops responding, the right action is **blocking access**, yet the cause is **infrastructure unable to verify**, not necessarily a forbidden caller. An API may return `503 Service Unavailable` per contract, log `AUTHORIZATION_DEPENDENCY_UNAVAILABLE`, and guarantee **the protected operation does not run**.

Always returning `403` misleads consumers and operators into thinking permissions are permanently missing, prompting unnecessary scope requests. **HTTP status reflects the failure type; execution must never Permit when proof of permission is missing.**

### 4.2. Deny by Default Is Essential for New Endpoints

When a team adds `DELETE /v1/certificates/{id}`, leaving it unregistered in a policy map must never leave it open. Endpoints and actions without an explicit policy should **never Permit**; deployment pipelines should test mappings before opening traffic. This is vital in microservice architectures with auto-routed API gateways.

## 5. Four Inputs to an Authorization Decision

A common decision model:

\[
\operatorname{Decision} = f(\text{Subject},\text{Action},\text{Resource},\text{Context},\text{Policy})
\]

Where:

| Input | Example | Trusted Source |
| --- | --- | --- |
| **Subject** | User `usr_71` or service `certificate-issuer`, verified tenant memberships. | Validated identity token/profile and authoritative identity store. |
| **Action** | `certificate.read`, `certificate.issue`, `certificate.revoke`. | Version-controlled route/method → permission mapping. |
| **Resource** | Certificate `cert_123`, owner, `courseId`, `tenantId`, state. | Data-owning DB/service or protected resource lookup layer. |
| **Context** | Environment, time, client type, auth assurance level, task state. | Verified data sources, never blindly trusted from requests. |
| **Policy** | Role, relationship, tenant isolation, business rules. | Governed and audited policy registry/config. |

Illustrative policy:

> Allow reading a certificate when the caller is authenticated, holds scope `certificates.read`, the certificate belongs to a tenant the caller may access, and the caller is the owning learner **or** an instructor assigned to that exact course with certificate-view permission.

Never write rules like “user has a token OR has teacher role” when **token AND** role/relationship are required. A wrong Boolean operator breaks authorization.

### 5.1. Missing an Essential Input Never Evaluates to “True”

If `certificate.tenantId` is missing due to a data-load error, you cannot assume the certificate belongs to the caller's tenant. If the instructor–course link cannot be retrieved, never assume every instructor can view it. Permit only when **complete evidence** satisfies a policy branch.

### 5.2. Signals That Must Never Be Treated as Proof of Permission

Do not rely blindly on:
- “Hard-to-guess” resource IDs;
- Unverified tenant codes in URLs/hostnames;
- `X-User-Id` headers sent from the Internet;
- `Origin` or CORS;
- `Referer` or client IP;
- Roles written inside JSON bodies;
- Permissions shown/hidden in the UI;
- Stale or wrong-scoped cached results;
- An endpoint being undocumented.

These signals can aid logging, UI, or policy **when properly verified**, but never replace mandatory authorization checks.

## 6. RBAC, ABAC, and ReBAC in Real APIs

### 6.1. RBAC — Role-Based

**Role-Based Access Control** binds permissions to roles like LEARNER, INSTRUCTOR, and TENANT_ADMIN.

Strength: easy administration of common permission groups. Limit: roles are often **too broad** unless bound to tenants or objects. `INSTRUCTOR` does not mean viewing learners in every course.

### 6.2. ABAC — Attribute-Based

**Attribute-Based Access Control** evaluates subject, resource, and context attributes. For instance, a caller may approve requests only when `tenantId` matches, `amount` is within limit, `status=PENDING`, and the delegation is active.

Strength: finer-grained conditions. Limit: requires trusted attribute sources, policy versioning, latency control, and decision observability.

### 6.3. ReBAC — Relationship-Based

**Relationship-Based Access Control** checks relationships such as:
- `learner enrolled-in course`;
- `instructor teaches course`;
- `certificate belongs-to learner`;
- `user member-of tenant`.

Strong when access depends on multi-entity links. Yet you must handle revoked relationships, data freshness, and evaluation chains—never treating “once taught the course” as “still authorized.”

### 6.4. Combining Models to Achieve Least Privilege

A hypothetical policy for `GET /v1/certificates/{id}`:

```text
PERMIT when:
  token is valid for Certificate API
  AND scope contains certificates.read
  AND certificate.tenantId is in caller's granted tenants
  AND (
        certificate.learnerId = caller.userId
        OR caller is currently assigned instructor for certificate.courseId
        OR caller has tenant-bounded support access + valid ticket
      )
  AND certificate is not in a policy-restricted non-disclosure state

If the above cannot be proven: DO NOT PERMIT.
```

This is an **illustrative policy**, not a universal rule for every product. Discuss with domain owners whether learners can view revoked certificates, whether instructors keep access after a course ends, and what controls support requires.

## 7. PEP, PDP, and Where Attributes Are Sourced

An architecture may separate:

- **PEP — Policy Enforcement Point:** blocks or allows requests per decision (gateway, middleware, service handler).
- **PDP — Policy Decision Point:** evaluates policy and returns Permit/Deny or indeterminate.
- **PIP — Policy Information Point:** attribute sources needed for evaluation (tenant memberships, course assignments, resource owners).

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway / PEP
    participant S as Certificate API / PEP
    participant P as Policy Decision Point
    participant D as Resource / Attribute Sources
    C->>G: GET /v1/certificates/cert_123 + Bearer token
    G->>G: Verify token/route policy at edge
    G->>S: Request + protected identity context
    S->>D: Load certificate and tenant/owner
    D-->>S: Resource attributes
    S->>P: Subject, Action, Resource, Context
    P->>D: Look up relationships/permissions if needed
    D-->>P: Verified attributes
    P-->>S: PERMIT / DENY / INDETERMINATE
    alt PERMIT
        S-->>G: Field-filtered resource
        G-->>C: 200 OK
    else Not Permit
        S-->>G: 403/404 or appropriate 5xx
        G-->>C: Non-leaking error response
    end
```

Not every product needs a standalone PDP microservice: small apps can evaluate policy in-process. What matters is that **non-Permit decisions are enforced right where data is read or written**, never only in the UI.

### 7.1. Gateways Usually Lack Enough Object Details

A gateway can check tokens, scopes, and routes, yet does not know which tenant owns `cert_123` or whether an instructor teaches the course. Even if the gateway passes a scope check, the resource server **must still** enforce object permissions. “Gateway already authenticated” never replaces business authorization.

### 7.2. Inter-Service Identity Context Needs a Trust Boundary

If the gateway forwards `X-Authenticated-User` or `X-Authorized-Tenants` to a service, ensure:
- External Internet headers are stripped/overwritten before the gateway attaches trusted values.
- The gateway → service channel is protected so services accept headers only from trusted sources.
- Services have no direct non-gateway path where headers can be forged.
- Identity/scope info is versioned and scoped accurately for the resource server.
- If the context source cannot be verified, the service **does not trust it**.

## 8. Policy Outcomes: Permit, Deny, NotApplicable, and Indeterminate

Some policy engines distinguish four outcomes:

| Outcome | Conceptual Meaning | PEP Behavior |
| --- | --- | --- |
| **Permit** | All allowing conditions under active policy are proven. | Proceed with execution without skipping business validation. |
| **Deny** | Policy evaluated and concluded access is forbidden. | Block protected operation; return contract error. |
| **NotApplicable** | No policy matches this request/action. | **Never treat as Permit**; typically deny by default. |
| **Indeterminate** | Cannot decide due to missing attributes, misconfiguration, or dependency failure. | **Never treat as Permit**; log error category, return appropriate HTTP status. |

No standard forces every app to use these four exact names; this is a **design pattern** to prevent `if (!deny) allow` bugs.

### 8.1. Safe Pseudocode

```ts
type Decision = "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

async function enforceReadCertificate(
  principal: VerifiedPrincipal,
  certificate: Certificate
) {
  const decision: Decision = await policy.evaluate({
    principal,
    action: "certificate.read",
    resource: {
      certificateId: certificate.id,
      tenantId: certificate.tenantId,
      learnerId: certificate.learnerId,
      courseId: certificate.courseId
    }
  });

  if (decision === "PERMIT") {
    return projectAuthorizedFields(certificate, principal);
  }

  if (decision === "INDETERMINATE") {
    // Do not grant access; signal infrastructure/policy failure per taxonomy.
    throw new AuthorizationDependencyError();
  }

  // Both DENY and NOT_APPLICABLE grant no access.
  throw new AccessDeniedError();
}
```

This TypeScript snippet is **pseudocode**, representing no specific library. Middleware must map thrown exceptions to proper responses without logging sensitive data.

### 8.2. Watch Out for Empty Values and Fallback Operators

```js
// Wrong: missing membership falls back to wildcard access.
const allowedTenants = principal.allowedTenants || ["*"];

// Safer direction: missing membership never Permits.
if (!Array.isArray(principal.allowedTenants)) {
  return "INDETERMINATE";  // or deny depending on whether cause is verified.
}
if (!principal.allowedTenants.includes(resource.tenantId)) {
  return "DENY";
}
```

If `allowedTenants=[]`, that means **no tenants permitted**, not “cache error, use all.” Distinguish missing, null, and empty list per domain contract.

## 9. HTTP Statuses: Denying Access Without Ambiguous Causes

| Scenario | Typically Appropriate HTTP Status | Notes |
| --- | --- | --- |
| Missing access token on Bearer-protected API | **`401 Unauthorized`** | Include appropriate `WWW-Authenticate` challenge. |
| Invalid signature, expired, wrong audience, or rejected token | **`401 Unauthorized`** | May use `invalid_token` per Bearer challenge. |
| Authenticated, valid token, insufficient scope/action | **`403 Forbidden`** | May indicate `insufficient_scope`. |
| Valid scope, forbidden from viewing another tenant's object | **`403` or `404 Not Found`** | `404` helps avoid disclosing object existence. |
| Resource genuinely does not exist | **`404 Not Found`** | Never expose internal reasons beyond permission scope. |
| Policy service failure/timeout blocks verification | Typically **`503 Service Unavailable`** or appropriate 5xx | Never Permit; do not disguise as permanent missing scope. |
| Client requests action invalid for current state despite permission | **`409 Conflict`** or other business error | Separate permission from state invariants. |
| Malformed JSON request | **`400 Bad Request`** | Never let parser exceptions turn into auth bypasses. |

Choosing `403` vs. `404` for unauthorized resources requires a **consistent anti-disclosure policy**. Never treat `404` as valid access, and never reveal the hidden resource's name or owner in the error body.

### 9.1. Missing Token Example

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="certificate-api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/auth-required",
  "title": "Authentication required",
  "status": 401,
  "code": "AUTH_REQUIRED"
}
```

### 9.2. Valid Token Lacking Permission Example

```http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="certificate-api", error="insufficient_scope", scope="certificates.issue"
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_denied_8245

{
  "type": "https://api.example.test/problems/access-denied",
  "title": "Access denied",
  "status": 403,
  "code": "INSUFFICIENT_SCOPE",
  "requestId": "req_denied_8245"
}
```

### 9.3. Policy Evaluation Failure Example

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req_pdp_8245

{
  "type": "https://api.example.test/problems/authorization-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "AUTHORIZATION_UNAVAILABLE",
  "requestId": "req_pdp_8245"
}
```

`code` and `requestId` are **application contract extensions** in these Problem Details examples, not mandatory in every API. **Never return role details, internal policies, certificate owners, or another tenant's name** in the body.

## 10. Preventing BOLA/IDOR: Per-Resource Permission Checks

An unsafe handler:

```ts
// Insufficient: token has read scope, omits owner/tenant check.
const cert = await certificates.findById(req.params.id);
return res.json(cert);
```

A better design:

```ts
const principal = requireVerifiedPrincipal(req);
const cert = await certificates.findVisibleToPrincipal({
  certificateId: req.params.id,
  principal
});
if (cert === null) {
  // Avoid disclosing whether a certificate exists in another tenant.
  return res.status(404).json(problem("RESOURCE_NOT_FOUND"));
}
return res.json(projectAuthorizedFields(cert, principal));
```

The second snippet uses a **conceptual helper** whose implementation must genuinely enforce scope. Naming a function `findVisibleToPrincipal` **guarantees no security** if its body filters only by token scope and skips tenant/ownership.

### 10.1. Objects Referenced by Caller-Chosen IDs

Not only `GET`, but also `PATCH /orders/{id}`, `DELETE /documents/{id}`, and `POST /certificates/{id}/revoke` carry BOLA risk. Never let a caller swap a path ID to edit or delete someone else's resource.

### 10.2. Avoid Existence Leaks via Messages and Latency

If an existing unauthorized ID returns `403 "Certificate belongs to tenant_B"` while a missing ID returns `404`, responses leak existence. When existence concealment is required, align response codes/bodies and keep processing times reasonably consistent. No distributed system eliminates every timing side channel completely, yet obvious unnecessary differences should be avoided.

### 10.3. Check Permissions **Before** Triggering Side Effects

Never call `deleteCertificate(id)` and check `canRevoke` afterward. For operations with side effects, verify permissions before any external side effect runs. In distributed systems, this also involves transactions and TOCTOU (conditions changing between check and write).

## 11. Tenant Isolation in Collection Queries

A severe flaw arises when a list API filters by `status` without applying tenant scope:

```sql
-- UNSAFE for multi-tenant APIs:
SELECT certificate_id, learner_id, status
FROM certificates
WHERE status = 'ISSUED'
ORDER BY issued_at DESC
LIMIT 20;
```

Queries must bind permission scope:

```sql
-- Illustrative SQL; tenant ID must come from verified identity context.
SELECT certificate_id, learner_id, status
FROM certificates
WHERE tenant_id = :authorized_tenant
  AND status = 'ISSUED'
ORDER BY issued_at DESC, certificate_id DESC
LIMIT :limit_plus_one;
```

If a principal may access **multiple tenants**, evaluate each tenant/role against an authoritative tenant list—never trust `?tenantId=all`.

### 11.1. Pagination Must Operate Over the **Readable** Subset

A common mistake:

1. Query the first 20 records system-wide;
2. Filter out records the caller cannot view in the service layer;
3. Return a page of 3 items and a cursor pointing to the 20th global record.

This can:
- Produce “empty” pages while authorized data remains further down;
- Leak data via `totalCount`, `hasNextPage`, or timing;
- Break cursor consistency across the permitted set;
- Increase load and widen exposure if application filtering is missed somewhere.

Prefer evaluating **mandatory scope before/alongside filters, sorting, and pagination** inside the query or a permission-bounded result set. When complex policies cannot be pushed into the DB, design pagination strictly over the authorized subset and test for leakage.

### 11.2. `COUNT(*)` and Statistics Are Protected Data Too

It is not only item lists. `totalCount=120000` can leak another tenant's scale if counted before permission filtering. Summaries, facets, autocomplete, search suggestions, and aggregations must use **the same authorization scope** per contract.

### 11.3. Cursors Are Not Authorization Tokens

A signed/HMAC cursor only proves the token was not tampered with under that mechanism. **Every paged GET must still authenticate and check current permissions.** If access is revoked between page 1 and page 2, an old cursor must not keep returning newly unauthorized records.

## 12. Field-Level Permissions: Avoiding Broken Object Property Level Authorization

A caller may be allowed to read a certificate yet **barred from viewing all fields**. Suppose an API stores:

```json
{
  "certificateId": "cert_123",
  "learnerId": "usr_71",
  "learnerName": "Learner A",
  "dateOfBirth": "2000-01-01",
  "contactEmail": "hidden@example.test",
  "internalReviewNotes": "Private review",
  "status": "ISSUED"
}
```

An instructor may view issuance status without needing date of birth, contact email, or internal review notes. A safe response may include only:

```json
{
  "certificateId": "cert_123",
  "learnerName": "Learner A",
  "status": "ISSUED"
}
```

Example data is hypothetical. Which fields are visible depends on privacy policy, purpose of use, and relationship to the data subject.

### 12.1. Use Allowlists/Projections, Not Just Blacklisting a Few Fields

If an internal model adds `taxIdentifier` in a later release, serializing the whole object and deleting a few old field names leaks the new field. Build **explicit authorized response projections** by role, tenant, and purpose, and test that sensitive fields never slip out as schemas evolve.

### 12.2. Field Write Permissions Need Dedicated Checks

A user may edit `displayName` while being barred from editing `tenantId`, `certificateStatus`, or `approvedBy`. APIs must prevent **mass assignment**:

```json
{
  "displayName": "New Display Name",
  "tenantId": "tenant_other",
  "certificateStatus": "ISSUED",
  "isAdmin": true
}
```

Only fields in the **operation's write allowlist** may be applied. Out-of-scope fields can be rejected (usually safer than silent drops) per published contract. Schema `additionalProperties: false` catches undeclared keys, yet **does not replace permission checks** for syntactically valid fields the caller lacks authority to change.

## 13. Creating Resources: Clients Must Not Arbitrarily Choose Tenant and Owner

Example:

```http
POST /v1/certificate-requests HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/json

{
  "completionAttemptId": "cmp_123",
  "tenantId": "tenant_other",
  "issueAs": "admin"
}
```

If the client is not authorized to pick tenant or `issueAs`, the server must reject or ignore those fields per clear schema—**never treating them as authority sources**. Tenant and subject normally come from verified identity context and business record links.

### 13.1. Creation Checks Include Input Relationships

Even when the caller holds `certificates.issue`, verify:
- Which tenant `completionAttemptId` exists in;
- Whether completion criteria are satisfied;
- Whether the caller may issue for that learner/course;
- Whether duplicate requests or existing certificates apply per idempotency/business rules;
- That the new resource binds to the authoritative tenant/owner;
- That server-managed fields are generated server-side.

Do not check only the `POST` endpoint and blindly accept every client-supplied foreign key.

### 13.2. Defaults for New Permissions Must Be Safe

An omitted `visibility` field must never default to `PUBLIC` if policy requires private by default. An omitted `role` must never default to ADMIN. Especially on create APIs, defaults on permission fields must be designed with domain owners rather than left to ORM quirks.

## 14. Updates and Revocations: Check Permissions Before Every State Transition

Suppose an API supports:

```text
PATCH /v1/certificate-requests/{id}
POST  /v1/certificates/{id}/revoke
```

Different rules may apply:
- Learners may edit personal notes while a request is `DRAFT`.
- Instructors may confirm completion when assigned to the course.
- Only revocation-authorized roles may transition `ISSUED → REVOKED`.
- Certificates belonging to another tenant are never editable, regardless of state.

**Action-category scope alone is insufficient**; specific state transitions still require business authorization and concurrency controls.

### 14.1. TOCTOU: Data Can Change Between Check and Write

A dangerous execution order:

```text
T1 Read certificate.status = PENDING and valid owner.
T2 Verify canIssue = true.
T3 Certificate changes tenant, loses permission, or shifts status.
T4 Write status = ISSUED without rechecking current conditions.
```

Protect invariants within an atomic unit such as a transaction, version/ETag lock, conditional update, or dedicated mechanism. Conceptual SQL:

```sql
UPDATE certificate_requests
SET status = 'ISSUED',
    version = version + 1
WHERE request_id = :request_id
  AND tenant_id = :authorized_tenant
  AND status = 'APPROVED'
  AND version = :expected_version;
```

If 0 rows are affected, check conflict/state or permission per policy **without leaking out-of-scope data**. This does not solve all ABAC/ReBAC relationships: if permissions depend on other tables, also ensure those relationships/permissions **cannot shift inconsistently** during the transition.

### 14.2. `ETag`/`If-Match` Is Not an Authorization Check

`If-Match` detects stale-version updates under HTTP semantics. It **does not prove** the caller may modify the resource. Even with a matching ETag, a resource in another tenant must still be denied.

### 14.3. `DELETE` Also Needs Permission Checks and Safe Side Effects

Deletion can trigger events, notifications, audit entries, or compensating tasks. Never trigger side effects first and discover missing permission later. For async tasks, store authoritative decisions/context per policy and handle permission revocations before worker execution.

## 15. Batches, Bulk Ops, Exports, and Search Must Check **Every Item**

Illustrative bulk API:

```http
POST /v1/certificates/batch-export HTTP/1.1
Authorization: Bearer ACCESS_TOKEN_REDACTED
Content-Type: application/json

{
  "certificateIds": ["cert_own_1", "cert_other_2", "cert_own_3"]
}
```

If one ID is out of scope, the server has valid contract options:

1. **All-or-nothing:** reject the entire request and export nothing; simple for preventing leaks and reconciliation.
2. **Per-item result:** process only items with proven permission; for unauthorized items, return errors **without leaking existence** per policy. Define transactional/partial-success semantics.
3. **Filtered authorized set:** for lists/searches, return only permitted objects; omit hidden record counts if unneeded.

What you **must never** do: check only the first element and apply that decision to the entire batch. If 99 of 100 items are valid and 1 is invalid, the 100th item's boundary must still hold.

### 15.1. Multi-Minute Exports

An export request arrives at 10:00 and the worker runs at 10:20. If access is revoked at 10:10, define clear rules:
- Check permissions when **creating the job**;
- Recheck before **reading data and building the file** if needed;
- Check permissions when **downloading the file**;
- Enforce expiration and link controls;
- Never retain multi-tenant data solely because an old auth state sat in a queue.

A data snapshot does not grant permanent authorization.

### 15.2. Presigned URLs Must Not Replace General Authorization

A temporary signed download link can act as a **capability** with scoped targets and expiration, yet should not be confused with unrestricted access. Specify object, expiration, revocation, auditing, and URL protection from accidental sharing. Never write sensitive download URLs to logs or public tickets.

## 16. Workers, Events, and Webhooks: Propagating Authority Safely Across Async Flows

When an API returns `202 Accepted`, the business job runs after the initial HTTP request ends:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant A as Certificate API
    participant Q as Queue
    participant W as Worker
    participant D as Business Store
    C->>A: POST certificate request + token
    A->>A: Authenticate, authorize, validate
    A->>D: Save operationId + tenantId + actor/policy context
    A->>Q: Enqueue operationId
    A-->>C: 202 Accepted + operationId
    Q->>W: operationId
    W->>D: Load operation and live permissions/policy
    W->>W: Verify operation is still permitted
    alt Permitted
      W->>D: Commit certificate issuance with concurrency checks
    else Insufficient evidence/permission
      W->>D: Mark failed / await review per contract
    end
```

Never copy a raw **user bearer access token** into a multi-hour job, as it may expire or leak via queues/logs. Workers typically use a **scoped service identity** paired with an **operation record** stating the originating actor, tenant, and approved action, plus execution-time recheck rules.

### 16.1. Re-Evaluate or Honor Snapshot Permissions?

Both policies exist depending on context:

- **Recheck at execution time** when operations are sensitive and revocations must stop pending side effects.
- **Honor an already accepted commitment** when the domain defines an approved request as an independent obligation, with recorded/audited invariants.

What matters is not picking one rule for every job, but **explicitly documenting policy, lock-in points, and decision scope**. Never assume “already queued means the worker has full authority,” nor cause consistency bugs by changing policies uncontrollably.

### 16.2. Events and Webhooks Are Not Automatically Trusted

Incoming partner webhooks must verify source, signatures, and credentials per agreed protocol, plus event ID and idempotency. A `tenantId` inside a message does not make that tenant trustworthy if the message is unauthenticated. Never let an unverified external `CertificateIssued` event overwrite certificates bypassing resource-server protections.

## 17. Caches and Permission Changes: The “Previously Permitted” Bug

Caching improves performance yet becomes dangerous when keys lack sufficient scope.

| Cache Type | Risk | Requirement |
| --- | --- | --- |
| **Decision cache** | Permission revoked while cached Permit stays valid. | TTL, invalidation, policy version, subject/resource/scope keys, acceptable staleness. |
| **Identity cache** | User's tenant list changed while cache holds stale list. | Revocation handling, versioning, or risk-based revalidation. |
| **HTTP response cache** | Tenant B receives Tenant A's sensitive response. | Permission/tenant-scoped keys, `Vary`, and `private/no-store` as appropriate. |
| **DB/query cache** | Query key omits tenant scope. | Scoped query keys and full checks; never return unfiltered objects. |
| **Export artifact cache** | File generated while permitted, downloaded after loss of access. | Delivery-time permission checks and expiry/revocation. |

### 17.1. Decision Caches Must Match Exact Context

A cached `PERMIT subject=usr_71, action=read, resource=cert_123` **must not apply** to `cert_456` merely for sharing a role. Even when keys include `policyVersion`, `tenantId`, and object state, check whether attributes changed and what staleness window is acceptable.

### 17.2. CORS and Caching Are Not Authorization

CORS controls cross-origin JavaScript in browsers; it does not replace token/tenant authorization. A response carrying `Access-Control-Allow-Origin` does not allow every client to read the data. Conversely, server/CDN caches must enforce permission boundaries even when CORS is configured properly.

### 17.3. Deny When Policy Caches Cannot Be Trusted

If a cache expires and the policy source is unreachable, **never fall back to stale Permit indefinitely**. Some low-risk read data may allow bounded *stale-while-error*, yet sensitive access requires strict freshness and revocation rules; an unapproved “fallback” violates fail closed.

## 18. Observability, Auditing, and Privacy

A useful authorization log might record:

```json
{
  "timestamp": "2026-11-27T03:15:12Z",
  "requestId": "req_abc_123",
  "route": "GET /v1/certificates/{id}",
  "subjectId": "usr_71",
  "subjectType": "user",
  "tenantScope": "tenant_A",
  "action": "certificate.read",
  "resourceType": "certificate",
  "resourceId": "cert_123",
  "decision": "DENY",
  "reasonCode": "RESOURCE_SCOPE_MISMATCH",
  "policyVersion": "cert-policy-v4",
  "httpStatus": 404
}
```

This is a hypothetical example. When logs hold user, object, or tenant IDs, apply **access controls, retention limits, and data minimization**. Never log raw access tokens, refresh tokens, passwords, private addresses, or full certificates for debugging.

### 18.1. Internal Reason Codes Need Not Be Public

A denial may log `reasonCode=RESOURCE_SCOPE_MISMATCH` internally while returning `RESOURCE_NOT_FOUND` publicly so existence/tenant is not leaked. Keeping those two layers separate supports investigation while preserving privacy.

### 18.2. Investigating via Request ID Does Not Grant Data Access

Support staff holding a request ID must still authenticate and hold authorization to view logs for that tenant. Never treat a correlation ID as a password into the logging system.

### 18.3. Measure Denials and Dependency Failures Separately

Metrics should separate:
- `authorization_denied_total` by route/action/reason category;
- `authorization_indeterminate_total` from missing attributes or dependencies;
- `policy_decision_latency`, cache hit/miss;
- `authn_failures_total`;
- Counts of blocked cross-tenant, wrong-object, or forbidden-field attempts.

Keep request IDs and user IDs out of **high-cardinality metric labels**. Aggregate metrics must not expose small-tenant details if shared externally.

## 19. Performance and Reliability of Authorization Paths

Authorization may query DBs, caches, or policy engines. Latency optimization is vital, yet “skipping authorization under high load” is never acceptable.

### 19.1. Hypothetical Latency Budget

```text
Client → Gateway token validation
       → API load resource metadata
       → Policy evaluation
       → Resource query + projection
       → HTTP response
```

Steps can be merged or reordered while preserving invariants. Measure p95/p99 across auth, attribute loading, PDP, and DB queries to spot bottlenecks; use safe caching, precomputed memberships, or predicate pushdown to cut queries. Every optimization must answer: **when a role, tenant, or permission changes, how long can an old Permit persist?**

### 19.2. Policy Service Timeouts

When the PDP times out:
- Never invoke the protected operation assuming Permit.
- Avoid unbounded retries on live requests, which amplify load.
- Enforce total deadlines, circuit breakers, and bounded backoff per design.
- Log request ID, error category, and dependency latency.
- Return an appropriate response (e.g., `503`) without exposing internal topology.

### 19.3. Denies Can Be Cheaper Than Permits Without Leaking Data

You do not need to load the entire record if the caller lacks basic scope; fail early. For object-level policies, tenant-scoped queries avoid fetching unauthorized rows from the DB. Still, avoid returning differing details that let callers tell existing unauthorized resources from nonexistent ones.

## 20. HTTP/OpenAPI Contract Design for Least Privilege

Illustrative endpoint:

```http
GET /v1/certificates/cert_123 HTTP/1.1
Host: api.example.test
Authorization: Bearer ACCESS_TOKEN_REDACTED
Accept: application/json
```

Concise OpenAPI 3.1 excerpt:

```yaml
openapi: 3.1.0
info:
  title: Certificate API
  version: 1.0.0
components:
  securitySchemes:
    certificateOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            certificates.read: Read certificates within granted scope
            certificates.issue: Issue certificates under application permission
paths:
  /v1/certificates/{certificateId}:
    get:
      summary: Read a certificate within caller's permitted scope
      parameters:
        - name: certificateId
          in: path
          required: true
          schema:
            type: string
      security:
        - certificateOAuth: [certificates.read]
      responses:
        "200":
          description: Permitted certificate representation
        "401":
          description: Missing or invalid token
        "403":
          description: Caller lacks sufficient permission
        "404":
          description: Certificate not found or concealed per policy
        "503":
          description: Temporarily unable to verify permissions due to dependency
```

This example **illustrates a client credentials flow**; real APIs need not restrict themselves to client credentials or force every caller through it. OpenAPI security schemes declare required operation scopes, yet **do not implement** tenant/owner/field-level checks or trust boundaries.

### 20.1. Public Contracts and Internal Policies Need Two Layers

Public contracts should describe:
- Accepted authentication mechanisms;
- Required scopes or capabilities;
- Understandable object-level permissions;
- `401`/`403`/`404` semantics, infrastructure error types, and request IDs;
- Non-disclosure guarantees on lists/responses;
- Behavior on permission revocation, idempotency, and retries where applicable.

Internal policies hold detailed rules, attribute sources, audits, exceptions, versioning, and tests. Do not publish internal rule engines or database table names in public API docs.

### 20.2. Policy Changes Can Break Compatibility Even When JSON Is Unchanged

If instructors previously viewed certificates after a course ended and a new policy requires “currently assigned,” old clients may receive `403`/`404` instead of `200`. This is a **behavioral change**; it may require notices, migrations, permission audits, and customer support. Not every permission change should preserve old access for compatibility: when fixing leaks, **safety comes first**, while still managing impact and communication.

## 21. Authorization Test Suite per Boundary

Tests covering only “admin reads, user denied” are insufficient. Test **combinations of permissions, tenants, states, and missing inputs**.

### 21.1. Scenario Matrix

| Subject / Context | Action / Resource | Expected Outcome |
| --- | --- | --- |
| No token | Read protected certificate | Not Permit; `401`. |
| Wrong-audience token | Read Certificate API | Not Permit; `401` or appropriate token error. |
| Valid token, missing `certificates.read` | GET certificate | Not Permit; typically `403`. |
| Has `certificates.read`, right tenant, right owner | GET certificate | May Permit after full policy passes. |
| Has read scope, wrong tenant | GET certificate | Not Permit; `403`/`404` per policy. |
| Instructor has role, does not teach related course | GET another learner's certificate | Not Permit. |
| Support agent with expired ticket | GET support data | Not Permit. |
| Missing required tenant context | GET list | Never widens to all tenants. |
| PDP timeout | GET or DELETE | Not Permit; reflects infrastructure error. |
| Signed cursor after caller lost access | GET next page | Not Permit / re-scoped set. |
| Unauthorized caller PATCHes `role=ADMIN` | Update profile | Rejects out-of-scope write field. |
| Batch includes 1 cross-tenant certificate | Export multiple certificates | Never exports out-of-scope certificate. |
| Job accepted before permission revocation | Worker executes afterward | Follows published check-time policy; no privilege bypass. |
| Wrong-context Permit cache | Read another object | Never reuses mismatched decision. |

### 21.2. Negative Tests Must Cover Bypass via Alternate Routes

The same resource may leak via:
- Direct endpoint `GET /certificates/{id}`;
- List `GET /certificates`;
- Search `GET /search?q=...`;
- Export `POST /exports`;
- Batch APIs;
- Webhooks or event consumers;
- Caches/CDNs;
- Attachment download links.

Testing only the detail endpoint while skipping other paths is inadequate. Tests should exercise **every real access path**.

## 22. Given–When–Then Acceptance Criteria

### AC-01 — No Token Cannot Read Protected Resource

```gherkin
Given Certificate API requires a Bearer token on read endpoints
When a client calls GET /v1/certificates/cert_123 without Authorization
Then the API returns no certificate content
And returns 401 with an appropriate Bearer challenge
```

### AC-02 — Valid Scope in Wrong Tenant Is Still Denied

```gherkin
Given a caller has a valid token with scope certificates.read
And certificate X belongs to tenant B while caller only has access to tenant A
When the caller requests GET /v1/certificates/X
Then the API returns no data for X
And responds with 403 or 404 per existence-concealment policy
```

### AC-03 — Missing Tenant Context Never Opens All Data

```gherkin
Given the list API requires a verified tenant scope
And the identity context has no valid tenant because it could not be verified
When the caller requests GET /v1/certificates
Then the API never applies a wildcard tenant
And returns no certificates from any tenant
And logs the inability to resolve scope per privacy policy
```

### AC-04 — Missing Matching Policy Never Becomes Permit

```gherkin
Given the API deploys a new action with no allowing policy configured
When a caller sends a request to that action
Then the PEP blocks execution of the action
And never treats NotApplicable as Permit
```

### AC-05 — Unavailable PDP Must Fail Closed

```gherkin
Given an endpoint requires a decision from the policy service
And the policy service times out before returning a decision
When a client calls the endpoint
Then the system does not execute the protected operation
And returns an appropriate infrastructure error per contract, e.g. 503
And does not misreport the failure as the caller definitely lacking permissions
```

### AC-06 — Instructor Without Course Relationship Cannot View

```gherkin
Given a caller holds role INSTRUCTOR and scope certificates.read
And the caller is not assigned to teach the course tied to certificate X
When the caller reads X
Then the API does not Permit based solely on role INSTRUCTOR
And leaks no unauthorized learner data
```

### AC-07 — Field-Level Authorization Does Not Leak Internal Notes

```gherkin
Given a caller may view certificate status but not internalReviewNotes
When the API returns the certificate to the caller
Then the response omits internalReviewNotes
And the serializer does not expose new sensitive fields when domain models evolve
```

### AC-08 — Mass Assignment Cannot Escalate Privileges

```gherkin
Given a caller may edit only displayName on a profile
When the caller PATCHes both displayName and isAdmin set to true
Then the API never persists isAdmin from unauthorized input
And reports a forbidden-field error per schema/policy
```

### AC-09 — Lists and Total Counts Respect Tenant Scope

```gherkin
Given tenant A has 2 certificates and tenant B has 5 certificates
And the caller may read only tenant A
When the caller requests a paginated list with count
Then items contain only tenant A certificates
And count/hasNextPage exclude tenant B data per contract
```

### AC-10 — Cursors Do Not Grant Access Across Tenants

```gherkin
Given cursor C was issued for tenant A
And a tenant B caller lacks access to A's data
When caller B sends C to the list endpoint
Then the API verifies current permissions and cursor scope
And returns no tenant A data
```

### AC-11 — Batches Never Apply First Item's Permission to Whole List

```gherkin
Given a batch contains certificate A1 in tenant A and certificate B1 in tenant B
And the caller may read only tenant A
When the caller requests a batch export
Then the system never exports B1
And enforces the published all-or-nothing or per-item error policy
```

### AC-12 — Revoked Permissions Affect Jobs per Policy

```gherkin
Given a certificate-issuance job was accepted while permissions were valid
And the actor's permissions are revoked before the worker executes
And policy requires rechecking permissions at execution time
When the worker processes the job
Then the worker does not issue the certificate from the stale permission snapshot
And records an auditable status and reason
```

### AC-13 — Conditional Updates Do Not Replace Authorization

```gherkin
Given a caller holds the latest ETag of a certificate in another tenant
When the caller sends PATCH with a version-matching If-Match
Then the API still enforces tenant and action authorization
And makes no changes to the unauthorized certificate
```

### AC-14 — Caches Never Reuse Permit Across Objects

```gherkin
Given a caller was Permitted to read certificate X
And the decision cache holds that entry
When the caller requests certificate Y without matching permission
Then the API does not reuse X's Permit to unlock Y
And evaluates decisions within exact subject-action-resource-context scope
```

### AC-15 — Error Responses Leak No Other-Object Details

```gherkin
Given X is a certificate outside the caller's scope
When the caller requests X
Then the public response contains no tenantId, owner, or fields of X
And internal logs record requestId for authorized investigation
```

## 23. Hands-On Exercise: Multi-Organization Certificate API

**Scenario:** An online learning platform serves multiple organizations. Each tenant has learners, instructors, courses, and certificates. The API exposes:

```text
GET   /v1/certificates
GET   /v1/certificates/{certificateId}
POST  /v1/certificate-requests
PATCH /v1/certificate-requests/{id}
POST  /v1/certificates/{id}/revoke
POST  /v1/certificates/batch-export
GET   /v1/exports/{jobId}/download
```

### 23.1. Principals

| Principal | Desired Permissions |
| --- | --- |
| Learner | Read own certificates in currently authorized tenant. |
| Instructor | Read certificates of learners in currently assigned courses within tenant. |
| Tenant admin | Manage specific certificate workflows **of that tenant**, with no default access to other tenants. |
| Issuance worker | Execute valid accepted operations under a tightly scoped service identity. |
| Support agent | Temporary access for ticket investigation, data-minimized and audited. |

### 23.2. Tasks

1. Write a policy for `certificate.read` combining **scope, tenant, ownership, or teaching relationship**. State non-negotiable prerequisites.
2. Design rules for when principal has no tenant, certificate is not found, and PDP/relationship store fails.
3. Write two SQL queries: one unsafe, one tenant-scoped with deterministic ordering for pagination.
4. Define public response schemas for learners and instructors; explain which fields must stay hidden.
5. Point out mass-assignment flaws when clients PATCH `tenantId`, `status`, or `approvedBy`.
6. Choose a bulk export policy (all-or-nothing or per-item) and handle out-of-scope records.
7. Design async exports with permission check rules at creation, execution, and download.
8. Propose a decision-cache key and invalidation strategy when roles/tenants/assignments change.
9. Write contract responses for `401`, `403`/`404`, and `503` authorization dependency errors.
10. Design an audit record with request ID, action, resource, decision, and policy version without leaking tokens.
11. Write at least three tests covering **valid scope in wrong tenant**, **PDP timeout**, and **export download after permission revocation**.
12. Discuss changing instructor policy from “ever taught” to “currently teaching”: what notices, versioning, migrations, or exceptions are needed?

### 23.3. Guided Solution

A solid design will:
- Authorize on the **same verified attribute set**, never trusting body tenants;
- Require **explicit Permit** for allowed operations; fail non-Permit whenever mandatory prerequisites are missing;
- Distinguish **Deny for insufficient permission** from **Indeterminate due to infrastructure failure**;
- Enforce permissions across lists, search, batches, exports, and webhooks—not just single-ID GET;
- Enforce checks within appropriate transactional bounds to stop race conditions;
- Use response projections minimizing personal info;
- Attach request IDs, operation IDs, and policy versions for investigation and reconciliation.

No single decision algorithm fits every domain. What matters is **clear contracts, authoritative permission sources, safe failures, and testing across every access path**.

## 24. Misconceptions to Avoid

| Misconception | Consequence | Accurate Understanding |
| --- | --- | --- |
| “A valid token can view every object.” | BOLA/IDOR. | Check scope, tenant, ownership/relationship, and business conditions. |
| “ADMIN role in one tenant is global admin.” | Cross-tenant data leak. | Roles always require scope and explicit policy. |
| “Missing tenant → query all for convenience.” | Under-specified request becomes wide-open access. | Never Permit when mandatory tenant is missing. |
| “If policy service fails, allow to keep uptime.” | Fails open on the critical control path. | Fail closed; return right infrastructure error status. |
| “Every non-Permit is 403.” | Conflates missing tokens, lacking rights, and outages. | Pick HTTP status by cause while still granting no access. |
| “Gateway verified token so service skips object checks.” | Object-level permissions omitted. | Enforce multi-layer PEP responsibilities. |
| “Frontend tenant filtering is enough.” | Callers can forge raw requests. | Enforce constraints in backend/queries. |
| “Signed cursor needs no permission checks on next page.” | Cursor reused after access revocation. | Re-authorize every page and scope queries. |
| “List hides objects, so COUNT is harmless.” | Leaks scale/activity of other tenants. | Apply permissions to counts, search, and aggregations. |
| “Response model can serialize the whole entity.” | Leaks new sensitive fields on schema growth. | Policy-driven projections/field allowlists. |
| “Having an ETag makes PATCH secure.” | ETags check version, not identity/permission. | Authorization is independent of optimistic concurrency. |
| “Batch needs to check only the first item.” | One foreign ID breaks isolation. | Check every item or scope via authorized sets. |
| “Queued job means worker has full authority.” | Bypass after permission revocation. | Explicit policy for lock-in, execution checks, and service identity. |
| “Cached Permit works for any resource of that role.” | Wrong object or stale state access. | Cache keys cover subject-action-resource-context plus invalidation. |
| “CORS protects data from backend clients.” | CORS does not constrain non-browser HTTP clients. | Use independent authn and authz. |
| “Request ID proves reporter may read logs.” | Support data leak. | Authorize log lookups and audits. |
| “Policy changes without JSON changes don't affect integrations.” | Legacy clients suddenly receive `403`/`404`. | Govern behavioral changes; prioritize fixing leaks. |
| “No log means the action didn't run.” | Wrong assumption after timeouts. | Reconcile against authoritative source state. |

## 25. Checklist Before Publishing an Authorization Contract

- [ ] Every endpoint has an explicit **action/permission mapping**; unmapped actions never auto-Permit.
- [ ] Trusted sources established for subject, client, tenant, role, scope, and ownership.
- [ ] Least privilege applied by action, object, field, duration, and business conditions.
- [ ] Token authentication separated from specific resource authorization decisions.
- [ ] Tenant/owner/relationship checks run even when tokens and scopes are valid.
- [ ] Unverified caller-sent `tenantId`, `role`, and `X-User-Id` are never trusted.
- [ ] Missing/null/empty permission attributes defined; missing prerequisites never Permit.
- [ ] Permit, Deny, NotApplicable, and Indeterminate distinguished at enforcement points.
- [ ] PDP/PIP timeouts or outages never fail open; status/logs reflect infrastructure failure.
- [ ] `401` with Bearer challenge returned for missing/invalid credentials.
- [ ] Safe `403`/`404` returned for unauthorized object access without leaking cross-tenant data.
- [ ] BOLA checked across GET, PATCH, DELETE, action endpoints, and body-referenced IDs.
- [ ] Lists, counts, search, filters, pagination, and exports operate strictly on permitted subsets.
- [ ] Responses use projections/field allowlists; sensitive data does not appear when models grow.
- [ ] Write inputs enforce allowlists and per-field permissions, blocking mass assignment.
- [ ] Conditional updates guard concurrency/TOCTOU; ETags do not replace authorization.
- [ ] Batches/bulk operations verify every item or execute via authorized-scope queries.
- [ ] Async exports/jobs define permission checkpoints and revocation handling clearly.
- [ ] Webhooks/events are verified; untrusted message tenants are never trusted.
- [ ] Permit/identity/response caches carry scoped keys, TTL, and invalidation.
- [ ] Every request/page re-checks current permissions under policy, even with cursors/snapshots.
- [ ] Logs/audits record decision, request ID, policy version, and internal reason code without tokens.
- [ ] Denial and dependency-failure paths tested alongside allowed paths.
- [ ] Negative tests cover tenants, roles, objects, fields, lists, counts, batches, exports, caches, and jobs.
- [ ] Policy changes evaluated as behavioral contract changes with communication/migration plans.
- [ ] Support teams can investigate within authorized scopes without excessive personal data exposure.

**Key takeaway:** **least privilege** defines how much permission to grant; **deny by default** requires no Permit without an allowing policy; **fail closed** guarantees inability to verify permissions due to missing data or dependency failure **never turns into granted access**. Scoped tokens still require checking **tenant, object relationships, data fields, and business state**. A trustworthy integration API upholds these invariants across every path—from GET and PATCH to lists, caches, queues, and exports—while returning accurate HTTP errors, protecting privacy, and governing compatibility as policies evolve.
