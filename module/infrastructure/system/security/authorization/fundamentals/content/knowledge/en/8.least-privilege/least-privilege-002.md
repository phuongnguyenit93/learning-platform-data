# Horizontal least privilege: least privilege across peer boundaries

Two employees, An and Binh, both have the `editor` role in a project management application. An is allowed to edit document D-10 belonging to their team; Binh is allowed to edit document D-20 belonging to another team. If the backend only checks "is the caller an editor?", An can change `documentId=D-10` to `documentId=D-20` and edit Binh's document. An **did not elevate their role**, yet accessed resources outside their granted scope.

**Horizontal least privilege** is the application of the **least privilege** principle across subjects, groups, and resources at the **same or equivalent privilege level**. Being allowed to perform an action does not mean being allowed to perform that action on *every* resource of the same type. In authorization design, permissions must be bounded by the appropriate **object, owner, project, group, tenant, and context**.

This is a descriptive term. Standards and technical literature may emphasize terms such as *least privilege*, *object-level authorization*, *resource scoping*, or *horizontal privilege escalation*. The core point of this lesson is **granting only the necessary object scope**, even when users share the same role.

## 1. Why checking only the role is not enough

The basic authorization model answers the question:

```text
authorize(subject, action, resource, context) -> ALLOW | DENY
```

| Component | What must be verified | Example |
| --- | --- | --- |
| **Subject** | Authenticated identity and valid membership | An, editor of tenant A |
| **Action** | Business action being requested | `document.update` |
| **Resource** | **Specific** resource, not just object type | D-20, belonging to project P-2, tenant A |
| **Context** | Relationship and point-in-time conditions | Is An in P-2? Is the document locked? |

Authentication proves the requester is An. RBAC can confirm An is allowed to use the `document.update` action. However, **final authorization** still must verify whether An is permitted to edit **the specific D-20**.

| Case | Role | Action | Resource | Expected outcome |
| --- | --- | --- | --- | --- |
| An edits D-10 in an assigned project | editor | `document.update` | D-10, tenant A | ALLOW if other conditions are valid |
| An edits D-20 belonging to another team | editor | `document.update` | D-20, tenant A | **DENY** if lacking object-level access |
| Binh edits their own D-20 | editor | `document.update` | D-20, tenant A | ALLOW if other conditions are valid |
| An edits D-30 belonging to tenant B | editor in A | `document.update` | D-30, tenant B | **DENY** due to tenant mismatch |
| An reads D-10 without export permission | editor | `document.export` | D-10, tenant A | **DENY** if missing export permission |

Two people with the same role do not automatically have the same permissions on individual resources. **The number of accessible resources** is also part of authorization: being allowed to read one record does not mean being allowed to view all records of the same type.

### Horizontal vs. vertical privilege escalation

| Escalation type | What the attacker tries to do | Example |
| --- | --- | --- |
| **Vertical privilege escalation** | Use an action or privilege belonging to a higher role tier | A viewer calls admin-only `user.role.change` |
| **Horizontal privilege escalation** | Access another subject's or scope's resource at an equivalent privilege level | Editor A modifies editor B's document |
| **Cross-tenant access** | Cross organization/tenant boundaries | Member of tenant A downloads tenant B's invoice |

Cross-tenant access is often a form of horizontal unauthorized access as well, yet **tenant isolation** must be tested independently because it is a critical data boundary. All three flaw classes can appear within the same API.

## 2. Horizontal permission scopes

In a multi-user, multi-tenant system, a permission's scope can be described from narrow to broad. The ordering below is illustrative; actual structure depends on the data model.

| Scope | Permission example | What must be guaranteed |
| --- | --- | --- |
| **Single object** | View only document D-10 | Do not infer access to D-11 |
| **Set of shared objects** | View D-10 and D-15 | Grant list must be verified and still valid |
| **Single project / group** | Edit documents in project P-1 | Verify P-1 membership and the document's link to P-1 |
| **Single department** | View requests in the Accounting department | Department relationships and data cannot be forged by the client |
| **Single tenant** | Administer projects in tenant A per policy | Must not cross into tenant B |
| **Multiple authorized tenants** | Support service accesses only tenants in an approved support case | Requires explicit grant, expiration, audit, and concrete boundaries |

**Horizontal least privilege** means granting the *smallest scope still sufficient to complete the job*, whether that is a single object, a team, or a tenant. Per-record permission is not always the optimal choice: a helpdesk agent may need access to **all tickets assigned to their queue**, and that is the right scope.

Distinguish **resource scope** from **action type**: a user may be allowed to read all documents in P-1 while only editing documents they own; being allowed to edit a document does not implicitly grant permission to delete, share, or export it.

### Ownership, membership, and sharing

Three relationship types are commonly used to define scope:

- **Ownership:** `document.ownerId === subject.id`. Applies only when policy genuinely grants rights based on ownership.
- **Membership:** the subject is an active member of the exact project/group/tenant, with role-based permissions **within that group**.
- **Explicit sharing / ACL:** the object has an explicit grant entry for a user or group, scoped to specific actions and optionally time-bound.

Never assume "the creator always has full control." An audit report created by an employee may need to be locked after submission; even the owner must not be able to delete it. Likewise, a record shared read-only must not permit updates.

## 3. Building policies from RBAC, ABAC, and object-level authorization

Suppose an enterprise uses a document application:

- `viewer` has the `document.read` action.
- `editor` has `document.read` and `document.update`.
- `manager` has `document.read`, `document.update`, `document.share`, and `document.export`.
- Everyone may only operate on documents they **own** or have an **explicit object-level grant** for.
- Documents in a tenant are only accessible to valid members of that tenant.
- `locked` documents cannot be updated; `restricted` documents cannot be exported through the standard export path.

Example request:

```text
subject:    user-An, editor tenant-A
action:     document.update
resource:   document D-20, tenant-A, ownerId=user-Binh
context:    accessGrant = read-only, locked=false
decision:   DENY
```

RBAC allows an editor to **request** the update action, but D-20's ACL only grants An **read** access. Therefore, the final decision is Deny. If the action were `document.read`, the request could be Allowed.

General expression:

```text
ALLOW when:
  subject is authenticated and membership is active
  AND subject belongs to the resource's tenant
  AND subject's role permits the action
  AND relationship to the specific resource permits the action
  AND all mandatory ABAC conditions hold
  AND no overriding DENY rule applies

Otherwise => DENY or do not execute if evaluation data is missing.
```

RBAC controls **action types**, object-level authorization and relationships control **resource sets**, and ABAC checks **context**. The three complement one another.

### Example of a user with multiple roles

Minh is an editor in tenant A and a viewer in tenant B. The `editor` role from A must not apply to tenant B documents. Within each tenant, Minh may also belong to multiple projects with different permissions.

Do not store a global role like `user.role = "editor"` and apply it across all projects and tenants if actual rights depend on scoped membership. Determine the role from the **relationship applicable to the exact resource**.

## 4. Enforcing resource checks on the server

A classic bug occurs when the backend authenticates the user and checks their role, then queries using a client-supplied ID:

```ts
// INSECURE: anyone with the editor role can modify any documentId.
async function unsafeUpdate(req: Request) {
  const user = await authenticate(req);
  if (user.role !== "editor") return forbidden();

  return db.documents.updateOne(
    { id: req.params.documentId },
    { $set: { title: req.body.title } },
  );
}
```

If `documentId` is changed to someone else's document, the API performs no object-level check. This is **Broken Object Level Authorization (BOLA)**, often referred to as **Insecure Direct Object Reference (IDOR)** when direct resource identifiers are used.

**Unguessable IDs do not fix this.** Random UUIDs reduce guessability, yet users can still obtain IDs from emails, links, logs, history, or another API. Every operation involving an ID must enforce authorization.

Safe flow:

```mermaid
flowchart TD
    A["HTTP request: PATCH /documents/:id"] --> B["Authenticate caller"]
    B --> C["Load valid membership for selected tenant"]
    C --> D["Load resource from server, scoped to tenant"]
    D --> E["Load ownership / ACL / project membership"]
    E --> F{"RBAC + object scope + ABAC valid?"}
    F -- "No" --> X["DENY / do not write"]
    F -- "Yes" --> G["Validate fields and data"]
    G --> H["Atomic write checking tenant, state, and version"]
    H --> I["Audit / return result"]
```

Even if the URI contains `/tenants/A/documents/D-20`, `A` in the URL is still **untrusted input**. The server must verify that the subject holds membership in A and that the document truly belongs to A. Never trust client-sent `ownerId`, `projectId`, `isShared`, or `role` to make authorization decisions.

### A TypeScript policy example

The following example uses tenant-scoped roles, ownership, and action-scoped grants. `ObjectAccess` is assembled by the backend from trusted ACL/membership records for the **exact document**, never taken from the request body.

```ts
type Action =
  | "document.read"
  | "document.update"
  | "document.share"
  | "document.export";

type Role = "viewer" | "editor" | "manager";

type Membership = {
  userId: string;
  tenantId: string;
  role: Role;
  active: boolean;
};

type DocumentResource = {
  id: string;
  tenantId: string;
  ownerId: string;
  version: number; // Optimistic concurrency control
  state: "draft" | "locked";
  classification: "internal" | "restricted";
};

type ObjectAccess = {
  documentId: string;
  userId: string;
  // Server-verified ACL/relationship; may be an empty set.
  grantActions: ReadonlySet<Action>;
};

type Decision = { effect: "ALLOW" | "DENY"; reason: string };

const roleGrants: Record<Role, ReadonlySet<Action>> = {
  viewer: new Set(["document.read"]),
  editor: new Set(["document.read", "document.update"]),
  manager: new Set([
    "document.read",
    "document.update",
    "document.share",
    "document.export",
  ]),
};

function deny(reason: string): Decision {
  return { effect: "DENY", reason };
}

function authorizeDocument(
  member: Membership | null,
  action: Action,
  document: DocumentResource | null,
  access: ObjectAccess | null,
): Decision {
  if (!member || !member.active) return deny("NO_ACTIVE_MEMBERSHIP");
  if (!document) return deny("RESOURCE_NOT_AVAILABLE");
  if (member.tenantId !== document.tenantId) {
    return deny("TENANT_MISMATCH");
  }

  if (!roleGrants[member.role].has(action)) {
    return deny("ROLE_ACTION_DENIED");
  }

  // Every role, including manager, must have access to the specific object.
  const ownsDocument = document.ownerId === member.userId;
  const hasExplicitAccess =
    access !== null &&
    access.documentId === document.id &&
    access.userId === member.userId &&
    access.grantActions.has(action);

  if (!ownsDocument && !hasExplicitAccess) {
    return deny("OBJECT_ACCESS_DENIED");
  }

  if (action === "document.update" && document.state !== "draft") {
    return deny("DOCUMENT_NOT_EDITABLE");
  }
  if (action === "document.export" &&
      document.classification === "restricted") {
    return deny("EXPORT_RESTRICTED");
  }

  return { effect: "ALLOW", reason: "POLICY_MATCHED" };
}
```

In this illustrative policy, the owner is treated as having a valid object relationship, yet **remains constrained by role, state, and classification**. In real systems, owner permissions may also need to be revocable or split by action; setting `ownerId` does not guarantee that person has permission in every context.

To prevent clients from supplying bogus actions or fake roles, the API must validate runtime inputs, use a fixed list of valid actions, and load membership from trusted sources.

### Calling the policy at the endpoint

```ts
async function updateDocument(request: Request) {
  const principal = await authenticate(request); // 401 if invalid

  const membership = await db.memberships.findActive({
    userId: principal.id,
    tenantId: request.params.tenantId,
  });
  if (!membership) return forbidden();

  const document = await db.documents.findOne({
    id: request.params.documentId,
    tenantId: membership.tenantId,
  });
  if (!document) return notFound();

  const access = await loadVerifiedObjectAccess({
    userId: principal.id,
    documentId: document.id,
    tenantId: document.tenantId,
  });

  const decision = authorizeDocument(
    membership,
    "document.update",
    document,
    access,
  );
  if (decision.effect !== "ALLOW") return forbidden();

  const title = validateTitle(request.body.title);

  // Ensure state, tenant, and version have not changed at write time.
  const updated = await db.documents.updateOne({
    where: {
      id: document.id,
      tenantId: document.tenantId,
      state: "draft",
      version: document.version,
    },
    set: { title, version: document.version + 1 },
  });
  if (updated.matchedCount !== 1) return conflict();
  return ok();
}
```

This is **pseudocode** assuming existing infrastructure helpers. The database must support conditional updates and increment `version` consistently. If membership or ACLs could be revoked between check and write, ensure they are **still valid at commit time** via transactions, appropriate locking/versioning, or re-evaluation within a consistent context. Checking only the document's `version` is not enough to solve every permission-change race condition.

Server-side enforcement must appear at **every entry point** capable of triggering the action: REST, GraphQL, RPC, WebSocket, background jobs, and download/export routes.

## 5. List and search queries must enforce the same scope

BOLA does not happen only on `GET /documents/:id`. Even a list endpoint can leak data if the query fails to filter by authorization:

```sql
-- INSECURE: returns every tenant document to every editor.
SELECT id, title
FROM documents
WHERE tenant_id = :tenantId;
```

Suppose policy allows users to read documents they own or documents shared with them via ACL. A safer query example:

```sql
-- Assumes tenant membership and "document.read" action permission
-- have already been verified by the server before execution.
SELECT d.id, d.title
FROM documents AS d
WHERE d.tenant_id = :verifiedTenantId
  AND (
    d.owner_id = :authenticatedUserId
    OR EXISTS (
      SELECT 1
      FROM document_grants AS g
      WHERE g.document_id = d.id
        AND g.tenant_id = d.tenant_id
        AND g.user_id = :authenticatedUserId
        AND g.can_read = TRUE
        AND g.revoked = FALSE
    )
  );
```

This illustrative query should be extended if group/project grants, grant expirations, or ABAC rules exist. The key point is that **query filters must express the object read policy**, not just the tenant filter.

Beyond returned rows, also verify:

- **`COUNT(*)`, pagination, and ordering:** totals and offsets must reflect only the permission-filtered set.
- **Search/autocomplete:** never expose titles, snippets, or name suggestions for out-of-scope documents.
- **Metadata and relationships:** users must not see file names, owners, tags, or IDs merely because content is hidden.
- **Aggregations:** grouped counts can leak information, especially when only a few objects exist.
- **Cache/search indexes:** must be bound to the proper tenant and permission scope; never reuse cached results across different users.

If business logic requires managers to view all projects they manage, add an **explicit management scope rule**, such as `managedProjectIds` fetched by the server. Never turn the manager role into an `OR true` across every document repository in every tenant.

## 6. Controlling the same action across read, update, export, share, and bulk

Even on the same resource, different actions require separate scope checks:

| Execution path | What must be guaranteed | Common mistake |
| --- | --- | --- |
| `GET /documents/:id` | Subject has `document.read` on the real ID | Knowing the ID allows reading |
| `PATCH /documents/:id` | Has `document.update`; only allowed fields edited; matching version | Global `editor`, skipping owner/project checks |
| `DELETE /documents/:id` | Has delete action on object; valid state policy | Treating update permission as delete permission |
| `POST /documents/:id/share` | Has share permission; valid recipient and scope | Read-only share recipient grants access to others |
| `GET /documents/:id/export` | Has export permission; filters accompanying data; protects download link | Read permission treated as export permission |
| `POST /documents/bulk-update` | Each item has update permission and valid state | Checking only the first item |
| GraphQL resolver / WebSocket | Applies the same resource policy | Protecting REST while leaving other paths open |
| Worker / scheduled job | Binds valid subject/actor, tenant, action, and grant | Using a full-privilege service account to bypass limits |

### Bulk operations and per-object permissions

Suppose An requests an update for `[D-10, D-20, D-30]`, but only has permission on D-10 and D-30.

There are two clearly defined handling approaches:

1. **All-or-nothing:** if permission is missing on any single object, reject the entire request and write nothing.
2. **Partial success:** update only the permitted objects and return per-item results per the API contract; do not leak metadata about forbidden objects.

Whichever approach you choose, never check D-10 and then update the whole list. For atomic requests, **reconcile the requested ID set against the permitted object set**, handling duplicate IDs, non-existent records, and concurrent changes. For bulk deletions or edits, use transactions or equivalent mechanisms to prevent unintended partial writes.

### Signed URLs and object-storage items

An API might block direct file retrieval yet return a **reusable download URL** to an unauthorized user. When generating download links, the server must verify permission on the specific file and constrain lifetime, scope, and forwardability as needed. If permissions are revoked, determine whether existing links remain valid or must be revoked/re-evaluated.

Never treat an object-storage key or hard-to-guess URL as a substitute for object-level authorization.

## 7. Horizontal least privilege and delegation

A user may ask a service to export a report or grant a colleague access to a document. This scenario easily causes **horizontal scope expansion** if the system fails to separate identities and delegated grants.

For example, An can only read report R-10 in tenant A. `export-worker` is delegated to generate a PDF on An's behalf. The worker may have a service account allowed to connect to the system, but that does not authorize it to read R-11, R-12, or tenant B documents.

All of the following must be verified together:

- **Actor:** the service or person actually making the call.
- **Delegated subject:** An, if the service is acting on An's behalf.
- **Grant:** delegation scope matching `report.read`, exact R-10, exact tenant, still valid.
- **Original authorization:** An still holds read access to R-10 when required by policy.
- **Actual action and resource:** the worker does not use R-10's grant to read R-11 or export another tenant's data.

Passing a self-asserted `userId` header is insufficient to prove delegation. For long-running tasks, define re-checks of membership/grants at execution time, especially when permissions may have been revoked.

Separating identities also enables auditing **who requested**, **who executed**, **on which resource**, and **under which grant**. Horizontal boundaries must be preserved across every microservice hop and background job.

## 8. Common mistakes

| Mistake | Why it causes horizontal escalation | Mitigation |
| --- | --- | --- |
| Checking role then reading by any ID | Users with the same role read each other's documents | Check permission on the exact resource ID |
| Trusting client-sent `ownerId` or `tenantId` | Client forges ownership/tenant relationships | Load resource and membership from server |
| Using a global role across multiple tenants | Tenant A permissions bleed into B | Scope roles to tenant membership |
| Filtering list queries by tenant only | Members see all colleagues' data | Filter by ownership/ACL/project and ABAC |
| Protecting only the detail endpoint | List, export, GraphQL, or workers still leak | Apply consistent policy across all execution paths |
| Inferring `share/export` from `read` | Data spreads beyond its original scope | Authorize per action |
| Allowing `PATCH` on every field | Editor modifies ACL, owner, classification | Field allowlist and separate admin actions |
| Checking only the first item in bulk | Whole batch is authorized from a single object | Check every object and use transactions |
| Stale cache/grants after revocation | Subject keeps reading data after losing access | Design proper expiration/revocation and cache keys |
| Relying on unguessable UUIDs as primary defense | IDs leaked via links, responses, or logs are exploited | Enforce authorization on every request |
| Check-then-write inconsistency | Resource changes owner/tenant or ACL changes after check | Appropriate transactions, versioning, or re-evaluation |
| Assuming admins have unrestricted access | An admin exceeds their delegated scope | Explicit admin rules, scopes, and audits |

When membership, ACLs, or mandatory context attributes cannot be retrieved, the system must **not execute** the action per *fail closed*. Policy load failures may return `503`, whereas actual lack of permission usually returns `403`; never treat "unable to evaluate" as ALLOW.

For resources whose existence must not be disclosed, you can return `404` instead of `403` per the API contract. Choice of HTTP status code does not replace server-side authorization checks.

## 9. Testing and auditing by object scope

A horizontal least-privilege test suite must include **at least two users with the same role but different resource scopes**, plus objects belonging to another tenant. Testing only admin vs. viewer may catch vertical escalation while missing BOLA.

Suppose:

```text
tenant A:
  An   = editor, owner D-10, shared on D-20 for read-only
  Binh = editor, owner D-20
  D-30 belongs to private project P-3, not shared with An

tenant B:
  Chi  = editor, owner D-40

Actions to test: document.read, document.update,
                 document.share, document.export
```

| Case | Subject and request | Expected |
| --- | --- | --- |
| 1 | An `read` D-10 | ALLOW if remaining conditions hold |
| 2 | An `update` draft D-10 | ALLOW if remaining conditions hold |
| 3 | An `read` D-20 (shared read) | ALLOW |
| 4 | An `update` D-20 (shared read-only) | **DENY** |
| 5 | An `read` D-30 (not shared) | **DENY** |
| 6 | An `update` D-40 in tenant B | **DENY** |
| 7 | Binh `update` own D-20 | ALLOW if state is valid |
| 8 | An `share` D-20 owned by Binh | **DENY** if grant is read-only |
| 9 | An calls bulk update `[D-10, D-20]` | D-20 is not updated; response follows batch contract |
| 10 | An searches for "D-30" | No out-of-scope D-30 metadata leaked |
| 11 | An sends `ownerId` set to their own ID | No privilege gain; DENY if unauthorized |
| 12 | An's share on D-20 is revoked, then retried | **DENY** per validity policy |
| 13 | An calls export or downloads via old link | Controlled by export/download policy and grants |
| 14 | An reads D-20 via GraphQL/WebSocket/job | Same object-level boundaries as REST |
| 15 | Tenant A membership is deactivated | **DENY** as soon as permission is invalidated |
| 16 | Two concurrent requests change owner and edit doc | Must not commit changes violating policy |

Test against the **real API** and database, not only the `authorizeDocument` function. When expecting DENY, verify no records were modified, no forbidden fields/metadata were returned, and no export files or downstream events were created.

### Auditing for investigation

An audit event can include:

```json
{
  "actorId": "user-An",
  "tenantId": "tenant-A",
  "action": "document.update",
  "resourceType": "document",
  "resourceId": "D-20",
  "decision": "DENY",
  "reasonCode": "OBJECT_ACCESS_DENIED",
  "policyVersion": "document-v3",
  "correlationId": "req-782"
}
```

Monitor indicators such as a single user probing many out-of-scope IDs, sudden spikes in DENY decisions, or repeated requests after permission revocation. Log necessary metadata, without logging tokens, secret keys, or unnecessary document content.

**Auditing does not replace enforcement:** logging an unauthorized request after data has leaked is already too late. The enforcement point must block the action before returning or modifying data.

## 10. Scenario exercise

A CRM platform has two tenants, A and B:

- Lan is `sales` in tenant A, granted `customer.read` and `customer.update` on **customers assigned to her**.
- Minh is also `sales` in A, assigned a different customer list.
- Ha is `sales` in tenant B.
- Lan was shared **read** access by Minh on customer C-20, without edit or export rights.
- Customer C-10 is assigned to Lan, C-20 to Minh; C-30 belongs to tenant B.
- A manager in tenant A is allowed to view all customers belonging to teams they manage, but holds no automatic rights in tenant B.

**Determine the decision and explain:**

| Request | Result |
| --- | --- |
| Lan reads C-10 | **ALLOW** if membership is active |
| Lan updates C-10 | **ALLOW** if fields and state are valid |
| Lan reads C-20 | **ALLOW** due to read grant |
| Lan updates C-20 | **DENY** because grant is read-only |
| Lan exports C-20 | **DENY** if not granted `customer.export` |
| Lan reads C-30 in B | **DENY** due to tenant isolation |
| Minh updates C-10 | **DENY** if no valid assignment/share relationship exists |
| Manager A views customers of an unmanaged team | **DENY** as outside management scope |
| Lan calls bulk update `[C-10, C-20]` | C-20 is not updated; response depends on batch contract |

**Follow-up question:** If Manager A needs read access to C-10 and C-20 for three days to cover for Minh, what should be granted?

**Hint:** Grant read access scoped specifically to the relevant customer set or team, restricted to tenant A and a three-day expiration; do not promote the manager to global admin. Enforce permissions on the server, record audit events, and revoke the grant once the work finishes.

## Key takeaways

**Horizontal least privilege** requires bounding permissions to the **exact resources, teams, projects, and tenants** needed, even when users share the same role. To prevent horizontal escalation such as **BOLA/IDOR**, combine RBAC with object-level permissions and ABAC conditions, enforce checks on the server across all entry points, scope list/search queries properly, and verify per-item permissions in bulk/export operations. Successful login, holding the right role, or knowing an object's ID are never sufficient to grant access.
