# Permission Naming — Clear, Consistent, and Safe Permission Names

> **Chapter:** Permission model  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS`  
> **Topic:** Designing **permission names** that accurately express the protected business action, support RBAC/ABAC, protect objects and tenants, enforce on the server, and govern policies long-term.

An application has a `document.write` permission. As features grow, this permission gets reused for editing titles, changing owners, public sharing, and publishing content. As a result, an editor who only needed to edit drafts gains high-risk operations that the system never intended to grant separately.

The root cause lies not only in execution code, but also in **an overly vague permission naming model**. If a permission fails to state which action is being guarded on which resource type, development teams struggle to write consistent policies, review least privilege, and test newly added capabilities.

**Permission naming** is the practice of establishing meaningful, stable naming conventions that distinguish protected operations. For instance:

~~~text
document.readContent
document.updateTitle
document.updateContent
document.approve
document.shareExternal
document.delete
document.exportBulk
~~~

These names **do not grant permissions on their own**: they are identifiers of the capability to request an action. The final decision still depends on **subject, action, resource, context**, and active policies.

After this lesson, you can:

- Distinguish **permission name**, **role**, **action**, **scope**, **resource identifier**, and `PERMIT`/`DENY` outcomes.
- Design `resource.action` or `domain.resource.action` conventions suited to business logic.
- Choose permission granularity to avoid overly broad `manage`, `write`, or wildcard permissions.
- Build a stable permission registry; map APIs/fields/jobs to exact permissions.
- Manage permission names when renaming, splitting, merging, deprecating, or adding actions without implicit privilege escalation.
- Write TypeScript/SQL examples and tests preventing permission confusion, missed tenant checks, and BOLA/IDOR.

## 1. What a Permission Name Is, and What It Is Not

A **permission name** is a **stable identifier** used by a system to reference the right to perform a defined operation.

Example:

~~~text
permission = document.updateContent
~~~

This name may be:

- Attached to a role in RBAC.
- Written in an ABAC policy as the action to evaluate.
- Bound directly to a user/resource in an ACL or relationship policy.
- Used by a PEP to request a decision from a PDP.
- Recorded in audit logs to explain which action the user requested.

However, it **does not describe the complete authorization decision**. `document.updateContent` does not state who may edit, which document, in which tenant, or whether it is locked.

| Concept | Example | Meaning |
|---|---|---|
| **Permission name** | `document.updateContent` | Identifier of a policy-managed capability |
| **Action** | "Update document content" | Business behavior the API actually executes |
| **Role** | `editor` | Group of permissions managed by job function |
| **Role assignment** | `u17 -> editor@t1` | Who holds which role and within which scope |
| **Resource** | `doc42`, tenant `t1` | Specific object requiring verification |
| **Context** | `owner=u17`, `locked=false` | Conditions at request time |
| **Decision** | `PERMIT` or `DENY` | Policy evaluation outcome for a concrete request |

**Authentication** confirms `subject.id=u17`. Permission names and roles help **authorization** determine which actions that user may request. The PEP must still evaluate resource and context on the server; permission names do not replace that step.

### Permissions Are Not UI Button Names

An "Edit" button might invoke several different actions. Conversely, multiple screens, REST routes, or GraphQL mutations may call the same action. Permissions should attach to **business security semantics**, independent of button placement in the UI.

## 2. A Readable Permission Naming Convention

A common convention is:

~~~text
<resource>.<action>
~~~

When a system spans multiple bounded contexts or colliding resource names:

~~~text
<domain>.<resource>.<action>
~~~

Dots separate name segments; they **do not implicitly create an inheritance mechanism**. For instance, `document.read` is not synonymous with `document.readContent` or `document.readAll`, unless policy explicitly defines that relationship.

Examples:

| Name | Interpretation |
|---|---|
| `document.readSummary` | Read document summary information |
| `document.readContent` | Read document content |
| `document.updateTitle` | Update title only |
| `document.updateContent` | Update content |
| `document.approve` | Approve per workflow |
| `document.shareExternal` | Grant sharing access to external parties |
| `document.delete` | Delete document |
| `report.exportBulk` | Export multiple reports/datasets |
| `tenant.membership.invite` | Invite a member into a tenant |
| `tenant.membership.changeRole` | Change a member's role |
| `billing.invoice.refund` | Refund an invoice/payment per business rules |

No single separator is mandatory across all systems. Some products use `document:read`, `DOCUMENT_READ`, or URIs. Pick **one primary standard**, document its semantics, and apply it consistently across registries, policies, code, DBs, and audits.

### Recommended Rules

1. **Resource is a business noun:** `document`, `report`, `membership`, `invoice`.
2. **Action is a verb or verb + object:** `read`, `approve`, `changeRole`, `exportBulk`.
3. Use **resource type names**, never embedding specific resource IDs into permission names.
4. Use consistent casing; e.g., singular English nouns with camelCase action segments.
5. Names convey **permission meaning**, without embedding granted roles, HTTP methods, or allow states.
6. Published names are a **security contract**: changing semantics requires review and migration.
7. **Deny by default** for unregistered names or actions lacking policies.

A registry may use multi-tier names like `tenant.membership.changeRole`, while a smaller app only needs `membership.changeRole`. Both patterns are sound if standardized and unambiguous.

## 3. Good Permission Names vs. Misleading Names

| Vague or risky name | Why it falls short | Better name/design |
|---|---|---|
| `write` | Unclear which resource is written | `document.updateContent` |
| `document.manage` | May sweep in update, delete, share, export | Split individual business actions |
| `document.all` | Unclear scope and whether new actions auto-open | Grant each permission explicitly |
| `admin` | Role name, not a business action | `tenant.membership.changeRole` or clear admin actions |
| `isOwner` | Attribute/condition, not an action | `document.updateContent` + owner condition |
| `document.read.doc42` | Embeds resource ID into permission name | `document.readContent` + resource `doc42` at request time |
| `tenantA.document.read` | Hardcodes tenant in permission identifier | `document.readContent` + assignment `tenant=t1` |
| `canChangeStuff` | Impossible to audit or test accurately | `document.changeOwner`, `document.updateTitle` |
| `POST_/documents/:id` | Tied to HTTP transport/URL | `document.updateContent` or real action |
| `document.readOrDelete` | Combines two distinct risk levels | `document.readContent` and `document.delete` |
| `report.export_v2` | Version number in name without explaining semantics | Keep name stable; version policy/schema separately |
| `hasMfa` | Context condition, not a permission | `payment.refund` + MFA condition |
| `document:permission:write:other` | Unclear semantics, hard to standardize | Standardize name structure and document behavior |

Individual names may have business exceptions, provided exceptions have **clear definitions** rather than relying on developers interpreting them differently.

### Do Not Confuse Permission Names with Outcomes

`document.delete` is the name of the permission to check, not "deletion is allowed." Someone with a role holding this permission can still receive `DENY` if the document is in another tenant, under mandatory retention, or blocked by workflow state.

## 4. Choosing Granularity: From CRUD to Business Actions

CRUD names like `create`, `read`, `update`, `delete` work when actions have clear scope. Yet CRUD is often **insufficient** for operations with differing sensitivity.

Example:

~~~text
document.readSummary
document.readContent
document.updateTitle
document.updateContent
document.changeOwner
document.approve
document.publish
document.shareExternal
document.exportBulk
document.delete
~~~

With only `document.read` and `document.write`, it is hard to grant separate access for viewing metadata or updating only titles.

**When should permissions be split?**

- Different consequences: editing a draft differs from approving, publishing, or deleting.
- Different data: reading metadata differs from reading PII fields.
- Different scope: viewing one record differs from exporting thousands of records.
- Different accountable actors: author, reviewer, auditor, administrator.
- Different conditions: publish requires reviewed state; shareExternal requires external-sharing policy.
- Different audit/approval needs: refunds, transfers, or permission changes need tighter tracking.
- Need independent granting/revocation: one user group needs action A without action B.

**When should you avoid over-splitting?**

If two interactions are merely different presentations of the same action—with no difference in data, obligations, scope, or risk—they can share one permission. For example, a desktop "Save" button and a mobile "Save" button both calling `document.updateTitle` can share the action.

**The selection criterion is not the fewest permissions**, but the least privilege that remains governable, explainable, and testable.

## 5. Example Permission Catalog Design for a SaaS Platform

Suppose the application supports documents, reports, tenant memberships, and invoices:

| Resource | Permission | Protected behavior | Scope notes |
|---|---|---|---|
| Document | `document.list` | List visible documents | Filter list/search per resource |
| Document | `document.readSummary` | View title, creation time, brief summary | Excludes confidential content |
| Document | `document.readContent` | View permitted content | Depends on visibility, owner, tenant |
| Document | `document.updateTitle` | Change title | Restricts updated field |
| Document | `document.updateContent` | Edit content | May restrict to owner while draft |
| Document | `document.approve` | Approve assigned document | May prohibit self-approval |
| Document | `document.shareExternal` | Create share grant for external party | Requires dedicated policy |
| Document | `document.delete` | Delete document | Not inferred from update |
| Document | `document.downloadAttachment` | Download attached file | Not inferred from readSummary |
| Report | `report.read` | View a single report | Depends on report type |
| Report | `report.exportBulk` | Export multiple reports | Must filter records/fields |
| Tenant | `tenant.membership.invite` | Invite people into tenant | Scoped to administered tenant |
| Tenant | `tenant.membership.changeRole` | Change member's role | Guard against self-escalation |
| Invoice | `invoice.submit` | Submit invoice for approval | Creator, draft state |
| Invoice | `invoice.approve` | Approve assigned invoice | Reviewer differs from creator |
| Invoice | `invoice.refund` | Refund per workflow | Requires strict controls |

The **permission catalog** should include explanations for each name. Without a scope and output description, `report.exportBulk` could still be misinterpreted as "allowed to export all reports in all tenants."

### Roles and Independent Permissions

Illustrative RBAC matrix:

| Role in tenant | `document.readContent` | `document.updateContent` | `document.approve` | `report.exportBulk` |
|---|:---:|:---:|:---:|:---:|
| `viewer` | Conditional | No | No | No |
| `editor` | Conditional | Assigned/owned documents only | No | No |
| `reviewer` | Conditional | Not by default | For assigned documents | No |
| `auditor` | Conditional | No | No | With matching grant/scope |
| `tenant_admin` | Per data access policy | Not by default | Not by default | Not by default |

"Conditional" means **eligible for evaluation**, not a final `PERMIT`. Even a tenant admin does not automatically have access to all sensitive data simply because they manage memberships.

## 6. Do Not Embed Tenants, User IDs, or Resource IDs in Names

A permission name describes a **capability type**. **Grant scope** is managed separately:

~~~text
Permission:
  document.updateContent

Role:
  editor

Role assignment:
  subject=u17
  role=editor
  tenant=t1
  project=p1

Resource:
  document doc42
  tenant=t1
  project=p1
  owner=u17
  status=draft
~~~

During evaluation:

~~~text
ALLOW when:
  subject u17 is valid
  AND membership/assignment editor@t1/p1 is active
  AND role has document.updateContent
  AND doc42 truly belongs to t1/p1
  AND doc42.ownerId = u17
  AND doc42.status = draft
  AND doc42.locked = false
~~~

Do not create thousands of permissions like `document.updateContent.doc42`, `document.updateContent.doc43` per ID. That makes management unscalable and turns the permission catalog into a resource inventory.

To grant permissions per object, store **separate grants/ACLs**:

~~~text
grant:
  subject=u17
  permission=document.readContent
  resourceType=document
  resourceId=doc43
  tenantId=t1
  expiresAt=...
~~~

Similarly, in **ReBAC**, relationships like `memberOf(group-7)` or `groupCanRead(doc43)` are facts evaluated by policy; permission names need not encode every relationship edge ID.

### Scope Is Not an Arbitrary Suffix

Names like `document.readOwn` and `document.readAny` can be helpful **if the system treats them as two independent business permissions**, yet they must be defined carefully: "Own" by which DB owner field? "Any" across all documents in a tenant or across all tenants? Another option is keeping `document.readContent` and expressing scope/conditions separately in policy.

Both approaches work; what matters is **never letting a name suffix replace server-side owner/tenant checks**.

## 7. Verbs, Tense, and Semantic Stability

Name permissions after the **requested action**, not a state noun:

| Consider using | Instead of | Why |
|---|---|---|
| `document.approve` | `document.approved` | Permission to perform an action, not a status flag |
| `membership.changeRole` | `membership.isAdmin` | Role-changing action differs from current role condition |
| `invoice.refund` | `invoice.refunded` | Action differs from post-execution state |
| `document.shareExternal` | `document.isPublic` | Sharing and public visibility are not synonymous |
| `document.readContent` | `document.content` | Name includes a clear verb |
| `report.exportBulk` | `report.canExport` | Do not turn permission names into boolean results |

Some organizations place the verb first, like `read.document`. If consistent system-wide, that also works. Putting the resource first helps group actions by resource type in catalogs and audits.

### Avoid Renaming for Presentation Reasons

If the UI changes "Approve" to "Authorize," do not rename `document.approve`. Permission names are **technical keys and policy contracts**; localized display labels for admins belong in separate metadata.

Catalog sample:

~~~yaml
name: document.approve
description: Allows approving documents that passed workflow checks
resourceType: document
action: approve
sensitivity: high
ownerTeam: document-workflow
default: DENY
~~~

This is an **illustrative schema**, not lesson metadata. Never invent new names just because product tweaks UI wording.

## 8. Permission Names and HTTP Routes Must Map Explicitly

HTTP methods are request transport mechanisms; they are not permission names.

| Interface | Business action | Checked permission |
|---|---|---|
| `GET /tenants/:t/documents` | List documents | `document.list` |
| `GET /tenants/:t/documents/:id` | Read content | `document.readContent` |
| `GET /tenants/:t/documents/:id/summary` | Read summary | `document.readSummary` |
| `PATCH /tenants/:t/documents/:id/title` | Update title | `document.updateTitle` |
| `PATCH /tenants/:t/documents/:id/content` | Update content | `document.updateContent` |
| `POST /tenants/:t/documents/:id/approve` | Approve | `document.approve` |
| `POST /tenants/:t/documents/:id/share-external` | Share externally | `document.shareExternal` |
| `POST /tenants/:t/reports/export` | Export reports | `report.exportBulk` |
| `DELETE /tenants/:t/documents/:id` | Delete | `document.delete` |
| `PATCH /tenants/:t/memberships/:id/role` | Change member role | `tenant.membership.changeRole` |

`POST` for export means **reading and extracting data**, whereas `POST` for approve performs a **business state transition**. Both need different permissions.

**New APIs must declare permissions at design time.** If a publish route is added later, do not default to reusing `document.updateContent` just because both are write operations.

### Shared Multi-Field PATCH Endpoints

An endpoint like `PATCH /documents/:id` may accept `title`, `content`, `ownerId`, and `visibility`. If middleware only checks `document.updateTitle` and persists the entire body, users can change owners or enable unauthorized sharing.

Options:

- Split endpoints by action; or
- Map every modified field to its **required permission set** and check all of them before writing.

If a field cannot be mapped to a valid action, **reject changes to that field** via allowlist rather than letting the closest permission pass.

## 9. Read, List, Search, Download, and Export Are Not the Same

A group of permissions prone to overly broad naming is reading:

~~~text
document.list
document.search
document.readSummary
document.readContent
document.downloadAttachment
report.exportBulk
~~~

Differences among these actions:

- **List/search** can reveal IDs, titles, counts, facets, or snippets even without returning full content.
- **ReadSummary** may return only permitted metadata.
- **ReadContent** exposes an object's content.
- **DownloadAttachment** may issue signed URLs or stream files with separate expiration.
- **ExportBulk** can aggregate thousands of records, multiple fields, and generate long-lived files.

Not every system needs separate `list` and `search` permissions, yet when policies/sensitivity differ, separating them improves control. Permission to view one document **does not imply** permission to export an entire tenant.

If an API uses `document.readContent` for many output fields, the PEP must enforce **field-level authorization or projection** when some data is more sensitive than the rest.

## 10. Wildcards, Permission Groups, and Implicit Escalation Risks

Suppose the `editor` role is granted:

~~~text
document.*
~~~

When the system only has `document.readContent` and `document.updateContent`, a wildcard looks convenient. Yet once `document.delete` and `document.shareExternal` are added, the same wildcard automatically grants two new sensitive actions.

**This is permission drift risk**: user privileges expand without any role assignment change.

Options:

1. **Explicit permissions:** store concrete sets like `document.readContent`, `document.updateContent`.
2. **Explicit permission groups:** e.g., `document_editor_capabilities` with a reviewed list; adding members generates a diff requiring approval.
3. **Controlled wildcards:** reserved strictly for specialized roles, with clear policy, alerts, and reviews on every catalog change.

Avoid authorization checks like:

~~~ts
// WRONG: prefix-match can grant future actions.
function hasPermissionUnsafe(grants: string[], requested: string) {
  return grants.some(grant =>
    grant.endsWith("*")
      ? requested.startsWith(grant.slice(0, -1))
      : requested === grant
  );
}
~~~

If you want to allow a broad scope, define the exact **semantics and conditions** of that scope, never letting arbitrary prefix-matching strings turn into grants.

### Never Infer Permissions from Names

`document.updateContent` and `document.delete` share a prefix yet **have no automatic granting relationship**. `report.read` does not grant `report.exportBulk`. If a system has permission implications like `manage -> read`, declare and test them explicitly; **never use `startsWith` or `includes` on names to infer permissions**.

## 11. Building a Typed Permission Registry in TypeScript

Example of creating a **single-source-of-truth** catalog to minimize typos and prevent unknown actions from being implicitly granted:

~~~ts
const PERMISSIONS = {
  DOCUMENT_LIST: "document.list",
  DOCUMENT_READ_SUMMARY: "document.readSummary",
  DOCUMENT_READ_CONTENT: "document.readContent",
  DOCUMENT_UPDATE_TITLE: "document.updateTitle",
  DOCUMENT_UPDATE_CONTENT: "document.updateContent",
  DOCUMENT_APPROVE: "document.approve",
  DOCUMENT_SHARE_EXTERNAL: "document.shareExternal",
  DOCUMENT_DELETE: "document.delete",
  DOCUMENT_DOWNLOAD_ATTACHMENT: "document.downloadAttachment",
  REPORT_READ: "report.read",
  REPORT_EXPORT_BULK: "report.exportBulk",
  MEMBERSHIP_INVITE: "tenant.membership.invite",
  MEMBERSHIP_CHANGE_ROLE: "tenant.membership.changeRole"
} as const;

type Permission = typeof PERMISSIONS[keyof typeof PERMISSIONS];

const ALL_PERMISSION_NAMES = new Set<string>(
  Object.values(PERMISSIONS)
);

function parsePermissionName(value: unknown): Permission | null {
  if (typeof value !== "string") return null;
  if (!ALL_PERMISSION_NAMES.has(value)) return null;
  return value as Permission;
}
~~~

**Why is runtime validation also needed?** TypeScript checks values at compile time, not arbitrary strings arriving from APIs or DBs. If `document.administrateEverything` arrives unrecognized by the registry, the system **must never default to granting a high-privilege permission**.

Example metadata for code review:

~~~ts
type PermissionDefinition = {
  name: Permission;
  resourceType: "document" | "report" | "membership";
  description: string;
  sensitivity: "normal" | "high";
};

const PERMISSION_CATALOG: PermissionDefinition[] = [
  {
    name: PERMISSIONS.DOCUMENT_UPDATE_TITLE,
    resourceType: "document",
    description: "Update document title per policy",
    sensitivity: "normal"
  },
  {
    name: PERMISSIONS.DOCUMENT_APPROVE,
    resourceType: "document",
    description: "Approve assigned document",
    sensitivity: "high"
  },
  {
    name: PERMISSIONS.MEMBERSHIP_CHANGE_ROLE,
    resourceType: "membership",
    description: "Change member role in tenant",
    sensitivity: "high"
  }
];
~~~

A complete catalog needs an entry for **every** supported permission and test coverage. The snippet above shows only three entries to illustrate metadata.

### Enforcing Name Syntax

Names can be validated against a convention. For example, supporting two or three dot-separated segments with camelCase actions:

~~~ts
const PERMISSION_NAME_PATTERN =
  /^[a-z][A-Za-z0-9]*(?:\.[a-z][A-Za-z0-9]*){1,2}$/;

function hasValidNameSyntax(value: string): boolean {
  return PERMISSION_NAME_PATTERN.test(value);
}
~~~

**Valid syntax is not yet a valid permission**. `document.deleteAll` matches the regex, yet if unpublished in the registry, it still grants nothing. Check **both syntax and registry membership**, and rely on the registry for security decisions.

## 12. Policy Evaluation: Permission Name Is Necessary, Not Sufficient

Suppose tenant `t1` has `u17` as editor, and `doc42` is owned by `u17` and unlocked. For `document.updateTitle`, the PDP must check:

~~~text
PERMIT when:
  authenticatedSubject.id = u17
  AND account.active = true
  AND membership.userId = u17
  AND membership.tenantId = doc42.tenantId
  AND membership.active = true
  AND rolePermissions(editor) includes document.updateTitle
  AND doc42.ownerId = u17
  AND doc42.status = draft
  AND doc42.locked = false

Otherwise: DENY.
~~~

Roles and permissions come from RBAC; owner/locked conditions are ABAC or object-level; tenant scope prevents permissions from one organization from being used in another.

### TypeScript Decision Evaluation Example

~~~ts
type Role = "viewer" | "editor" | "reviewer" | "tenant_admin";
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
  status: "draft" | "submitted" | "approved";
  locked: boolean;
};

type Decision = {
  effect: "PERMIT" | "DENY";
  reason: string;
};

const ROLE_PERMISSIONS: Record<Role, ReadonlySet<Permission>> = {
  viewer: new Set([
    PERMISSIONS.DOCUMENT_READ_SUMMARY,
    PERMISSIONS.DOCUMENT_READ_CONTENT
  ]),
  editor: new Set([
    PERMISSIONS.DOCUMENT_READ_CONTENT,
    PERMISSIONS.DOCUMENT_UPDATE_TITLE,
    PERMISSIONS.DOCUMENT_UPDATE_CONTENT
  ]),
  reviewer: new Set([
    PERMISSIONS.DOCUMENT_READ_CONTENT,
    PERMISSIONS.DOCUMENT_APPROVE
  ]),
  tenant_admin: new Set([
    PERMISSIONS.MEMBERSHIP_INVITE,
    PERMISSIONS.MEMBERSHIP_CHANGE_ROLE
  ])
};

function decideDocumentTitleUpdate(
  subject: Subject,
  membership: Membership | null,
  document: Document,
  requestedTenantId: string
): Decision {
  if (subject.suspended) {
    return { effect: "DENY", reason: "ACCOUNT_SUSPENDED" };
  }
  if (!membership?.active || membership.userId !== subject.id) {
    return { effect: "DENY", reason: "NO_ACTIVE_MEMBERSHIP" };
  }
  if (
    membership.tenantId !== requestedTenantId ||
    document.tenantId !== requestedTenantId
  ) {
    return { effect: "DENY", reason: "TENANT_MISMATCH" };
  }
  const hasGrant = ROLE_PERMISSIONS[membership.role]?.has(
    PERMISSIONS.DOCUMENT_UPDATE_TITLE
  ) === true;
  if (!hasGrant) {
    return { effect: "DENY", reason: "PERMISSION_NOT_GRANTED" };
  }
  if (document.ownerId !== subject.id ||
      document.status !== "draft" ||
      document.locked) {
    return { effect: "DENY", reason: "RESOURCE_NOT_WRITABLE" };
  }
  return { effect: "PERMIT", reason: "OWNER_DRAFT_TITLE_UPDATE" };
}
~~~

This is an illustrative policy, not a mandatory rule for all enterprises. If a tenant admin may edit titles, **grant that action and its conditions explicitly**. Never assume the admin role holds every permission.

**`membership.role`, `document.ownerId`, and `document.locked` must be loaded by the server from authoritative sources.** If the client sends `role=editor` or `ownerId=u17`, policy must never use them as grounds.

### Authorization Check Path Must Be Clear

~~~mermaid
flowchart TD
    A[Client requests title change] --> B[PEP selects document.updateTitle]
    B --> C[Authentication obtains subject]
    C --> D[PIP loads membership and document by tenant]
    D --> E[PDP checks registry permission + role grants + ABAC]
    E --> F{Final PERMIT?}
    F -- No --> G[PEP blocks]
    F -- Yes --> H[PEP accepts only title field]
    H --> I[DB conditional update]
    I --> J[Audit outcome]
    G --> J
~~~

## 13. When One Request Affects Multiple Permissions

Sometimes a single endpoint must check **multiple actions**:

~~~json
{
  "title": "New Title",
  "ownerId": "u18",
  "visibility": "public"
}
~~~

If this is a generic PATCH, the change may require:

~~~text
document.updateTitle
document.changeOwner
document.shareExternal
~~~

**Never** check only `document.updateTitle` and write the entire body. Two safe options exist:

1. **Action-specific endpoints:** `PATCH /documents/:id/title` accepts only `title`.
2. **Generic endpoint with field-to-permission map:** identify modified fields, require all corresponding permissions, and reject unsupported fields.

Mapping approach:

~~~ts
const FIELD_PERMISSION = {
  title: PERMISSIONS.DOCUMENT_UPDATE_TITLE,
  content: PERMISSIONS.DOCUMENT_UPDATE_CONTENT,
  // ownerId and visibility require separate actions defined in registry.
} as const;

function unknownFieldIsForbidden(field: string): boolean {
  return !(field in FIELD_PERMISSION);
}
~~~

This snippet illustrates the idea, not a full PATCH validator. Production code must diff actually changed fields, validate schemas, enforce tenant/object/field-level policies, and execute atomically when business requires. For unsupported sensitive fields, **reject** rather than defaulting to `document.updateContent`.

## 14. Storing Permission Catalog, Role Grants, and Scope in the Database

Three kinds of data can be separated:

~~~text
permissions(permission_key, resource_type, action, description, status)
role_permissions(role_key, permission_key)
user_role_assignments(user_id, tenant_id, role_key, active, expires_at)
documents(id, tenant_id, owner_id, status, locked, ...)
~~~

Recommended design:

- `permission_key` is a **unique identifier**, with a unique constraint.
- `role_permissions` references existing permission keys; forbid writing arbitrary permission strings.
- `user_role_assignments` binds users to exact active tenants and roles.
- `documents.tenant_id` and resource attributes come from real data.
- Rights to modify `permissions` or `role_permissions` are sensitive administrative privileges; never let ordinary users write them directly.

Illustrative SQL querying candidate permissions by role:

~~~sql
-- $1: userId from authenticated session
-- $2: parsed tenantId
-- $3: valid permission name from server registry
SELECT EXISTS (
  SELECT 1
  FROM user_role_assignments AS a
  JOIN role_permissions AS rp
    ON rp.role_key = a.role_key
  JOIN permissions AS p
    ON p.permission_key = rp.permission_key
  WHERE a.user_id = $1
    AND a.tenant_id = $2
    AND a.active = TRUE
    AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
    AND p.permission_key = $3
    AND p.status = 'active'
) AS has_permission;
~~~

`has_permission=true` is only **one condition**. It does not prove the caller can edit any specific document, because the query has not checked the document's tenant, owner, lock state, or business constraints.

### Write-Time Action Guard Query

For a title update request, the SQL must verify permission and document conditions at update time:

~~~sql
-- $1: validated new title
-- $2: parsed documentId from route
-- $3: parsed tenantId from route
-- $4: actorId from authenticated session
UPDATE documents AS d
SET title = $1
WHERE d.id = $2
  AND d.tenant_id = $3
  AND d.owner_id = $4
  AND d.status = 'draft'
  AND d.locked = FALSE
  AND EXISTS (
    SELECT 1
    FROM user_role_assignments AS a
    JOIN role_permissions AS rp
      ON rp.role_key = a.role_key
    JOIN permissions AS p
      ON p.permission_key = rp.permission_key
    JOIN users AS u
      ON u.id = a.user_id
    WHERE a.user_id = $4
      AND a.tenant_id = d.tenant_id
      AND a.active = TRUE
      AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
      AND u.suspended = FALSE
      AND p.permission_key = 'document.updateTitle'
      AND p.status = 'active'
  )
RETURNING d.id;
~~~

In SQL, `'document.updateTitle'` must be a **registry-defined permission**, never a client-supplied string. The statement updates only `title`, preventing mass assignment.

When roles/permissions and data update concurrently, design appropriate transaction isolation, locking, or synchronization if immediate revocation is required. Write-time guards reduce **TOCTOU** risks, though they do not solve every distributed consistency issue on their own.

## 15. Permission Names, OAuth Scopes, and Service Accounts

In OAuth-based APIs, access tokens may carry scopes:

~~~text
documents.read
documents.write
~~~

**OAuth scopes are not necessarily internal business permissions.** A scope limits what a client may request, yet does not prove the user has access to `doc42` in tenant `t1`.

They can be mapped as:

~~~text
Token/client scope: documents.write
Internal permission: document.updateTitle
Resource/ABAC: owner=u17, tenant=t1, status=draft
Final decision: PERMIT or DENY
~~~

Even if a system uses permission names identical to OAuth scopes, **define contracts and scopes separately** for each layer. Never assume `documents.write` permits `document.delete` or `document.changeOwner`.

### Service Accounts

A `search-indexer` service may need `document.readForIndex` on indexable documents, yet never `document.shareExternal` or `document.delete`. Name service permissions after their **true purpose** with tight scopes so machine accounts do not accumulate broad rights.

When a service acts on behalf of a user, control:

- Service identity and right to perform that operation type.
- Original actor / valid delegation and resource scope.
- Tenant, expiration, and business conditions.
- Never using high service privileges to bypass user permissions (**confused deputy**).

Avoid naming shortcuts like `system.superAdminEverything`, unless it is a dedicated, specially designed administrative capability with matching safeguards.

## 16. Versioning and Renaming Permissions Without Opening Access

Permission names appear in role assignments, tokens, policies, DBs, caches, tests, audits, and APIs. Renaming them is therefore a **security migration**, not a simple string refactor.

Suppose a system currently uses:

~~~text
document.write
~~~

and wants to replace it with:

~~~text
document.updateTitle
document.updateContent
document.changeOwner
~~~

Do not blindly convert every `document.write` into **all three new permissions**. That could broaden access beyond the original intent.

A safe roadmap:

1. **Analyze old semantics:** what did `document.write` actually permit, on which routes?
2. **Define new permissions** with clear contracts; default DENY.
3. **Create a controlled compatibility matrix:** which roles truly need updateTitle, updateContent, changeOwner.
4. **Review permission deltas:** verify no role or service receives unintended new actions.
5. **Deploy PEPs checking the exact new actions** on all corresponding endpoints.
6. **Migrate grants explicitly:** add each permission to the right roles and tenants/scopes.
7. **Have a compatibility window if needed**, but never leave a "legacy write -> all future actions" alias indefinitely.
8. **Audit/version** policy change timestamps; run regression tests before and after deployment.
9. **Retire old permissions** once unused; check stale caches, tokens, and pending jobs.

### Pure Rename vs. Semantic Change?

| Change | Example | Handling |
|---|---|---|
| **Rename without semantic change** | `doc.read` -> `document.readContent` with exact same scope | Can map 1:1 with tested migration |
| **Split a broad permission** | `document.write` -> updateTitle + updateContent + changeOwner | Do not auto-grant all; review each role |
| **Merge permissions** | `document.readTitle` + `document.readSummary` into a new action | Verify merged dataset is no broader than old permissions |
| **Add action** | `document.shareExternal` | Default DENY for existing roles |
| **Change scope** | owner-based read -> tenant-wide read | Security change requiring new policy, review, and tests |

Do not put `v2` into a permission name just to indicate a policy revision; track **policyVersion** separately if semantics remain unchanged. If a new behavior carries **different security semantics**, creating a new permission is sensible rather than silently keeping an old name while changing its scope.

### Dangerous Aliases

A compatibility alias can inadvertently preserve broad access:

~~~text
legacy.document.write -> document.*
~~~

Avoid mapping "one legacy permission to all future permissions." If an alias is unavoidable, use a **reviewed, time-bounded, versioned map**, and verify no sensitive actions are added.

## 17. Managing Authority Over Catalog Edits and Grant Issuance

Permission naming ties directly into **policy governance**:

- Who can create new names?
- Who approves descriptions and sensitivity classifications?
- Who can add permissions to roles?
- Who can assign roles to users in a tenant?
- Who can declare wildcards or implication rules?
- Who can change endpoint permission mappings?
- Who can modify aliases/compatibility mappings?

A user allowed to edit document content **must not be able to register `document.delete` and grant it to themselves**. A tenant admin also does not necessarily have permission to modify the global system catalog.

In the **PAP/PEP/PDP/PIP** architecture:

- **PAP** manages the catalog, role–permission mappings, policy versions, and approval workflows.
- **PEP** maps requests to the canonical permission/action to check on the server.
- **PIP** fetches trusted roles, memberships, resources, owners/tenants, and context.
- **PDP** evaluates policies and returns the final decision.
- **Audit** records request, action/permission, policy version, decision outcome, and execution outcome.

Diagram:

~~~mermaid
flowchart TD
    A[Request from user or service] --> B[PEP selects canonical permission]
    B --> C[PIP loads role membership resource context]
    D[PAP supplies catalog and policy version] --> E[PDP evaluates]
    C --> E
    E --> F{Final PERMIT?}
    F -- No --> G[PEP denies]
    F -- Yes --> H[PEP executes exact action]
    H --> I[Data layer enforces conditions]
    G --> J[Audit]
    I --> J
~~~

Governance over **role grants** and the **permission catalog** must also enforce dedicated authorization checks; this prevents **privilege escalation via self-grant**.

## 18. Testing Permission Naming and End-to-End Enforcement

**Naming tests** catch configuration bugs. **Authorization tests** prove permissions are enforced accurately on resource/action/tenant on the server.

| Test case | Expected result |
|---|---|
| All permission names match syntax convention | PASS or clearly report invalid name |
| Catalog has duplicate names or conflicting descriptions | FAIL pre-deploy |
| API uses permission name absent from registry | FAIL build/test or DENY at runtime |
| Role `editor` has `document.updateTitle` but not `document.delete` | Delete is DENIED |
| New action `document.shareExternal` not yet granted to any role | Default DENY |
| Registry supports legacy alias | Does not map to new actions outside approved scope |
| `document.readContent` used for tenant-wide export | Caught as incorrect mapping |
| Client sends `permission=document.delete` in body | Does not alter server-selected action |
| Client sends `ownerId=u17` to claim access | Does not increase permissions |
| Tenant t1 editor edits t2 document | DENY despite valid permission name |
| t1 editor edits unowned document | DENY at object level |
| t1 editor edits locked document | DENY by ABAC |
| UI button hidden yet API called directly | PEP still blocks properly |
| Multi-field PATCH endpoint | Blocks fields outside granted permissions |
| Batch/export contains unauthorized record | Does not return or alter unauthorized data |
| Reuses cached ALLOW from another action | Does not grant access |
| Updates role/permission then revokes | Cache expires as designed |
| `PERMIT` decision yet DB write fails | Audit does not falsely log execution success |
| Policy engine/PIP unavailable | Does not fail-open |

### Catalog Unit Tests in Jest

~~~ts
test("permission catalog has no duplicate names", () => {
  const names = Object.values(PERMISSIONS);
  expect(new Set(names).size).toBe(names.length);
});

test("permission names follow consistent syntax", () => {
  for (const value of Object.values(PERMISSIONS)) {
    expect(hasValidNameSyntax(value)).toBe(true);
  }
});

test("unknown permissions are not valid", () => {
  expect(parsePermissionName("document.unknownAction")).toBeNull();
  expect(parsePermissionName("document.*")).toBeNull();
});

test("editor role does not have delete", () => {
  expect(
    ROLE_PERMISSIONS.editor.has(PERMISSIONS.DOCUMENT_DELETE)
  ).toBe(false);
});

test("updateTitle permission does not grant exportBulk", () => {
  expect(
    ROLE_PERMISSIONS.editor.has(PERMISSIONS.REPORT_EXPORT_BULK)
  ).toBe(false);
});
~~~

### Object/Tenant Decision Unit Tests

~~~ts
const u17: Subject = { id: "u17", suspended: false };
const memberT1: Membership = {
  userId: "u17",
  tenantId: "t1",
  role: "editor",
  active: true
};
const doc42: Document = {
  id: "doc42",
  tenantId: "t1",
  ownerId: "u17",
  status: "draft",
  locked: false
};

expect(decideDocumentTitleUpdate(
  u17, memberT1, doc42, "t1"
).effect).toBe("PERMIT");

expect(decideDocumentTitleUpdate(
  u17, memberT1, { ...doc42, ownerId: "u18" }, "t1"
).effect).toBe("DENY");

expect(decideDocumentTitleUpdate(
  u17, memberT1, { ...doc42, tenantId: "t2" }, "t1"
).effect).toBe("DENY");

expect(decideDocumentTitleUpdate(
  u17, memberT1, { ...doc42, locked: true }, "t1"
).effect).toBe("DENY");
~~~

**Catalog tests do not replace API tests.** Call real endpoints, swap resource IDs, tenants, bodies, and fields; verify status/responses/DB, including GraphQL, jobs, exports, and caches. For denied requests, verify **zero unauthorized effects** occurred.

## 19. Exercise: Designing Permission Naming for a Product

A contract management system has these features:

~~~text
View contract list
Read contract content
Edit title
Edit clauses
Submit contract for approval
Approve assigned contract
Send contract link to external partner
Download PDF file of a contract
Bulk export contracts
Delete contract
Manage member roles
~~~

Suppose there are four roles: `viewer`, `drafter`, `approver`, and `tenant_admin`, all assigned **per tenant**.

**Questions:**

1. Propose at least eight permission names using one consistent convention.
2. Why not use only `contract.read` and `contract.write`?
3. `drafter` needs to edit titles and clauses of contracts they draft. Should `contract.approve` be granted?
4. An `approver` can approve assigned contracts. Do they automatically gain permission to delete contracts?
5. Is `contract.downloadPdf` automatically synonymous with `contract.exportBulk`?
6. If `tenant_admin` only manages members, which permissions should be granted instead of `contract.manage`?
7. User `u17` has `contract.updateClause` in tenant A. Can that permission name apply in tenant B, and what should the authorization result be?
8. A PATCH updates `title` alongside `ownerId`. How must the system verify permission names and updated data?
9. Legacy permission `contract.manage` is assigned to `drafter`. When splitting into new permissions, should approve/delete/export be auto-assigned?
10. If new permission `contract.shareExternal` is added to the registry after rollout, should old roles receive it via wildcards?
11. What should audits log when a document is denied because the user is not the owner?
12. In testing, why must resource IDs and tenants be swapped even after permission names are verified?

**Suggested answers:**

1. Example: `contract.list`, `contract.readContent`, `contract.updateTitle`, `contract.updateClause`, `contract.submitForApproval`, `contract.approve`, `contract.shareExternal`, `contract.downloadPdf`, `contract.exportBulk`, `contract.delete`, and `tenant.membership.changeRole`.
2. Because listing, file download, bulk export, editing clauses, approving, and deleting differ in risk and conditions.
3. **No.** Drafting and approving are distinct responsibilities that may require separation of duties.
4. **No.** Approve permission does not imply delete.
5. **No.** Downloading one file and bulk exporting have different scopes and consequences.
6. `tenant.membership.invite` and `tenant.membership.changeRole` with appropriate administrative conditions.
7. The permission name is a reusable capability type, yet **an assignment in tenant A grants no rights in B**; the PDP must deny without a valid B grant.
8. Check title update permission; `ownerId` requires a separate action or must be rejected; persist only permitted fields.
9. **No.** Review the old role's true effective privileges and perform intentional migration for each new action.
10. **No.** New actions are denied by default until explicitly granted.
11. Actor, canonical action, resource ID, tenant, policy version, decision/reason, and enforcement outcome as needed; never log tokens or contract content.
12. Because a valid permission name only proves the action was recognized; BOLA/IDOR or cross-tenant vulnerabilities can still occur if the PEP lacks object checks.

### Self-Check Questions

**Is a permission name an ALLOW decision?** No. It is the identifier of the permission/action to evaluate; the PDP decides from subject, resource, and context.

**Should `tenantId` be embedded in permission names?** Usually no; tenant is the scope of assignments/requests. If a system has an exception, explain it clearly and avoid multiplying the catalog by data values.

**Can `startsWith("document.")` grant all document actions?** No, because new actions could be granted automatically without review.

**Is renaming a permission just find-and-replace?** No. It can be a security contract change touching roles, DBs, policies, APIs, caches, and tokens.

**Does having `document.readContent` implicitly grant `document.exportBulk`?** No. Explicit policies are required for exports and data scoping.

## 20. Permission Naming Convention Checklist

- [ ] Standardized `resource.action` or `domain.resource.action`, casing, and word separation.
- [ ] Every permission has a clear business description, resource type, sensitivity, and governance owner.
- [ ] Names omit user IDs, tenant IDs, resource IDs, role names, or HTTP route details unless intentionally reviewed.
- [ ] Actions are split finely enough for least privilege: read, update, approve, share, delete, export as needed.
- [ ] No overly broad `manage`/`*` permissions outside specially approved policies.
- [ ] Permission registry enforces unique names, syntax, and runtime validation; unknown actions are denied.
- [ ] Role–permission mappings and permission implications are explicitly declared, never inferred from string prefixes.
- [ ] APIs, GraphQL, jobs, batches, and data-layer operations map to the right business permissions.
- [ ] Permission assignments carry clear tenant/project/object scope, and attributes come from trusted server sources.
- [ ] Enforce field-level permissions when a single request can modify multiple data groups.
- [ ] New permissions default to DENY; renaming/splitting/merging permissions includes migration and permission delta reviews.
- [ ] Caches, policy versions, and legacy aliases have revocation/sync mechanisms so retired rights do not revive.
- [ ] Audits store canonical action, decision, and execution outcome without leaking sensitive data.
- [ ] Test catalog, role grants, unknown permissions, BOLA/IDOR, tenant isolation, ABAC, export, and bypass paths.
- [ ] Authority to edit the permission catalog and issue grants is itself protected against self-escalation.

**Key takeaway:** **Permission names must clearly express the *resource type* and *protected business action*, yet they never replace scope and authorization conditions.** A solid permission model uses stable, consistent names granular enough for least privilege; denies unknown/new actions by default; enforces exact subject, resource, tenant, and context on the server; and manages migrations, audits, and tests so permission names never become shortcuts around authorization.
