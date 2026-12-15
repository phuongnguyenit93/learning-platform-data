# Resource Identifier — Identifying Resources in Authorization

> **Chapter:** Resource (supplement 2)  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** Determining **which exact resource** is being requested, which scope it belongs to, and how the system uses that identifier to make and enforce authorization decisions.

A user may be allowed to read document `doc_42` while being denied access to `doc_43`, even when both share the same data type and API. The system can only enforce that distinction if it accurately resolves the **resource identifier** and combines it with the caller's identity, action, tenant, and the resource's actual state.

An identifier allows the system to **point to an object**. Merely knowing, guessing, generating, or submitting an identifier **does not prove permission to access** that object. This is the fundamental boundary for preventing **BOLA (Broken Object Level Authorization)**, commonly known as **IDOR (Insecure Direct Object Reference)**.

After this lesson, learners can:

- Distinguish a `resource identifier` from a resource type, API path, resource attribute, and access permission.
- Choose an identifier scope suited to multi-tenant systems and verify consistency across tenant, object, and subject.
- Design APIs and data queries that accept client-supplied IDs while maintaining server-side authorization enforcement.
- Recognize flaws involving sequential IDs, UUIDs, slugs, storage paths, aliases, or child resource IDs.
- Write tests for ID swapping, tenant-boundary bypasses, accessing unowned objects, and inconsistent identifier handling.

## 1. What Is a Resource Identifier?

A **resource** is a business or technical object subject to access control: a document, invoice, report, project, user record, attachment, object-storage item, or system configuration.

A **resource identifier** is a value used by the system to **distinguish and reference a resource within a defined scope**. For example:

~~~text
resourceType = document
resourceId   = doc_42
tenantId     = tenant_acme
~~~

These three values answer different questions:

| Concept | Question | Example | Role in authorization |
|---|---|---|---|
| **Resource type** | What kind of object is this? | `document` | Selects policies for that resource group |
| **Resource identifier** | Which specific object is it? | `doc_42` | Pinpoints the exact document to authorize |
| **Resource scope** | Within what boundary is the ID valid? | `tenant_acme` | Prevents ID collisions and cross-tenant access |
| **Resource attributes** | What characteristics does the object have? | `ownerId=u17`, `locked=false` | Conditions for ABAC or object-level policies |
| **Action** | What does the caller intend to do? | `document.read`, `document.update` | Selects the specific permission to verify |
| **Subject** | Who is making the request? | `u17` | Evaluates roles, memberships, and object relationships |

An identifier does not have to be numeric. It can be a database key, UUID, ULID, slug, prefixed string, or composite key. Policy correctness depends on **the system resolving the same identifier to the same object** within the same scope.

### IDs, URLs, and Real Resources

Example:

~~~http
GET /api/tenants/tenant_acme/documents/doc_42
Authorization: Bearer <access-token>
~~~

Here:

- `/api/tenants/tenant_acme/documents/doc_42` is the **request path**.
- `doc_42` is the **document identifier** the client wants to read.
- `tenant_acme` is the **tenant requested by the client**; the server must still verify membership and the document's real tenant.
- Only the document record loaded from a trusted data source provides the attributes used for the permission decision.

**A URL only expresses an access request.** A client's ability to submit a URL must never be treated as proof of resource ownership.

## 2. Identifier Uniqueness Scope: Global or Per-Tenant?

An ID is only meaningful when its **uniqueness scope** is known.

### Globally Unique Identifier (Global ID)

If `doc_42` exists only once across the entire system, the backend can look it up by ID. However, when enforcing authorization, it must still check which tenant the document belongs to and whether the caller has permission in that tenant.

~~~text
documents
  id      = doc_42           // globally unique
  tenant  = tenant_acme
  ownerId = u17
~~~

Finding an object by `id` **does not mean** it can be returned to the caller.

### Tenant-Scoped Unique Identifier (Tenant-Scoped ID)

If different tenants can both have document number `42`, the document's full identity is the pair:

~~~text
(tenantId, documentId)

(tenant_acme, 42) ≠ (tenant_beta, 42)
~~~

The database should enforce uniqueness on the composite key, such as `UNIQUE (tenant_id, id)`. APIs and policies must also preserve that scope:

~~~text
resource identity = document + tenant_acme + 42
~~~

If only `42` is used as a cache key, ACL key, or permission-check parameter, data and permissions across tenants can get mixed up.

### Questions to Answer When Designing IDs

1. Is the ID globally unique, or unique only within a tenant, project, folder, or resource type?
2. Does the ID change when the resource is moved, renamed, transferred across tenants, or copied?
3. Can a deleted ID be reused? If so, could stale caches, old links, or old ACLs point to the wrong object?
4. Do child resources need identifiers bound to their parent resource?
5. When a user submits an ID outside their scope, will the system fail to find the object within the **permitted scope**, or find it and then deny access?

Practical recommendation: explicitly define **resource type + scope + identifier** at the API boundary, data layer, and policy engine. Even when using global IDs, always carry tenant/owner context into permission decisions.

## 3. Knowing an Identifier Does Not Mean Having Permission

Consider an invoicing application:

~~~http
GET /api/invoices/1001
GET /api/invoices/1002
GET /api/invoices/1003
~~~

If the server only checks that the caller is logged in, then looks up the invoice by ID and returns it, a user can change the number in the URL to read someone else's invoice.

This is the **BOLA/IDOR** vulnerability: the system can reference the object, **but fails to perform complete permission checks on that object**.

Replacing auto-incrementing IDs with UUIDs does not solve the root cause:

~~~http
GET /api/invoices/6ebc1a54-4cf5-45fa-8c3d-3f18a8941e8c
~~~

Hard-to-guess UUIDs may reduce enumeration opportunities, but IDs can still leak through shared links, emails, logs, search results, application errors, or referrers. Once an ID is known, the system still has to check permissions.

| Identifier form | Practical benefits | Security notes |
|---|---|---|
| Sequential numeric ID | Simple, easy to look up | Predictable; however, the main issue remains missing permission checks |
| Random UUID (e.g., UUIDv4) | Hard to guess, convenient for distributed generation | Not an authentication credential or proof of authorization |
| ULID / time-ordered ID | Easy to generate, sortable | Can reveal approximate creation time; still requires authorization |
| Slug like `annual-report` | Readable in URLs | Can be renamed, collide across tenants, provides no secrecy |
| Composite key `(tenant_id, id)` | Makes tenant boundaries explicit | Both components must be preserved in queries, caches, and decisions |
| Object storage key like `reports/2026/a.pdf` | Fits logical files and folders | A prefix or path does not prove access; must check subject and source resource |

**Distinguishing identifiers from credentials/capabilities:** A time-limited signed file-download URL can act as an **intentionally granted access capability**, because it carries cryptographic proof along with scope, action, and expiry limits. A URL containing only an ordinary ID is **not** a capability. Signed URLs must still be protected against leakage and configured with appropriate lifetimes, action limits, and revocation options.

## 4. Decisions Must Use the Correct Resource Identifier

An authorization decision can be expressed as:

~~~text
decision = evaluate(
  subject = u17,
  action  = document.update,
  resource = { type: document, id: doc_42, tenantId: tenant_acme },
  context = { membership: editor, resourceLocked: false },
  policy
)
~~~

Suppose the policy states:

- `viewer` may read documents in their active tenant.
- `editor` may read and update documents **they own** if the document is unlocked.
- `admin` may read and update documents in the tenant they administer, except locked documents.
- Suspended accounts, inactive memberships, or documents outside the tenant are denied.

Given three documents:

| Resource | Tenant | Owner | Status |
|---|---|---|---|
| `doc_42` | `tenant_acme` | `u17` | Unlocked |
| `doc_43` | `tenant_acme` | `u19` | Unlocked |
| `doc_44` | `tenant_beta` | `u17` | Unlocked |

User `u17` is an `editor` in `tenant_acme` but has **no** membership in `tenant_beta`:

| Request | Decision | Why |
|---|---|---|
| `u17` reads `doc_42` | `ALLOW` | Valid member, correct tenant |
| `u17` updates `doc_42` | `ALLOW` | Correct tenant, correct owner, unlocked |
| `u17` reads `doc_43` | `ALLOW` | Policy lets members read within the tenant |
| `u17` updates `doc_43` | `DENY` | Not the document owner |
| `u17` reads `doc_44` | `DENY` | No membership in the tenant containing the document |
| `u17` updates `doc_42` after it is locked | `DENY` | State condition changed |

The `editor` role only indicates a potential group of permissions. **The specific identifier lets the system retrieve the right owner, tenant, and status of each object** to arrive at different decisions.

### Policy Keys Must Preserve Full Scope

A permission-check call should never omit the specific resource:

~~~ts
// Insufficient context for object-level authorization:
can(user, "document.update");

// More complete:
can(user, "document.update", {
  type: "document",
  id: document.id,
  tenantId: document.tenantId,
  ownerId: document.ownerId,
  locked: document.locked
});
~~~

`tenantId`, `ownerId`, and `locked` must come from server-verified data. Never accept an arbitrary client-constructed object and treat it as the real resource.

## 5. Safe Path of a Resource Identifier from API to Database

An object read/update flow typically follows these steps:

~~~mermaid
flowchart TD
    A[Client sends tenantId and resourceId] --> B[Server authenticates subject]
    B --> C[Validate format and normalize ID]
    C --> D[Verify membership in tenant]
    D --> E[Look up resource constrained to tenant]
    E --> F{Found within allowed scope?}
    F -- No --> G[Deny or 404 per API contract]
    F -- Yes --> H[PDP evaluates role, owner, action, context]
    H --> I{ALLOW?}
    I -- No --> J[PEP denies]
    I -- Yes --> K[PEP executes on server]
    K --> L[Conditional write query or transaction if needed]
~~~

Key steps:

1. **Subject** must come from an authenticated session or token; never trust `userId` in the body.
2. **Input IDs** should be format-validated before use. Format validation only supports safe handling; it is not an authorization check.
3. **Membership** is verified for the tenant requested by the request.
4. **Resource** is queried within the corresponding tenant rather than looked up globally and accidentally exposing another tenant's data in the response.
5. **PDP** decides based on role, action, owner, status, and business constraints.
6. **PEP** enforces the outcome in the API, service, and data layers. For state-changing operations, protect conditions at write time.

An endpoint must never skip steps 4–6 simply because authentication middleware succeeded or the UI hides the edit button.

### TypeScript Service Example

The example below illustrates core responsibilities; repositories and helpers are illustrative interfaces, not built-in libraries.

~~~ts
type Role = "viewer" | "editor" | "admin";

type Membership = {
  tenantId: string;
  userId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  locked: boolean;
};

function mayUpdate(
  actorId: string,
  membership: Membership,
  document: Document
): boolean {
  if (!membership.active || membership.userId !== actorId) return false;
  if (membership.tenantId !== document.tenantId) return false;
  if (document.locked) return false;

  return membership.role === "admin" ||
    (membership.role === "editor" && document.ownerId === actorId);
}

async function updateDocument(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);
  if (actor.suspended) return http(403);

  // Both IDs from the URL represent only the requested object and scope.
  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return http(400);

  const membership = await memberships.findActive(actor.id, tenantId);
  if (!membership) return http(404);

  // Tenant condition is embedded directly in the resource lookup.
  const document = await documents.findOne({
    id: documentId,
    tenantId
  });
  if (!document) return http(404);

  if (!mayUpdate(actor.id, membership, document)) return http(403);

  const title = validateTitle(request.body.title);
  const changed = await documents.updateTitleIfAuthorized({
    tenantId,
    documentId,
    actorId: actor.id,
    title
  });

  // Repository must re-verify conditions at write time.
  return changed ? http(204) : http(409);
}
~~~

**Requirement for `updateTitleIfAuthorized`:** re-verify within the same transaction or update statement all conditions that could change: tenant, active membership, account status, role, owner, and lock state. If permissions were revoked or the document was locked after the prior check, the write must not proceed. This prevents **TOCTOU** (*time of check to time of use*) bugs.

### SQL Example Scoped to the Right Tenant and Object

Suppose the `documents` table has columns `id`, `tenant_id`, `owner_id`, `locked`, `title`; `memberships` has `tenant_id`, `user_id`, `role`, `active`; and `users` has `id`, `suspended`.

This PostgreSQL query illustrates a conditional update that succeeds only when every condition still holds at update time:

~~~sql
-- $1 = new title
-- $2 = validated tenantId from route
-- $3 = validated documentId from route
-- $4 = actorId from server-side authenticated session
UPDATE documents AS d
SET title = $1
FROM memberships AS m
JOIN users AS u ON u.id = m.user_id
WHERE d.tenant_id = $2
  AND d.id = $3
  AND m.tenant_id = d.tenant_id
  AND m.user_id = $4
  AND m.active = TRUE
  AND u.suspended = FALSE
  AND d.locked = FALSE
  AND (
    m.role = 'admin'
    OR (m.role = 'editor' AND d.owner_id = m.user_id)
  )
RETURNING d.id;
~~~

Use **parameterized queries**, never string concatenation from IDs or request contents. If zero rows are updated, the API must handle it per its contract without guessing or revealing reasons the caller is unauthorized to learn.

Queries constrained by `tenant_id` help enforce tenant isolation; if applying **row-level security (RLS)** in the database, configure trusted subject/tenant context and verify RLS covers both reads and writes. RLS is a useful defense layer, not a substitute for understanding business requirements.

## 6. Canonical Identifiers: The Same Object Must Be Interpreted Consistently

**Canonicalization** is the process of converting valid representations into a single standard form before comparison, storage, policy evaluation, or cache-key construction.

For example, a system might receive uppercase/lowercase IDs or friendly aliases:

~~~text
DOC-42
doc-42
reports-2026
reports-2026-final
~~~

If the router interprets two strings as the same document, while the authorization or cache layer treats them as two different resources, an attacker can exploit the mismatch. Therefore, define **one canonical rule** per ID type:

| Issue | Rule to establish |
|---|---|
| Case sensitivity | Are IDs case-sensitive? If not, normalize consistently across all layers |
| Unicode | Are Unicode names or slugs allowed? Choose and apply consistent normalization, such as NFC when appropriate |
| Numbers and leading zeros | Are `42` and `0042` one ID or two? Do not let the DB and middleware disagree |
| URL percent-encoding | Decode consistently at a single boundary; avoid double-decoding and router/storage discrepancies |
| Separators `/` or `..` in path keys | Separate ordinary IDs from paths; validate segments and canonical paths before lookup |
| Renamed aliases/slugs | Resolve aliases to the **internal canonical ID** before checking ACLs/permissions and writing audits |
| Wrong resource type ID | Never treat an `invoice` ID as a `document` ID; attach resource type explicitly |

**Example of mismatched parsing:** one layer checks ACLs against the literal string `file%2Fsecret`, while another layer decodes it to `file/secret` before opening the file. When two layers see two different resources, policies no longer apply to the intended object.

The practical approach is to restrict ID formats, parse and normalize with a unified mechanism, resolve to the internal identity, and use **that exact identity** for queries, permission decisions, and execution. For file paths, also verify the canonicalized path against an authorized root; never concatenate arbitrary client strings onto physical paths.

## 7. Identifiers in Hierarchical Resources

A resource can have parent and child objects:

~~~text
Tenant tenant_acme
  Project project_9
    Document doc_42
      Attachment attachment_3
~~~

API example:

~~~http
GET /tenants/tenant_acme/projects/project_9/documents/doc_42/attachments/attachment_3
~~~

Checking only that `attachment_3` exists is insufficient. The backend must verify:

- `project_9` belongs to `tenant_acme`.
- `doc_42` actually resides inside `project_9`.
- `attachment_3` actually belongs to `doc_42`.
- The caller is permitted to perform the requested action on the attachment, directly or via inheritance rules from the document/project.

Common mistake: an endpoint checks permissions on `project_9` and then fetches the attachment by global ID, letting a client swap `attachment_3` for an ID from another project and still download the file.

A safe check can verify the relationship directly in the query:

~~~sql
SELECT a.id, a.object_key, a.content_type
FROM attachments AS a
JOIN documents AS d ON d.id = a.document_id
JOIN projects AS p ON p.id = d.project_id
WHERE a.id = $1
  AND d.id = $2
  AND p.id = $3
  AND p.tenant_id = $4;
~~~

This query only verifies **resource structure and scope**; the server must still verify membership and attachment-read policy before returning the file. If IDs are only tenant-unique, every join must include the full composite key, such as `(tenant_id, id)`.

### Renaming, Moving, Copying, and Deleting

- **Renaming:** keep internal IDs stable when business rules allow; names/slugs are display attributes.
- **Moving to another project/tenant:** permissions must be re-evaluated under the new scope and relationships; do not keep old ACLs by default when ownership semantics change.
- **Copying:** copies should receive new identifiers; do not accidentally inherit sensitive permissions unless policy specifies it.
- **Soft delete/restore:** policies must consider object state; avoid treating a deleted record's ID as an active record.
- **ID reuse:** consider whether old links, caches, logs, and ACLs might mistakenly point to a new resource. For externally exposed IDs, reuse should generally be avoided.

## 8. Object-Level ACLs, RBAC, ABAC, and Resource Relationships

Some systems use per-object permission lists (**ACLs**), for example:

~~~text
resourceType   resourceId   subjectId   permission
document       doc_42       u17         read
document       doc_42       u19         update
document       doc_43       u17         read
~~~

Each ACL row is meaningful only when `resourceId` identifies a single object in its scope. If IDs are only tenant-unique, the ACL table also needs `tenantId`; if multiple resource types share IDs, constrain `resourceType` as well.

Beyond direct ACLs, **ReBAC** relationships can be used: a user can view a document because they belong to a group it was shared with or to the project containing it. Permission decisions then traverse the **resource identifier and trusted relationship edges**.

Example combining permission layers:

~~~text
ALLOW document.read when:
  subject is a valid member of the tenant containing the document
  AND (
       role has permission to read that document type
       OR subject has a read ACL on that exact document
       OR subject belongs to a group shared on that exact document
     )
  AND account is not suspended
  AND all other mandatory guardrails hold
Otherwise: DENY
~~~

Rule ordering and combining algorithms must be defined so an ACL `ALLOW` cannot accidentally override hard deny conditions like tenant boundaries. In the example above, **tenant membership and account status are mandatory prerequisites**, even if the caller holds an ACL entry.

## 9. Risks When Identifiers Appear in Other Access Paths

A policy protecting only `GET /documents/:id` is not enough if the same resource is exposed through download APIs, search, report exports, or background jobs.

| Surface | Identifier flaw | Primary mitigation |
|---|---|---|
| Detail API | Swapping `doc_42` for another user's ID still reads it | Check the exact resource and tenant on the server |
| List/search API | Returns IDs and metadata belonging to other tenants | Filter queries by allowed scope before returning results |
| Batch API | Checks permission on one ID and processes every ID in the array | Decide permissions **per object** or use a fully constrained query |
| Export/download | Checks permission on the view page but skips the download endpoint | Apply policies across all content-retrieval paths |
| Object storage | Builds file keys from client-supplied `tenantId/path` strings | Resolve the authorized file record before obtaining a trusted storage key |
| Cache/CDN | Uses only `resourceId` as the key for private content | Define keys/partitions by scope, permissions, and appropriate cache policies |
| Webhook/background job | Checked permissions at job creation, processes ID much later | Specify actor/tenant clearly and re-check permissions or state before sensitive actions |
| Audit log | Logs sensitive names, IDs, or paths visible to everyone | Restrict log read access and mask/limit sensitive fields |
| GraphQL/nested API | Child document resolver loads directly by ID, bypassing parent tenant | Re-verify resource scope in resolvers or the data-access layer |

When returning errors for out-of-scope requests, APIs may return `403 Forbidden` or `404 Not Found` depending on the API contract and existence-hiding policy. `401 Unauthorized` is generally used when valid authentication is missing. Keep behavior consistent across endpoints to avoid leaking information through error messages or behavioral differences.

### Do Not Turn Identifiers Into Overly Broad Decision Cache Keys

A decision cache key such as:

~~~text
key = userId + ":document.read"
~~~

is wrong if the user has permission on one document but not another. Cache keys and invalidation strategies must reflect all factors affecting the outcome: subject, action, resource type, resource ID, tenant, owner, policy version, membership, and relevant state. For sensitive operations, consider re-evaluating close to execution time.

## 10. Designing Tests Around Resource Identifiers

Testing only with "your own" IDs misses object-level access bugs. At minimum, create **two users, two tenants, and multiple objects with different owners**, then swap identifiers.

| Scenario | Expected outcome |
|---|---|
| Valid `viewer` reads `doc_42` in correct tenant | Allowed if policy specifies |
| `editor u17` updates `doc_42` owned by `u17` | Allowed if unlocked |
| `editor u17` swaps ID to colleague's `doc_43` in same tenant | Update denied |
| `admin` of tenant A accesses `doc_99` belonging to tenant B | Denied without leaking tenant B data |
| Same `documentId=42` exists in two tenants | Resolves the right record by `(tenantId, id)` |
| Client alters `tenantId` in URL/body | Membership and actual tenant are still verified |
| Client sends spoofed `ownerId=u17` or `role=admin` | Does not affect decisions made from server data |
| Malformed, overly long, or abnormally encoded ID | Handled safely by parsing/validation rules |
| Alias path and canonical ID refer to the same document | Same policy and scope are applied |
| Swapping `attachmentId` from another document/project | Attachment is not returned |
| Multiple IDs in one batch request, including unauthorized IDs | Unauthorized objects are neither leaked nor processed |
| Membership revoked or document locked right before write | No unauthorized modification occurs |
| Access via search/export/download/background job | Object-level checks are not bypassed |

Two complementary test layers exist:

1. **Policy unit tests:** pass `subject/action/resource/context` combinations into the decision function and verify `ALLOW`/`DENY`.
2. **API/data-layer integration tests:** swap IDs directly in requests and verify returned payloads, affected row counts, tenant isolation, cache behavior, and authorization across all endpoints.

Crucially, **do not check only the HTTP status code**: verify that out-of-scope records are **not read, modified, deleted, downloaded, or included in exports**, even when the API returns an error.

## 11. Practice Exercise: Choosing Keys and Evaluating Permissions

A system has the following data:

~~~text
Tenant A:
  document (id = 42, owner = u1, locked = false)
  document (id = 43, owner = u2, locked = false)

Tenant B:
  document (id = 42, owner = u3, locked = false)
~~~

User `u1` has the `editor` role in tenant A and **does not** belong to tenant B. An `editor` may only update documents they own; tenant members may read documents within their own tenant.

Answer the following questions:

1. If a query looks up a document using only `WHERE id = 42`, can the system reliably identify the right document?
2. When `u1` requests to update `(A, 42)`, what is the decision?
3. When `u1` swaps the ID to `43` while keeping tenant A, what is the decision?
4. When `u1` sends `tenantId=B, documentId=42`, what is the decision?
5. If `42` is replaced by a hard-to-guess UUID, can tenant and owner checks be skipped?
6. If document `(A, 42)` gets a new slug while keeping its internal ID, should ACL checks use the old slug, new slug, or internal ID?
7. An attachment is passed by a valid ID, yet actually resides under a document in tenant B. Is checking ID format and attachment existence enough?

**Suggested answers:**

1. **No.** ID `42` is unique only per tenant. You must use the pair `(tenantId, documentId)` or a key designed to guarantee uniqueness in the proper scope.
2. **`ALLOW`** if all other conditions hold: `u1` is an editor in tenant A, owns `(A,42)`, and the object is unlocked.
3. **`DENY`** for update because `(A,43)` belongs to `u2`. The different identifier points to a different owner.
4. **`DENY`** because `u1` has no membership in tenant B, even though the numeric ID is `42`.
5. **No.** UUIDs do not replace authorization.
6. **Internal canonical ID** after resolving the slug; aliases must not unintentionally create an independent permission entity.
7. **No.** You must verify the attachment → parent document → tenant chain and corresponding access permissions.

## 12. Project Application Checklist

Before shipping an endpoint that processes resource IDs, verify:

- [ ] Defined the **resource type**, uniqueness rules, and identifier **scope**.
- [ ] Validated ID formats and normalized consistently across router, policy, cache, and data layers.
- [ ] Authenticated the subject and loaded memberships/attributes from trusted server sources.
- [ ] Looked up resources scoped to the appropriate tenant/parent instead of solely by client-supplied ID.
- [ ] Evaluated the **action on the specific object**, including role, owner, ACL, status, and context.
- [ ] Enforced decisions on the server; failed closed (deny by default) on missing rights or evaluation errors.
- [ ] Re-checked mutable conditions inside writes or transactions when needed.
- [ ] Protected alternate access paths: list, search, export, download, batch, attachments, and background jobs.
- [ ] Tested ID swapping within the same tenant, tenant swapping, parent/child swapping, and permission revocation scenarios.
- [ ] Ensured logs, error messages, and caches do not leak data from out-of-scope resources.

**Key takeaway:** **A resource identifier determines “which object,” not “who has permission.”** A secure authorization decision always combines the accurately resolved identifier with **subject, action, resource attributes, tenant, and context**, and then enforces the policy on the server against that exact object.
