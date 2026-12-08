# Do Not Infer Permissions from Object Existence

A request calling `GET /api/invoices/inv-2048` may find invoice `inv-2048` in the database. That only proves the record exists. It does not prove the requester is allowed to read the invoice, much less edit, cancel, or download attachments for that invoice.

This is the core principle of **object-level authorization**: the system must evaluate the principal's permissions for the exact object and the exact action. Permissions must never be inferred from the fact that the object exists in the database, that the ID is valid or hard to guess, that the user is logged in, or that the UI displays a link.

For example, Alice and Bob are both valid users. Bob's invoice exists, and Alice can guess or discover its ID. The API authenticates Alice successfully, queries the invoice, and returns the data without verifying the relationship between Alice and the invoice. This is a Broken Object Level Authorization (BOLA) flaw, often referred to as IDOR in many contexts. Attackers do not need to bypass login; they exploit the API's failure to check permissions on the specific object.

## 1. Existence and Authorization Are Two Independent Questions

When handling an object, the server must answer at least two separate questions:

1. **Does the object exist and fall within the data scope the endpoint can look up?** This is a question about data and identification.
2. **Is the current principal allowed to perform the action on that object in this context?** This is a question about access policy.

An object can exist while the principal lacks permission. An object can also not exist. Both cases may be represented by the same HTTP response to prevent information disclosure, but the server-side security decision must still distinguish them when needed.

| Data State | Principal's Permission | Security Conclusion |
|---|---|---|
| Object exists | Permitted for the current action | May execute action after checking remaining conditions |
| Object exists | Not permitted | Deny action; return no data and make no changes |
| Object does not exist | No object to grant permission on | Do not execute action |
| Object exists but is soft-deleted, locked, or outside allowed state | May have read permission but not edit/delete permission | Apply policy by state and action; do not treat read permission as write permission |

The crucial point is that a database query result is not an authorization decision. A successful `findById()` merely returns data for the application to evaluate further; it does not grant permission to the caller.

### 1.1. Object Identifiers Are Not Proof of Permission

Values such as `invoiceId`, `userId`, `projectId`, `documentId`, or `tenantId` commonly appear in paths, queries, or bodies. They help the API identify which object the client wants to act on. They do not prove the caller owns that object.

Some common false assumptions:

- The ID is an unpredictable number, so users cannot access other people's objects.
- The ID is a UUID, so checking owner or tenant is unnecessary.
- The caller knows the URL or received a link, so they must be allowed to open the object.
- The object was returned in a previous list, so the caller is always allowed to edit it.
- The client sends an `ownerId` or `tenantId` matching the object, so the request is valid.
- The user has role `CUSTOMER` or `EMPLOYEE`, so they can access every object of that type.

Unpredictable IDs can reduce brute-force guessing, but they are not access control. Links can be shared, saved in browser history, recorded in logs, or leaked. Permissions can change after a list was loaded. Roles generally describe job functions, whereas object permissions also depend on ownership, tenant, state, and context.

### 1.2. Authentication Does Not Automatically Grant Access to Every Object

Authentication determines who the principal is. For example, a valid token indicates the request represents `user-42`. Authorization further determines whether `user-42` has `invoice:read` on `inv-2048`.

```text
Valid credential
        |
        v
Principal = user-42
        |
        v
Action = invoice:read
Object = inv-2048
Context = tenant, ownership, relationship, state, timestamp
        |
        v
Authorization policy
        |
        +---- ALLOW: continue processing
        |
        +---- DENY: reject request
```

Do not write logic such as `if (authenticated) return invoice;`. Being logged in only enables the system to identify the caller; permission to read the object must still be evaluated separately.

## 2. Evaluating Permissions Over Principal, Action, Object, and Context

An object authorization decision typically depends on four components:

- **Principal:** authenticated user, service account, or client.
- **Action:** specific operation such as `read`, `update`, `delete`, `approve`, `download`, or `share`.
- **Object:** the specific record or resource targeted by the request.
- **Context:** tenant, relationship to the object, business state, timestamp, authentication level, call source, or other policy attributes.

The decision can be represented as:

```text
decision = authorize(principal, action, object, context)
```

For example, an employee can view invoices for customers of their assigned store, but can download the PDF only once the invoice is issued. An accountant can update a reference code but cannot change the total amount. A tenant administrator can view objects within their own tenant but cannot access other tenants.

Therefore, permission checks should not rely solely on a generic role:

```pseudo
// Insufficient: role does not prove relationship with object
if principal.role == "CUSTOMER":
    return invoice
```

Check the policy for the exact action and object:

```pseudo
if authorization.can(principal, "invoice:read", invoice, context):
    return serializeInvoice(invoice, fieldsAllowedFor(principal, invoice))

return deny
```

### 2.1. Roles, Attributes, and Relationships

Common models can be combined:

| Model | What Is It Based On? | Example |
|---|---|---|
| RBAC (Role-Based Access Control) | Roles assigned to the principal | `ACCOUNTANT` can view invoices |
| ABAC (Attribute-Based Access Control) | Attributes of principal, object, and context | Staff view only invoices belonging to their assigned `storeId` |
| ReBAC (Relationship-Based Access Control) | Relationships between principal and object | Project members have permission to read project documents |
| ACL (Access Control List) | List of principals or groups granted permissions on an object | Alice has `read`, Bob has `read` and `update` on a specific file |

RBAC can answer who has what kind of permission, but ABAC/ReBAC/ACL are often needed to determine which objects that permission applies to. You do not have to pick a single model for the entire system; what matters is that policies are clear, testable, and enforced consistently.

### 2.2. Permissions Vary by Action

Permission to read does not mean permission to modify. Permission to modify some fields does not mean permission to modify all fields. Permission to view metadata does not mean permission to download file contents.

Example with project documents:

| Action | Example Condition |
|---|---|
| `document:read` | Project member has permission to view documents |
| `document:update` | Owner or project editor; document is not locked |
| `document:delete` | Owner or project admin; retention conditions satisfied |
| `document:share` | Has sharing permission and recipients are within allowed scope |
| `document:download` | Has content read permission and file is not download-restricted |

If you only check `canAccess(document)` without passing the action, that function easily becomes an overly broad catch-all permission. Name policies after actions or use specific permissions so readers understand exactly what is being allowed.

## 3. BOLA Example: Object Exists but Caller Cannot Read It

Suppose an API exposes the endpoint:

```http
GET /api/invoices/inv-2048
Authorization: Bearer <alice-access-token>
```

In the database, the invoice belongs to Bob:

| invoice_id | owner_id | tenant_id | status |
|---|---|---|---|
| `inv-2048` | `user-bob` | `tenant-7` | `ISSUED` |

Alice has a valid token and knows `inv-2048`. If the API queries only by ID, it will return Bob's invoice.

### 3.1. Error-Prone Implementation

```java
public Invoice getInvoice(String invoiceId) {
    return invoiceRepository.findById(invoiceId)
        .orElseThrow(() -> new NotFoundException());
}
```

This method neither takes a principal nor checks ownership, tenant, or sharing permissions. It simply returns the object if found. Even if the controller calls this method after verifying the token, the endpoint still has BOLA.

### 3.2. Handling with Permission Checks

```java
public InvoiceDto getInvoice(String invoiceId, Principal principal) {
    Invoice invoice = invoiceRepository.findById(invoiceId)
        .orElseThrow(() -> new NotFoundException());

    if (!authorization.can(principal, "invoice:read", invoice)) {
        throw new NotFoundException(); // when policy requires hiding existence
    }

    return invoiceMapper.toDto(invoice, principal);
}
```

In this example, the API checks permissions after finding the object and before serializing data. Depending on policy, the denial error can be `403` if disclosing object existence is allowed, or `404` if existence must be hidden. The mandatory requirement is never returning data before authorization succeeds.

### 3.3. Scoping Queries by Tenant or Relationship

If the system can restrict access right inside the query, take advantage of that to reduce the risk of accessing the wrong object. For example, querying invoices belonging to the principal's tenant:

```sql
SELECT invoice_id, owner_id, tenant_id, status, total
FROM invoices
WHERE invoice_id = :invoiceId
  AND tenant_id = :principalTenantId;
```

In an owner-only read scenario:

```sql
SELECT invoice_id, owner_id, tenant_id, status, total
FROM invoices
WHERE invoice_id = :invoiceId
  AND tenant_id = :principalTenantId
  AND owner_id = :principalUserId;
```

`principalTenantId` and `principalUserId` must come from the authenticated principal or a trusted security context. Never take them directly from client-sent query/body values and treat them as the permission scope.

If there are sharing permissions, tenant admin roles, or complex relationships, tenant/owner query scoping is only part of the policy. You can query the object within the tenant scope and then call a policy service to check relationships, ACLs, actions, and state. Never skip this step merely because the object is already in the tenant.

## 4. Do Not Trust Client-Declared ownerId, tenantId, or Permissions

A common flaw is allowing clients to submit fields specifying the owner:

```json
{
  "invoiceId": "inv-2048",
  "ownerId": "user-alice",
  "tenantId": "tenant-7",
  "status": "APPROVED"
}
```

These fields are untrusted input. Alice must not be able to grant herself access by sending `ownerId` set to her own user ID, nor move an object into a tenant she manages. The API must identify the principal from verified credentials and read ownership/tenant relationships from server-managed data.

When creating an object, the server should assign owner and tenant from the principal or from an authorized business workflow:

```pseudo
principal = requireAuthenticatedPrincipal(request)
targetProject = loadProject(request.projectId)
require authorization.can(principal, "project:document:create", targetProject)

document = Document(
    projectId = targetProject.id,
    tenantId = targetProject.tenantId,
    ownerId = principal.userId,
    title = validate(request.title)
)
save(document)
```

If a business flow permits creating an object on behalf of someone else, that must be a separate permission with explicit conditions and auditing. Do not let an ordinary request field silently alter the owner.

## 5. Checking Permissions on Nested Resources and Parent-Child Relationships

APIs frequently have nested routes:

```http
GET /api/projects/project-10/documents/doc-90
```

Checking only that `project-10` exists and the caller can read the project is insufficient if `doc-90` actually belongs to a different project. Conversely, looking up the document solely by `doc-90` does not prove it belongs to the project in the URL.

The API must verify the parent-child relationship:

```sql
SELECT d.document_id, d.project_id, d.title
FROM documents d
JOIN projects p ON p.project_id = d.project_id
WHERE d.document_id = :documentId
  AND p.project_id = :projectId
  AND p.tenant_id = :principalTenantId;
```

Then apply the policy for the action on the document, which may also require permissions on the project:

```pseudo
project = loadProject(projectId)
document = loadDocument(documentId)

if document.projectId != project.id:
    deny

if not authorization.can(principal, "document:read", document):
    deny

return document
```

This issue frequently arises with project/task, account/transaction, organization/member, order/item, and folder/file relationships. Every ID in the path must be bound to the proper relationship; never assume a nested URL implies permission.

## 6. Lists, Search, Pagination, and Batches Must Also Enforce Object Authorization

Object authorization does not apply only to `GET /resource/{id}`. Endpoints returning multiple objects are even easier to overlook:

- `GET /api/invoices?status=ISSUED`
- `POST /api/invoices/search`
- `POST /api/invoices/batch-read`
- `POST /api/invoices/export`

### 6.1. Filter Permissions Before Pagination

An incorrect approach is fetching the first 100 records and then filtering out objects the caller is not allowed to read. That approach can leak counts, produce sparse pages, omit valid objects on subsequent pages, or distort total counts.

Apply access conditions directly inside the query before sorting and pagination:

```sql
SELECT i.invoice_id, i.status, i.total
FROM invoices i
WHERE i.tenant_id = :principalTenantId
  AND (
      i.owner_id = :principalUserId
      OR EXISTS (
          SELECT 1
          FROM invoice_permissions p
          WHERE p.invoice_id = i.invoice_id
            AND p.principal_id = :principalId
            AND p.permission = 'READ'
      )
  )
ORDER BY i.created_at DESC
LIMIT :pageSize OFFSET :offset;
```

The condition above illustrates one specific policy. If roles or complex relationships exist, build the corresponding query or policy evaluator. Total counts, facets, statistics, and exports must apply the same permission scope; never allow a count endpoint to reveal how many objects exist outside the caller's visibility.

### 6.2. Batch Requests Must Check Each Object

For a request containing multiple IDs, do not check once whether the caller "has permission on the invoice type" and then process the whole list. Each object can have a different owner, tenant, state, or ACL.

```pseudo
for invoiceId in request.invoiceIds:
    invoice = loadInvoice(invoiceId)
    if invoice exists and authorization.can(principal, "invoice:read", invoice):
        results.add(serialize(invoice))
    else:
        results.add(policyDefinedUnavailableResult(invoiceId))
```

The API must clearly define whether batches are atomic (all succeed or fail) or partial success. Do not return details distinguishing non-existent objects from denied objects if policy requires hiding existence. For large batches, bound item count and processing time to prevent resource abuse.

## 7. Read, Edit, and Property-Level Permissions

Object authorization must be paired with property-level authorization. A principal may be allowed to read an object without being allowed to read every field; they may be allowed to edit some properties without being allowed to edit fields controlling permissions or financial state.

For example, an invoice has `invoiceId`, `customerName`, `total`, `tax`, `paymentStatus`, `approvedBy`, and `internalNote`. A customer can view the name and total amount, but must not view internal notes or modify `paymentStatus`. An accounting clerk can update a reconciliation code but cannot self-approve their own invoice.

Never bind the request body directly onto the full entity:

```java
// Mass assignment risk: request could include ownerId, tenantId, approvedBy...
BeanUtils.copyProperties(request, invoice);
```

Define allowed updatable fields and enforce policy per action:

```pseudo
invoice = loadInvoice(invoiceId)
require authorization.can(principal, "invoice:update", invoice)

if request.total exists:
    require authorization.can(principal, "invoice:change-total", invoice)
    invoice.total = validateMoney(request.total)

if request.internalNote exists:
    require authorization.can(principal, "invoice:update-internal-note", invoice)
    invoice.internalNote = validateText(request.internalNote)

save(invoice)
```

Responses must also be serialized using the list of fields the caller is permitted to read. Permission to read an object does not mean returning the entire entity or internal fields.

## 8. Object Authorization with Files, Media, and Signed URLs

An API might protect file metadata yet accidentally expose file content through object storage or a CDN. For example, an endpoint verifies that a user can view a document and then returns a download URL with an overly long lifetime or one that anyone can share.

When handling files:

- Verify permissions on object metadata and separate `download` permission if required by business logic.
- Bind file keys to authorized objects; never accept arbitrary storage paths from the client.
- If generating signed URLs, restrict lifetime, method, object key, and required permissions; never generate URLs for objects the caller is not yet authorized to download.
- Recognize that signed URLs are typically bearer capabilities: anyone holding the URL while it is valid can use it. Never write full URLs to logs or analytics.
- When permissions are revoked, consider short URL lifetimes, download proxies, or appropriate revocation mechanisms; previously issued signed URLs may remain usable until expiration depending on the provider.
- Check permissions on thumbnails, previews, exports, attachments, and metadata APIs as well.

Do not assume storing files in a private bucket is sufficient. The application must still verify that the requester has permission on the logical object referencing the file.

## 9. Hiding Object Existence and Choosing HTTP Responses

When a caller is not authorized to read an object, the API must decide whether to disclose that the object exists. This is an information-disclosure policy decision, not a substitute for authorization.

- **`403 Forbidden`:** appropriate when the system may disclose that the object exists, while the principal is not permitted to perform the action.
- **`404 Not Found`:** can be used for both non-existent objects and objects the caller is not allowed to know about, reducing resource enumeration.

For instance, with personal invoices, revealing "this invoice exists but belongs to Bob" can also expose customer relationships. The API may return the same `404` response for a non-existent ID and an ID outside Alice's permitted scope.

If choosing to conceal with `404`, apply it consistently across related endpoints: detail read, file download, history view, search, batch, export, and state-changing operations. If `GET` returns 404 while `PATCH` returns 403 or a separate check endpoint replies "owner is Bob", the API still leaks existence.

Beyond status codes, consider side channels:

- Do the response body and error code differ between an existing-but-forbidden object and a non-existent object?
- Does response time differ noticeably because one branch loads extra data or calls external services?
- Do headers, redirects, response sizes, or pagination reveal differences?
- Can search/count endpoints indicate an object exists even when the detail endpoint hides it?

Response times do not always need to be strictly identical; the goal is to avoid unnecessary, easily exploitable discrepancies. Choose the level of concealment based on object sensitivity and threat model. In controlled internal logs, keep reason codes clear enough to distinguish missing objects, out-of-scope objects, and policy errors for investigation.

## 10. Avoiding TOCTOU: Permissions Can Change Between Check and Execution

TOCTOU (Time-of-check to time-of-use) occurs when the system checks permissions at one point in time, but object state or permission relationships change before the operation actually executes.

Example:

1. Alice is a project editor, and the API verifies Alice can edit a document.
2. An administrator revokes Alice's editor permission.
3. The in-flight request continues updating the document using the cached or previously checked authorization decision.

For sensitive operations, combine permission checks and data modifications in the same transaction or use atomic conditional updates. For example, if only the current owner in a tenant can cancel an invoice in `PENDING` state:

```sql
UPDATE invoices
SET status = 'CANCELLED', updated_at = CURRENT_TIMESTAMP
WHERE invoice_id = :invoiceId
  AND tenant_id = :principalTenantId
  AND owner_id = :principalUserId
  AND status = 'PENDING';
```

Then check the updated row count. If it is 0, the API must not assume the operation succeeded; the object may not exist, the caller may be out of scope, or the state may have changed. Choose the response according to the documented disclosure policy.

For complex ACL/relationship-based policies, consider isolation levels, locks, version columns, or embedding conditions directly into the update statement. Never keep an `ALLOW` decision cached longer than policies can change without an invalidation mechanism.

## 11. Common Places Where Object Authorization Is Missed

| API Surface | Risk | Required Control |
|---|---|---|
| Detail endpoint | Swapping ID to read someone else's object | Check principal-action-object |
| Update/delete | Modifying or deleting out-of-scope objects | Authorization for action and state conditions |
| Nested resource | Child ID does not belong to parent ID in URL | Verify parent-child relationship and permissions on child |
| Search/list/count | Exposing objects, counts, or metadata via filters | Filter by permissions before pagination/aggregation |
| Batch/export | Some unauthorized IDs get processed together | Check each object; define partial/atomic semantics |
| GraphQL | Child resolver returns object inadequately checked by parent resolver | Check permissions at the resolver/service accessing the object; avoid trusting argument IDs |
| File/attachment | Metadata is protected while download URL leaks | Download permission, short-lived signed URL, bound object key |
| WebSocket/event stream | Subscription continues receiving data after permission revocation | Authenticate subscription and re-check permissions on ACL/tenant change |
| Background job | Job uses stale object ID after permission or owner changed | Capture principal/delegation; verify permissions at execution time |
| Cache | Alice's response is served to Bob | Cache keys and policies must isolate by principal/tenant; do not publicly cache private data |

### 11.1. Caches Must Not Become an Authorization Bypass

If responses are cached solely by the URL `/api/invoices/inv-2048`, Alice—who has read permission—can warm the cache. Bob or another user could then receive that cached response if the cache does not isolate identity or access scope.

For private data, use appropriate cache policies such as `private` or `no-store` where needed; if caching at the application layer, keys must include the required authorization scope and be invalidated when permissions change. Do not rely solely on `Vary: Authorization` while ignoring actual CDN/proxy configuration. Test caching across every layer, including browser, gateway, reverse proxy, and CDN.

### 11.2. Permissions in Asynchronous Jobs

A request may enqueue an export or file delivery job that runs minutes later. If permissions are checked only at job creation, they may be revoked before the job executes. Design must clearly define whose permissions the job runs under: a service account with system permissions, or the requesting user with delegated permissions. If running on behalf of a user, persist trusted principal/delegation context and re-evaluate object permissions at execution time. Never treat an arbitrary user ID in the payload as proof of authorization.

## 12. Matrix-Based Testing for Object Authorization

Tests must create multiple principals and objects with varied relationships. A single test verifying user A can read A's own object is insufficient; verify that user A cannot read B's object even when knowing the exact ID.

Example matrix for two tenants and two users:

| Principal | Object | Relationship | `read` | `update` |
|---|---|---|---|---|
| Alice / tenant A | Invoice A1 | Owner | Allow | Allow if state permits |
| Alice / tenant A | Invoice A2 | Shared read-only | Allow | Deny |
| Alice / tenant A | Invoice B1 | Belongs to tenant B | Deny | Deny |
| Bob / tenant B | Invoice B1 | Owner | Allow | Allow if state permits |
| Tenant admin A | Invoice A2 | Admin in tenant A | Per policy | Per policy |
| Tenant admin A | Invoice B1 | Different tenant | Deny | Deny |

Include the following test categories:

1. **Object exists and is permitted:** principal has the right relationship, valid action, and allowed state.
2. **Object exists but is not permitted:** use the exact ID of another user/tenant; verify no data or side effects occur.
3. **Object does not exist:** response discloses no information beyond policy.
4. **Object exists but state forbids action:** already paid, locked, soft-deleted, or awaiting approval.
5. **Invalid parent-child relationship:** child ID belongs to a different project than the parent ID in the URL.
6. **Invalid attributes:** submit `ownerId`, `tenantId`, `role`, `approvedBy`, or sensitive fields in the body.
7. **Bulk/list/search:** verify per-object filtering, total counts, pagination, aggregations, and exports.
8. **Concurrent permission changes:** revoke ACL/role while a request or job is processing.
9. **Cache/files:** verify responses, signed URLs, and files are not reused by another principal.
10. **Multiple actions:** read, update, delete, approve, share, and download each have distinct policies.

For every denied test case, verify both the response and system state: the database is unchanged, no events are emitted, no jobs are created, and no files are downloaded. An endpoint that returns `403` after already executing a side effect is still a security vulnerability.

### 12.1. Testing by Swapping Object IDs

A straightforward BOLA test can be performed as follows:

```text
1. Log in as Alice and obtain access token A.
2. Use token A to call GET /api/invoices/invoice-A.
   Expected: succeeds per policy.
3. Replace ID with invoice-B, owned by Bob, keeping token A.
   Expected: denied, returning none of Bob's data.
4. Use Bob's token B to call invoice-B.
   Expected: succeeds per policy.
5. Use token A to call PATCH/DELETE invoice-B.
   Expected: denied and data remains unchanged.
```

Do not test only with random IDs. Tests must use real objects owned by another principal to prove the API checks permissions rather than simply returning 404 because no record exists.

## 13. Logging and Monitoring Object Authorization Decisions

To detect object enumeration or cross-tenant access, security logs must supply enough context for investigation:

- Authenticated principal and principal type.
- Action and route template, without necessarily logging raw URLs containing sensitive IDs.
- Object type and internal identifier processed according to data policy.
- Verified tenant/access scope.
- `ALLOW`/`DENY` result and reason codes such as `NOT_OWNER`, `TENANT_MISMATCH`, `ACL_DENIED`, or `STATE_NOT_ALLOWED`.
- Request ID, trace ID, timestamp, client, and HTTP outcome.

Do not log access tokens, cookies, secrets, or full object data. Protect logs from tampering, limit read access, and set appropriate retention periods.

Signals that can trigger alerts:

- One principal attempts to access many consecutive object IDs with most denied.
- One client repeatedly alters `userId`, `tenantId`, `projectId`, or `invoiceId` across requests.
- Sudden spike in `403`/`404` rates on endpoints containing object IDs.
- One principal reads a large number of objects or exports data above normal baselines.
- Successful requests with unusual tenant/owner relationships or access from legacy API versions.

Alerts should be based on baselines and context. Legitimate users can encounter multiple errors when opening stale links; a burst of denials does not automatically prove an attack. Combine frequency, object type, principal, client, and action results.

## 14. Pre-Release Checklist for Object-Access Endpoints

- [ ] The endpoint clearly identifies the object type and action it provides.
- [ ] The principal is derived from verified authentication; identity is not taken from arbitrary headers/bodies.
- [ ] Every object ID in path, query, body, and nested routes is bound to the proper object/tenant.
- [ ] Permissions are checked on the principal-action-object-context tuple, not just role or object existence.
- [ ] Read, update, delete, approve, share, and download permissions are distinguished where business rules require.
- [ ] Owner, tenant, and relationships come from trusted data; clients cannot self-assign permissions via mass assignment.
- [ ] List/search/count/export queries filter objects by permissions prior to pagination and aggregation.
- [ ] Batches process each object individually with clear partial/atomic semantics.
- [ ] Child resources verify their relationship with the parent in the URL.
- [ ] Files, signed URLs, caches, GraphQL, event streams, and background jobs enforce equivalent permissions.
- [ ] `403`/`404` choices match the existence-disclosure policy and remain consistent across endpoints.
- [ ] Sensitive operations handle TOCTOU using transactions or atomic conditional updates.
- [ ] Negative tests exist using real objects from other users/tenants and confirm no side effects occur.
- [ ] Logs and alerts are sufficient to detect object enumeration, cross-tenant access, and anomalous behavior.

## 15. Principles to Remember

Object existence only means the system located data. It does not prove the caller is the owner, belongs to the right tenant, holds a shared relationship, or is permitted to perform the action. Each request must be evaluated according to the authenticated principal, specific action, specific object, and current context.

UUIDs, unpredictable URLs, hidden buttons, or a single login check do not replace object authorization. Permissions must be enforced across detail views, nested resources, lists, searches, batches, exports, files, and asynchronous flows. When concealing existence with `404`, apply it consistently and examine side channels; when permissions or state can change, avoid applying stale decisions to new operations.

A simple self-test is to keep Alice's token, swap the ID to Bob's real object, and try every critical action. If the API still returns data or causes side effects, the endpoint does not properly protect the object. This is a basic yet highly effective check for discovering BOLA in APIs.

## References

- OWASP API Security Top 10 (2023) — API1:2023 Broken Object Level Authorization.
- OWASP Authorization Cheat Sheet — deny-by-default principle and per-request permission checks.
- OWASP Insecure Direct Object Reference Prevention Cheat Sheet.
- OWASP Access Control Cheat Sheet — access control by object and action.
- RFC 9110 — HTTP Semantics: semantics of `403 Forbidden` and `404 Not Found`.
