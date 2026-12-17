# Checking Object-Level Authorization

A user logs into an invoice management application and opens `GET /api/invoices/8101` to view their company's invoice. The application verifies the access token and returns the invoice. The user tries changing `8101` to `8102` — the ID of an invoice belonging to another company — and still receives its contents.

The system **authenticated the identity** yet failed to answer the critical question: **is this user authorized to perform the read action on invoice 8102 itself?**

That is a **Broken Object Level Authorization (BOLA)** flaw, often appearing under the name **IDOR (Insecure Direct Object Reference)** when a resource identifier is used without an accompanying appropriate authorization check. This flaw directly illustrates the **complete mediation** principle: **every time a subject accesses a protected object, it must undergo appropriate authorization control**, not only at login or when first opening a screen.

In the *Secure Design Principles* module, checking object-level authorization helps realize **least privilege, secure defaults, defense in depth, and fail-secure error handling**, identify **trust boundaries**, and reduce the attack surface right from architectural decisions. This is not merely adding an `if` statement; objects, permission scope, and **all access paths** to the object must be identified.

## 1. What Are Complete Mediation and Object-Level Authorization?

**Complete mediation** is a principle requiring that every access to a protected object be reviewed by an appropriate control mechanism. One must never infer “previously allowed” for a different action or a different object.

**Object-level authorization** is deciding **whether a specific subject is allowed to perform a specific action on a specific object in the current context**.

A decision can be expressed as:

```text
authorize(principal, action, resource, context)
    -> ALLOW | DENY | INDETERMINATE/ERROR
```

Where:

| Component | Meaning | Example |
| --- | --- | --- |
| `principal` | Verified user or workload identity | `user_57` belonging to tenant A |
| `action` | Requested action, not just API name | `invoice.read`, `invoice.update`, `invoice.approve` |
| `resource` | Actual protected object | Invoice `inv_8102`, owner/tenant, state |
| `context` | Conditions needed for the decision | Ticket open, amount limit, active window, role, organization policy |
| `decision` | Evaluated outcome | Execute only when outcome is explicitly `ALLOW` |

Two key points:

1. **Authentication differs from authorization.** A valid token only proves identity or login session under the authentication mechanism; a token does not automatically grant permission to read every record whose ID the user knows.
2. **Permission on a resource type differs from permission on a single object.** Role `invoice_reader` is not enough to view any arbitrary invoice. The specific resource, tenant, ownership, assigned relationships, and relevant business constraints must be evaluated.

### “Every Access” Does Not Mean Redoing Full Authentication on Every Line of Code

Complete mediation establishes a **security invariant**: before granting the ability to read, modify, download, or trigger side effects on an object, the authorization decision must remain valid for that action. Systems may use middleware, service policies, repository scopes, intentionally issued capabilities, or decision caches **if** those approaches preserve authorization semantics and proper lifecycles.

What is disallowed is reusing a past decision for a **different object, different action, different tenant, or changed permission state** without basis.

## 2. How Does BOLA/IDOR Happen?

An API can implement common authentication layers properly and still suffer from BOLA because it fetches objects directly by ID.

### Incorrect Example

```ts
// Intentionally flawed example: do not use in production.
app.get("/api/invoices/:id", requireLogin, async (req, res) => {
  const invoice = await invoices.findById(req.params.id);
  if (!invoice) return res.sendStatus(404);

  return res.json(invoice);
});
```

Middleware `requireLogin` only checks that the user is logged in. Query `findById` does not constrain tenant or permissions. If an authenticated attacker knows a valid ID from another company, the system may return that resource.

### Variants of the Same Flaw

- `GET /users/123/profile` returns the profile of any logged-in user.
- `PUT /projects/P/roles` lets an ordinary member modify permissions within a project.
- `POST /invoices/I/approve` requires only the `approver` role without considering tenant, amount limit, or invoice creator.
- `GET /attachments/A/download` allows downloading an attachment given its ID, even without permission on the parent document.
- `POST /reports/export` receives a list of IDs and exports all of them, checking permissions only on the first ID.
- GraphQL resolver `invoice(id: ...)` checks permissions, while nested resolver `customer.documents` reads data without scope.
- A background task takes `tenantId` from a message and loads all resources of that tenant without authenticating the request origin.

BOLA is not limited to **reading data**. Permissions to **edit, delete, clone, change owner, share, approve, download files, or execute actions** all require per-object control.

## 3. Identify Trust Boundaries Before Writing Policies

In a request, multiple components can supply information about identity and objects:

```mermaid
flowchart LR
    C[Client: untrusted ID, body, query] --> E[Edge / API Gateway]
    E --> S[Service: verified principal]
    S --> R[Repository: scoped query]
    R --> DB[(Database)]
    S --> P{Policy: actor + action + object}
    P -->|ALLOW| O[Return fields / execute action]
    P -->|DENY or error| X[Deny, no side effects]
    DB --> P
```

**Trusted data sources differ by attribute:**

| Data | Where can it come from? | What must be verified |
| --- | --- | --- |
| User ID / service identity | Server-verified session or token | Signature/session, issuer, audience, expiry, status per design |
| Active tenant | Server-managed identity and membership/delegation relationships | Whether the user is genuinely allowed to operate in the selected tenant |
| Resource ID | Path, query, body, message | Only a **lookup identifier**, not proof of permission |
| Resource owner/tenant/state | Authoritative data store | Attributes must reflect current state; avoid trusting client-sent copies |
| Roles / permissions | System authorization source | Whether permission is active for this action, scope, and time |
| Approval/ticket | Trusted business service | Whether approval status, approver, and linked resource are valid |

Never trust fields like `isAdmin`, `ownerId`, `tenantId`, or `approved` simply because they appear in a request. Clients can modify them freely. Data from queues, webhooks, or internal services also requires origin and permission verification at its own boundary; “being on the internal network” does not automatically prove access authority.

## 4. Formula for Per-Object Authorization Checks

A decision should evaluate all conditions required by the business domain:

```text
ALLOW if and only if:
  principal is verified
  AND action is granted to principal within the required scope
  AND resource falls within the principal's authorized scope
  AND business/relationship conditions remain valid
  AND no mandatory deny policy is violated

Otherwise: DENY or fail toward not granting access.
```

Multi-tenant invoice system example:

- A tenant A user with `invoice.read` may read only invoices belonging to tenant A, unless a valid sharing grant exists.
- A user with `invoice.update` may modify only invoices within permission scope and in `DRAFT` state.
- A user with `invoice.approve` must satisfy amount limits and, if required by workflow, **must not be the request creator**.
- A user with `invoice.export` may export only permitted fields, never all internal details by default.

### Reference Policy Matrix

| Principal | Object | Action | Additional conditions | Outcome |
| --- | --- | --- | --- | --- |
| Tenant A employee | Invoice A, assigned | `read` | Holds read capability | ALLOW |
| Tenant A employee | Tenant B invoice | `read` | No sharing grant | DENY |
| Tenant A employee | Invoice A, `FINALIZED` | `update` | Only drafts may be edited | DENY |
| Tenant A approver | Invoice A within limit | `approve` | Not maker, matching state | ALLOW |
| Tenant A approver | Self-created invoice | `approve` | Policy prohibits self-approval | DENY |
| Reporting service A | Tenant A invoice list | `export` | Workload identity scoped to tenant A | ALLOW within scope |
| Reporting service A | All-tenant data | `export` | Not granted multi-tenant scope | DENY |

This is an illustrative policy. Each product must define actual ownership, tenant relationships, and business rules. **Do not infer approval or export rights merely from having read access.**

## 5. End-to-End Example: Multi-Tenant Invoice Read API

### 5.1. Endpoint Security Contract

`GET /api/invoices/:invoiceId` must satisfy:

1. Only a validly authenticated identity may read private invoices.
2. The ID in the URL only helps locate the object; it grants no permission.
3. The invoice must belong to a tenant authorized for the principal **or** a separate sharing mechanism permitted by policy.
4. The principal needs `invoice.read` permission for that object.
5. The response returns only fields permitted to be viewed.
6. Any error or indeterminate permission case returns no invoice contents.

### 5.2. TypeScript Pseudocode

```ts
// Pseudocode: authn/authz/repository services must be implemented for real.
async function getInvoice(req, res) {
  const actor = requireVerifiedPrincipal(req);
  const invoiceId = parseInvoiceId(req.params.invoiceId);
  if (!invoiceId) return res.sendStatus(400);

  // Tenant context must come from a server-verified source.
  const tenant = await tenantScope.resolveForActor(
    actor, req.query.tenantId
  );
  if (!tenant) return res.sendStatus(403);

  // Data store scopes the query from the outset.
  const invoice = await invoiceRepository.findByIdInTenant(
    invoiceId, tenant.id
  );
  if (!invoice) return res.sendStatus(404);

  const decision = await authorization.evaluate({
    principal: actor,
    action: "invoice.read",
    resource: invoice,
    context: { tenantId: tenant.id }
  });

  // Only an explicit ALLOW decision grants access.
  if (decision !== "ALLOW") {
    return res.sendStatus(404); // Or 403 depending on policy.
  }

  return res.json(invoicePresenter.allowedFields(invoice, actor));
}
```

**Understanding the snippet accurately:**

- `tenantScope.resolveForActor` does not trust a client-sent `tenantId` without checking membership and tenant-switching policies. If an application has only one tenant per identity, tenant can be taken directly from the verified principal.
- `findByIdInTenant` narrows data scope, yet **does not replace** checking action permissions on the object.
- `authorization.evaluate` must use authoritative state and relationships; any decision other than `ALLOW` must not grant access.
- Returning `404` instead of `403` can reduce object-existence disclosure, but requires consistent rules. Hiding status codes cannot be treated as an authorization mechanism.
- `invoicePresenter.allowedFields` restricts returned data. Permission to read an invoice may not include permission to view internal bank accounts, fraud notes, or other sensitive fields.
- The example does not handle cross-tenant sharing grants; if required by business logic, an **explicitly authorized sharing path** must be added rather than dropping the tenant condition.

### 5.3. Scope-Constrained SQL

Query supporting tenant filtering:

```sql
SELECT id, tenant_id, status, total_amount, currency
FROM invoices
WHERE id = $1
  AND tenant_id = $2;
```

Parameters `$1`, `$2` must be bound via the driver with proper data types. `$2` must come from the verified tenant, **not** an unverified self-asserted tenant string.

Parameterized queries mitigate part of SQL injection risk. They **do not automatically solve BOLA** if a developer passes the wrong tenant or omits authorization predicates. Database privilege limits and Row-Level Security (RLS), where appropriate, can add a defense layer, yet require thorough testing of DB roles, how tenant context is passed, and bypass paths.

## 6. Complete Mediation Across Action Types

Checking permissions only on `GET` endpoints is insufficient.

| Action | Object to check | Special points to watch |
| --- | --- | --- |
| View detail | Requested record | Tenant, owner, role, grant, field visibility |
| List / search | Each item in result set or query scope | Prevent out-of-scope data leakage via list/search/pagination |
| Create | Parent container/tenant/project and created resource type | Is user allowed to create in that scope? Do not trust client-sent owner |
| Update | Object before and after mutation | `update` permission, state, editable fields, prevent arbitrary owner/tenant changes |
| Delete | Object to delete | Dedicated permission, retention rules, bound side effects |
| Share / change ACL | Object and permissions granted to recipient | Granted permissions must not exceed delegated authority |
| Approve / execute | Transaction, state, creator, limit | Separation of duties and evaluation timing |
| Export / bulk | Every object and field in export scope | Never use one valid object to authorize an entire list |
| File download / preview | File, parent document, token/capability | Block direct storage paths or overly long-lived URLs |
| Restore / copy | Source and destination, tenant/permissions at target | Avoid accidentally creating public copies or escaping scope |

**Read permission does not imply edit permission; edit permission does not imply grant permission; list permission does not imply permission to download all files.** Each action needs its own policy and enforcement point.

## 7. Listing and Searching: Control the Entire Result Set

A list API is easily overlooked because it has no `/:id`:

```ts
// Wrong: only checks that the user is logged in.
async function listInvoices(req, res) {
  requireVerifiedPrincipal(req);
  return res.json(await invoices.findAll());
}
```

A safer path is **queries scoped right at the source**:

```ts
async function listInvoices(req, res) {
  const actor = requireVerifiedPrincipal(req);
  const tenant = await tenantScope.resolveForActor(
    actor, req.query.tenantId
  );
  if (!tenant) return res.sendStatus(403);

  const permitted = await authorization.can({
    principal: actor,
    action: "invoice.list",
    resource: { type: "invoice-collection", tenantId: tenant.id }
  });
  if (permitted !== true) return res.sendStatus(403);

  const page = await invoices.findVisiblePage({
    tenantId: tenant.id,
    actor,
    pageToken: req.query.pageToken
  });

  return res.json(invoicePresenter.allowedListFields(page, actor));
}
```

`findVisiblePage` must ensure returned objects lie within the **dataset the actor is permitted to view**. Checking only collection-level `invoice.list` without filtering underlying objects still permits BOLA in responses. In models with per-object permissions, repositories or policy-backed queries must filter by matching object permissions.

**Do not filter only after paginating across all data** if doing so breaks pagination, leaks metadata/total counts, or wastes resources. Retrieval conditions and pagination must be designed around permissions.

For search indexes or caches, verify whether the index contains objects, metadata, or snippets that the principal is unauthorized to read. Search is also an **object access path**, even when data lives outside the primary database.

## 8. Nested Resources: Check Parent and Child Semantically

Consider endpoint `GET /projects/:projectId/documents/:documentId`.

A common mistake:

```ts
// Wrong: documentId is not constrained to projectId.
const project = await projects.findById(req.params.projectId);
await assertCanReadProject(actor, project);
const document = await documents.findById(req.params.documentId);
return res.json(document);
```

An attacker can pick a project they are allowed to read while supplying a `documentId` from a different project. Checking permissions on a valid project **does not prove the document belongs to that project**.

Proper design must simultaneously verify:

- The principal has permission to read this project under policy.
- The document genuinely belongs to the requested project.
- Read permission holds under the document's specific rules, even when certain documents are more restricted than the project.
- Returned fields and attachments also fall within permission scope.
- Queries/responses do not disclose out-of-scope objects via metadata, child links, or error messages.

Example relationship-constrained query:

```sql
SELECT d.id, d.project_id, d.title, d.classification
FROM documents AS d
WHERE d.id = $1
  AND d.project_id = $2
  AND d.tenant_id = $3;
```

If the document has its own ACL, check the `document.read` policy additionally after verifying the project relationship. Querying with full relationship predicates is a **risk-reduction layer**, not an automatic substitute for business authorization decisions.

## 9. Batch and Bulk Operations: Do Not Use One Check for the Whole Group

An endpoint `POST /invoices/bulk-delete` accepts an array of IDs:

```json
{
  "ids": ["inv_A_11", "inv_A_12", "inv_B_92"]
}
```

The first two invoices belong to tenant A; the last belongs to tenant B. If the service checks only the first invoice and deletes all remaining IDs, complete mediation is broken.

There are two explicit behavior models to choose from:

### 9.1. Atomic All-or-Nothing

**All objects must be permitted** before any deletion happens. If one object is unauthorized or in the wrong state, abort the entire request without modifying data.

Suitable for workflows requiring consistency or avoiding partial operations.

### 9.2. Per-Object Results

Evaluate each ID independently and execute only on authorized objects, returning per-item outcomes per the defined contract. Ensure responses **do not disclose the existence** of objects the user is not allowed to know about.

Suitable for intentionally designed bulk jobs; requires careful control over side effects, retries, idempotency, and detailed auditing.

### Atomic Pseudocode

```ts
// Pseudocode: uses transaction/locking or equivalent mechanism.
async function deleteInvoicesAtomically(actor, ids) {
  const uniqueIds = validateAndDeduplicateIds(ids);

  return database.transaction(async (tx) => {
    const invoices = await tx.invoices.findAndLockByIds(uniqueIds);

    if (invoices.length !== uniqueIds.length) {
      throw new AccessDeniedOrNotFound();
    }

    for (const invoice of invoices) {
      const allow = await policy.can({
        principal: actor,
        action: "invoice.delete",
        resource: invoice
      });
      if (allow !== true || invoice.status !== "DRAFT") {
        throw new AccessDeniedOrNotFound();
      }
    }

    await tx.invoices.deleteByExactIds(uniqueIds);
    await tx.audit.recordBulkDeletion(actor.id, uniqueIds);
  });
}
```

In real implementations, ensure `deleteByExactIds` affects only the locked/checked objects and **cannot change tenant or state between check and write**. If policy depends on systems outside the transaction, understand concurrent permission changes and define risk acceptance/control mechanisms. In distributed systems, a single database transaction cannot be assumed to span all side effects.

Limit **batch size**, resource counts, runtime, and ID ranges; bulk APIs can pose performance risks or cause accidental deletion even for authorized users.

## 10. Re-Checking When State or Permissions Change: TOCTOU

**Time-of-check to time-of-use (TOCTOU)** occurs when an “allowed” conclusion at check time **no longer holds** at use time.

Example:

1. The service reads a `DRAFT` invoice and confirms the actor may edit it.
2. Another process transitions the invoice to `FINALIZED` or revokes the actor's permissions.
3. The original request continues updating the invoice based on stale data.

This is not merely a concurrency bug. It can lead to **performing an action on an object that policy at time of use no longer permits**.

### Mitigation Approaches

- For sensitive mutations, place state checks and writes within the **same transaction or atomic conditional operation** where possible.
- Use optimistic concurrency (`version`) or locking to detect modified objects.
- Write queries with `WHERE` clauses binding exact tenant, state, and ID; verify affected row counts.
- If permissions can be revoked close to execution time, define at what time policy takes effect and re-check via appropriate mechanisms.
- For queues and external side effects, re-verify before execution, use idempotency, and design reconciliation mechanisms.

SQL example guarding **state conditions** at update time:

```sql
UPDATE invoices
SET description = $4,
    version = version + 1
WHERE id = $1
  AND tenant_id = $2
  AND status = 'DRAFT'
  AND version = $3
RETURNING id, tenant_id, status, version;
```

If no row is returned, handle according to policy rather than retrying with a less restrictive query. **This query does not replace actor/action authorization**; business permission predicates must still be verified at the appropriate enforcement point. When policies depend on external relationships/roles outside the DB, design clear consistency and decision-lifetime guarantees.

## 11. Caching and Authorization Decisions: When May They Be Reused?

If every access calls a policy service without caching, latency can rise. Yet poor caching can allow stale permissions to remain effective post-revocation.

**Wrong:** caching `isAllowed[userId] = true` and applying it to every object.

**Also wrong:** caching an `ALLOW` decision for `invoice.read` and reusing it for `invoice.delete` or for another tenant.

A cached decision must bind at least to the attributes affecting its outcome:

```text
principal identity / session scope
+ action
+ resource identity and scope
+ policy version / role version or relevant attributes
+ state, grant, tenant, and lifetime conditions
+ appropriate TTL / invalidation mechanism
```

Not every system needs all these fields in one cache key. What matters is **not omitting any attribute that could change the decision** without an equivalent control. If policies on object state change frequently, short caches or direct evaluation may fit better.

### Scenarios to Account For

| Change | Cache risk | Design direction |
| --- | --- | --- |
| User loses a role | Old `ALLOW` still usable | Invalidation/version/TTL matching revocation requirements |
| Object moves tenant | Old decision applies to wrong tenant | Bind resource/tenant to decision; handle owner changes |
| Sharing grant expires | Link remains readable | Check expiry at use time; TTL must not exceed valid lifetime |
| Document sensitivity label changes | Old field-read permissions remain active | Re-evaluate classification or attach metadata version |
| Session revoked | Per-user cache ignores session state | Bind exact identity/session context and revocation mechanism |
| Policy service timeout | Using overly stale `ALLOW` without policy | Set explicit stale limits and fail securely for sensitive actions |

Complete mediation **does not forbid caching**; it forbids using decisions no longer bound to the right object, action, or permission conditions. Financial operations or privilege changes generally require stricter freshness standards than low-sensitivity reads.

## 12. Bypass Paths Outside Normal HTTP

Even when the main API checks object-level authorization, systems can still leak via secondary paths.

### 12.1. GraphQL and Nested Resolvers

A root resolver verifies `project.read`, yet `project.documents` returns all child documents, including private ones. Every resolver or data access function must preserve per-object permission scope; DataLoader/cache keys must also never share data across unauthorized principals.

### 12.2. Background Jobs and Message Queues

A worker receives `invoiceId` in a payload; without verifying the producer and task permissions, simply crafting a message with another ID suffices to process unauthorized data. Workers can use workload identities and authorized task privileges, but must have an **explicit delegation contract**: who may initiate jobs, which resources/scope may be processed, and what happens if permissions change.

### 12.3. Object Storage, CDN, and Signed URLs

An API returns a URL only after checking permissions, yet a public bucket or overly long-lived URL allows unauthorized users to download files. A signed URL is a bearer capability: anyone holding the URL can use it within its lifetime and scope. Choose lifetimes, permissions, transport, log/referrer leakage defenses, and revocation mechanisms proportional to data sensitivity.

### 12.4. Search, Analytics, and Exports

A search index may hold snapshot data from when an object was still shared. Report exports may aggregate data across multiple tenants; generated CSVs or PDFs might land in a shared bucket. Both **permission to generate an export** and **permission to access the generated export** must be evaluated.

### 12.5. Admin, Support Impersonation, and Break-Glass

Administrators may need broad operational privileges, yet not every admin should automatically have permission to read all user data. Distinguish **infrastructure administration privileges** from **content access privileges**; design support access around scope/tickets/lifetimes, auditing, and approval where needed. Never use debug paths or shared untraceable accounts to bypass policy.

**Secondary paths diagram:**

```mermaid
flowchart TD
    U[Client] --> API[HTTP API with authz checks]
    API --> DB[(Database)]
    API --> Q[Queue]
    Q --> W[Worker]
    W --> DB
    API --> S[Object storage]
    CDN[CDN / cache] --> S
    SEARCH[Search / Analytics] --> DB
    ADMIN[Admin / script] --> DB
```

Any arrow pointing to the DB or storage is an **access path requiring modeling**. Checking at the HTTP API cannot be assumed to protect paths that do not pass through it.

## 13. Defense in Depth at the Data Layer

Business-level complete mediation is typically designed in services or policy engines. However, the data layer can limit blast radius if an endpoint omits a permission check.

### Least-Privilege DB Roles

- Use separate roles for read APIs, write APIs, workers, and reporting jobs where appropriate.
- Avoid superusers or accounts able to read every tenant purely for development convenience.
- Restrict tables/schemas, `SELECT`/`INSERT`/`UPDATE`/`DELETE` operations, and object storage IAM by role.
- Use parameterized queries, constraints, and transactions to reduce accompanying flaws.

### Row-Level Security (RLS) Where Appropriate

In PostgreSQL, RLS can add per-row tenant predicates. This is an **additional defense layer**, not a reason to omit business authorization in services.

Directional example:

```sql
ALTER TABLE invoices ENABLE ROW LEVEL SECURITY;
ALTER TABLE invoices FORCE ROW LEVEL SECURITY;

CREATE POLICY invoice_tenant_select ON invoices
FOR SELECT
USING (
  tenant_id::text = current_setting('app.tenant_id', true)
);
```

The policy above covers only `SELECT` and assumes the application reliably sets `app.tenant_id` strictly within transaction scope. A missing value fails to match any tenant in the comparison above. In practice, you must:

- Use a DB role constrained by RLS; avoid superuser or `BYPASSRLS` roles for normal traffic. Understand nuances around table owners and `FORCE ROW LEVEL SECURITY`.
- Set tenant context based on verified identity, never directly from client-sent headers.
- Inspect connection pooling and session/transaction context storage so tenants never leak from prior requests.
- Define appropriate policies for `INSERT`, `UPDATE`, and `DELETE` using `USING`/`WITH CHECK` where needed.
- Test paths used by migrations, analytics, admin, workers, and operational tools.

If the application itself is compromised and allowed to set arbitrary tenant contexts, policies relying on application-provided context may not stop an attacker who already controls the application. Hence credential, network, and privilege limits across layers remain essential.

## 14. Maintaining a Single Decision Point Without Creating Bypasses

A solid architecture typically has:

- **Policy Decision Point (PDP):** evaluates `principal + action + resource + context` and returns a decision.
- **Policy Enforcement Point (PEP):** enforces checking and applying the result before returning data or causing side effects.
- **Attribute sources:** identity, roles, owners, tenant, resource state, grant lifetimes.

A shared policy engine can prevent drift across handlers, yet **every path to the resource must enforce the policy**. Having only one API call the PDP while other APIs or workers call repositories directly with broad credentials is insufficient.

### Reference Architecture

```mermaid
flowchart LR
    A[API / GraphQL PEP] --> P[PDP / Authorization policy]
    W[Worker PEP] --> P
    AD[Admin tool PEP] --> P
    P --> I[Trusted identity and roles]
    P --> M[Resource metadata / grants]
    A --> D[(Data with least privilege)]
    W --> D
    AD --> D
```

**Centralizing logic** does not mean **removing protections at the point of use**. Design should reduce copy/pasted authorization code while keeping valuable independent guards, such as DB/IAM restrictions when a handler fails.

When the PDP is unresponsive, PEPs must act according to fail-secure policy. Even if the application caches decisions or has fallbacks, never silently turn `INDETERMINATE` into `ALLOW` for operations requiring authorization.

## 15. When to Re-Check and When Not to Reuse Decisions?

These questions prevent mechanical misunderstandings of complete mediation:

| Scenario | Can an old decision be reused? |
| --- | --- |
| Same request reading the exact object, action, and stable policy snapshot | Yes, if design proves scope and freshness remain valid |
| New request reading a different object | Never infer from the previous object; decide on the new object |
| Read succeeded, then switching to delete | No; delete requires its own permission |
| Transaction approved, executed many minutes later | Must define approval validity and check state/scope at execution step |
| Sharing grant expired | No; expiration must be enforced at use time |
| Object changed owner or tenant | Must re-evaluate permissions against new state |
| Permission revoked while a job is queued | Job cancellation/revocation rules must be defined and enforced |
| Opening an already-issued temporary download URL | Access depends on capability token, lifetime, and designed revocation policy |

Remember: **right object, right action, right point of validity** — not necessarily a network call to the PDP every single time a value is read.

## 16. Object-Level Authorization Test Matrix

A system having only “valid user returns 200” tests easily misses BOLA. **Negative tests per object and per access path** are needed.

| Scenario | Expected outcome |
| --- | --- |
| User A reads invoice A which A is authorized for | ALLOW, returning only permitted fields |
| User A knows invoice ID belonging to tenant B | Returns no data for B |
| User A has read role but no relationship to private object | DENY if policy requires relationship |
| User A can read, tries to edit/delete same object | DENY if lacking corresponding action |
| Approver tries to approve self-created invoice | DENY under SoD policy |
| Object ID exists, but parent `projectId` is wrong | Returns no out-of-scope object or metadata |
| Bulk has two valid IDs and one unauthorized ID | Per contract: fail all or execute only valid IDs, never touch unauthorized object |
| List/search API contains other tenant's objects | Results, counts, and snippets disclose no unauthorized objects |
| GraphQL nested resolver accesses private child object | Must check child permissions, not inherit blindly from parent |
| Worker receives message with self-asserted tenant/object | Does not execute without valid delegation |
| Signed URL expired/revoked | No longer grants access per capability policy |
| Policy service timeout or missing mandatory context | Grants no new access |
| Stale cached decision when role is revoked | Does not extend permission beyond designed revocation bound |
| Object state changes right before UPDATE | Conditional update does not mutate out-of-policy object |
| Read-only DB role tries delete command | Rejected by DB |
| Object in another environment/tenant shares same ID | Does not collide in cache or query scope |

### Illustrative Given–When–Then

```gherkin
Scenario: Knowing an invoice ID does not allow cross-tenant reading
  Given user A in tenant A is logged in
  And invoice B belongs to tenant B
  When A requests GET /api/invoices/{B-id}
  Then the system does not return invoice B's contents
  And no copy of B's data is generated outside permission scope

Scenario: Read permission does not become delete permission
  Given A has invoice.read on invoice I
  And A lacks invoice.delete on I
  When A calls the API to delete I
  Then the system denies the request
  And I remains intact

Scenario: Nested resource must belong to the right parent
  Given A has permission to read project P1
  And document D2 belongs to project P2 which A cannot access
  When A calls GET /projects/P1/documents/D2
  Then the system returns neither contents nor forbidden metadata of D2

Scenario: Permission changes while waiting in queue
  Given a job was created when A had permission on invoice I
  And required permission was revoked before job execution
  When the worker checks execution conditions against active policy
  Then the worker does not perform the prohibited operation
  And the failure is recorded appropriately

Scenario: Lack of explicit decision is not permission
  Given the policy service cannot verify invoice.export permission
  When A submits a request to export invoice I
  Then the system does not export I
  And no data download URL is issued
```

Tests must verify **post-request state**, not just status codes. An API returning `403` after already writing data or enqueueing an unauthorized job still violates complete mediation.

## 17. Pre-Deployment Assessment: Does the New API Architecture Have Enough Mediation?

Suppose the product team wants to add `POST /api/invoices/export`, accepting a list of invoices and generating a CSV file downloadable via object storage.

A review should walk through these questions:

1. **Objects:** which distinct assets are individual invoices, the invoice set, data fields, generated CSV file, and download URL?
2. **Subjects:** which identities are the user requesting export, the job-creating service, and the data-loading worker?
3. **Permissions:** does the user have `invoice.export` on each invoice? Can read rights be converted into data export?
4. **Context:** where are tenant, quantity limits, data sensitivity, sharing lifetimes, and approvals (when needed) checked?
5. **Enforcement points:** do HTTP API, worker, SQL queries, and storage/capability URLs share the same authorization contract?
6. **Bypass paths:** are there legacy APIs, GraphQL, crons, operational tools, or direct object URLs skipping checks?
7. **Consistency:** what policy handles permission or object-state changes while a job is queued?
8. **Fail securely:** do missing identity, policy timeout, or unclear job status deny safely?
9. **Defense in depth:** are worker and bucket IAM least-privilege? Are auditing and export file lifetimes appropriate?
10. **Evidence:** which tests prove unauthorized objects cannot be exported, including via batches, workers, caches, and old URLs?

### A Short ADR

```text
Decision: Export invoices with object-level authorization

Security invariant:
  No principal may export invoices or fields outside authorized
  scope at execution time under the selected policy.

Design:
  - API authenticates user and checks permission to create export request.
  - Query/job retains controlled object set and scope.
  - Worker verifies active delegation/state before exporting.
  - Data access uses only required role/scope.
  - Exported object resides in private storage; download URL is scoped with TTL.
  - When policy cannot be verified, create no file and issue no link.
  - Audit by actor, job, resource scope, and outcome.

Tests:
  Right tenant, wrong tenant, mixed batch, revoked role,
  policy timeout, expired URL, duplicate export, nested attachment.
```

The decision document must clarify **when permission validity is evaluated** for asynchronous tasks, revocation mechanisms, and limitations once data has already been exported into a separate file. Never claim “revoking source permissions also revokes every downloaded export”; data that has already left the system may be unrecoverable.

## 18. Common Mistakes

**“The gateway already checked the JWT, so no API authorization is needed.”** A valid JWT does not prove permission on each object. Gateways typically do not know owner, tenant, or resource state.

**“Just using random UUIDs prevents IDOR.”** Hard-to-guess IDs reduce enumeration risk, yet can still leak. Identifiers are not permissions unless explicitly designed and protected as bearer capabilities.

**“Having an admin role grants access to every object.”** Admin privileges may be bounded by tenant, project, function, or purpose. Never automatically open read access to all customer content.

**“Verified parent means access to all children.”** Child documents may belong to another parent or have stricter ACLs. Relationships and child policies must be checked.

**“Checked the first ID, so the rest of the batch is valid too.”** Bulk operations must verify all objects before impact, or handle each object under a strict contract.

**“Caching `ALLOW` eliminates the need to re-check.”** Caches unbound to object, action, version, or expiry can widen privileges, especially post-revocation.

**“The UI has no edit button, so users cannot edit.”** Manual requests, secondary APIs, workers, or SDKs can still call endpoints. Controls must exist on the backend and data paths.

**“Internal services or background jobs are always trusted.”** Workload identities and messages can be abused. Internal paths need task-appropriate delegation contracts and IAM/DB restrictions.

**“Returning 404 handles authorization.”** Status codes represent responses; preventing unauthorized reads/mutations must happen before any side effects, regardless of the status code chosen.

## 19. Practical Scenarios

### Scenario A — Swapping Invoice ID

A user allowed to view invoice `I-100` tries changing the URL to `I-101`. The API checks only the token. Describe the root cause and where checks must be added.

*Hint:* resource ID is untrusted input. Fetch objects within verified tenant scope, check `invoice.read` on the object, restrict fields, and test related download/export paths.

### Scenario B — Folder and File Permissions

A user has read permission on folder `F1`. The API accepts both `folderId` and `fileId`, checks folder permission, and fetches the file solely by ID.

*Hint:* verify the file belongs to that folder, owner/tenant, and check file ACL; never use permission on a valid parent to read a file under a different parent.

### Scenario C — Transaction Approval

An employee has the `approver` role and belongs to tenant A. They call the API to approve a request from tenant B or a request they created themselves.

*Hint:* check action per object, amount limits, tenant, state, separation of duties conditions, and consistency at approval time; never rely on role alone.

### Scenario D — Exporting by ID List

An API accepts 100 invoice IDs, 99 from tenant A and one from tenant B. The service checks only the first invoice and writes a CSV to a shared bucket.

*Hint:* protect object selection, background job, query, export creation, and URL issuance. Pick a clear all-or-nothing or per-item contract without disclosing unauthorized objects.

### Scenario E — Cache Persisting Post-Revocation

An administrator revokes A's `project.read` permission, yet A can still download documents from the CDN via a cached old URL.

*Hint:* identify cache types, cache keys, TTL, signed URLs, and revocation capability. Access to copies must fall under data lifecycle policies.

### Scenario F — Database RLS

An application has RLS on `app.tenant_id`. A developer runs background workers with DB admin privileges and lets the worker take tenant directly from an unverified message.

*Hint:* check whether the DB role can bypass RLS, whether tenant context origin is trusted, and whether the worker has least-privilege permissions for its task. RLS does not automatically replace business authorization.

## 20. Complete Mediation Review Checklist

1. Have all protected objects been identified, including attachments, exports, caches, indexes, and object storage?
2. Does each action—**read/list/create/update/delete/share/approve/export**—have its own policy where needed?
3. Does the API distinguish authenticated identity from permission on a **specific object**?
4. Are tenant, owner, project, parent, and object state retrieved from trusted sources?
5. Do queries and policies deny wrong-tenant or wrong-relationship objects even when an attacker knows the ID?
6. Do nested resources check belonging to the right parent and any dedicated ACLs?
7. Can lists/searches, counts, or snippets disclose out-of-scope objects?
8. Do batch APIs check every object and define explicit atomic/partial behavior?
9. When permissions or states change between check and write, are appropriate transactions/versions/re-checks used?
10. Are authorization decision caches bound properly to principal, action, object, policy version, and validity lifetime?
11. Do workers, GraphQL, admin tools, queues, direct storage, CDNs, and exports have any bypass paths?
12. Are DB/IAM/workload roles constrained to limit impact when a service has a bug?
13. When policy fails, context is missing, or permissions are revoked, does the system **grant no additional access**?
14. Do audit logs capture actor, action, resource, decision, and correlation ID without leaking tokens/sensitive data?
15. Do tests cover other users' objects, other tenants, nested/bulk, concurrency, caches, and asynchronous jobs?
16. For denied operations, do tests verify **no side effects occurred** in DB, queues, storage, and external systems?

## Key Takeaways

- **Complete mediation:** every object access path must preserve the validity of authorization decisions; never reuse past decisions for different objects/actions/contexts.
- **BOLA/IDOR:** legitimate users can still read or modify unauthorized objects if the server trusts IDs or login tokens without per-object authorization checks.
- **Object-level authorization** must evaluate **principal + action + resource + context** from trusted sources, proceeding only when the decision is `ALLOW`.
- Protect not only detail APIs, but also **lists, nested objects, bulk operations, GraphQL, workers, caches, CDNs, exports, and storage**.
- Combine **least privilege, default deny, transactions/state checks, and data-layer defenses** to prevent vulnerabilities and limit damage.

When reviewing a new feature, ask: **“If a logged-in user swaps the ID for any other object's ID, or goes through another API/worker, where does the system prove permission on that exact object?”** The answer must point to **enforcement points and test evidence**, rather than stopping at “we have login middleware.”
