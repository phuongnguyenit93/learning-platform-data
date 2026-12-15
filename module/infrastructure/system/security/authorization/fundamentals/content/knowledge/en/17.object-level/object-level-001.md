# Object-level authorization — Authorization on Each Resource Object

> **Chapter:** Object-level  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Focus:** After identifying who is requesting an action, the system must verify whether that principal **is authorized for the exact requested object** — not merely check the function type, role, or login state.

An employee is allowed to view documents in the system. They access `GET /tenants/t1/documents/doc-42` and receive a document shared with their team. They then change the path to `/documents/doc-43`, which is a colleague's private document. If the server only checks "logged in" or "has `document.read` permission" and still returns the content of `doc-43`, the system suffers from an **object-level authorization** flaw.

A caller may be allowed to **use the document-reading function**, yet not necessarily be allowed to **read a specific document**. That is the core distinction of **Object-level authorization**.

In the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module, this topic brings together the four components **subject, action, resource, context**, RBAC/ABAC practice, per-object and per-tenant permissions, server-side enforcement, policy management, auditing, and testing for vulnerabilities such as **Broken Object Level Authorization (BOLA)** and **Insecure Direct Object Reference (IDOR)**.

After this lesson, learners can:

- Distinguish **function-level authorization** from **object-level authorization**.
- Understand why predictable IDs, UUIDs, "hard-to-find" URLs, or hiding UI buttons do not replace authorization checks.
- Design policies combining roles, owner, shared relationships, tenant, project, resource state, and action.
- Enforce server-side checks for **read, update, delete, list/search, batch, file download, and background jobs**.
- Build conditional SQL queries, accurately define data boundaries, and reduce TOCTOU risk.
- Write tests that tamper with IDs, tenants, and parent–child relationships to detect BOLA/IDOR.

## 1. What is object-level authorization?

**Object-level authorization** is the verification of a subject's permission for **a specific record or resource object** before the system reads, modifies, deletes, shares, or performs an action involving that object.

General formulation:

~~~text
decision = authorize(subject, action, resourceObject, context, policy)
~~~

Where:

| Component | Example | Question to answer |
|---|---|---|
| **Subject** | User `u17`, service `export-worker` | Which user or service is making the request? |
| **Action** | `document.readContent`, `document.updateTitle` | What business action is being requested? |
| **Resource object** | Document `doc-42` | Which exact object? Who owns it, and which project and tenant does it belong to? |
| **Context** | Membership, lock state, timestamp | What conditions apply? |
| **Policy** | Editor edits their own draft | Which rule determines permission? |
| **Decision** | `PERMIT` / `DENY` | Is the action allowed to proceed? |

Object-level authorization does not mean every permission must be granted per individual ID. A role-based policy might allow a manager to view every document in **an assigned project**. However, at enforcement time, the server still needs to determine **whether the requested object actually lies within that project's scope**.

### Function-level vs. object-level

| Check | Example | What remains unproven |
|---|---|---|
| **Function-level** | User has `document.readContent` | Are they allowed to read `doc-43`? |
| **Object-level** | User is allowed to read `doc-43` via owner/share/project/tenant | Are they allowed to delete `doc-43`? |
| **Action + object + context** | User receives `PERMIT` to read `doc-43` under current policy | Is access still valid after the share is revoked? |

To be secure, **both function and object must be evaluated**; having permission to read a document does not automatically grant permission to delete or share that document.

## 2. BOLA and IDOR: Same Risk Direction, Different Framing

**Broken Object Level Authorization (BOLA)** is the condition where an application fails to sufficiently check permissions for the object an API is processing. A caller can swap in another valid identifier to read or manipulate someone else's data.

**Insecure Direct Object Reference (IDOR)** typically describes the specific manifestation: an application allows direct references to an object by ID, key, filename, or path without appropriate access control. IDOR is widely used to refer to BOLA cases based on tampering with IDs.

Example:

~~~http
GET /api/tenants/t1/documents/doc-42
Authorization: Bearer <valid-token>
~~~

User `u17` is allowed to view `doc-42`. If they change it to:

~~~http
GET /api/tenants/t1/documents/doc-43
Authorization: Bearer <valid-token>
~~~

and the server returns the private content of `doc-43` owned by `u18`, a BOLA/IDOR vulnerability is likely present.

**The mere presence of an ID in a URL is not a vulnerability.** Referencing objects is a normal API requirement. The vulnerability occurs when **permissions on that object are not properly checked**.

### Switching to UUIDs Does Not Fix BOLA

Changing `doc-42` to a random UUID may make it harder to guess, but a caller can still obtain IDs from links, logs, browsing history, UI elements, or accidental sharing. Once the ID is known, the server must enforce authorization on that ID.

~~~text
Insecure:
  "The ID is secret, so anyone who has the ID may read it"

More secure:
  "The ID identifies the object; the policy decides whether the caller may read it"
~~~

Signed keys or temporary access tokens are also a **separate** authorization mechanism that requires explicit design for expiration, scope, leakage, and revocation; one must not mistake every UUID for an automatic secret.

## 3. Running Example: Documents Across Two Tenants

Suppose a collaboration platform has:

~~~text
Tenant t1:
  u17 = editor, active
  u18 = viewer, active
  u19 = reviewer, active

Tenant t2:
  u17 = viewer, active
  u20 = editor, active

Documents:
  doc-42: tenant=t1, owner=u17, visibility=private, status=draft, locked=false
  doc-43: tenant=t1, owner=u18, visibility=private, status=draft, locked=false
  doc-44: tenant=t1, owner=u18, visibility=team,    status=draft, locked=false
  doc-45: tenant=t1, owner=u17, visibility=team,    status=submitted, locked=true
  doc-46: tenant=t2, owner=u20, visibility=team,    status=draft, locked=false

Object shares:
  doc-43 -> u17: document.readContent
~~~

Illustrative policy:

- All authenticated access requires **active membership in the document's tenant**.
- `document.readContent` can receive `PERMIT` if the document is shared with `team` visibility, or the user is the owner, or there is a direct read share grant on that exact document.
- `document.updateContent` is granted only to the `editor` role, if the user is the owner and the document is an unlocked draft.
- `document.delete` is granted only through a dedicated policy; **never inferred from update**.
- For share grants, the system must verify **action, subject, resource ID, tenant, and validity**.

Matrix:

| Request | Decision | Explanation |
|---|---|---|
| `u17` reads `doc-42` | `PERMIT` | Owner of that exact document |
| `u17` reads `doc-43` | `PERMIT` | Has direct read share grant on `doc-43` |
| `u17` updates `doc-43` | `DENY` | Share only grants read; not the owner |
| `u17` reads `doc-44` | `PERMIT` | `team` document in t1 |
| `u17` updates `doc-44` | `DENY` | Not the owner |
| `u17` updates `doc-42` | `PERMIT` | Editor in t1, owner, draft, unlocked |
| `u17` updates `doc-45` | `DENY` | Document is submitted and locked |
| `u17` reads `doc-46` | `PERMIT` | Has viewer membership in t2 and team document |
| `u17` updates `doc-46` | `DENY` | Only a viewer in t2; not the owner |
| `u18` reads `doc-42` | `DENY` | Not owner, no share, private document |
| `u17` deletes `doc-42` | `DENY` | Sample policy does not grant delete |

This scenario illustrates three key points: **roles can differ across tenants**, read permission granted by ID does not create update permission, and resources of the same type can still lead to different decisions.

## 4. Relationship Sources for Determining Object Permissions

An object-level policy can rely on many kinds of relationships:

| Relationship/attribute | Example | What to watch out for |
|---|---|---|
| **Owner** | `document.ownerId=u17` | Owner is not necessarily allowed to delete/publish if policy does not grant it |
| **Direct share / ACL** | `share(doc-43,u17,read)` | Distinguish action, tenant, validity window, and revocation state |
| **Project membership** | `u17` is an editor of `project-p1` | The document's project must be resolved from the DB |
| **Team membership** | Team `g7` has read access | Trace user–team and team–resource links |
| **Assigned reviewer** | `document.reviewerId=u19` | Only allow defined reviewer actions |
| **Parent–child** | Attachment belongs to `doc-42` | Verify attachment's relationship to document within the right scope |
| **Tenant-level role** | `editor@t1` | A role in tenant A does not apply to tenant B |
| **Explicit resource grant** | `grant(u17,doc-43,read)` | Do not extend to similar-looking IDs |
| **Resource state** | `status=draft`, `locked=false` | Can change between check and write |

In RBAC, roles provide the **potential capability** to perform an action. ABAC adds conditions such as owner, state, group, time, or classification. ACLs and ReBAC can express direct relationships or graph-based relationships.

**Do not assume "the owner can always do everything."** A document owner may be permitted to edit a draft but prohibited from self-approving or publishing the document when the workflow requires an independent reviewer.

## 5. Resolving the True Object: The URL Only Contains a Request

An endpoint may receive:

~~~text
GET /api/tenants/t1/projects/p1/documents/doc-42
~~~

The parameters `t1`, `p1`, and `doc-42` are **client-chosen request inputs**. The backend must resolve the actual resource:

~~~text
lookup document:
  id = doc-42
  tenantId = t1
  projectId = p1

then:
  authorize(actor, document.readContent, actualDocument, context)
~~~

If the actual record belongs to `tenant=t2` or `project=p2`, do not trust the path to grant access.

### Parent–child reference

Suppose we have:

~~~text
GET /tenants/t1/projects/p1/documents/doc-42/attachments/file-9
~~~

The server must verify:

1. Attachment `file-9` actually belongs to `doc-42`.
2. Document `doc-42` actually belongs to `p1` and `t1`.
3. The caller is allowed to download the attachment under the right action; this may require permission on **both the document and the file**.
4. Data returned from storage does not exceed the authorized scope.

**Common bug:** The API checks whether the user can view `doc-42`, but fetches the attachment by an arbitrary `fileId`. A caller swaps `file-9` for an attachment ID belonging to another document and still downloads it.

### Do Not Use Self-Asserted Information as Evidence

Do not trust a body such as:

~~~json
{
  "documentId": "doc-43",
  "ownerId": "u17",
  "tenantId": "t1",
  "role": "editor"
}
~~~

The document's real `ownerId`, `tenantId`, and membership must be loaded from server-side sources, never using client-supplied values to make decisions.

## 6. Designing Action-Specific Object-Level Policies

Rules can be expressed as:

~~~text
PERMIT document.readContent when:
  subject is authenticated and active
  AND active membership in resource.tenantId
  AND role has read capability
  AND (
    resource.ownerId = subject.id
    OR resource.visibility = team
    OR directGrant(subject, resource, readContent) is valid
  )
Otherwise: DENY.
~~~

For update:

~~~text
PERMIT document.updateContent when:
  subject is authenticated and active
  AND active membership in resource.tenantId
  AND membership.role = editor
  AND resource.ownerId = subject.id
  AND resource.status = draft
  AND resource.locked = false
Otherwise: DENY.
~~~

The two policies differ because reading and writing have different consequences. A direct grant for `document.readContent` does not imply `document.updateContent`.

**Common guardrails must precede every granting branch**, such as checking that the account is not suspended, membership is valid, and the resource belongs to the right tenant. Avoid rules like "if owner then allow" placed ahead of tenant checks, because an owner ID alone cannot bypass data boundaries.

### Deny by default

When there is no granting rule for an action, an unknown role appears, or a direct grant has expired, the final outcome is `DENY`. Do not write "if no DENY rule is found, then ALLOW."

Engines may return `NOT_APPLICABLE` or `INDETERMINATE` for individual rules; the PEP may only execute when there is a **trusted final `PERMIT` decision** and all mandatory obligations have been fulfilled.

## 7. Server-Side Object-Level Enforcement Architecture

~~~mermaid
flowchart TD
    A[Client sends resource ID and action] --> B[Authentication identifies subject]
    B --> C[PEP maps route to action]
    C --> D[Resolve real resource by tenant/parent]
    D --> E[PIP loads membership owner shares status]
    F[PAP manages policy/version] --> G[PDP evaluates per object]
    E --> G
    G --> H{Final decision PERMIT?}
    H -- No --> I[PEP blocks, returns no data]
    H -- Yes --> J[PEP executes exact action]
    J --> K[DB/storage applies scope and checks conditions]
    I --> L[Audit decision/outcome]
    K --> L
~~~

| Component | What must it do for object-level authorization? |
|---|---|
| **PEP** | Block at API/resolver/service/worker, never rely on UI |
| **PIP** | Load resource by ID and tenant, and owner/share/project relations from trusted DB |
| **PDP** | Compute permission for the exact requested object and specific action |
| **PAP** | Govern policies, share permissions, policy versions, and change workflows |
| **Data layer** | Scope queries, filter data, and guard write conditions |
| **Audit** | Record subject, action, object, tenant, policy, and execution outcome |

Object-level authorization can be implemented via a centralized service or domain methods like `canReadDocument` and `canUpdateDocument`. The decisive point is that **every read/write path of the same kind must enforce equivalent constraints**, including rarely used endpoints.

## 8. TypeScript: Representing Trusted Facts and Policy

The example below uses the policy from Section 3. Role belongs to **membership within a tenant**, not a client-supplied value. `DirectGrant` is valid only if it matches subject, action, resource, and tenant.

~~~ts
type Role = "viewer" | "editor" | "reviewer";
type DocumentAction =
  | "document.readContent"
  | "document.updateContent"
  | "document.delete";

type Subject = {
  id: string;
  suspended: boolean;
};

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "private" | "team";
  status: "draft" | "submitted" | "approved";
  locked: boolean;
};

type DirectGrant = {
  subjectId: string;
  tenantId: string;
  resourceId: string;
  action: "document.readContent";
  active: boolean;
  expiresAtMs: number | null;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reasonCode: string;
};

const permit = (reasonCode: string): Decision =>
  ({ effect: "PERMIT", reasonCode });

const deny = (reasonCode: string): Decision =>
  ({ effect: "DENY", reasonCode });

function isValidDirectReadGrant(
  subject: Subject,
  doc: Document,
  grant: DirectGrant,
  nowMs: number
): boolean {
  return grant.subjectId === subject.id &&
    grant.tenantId === doc.tenantId &&
    grant.resourceId === doc.id &&
    grant.action === "document.readContent" &&
    grant.active &&
    (grant.expiresAtMs === null || grant.expiresAtMs > nowMs);
}

function decideDocumentAccess(
  subject: Subject,
  membership: Membership | null,
  doc: Document,
  action: DocumentAction,
  directGrants: DirectGrant[],
  requestedTenantId: string,
  nowMs: number
): Decision {
  if (subject.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!membership?.active || membership.userId !== subject.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (
    membership.tenantId !== requestedTenantId ||
    doc.tenantId !== requestedTenantId
  ) {
    return deny("TENANT_MISMATCH");
  }

  switch (action) {
    case "document.readContent": {
      const directlyShared = directGrants.some(grant =>
        isValidDirectReadGrant(subject, doc, grant, nowMs)
      );

      // These roles all have read access within the example's
      // owner, team visibility, or direct share scope.
      return doc.ownerId === subject.id ||
        doc.visibility === "team" ||
        directlyShared
        ? permit("DOCUMENT_READ_GRANTED")
        : deny("DOCUMENT_NOT_VISIBLE");
    }

    case "document.updateContent":
      return membership.role === "editor" &&
        doc.ownerId === subject.id &&
        doc.status === "draft" &&
        !doc.locked
        ? permit("OWNER_DRAFT_UPDATE")
        : deny("UPDATE_NOT_GRANTED");

    case "document.delete":
      // Sample policy does not grant delete to any role yet.
      return deny("DELETE_NOT_GRANTED");

    default:
      // Runtime data may contain actions outside the static type.
      return deny("UNKNOWN_ACTION");
  }
}
~~~

Key protections:

1. **Membership and tenant are checked before any PERMIT.**
2. A read grant applies only to **the exact document** and **the exact read action**.
3. An editor cannot edit another user's document even if they have read access.
4. Submitted/locked documents cannot be modified under the sample policy.
5. Delete is not inferred from update.
6. A role in tenant A does not automatically grant permissions in tenant B.
7. New actions do not fall into a default allow branch.

**Limitations of the sample:** `membership`, `doc`, and `directGrants` must be **fetched from trusted server sources** and schema-validated. The TypeScript function itself cannot tell whether an object constructed by a client represents authoritative data. For cross-tenant sharing, explicit policies and mechanisms are required; the sample above only supports members of the same tenant.

## 9. PEP Enforcement in a REST Endpoint

Example GET document handler:

~~~ts
async function getDocument(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return http(400);

  const [membership, doc] = await Promise.all([
    memberships.findActive(actor.id, tenantId),
    documents.findByIdAndTenant(documentId, tenantId)
  ]);

  if (!membership || !doc) {
    // Do not leak out-of-scope information.
    return http(404);
  }

  const grants = await documentGrants.findForSubjectAndDocument({
    subjectId: actor.id,
    tenantId,
    documentId
  });

  const decision = decideDocumentAccess(
    actor,
    membership,
    doc,
    "document.readContent",
    grants,
    tenantId,
    Date.now()
  );

  if (decision.effect !== "PERMIT") return http(404);

  // Return only allowed fields; do not serialize the entire DB object.
  return http(200, projectReadableDocument(doc));
}
~~~

This is **architectural pseudocode**, independent of any specific framework. `http`, `parse...`, repositories, and `projectReadableDocument` must be implemented in production code.

### Why 404 Can Be Useful

When a user guesses a colleague's private document ID, returning `403` can reveal that the ID exists. Some APIs choose to return `404` for both "does not exist" and "not within viewable scope." This is an **error-disclosure design decision**, not a mandatory rule for all APIs.

More important than the HTTP status code is: **do not return data, metadata, error messages, or response-timing signals containing unauthorized information**. Internal audit logs can record more detailed reasons under controlled access.

### Do Not Enforce Permissions Only on the Frontend

Hiding a "View" button or omitting a link in the UI improves UX, but users can still send direct requests via an HTTP client. Enforcement belongs to the backend and the workers/services that process data.

## 10. SQL: Scoping Read Queries by Object and Tenant

One way to reduce risk is to **embed authorization predicates directly into data-retrieval queries**. This helps prevent fetching rows and accidentally serializing them before evaluating permissions.

Suppose the policy permits reading when in the same tenant, membership is active, and the document is `team`, owned by the actor, or has a direct read grant:

~~~sql
-- $1: document ID
-- $2: parsed tenant ID
-- $3: actor ID from authenticated session
SELECT d.id, d.tenant_id, d.owner_id,
       d.visibility, d.status, d.locked, d.title, d.content
FROM documents AS d
WHERE d.id = $1
  AND d.tenant_id = $2
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $3
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
  AND (
    d.owner_id = $3
    OR d.visibility = 'team'
    OR EXISTS (
      SELECT 1
      FROM document_grants AS g
      WHERE g.document_id = d.id
        AND g.tenant_id = d.tenant_id
        AND g.subject_id = $3
        AND g.action = 'document.readContent'
        AND g.active = TRUE
        AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
    )
  );
~~~

This SQL illustrates **the exact boundary for the sample policy**. If the system has additional rules for document classification, project membership, or field-level permissions, the corresponding conditions must be added; a simple query does not represent every policy.

Key points to remember:

- `WHERE d.id = $1 AND d.tenant_id = $2` selects the exact object and tenant.
- `EXISTS membership` protects against access by users whose tenant membership has been revoked.
- Owner/team/share conditions apply directly at the data level.
- `g.action` binds the share grant to a specific read action.
- Use **parameterized SQL** rather than string concatenation of inputs.

**It is not mandatory for every system to embed all policies in SQL.** The PDP may be a separate service, but the data-retrieval layer must be designed so there is no bypass path and broad query results are never emitted before authorization checks.

## 11. Writing Data: Object-Level Authorization and TOCTOU

Another bug occurs when authorization check and execution are separated too far in time:

~~~text
T0: PDP allows u17 to edit doc-42 because owner, draft, unlocked.
T1: Approval workflow transitions doc-42 to submitted/locked.
T2: API still runs UPDATE on doc-42 by id alone.
~~~

This is **TOCTOU (time of check to time of use)**. A decision at T0 does not guarantee the state is still valid at T2.

### Guarded UPDATE for `updateContent`

~~~sql
-- $1: validated content
-- $2: document ID
-- $3: tenant ID
-- $4: authenticated actor ID
UPDATE documents AS d
SET content = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $4
      AND m.role = 'editor'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING d.id;
~~~

If `RETURNING` yields no rows, the server **must not report that the update succeeded**. It may return `409` when state conditions changed, `403` when lack of permission is known, or another status code matching the API contract; avoid leaking objects from another tenant in messages.

This pattern guards **tenant, owner, status, lock, and role** at update time. If permission revocation must take immediate effect across concurrent transactions, appropriate isolation, locking, or synchronization mechanisms must be designed; a single conditional query does not solve every concurrency scenario on its own.

### Owner Modification and Mass Assignment

If an API lets editors update content but uses:

~~~ts
// WRONG: updates every field sent by the client.
await documents.update(documentId, request.body);
~~~

the caller can send `ownerId`, `tenantId`, or `status` and exceed the action's scope. For `document.updateContent`, the server must **only allow changing content**. Changing the owner or approval status is a distinct action requiring its own policy.

## 12. List, Search, and Pagination Are Also Object-Level

A common mistake is protecting only the detail endpoint:

~~~text
GET /documents/:id -> has permission check
GET /documents     -> returns every document in the tenant
~~~

A list/search endpoint can leak:

- IDs of private documents.
- Document titles, authors, statuses.
- Snippets from search content.
- Counts/facets that classify information.
- Data from another tenant if scope filters are wrong.

**Authorization filtering must occur before applying `LIMIT/OFFSET` or pagination.** If a query fetches the first 50 rows and then discards 45 unauthorized rows, the result page can return too few items, wrong totals, and metadata leakage paths.

Example list query following the policy in Section 3:

~~~sql
-- $1: tenantId, $2: actorId, $3: pageSize, $4: cursor
SELECT d.id, d.title, d.owner_id, d.created_at
FROM documents AS d
WHERE d.tenant_id = $1
  AND d.id > $4
  AND EXISTS (
    SELECT 1 FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $2
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
  AND (
    d.owner_id = $2
    OR d.visibility = 'team'
    OR EXISTS (
      SELECT 1 FROM document_grants AS g
      WHERE g.document_id = d.id
        AND g.tenant_id = d.tenant_id
        AND g.subject_id = $2
        AND g.action = 'document.readContent'
        AND g.active = TRUE
        AND (g.expires_at IS NULL OR g.expires_at > CURRENT_TIMESTAMP)
    )
  )
ORDER BY d.id
LIMIT $3;
~~~

The query above illustrates **an ID-ordered cursor**; real systems must ensure cursor stability, sort order, and concurrent record changes are handled properly. If listing metadata requires a different policy from reading content, use a dedicated list/summary policy rather than uniformly applying this example.

**Counts and search facets** must be computed over the set of objects the caller is authorized to see, or via a separately authorized statistics mechanism. You cannot filter `items` while still returning a `totalCount` over the entire confidential repository if the count itself is protected information.

## 13. Batch, Export, and Multi-Object Operations

Example:

~~~json
{
  "action": "document.export",
  "documentIds": ["doc-42", "doc-43", "doc-46"]
}
~~~

Even if the user can read `doc-42`, you cannot infer they are allowed to export `doc-43` or `doc-46`. There are two business models:

| Model | Meaning | What must be guaranteed |
|---|---|---|
| **All-or-nothing** | If one object is unauthorized, block the entire batch | Do not read/export unauthorized objects; do not leak identities of blocked objects |
| **Filtered result** | Export only authorized objects | Filter objects/fields per policy; define counts and error reporting safely |

The `document.export` action may also require a **separate export permission** beyond read access. Permission to download a personal file does not mean permission to export an entire tenant.

### Incorrect Behavior

~~~ts
// WRONG: checks permission only on the first element.
const first = await documents.findById(ids[0]);
if (await canRead(actor, first)) {
  return exportAll(ids);
}
~~~

### Principled Behavior

~~~text
1. Identify the dedicated export action.
2. Authenticate the subject and tenant.
3. Resolve all resources from trusted sources.
4. Check permissions for every resource/field in scope.
5. Apply the defined all-or-nothing or filtered strategy.
6. Generate the file solely from authorized data.
7. Protect the download path of the resulting file and grant expiration.
8. Audit actor, scope, outcome, and policy version.
~~~

When a batch spans multiple tenants, do not apply a tenant A membership to all IDs; block or evaluate per tenant according to the permitted contract.

## 14. Nested Resources: Attachment, Comment, Project, and Parent

An object can be a child of another resource:

~~~text
tenant t1
  project p1
    document doc-42
      attachment file-9
      comment comment-22
~~~

Permission to read `doc-42` can be used as one condition for downloading `file-9`, but **the parent–child relationship must be verified**. A file `file-10` belonging to `doc-43` must not be downloadable via a path specifying `doc-42`.

Example query protecting the relationship:

~~~sql
-- $1: attachmentId, $2: documentId, $3: tenantId
SELECT a.id, a.storage_key, a.mime_type
FROM attachments AS a
JOIN documents AS d
  ON d.id = a.document_id
 AND d.tenant_id = a.tenant_id
WHERE a.id = $1
  AND a.document_id = $2
  AND d.id = $2
  AND d.tenant_id = $3;
~~~

This is only the **relationship-resolution** step. A download policy evaluation with subject and resource is still required before fetching the file from storage or issuing a signed URL.

### Object-Level in GraphQL

A GraphQL query might return:

~~~graphql
query {
  project(id: "p1") {
    documents {
      id
      title
      attachments { id fileName }
    }
  }
}
~~~

Having `project.read` does not automatically grant access to read every nested document and attachment inside it. Resolvers/services must enforce policy on each type and object, or filter queries with equivalent predicates. **DataLoader caches** must also be keyed by subject, tenant, and appropriate scope to prevent serving data from another request.

## 15. Download, Object Storage, and Signed URLs

An API might check permissions properly and then return a direct download URL from object storage:

~~~text
GET /documents/doc-42/download
  -> server checks permissions
  -> returns signed URL
  -> client downloads from storage
~~~

A signed URL is a **bearer capability**: whoever holds the URL can download the content under the signature's storage constraints, sometimes without knowing the user identity the server authorized when issuing the URL.

Design requirements:

- **Short TTL** matched to sensitivity.
- URL scoped to **the exact object/key and method**.
- Never let users choose the storage key of another document.
- Manage access to logged/cached URLs; avoid leaking URLs into public logs.
- Ensure the URL-issuing action checks subject, action, and exact object/tenant.
- Consider revocation mechanisms or proxied downloads if access must be cut off before signature expiry.
- Do not confuse `document.readSummary` permission with `attachment.download` permission.

With public buckets or improperly controlled files, having the API return `403` **does not help** if users can still access object storage directly. Protection must be enforced at the data distribution point itself.

## 16. Async Jobs, Webhooks, and Service Accounts: Object Permissions Still Apply

Not every action happens within a short synchronous request:

~~~text
09:00  u17 creates a job to export doc-42.
09:05  u17's share permission on doc-42 is revoked.
09:10  Worker processes the job and generates the file.
~~~

If the worker uses a broadly privileged service account without re-evaluating the job creator's authority, the system can export unauthorized data at execution time.

Requirements to define:

1. Who is the original actor; which service is executing?
2. Do job-creation and job-execution actions have the same permission requirements?
3. How are tenant, resource IDs, fields, and policy version stored/verified?
4. If permissions are revoked before execution, should the job be blocked, canceled, or handled via an approved exception process?
5. Do output files have their own access policy and expiration?
6. Can retries/idempotency produce out-of-scope results?

A service account with `document.readForIndex` does not automatically have `document.exportBulk`. When a service acts on behalf of a user, both **service permissions** and **original actor delegation/authority** must be checked according to the actual model to avoid **confused deputy** attacks.

Webhooks or event consumers must also verify event origin, subject/service authority, tenant, and resource before changing state. "This is an internal event" does not automatically prove authorization on every object.

## 17. Decision Caches Must Bind to the Exact Object

An `ALLOW` cache can cause BOLA if its key is too broad:

~~~text
Wrong:
  cacheKey = actorId + ":document.readContent"

Consequence:
  ALLOW to read doc-42 is reused for doc-43.
~~~

A proper cache key must reflect **every dimension affecting the decision**:

~~~text
subject
action
resourceType
resourceId
tenantId
policyVersion
relevantContext / role / grant version
~~~

However, **adding `resourceId` alone does not fix all caching bugs**. When owner, visibility, membership, share grant, or policy changes, a stale decision can become wrong.

Solutions depending on requirements:

- Short TTL or no caching for sensitive decisions.
- Event-driven invalidation on owner/share/membership/policy changes.
- Attach resource and grant versions/revisions.
- For writes, verify conditions inside the DB/transaction.
- Do not share per-user caches across requests solely because of the same URL.

Never use an `ALLOW` for a read action to authorize an update action. Never use an `ALLOW` from tenant A in tenant B.

## 18. Row-Level Security (RLS) as Defense in Depth

Some databases, such as PostgreSQL, support **Row-Level Security (RLS)** to restrict which rows a connection role can read/modify. RLS can reduce the risk of an application query forgetting `WHERE tenant_id=...`.

Conceptual example for reading only self-owned documents in a tenant:

~~~sql
ALTER TABLE documents ENABLE ROW LEVEL SECURITY;

CREATE POLICY document_owner_read
ON documents
FOR SELECT
USING (
  tenant_id::text = current_setting('app.tenant_id', true)
  AND owner_id::text = current_setting('app.user_id', true)
);
~~~

**This is a simplified example, not a complete RLS policy for team sharing.** Real applications must properly design connection roles, bypass policies, table owner privileges, `FORCE ROW LEVEL SECURITY` where needed, context provisioning, and connection pool management.

If using session settings like `app.user_id`/`app.tenant_id`, these values must be set from **server-authenticated identities** within a trusted transaction/connection scope, never from the client body. Never let a previous user's session context leak into the next request via a connection pool.

RLS is **defense in depth**, not a replacement for full application authorization: business actions, states, SoD, masking obligations, file/object storage, and systems outside the database still require checks.

## 19. Decision Auditing and Privacy

Object-level audits should capture enough data for investigation:

~~~json
{
  "eventType": "authorization.decision",
  "occurredAt": "2026-11-28T10:00:00Z",
  "requestId": "req-obj-421",
  "evaluationId": "eval-obj-98",
  "subjectId": "u17",
  "action": "document.updateContent",
  "resourceType": "document",
  "resourceId": "doc-43",
  "tenantId": "t1",
  "effect": "DENY",
  "reasonCode": "NOT_RESOURCE_OWNER",
  "policyVersion": "documents.v4",
  "enforcementResult": "BLOCKED"
}
~~~

Audits should answer:

- Who requested what operation?
- Which object and tenant were evaluated?
- Which policy and owner/share/role facts led to the decision?
- Did the PEP actually block it, or did the DB/storage still change?
- Are there signs of enumerating multiple IDs or repeatedly switching tenants?
- When a share/role was revoked, did cached permissions improperly remain valid?

**Decision** differs from **enforcement result**. The PDP may return `PERMIT`, yet a conditional update statement affects 0 rows because the document was just locked. In that case, the outcome must reflect `CONFLICT`/`NOT_APPLIED` rather than logging "updated successfully."

Do not log access tokens, passwords, private document contents, or full sensitive payloads. Audit logs must also have access controls, retention periods, reconcilability, and protection against unauthorized modification/deletion as required.

## 20. Common Object-Level Mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Checking only `authenticated=true` | Any user can view any user's data | Check action + object |
| Checking only role `editor` | Editors edit other users' documents | Check owner/share/project/status |
| Checking only that resource ID exists | Knowing the ID grants access | Check permissions on that exact ID |
| Switching IDs to UUIDs | Harder to guess, but BOLA remains | Enforce policy regardless of ID format |
| Trusting `ownerId` from request | User impersonates owner | Load owner from DB |
| Trusting tenant from URL without matching resource | Cross-tenant access | Resolve real tenant and verify membership |
| Checking parent permission but skipping child relation | Downloading another document's attachment | Verify parent–child mapping |
| UI hides buttons while API lacks checks | Direct bypass via HTTP client | Server-side PEP |
| Using `read` to allow `exportBulk` | Mass data leakage | Separate export action and scope check |
| List/search lacks object filtering | Leaks metadata/counts/snippets | Filter before pagination and aggregation |
| Batch checks only the first item | Subsequent IDs bypass authorization | Check each resource or use equivalent filtered query |
| Writing after state changes | TOCTOU | Guarded write, transaction |
| Cache keyed only by user/role | Reuses ALLOW from another object | Scope cache by object/action/tenant |
| Job runs under overly broad service account | Exceeds original actor's authority | Delegation scope and execution-time recheck |
| Serving files via public storage | Bypasses API | Protect storage/signed URLs |
| Default allow when grant/PIP missing | Fail-open | Deny by default |
| Treating tenant admin as global admin | Tenant A reads tenant B | Scope roles to tenant |
| Testing only happy paths | Misses BOLA | Test tampering with ID, tenant, owner, action |

## 21. BOLA/IDOR Test Matrix from Unit to API

For testing, use the Section 3 dataset with at least **two tenants and multiple objects of the same type**. The most important test is **keeping subject/action fixed and changing only the ID or tenant**.

| Test | Expected result |
|---|---|
| `u17` reads own `doc-42` | `PERMIT` |
| `u17` reads directly shared `doc-43` | `PERMIT` |
| Revoke `doc-43` share, then `u17` reads again | `DENY` |
| `u17` updates `doc-43` despite read share | `DENY` |
| `u18` reads private `doc-42` without share | `DENY` |
| `u17` reads team `doc-44` in t1 | `PERMIT` |
| `u17` updates team `doc-44` as non-owner | `DENY` |
| `u17` updates draft, unlocked `doc-42` | `PERMIT` |
| `u17` updates locked `doc-45` | `DENY` |
| `u17` deletes `doc-42` | `DENY` because delete action is not granted |
| `u17` accesses `doc-46` via tenant t1 route | `DENY`/resource not found |
| `u17` reads team `doc-46` with t2 viewer membership | `PERMIT` per policy |
| Suspended user holds an old share grant | `DENY` |
| Tenant membership is revoked | `DENY` |
| Client sends `ownerId=u17` in body | No privilege escalation |
| Client alters `documentId` in body/route | Must check the true resolved object |
| Attachment ID belongs to another document | Download denied |
| List/search includes others' private docs | No unauthorized metadata returned |
| Batch includes out-of-scope documents | No out-of-scope object leaked in batch |
| Service role grant expires before job runs | Job does not use stale out-of-policy privileges |
| Cached ALLOW for `doc-42` used for `doc-43` | Blocked |
| Policy/PIP failure with no PERMIT | Not executed |
| DB changes status to locked between check and update | No unauthorized write |
| GraphQL resolver or legacy endpoint accesses same object | Equivalent rules enforced |

### Policy Unit Tests

~~~ts
const subject: Subject = { id: "u17", suspended: false };
const membership: Membership = {
  userId: "u17", tenantId: "t1",
  role: "editor", active: true
};
const doc42: Document = {
  id: "doc-42", tenantId: "t1", ownerId: "u17",
  visibility: "private", status: "draft", locked: false
};
const directGrants: DirectGrant[] = [];
const now = Date.now();

expect(decideDocumentAccess(
  subject, membership, doc42, "document.updateContent",
  directGrants, "t1", now
).effect).toBe("PERMIT");

expect(decideDocumentAccess(
  subject, membership,
  { ...doc42, id: "doc-43", ownerId: "u18" },
  "document.updateContent", directGrants, "t1", now
).effect).toBe("DENY");

expect(decideDocumentAccess(
  subject, membership,
  { ...doc42, tenantId: "t2" },
  "document.readContent", directGrants, "t1", now
).effect).toBe("DENY");
~~~

This tests the **PDP**; it does not prove the API passes trusted data properly. Integration tests must hit real endpoints, tamper with IDs/tenants, verify responses and DB state, and confirm the PEP never bypasses the decision.

### Verifying Database Changes in Tests

For a DENIED update request, check:

~~~text
HTTP response: 403 or 404 per contract
DB affectedRows: 0
Document content: unchanged
No committed "document.updated" event
Audit: appropriate decision and enforcement outcome recorded
~~~

If the API returns `403` after the database was already modified before the decision, that is still a severe bug.

## 22. Case Study: Identifying and Fixing the Vulnerability

An existing API has:

~~~ts
// INSECURE PATTERN
async function updateAnyDocument(request: Request) {
  if (!request.authenticatedUser) return http(401);
  if (!request.authenticatedUser.permissions.includes(
    "document.updateContent"
  )) return http(403);

  await documents.update(request.params.documentId, request.body);
  return http(204);
}
~~~

Answer the following:

1. Does this snippet check **function-level** or **object-level** authorization?
2. How can a user with `document.updateContent` modify someone else's document?
3. If the document ID is a hard-to-guess UUID, is the bug fixed?
4. What facts must be loaded from the server to evaluate edit permission?
5. Why must the document's real `tenantId` be checked?
6. If a user has a read share on a document, is that enough to edit it?
7. If the document is `status=submitted` or `locked=true`, what should the policy decide?
8. Which dangerous fields could `request.body` contain?
9. Why must conditions be guarded in SQL at update time?
10. If the new REST endpoint is protected but a legacy GraphQL mutation still calls `documents.update(id, body)`, is the system safe?
11. If a user can view three documents and an export job receives 100 IDs, what must be checked?
12. Why is logging only "request denied" insufficient for investigation?

**Suggested Answers:**

1. It only checks authentication and **function-level** permission, not the object.
2. Change `documentId` to another document's ID and send an update.
3. **No.** UUIDs reduce guessability but do not solve missing authorization.
4. Authenticated identity, tenant membership/role, real document record, owner, status/locked, action, policy, and relevant grants.
5. To prevent using tenant A privileges against tenant B resources.
6. **No.** A read grant applies only to the read action; updates require their own policy.
7. `DENY` per the example because the document is no longer in an editable state.
8. `ownerId`, `tenantId`, `status`, `approved`, `visibility`, `sharingRules`...; a field allowlist is required.
9. Because role/owner/state can change after the PDP check: TOCTOU vulnerability.
10. **No.** Every path leading to the same mutation must enforce equivalent policies.
11. The export action, each individual object, tenant, allowed fields, scope, and execution-time state.
12. You need subject, action, resource, tenant, policy/version, reason, and outcome — while avoiding logging sensitive data.

### Fixing It According to Principle

A better approach:

~~~text
1. Authentication -> obtain trusted actor.
2. Parse tenantId/documentId/action, validate body schema.
3. Load document scoped to the right tenant, load trusted membership/shares.
4. PDP evaluates document.updateContent on that exact document.
5. PEP proceeds only on a final PERMIT.
6. Repository updates only the content field, guarded by tenant/owner/status/role.
7. If 0 rows are updated, do not report success.
8. Record audit separating decision from enforcement outcome.
~~~

**You do not need to put every check in a single global middleware**, but there must be a consistent mechanism so every path reaching an action is protected and easy to test.

## 23. Object-Level Authorization Implementation Checklist

- [ ] Every endpoint accepting an object ID checks permissions on **the exact referenced object**.
- [ ] Actions are explicitly defined: read, update, delete, share, approve, export... avoiding overly broad permissions.
- [ ] Subject comes from authentication; role, membership, owner, status, and shares come from trusted server sources.
- [ ] Resources are resolved by tenant and, where applicable, project/parent; never trust self-asserted scope in URL/body.
- [ ] RBAC roles are tenant-scoped; ABAC and object grants verify exact ID, action, and validity.
- [ ] Deny by default when policy/grant is missing, action is unknown, or PIP/PDP cannot evaluate reliably.
- [ ] PEP enforces on the server; UI reflects permissions only and is not a security boundary.
- [ ] Read APIs and data projections do not return private data before PERMIT.
- [ ] List/search/count/facets are filtered by object scope before pagination and aggregation.
- [ ] Batch/export checks every object and every field per policy.
- [ ] Parent–child relationships and attachment/file download paths verify the real resource.
- [ ] Storage/signed URLs have appropriate expiration and scope; no public buckets bypassing the API.
- [ ] Writes modify only action-allowed fields and use guards/transactions to mitigate TOCTOU.
- [ ] Async workers, event consumers, and service accounts enforce actor/delegation/scope properly by design.
- [ ] Decision caches are not shared across objects, actions, or tenants; revocation mechanisms exist.
- [ ] RLS, when used, acts as defense in depth and does not replace full application policy.
- [ ] Audits distinguish decision from outcome and omit unnecessary tokens or sensitive content.
- [ ] Tests cover both happy paths and tampering with ID, tenant, owner, parent, action, state, shares, cache, batch, and secondary endpoints.

**Key takeaway:** **Having permission to use a feature does not mean you can act on every object passed into that feature.** Object-level authorization must verify **the exact subject, action, true resource, tenant, and context** on the server; block every out-of-scope object even when the caller knows the ID, holds a valid role, or uses an alternate API path.
