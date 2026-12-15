# Confusing Successful Authentication with Object-Level Access Rights

> **Chapter:** JWT Attacks  
> **Scope:** Security – JSON Web Token (JWT), belonging to module `SECURITY_TOKEN_SECURITY_JWT`. Applies to APIs and resource management systems generally, independent of programming language or framework.

## 1. The Problem: Valid Token Yet Unauthorized Target Object

An API can verify a JWT flawlessly: valid signature, trusted issuer, audience matching the current API, unexpired token, and a scope authorizing the corresponding endpoint. Yet a request can still access another user's data if the API fails to verify permissions on the specific target object.

For example, Alice holds a valid access token with scope `invoice:read`. She is permitted to invoke invoice reading. The following request returns Alice's invoice:

~~~http
GET /api/invoices/inv-1001 HTTP/1.1
Authorization: Bearer <alice-access-token>
~~~

Alice changes the ID in the request:

~~~http
GET /api/invoices/inv-2002 HTTP/1.1
Authorization: Bearer <alice-access-token>
~~~

If `inv-2002` belongs to Bob yet the API merely verifies the JWT and queries the invoice by ID, Alice can read Bob's data using her own completely valid token.

This is **Broken Object Level Authorization (BOLA)**. The flaw lies in the object-access decision, not necessarily in JWT verification itself.

**Principle:** authenticating the caller and verifying the token establishes the principal. Next, for every operation, the system must decide whether that principal is permitted to perform that action on the exact requested object.

## 2. Distinguishing Authentication from Object-Level Authorization

The two steps answer two distinct questions:

| Aspect | Authentication | Object-Level Authorization |
|---|---|---|
| Question | Who is sending the request? | Is that actor allowed to perform this action on this object? |
| Primary inputs | Credentials, signature, issuer, expiration, audience, sender proof if any | Principal, action, object, tenant, relationships, and context |
| Outcome | Verified principal or invalid request | Allow or deny the specific operation |
| Example | JWT represents verified `user-123` | Is `user-123` allowed to read `invoice-2002`? |
| Scope | Identity and credential validity | Permissions on specific resources and actions |

~~~mermaid
flowchart TD
    A["Request + JWT"] --> B["Verify signature, iss, aud, exp, and token type"]
    B -->|"Invalid"| X["Reject authentication"]
    B -->|"Valid"| C["Establish verified principal"]
    C --> D["Identify requested object and action"]
    D --> E["Evaluate tenant, ownership, relationships, and context"]
    E -->|"Deny"| Y["Reject request"]
    E -->|"Allow"| Z["Execute operation within permitted scope"]
~~~

A JWT may contain claims such as:

~~~json
{
  "iss": "https://identity.example.test",
  "sub": "user-123",
  "aud": "billing-api",
  "scope": "invoice:read invoice:approve",
  "exp": 1800000300
}
~~~

After verifying the token, the API can conclude it was issued by a trusted issuer, the principal is `user-123`, the token targets `billing-api`, it carries the declared scopes, and it is unexpired.

Yet those facts still leave unanswered:

- Does the requested invoice belong to the user's active tenant?
- Is the user the owner, a shared collaborator, or the assigned handler of the invoice?
- If the user has read access, are they permitted to approve or delete the invoice?
- Is the relationship between user and invoice still active at request time?
- Is the invoice currently in a state allowing this operation?

Therefore, successful JWT verification must never substitute for object-level authorization.

## 3. BOLA, IDOR, and Related Access Control Flaws

### 3.1. What Is BOLA?

The OWASP API Security Top 10 ranks **API1:2023 – Broken Object Level Authorization** as a distinct API risk. It occurs when an API accepts an object ID from a request without verifying that the caller is authorized to perform the requested action on that object.

IDs may be sequential integers, UUIDs/GUIDs, random strings, resource names, slugs, account numbers, invoice numbers, VINs, or document keys. They may appear in paths, queries, headers, cookies, or request bodies.

No ID format inherently guarantees access control. Hard-to-guess UUIDs hinder object enumeration, yet never replace permission checks.

### 3.2. What Is IDOR?

**Insecure Direct Object Reference (IDOR)** describes situations where an application lets users modify an object reference and access unauthorized objects.

~~~text
GET /api/documents/1001
GET /api/documents/1002
GET /api/documents/1003
~~~

If the API fails to bind documents to the current principal, a user can swap IDs to read, modify, or delete someone else's documents.

IDOR typically describes the exploitation pattern via direct object references. BOLA emphasizes the missing object-level access control in APIs. The concepts overlap; BOLA is not restricted to sequential numeric IDORs.

### 3.3. Distinguishing BOLA, BFLA, and BOPLA

| Flaw type | Missing control | Example |
|---|---|---|
| **BOLA – Broken Object Level Authorization** | Missing permission check on specific object | Alice reads Bob's invoice by changing the invoice ID. |
| **BFLA – Broken Function Level Authorization** | Missing permission check to invoke function | An ordinary user invokes an admin-only endpoint. |
| **BOPLA – Broken Object Property Level Authorization** | Missing permission check to read/modify specific properties | A user modifies `owner_id`, `tenant_id`, `approved`, or reads restricted internal fields. |

A single request can suffer multiple flaws simultaneously. For instance, a user unauthorized to approve invoices in another tenant may exploit both function-level and object-level gaps. Pinpoint the exact missing control layer to design tests and fixes properly.

### 3.4. Horizontal and Vertical Privilege Escalation

- **Horizontal privilege escalation:** Alice accesses or modifies Bob's resources even though both hold the same role.
- **Vertical privilege escalation:** an ordinary user performs operations or accesses resources restricted to higher-privileged roles.

BOLA typically manifests as horizontal escalation. However, if a user-controlled ID resolves to a privileged or administrative object, the impact can become vertical escalation.

## 4. How Exploits Happen When APIs Confuse Authentication with Object Access

### 4.1. Swapping IDs in the Path

~~~http
GET /api/accounts/acc-1001
Authorization: Bearer <valid-token>
~~~

An attacker swaps `acc-1001` for `acc-2002`. If the API verifies only the JWT and queries by ID, another account's data is returned.

### 4.2. Swapping IDs in the Query

~~~http
GET /api/transactions?account_id=acc-2002
Authorization: Bearer <valid-token>
~~~

The API validates the token yet skips checking whether the user has a relationship to `acc-2002`.

### 4.3. Swapping IDs in the Request Body

~~~http
PATCH /api/profile
Authorization: Bearer <valid-token>
Content-Type: application/json

{
  "profile_id": "profile-of-another-user",
  "display_name": "Updated name"
}
~~~

If the backend trusts client-supplied `profile_id` without binding the object to the verified principal, a user can overwrite another user's profile.

### 4.4. Abusing List or Search Endpoints

BOLA does not happen solely on single-record read endpoints. An API might enforce permissions on detail endpoints while missing them on invoice listings, customer search, tenant/project filters, summary reports, CSV/PDF exports, count endpoints, analytics, or file downloads.

For example, `/api/invoices/{id}` is protected, yet `/api/invoices?customer_id=...` fails to filter by user access rights. An attacker can harvest records in bulk via the list endpoint.

### 4.5. Nested IDs Do Not Guarantee Parent-Child Relationships

~~~http
GET /api/teams/team-A/documents/doc-900
Authorization: Bearer <valid-token>
~~~

The API must verify both conditions:

1. The principal has access to `team-A`.
2. `doc-900` actually belongs to `team-A` and the principal is allowed to perform the action on that document.

Never check only team membership and blindly accept any document ID in the path. Conversely, never check only the document ID while ignoring its relationship to the specified team.

### 4.6. GraphQL and Batch Requests

A GraphQL API may expose objects by ID via queries, mutations, or ID lists. Enforcing checks in one resolver does not guarantee other traversal paths are safe.

Similarly, a batch endpoint may receive:

~~~json
{
  "document_ids": [
    "doc-100",
    "doc-200",
    "doc-300"
  ]
}
~~~

Each object must undergo individual permission checks. Never assume an entire batch belongs to the same user simply because the request authenticated once.

## 5. Which JWT Claims Can Support Authorization?

JWTs supply information about the principal and token-issuance context. Some claims assist policy evaluation, yet none grant blanket permissions across all objects.

| Claim | Meaning | Limitation for object-level authorization |
|---|---|---|
| `iss` | Token issuer | Identifies trust origin, not object permissions. |
| `sub` | Subject represented by token | Identifies principal; does not prove principal owns every object. |
| `aud` | Intended recipient/resource server | Limits where token is used, not which objects may be accessed. |
| `scope` | Granted permission scope | Usually expresses API/action-level rights; object checks still needed. |
| `roles` | Principal roles per profile | Roles do not prove relationships to specific records. |
| `tenant_id` | Tenant context per system profile | Does not prove user remains active member or object belongs to that tenant. |
| `groups` | Groups or units the principal belongs to | Requires validating meaning, freshness, and object relationships. |
| `exp`, `nbf`, `iat` | Temporal information | Bounds token lifetime, not object permissions. |
| `jti` | Token identifier | Aids identification/revocation; not an object permission. |
| `cnf` | Sender-constraint metadata in supporting profiles | Binds the sender, not object authorization. |

### 5.1. `sub` Is Not Synonymous with `owner_id`

A frequent mistake is comparing only the token's subject against the object's owner ID:

~~~text
token.sub == object.owner_id
~~~

This condition can form part of a policy, yet fails to cover sharing or delegation models. Distinguish two identifier domains:

- `sub` identifies the principal.
- `object_id` identifies the resource.

Even when an object carries an `owner_id` field, comparing owner to subject covers only direct-owner access. Resources may be shared across users, managed by teams, assigned to staff handlers, or governed by organizational hierarchies. OWASP likewise notes that merely matching a JWT user ID against an ID parameter does not suffice to prevent BOLA.

Policies must model actual relationships rather than assuming all access reduces to direct ownership.

### 5.2. Scope Is Not Object Ownership

~~~json
{
  "sub": "alice",
  "scope": "invoice:read"
}
~~~

Scope indicates the token is authorized to request invoice reading functionality per profile. It does not mean Alice may read every invoice in the system.

Final access decisions must combine the `invoice:read` action, the specific invoice object, tenant and Alice's relationship to that invoice, current policy, and resource state.

### 5.3. Tenant Claims Can Go Stale

~~~json
{
  "sub": "user-123",
  "tenant_id": "tenant-A",
  "exp": 1800000300
}
~~~

After token issuance, the user is removed from `tenant-A` while the token remains unexpired. If the API trusts `tenant_id` in the JWT alone, the user can keep accessing `tenant-A` data until expiration.

When memberships or privileges change quickly, consider:

- Live membership lookups.
- Token versions / security versions.
- Introspection or revocation mechanisms.
- Appropriately short access token lifetimes.
- Policies verifying current state for sensitive operations.

Never treat a tenant claim as immutable proof if membership can be revoked during the token's lifetime.

### 5.4. Claims Must Come from Trusted Sources

Use claims only after the JWT passes profile-compliant verification. Never accept client-supplied `sub`, `tenant_id`, `roles`, or `scope` from request bodies or headers in place of verified claims.

Also validate issuer, audience, token type, and token-separation rules. ID Tokens, access tokens, and custom JWTs can look structurally alike while serving different purposes.

## 6. Object-Level Access Decision Model

An object-level authorization decision should evaluate at least five components:

| Component | Question | Example |
|---|---|---|
| **Subject** | Who is making the request? | User Alice, Orders service, tenant administrator. |
| **Action** | What are they trying to do? | Read, update, approve, delete, export. |
| **Object** | Which specific resource? | Invoice 2002, document 900, account 12. |
| **Relationship/Attributes** | What relationship or attributes link principal and object? | Owner, member, assignee, viewer, tenant membership. |
| **Context** | Which environmental/business conditions apply? | Object state, time, risk level, approval state. |

The decision can be expressed as:

~~~text
allow(subject, action, object, context) =
    authenticated(subject)
    AND action_allowed_for_subject(subject, action)
    AND object_belongs_to_allowed_tenant(subject, object)
    AND relationship_allows(subject, action, object)
    AND object_state_allows(action, object)
    AND context_policy_allows(subject, action, object, context)
~~~

This is a conceptual model. Each system must determine its concrete conditions and evaluation order.

### 6.1. RBAC, ABAC, and ReBAC

- **RBAC (Role-Based Access Control):** decisions based on roles, e.g., `invoice-reader` or `tenant-admin`.
- **ABAC (Attribute-Based Access Control):** decisions based on subject, object, and environmental attributes, e.g., tenant, data classification, invoice status, time.
- **ReBAC (Relationship-Based Access Control):** decisions based on relationships between principals and objects, e.g., owner, collaborator, project member, or assigned reviewer.

RBAC fits coarse functional permissions and roles. ABAC/ReBAC are generally needed when permissions depend on objects, tenants, sharing, or business relationships. Models can be combined.

### 6.2. Policy Decision Point and Policy Enforcement Point

In centralized policy architectures:

- **Policy Decision Point (PDP):** evaluates policy and returns a decision for a specific request.
- **Policy Enforcement Point (PEP):** ensures the operation proceeds only when the PDP allows it.
- **Policy Information Point (PIP):** supplies attributes/relationships needed for decisions.
- **Policy Administration Point (PAP):** manages policies.

Even when policy evaluation happens in a separate service, the data-access component must enforce the decision. Never query a PDP and ignore its answer, or leave an alternate access path bypassing the enforcement point.

## 7. Operations Requiring Object-Level Authorization

Any operation accessing an object via client-supplied data requires permission checks.

| Operation | Example | Required check |
|---|---|---|
| Read | `GET /invoices/{id}` | Allowed to view this specific invoice? |
| Update | `PATCH /invoices/{id}` | Allowed to modify the requested fields? |
| Delete | `DELETE /documents/{id}` | Allowed to delete this specific document? |
| Approve | `POST /invoices/{id}/approve` | Allowed to approve the invoice in its current state? |
| Download | `GET /files/{id}/download` | Allowed to access this file and version? |
| Share | `POST /documents/{id}/shares` | Allowed to share this object and grant permissions to recipient? |
| Export | `POST /reports/{id}/export` | Allowed to export data inside this report? |
| List/Search | `GET /invoices?customer_id=...` | Are results and metadata filtered by permissions? |
| Bulk | `POST /documents/bulk-delete` | Is every object in the list authorized? |
| Nested resource | `/teams/{teamId}/documents/{docId}` | Are both parent-child relation and document permissions valid? |

Do not check only detail endpoints. Every access path to the same resource must enforce identical policy.

## 8. Preventing BOLA in JWT-Based Systems

### 8.1. Verify JWT First, Then Build a Trusted Principal

Before evaluating object permissions:

1. Verify the signature or token authentication mechanism per profile.
2. Check issuer, audience, expiration, and token type.
3. Extract trusted subject and claims.
4. Verify sender constraints if required by the token.
5. Construct an internal principal from verified data.

Never use an unverified principal to look up sensitive data or make authorization decisions.

### 8.2. Scope Queries by Principal and Tenant

Instead of fetching an object solely by ID:

~~~text
object = repository.find_by_id(request.object_id)
~~~

constrain retrieval by permission context:

~~~text
object = repository.find_accessible_object(
    object_id = request.object_id,
    tenant_id = principal.active_tenant,
    subject_id = principal.subject_id
)
~~~

This is a conceptual example. For complex sharing or assignment rules, queries must account for ACLs, memberships, or matching policies.

Authorization may be enforced in a policy layer after loading the object or pushed directly into data queries. What matters is never returning or modifying objects before authorization succeeds.

### 8.3. Check Permissions for the Exact Action

Read access does not imply update, delete, or approval rights.

| User's relation to invoice | Read | Update | Approve | Delete |
|---|---|---|---|---|
| Owner | Yes | Possibly | Not by default | Per policy |
| Shared viewer | Yes | No | No | No |
| Assigned approver | Yes | Not by default | Yes in eligible state | No |
| Tenant administrator | Per tenant policy | Per tenant policy | Per tenant policy | Per tenant policy |
| Outside tenant | No | No | No | No |

This matrix is illustrative only. Actual permissions depend on business rules and separation of duties.

### 8.4. Never Trust Client-Supplied IDs or Ownership Fields

Fields such as `owner_id`, `user_id`, `tenant_id`, `organization_id`, `created_by`, `approved_by`, and `is_admin` must never be blindly trusted from request bodies.

Normally, the server derives subject and tenant context from the verified principal and validates eligible objects and relationships itself. If business workflows permit ownership or tenant transfers, implement them as dedicated operations with explicit policies and auditing.

### 8.5. Deny by Default

If policy has no explicit allow rule, deny access.

Never treat the following as implicit allow:

- Missing ACL.
- Unresolved tenant.
- PDP timeout or missing decision.
- Object with no owner.
- Expired sharing link/grant.
- Unknown resource state.
- Missing or invalid required claim.

Define failure behavior when policy services are unavailable in advance. For sensitive data, inability to evaluate permissions must halt the operation.

### 8.6. Unpredictable IDs Are Defense-in-Depth Only

UUIDs or random IDs reduce object guessability. Yet without authorization checks, anyone obtaining an ID via emails, share links, logs, or other leaks can still access the object.

Never rely on ID secrecy as authorization. If using signed references or capability URLs, treat them as scoped, time-bounded bearer credentials protected against leakage and replay; they do not replace policy when users have identities and dynamic permissions.

## 9. Example: Invoice Reading API

### 9.1. BOLA-Vulnerable Implementation

~~~text
function get_invoice(request):
    principal = verify_jwt(request.authorization_header)

    require_scope(principal, "invoice:read")

    invoice = invoice_repository.find_by_id(request.path.invoice_id)

    if invoice is null:
        return not_found()

    return invoice
~~~

Flaw: the JWT is verified and `invoice:read` scope is checked, yet the invoice is queried solely by ID. No tenant, ownership, sharing, or assignment check runs. Alice can swap IDs to access Bob's invoice.

### 9.2. Implementation with Object-Level Authorization

~~~text
function get_invoice(request):
    principal = verify_access_token(request.authorization_header)

    require_expected_issuer(principal.issuer)
    require_expected_audience(principal.audience, "billing-api")
    require_scope(principal, "invoice:read")

    invoice = invoice_repository.find_by_id(request.path.invoice_id)

    if invoice is null:
        return not_found()

    decision = authorization_policy.evaluate(
        subject = principal,
        action = "invoice:read",
        object = invoice,
        context = {
            "active_tenant": principal.active_tenant,
            "request_time": current_time()
        }
    )

    if decision != "ALLOW":
        return access_denied_or_not_found()

    return project_invoice_fields(principal, invoice)
~~~

This flow cleanly separates:

1. Verify token and principal.
2. Check functional/scope permission.
3. Locate object.
4. Evaluate permission on the specific object.
5. Return data only after an allow decision.
6. Project only fields allowed by policy.

In large systems, queries may be filtered up front by tenant and permitted relationships to avoid loading out-of-scope data. Regardless of approach, authorization must run before data is returned or mutated.

## 10. Protecting Write Operations and Avoiding TOCTOU

### 10.1. Check Permissions Before Updating

For updates, never verify read access and assume write access follows.

~~~text
function update_invoice(request):
    principal = verify_access_token(request.authorization_header)
    require_scope(principal, "invoice:write")

    invoice = invoice_repository.find_by_id(request.path.invoice_id)

    require_authorized(
        principal,
        action = "invoice:update",
        object = invoice
    )

    allowed_changes = validate_allowed_invoice_fields(
        request.body,
        principal,
        invoice
    )

    invoice_repository.update(invoice.id, allowed_changes)
~~~

`allowed_changes` must be constructed from an allowlist of modifiable fields. Never mass-bind entire request bodies onto objects, letting clients alter `owner_id`, `tenant_id`, `approval_status`, or security-control properties.

### 10.2. TOCTOU: Permissions Can Change Between Check and Use

TOCTOU (Time-of-Check to Time-of-Use) arises when a system checks permissions at one instant, yet the object or relationship changes before the operation completes.

Example:

1. Alice has shared edit permission on a document.
2. The API checks that Alice is authorized.
3. An administrator revokes sharing permission.
4. The API proceeds to write data based on the stale check.

For sensitive mutations, minimize the gap between authorization check and mutation:

- Execute checks and updates within the same transaction where possible.
- Use version/optimistic concurrency conditions.
- Re-verify relationships or policies at commit time if necessary.
- Embed tenant/owner/ACL predicates inside conditional update statements.
- Avoid long-lived caches for revocable permissions.

~~~text
UPDATE invoices
SET status = "approved", version = version + 1
WHERE id = :invoice_id
  AND tenant_id = :active_tenant
  AND assigned_approver_id = :principal_id
  AND status = "pending"
  AND version = :expected_version
~~~

This statement is illustrative. Real policies may be more complex and require appropriate transactions. The goal is ensuring authorization and business invariants still hold at mutation time.

## 11. Frequently Overlooked Scenarios

### 11.1. List, Search, Pagination, and Aggregations

For list endpoints, constrain the dataset before computing outputs:

- Return only objects the principal is authorized to view.
- Total counts must reflect only authorized objects.
- Facets, aggregations, and statistics must not leak out-of-scope data.
- Cursor pagination must bind to the query context and policy.
- Exports must enforce identical authorization conditions as read endpoints.

Never retrieve the full dataset and merely strip unauthorized objects from the response. Doing so can leak counts, sort order, timing, or unauthorized metadata.

### 11.2. Bulk Operations

If a request carries multiple IDs:

~~~json
{
  "invoice_ids": ["inv-1", "inv-2", "inv-3"],
  "action": "archive"
}
~~~

The system must verify permission for every invoice. Define explicit semantics:

- **All-or-nothing:** if any object is unauthorized, reject the entire batch.
- **Per-item result:** return per-object outcomes without leaking excess details about unauthorized items.

Never process every ID merely because the principal holds the broad `invoice:archive` scope.

### 11.3. Nested Resources

~~~text
/organizations/{orgId}/projects/{projectId}/documents/{documentId}
~~~

Verify that the principal has rights in the organization, the project belongs to that organization, the document belongs to that project, and the principal has permission for the specific action on that document.

Never assume parent-child relationships merely because the client supplied all three IDs together.

### 11.4. Files, Images, and Static Resources

BOLA extends beyond JSON APIs: file download endpoints, object storage keys, private images, exported reports, attachments, and CDN-distributed static resources.

When an API issues signed download URLs, those URLs act as capability/bearer credentials within their designed scope and lifetime. Constrain target objects, permissions, expiration, reuse, and URL leakage. Never leave private buckets or storage objects public simply because the API verified a JWT earlier.

### 11.5. Background Jobs and Message Queues

A request may enqueue asynchronous work:

1. A user requests a report export.
2. The API verifies the JWT and creates a job.
3. A worker runs the job minutes later.
4. Meanwhile, the user's permissions or report access may have been revoked.

Jobs should record actor/tenant and authorization context for auditing, without storing raw bearer tokens unnecessarily. At execution time, workers should re-check authorization state according to task policy and execution time.

### 11.6. Multi-Tenancy

In multi-tenant systems, all object queries must bind to the tenant derived from the principal and active policy.

~~~http
GET /api/invoices?tenant_id=tenant-B
Authorization: Bearer <token-for-tenant-A>
~~~

The API must establish valid tenant context from verified principal/session or validated tenant selection, then check current membership and permissions.

Never filter solely in the UI. Enforce tenant isolation on the server and in the data access layer.

### 11.7. Admin and Support Privileges

An `admin` role may be scoped globally, to a single tenant, or to a resource group. Never assume every admin can access every object.

Determine whether the role is global or tenant-scoped, whether admin rights are tenant-bounded, whether support justification or a ticket is needed, whether step-up authentication or dual approval applies, and whether privileged access receives dedicated auditing.

Support/impersonation privileges require dedicated policies and must never obscure the true acting actor's identity.

## 12. Caching and Authorization Decisions

Caching can inadvertently leak data or permission decisions across principals.

### 12.1. Response Caching

If a cache key depends solely on URL:

~~~text
GET /api/invoices/inv-2002
~~~

a response built for Alice can be served to Bob unless the cache isolates access context.

Include subject/principal, tenant, object and action, policy/version or authorization context where needed, and response-affecting attributes in cache keys.

Never cache private responses in shared caches without strict partitioning and controls. For sensitive data, `Cache-Control: private` or `no-store` may be required depending on architecture.

### 12.2. Policy Decision Caching

When permissions are cached:

- TTL must match the rate at which memberships/ACLs can change.
- Invalidate entries on permission revocation.
- Never serve User A's decision to User B.
- Never serve Tenant A's decision to Tenant B.
- Track object and policy versions.
- Define clear fallback behavior when caches or policy services fail.

Permissions can change while a JWT remains unexpired. Thus a valid token does not guarantee a previously cached authorization decision remains valid.

## 13. Error Handling and Logging

### 13.1. HTTP `403` or `404`?

Options include:

- `403 Forbidden` to indicate the principal authenticated yet lacks permission.
- `404 Not Found` when policy requires concealing whether the object exists from unauthorized callers.

Status-code choice depends on threat model and API contract. Using `404` does not replace authorization checks. Both outcomes must guarantee no unauthorized data returns and no unauthorized side effects occur.

Ensure response bodies, sizes, timing, and metadata do not reveal whether an object exists when concealment is required.

### 13.2. Logging Authorization Events

Log request/correlation ID, verified principal ID, needed issuer or client identity, requested action, object type and controlled internal identifier, tenant context, allow/deny outcome, internal reason code, policy/version, and decision timestamp.

Never log raw JWTs, refresh tokens, private data, or full objects merely to investigate BOLA.

Logs should help detect a principal probing many object IDs, users repeatedly accessing cross-tenant objects, spikes in rejections on sensitive endpoints, ID tampering in bulk/nested routes, or anomalous data-reading patterns.

Do not conclude an attack from a single `403`/`404`; users may click broken links or access deleted data. Correlate frequency, patterns, and context.

## 14. Testing for BOLA

### 14.1. Testing Across Multiple Principals

At minimum, maintain fixtures for:

- Alice: owner of Object A.
- Bob: owner of Object B.
- Carol: viewer shared on Object A.
- Admin: administrator with defined tenant scope.
- A user from another tenant.

For each principal, test accessing their own objects, shared objects, and unauthorized objects.

BOLA cannot be evaluated with a single token and single account. Cross-principal testing is essential to catch horizontal authorization flaws.

### 14.2. Baseline Test Matrix

| Principal | Object | Action | Expected outcome |
|---|---|---|---|
| Alice | Invoice A owned by Alice | Read | Allow if policy permits. |
| Alice | Invoice B owned by Bob | Read | Deny. |
| Alice | Invoice A owned by Alice | Approve | Allow only if Alice has approval rights and eligible state. |
| Carol | Invoice A shared read-only | Read | Allow. |
| Carol | Invoice A shared read-only | Update | Deny. |
| Bob | Document A in another tenant | Download | Deny. |
| Tenant admin A | Object in Tenant A | Read | Per tenant admin policy. |
| Tenant admin A | Object in Tenant B | Delete | Deny unless explicit cross-tenant authority exists. |
| Alice | Batch containing A and B | Bulk update | Per batch semantics; never update B without authorization. |
| Alice | Nested document not belonging to specified project | Read | Deny. |

### 14.3. Testing Diverse Access Paths

- Swap IDs in path, query, headers, and body.
- Test sequential IDs, UUIDs, and random IDs.
- Test GET, POST, PATCH, PUT, DELETE, and downloads.
- Test list, search, count, aggregation, and export endpoints.
- Test bulk requests and GraphQL queries/mutations.
- Test nested resources and object storage.
- Test background jobs after permissions are revoked.
- Test the same object across multiple endpoints and services.
- Test cached responses after another user accesses the resource.
- Test unexpired tokens after tenant membership or ACL revocation.
- Test missing claims, wrong-issuer claims, or invalid tenant contexts.

### 14.4. Verifying Zero Side Effects

When authorization fails, verify no database records were updated, files deleted/uploaded, messages published, jobs queued, emails/payments/webhooks triggered, unauthorized data cached, or sensitive details leaked in error responses.

## 15. BOLA Prevention Checklist

- [ ] JWTs are verified for issuer, audience, expiration, and token type.
- [ ] Principals are built strictly from verified claims.
- [ ] Authentication is cleanly separated from object-level authorization.
- [ ] Every endpoint taking client-supplied object IDs enforces object-level checks.
- [ ] Checks cover each action distinctly: read, update, delete, approve, export, download.
- [ ] Permissions bind to tenant, ownership, ACLs, or relationships.
- [ ] Client-supplied `owner_id`, `tenant_id`, and roles are never trusted.
- [ ] UUIDs or unguessable IDs are never used as authorization substitutes.
- [ ] Deny-by-default applies whenever policy does not allow or cannot evaluate.
- [ ] List/search/count/export endpoints filter strictly within authorized scope.
- [ ] Bulk requests validate every item individually.
- [ ] Nested resources verify parent-child relationships too.
- [ ] GraphQL, files, static resources, and background jobs enforce dedicated checks.
- [ ] Caches isolate principal/tenant and invalidate on policy changes.
- [ ] TOCTOU controls protect sensitive write operations.
- [ ] Authorization auditing/logging is safe and free of raw secrets.
- [ ] Cross-principal tests cover users, tenants, roles, and relationships.
- [ ] Regression tests guard every discovered BOLA flaw.

## 16. Self-Check Questions

1. Why can a JWT with a valid signature still be used to access someone else's invoice?
2. How does authentication differ from object-level authorization?
3. How are BOLA and IDOR related?
4. How does BOLA differ from BFLA and BOPLA?
5. Why does comparing `sub` to `owner_id` fail to cover all cases?
6. Is `scope` `invoice:read` enough to allow reading every invoice? Why or why not?
7. Why can UUIDs never replace authorization?
8. Which relationships must a nested-resource API verify?
9. How do you protect list, search, pagination, and bulk operations?
10. How can TOCTOU invalidate an authorization check?
11. How can caching leak data between two principals?
12. What should be tested after tenant membership or ACLs are revoked while a JWT remains unexpired?

## 17. References

- [OWASP API Security Top 10 – API1:2023 Broken Object Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/): BOLA, object ID manipulation, impact, and mitigations.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): deny by default, validate permissions on every request, least privilege, ABAC/ReBAC, and object ID verification.
- [OWASP Insecure Direct Object Reference Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html): preventing unauthorized object access via user-controlled references.
- [CWE-639 – Authorization Bypass Through User-Controlled Key](https://cwe.mitre.org/data/definitions/639.html): accessing others' data by altering object key identifiers.
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html): semantics of registered claims such as `iss`, `sub`, `aud`, `exp`, `nbf`, and `jti`.
- [NIST SP 800-162 – Guide to Attribute Based Access Control (ABAC)](https://csrc.nist.gov/pubs/sp/800/162/upd2/final): authorization model based on subject, object, operation, and environment attributes.
