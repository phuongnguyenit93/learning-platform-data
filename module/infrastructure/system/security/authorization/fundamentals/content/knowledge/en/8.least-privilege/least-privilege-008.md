# Action-based least privilege — Granting permissions only for truly required operations

> **Chapter:** Least privilege  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Topic:** Applying the **Principle of Least Privilege** at the **action** level: each subject may perform only the exact business operations needed for their job, on the right resources, within the right scope and conditions.

An employee who only needs to edit the content of their own document should not implicitly hold permission to **delete documents**, **change owners**, **share publicly**, or **bulk export data**. Those operations carry different sensitivity levels and consequences. If a system bundles all of them into a single `document.manage` permission, granting permission to "edit a title" can accidentally unlock several dangerous capabilities.

**Action-based least privilege** designs and enforces permissions around **specific business actions**. It works alongside the other authorization dimensions: **subject** (who is requesting), **resource** (which object), **context** (under what conditions), and **decision** (allow or deny). Splitting actions alone does not guarantee safety; the system must also enforce permissions properly on the server, verify tenant and object boundaries, govern policies, audit activity, and test paths that could bypass restrictions.

After this lesson, learners will be able to:

- Explain how action-level permissions reduce risk from overly broad grants.
- Split a feature into actions with **distinct business semantics and risk levels**.
- Design a role–action matrix combining RBAC, ABAC, object permissions, and tenant scope.
- Implement server-side authorization checks for the **exact action**, avoiding inferring permissions from HTTP methods, UI state, or another action.
- Test functional privilege escalation, unauthorized object access, temporary grants, and revoked permissions.

## 1. What does least privilege at the action level mean?

The principle of least privilege states that a subject should hold only **the permissions required to perform assigned duties**, for the required duration and scope. Applied at the action level, we ask:

> **Does this subject actually need to perform this specific action, on which resource type and which objects?**

Example in a document management application:

| Task | Minimum action likely needed | Permissions not automatically needed |
|---|---|---|
| View catalog of shared documents | `document.list`, `document.readSummary` | `document.readContent`, `document.export` |
| Read the content of a document | `document.readContent` | `document.updateContent`, `document.delete` |
| Rename a document they are drafting | `document.updateTitle` | `document.updatePermissions`, `document.publish` |
| Edit the content of their own draft | `document.updateContent` | `document.approve`, `document.share` |
| Approve a submitted document | `document.approve` per assignment | `document.updateContent`, `document.delete` |
| Download an authorized file | `attachment.download` or `document.download` | `document.exportBulk` |
| Export a data report | `report.export` with explicit data scope | `document.delete` or viewing all sensitive fields |
| Manage tenant members | `membership.invite` or `membership.changeRole` | `document.readPrivate` across all documents |

**Least privilege does not mean every organization must create hundreds of actions.** Split actions when there is a meaningful difference in sensitivity, impact, target object, approval responsibility, or auditing requirements. As systems grow more complex, consistent naming conventions and policy governance become essential to avoid an unmanageable "permission sprawl."

### Dimensions of least privilege

| Dimension | Question | Example |
|---|---|---|
| **Action** | Which operation is allowed? | Only `document.updateTitle` |
| **Resource** | On which resource? | Only `doc-42` in an assigned project |
| **Tenant** | Within which organization? | Only `t1`; never inferred in `t2` |
| **Field/data** | Which fields may be viewed or edited? | Change `title`, not `ownerId` |
| **Context** | Under what conditions? | Draft, unlocked, not overdue |
| **Time** | For how long is it valid? | Export permission only during an approved work session |
| **Delegation** | Can the permission be transferred? | Being able to read does not mean being able to share |

Action-based least privilege is **one component** of this model and does not replace the remaining conditions.

## 2. Define actions by business intent, not HTTP methods

An action must express the **security meaning of what the caller wants to do**. HTTP methods such as `GET`, `POST`, `PATCH`, and `DELETE` are merely protocol transport verbs.

| Example API | HTTP method | Action to check |
|---|---|---|
| `GET /documents/:id` | GET | `document.readContent` |
| `GET /documents/:id/summary` | GET | `document.readSummary` |
| `PATCH /documents/:id/title` | PATCH | `document.updateTitle` |
| `PATCH /documents/:id/content` | PATCH | `document.updateContent` |
| `POST /documents/:id/approve` | POST | `document.approve` |
| `POST /documents/:id/share` | POST | `document.share` |
| `POST /reports/export` | POST | `report.export` |
| `DELETE /documents/:id` | DELETE | `document.delete` |
| `PATCH /memberships/:id/role` | PATCH | `membership.changeRole` |

Notice that `POST /reports/export` functionally **reads and exports multiple records**, even though it uses POST. A `PATCH` endpoint can perform very different operations: renaming a title, changing an owner, adjusting share permissions, or transitioning approval status. If all of them share a single "PATCH permission," over-privileged access easily follows.

**Actions are defined by the server.** A client may request an endpoint or operation, but must never send `action=admin` or `permission=all` to trick the backend into treating it as authorized.

### Where should action granularity stop?

An action should be split out when at least one of the following differs:

1. **Different impact:** reading data differs from deleting or publishing it.
2. **Different accountability:** an author drafts, while a reviewer approves.
3. **Different data sensitivity:** reading a summary differs from reading salaries, national IDs, or confidential contents.
4. **Different control requirements:** exporting requires checking purpose, quotas, or approvals.
5. **Different external consequences:** emailing customers, transferring funds, or making links public.
6. **Different conditions and logging:** changing permissions may require MFA and stricter auditing than editing a title.

There is no need to invent a separate action for every UI button if they map to the same business operation, conditions, and risk. The goal is **enough clarity to grant minimal rights** while remaining straightforward to test and operate.

## 3. Why a broad `manage` permission causes bugs

Consider a simple system that initially defines only:

~~~text
document.view
document.manage
~~~

The `editor` role receives `document.manage` because editors need to edit documents. When the product later adds buttons for **Delete**, **External Share**, and **Bulk Export**, developers may reuse `manage` for all three operations. Suddenly, every editor gains capabilities that were never intended.

Possible consequences include:

- Someone permitted to edit content deletes an already-approved document.
- An internal viewer creates an external public share link.
- Someone permitted to read one document exports the entire repository.
- A member manager elevates their own role to a higher level.
- A service account that only needs to read sync results gains write/delete rights on resources.

A better approach is to **split actions by intent**:

~~~text
document.readSummary
document.readContent
document.updateTitle
document.updateContent
document.approve
document.share
document.delete
document.export

membership.invite
membership.changeRole
~~~

When a new feature is added, it gets a **new action**, an explicit authorization policy, tests, and deliberate grant decisions. Existing roles **do not automatically inherit new permissions** merely because a feature was deployed.

A helpful rule: **adding an action must be accompanied by deciding who is allowed to perform it**, never inherited by default from a broad catch-all permission.

## 4. Action-based permission matrix: separating role needs

Example document platform with **per-tenant** roles:

- **Reader:** reads content shared under policy.
- **Author:** reads and edits **drafts they own**.
- **Reviewer:** reads documents assigned for review and **approves submissions they did not author**.
- **Tenant admin:** manages memberships within the tenant; does not implicitly read private documents, export data, or edit content on behalf of authors.

The table below describes a role's **potential permissions**. Every "Conditional" cell still requires verifying the right resource, tenant, owner, status, assignment, and context.

| Action | Reader | Author | Reviewer | Tenant admin |
|---|:---:|:---:|:---:|:---:|
| `document.readSummary` | Conditional | Conditional | Conditional | Conditional |
| `document.readContent` | Conditional | Conditional | Conditional | Conditional |
| `document.updateTitle` | No | If owner and draft | No | Not by default |
| `document.updateContent` | No | If owner and draft | No | Not by default |
| `document.approve` | No | No | If assigned, no self-approval | Not by default |
| `document.share` | Requires separate grant | Requires separate grant | Requires separate grant | Requires separate grant |
| `document.export` | Requires separate grant | Requires separate grant | Requires separate grant | Requires separate grant |
| `document.delete` | Requires separate grant | Requires separate grant | Requires separate grant | Requires separate grant |
| `membership.changeRole` | No | No | No | Per admin policy |

This is an **example policy**, not a mandatory matrix for every product. The key architectural point is: **admins do not necessarily hold every permission on data**. Managing memberships and reading private data are two responsibilities that can and often should be separated.

### Per-tenant and per-object authorization

Suppose `u17` is an `author` in tenant `t1`, but only a `reader` in `t2`:

~~~text
doc-42: tenant=t1; owner=u17; status=draft; visibility=team
doc-43: tenant=t1; owner=u18; status=draft; visibility=private
doc-44: tenant=t2; owner=u20; status=draft; visibility=team
doc-45: tenant=t1; owner=u17; status=submitted; visibility=team
~~~

| Request | Result | Reason |
|---|---|---|
| `u17` updates title of `doc-42` | `ALLOW` | Author in t1, owner, and document is draft |
| `u17` updates content of `doc-43` | `DENY` | Not the owner |
| `u17` updates `doc-45` | `DENY` | Already submitted, no longer draft |
| `u17` updates `doc-44` | `DENY` | Only a reader in t2 |
| `u17` deletes `doc-42` | `DENY` | Update permission does not include delete |
| `u17` exports `doc-42` | `DENY` without dedicated export grant | Read permission does not include export |

RBAC defines **which roles may request an action**; ABAC adds **`ownerId`, `status`, `visibility`** conditions; per-object and tenant policies ensure proper scope. A valid role or token alone is not sufficient.

## 5. Writing policies with subject, action, resource, and context

Basic model:

~~~text
decision = evaluate(subject, action, resource, context, policy)
decision ∈ {ALLOW, DENY}
~~~

For `document.updateContent`:

~~~text
ALLOW when:
  subject is authenticated and account is active
  AND membership is active in the document's tenant
  AND role = author in that tenant
  AND document.ownerId = subject.id
  AND document.status = draft
  AND document is not locked
  AND current policy imposes no other blocking condition
Otherwise: DENY
~~~

For `document.approve`, the policy differs:

~~~text
ALLOW when:
  subject has valid membership in the same tenant
  AND role = reviewer
  AND document.status = submitted
  AND document.assignedReviewerId = subject.id
  AND document.ownerId != subject.id
  AND document is not locked by special conditions
Otherwise: DENY
~~~

Two actions may both require reading a document, yet **cannot unconditionally reuse the same update permission**. Preventing authors from approving their own documents is an example of **separation of duties**. This mechanism complements least privilege by preventing a single person from executing every sensitive step alone.

**Default deny:** undeclared actions or actions lacking an explicit granting rule are denied. Never treat "policy not applicable" or "PDP error" as an implicit `ALLOW`.

## 6. Dedicated, temporary, and scoped grants for sensitive actions

Some actions occur only occasionally, such as:

- `document.export` for an audit.
- `document.share` with an external partner.
- `document.delete` when a retention period expires.
- `membership.changeRole` during an approved administrative workflow.

Permanently assigning all of these to common roles leaves unused high-risk privileges active most of the time. Instead, you can design **time-bound, scoped grants**:

~~~json
{
  "subjectId": "u19",
  "tenantId": "t1",
  "resourceType": "document",
  "resourceId": "doc-42",
  "action": "document.export",
  "validUntil": "2026-11-29T10:00:00Z",
  "revoked": false,
  "approvalId": "approval-719"
}
~~~

Grants must originate from a protected workflow and a trusted source, never directly from a request made by the person asking for the grant. Policies must check **the exact action, subject, resource, tenant, active validity window, and non-revoked status**.

If an action targets a **collection of resources**—such as exporting thousands of documents—a grant for `doc-42` must never be interpreted as permission to export the whole tenant. Define dataset scope, per-record/field filtering, and corresponding approval rules.

For sensitive operations, permissions may additionally require MFA, recorded justification, dual approval, quotas, or re-authentication right before execution. These steps must be **server-enforced conditions**, not merely a UI checkbox.

## 7. Implementing action-based policies in TypeScript

The example below is a simple decision engine using the four roles from section 4 and document actions. Data about users, memberships, documents, and grants must be **loaded from trusted server-side sources**, never trusted from the client body.

~~~ts
type Role = "reader" | "author" | "reviewer" | "tenant_admin";
type DocumentAction =
  | "document.readSummary"
  | "document.readContent"
  | "document.updateTitle"
  | "document.updateContent"
  | "document.approve"
  | "document.share"
  | "document.export"
  | "document.delete";

type Subject = { id: string; suspended: boolean };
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
  visibility: "team" | "private";
  status: "draft" | "submitted" | "approved" | "archived";
  locked: boolean;
  assignedReviewerId: string | null;
};
type ScopedGrant = {
  subjectId: string;
  tenantId: string;
  resourceId: string;
  action: "document.share" | "document.export" | "document.delete";
  expiresAtMs: number;
  revoked: boolean;
};
type Context = {
  tenantId: string; // Selected tenant, format-validated
  nowMs: number;    // Trusted server clock
  grants: ScopedGrant[];
};
type Decision = {
  effect: "ALLOW" | "DENY";
  reason: string;
};

const allow = (reason: string): Decision => ({ effect: "ALLOW", reason });
const deny = (reason: string): Decision => ({ effect: "DENY", reason });

function canReadDocument(
  user: Subject,
  document: Document,
  membership: Membership
): boolean {
  // An assigned reviewer has read scope strictly for review.
  const assignedReviewer =
    membership.role === "reviewer" &&
    document.assignedReviewerId === user.id &&
    document.status === "submitted";

  return document.visibility === "team" ||
    document.ownerId === user.id ||
    assignedReviewer;
}

function hasScopedGrant(
  user: Subject,
  document: Document,
  action: ScopedGrant["action"],
  context: Context
): boolean {
  return context.grants.some(grant =>
    grant.subjectId === user.id &&
    grant.tenantId === document.tenantId &&
    grant.resourceId === document.id &&
    grant.action === action &&
    !grant.revoked &&
    grant.expiresAtMs > context.nowMs
  );
}

function decideDocumentAction(
  user: Subject,
  membership: Membership | null,
  document: Document,
  action: DocumentAction,
  context: Context
): Decision {
  // Mandatory guards precede all ALLOW branches.
  if (user.suspended) return deny("ACCOUNT_SUSPENDED");
  if (!membership?.active || membership.userId !== user.id) {
    return deny("NO_ACTIVE_MEMBERSHIP");
  }
  if (
    membership.tenantId !== context.tenantId ||
    document.tenantId !== context.tenantId
  ) {
    return deny("TENANT_MISMATCH");
  }

  switch (action) {
    case "document.readSummary":
    case "document.readContent":
      return canReadDocument(user, document, membership)
        ? allow("READ_GRANTED") : deny("READ_NOT_GRANTED");

    case "document.updateTitle":
    case "document.updateContent":
      return membership.role === "author" &&
        document.ownerId === user.id &&
        document.status === "draft" &&
        !document.locked
        ? allow("OWNER_DRAFT_UPDATE") : deny("UPDATE_NOT_GRANTED");

    case "document.approve":
      return membership.role === "reviewer" &&
        document.status === "submitted" &&
        document.assignedReviewerId === user.id &&
        document.ownerId !== user.id &&
        !document.locked
        ? allow("ASSIGNED_REVIEWER_APPROVE") : deny("APPROVE_NOT_GRANTED");

    case "document.share":
    case "document.export":
      return canReadDocument(user, document, membership) &&
        hasScopedGrant(user, document, action, context)
        ? allow("SCOPED_GRANT") : deny("SCOPED_GRANT_REQUIRED");

    case "document.delete":
      return document.status === "archived" &&
        !document.locked &&
        hasScopedGrant(user, document, action, context)
        ? allow("AUTHORIZED_ARCHIVED_DELETE") : deny("DELETE_NOT_GRANTED");

    default:
      return deny("UNKNOWN_ACTION");
  }
}
~~~

**Key points from this code:**

1. Each action has **its own branch**. There is no rule saying "having update implies having delete."
2. `updateTitle` and `updateContent` share business conditions in this example, yet remain **two distinct permissions** for clean granting, revocation, and auditing. If one should be granted without the other, split their respective branches.
3. The `tenant_admin` role does not automatically gain permission to edit content, delete, or export.
4. `document.export` and `document.share` require **an explicit grant for the action and resource**, even when the user already has read access to the document.
5. `document.approve` requires the assigned reviewer and forbids self-approval on one's own document.
6. Every `ALLOW` branch requires valid membership and tenant alignment, protecting operations from cross-organization access.

This is an **illustrative policy**. Production projects may require field-level read permissions, special restricted statuses, export quotas, multi-level approvals, and immediate grant revocation upon object state transitions.

### Distinguishing logical permission from editable fields

Even when the action is `document.updateTitle`, the server must **accept only the `title` field** and never pass the entire request body to update the record.

~~~ts
// Wrong: anyone allowed to edit title can also pass ownerId, tenantId, approved.
await repository.update(documentId, request.body);

// Right direction: endpoint accepts and writes only the permitted field.
const title = validateTitle(request.body.title);
await repository.updateTitleWithGuard({ tenantId, documentId, actorId, title });
~~~

If an API exposes a general `PATCH /documents/:id` endpoint, the backend must determine **which fields are actually changing** and verify permissions corresponding to each field group; never grant `document.updateTitle` and let arbitrary attributes be modified.

## 8. Server-side PEP enforcement by action

Hiding **Delete**, **Share**, or **Approve** buttons in the UI prevents accidental clicks, but does not stop direct API calls. A **Policy Enforcement Point (PEP)** must verify permissions on the server; a **Policy Decision Point (PDP)** evaluates policies; and tenant, role, owner, and document status attributes must come from trusted sources such as a **PIP**.

~~~mermaid
flowchart TD
    A[Client requests business action] --> B[Authentication identifies subject]
    B --> C[PEP maps route to action]
    C --> D[Load membership and resource by tenant]
    D --> E[PDP evaluates subject action resource context]
    E --> F{ALLOW for exact action?}
    F -- No --> G[PEP denies]
    F -- Yes --> H[PEP validates fields and enforces conditions]
    H --> I[Execute data or workflow operation]
    I --> J[Audit decision and outcome]
    G --> J
~~~

Example dedicated endpoint for `document.updateTitle`:

~~~ts
async function patchDocumentTitle(request: Request) {
  const actor = request.authenticatedUser;
  if (!actor) return http(401);

  const tenantId = parseTenantId(request.params.tenantId);
  const documentId = parseDocumentId(request.params.documentId);
  if (!tenantId || !documentId) return http(400);

  const membership = await memberships.findForUser(actor.id, tenantId);
  const resource = await documents.findByIdAndTenant(documentId, tenantId);
  if (!membership || !resource) return http(404);

  const decision = decideDocumentAction(
    actor, membership, resource, "document.updateTitle",
    { tenantId, nowMs: Date.now(), grants: [] }
  );
  if (decision.effect !== "ALLOW") return http(403);

  const title = validateTitle(request.body.title);

  // Repository must re-enforce owner/tenant/status guards at write time.
  const updated = await documents.updateTitleWithGuard({
    actorId: actor.id, tenantId, documentId, title
  });

  return updated ? http(204) : http(409);
}
~~~

`parse...`, `findForUser`, and `findByIdAndTenant` are server-side validation and data-loading steps; values like `role`, `ownerId`, and `status` are never taken from the user's request body. Every endpoint must map to **its exact action**; copying `document.readContent` middleware onto an export or delete endpoint introduces a vulnerability if dedicated action checks are forgotten.

Status `401` is typically used when unauthenticated; `403` when authenticated but lacking permission; `404` may be used when avoiding disclosing the existence of out-of-scope objects. Status mapping should stay consistent with the API contract.

## 9. Protecting action permissions at write time

An authorization check prior to an update statement **does not guarantee** the conditions still hold when data is written. For instance, an author receives `ALLOW` to edit a title while the document is `draft`, but the approval workflow transitions it to `submitted` right before the write. If the repository issues an unconditional update, the permission is exercised past its valid window: a **TOCTOU (time of check to time of use)** flaw.

PostgreSQL SQL example illustrating write-time guards for the **exact action `document.updateTitle`**:

~~~sql
-- $1: validated new title
-- $2: parsed documentId from route
-- $3: parsed tenantId from route
-- $4: actorId from verified session
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND d.owner_id = $4
  AND EXISTS (
    SELECT 1
    FROM memberships AS m
    JOIN users AS u ON u.id = m.user_id
    WHERE m.tenant_id = d.tenant_id
      AND m.user_id = $4
      AND m.role = 'author'
      AND m.active = TRUE
      AND u.suspended = FALSE
  )
RETURNING d.id;
~~~

If the conditions no longer hold, the statement updates zero rows. When revocation must take effect immediately even under concurrent transactions, evaluate appropriate isolation levels, locking, or synchronization; a single prior check does not eliminate all race conditions.

**Core rule:** `document.updateTitle` applies strictly to updating `title`. Changing owner, approval status, or sharing permissions requires separate actions, guards, and write statements.

## 10. Which permissions must be checked when an operation has multiple effects?

A single business operation can trigger multiple effects:

- `document.publish` may change status, generate a public URL, and trigger notifications.
- `project.archive` may remove edit rights across many child documents.
- `report.export` may read thousands of records, multiple fields, and generate a downloadable file.
- `membership.changeRole` may give another person access to sensitive objects.

Never automatically expand one narrow permission into other side effects. There are two sound design patterns:

1. **Composite action with its own policy:** e.g., `document.publish` is allowed only when the caller holds the publisher role and mandatory steps/approvals are complete. The backend executes the side effects defined in that action's contract.
2. **Intersection of multiple permissions:** e.g., exporting a report requires `report.export` plus permission to read the included records and fields.

The choice must be explicit, consistent, and tested. **Three internal function calls do not automatically require three separate client permissions**; however, every sensitive effect must be governed by a meaningful business policy rather than coming along "for free."

### The export case

If a user holds `document.readContent` on `doc-42`, they must not thereby be permitted to call:

~~~text
POST /reports/export
{ "tenantId": "t1", "includeAll": true }
~~~

A safe export policy may require:

- An active `report.export` grant for the tenant, report type, and permitted purpose.
- Exported records limited strictly to resources the caller is permitted to read.
- Sensitive fields included only when corresponding field-level permissions are met.
- Volume limits, expiration windows, and auditing where appropriate.
- Dedicated access control on the resulting file; download links must not live forever.

An `ALLOW` for export must never become a license to "read the whole database."

## 11. Least privilege for service accounts and delegated permissions

Subjects are not only humans. A job or service calling an API also needs action-level least privilege.

Examples:

| Service | Responsibility | Needed permissions | Unneeded permissions |
|---|---|---|---|
| `indexer` | Read indexable documents | `document.readForIndex` within scope | `document.delete`, `membership.changeRole` |
| `notifier` | Send alerts about approved docs | `document.readNotificationMetadata` | `document.readSensitive`, `document.export` |
| `backup-reader` | Read authorized backup sources | `backup.read` on defined set | `document.publish`, `membership.manage` |
| `export-worker` | Generate file for approved job | `report.export.execute` within job scope | Arbitrary export across all tenants |

Service permissions must constrain machine identity, tenant, action, resource type, and validity window. Giving an API token broad scopes simply because "the service runs internally" is a serious risk.

When a backend **acts on behalf of a user**, two layers of authority must be checked:

- Is the service allowed to **perform that kind of operation**?
- Is the originating user or delegation grant allowed to act **on that specific resource**?

Executing solely with the service's elevated privileges while ignoring the originating user's rights creates a **confused deputy** vulnerability. Delegation must be explicitly scoped so a service never expands privileges merely because it has technical database access.

### Actions in OAuth scopes vs. business policies

Access token scopes can restrict which actions a client may request, such as `documents.read` or `documents.write`. However, a broad `documents.write` scope **does not prove** the user may edit `doc-42` in `t1`. The backend must still check role, owner, tenant, and context.

Think of **effective permissions** as the intersection of all relevant constraints: token/client scope, user/service permissions, object rules, and policy. Holding a valid scope alone is never enough to skip object-level authorization.

## 12. Action governance: permission lifecycle and auditing

Least privilege must be maintained as products and organizations evolve. At minimum, establish a process covering:

1. **Clear, stable action names:** `document.updateTitle`, `document.approve`; avoid overusing `*` or `manageAll`.
2. **Assign business owners to policies:** who decides which permissions an action requires?
3. **Grant via controlled roles or scoped grants:** grantors must be authorized to grant, with no self-escalation via grant APIs.
4. **Periodic reviews:** which roles carry unused actions; which service accounts have overly broad scopes.
5. **Revoke when no longer needed:** triggered by team departure, role change, task completion, or contract end.
6. **Version policies and regression-test:** new actions must not unintentionally inherit legacy permissions.
7. **Audit sensitive access:** record who requested which action, on which resource and tenant, the decision, and whether execution succeeded.

Example audit record:

~~~json
{
  "timestamp": "2026-11-28T10:00:00Z",
  "requestId": "req-91f4",
  "subjectId": "u17",
  "tenantId": "t1",
  "action": "document.delete",
  "resourceType": "document",
  "resourceId": "doc-42",
  "decision": "DENY",
  "reasonCode": "SCOPED_GRANT_REQUIRED",
  "policyVersion": "documents.v4",
  "enforcementResult": "BLOCKED"
}
~~~

`decision=ALLOW` and `enforcementResult=COMPLETED` are not synonymous. A decision may allow an action at check time, yet the DB write may still be blocked because state changed concurrently. Audit logs should distinguish these two outcomes.

Never log access tokens, passwords, sensitive document contents, or full payloads merely to record an authorization event. Govern log access, retention, and client-facing error details according to data protection policy.

## 13. Typical failures when action-based least privilege is missing

| Failure | Consequence | Mitigation |
|---|---|---|
| Single `document.manage` permission | Editing documents accidentally permits share/delete/export | Split actions by business operation |
| Treating `HTTP method = permission` | `PATCH` to rename and `PATCH` to change owner are treated identically | Map routes/fields to explicit actions |
| Admin role has global `*` | Tenant A admin can access tenant B | Tenant-bound roles, explicit scopes, and guardrails |
| Inferring delete from update | Authors can delete approved documents | Never infer permissions across actions unless policy defines it |
| Client sends `permission=approve` | Non-reviewers can approve | Server checks actor and assignment |
| Shared PATCH endpoint without field checks | Permitted to edit title, edits `ownerId` too | Validation and field allowlisting/authorization |
| Granting export to all readers | Data leaked via bulk reports | Separate export permission, per-record/field filtering |
| Permanent grants for short-term tasks | Users keep sensitive rights after work ends | Time-bound grants, revocation, and auditing |
| UI-only permission checks | Direct API calls bypass checks | Server-side PEP enforcement |
| Service acts with system privileges on user's behalf | Users make service exceed their rights | Check delegation scope against original actor |
| Overly broad decision cache | Reuses `ALLOW` from another action/resource | Key caches and invalidate by action, resource, tenant, and policy |
| Policy engine fails open | Unauthorized access granted when source is unavailable | **Fail closed** and return appropriate error |

Several of these belong to **Broken Function Level Authorization** (higher-privileged action than permitted) or **Broken Object Level Authorization** (right function, wrong object). Action-based least privilege prevents the first class; resource and tenant checks prevent the second. Both are required.

## 14. Testing actions with contrasting scenario pairs

Set up at least two tenants and multiple subjects for testing:

~~~text
Tenant t1:
  u17: author
  u18: author
  u19: reviewer
  u21: tenant_admin
  doc-42: owner=u17, draft
  doc-43: owner=u18, draft
  doc-45: owner=u17, submitted, assignedReviewer=u19

Tenant t2:
  u17: reader
  u20: tenant_admin
  doc-44: owner=u20, draft
~~~

| Scenario | Expected outcome |
|---|---|
| `u17` updates title of `doc-42` | `ALLOW` if document is unlocked |
| `u17` updates content of `doc-43` | `DENY` because not owner |
| `u17` updates title of `doc-45` | `DENY` because already submitted |
| `u17` approves `doc-45` | `DENY` because not assigned reviewer |
| `u19` approves `doc-45` | `ALLOW` if other conditions hold |
| Reviewer is owner of a submitted document | `DENY` if policy forbids self-approval |
| `u21` changes another member's role in t1 | `ALLOW` only when all admin and anti-self-escalation checks pass |
| `u21` edits content of `doc-42` | `DENY` without matching author/owner role |
| `u17` updates `doc-44` in t2 | `DENY` because role is reader in t2 |
| `u17` exports `doc-42` without grant | `DENY` |
| `u17` holds export grant for `doc-42` | `ALLOW` export of that object if read access and grant remain valid |
| Reusing `doc-42` export grant to export `doc-43` | `DENY` |
| Using a t1 grant in t2 | `DENY` |
| Expired or revoked grant | `DENY` |
| Client sends `role=admin`, `ownerId=u17` in body | No privilege increase |
| Changing URL action from `updateTitle` to `delete` | No permission inferred; default deny |
| Resource locked or grant revoked before write | No unauthorized execution |
| Operation invoked via GraphQL, batch, or background job | Same action and resource policies enforced |

Test at two layers:

**Policy unit tests** across `subject/action/resource/context` combinations; verify outcomes differ when changing only action, status, owner, or tenant.

**Integration/API tests** calling real endpoints directly; verify the PEP maps the right action, returned data or DB writes stay within scope, client fields never grant permissions, and alternate call paths do not bypass checks.

Example unit test:

~~~ts
const actor = { id: "u17", suspended: false };
const membership = {
  userId: "u17",
  tenantId: "t1",
  role: "author" as const,
  active: true
};
const document = {
  id: "doc-42",
  tenantId: "t1",
  ownerId: "u17",
  visibility: "team" as const,
  status: "draft" as const,
  locked: false,
  assignedReviewerId: null
};
const context = { tenantId: "t1", nowMs: Date.now(), grants: [] };

expect(decideDocumentAction(
  actor, membership, document, "document.updateTitle", context
).effect).toBe("ALLOW");

expect(decideDocumentAction(
  actor, membership, document, "document.delete", context
).effect).toBe("DENY");

expect(decideDocumentAction(
  actor, membership, document, "document.export", context
).effect).toBe("DENY");
~~~

These tests demonstrate that **the same subject and resource yield different outcomes for different actions**. Full system testing must also test BOLA/IDOR defenses by swapping document and tenant IDs, as well as privilege revocation prior to execution.

## 15. Practice exercise: designing sufficiently granular actions

You are designing a contract management application. A `contract_editor` needs to draft contract contents; a `reviewer` needs to approve them; a tenant admin needs to invite members. The system also supports exporting contracts to PDF, sending partner links, and deleting contracts.

Answer the following:

1. Why is granting a single `contract.manage` permission to editors dangerous?
2. At a minimum, which actions should be separated to distinguish drafting, approving, sharing, exporting, and deleting?
3. A reviewer holds `contract.approve` on an assigned contract. Do they automatically gain `contract.updateContent`?
4. An editor in tenant A has `contract.updateContent` on their contract. Can they edit a contract with the same ID in tenant B?
5. An editor is allowed to change `title`, but submits a body containing `approved=true`, `ownerId`, and `shareToPublic=true`. What must the API do?
6. A user with `contract.readContent` wants to export all contracts in a tenant. What additional checks are required?
7. A `contract.share` permission was granted until end-of-day and has expired. Should the PEP still accept it simply because a cache still holds `ALLOW` from the morning?
8. The contract creator is also assigned as reviewer and attempts self-approval. What safeguard should exist?
9. A service running under a system identity has export permissions, but the user calling the service only has permission to read one contract. Should tenant-wide export be allowed?
10. A new `contract.publish` feature is added to the product. Should it be automatically attached to the existing `contract.updateContent` permission?

**Suggested answers:**

1. Because a single overly broad permission could include approving, sharing, exporting, and deleting beyond drafting needs.
2. Likely `contract.readContent`, `contract.updateTitle`, `contract.updateContent`, `contract.approve`, `contract.share`, `contract.export`, and `contract.delete`; split further whenever business risk or accountability differs.
3. **No.** Approving and editing carry different responsibilities and conditions.
4. **No.** Permissions must be bound to the tenant and exact resource.
5. Accept only fields belonging to the granted action; reject or strip unauthorized fields per the API contract, and never write them to the DB.
6. Check a dedicated export action, tenant/dataset scope, per-record/field read permissions, quotas, and approvals where required.
7. **No.** Grant expiration and revocation/cache invalidation rules must be enforced.
8. A **separation of duties** rule: the approver must not be the author when policy forbids it, checked using trusted IDs.
9. **Not automatically.** The service must check the original actor's delegated scope and the actual export policy.
10. **No.** Create a dedicated `contract.publish` action with its own policy and tests matching the operation's impact.

### Self-check questions

**Does having write permission imply having delete permission?** No. Systems must define permissions per action explicitly; inferring permissions creates overly broad access.

**Why aren't admins automatically allowed to export all data?** Managing memberships and accessing sensitive data are distinct responsibilities. Business need dictates least privilege.

**Is an action-level permission enough to execute immediately?** Not yet. You must still check resource, tenant, status, relationships, and contextual conditions.

**Does hiding UI buttons stop users from calling APIs directly?** No. Enforcement must live on the server.

**What should happen to existing roles when a new action is added?** Do not grant it by default; evaluate need, deliberately update policies, and run regression tests.

**Key takeaway:** **Action-based least privilege** requires each permission to represent a **clear business operation**, granted to the right subject, on the right resource, tenant, time, and conditions. Systems must separate sensitive operations, **never infer permissions across actions**, control fields and side effects on the server, revoke unneeded privileges, and test both function-level and object-level controls.
