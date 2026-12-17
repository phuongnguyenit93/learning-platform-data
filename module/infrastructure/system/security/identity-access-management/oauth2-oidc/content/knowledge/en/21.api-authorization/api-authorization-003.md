# Object-Level Authorization and Tenant Boundaries

Validating an access token only tells you that a request comes from a principal with valid credentials and that the token was issued for the appropriate API. That is not enough to allow the principal to read, modify, or delete a specific object. The resource server must also check whether the caller is authorized on the **exact object** being requested, within the right tenant and the right business context. This is object-level authorization.

If an API only checks that a user is logged in or holds a broad scope like `orders.read`, and then returns any object matching the ID in the URL, an attacker can swap the ID to access someone else's data. This vulnerability is commonly called Broken Object Level Authorization (BOLA), often described via the Insecure Direct Object Reference (IDOR) pattern. In a multi-tenant system, the same flaw can leak one tenant's data to another tenant. Therefore, tenant boundaries must be enforced across every data read and write path.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, object-level authorization complements OAuth/OIDC validation: tokens establish identity and broad authority; the resource server decides permissions on specific objects. The content applies broadly to web, mobile, and service APIs, independent of Java, Spring, or Spring Security.

## 1. From Token Validation to Object Permissions

An API request typically needs to pass through multiple layers of checks:

1. **Request authentication:** validate the access token, signature or introspection, issuer, audience, expiration, and token constraints.
2. **Principal identification:** determine the calling subject, client, or workload; do not use an ID Token in place of an access token.
3. **Functional permission check:** is the principal allowed to invoke this type of operation, such as `orders.read` or `orders.update`?
4. **Object-level check:** does the principal have permission on the specific object, such as order `ord-742`?
5. **Tenant boundary check:** does the object belong to a tenant in which the principal is currently operating and authorized to access?
6. **Business condition check:** do the object state, ownership relationship, approval workflow, limits, or timing allow the operation?

These layers complement one another. Scope does not replace object-level authorization; tenant ID does not replace object permission checks; and an object belonging to the right tenant does not mean every member of that tenant can read or modify that object.

| Layer | Question | Example |
| --- | --- | --- |
| Token validation | Is the token valid and intended for this API? | `iss`, `aud`, `exp`, signature. |
| Function-level authorization | Is the principal allowed to call this function? | `orders.read` scope. |
| Object-level authorization | Does the principal have permission on the requested object? | User is the order owner or assigned handler. |
| Tenant isolation | Is the object within a permitted tenant? | Order `tenant_id` matches the verified tenant context. |
| Business policy | Does the current state permit the action? | Only orders in `draft` status may be edited. |

## 2. How Do BOLA and IDOR Occur?

Suppose an API provides the endpoint:

```http
GET /api/orders/ord-742
Authorization: Bearer <access-token>
```

User A is permitted to view order `ord-742`. If the API only checks that the token is valid and then queries:

```sql
SELECT *
FROM orders
WHERE order_id = :order_id;
```

then user A can replace `ord-742` with the ID of user B's order. If the API returns the result without checking A's permission on that object, the API has a BOLA/IDOR flaw.

IDs do not have to be sequential integers to pose a risk. UUIDs, random strings, or unpredictable IDs only make enumeration harder; they do not replace authorization. An attacker can obtain IDs from URLs, client logs, shared data, other responses, or business inference.

Scenario example:

```mermaid
flowchart TD
    A[User A has a valid token] --> B[Sends GET /orders/ord-B]
    B --> C[API checks only token and scope]
    C --> D[Queries object by ID]
    D --> E[Returns User B's order]
    E --> F[BOLA / IDOR]
```

Similar flaws occur when updating or deleting objects, downloading attachments, viewing invoices, reading transaction histories, accessing medical records, or calling child endpoints through a parent object's ID.

## 3. Modeling Object-Level Authorization Decisions

A useful modeling approach is to base the access decision on four components:

- **Subject:** which user or workload is requesting? E.g., `user-184`.
- **Object:** which resource is being accessed? E.g., order `ord-742` belonging to tenant `tenant-red`.
- **Action:** which operation is requested? E.g., `read`, `update`, `delete`, `approve`.
- **Context:** which conditions apply? E.g., current tenant, role, assigned relationship, order status, device, or time.

The decision can be expressed as:

```text
allow = policy(subject, action, object, context)
```

The policy should deny by default if no explicit allow rule matches. Missing objects, undetermined tenants, revoked memberships, or policy service errors must never automatically fall back to allow.

Example policy evaluation:

```text
Subject: user-184
Tenant:  tenant-red
Action:  orders.update
Object:  order ord-742, tenant-red, owner=user-184, status=draft

Decision: ALLOW
Reason: subject belongs to tenant-red, owns the order,
        and the order is still editable.
```

If the same user requests to edit an order belonging to `tenant-blue`, or an order that has transitioned to `shipped` status, the outcome must be deny even if the token and scope remain valid.

## 4. Distinguishing RBAC, ABAC, and ReBAC

Object-level authorization often combines multiple policy models:

| Model | Based on | Example | Considerations |
| --- | --- | --- | --- |
| RBAC (Role-Based Access Control) | Roles assigned to a principal within a scope. | `tenant-admin` can manage tenant members. | Global roles easily grant overly broad permissions; clarify which tenant a role belongs to. |
| ABAC (Attribute-Based Access Control) | Attributes of subject, object, action, and context. | Allow editing a record only when `object.status=draft` and `subject.department=finance`. | Attributes must come from a trusted source, stay up to date, and be clearly defined. |
| ReBAC (Relationship-Based Access Control) | Relationships between principal and object. | Creator, shared recipient, or assignee has read access to a document. | Relationships must be stored and checked consistently; avoid missing relationship checks on secondary endpoints. |

For instance, an employee with an `editor` role in a tenant may edit a document if they are the owner or have been granted edit sharing. The tenant role permits performing that category of action; the relationship to the document determines which specific objects can be modified.

Choosing a single model is not required. RBAC can define baseline permissions, ABAC checks state and context, and ReBAC checks object relationships. Regardless of the model used, the final decision must be enforced server-side and be testable.

## 5. The Tenant Boundary Is a Security Boundary

In a multi-tenant system, a tenant represents an organization, customer, workspace, or data unit with an isolated access scope. The tenant boundary prevents principals belonging to one tenant from accessing another tenant's data unless explicitly approved cross-tenant permissions exist.

A user may be a member of multiple tenants. Therefore, do not assume a `sub` is always bound to a single tenant. The application needs to determine the tenant context for each request or session and verify that the principal has valid membership/roles in that tenant.

Example:

```text
Principal: user-184
Memberships:
  tenant-red:   role=editor
  tenant-blue:  role=viewer

Request context:
  active_tenant = tenant-red
  action = document.update
  object.tenant_id = tenant-red

Decision: proceed to check object relationship and status.
```

If the object belongs to `tenant-blue`, a request operating under `tenant-red` must be denied, unless there is a separate, explicit, audited cross-tenant workflow.

### Tenant Context Must Come from a Trusted Source

Do not take tenant context from an arbitrary client-supplied value and treat it as truth. Sources that may be used after verification include:

- A tenant claim in an access token issued by a trusted issuer, if the architecture issues per-tenant tokens.
- A tenant selected by the user in a session for which the server has verified membership.
- A membership/authorization record looked up from a trusted system.
- A workload identity explicitly mapped to tenants/resources by policy.

Headers such as `X-Tenant-ID`, a `tenant` query parameter, or a `tenant_id` field in a JSON request are only input data. The server must cross-check them against the verified identity and membership. If the client is permitted to select a tenant, the server must verify the user has permissions in the chosen tenant before establishing the context.

### Tokens Containing a Tenant Claim Do Not Replace All Checks

A tenant claim in an access token can help scope a token to one tenant. However, memberships and permissions can change after a token is issued. Depending on revocation requirements, the resource server may need to query current membership, use short-lived tokens, or check status via a centralized mechanism. Do not assume a stale claim always reflects current permissions.

## 6. Data Queries Must Constrain the Tenant from the Start

One way to reduce BOLA risk is to include the tenant condition directly in the query fetching the object, rather than loading the object globally and hoping a subsequent check is not forgotten.

Example read query:

```sql
SELECT order_id, tenant_id, owner_id, status, total
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :verified_tenant_id;
```

If the API also requires an ownership relationship:

```sql
SELECT order_id, tenant_id, owner_id, status, total
FROM orders
WHERE order_id = :order_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :subject_id;
```

This is an illustrative example; real policies may permit owners, shared editors, handlers, or tenant administrators. The key is that all conditions come from verified context and server-side policies, never taking permissions from client-asserted fields.

### Data Writes Must Also Include Tenant Conditions

Not only read queries need tenant filters. Updates and deletes must constrain objects by tenant and permission:

```sql
UPDATE orders
SET delivery_note = :new_note
WHERE order_id = :order_id
  AND tenant_id = :verified_tenant_id
  AND owner_id = :subject_id
  AND status = 'draft';
```

After the operation, check the number of updated records per the business contract. If no matching records are found, never run a second query without the tenant filter just to "retry". Returning 404 or 403 depends on the anti-enumeration policy and API contract.

## 7. Enforcing Tenant Constraints in the Data Model

Data design can support tenant isolation through database constraints:

- Every object has a mandatory `tenant_id`.
- Indexes support queries by `(tenant_id, object_id)`.
- Foreign keys can include the tenant to prevent parent-child relationships from crossing into another tenant.
- Unique constraints often need to include the tenant, e.g., `(tenant_id, external_reference)` rather than only `external_reference` if uniqueness is scoped per tenant.
- A membership table links principals to tenants and roles/relationships.

Example of same-tenant relationship constraints:

```sql
CREATE TABLE projects (
  tenant_id  VARCHAR(80) NOT NULL,
  project_id VARCHAR(80) NOT NULL,
  name       VARCHAR(200) NOT NULL,
  PRIMARY KEY (tenant_id, project_id)
);

CREATE TABLE tasks (
  tenant_id  VARCHAR(80) NOT NULL,
  task_id    VARCHAR(80) NOT NULL,
  project_id VARCHAR(80) NOT NULL,
  title      VARCHAR(200) NOT NULL,
  PRIMARY KEY (tenant_id, task_id),
  FOREIGN KEY (tenant_id, project_id)
    REFERENCES projects (tenant_id, project_id)
);
```

The composite foreign key prevents a task belonging to tenant A from referencing a project in tenant B. This is a data-protection layer; the API must still verify the principal is authorized to operate on that task/project.

## 8. Nested Objects and Parent-Child Relationships

An endpoint such as:

```http
GET /tenants/tenant-red/projects/proj-12/tasks/task-91
```

contains multiple IDs that the server must bind together. It is not enough to verify only that `tenant-red` is a tenant the user can access and that `task-91` exists. The server must also verify that the task belongs to project `proj-12`, that the project belongs to `tenant-red`, and that the principal has permission on the task or project per policy.

A safe query can join the parent-child relationship and tenant in the same condition:

```sql
SELECT t.task_id, t.title
FROM tasks t
JOIN projects p
  ON p.tenant_id = t.tenant_id
 AND p.project_id = t.project_id
WHERE t.tenant_id = :verified_tenant_id
  AND p.project_id = :project_id
  AND t.task_id = :task_id;
```

Even then, still check the subject's relationship to the project/task. Do not trust `project_id` or `tenant_id` sent by the client just because they appear in the URL.

Related objects such as attachments, comments, invoices, export artifacts, or audit records also need their own policies or explicit inheritance from the parent object. If inherited permissions change, define the behavior for child objects and authorization caches.

## 9. List, Search, Pagination, and Bulk Operations

BOLA does not only occur when fetching a single object by ID. List/search APIs can leak data if they lack tenant filters or filter only in the UI.

Verify these cases:

- `GET /orders` returns only objects belonging to the tenant context that the principal is allowed to read.
- Search/filters do not allow bypassing the tenant via OR conditions or client-supplied filters.
- Pagination counts, aggregates, facets, and statistics do not include data from other tenants.
- Exports/CSV/PDF include only objects the principal is permitted to view at export creation time.
- Bulk updates/deletes check permissions on each object or on the set of objects allowed by policy; do not treat permission on the first object as permission on the entire list.
- Batch endpoints do not return partial sensitive data of denied objects via error details or per-item results.

For example, a `POST /orders/bulk-cancel` request sends 50 order IDs. The server must verify whether each order belongs to the current tenant and whether the principal is allowed to cancel it in its current state. If policy requires an atomic operation, the entire batch must be rejected when any invalid object is present; if partial success is allowed, the response must report outcomes without disclosing out-of-scope objects.

## 10. Enforcing Tenant Controls Across System Layers

Tenant isolation should not depend solely on a snippet of code in a controller. Multiple layers can be combined:

1. **API boundary:** validate token, construct verified principal and tenant context.
2. **Policy layer:** evaluate subject-action-object-context, deny by default.
3. **Data access layer:** every read/write query includes a tenant predicate or goes through repositories/services enforcing isolation.
4. **Database:** row-level security (RLS), separate schemas/databases, or key/foreign-key constraints where appropriate.
5. **Cache/search/index:** tenant is included in partitions/keys/filters and every query carries a tenant constraint.
6. **Async processing:** jobs retain trusted-source principal/tenant context and re-check permissions upon execution.
7. **Observability:** audits record tenant, subject, action, object, and decision without exposing tokens or sensitive data.

### Row-Level Security as an Additional Defense Layer

Some databases support row-level security so the database itself enforces policies based on session/connection context. This can reduce the risk of application queries forgetting a tenant predicate, but must be designed carefully:

- The tenant context must be set from a verified principal, not taken directly from a request header.
- Connection pools must clear/reset session context when returning connections to prevent a previous tenant from leaking into subsequent requests.
- Do not use a database role with policy-bypass privileges for normal request paths.
- Test direct queries, stored procedures, background jobs, and administrative paths alike.
- RLS does not replace object-level authorization by owner/relationship/action.

If separate schemas or databases per tenant are used, tenant routing and credentials must still be verified. Selecting the wrong database/schema can cause data leaks similar to queries missing a filter.

## 11. Caches, Search Indexes, and Derived Data

Caches often introduce cross-tenant bugs if keys omit tenant or subject context. For example, caching solely by `order_id` can serve a result generated under tenant A's context to a request from tenant B if IDs or keys collide.

Principles:

- Cache keys should include the tenant and necessary authorization factors, e.g., `tenant_id:object_id`.
- If permissions depend on subject/role/relationship, cached results must bind to the principal or policy version; or cache only the data and re-check authorization before returning.
- When membership, ownership, or sharing changes, invalidate affected cache entries appropriately.
- Search indexes must filter by tenant server-side; do not rely on clients sending tenant filters.
- Exports, reports, thumbnails, attachment URLs, and object storage keys also require tenant/authorization checks.
- Signed URLs should have short lifetimes, specific object scope, and must not be issued before checking permissions.

Do not treat a cache hit as proof that the current user still has permission. A cache can be staler than current membership or policy.

## 12. Background Jobs, Events, and Service-to-Service

A request may enqueue a background job to export data, send email, or process an order. Because the job runs after the request finishes, it must carry trusted-source context:

- Server-verified tenant ID.
- Subject/actor or workload principal that initiated the job.
- Object IDs and requested action.
- Correlation/request ID and creation timestamp.
- Policy or authorization snapshot if business rules require it.

Do not trust a queue payload merely because the message arrived from a broker. Only authenticated workloads may publish/consume; messages require integrity and schema validation. When the job runs, consider re-checking membership, object ownership, and current state. If permissions were revoked after enqueuing, the job should not proceed with a sensitive action using stale permissions unless business policy explicitly allows it.

Service accounts must not be used as a way to bypass tenant boundaries. A service authorized to read multiple tenants must have its own service-level policy, defined data scope, and full auditing. Do not grant broad cross-tenant access to every worker merely because they run in the same cluster.

## 13. Tenant Switching and Multi-Tenant Users

Users may switch between workspaces or organizations. When switching tenants:

1. The client requests to select the tenant the user wants to operate in.
2. The server verifies current membership and tenant status.
3. The server updates the session context or executes an authorization/token flow matching the architecture.
4. All subsequent requests use the verified tenant context; do not trust a new header without verification.
5. Caches, query contexts, and background jobs must use the new tenant context in isolation.

If access tokens are issued per tenant, obtaining a new token for the selected tenant may be necessary. If a token can represent multiple tenants, the API must still determine the active tenant and verify membership on each operation per policy. Do not let browser tabs or CLI processes share mutable tenant state in a way that causes tenant A's request to execute under tenant B's context.

## 14. Administrative Permissions and Cross-Tenant Access

Some systems require support staff or platform administrators to access data across multiple tenants. This is a special privilege and should not become an implicit exception across all endpoints.

A controlled cross-tenant workflow may require:

- Dedicated support/admin roles granted through an approval process.
- Access reason or support ticket tied to the action.
- Step-up authentication for sensitive operations.
- Specific tenant/object scope and permission duration.
- Immutable or tamper-evident audit logs recording actor, assisted subject, tenant, object, action, and outcome.
- Alerts or notifications to the tenant per policy.
- Time-bound, monitored, and post-reviewed break-glass mechanisms.

Do not use a blanket `is_admin=true` flag to bypass all object/tenant checks. Administrative permissions also need policies explicitly specifying which operations and resources may be accessed.

## 15. Returning Errors Without Disclosing Out-of-Scope Objects

When an object does not exist and when an object exists but the caller lacks permission, an API may choose the same response to reduce ID enumeration. For example, returning `404 Not Found` for both cases. Some APIs choose `403 Forbidden` when indicating the caller is authenticated but lacks permission. The choice must align consistently with the threat model and API contract.

Whichever code is chosen:

- Do not return the content, name, owner, tenant, or status of a denied object.
- Do not allow error messages or validation details to disclose that an object belongs to another tenant.
- Do not return counts/aggregates from which another tenant's data can be inferred.
- Internal audits may log detailed reasons with appropriate log access controls.
- Avoid glaring response timing differences if they could be exploited to probe for objects.

Hiding IDs or returning 404 does not replace authorization. The goal is both to deny access and to minimize information leakage.

## 16. Complete Example: Reading and Updating a Document in a Workspace

A user holds the `editor` role in `tenant-red` and has been shared edit access on document `doc-17`. They send:

```http
PATCH /api/tenants/tenant-red/documents/doc-17
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "title": "New Quarterly Plan"
}
```

The server must:

1. Validate the access token intended for the Documents API.
2. Identify the subject from the verified token.
3. Verify the user is still a member of `tenant-red` and the tenant is active.
4. Load the document by both `tenant_id` and `document_id`.
5. Verify the user's sharing relationship grants `edit` permission.
6. Verify the document is not locked or transitioned to read-only state.
7. Execute the update inside a transaction with the tenant predicate still enforced.
8. Record an audit event containing subject, tenant, document, action, and result.

If the user changes the URL to `/tenants/tenant-blue/documents/doc-17`, the server checks membership and tenant boundary and denies the request. If they keep `tenant-red` but swap `doc-17` to the ID of an unshared document, the object-level policy denies it. Having a valid token and the `documents.write` scope does not bypass these two checks.

## 17. Testing Object-Level Authorization and Tenant Isolation

Testing must include both allowed and denied cases. Testing only the happy path will not catch BOLA.

| Subject | Tenant context | Object | Expected result |
| --- | --- | --- | --- |
| User A | tenant-red | Object A in tenant-red, User A is owner | Allow if action is appropriate. |
| User A | tenant-red | Object B in tenant-red, User A has no relationship/permission | Deny. |
| User A | tenant-red | Object C in tenant-blue | Deny, disclose no data. |
| User A | tenant-blue after membership verification | Object C in tenant-blue, User A has permission | Allow if action is appropriate. |
| User A | tenant-red | Non-existent object ID | Deny per chosen response policy. |
| User A | tenant-red | Object A, but state forbids update | Deny per business policy. |
| Service worker | tenant-red | Object in tenant-blue | Deny unless workload has an explicit cross-tenant grant. |

Test suites should cover:

- Swapping IDs in path, query, body, and nested resources.
- Read, create, update, delete, export, download, and bulk operations.
- List/search, count, filter, pagination, and aggregates.
- GraphQL resolvers, batch loaders, and internal endpoints.
- Tenant switching, multiple tabs, multiple processes, and caches.
- Background jobs executing after memberships or permissions change.
- Spoofed tenant headers, wrong-audience tokens, and tokens missing scopes.
- Admin/support roles and break-glass workflows.

Automated negative tests should exist for every endpoint operating on objects. Use data from at least two tenants and multiple principals to verify there are no cross-read or cross-write paths.

## 18. Implementation Checklist

- [ ] Validate access token, issuer, audience, expiration, and sender constraint before authorization.
- [ ] Separate functional scopes/roles from permissions on specific objects.
- [ ] Model decisions by subject, action, object, and context; deny by default.
- [ ] Determine tenant context from verified claims/sessions/memberships; never trust arbitrary headers or bodies.
- [ ] Verify membership and tenant status before accessing objects.
- [ ] Include `tenant_id` in all read, update, delete, and relationship queries.
- [ ] Check owner, relationship, role, and object state per policy.
- [ ] Constrain parent-child relationships and foreign keys to prevent objects linking across tenants.
- [ ] Protect list/search/count/export/bulk/GraphQL/attachments and signed URLs.
- [ ] Isolate caches, search indexes, background jobs, and messages by tenant.
- [ ] Use RLS/schema/database isolation as an additional defense layer where appropriate.
- [ ] Establish approved, scoped, and audited cross-tenant admin/break-glass workflows.
- [ ] Return consistent errors without disclosing out-of-scope objects or other tenants' data.
- [ ] Run negative BOLA/IDOR and cross-tenant tests for every object operation.
- [ ] Audit access decisions without logging access tokens or unnecessary sensitive data.

Object-level authorization ensures principals operate only on objects they are permitted to access. Tenant boundaries confine objects within the right organizational scope. When these two layers are enforced consistently across APIs, data queries, caches, background jobs, and downstream services, a valid access token will not become access to every object in the system.