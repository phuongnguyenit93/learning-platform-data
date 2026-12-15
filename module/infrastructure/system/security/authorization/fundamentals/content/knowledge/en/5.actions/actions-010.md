# Action grouping: organizing actions in an authorization system

In a system with hundreds of APIs, granting and checking each permission individually easily leads to fragmented configurations: someone can edit a document yet cannot open its preview; someone who only needs to view reports accidentally receives permission to export all data. **Action grouping** is a technique for organizing business-related actions into named sets so permissions are defined consistently and grants are easier to manage.

**Grouping never automatically permits every operation.** An action group defines the *types of actions* a role or grant can be awarded. To allow a specific request, the system must still check **subject** (authenticated principal), **resource** (target object), **context/environment**, object-level policies, and tenant scope.

This is the **Action grouping** lesson in the **Action (supplement 2)** chapter of module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. It connects action grouping to RBAC, ABAC, object-level and tenant permissions, server-side enforcement, policy governance, auditing, and vulnerability testing.

> **Terminology scope:** “Action grouping” here is an application permission-modeling pattern; there is no single universal standard list of groups or syntax required across all systems. Each product must precisely define group names, member actions, scope, and granting semantics.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **action**, **permission**, **action group**, and **role** in an authorization decision.
2. Design action groups based on business semantics, risk level, and the principle of **least privilege**.
3. Explain group-based granting semantics, handling multiple groups, overlapping permissions, and undeclared actions.
4. Combine action groups with object-level, tenant, RBAC, and ABAC checks inside an API server.
5. Test group configuration changes, permission revocation, sensitive actions, bulk operations, and privilege bypass flaws.

## 2. From individual actions to action groups

### 2.1. Action answers “what do you want to do?”

An **action** is the business operation a subject wants to perform on a resource. For example:

```text
document:read
document:preview
document:update
document:archive
document:export
document:share
invoice:approve
invoice:reject
member:invite
```

An action must have **clear semantics**. For instance, `document:read` means reading document content, while `document:export` means exporting or generating a downloadable copy; the two actions may require different policies even though they access the same document data.

An action is not synonymous with an HTTP method. `POST /invoices/:id/approve` represents `invoice:approve`; `POST /reports/query` may only read data; `GET /exports/:id/download` can move sensitive data outside the system. Therefore, map **route/operation → business action** explicitly.

### 2.2. Action groups name sets of actions

Suppose a document application defines:

| Action group | Member actions | Granting intent |
| --- | --- | --- |
| `document:view` | `document:read`, `document:preview` | View content and previews |
| `document:edit` | `document:update`, `document:archive` | Modify and archive documents |
| `document:distribute` | `document:export`, `document:share` | Create exports or share documents |
| `invoice:decide` | `invoice:approve`, `invoice:reject` | Make decisions on invoices |

The `document:view` group is a **collection name**, not proof that every document can be viewed. Nor can it replace conditions such as “right tenant”, “shared document”, or “user has permission on this record”.

```mermaid
flowchart LR
    A[Role editor in tenant T1] --> B[Action group document:view]
    A --> C[Action group document:edit]
    B --> D[document:read]
    B --> E[document:preview]
    C --> F[document:update]
    C --> G[document:archive]
    D --> H[Authorization with resource and context]
    E --> H
    F --> H
    G --> H
    H --> I{ALLOW or DENY?}
```

### 2.3. Action, permission, group, and role are not the same thing

| Concept | Role in model | Example |
| --- | --- | --- |
| **Action** | Operation being requested | `document:export` |
| **Permission/grant** | Authority granted to a subject/role within some scope | Role `publisher` in `T1` is granted group `document:distribute` |
| **Action group** | Named set of actions for grouped granting/management | `document:distribute` contains `export`, `share` |
| **Role (RBAC)** | Permission bundle aligned with a job function | `viewer`, `editor`, `publisher` |
| **Policy (RBAC/ABAC)** | Rule evaluating a specific request | Has matching group, right tenant, right document, fresh MFA |

A role **may** be assigned one or more action groups, though using groups is not mandatory; some systems assign permissions directly. Choosing how to represent them is a design decision. **Group and role are not synonyms**: a group describes *related operations*, while a role describes *a job function/subject persona* granted those operations.

## 3. Principles for designing action groups

### 3.1. Group by business meaning, not merely by CRUD

Creating a broad `all:write` group because endpoints use `POST`, `PUT`, `PATCH`, or `DELETE` lumps together tasks of vastly different sensitivity: editing a document description, permanent deletion, external publishing, or transferring money. Someone needing to edit content rarely needs deletion or broad sharing capabilities.

Group by **business boundaries and risk level**:

- `document:view`: read and preview.
- `document:edit`: update details, archive when policy permits.
- `document:distribute`: export and share, potentially requiring MFA or data classification checks.
- `document:delete-permanently`: dedicated permission for permanent purge, not bundled into `document:edit`.
- `member:manage-role`: changing member roles, separated from routine invitations if risk is higher.

Every group's membership must be reviewed. Even the `document:distribute` example only makes sense when `export` and `share` are governed together and granted to the same job function; if an organization separates who may export from who may share, **split them into two groups**.

### 3.2. Name clearly by domain and operation

Prefer clear, stable names with a business namespace (`document`, `invoice`, `member`) rather than generic `read`, `write`, `admin` across the entire product. A group like `invoice:decide` should list its members explicitly, rather than using a prefix wildcard `invoice:*` and accidentally including a newly added `invoice:refund` operation later.

If group names change, plan grant migrations and policy versioning. Never reuse an old name for a new set of actions with markedly different privilege semantics without auditing the roles using it.

### 3.3. Deny unknown actions by default

When the API adds `document:publish`, that action does not automatically become a member of `document:edit` or `document:distribute`. Register the new action, choose the right group after risk assessment, and test before rollout.

**Deny by default**: an unregistered action or one absent from valid grants must be denied; never infer permissions from route names, string prefixes, or HTTP methods.

### 3.4. Distinguish “having one permission” from “having all permissions”

For a single specific action, if a grant from **any assigned group** includes that action, the subject passes the **action-capability check**. All remaining conditions must still succeed. For example:

```text
hasActionGrant(subject, action, tenant) =
    EXISTS group IN activeGrantedGroups(subject, tenant): action IN group.actions
```

This is **union** semantics when expanding multiple groups granted to a subject: each group adds eligible actions. It does **not** mean “if one policy condition allows, skip all other conditions”.

Conversely, a composite operation such as “export report and publish publicly” may require **both** `report:export` **and** `report:publish`, along with per-resource permission checks. That is a policy for a **multi-action workflow**, not a simple group. Never use OR across permissions when business logic requires AND.

## 4. Grant scope: tenant, object, and context

Suppose An is an `editor` in tenant `T1` and a `viewer` in tenant `T2`:

| An's request | Action group from tenant role | Object/context check | Decision |
| --- | --- | --- | --- |
| Read internally shared doc in `T1` | `document:view` | Right tenant, doc is viewable | **ALLOW** |
| Edit An's document in `T1` | `document:edit` | Is owner, doc unlocked | **ALLOW** |
| Edit Binh's document in `T1` | `document:edit` | Not the owner | **DENY** |
| Edit An's document in `T2` | Only `document:view` | Lacks edit group in `T2` | **DENY** |
| View document belonging to `T3` | No membership in `T3` | Wrong tenant | **DENY** |
| Export An's confidential doc in `T1` | Assuming `document:distribute` | `restricted` classification policy forbids export | **DENY** |

Fields `tenantId`, `ownerId`, `classification`, and `locked` must come from a **trusted server source**; memberships/roles need tenant scope and current validity. Client-supplied `tenantId=T1` or `ownerId=an` in the request does not prove the subject is authorized.

With RBAC, action groups can serve as an intermediate layer `role → groups → actions`. With ABAC, evaluation continues with attributes like `resource.ownerId`, `resource.tenantId`, `environment.mfaFresh`, and account status. Thus, **having the action grant** is a necessary condition in the illustrative policy, yet **insufficient** on its own to permit the operation.

## 5. TypeScript example: from action group to authorization decision

The example below illustrates a clear, testable design. Roles are verified **against the resource's tenant**; groups hold fixed lists of actions. The policy then checks the specific document and context conditions.

```ts
type Action =
  | "document:read"
  | "document:preview"
  | "document:update"
  | "document:archive"
  | "document:export"
  | "document:share";

type ActionGroup =
  | "document:view"
  | "document:edit"
  | "document:distribute";

type Role = "viewer" | "editor" | "publisher";

const ACTION_GROUPS: Record<ActionGroup, readonly Action[]> = {
  "document:view": ["document:read", "document:preview"],
  "document:edit": ["document:update", "document:archive"],
  "document:distribute": ["document:export", "document:share"],
};

const ROLE_GROUPS: Record<Role, readonly ActionGroup[]> = {
  viewer: ["document:view"],
  editor: ["document:view", "document:edit"],
  publisher: ["document:view", "document:distribute"],
};

type Membership = Readonly<{
  tenantId: string;
  role: Role;
  active: boolean;
}>;

type Subject = Readonly<{
  id: string;
  active: boolean;
  memberships: readonly Membership[]; // Looked up from trusted authz store
}>;

type Document = Readonly<{
  id: string;
  tenantId: string;
  ownerId: string;
  visibility: "tenant" | "private";
  classification: "standard" | "restricted";
  locked: boolean;
  archived: boolean;
}>;

type Context = Readonly<{
  mfaFresh: boolean; // Verified server-side from session/IdP
}>;

type Decision =
  | { effect: "ALLOW" }
  | { effect: "DENY"; reason: string };

function authorizeDocument(
  subject: Subject | null,
  action: Action,
  resource: Document,
  context: Context,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!subject || !subject.active) return deny("INVALID_SUBJECT");

  // Roles from T1 must not authorize resources in T2.
  const membership = subject.memberships.find(
    item => item.active && item.tenantId === resource.tenantId,
  );
  if (!membership) return deny("NO_TENANT_MEMBERSHIP");

  // Check action capability granted via groups.
  const grantedGroups = ROLE_GROUPS[membership.role];
  if (!grantedGroups?.some(group => ACTION_GROUPS[group].includes(action))) {
    return deny("ACTION_NOT_GRANTED");
  }

  if (resource.archived) return deny("RESOURCE_ARCHIVED");
  const canRead = resource.visibility === "tenant" ||
    resource.ownerId === subject.id;
  if (!canRead) return deny("OBJECT_ACCESS_DENIED");

  if (action === "document:read" || action === "document:preview") {
    return { effect: "ALLOW" };
  }

  if (action === "document:update" || action === "document:archive") {
    if (resource.ownerId !== subject.id) return deny("NOT_OWNER");
    if (resource.locked) return deny("DOCUMENT_LOCKED");
    return { effect: "ALLOW" };
  }

  if (action === "document:export" || action === "document:share") {
    if (!context.mfaFresh) return deny("FRESH_MFA_REQUIRED");
    if (resource.classification === "restricted") {
      return deny("RESTRICTED_DISTRIBUTION");
    }
    // Sharing also requires ownership, whereas export needs only read permission.
    if (action === "document:share" && resource.ownerId !== subject.id) {
      return deny("SHARE_REQUIRES_OWNER");
    }
    return { effect: "ALLOW" };
  }

  return deny("UNKNOWN_ACTION");
}
```

**Key takeaway:** `ROLE_GROUPS` and `ACTION_GROUPS` only determine whether the subject is **eligible to be evaluated for the action**. They do not grant read access to private documents, cross-tenant access, or MFA exemptions. Two actions in the same `document:distribute` group still have different conditions: `share` requires ownership, while `export` can apply to someone who can read the document when policy conditions hold.

Usage example:

```ts
const an: Subject = {
  id: "an",
  active: true,
  memberships: [
    { tenantId: "T1", role: "editor", active: true },
    { tenantId: "T2", role: "viewer", active: true },
  ],
};

const doc: Document = {
  id: "DOC-42",
  tenantId: "T1",
  ownerId: "an",
  visibility: "private",
  classification: "standard",
  locked: false,
  archived: false,
};

authorizeDocument(an, "document:update", doc, { mfaFresh: false });
// { effect: "ALLOW" }: editor of T1, owns document, unlocked

authorizeDocument(an, "document:export", doc, { mfaFresh: true });
// { effect: "DENY", reason: "ACTION_NOT_GRANTED" }
// Editor role does not include document:distribute group.

authorizeDocument(an, "document:update", { ...doc, tenantId: "T2" },
  { mfaFresh: true });
// { effect: "DENY", reason: "ACTION_NOT_GRANTED" }
// An is only a viewer in T2.
```

TypeScript types only represent the actions listed in the union. In a real API, action strings coming from routes, jobs, or message queues still need **runtime allowlist mapping/validation**; compile-time type checks do not replace runtime data validation.

### 5.1. Mapping endpoints to actions on the server

Define a fixed action for each business operation, for example:

| Endpoint | Action to check | Notes |
| --- | --- | --- |
| `GET /documents/:id` | `document:read` | Object-level read permission |
| `GET /documents/:id/preview` | `document:preview` | Previews also contain protected info |
| `PATCH /documents/:id` | `document:update` | Owner, document lock, concurrency control |
| `POST /documents/:id/archive` | `document:archive` | Conditional state transition |
| `POST /documents/:id/export` | `document:export` | MFA, data classification, permission on export output |
| `POST /documents/:id/share` | `document:share` | Ownership and sharing scope |

Example API handler pseudocode (middleware and repository are application-provided components):

```ts
app.post("/documents/:id/export", requireAuthentication, async (req, res) => {
  const subject: Subject = req.auth.subject; // Server-verified
  const document = await documents.findById(req.params.id);
  if (!document) return res.sendStatus(404);

  const decision = authorizeDocument(
    subject,
    "document:export", // Fixed action for this endpoint
    document,
    { mfaFresh: req.auth.hasFreshVerifiedMfa },
  );
  auditAuthorizationDecision(subject, document, decision);
  if (decision.effect !== "ALLOW") return res.sendStatus(403);

  // Export job must continue preserving tenant and authorized data scope.
  return exportService.queueAuthorizedExport(subject, document, res);
});
```

This is **architectural pseudocode**, not a standalone runnable handler. Resource query scope should be constrained by tenant from the principal/membership where appropriate. If a document must not appear in query results or revealing its existence is sensitive, the application may return `404` per policy; that does not alter the requirement to check permissions.

In particular, an export-creation API can produce a **derived resource** downloaded at another endpoint. At download time, check the corresponding action/scope and whether permissions remain active per artifact policy; granting permission to create a file today does not automatically permit downloading it after permissions are revoked.

## 6. Action groups and multi-step workflows

### 6.1. An action group does not guarantee permission for an entire workflow

For example, an invoice approval workflow consists of `invoice:read`, `invoice:approve`, and `payment:execute`. Creating a `invoice:decide` group for `approve` and `reject` does not also grant `payment:execute`. If the workflow genuinely performs all three steps, the backend must check corresponding permissions/separation of duties **at each step** and protect transaction state.

```mermaid
flowchart TD
    A[User requests invoice approval] --> B{Has invoice:approve permission?}
    B -->|No| Z[DENY]
    B -->|Yes| C{Right tenant, pending, no self-approval?}
    C -->|No| Z
    C -->|Yes| D[Execute conditional approval step]
    D --> E[Payment workflow]
    E --> F{Payment actor has payment:execute permission?}
    F -->|No| G[Do not execute payment]
    F -->|Yes| H[Proceed per payment policy]
```

In this model, payment execution permission is an **independent** decision, potentially belonging to a service account or a validly authorized person. Never assume the approver automatically holds disbursement authority.

### 6.2. Bulk operations must check each resource

A `POST /documents/bulk-archive` endpoint accepting multiple IDs must not skip object checks merely because the caller has the `document:edit` group. For atomic operations, reject the whole batch if any document is disallowed; if partial success is permitted by business rules, return per-ID results without leaking unauthorized data.

```text
1. Authenticate subject and tenant-scoped membership.
2. Map the bulk operation to action document:archive.
3. Load resources within trusted tenant scope.
4. For EACH document, verify action grant + owner + status.
5. Execute per defined atomic or partial-success policy;
   guard against race conditions and record appropriate outcomes.
```

**A group grants permission for an action; it never turns a client-sent ID list into a list of permitted objects.**

## 7. Group lifecycle governance and policy changes

Action groups are configuration that directly affects many users' permissions. Adding an action to a widely assigned group **can immediately broaden permissions** across every role using that group. Therefore:

1. **Inventory:** maintain a catalog of actions, groups, consuming roles/grants, and tenant scopes; designate a policy owner.
2. **Impact review:** for a new action, assess risk level, roles currently granted the group, affected data, and required ABAC conditions.
3. **Versioning:** manage group/policy changes in reviewed, versioned source/config with history; log `policyVersion` on decisions.
4. **Safe rollout:** test first in staging/test environments and roll out controllably; prevent adding an action from unexpectedly exposing new privileges.
5. **Revocation and updates:** when roles/groups change, control token/cache TTLs, refresh membership sessions, and maintain invalidation strategies for stale authorization results.
6. **Deny by default:** if a group definition is malformed, missing, or conflicting, never assume permission is granted.

If **nested groups** are supported, define exact expansion semantics, detect cycles (`A → B → A`), and prevent child group edits from silently over-granting permissions. In foundational models, **flat explicit action lists** are generally easier to review and test.

### 7.1. Allow grants, explicit deny, and policy precedence

In the TypeScript example, groups only produce **allow grants** and the policy enforces mandatory conditions. Some systems also support **explicit deny**, e.g., blocking a user from `document:export` even though their role includes `document:distribute`. If both allow and deny are used, clearly specify **precedence and policy combining rules**; a common approach is explicit deny overrides allow, and missing rules yield deny.

Never implement “if any group ALLOWs, skip ABAC DENY rules”. For policies with conflicting conditions or indeterminate states, ensure deterministic outcomes and explainability.

## 8. Auditing and monitoring group-based permissions

When investigating a sensitive operation, knowing `subject.role = editor` is often insufficient. The system should identify the **exact action**, the underlying granted group, object/tenant, and evaluated policy.

```json
{
  "subjectId": "usr_lan",
  "tenantId": "T1",
  "resourceId": "DOC-42",
  "resourceType": "document",
  "action": "document:export",
  "matchedActionGroup": "document:distribute",
  "decision": "DENY",
  "reason": "RESTRICTED_DISTRIBUTION",
  "policyVersion": "documents-actions-v4"
}
```

If a request is denied before matching a group, leave `matchedActionGroup` empty or omitted rather than emitting inaccurate info. Audits should capture traces commensurate with sensitivity while avoiding session tokens, document contents, and unnecessary personal data; restrict log read access and limit retention duration.

Logs help detect users invoking bursts of sensitive actions, probing across tenants, or a new deploy causing an abnormal spike in `ALLOW document:export`. However, **auditing only aids observability**; it does not replace server-side enforcement checkpoints.

## 9. Action grouping test matrix

Tests must cover **actions inside groups**, **granting rules**, and **request resources/context**.

| Test case | Condition | Expected |
| --- | --- | --- |
| Granted right group | Role `viewer` has `document:view`, reads tenant-shared doc | `ALLOW` |
| Missing edit group | `viewer` calls `document:update` on own document | `DENY` |
| Multi-action group | `editor` calls `document:preview` and `document:archive` on own unlocked doc | Respective actions evaluated; `ALLOW` if conditions met |
| Switch tenant | `editor` in `T1`, `viewer` in `T2`, requests edit on `T2` doc | `DENY` |
| Missing membership | Access document in tenant `T3` | `DENY` |
| Missing object permission | Holds `document:edit` group but document belongs to someone else | `DENY` |
| State blocks operation | Document is locked, calls `document:update` | `DENY` |
| Sensitive distribution action | `publisher` exports `restricted` document | `DENY` |
| Insufficient MFA | `publisher` shares `standard` document without fresh MFA | `DENY` |
| Registering new action | Added `document:publish` not yet bound to group/route policy | `DENY`, never inherits via wildcard |
| Testing group edits | Added `document:delete` to an actively used group | Unexpected permission expansion caught in review/tests |
| Role revocation | Downgrade `editor` to `viewer` in `T1` | Cannot perform `document:update` on requests after revocation takes effect |
| Spoofed body/header | Client sends `role=publisher` or `action=document:share` | Server still relies on trusted role/route |
| Bulk operation | 10 documents, one record outside subject's permission | Disallowed record is unmodified; whole/partial handled per policy |
| Secondary distribution paths | Export file has download endpoint, CDN, or signed URL | Every access path obeys relevant policy |

Combine **unit tests** for group/role tables and authorization functions with **integration tests** running through middleware, APIs, background jobs, and storage. Calling real endpoints directly also catches routes that forgot to map an action or only hid a UI button without blocking the API. After any action/group change, review **which existing roles inherit which actions**, not just new roles.

### Scenario exercise

An application defines `document:view = {read, preview}`, `document:edit = {update, archive}`, `document:distribute = {export, share}`. Lan is an `editor` in `T1` and a `viewer` in `T2`. Document `A` is owned by Lan in `T1` and is unlocked; document `B` is a colleague's private document in `T1`; document `C` is owned by Lan in `T2`.

Consider four requests: (1) Lan updates `A`; (2) Lan reads `B`; (3) Lan exports `A`; (4) Lan updates `C`. Assume all environmental conditions are met. Which requests are allowed and why?

**Answer:** (1) **ALLOW** due to holding the `document:edit` group in `T1` and owning `A`; (2) **DENY** despite holding `document:view` because `B` is another user's private document; (3) **DENY** because the `editor` role in this example has not been granted `document:distribute`; (4) **DENY** because in `T2` Lan is only a `viewer`. Action groups determine baseline capability, while object-level and tenant checks determine the validity of the specific request.

## 10. Key takeaways

- **Action grouping** names sets of actions sharing business meaning, making permission assignment and change management more consistent.
- **An action group is not a role** and does not automatically grant access to every resource; authorization still checks subject, action, resource, context, object-level policies, and tenant.
- Groups should be **explicit, stable, and follow least privilege**. Never auto-include new actions via wildcards or HTTP methods.
- Multiple granted groups typically expand via the **union of granted actions**; ABAC conditions, explicit denies, and multi-step workflows must be evaluated separately under clear combining rules.
- **The server** must map every endpoint/job to a specific action, enforce permissions at execution time, and protect bulk operations, exports, and derived resources.
- Tests and audits must capture **the specific action, granted group, tenant, resource, and policy version**; any group change can affect multiple roles simultaneously and must be reviewed and verified.
