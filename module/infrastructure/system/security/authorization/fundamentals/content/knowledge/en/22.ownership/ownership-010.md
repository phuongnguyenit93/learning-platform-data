# Ownership checks: Verifying ownership on the exact object and tenant

An API may authenticate a user successfully and confirm they hold the `editor` role, yet still suffer a severe flaw if it lets them edit **any** document with a valid ID. For instance, Alice is permitted to edit report `R42` that she owns, then changes `R42` in the URL to Bob's `R99`. If the backend only checks `role=editor` without verifying **who actually owns R99**, Alice can modify out-of-scope data. This is a form of **Broken Object Level Authorization (BOLA)**, commonly called **IDOR** when swapping identifiers exposes or modifies unauthorized objects.

**Ownership verification** is the process of fetching the ownership relation from an **authoritative data source**, bound to the **exact object** and **exact tenant**, and combining that relation with action, permissions, state, and context to permit or deny. Owner is an **authorization attribute or relationship**, not an all-powerful pass: owning a resource does not automatically grant approval, sensitive data export, or cross-tenant movement.

This lesson belongs to the **Ownership** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. It builds on the **subject – action – resource – context** model, combining RBAC, ABAC, object-level and tenant permissions, server-side enforcement, policy governance, auditing, and access-control testing.

## 1. Learning objectives

After this lesson, you can:

1. Distinguish `ownerId`, `createdById`, `assigneeId`, group managers, and ACL/delegation relations.
2. Load ownership of the **canonical resource** from trusted sources rather than trusting `ownerId` in the request.
3. Combine ownership conditions with tenant roles/permissions, resource state, clearance, and context.
4. Design PEP/PDP/PIP for read, update, delete, create, transfer-owner, batch, and nested-resource APIs.
5. Use scoped queries, conditional writes, or transactions to prevent **time-of-check to time-of-use (TOCTOU)** bugs.
6. Directly test BOLA/IDOR, mass assignment, wrong-scope caches, concurrent owner changes, and secondary execution paths.

## 2. Which relationship is ownership?

On an object `report:R42`, several relationships can coexist:

```text
report:R42
  tenantId       = "alpha"
  ownerId        = "alice"
  createdById    = "bob"
  assigneeId     = "charlie"
  teamId         = "finance"
  status         = "draft"
  classification = "internal"
```

| Concept | Meaning | Is it owner? |
|---|---|---|
| **Owner** | Subject/organization defined by policy as current owner | Yes, if data is trusted and still valid |
| **Creator** | Initial record creator, usually an immutable audit trail | Not necessarily; owner can change after creation |
| **Assignee** | Person currently assigned to work on it | No; may hold separate operational permissions |
| **Team member** | Member of related team | Does not automatically own every team document |
| **ACL grantee** | Subject granted object-level read/edit rights | Holds ACL permissions, does not become owner |
| **Delegated reader** | Subject delegated read access by owner or policy | No; authority bounded by grant scope |
| **Tenant admin** | Administrative role within a tenant | Not implicitly owner of every resource |

If a report was created by Bob and transferred to Alice, `createdById=bob` and `ownerId=alice`. If the API still checks `createdById` for edits, Bob retains unauthorized access while Alice is wrongly blocked despite being current owner. The two fields match only when **enforced by system invariant** without ownership transfers—never as a general default.

### Owner permissions are decided by policy

For each action, ask: **is ownership a necessary condition, a sufficient condition, or merely one grant path?**

| Action | Role of ownership in illustrative policy |
|---|---|
| `report:read` | Owner may be one read path; ACL/group may be another |
| `report:update` | Owner + editor role + report still `draft` |
| `report:delete` | Owner **and** separate delete permission; may be denied once published |
| `report:approve` | May **forbid creator/owner self-approval** under maker-checker |
| `report:share` | Owner may share if holding share permission, constrained by recipient/tenant |
| `report:transfer_owner` | Special privilege requiring tenant and recipient checks |
| `report:export` | Requires export permission, object/field conditions, and session assurance |

Thus `if (resource.ownerId === user.id) allow()` is safe only when policy **truly makes ownership sufficient for that exact action** and all mandatory conditions are also enforced.

## 3. Subject, action, resource, and context in ownership checks

Consider:

```http
PATCH /api/reports/R42
Authorization: Bearer <verified-token>
Content-Type: application/json

{"title":"Adjusted report","ownerId":"alice","tenantId":"alpha"}
```

A sound decision requires:

| Component | Values/sources to verify |
|---|---|
| **Subject** | `subject.id` from authenticated session/token; account and membership status |
| **Action** | `report:update` mapped server-side from handler/route, never from body |
| **Resource** | Real report **R42** from database: canonical ID, `tenantId`, `ownerId`, `status`, `version` |
| **Context** | Active tenant, session validity, assurance, timestamp/policy version |
| **Permission** | `report:update` granted in exact tenant, via RBAC/ACL |
| **Conditions** | Owner matches subject, report is draft, classification/field policies satisfied |

`ownerId` and `tenantId` in the body **are client-asserted data**, not evidence. If the API trusts those two fields to prove authority, clients can claim ownership at will. On the server, resolve the resource **by requested ID** and load owner from the database or authoritative service.

A policy expression:

```text
Permit(subject, report:update, report, ctx) when:
  authenticated(subject)
  AND subject.active
  AND sessionValid(ctx)
  AND activeMember(subject, ctx.tenantId)
  AND hasPermission(subject, ctx.tenantId, "report:update")
  AND report.id == requestedCanonicalId
  AND report.tenantId == ctx.tenantId
  AND report.ownerId == subject.id
  AND report.status == "draft"
  AND allowedFields(requestedPatch)
  AND policyRequirements(ctx, report) satisfied
  AND no overriding Deny or mandatory evaluation error
```

**Authentication** answers "who is calling?", whereas **ownership authorization** answers "does that caller hold a valid ownership relation on **this exact object** to perform **this exact action**?". A valid token never replaces querying the resource.

## 4. Authoritative sources of ownership

Ownership data may reside in different places:

- **An `owner_id` column on the resource table** for single-user owners.
- **An ownership relationship table** for co-owners, team/project owners, or multiple subject types.
- **A workflow/assignment service** when ownership transitions across business lifecycles.
- **Parent-derived inheritance** when policy derives child access from parent ownership.

The PIP (Policy Information Point) must query the right source and return normalized attributes carrying identity, tenant, and needed version. The PDP must not trust stale `ownerId` copies from frontends or caches lacking freshness controls.

| Candidate source | Usable as owner evidence? | Reason |
|---|---|---|
| Primary resource database | Yes, after checking record and tenant | Canonical store reflecting valid owner updates |
| Ownership service over authenticated interface | Yes, within consistency contract | Authoritative when ownership is a separate service |
| JWT `sub` claim | Establishes subject identity | Does not prove ownership of a specific object |
| JWT `ownedReportIds` claim | Only if designed as a versioned/bounded grant | Becomes stale when owner changes |
| `ownerId` in body/header/query | **No** | Client-asserted or tamperable |
| Search/cache results | Only with matching provenance, freshness, tenant, and policy guarantees | Can be stale or lack ACLs |
| Folder/path names from client | Not directly | Does not prove current ownership |

### Distinguish "who owns" from "who may act via ownership"

Suppose `ownerId` is a team ID `team:finance`, not a user ID. Checking `report.ownerId == subject.id` is semantically wrong. Policy must resolve ownership via team membership or management, e.g.:

```text
isEffectiveOwner(user, report) =
  report.ownerType == "user" AND report.ownerId == user.id
  OR report.ownerType == "team"
     AND activeTeamMember(user, report.ownerId, report.tenantId)
     AND policyAllowsTeamOwnerAction(user, report, action)
```

Never assume every team member may delete or transfer ownership; sensitive actions may belong strictly to team leads or designated principals.

## 5. Resolve the exact resource before evaluating owner

A classic IDOR bug:

```ts
// WRONG: ownerId comes from client; real resource unverified.
if (req.body.ownerId === req.user.id) {
  await reports.update(req.params.id, req.body);
}
```

Even with an authenticated subject, the request can set `ownerId` to the caller and update any arbitrary report.

Safe flow:

1. Middleware authenticates subject and verifies tenant context/membership.
2. Handler derives action from route and validates candidate URL ID.
3. Repository loads the **canonical record** inside the verified tenant—including `ownerId`, `status`, `version`—ignoring body-sent owners.
4. PDP evaluates business permission, owner or policy-allowed grant path, and ABAC conditions.
5. PEP blocks everything lacking a valid `Permit`; for mutations, enforce critical predicates **at write time**.

```sql
SELECT id, tenant_id, owner_id, created_by_id, status, version
FROM reports
WHERE id = :requestedReportId
  AND tenant_id = :verifiedTenantId;
```

`:verifiedTenantId` comes from server-side request context post-membership-check. If ID `42` exists in two tenants, querying by `id=42` alone is unsafe. Even unpredictable UUIDs **are not an authorization mechanism**.

### Not found vs. forbidden?

When no record exists in the active tenant, APIs may return `404`. When found yet unauthorized, return `403` or `404` to conceal resource existence per security contract. More important than the HTTP code is **never reading/writing or leaking unauthorized metadata**. Avoid messages like "Report R99 belongs to Bob, you are not the owner" to callers who should not know about Bob or R99.

## 6. Checking ownership alongside RBAC, ABAC, and ACLs

Ownership never operates in isolation:

| Scenario | Role/permission | Owner/relation | Outcome |
|---|---|---|---|
| Alice is editor and owns draft report in alpha | `report:update` in alpha | Valid | May `Permit` if other conditions hold |
| Alice is editor in alpha, Bob owns report | `report:update` in alpha | Invalid | `Deny` if policy requires owner |
| Bob owns report in alpha yet is viewer only, tries delete | Lacks `report:delete` | Valid | `Deny` |
| Alice owns report in beta while active tenant is alpha | Editor role in alpha | Same owner ID, wrong tenant | `Deny` |
| Alice owns locked report | Holds `report:update` | Valid | `Deny` due to state |
| Approver receives report they created | Holds `report:approve` | May be current owner | `Deny` under maker-checker if policy forbids |
| User assigned to edit without owning | Holds edit permission via separate ACL/assignment | Invalid | `Permit` **only if policy allows that path**, not ownership |
| Restricted report, owner lacks clearance | Holds permission | Valid | `Deny` due to classification |

### Distinguish grant paths from mandatory constraints

In a policy, `owner OR explicitAclWriter` may be acceptable **grant paths**. Yet `sameTenant AND sessionValid AND notLocked` are **mandatory constraints** applying to every path. Misplacing parentheses creates vulnerabilities:

```text
WRONG:
  isOwner OR (hasAcl AND sameTenant AND isDraft)

RIGHT per sample policy:
  (isOwner OR hasAcl) AND sameTenant AND isDraft
```

Avoid letting owners bypass all restrictions simply because `OR` sits outside tenant/status predicates.

## 7. PEP–PDP–PIP–PAP in ownership checks

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant I as PIP + resource store
    participant D as PDP
    participant DB as Database
    C->>E: PATCH /reports/R42
    E->>E: Authenticate, action=report:update, tenant context
    E->>I: Resolve R42 in verified tenant
    I->>DB: SELECT owner, status, version, tenant
    DB-->>I: Authoritative metadata
    I-->>E: Resource attributes
    E->>D: Decide(subject, report:update, R42, context)
    D-->>E: Permit / Deny / Indeterminate
    alt Permit
      E->>DB: Conditional update on ID/tenant/owner/status/version
      DB-->>E: Row count / version
      E-->>C: Success or conflict if conditions changed
    else No Permit
      E-->>C: Refused; zero writes
    end
```

- **PEP:** resides at routes/controllers/services, executing only after an authorized decision on the exact resource.
- **PDP:** evaluates action, permission, owner/ACL relation, tenant, state, and policy combining.
- **PIP:** fetches owner, tenant, role, membership, classification, and session from authoritative sources; requires trusted schemas and freshness.
- **PAP:** defines which actions require ownership, who may transfer owners, governance constraints, and policy versions.

If the PIP fails or `ownerId` is missing/malformed, never default owner to the current user. The PDP may return `Indeterminate`; **the PEP must fail closed**, refusing access whenever owner cannot be read.

## 8. TypeScript example: deciding access on exact owner and object

The model below defines four actions with distinct conditions. It assumes the PIP adapter has verified identity, session, subject schema, role/permissions, and report metadata at runtime. TypeScript types **do not automatically make JSON/DB data trustworthy**.

```ts
type Action =
  | "report:read"
  | "report:update"
  | "report:delete"
  | "report:transfer_owner";

type Subject = {
  id: string;
  active: boolean;
  memberTenantIds: string[];
  permissionsByTenant: Record<string, Action[]>;
  tokenPermissions: Action[];       // verified token/client scopes
  clearance: "standard" | "restricted";
};

type VerifiedSession = {
  subjectId: string;
  valid: boolean;
  activeTenantId: string;
  mfaVerifiedAtMs?: number;         // from IdP/session authority
};

type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdById: string;
  editorIds: string[];              // ACL from authoritative source
  viewerIds: string[];
  status: "draft" | "submitted" | "locked";
  classification: "internal" | "restricted";
  version: number;
};

type Context = { nowMs: number };
type Decision = {
  effect: "Permit" | "Deny" | "Indeterminate";
  reasonCode: string;
  expectedVersion?: number;
};

function hasRecentVerifiedMfa(
  session: VerifiedSession,
  nowMs: number,
  maxAgeMs: number,
): boolean {
  const at = session.mfaVerifiedAtMs;
  return typeof at === "number" && Number.isFinite(at) &&
    Number.isFinite(nowMs) &&
    at <= nowMs && nowMs - at <= maxAgeMs;
}

function decideReportAction(
  subject: Subject,
  session: VerifiedSession,
  action: Action,
  report: Report,
  ctx: Context,
): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "Deny", reasonCode });
  const uncertain = (reasonCode: string): Decision =>
    ({ effect: "Indeterminate", reasonCode });
  const permit = (): Decision => ({
    effect: "Permit", reasonCode: "authorized",
    expectedVersion: report.version,
  });

  // Check core attributes, distinguishing missing from present values.
  if (typeof subject.id !== "string" || !subject.id ||
      typeof report.id !== "string" || !report.id ||
      typeof report.tenantId !== "string" || !report.tenantId ||
      typeof report.ownerId !== "string" || !report.ownerId ||
      !Number.isSafeInteger(report.version) || report.version < 0 ||
      !Array.isArray(report.editorIds) ||
      !Array.isArray(report.viewerIds))
    return uncertain("invalid_resource_or_identity_attributes");

  if (!session.valid || !subject.active ||
      session.subjectId !== subject.id)
    return deny("invalid_subject_or_session");
  const tenant = session.activeTenantId;
  if (!Array.isArray(subject.memberTenantIds) ||
      !subject.memberTenantIds.includes(tenant) ||
      report.tenantId !== tenant)
    return deny("tenant_boundary");

  const permissions = subject.permissionsByTenant[tenant];
  if (!Array.isArray(permissions) ||
      !Array.isArray(subject.tokenPermissions))
    return uncertain("permission_attributes_unavailable");
  if (!permissions.includes(action) ||
      !subject.tokenPermissions.includes(action))
    return deny("missing_action_permission");

  if (report.classification !== "internal" &&
      report.classification !== "restricted")
    return uncertain("classification_unavailable");
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("clearance_required");

  const isOwner = report.ownerId === subject.id;
  const hasEditAcl = report.editorIds.includes(subject.id);
  const hasReadAcl = report.viewerIds.includes(subject.id);

  if (action === "report:read")
    return isOwner || hasEditAcl || hasReadAcl
      ? permit() : deny("no_object_read_grant");

  if (action === "report:update")
    return report.status === "draft" && (isOwner || hasEditAcl)
      ? permit() : deny("not_editable_by_subject");

  if (action === "report:delete")
    return report.status === "draft" && isOwner
      ? permit() : deny("only_owner_can_delete_draft");

  if (action === "report:transfer_owner")
    return isOwner && report.status !== "locked" &&
      hasRecentVerifiedMfa(session, ctx.nowMs, 5 * 60_000)
      ? permit() : deny("transfer_conditions_not_met");

  return deny("unsupported_action");
}
```

### Why check so many conditions?

- `subject.id` and `session.subjectId` must match; never accept `userId` from body to swap actors.
- `permissionsByTenant[tenant]` applies strictly within the **current tenant**; `tokenPermissions` enforces token/client bounds. In real OAuth, scopes may differ from permission names and require an explicit mapping table.
- `report.tenantId` is checked **before** owner and ACL relations. Same owner ID in the wrong tenant has zero access.
- `report:read` allows three paths: owner, ACL editor, ACL viewer. `report:update` accepts only owner or ACL editor while draft. `report:delete` requires owner **and** dedicated delete permission.
- `report:transfer_owner` requires owner, special permission, and fresh MFA. This function **does not yet validate the recipient**; the transfer handler must check the recipient before writing.
- `createdById` is retained for auditing rather than current-ownership proof. Under maker-checker rules, check creator inside the separate approve action instead of arbitrarily substituting owner.

This remains a teaching sample: apply runtime validators to **every** required field (including status, clearance, ACL IDs, and timestamps), control freshness/caching, and map PIP/PDP timeouts to `Indeterminate`/fail closed. Returning `expectedVersion` links decisions to conditional updates, yet **does not guarantee** atomicity if the repository drops write-time predicates.

## 9. Server handler: check the right report, write the right report

Another bug pattern is **checking one ID while writing another**:

```ts
// WRONG: permission checked on path R42, mutation uses body.reportId.
const report = await repo.findById(req.params.reportId);
if (report.ownerId === req.user.id) {
  await repo.update(req.body.reportId, req.body);
}
```

A client can set `req.body.reportId` to R99 after passing checks on R42. Always operate on the resolved **canonical resource** and guard conditions at query/transaction level:

```ts
// Pseudocode: helpers depend on specific framework and PIP.
async function patchReportHandler(req: HttpRequest) {
  const subject = await loadVerifiedSubject(req);
  const session = await loadVerifiedSession(req);
  const reportId = validateReportId(req.params.reportId);
  const report = await repo.findReportWithinTenant(
    reportId, session.activeTenantId,
  );
  if (!report) return notFoundResponse();

  const decision = decideReportAction(
    subject, session, "report:update", report,
    { nowMs: Date.now() },
  );
  await auditAuthorization({
    subjectId: subject.id, tenantId: report.tenantId,
    reportId: report.id, action: "report:update", decision,
  });
  if (decision.effect !== "Permit")
    return denyOrUnavailable(decision);

  // Accept only fields editable under report:update.
  const patch = validateEditableReportFields(req.body);
  const updated = await repo.updateDraftReportIfCurrent({
    id: report.id,                // NEVER req.body.reportId
    tenantId: report.tenantId,    // NEVER req.body.tenantId
    actorId: subject.id,
    expectedVersion: decision.expectedVersion!,
    patch,
  });
  return updated ? okResponse(updated) : conflictResponse();
}
```

The corresponding repository can execute a conditional update:

```sql
UPDATE reports
SET title = :validatedTitle,
    version = version + 1
WHERE id = :resolvedReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion
RETURNING id, tenant_id, version;
```

**Note:** the query above only supports the **owner update** path. If policy lets an `editor ACL` update, the repository must enforce an **equivalently designed and verified** ACL predicate—never drop the owner condition without replacing it with a safe ACL check. Example when ACLs live in the same database:

```sql
UPDATE reports r
SET title = :validatedTitle,
    version = r.version + 1
WHERE r.id = :resolvedReportId
  AND r.tenant_id = :verifiedTenantId
  AND r.status = 'draft'
  AND r.version = :expectedVersion
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1 FROM report_acl a
      WHERE a.report_id = r.id
        AND a.tenant_id = r.tenant_id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_update = TRUE
    )
  )
RETURNING r.id, r.version;
```

Both SQL snippets use illustrative PostgreSQL syntax; production code must verify `report:update` permission and tenant membership at the PEP/PDP **before** writing, plus ACL freshness strategies when distributed. Check the updated row count: **`0` is not success**; it may indicate missing report, insufficient rights, changed owner, or stale version—return an appropriate error without leaking unauthorized data.

### TOCTOU: owner changes between check and write

```text
T1: Alice owns R42, PDP returns Permit with version 8.
T2: Admin transfers R42 to Bob, version becomes 9.
T3: Alice attempts to edit R42 using the T1 decision.
```

If `UPDATE` filters only by `WHERE id=R42`, Alice still succeeds. With `owner_id=Alice` and `version=8` in the predicate, the write must fail. When ownership/roles/ACLs live in **another service**, a local DB transaction cannot guarantee cross-service atomicity; use versions/revisions, revocation mechanisms, or rechecks under defined consistency SLAs.

## 10. Ownership on creation: server establishes owner, never client self-assignment

For `POST /reports`, the resource has no ID yet for owner checks. Creation permission is evaluated on the **collection/parent** inside the target tenant:

```text
Permit(report:create) when:
  subject has membership and report:create permission in verified tenant
  AND target parent/folder/project (if any) belongs to that tenant
  AND subject is allowed to create under parent per policy
  AND business/quota/context constraints hold
```

On insert, derive owner from server context or clear business rules:

```sql
INSERT INTO reports (
  id, tenant_id, owner_id, created_by_id, title, status, version
)
VALUES (
  :serverGeneratedId,
  :verifiedTenantId,
  :verifiedSubjectId,
  :verifiedSubjectId,
  :validatedTitle,
  'draft',
  1
);
```

If someone creates on behalf of a department, the owner may be a **team** or a designated recipient, but only with a proper **create-on-behalf/assign-owner** permission and verification that the recipient belongs to the exact tenant. Never take `ownerId` from the request and persist it blindly. Prevent clients from updating `tenantId`, `ownerId`, `createdById`, or `approvedById` via regular `PATCH`.

### Mass assignment and indirect owner tampering

Dangerous snippet:

```ts
// WRONG: request may supply ownerId, tenantId, status, approvedById.
await repo.update(reportId, { ...req.body });
```

A user holding `report:update` to edit `title` must not be able to change `ownerId` to hijack access or shift ownership to another account. Enforce action-specific **DTOs/allowlists**—e.g., `report:update_content` edits only `title` and `description`, while `report:transfer_owner` goes through its own endpoint. Clearly separate **write-field permissions** from **ownership transfer permissions**.

## 11. Transferring ownership is a special action

Transferring owner alters **who holds permissions in the future**, making it higher risk than content edits. Example API:

```http
POST /api/reports/R42/transfer-owner
Authorization: Bearer <verified-token>
Content-Type: application/json

{"newOwnerId":"bob"}
```

Server workflow:

1. Verify actor/session, route action `report:transfer_owner`, and real R42 in the verified tenant.
2. Check that actor is current owner **or** holds policy-granted transfer rights; require MFA/step-up/approval if mandatory.
3. Verify recipient Bob **exists, is active, is a member of the target tenant, and is eligible to receive ownership**; forbid cross-tenant transfers unless a dedicated cross-tenant policy exists.
4. Check report status, approval/lock restrictions, and parent/group rules.
5. Execute conditional ownership transfer matching tenant, old owner, version, and state; log actor, old/new owner, and commit outcome.
6. Update/invalidate ACLs, owner-dependent grants, permission caches, search indexes, and jobs if required by policy; never let the "former owner" retain access via stale caches.

Example under a **current-owner self-transfer** policy:

```sql
UPDATE reports
SET owner_id = :verifiedNewOwnerId,
    version = version + 1
WHERE id = :resolvedReportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedCurrentOwnerId
  AND status <> 'locked'
  AND version = :expectedVersion
RETURNING id, owner_id, version;
```

This statement **does not replace** `report:transfer_owner`, recipient membership, MFA, or approval checks before writing. When policy requires recipient acceptance, create a `pending_transfer` state and finalize only upon trusted recipient confirmation; never pretend a direct `UPDATE` equals a two-party handshake.

### Can the former owner keep reading?

That is a **policy decision**, not an automatic side effect of transfer. If post-transfer the old owner may read only with a new ACL, services must check ACLs and strip owner-derived access. If they should keep reading, create a scoped, legitimately issued, expiring grant/ACL. `createdById` typically stays the original creator, yet **must never serve as a default access path** unless policy permits it.

### Multi-owner or organizational ownership

Systems may support co-ownership, team ownership, or `project#owner@group`. Then "transfer" may alter a **relation set** rather than a single column. Define who can add/remove owners, minimum owner counts, anti-orphan invariants, and tenant rules. Never blindly turn `ownerId` into an array and assume `includes(userId)` suffices for every action.

## 12. Nested resources and inherited ownership

Consider:

```http
GET    /projects/P7/reports/R42
PATCH  /projects/P7/reports/R42
POST   /reports/R42/comments
GET    /reports/R42/attachments/A9
```

A common flaw is checking only `P7` ownership without verifying **R42 actually belongs to P7**, or checking R42 ownership and exposing attachment A9 belonging to a different report.

Required steps:

1. Resolve project P7 inside the verified tenant.
2. Resolve report R42 constraining `report.projectId=P7` **and** same tenant.
3. Check whether policy supports **ownership inheritance** from project. If reports have independent owners, verify the report's real owner per action.
4. For comments/attachments, verify the real database parent–child link and separate permissions if child policies do not inherit.

```sql
SELECT r.id, r.project_id, r.owner_id, r.tenant_id
FROM reports r
JOIN projects p
  ON p.id = r.project_id
 AND p.tenant_id = r.tenant_id
WHERE p.id = :requestedProjectId
  AND r.id = :requestedReportId
  AND r.tenant_id = :verifiedTenantId;
```

This is only **resource resolution**; you still must check `report:read`/`report:update`, owner/ACL, and policy conditions. Owning a project does not automatically grant ownership of child reports unless the product explicitly defines inheritance.

### Parent owner differs from child creator

When creating a comment under R42, the commenter may be `comment.ownerId`, while reading comments also depends on permission to read the parent report. Someone forbidden from reading R42 cannot read comment C9 merely by knowing its ID, barring an explicitly justified independent sharing policy.

## 13. Lists, search, batches, and exports must preserve ownership

For `GET /reports`, checking `report:list` alone is insufficient. Ensure **every record in the result** is authorized for reading:

```sql
SELECT r.id, r.title, r.status
FROM reports r
WHERE r.tenant_id = :verifiedTenantId
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1 FROM report_acl a
      WHERE a.tenant_id = r.tenant_id
        AND a.report_id = r.id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_read = TRUE
    )
  )
ORDER BY r.id
LIMIT :limit OFFSET :offset;
```

This is an illustrative filter. If classification, group, status, or Deny rules also apply, fold those conditions into the query or an equivalently verified filtering pipeline. `count`, `search`, `sort`, and pagination can also leak metadata about unauthorized records if unscoped.

### Batches must never check one object and allow the rest

```http
POST /api/reports/bulk-delete
Content-Type: application/json

{"ids":["R42","R99","S17"]}
```

Suppose Alice owns R42, Bob owns R99, and S17 sits in another tenant. Checking only that Alice owns the **first item R42** and deleting all three is a severe flaw.

Two common policies:

- **All-or-nothing:** execute only if **every ID** is authorized for `report:delete`, same tenant, valid owner/ACL, and eligible state; if any fails, touch nothing.
- **Authorized subset:** operate only on verified authorized objects with an explicit partial-success contract that avoids leaking the existence of denied IDs.

For all-or-nothing, handle duplicate IDs, nonexistent IDs, and races between check and execution. Use transactions/locking or conditional writes for atomicity; **never count raw request IDs** when duplicates are present.

### Exports require functional and object permissions

Owning a report or reading R42 **does not authorize** downloading a tenant-wide CSV. For `POST /reports/export`, enforce a separate `report:export` permission, filter records by owner/ACL/tenant, constrain fields/PII, and check session assurance per policy. For background exports, bind jobs to verified subject/tenant/resource scopes; workers must never use service accounts to bypass ownership.

### GraphQL and related APIs

Permission on a root `project` resolver does not let a nested `project.reports` resolver dump all reports. Resolve and enforce policy at every resource boundary. With GraphQL DataLoader/caches, key by tenant and canonical resource so cached objects or authz decisions never leak across users. Likewise, `/users/:id/reports` must never assume `:id` equals the caller and skip subject/tenant checks.

## 14. Caches, background jobs, and ownership revocation

Ownership changes over time. When Alice transfers R42 to Bob, Alice's cached `Permit` may immediately become invalid. Authorization caches must track:

| Cache | Minimum dimensions to verify | If omitted |
|---|---|---|
| Resource metadata | Resource type, canonical ID, tenant, version | Wrong owner or wrong tenant cached |
| Permission decisions | Subject, action, tenant, resource, policy version, owner/ACL revision | Stale `Permit` after transfer |
| Session/role | Subject, tenant, session state, entitlement revision | Cross-tenant or revoked role reused |
| Export files/jobs | Job owner, tenant, resource scope, expiry | Unprivileged user keeps downloading files |
| Frontend responses | User, tenant, visible fields, object version | UI displays another user's data |

Cache freshness must satisfy **permission revocation SLAs**. On owner change, invalidate by resource/tenant, bump versions/epochs, or recheck at sensitive access points. **Never use unbounded `Permit` caches** when ownership/ACLs are mutable.

### Background jobs and ownership changes

```text
T1: Alice owns R42, queues a report export job.
T2: R42 transfers to Bob; Alice's export permission is revoked.
T3: Worker starts under a service identity with DB read rights.
T4: Alice attempts to download the generated file.
```

Design points to specify clearly:

1. Authority to enqueue at T1 does not grant perpetual data access.
2. Worker at T3 must obey the policy-approved recheck/snapshot model; never treat service identity as Alice's authorization.
3. Output files/jobs carry their own owner and scope; the T4 download API must verify access on the **job/file**, tenant, and current policy. If using signed URLs, recognize they may remain valid until expiry without dedicated revocation controls.
4. When a job is cancelled for lost permissions, partial files must be **undownloadable**, cleaned up, and audited.

**Files already downloaded to a user's machine cannot be recalled** merely by changing server ownership. Design export policies, field classifications, watermarks, TTLs, and download limits accordingly.

### Concurrent owner transfer and other mutations

An owner transfer and a content update can run in parallel. When ownership lives in the same database, conditional updates on `owner_id` and `version` prevent many races. When permissions come from an external group/ACL service, define consistent evaluation, staleness limits, and invalidation strategies. Optimistic concurrency alone cannot prevent permissions in an external system from changing between two calls.

## 15. Common ownership design mistakes

| Mistake | Consequence | Prevention |
|---|---|---|
| Checking `ownerId` from body | Caller claims ownership | Load owner from resource DB |
| Checking only role or token scope | Editor edits every report | Combine permissions with owner/ACL and tenant |
| Using `createdById` instead of `ownerId` | Former creator keeps editing post-transfer | Separate current owner from creator |
| `isOwner || isAdmin` without tenant scope | Tenant B admin crosses into tenant A | Bind tenant on **every** grant path |
| Update query uses only `WHERE id=:id` | TOCTOU, writes wrong record post-check | Conditional write on tenant, owner/ACL, status, version |
| Check path ID, write body ID | BOLA despite initial check | Operate strictly on resolved canonical resource |
| Serializer uses `{...entity}` | Leaks `ownerId`, sensitive fields, internal columns | Field-level projections and DTO allowlists |
| Allowing `PATCH` to edit `ownerId` | Self-takeover or stripping others' ownership | Dedicated transfer endpoint and write-field policy |
| Checking parent owner without verifying child link | Accesses child files under another parent | Verify parent–child link with tenant |
| Batch checks only the first ID | Bulk-deletes unauthorized records | Per-ID policy, proper transaction/scope |
| Decision cache omits owner version | Access persists after transfer | Scoped cache keys/invalidation/versioning |
| Missing/malformed owner passes through | Fail-open on PIP error | Fail closed, return `Indeterminate` |
| Owner bypasses MFA/classification | Circumvents ABAC constraints | Ownership never overrides constraints |
| Relying on unguessable IDs as security | Anyone knowing the URL gains access | Server-side object-level checks |
| Role name `superadmin` skips all predicates | Cross-tenant data exposure | Scoped admin policies with approval/audit |
| Logging entire record on PDP Deny | Data leak via telemetry | Log minimal metadata, never sensitive values |

### Where can the "ownership equals permission" mindset fail?

In early products, creators are owners and owners can read everything **at creation time**. As features grow—owner transfer, co-ownership, project ownership, tenant admins, ACL inheritance—"once created" breaks down. Define **business invariants and regression tests**, rather than naming a column `ownerId` and hoping the entire codebase uses it safely.

## 16. Auditing and governing ownership policies

An ownership decision may need forensic explanation months later. Audits should record:

1. **Verified identity** of actor, tenant, action, canonical resource type/ID, and correlation/request ID.
2. **Evaluated permission path**: owner, ACL editor, delegated reader, or explicit admin role; policy version and `Permit/Deny/Indeterminate` result.
3. **Resource version** and owner-change details: old/new owner IDs, who initiated transfer, approvals/acceptance, commit outcome.
4. **Necessary context**: session state, assurance met or not, tenant scope—without storing tokens or MFA secrets.
5. **Execution outcome:** whether the update/delete/transfer actually persisted or was merely allowed in theory; affected row counts / new version as appropriate.

Never log full report contents or object secrets just to prove ownership. When owner IDs themselves are sensitive personal info, restrict audit/log viewers and retention. **Decision** audits and **DB commit** audits are distinct events: `Permit` does not prove success, especially if owner/version changed before write.

### Policy versioning and owner model changes

When evolving from "single user owner" to "team owner", review:

- Schema and migrations: `owner_type`/`owner_id` or relation table; uniqueness and tenant constraints.
- How `isEffectiveOwner` computes per action; team membership must not auto-grant delete/transfer.
- Cache keys, versions, and invalidation on team membership changes.
- Create/update/transfer APIs, batches, exports, search, GraphQL, and admin tools.
- Audits and ACLs/grants derived from the old owner model.
- Test suites for cross-tenant access, creator/assignee rights, ownership transfers, and error paths.

If a policy update newly allows owners to export or share automatically, existing owners receive **unexpected new permissions**. Require change approval, permission migrations if needed, versioned rollouts, and tests before enabling; never quietly expand ownership privileges without impact assessment.

## 17. Ownership and BOLA/IDOR test matrix

Prepare hypothetical fixtures:

- Tenant `alpha`: R42 (owner Alice, `draft`), R99 (owner Bob, `draft`), R77 (owner Alice, `locked`).
- Tenant `beta`: B17 (owner Alice, different tenant).
- Alice holds `report:read`/`report:update` in `alpha`; Bob holds permissions per policy; viewers lack `report:update`.
- Resources may hold `editor ACL` or `viewer ACL`; creator and owner sometimes differ.

| ID | Scenario | Expected outcome |
|---|---|---|
| O01 | Alice has update permission and owns draft R42 in alpha | Allow if session valid |
| O02 | Alice changes URL to Bob's R99 | `Deny`; R99 unchanged |
| O03 | Alice sends `{"ownerId":"alice"}` when updating R99 | Never treat body as owner proof |
| O04 | Alice holds alpha editor role, edits beta's B17 | `Deny` due to wrong tenant |
| O05 | Alice owns B17 in beta while active in alpha | `Deny`; never ignore tenant for owner |
| O06 | R42 owner lacks `report:delete` | Cannot delete despite owning |
| O07 | Alpha viewer has read ACL on R42, attempts update | Cannot escalate read permission to update |
| O08 | Alice edits `locked` R77 | `Deny` due to state |
| O09 | Alice holds editor ACL on R99 and update permission | `Permit` if policy permits and DB enforces ACL |
| O10 | Alice holds viewer ACL on R99, no editor ACL | Cannot update R99 |
| O11 | R42 has `createdById=bob`, `ownerId=alice` | Alice evaluated as current owner; Bob retains no automatic rights |
| O12 | R42 changes owner Alice → Bob before Alice writes | Conditional update/version refuses write |
| O13 | API checks R42 yet body specifies `reportId=R99` | Must never write R99 |
| O14 | Create API receives `ownerId=bob` without create-on-behalf permission | Must not assign owner Bob |
| O15 | PATCH API receives `tenantId`, `ownerId`, `approvedById` | Non-allowlisted fields are not written |
| O16 | Transfer R42 owner to member of another tenant | Deny unless cross-tenant policy exists |
| O17 | Transfer owner without `report:transfer_owner` | Deny despite owning |
| O18 | Transfer owner with missing or stale MFA | Deny/step-up per contract, zero writes |
| O19 | Transfer owner when version already incremented | Never report success if conditional update failed |
| O20 | Owner of project P7 requests a report outside P7 | Do not treat R42 as child of P7 |
| O21 | Owner of R42 accesses attachment A9 belonging to R99 | Refuse access merely by knowing attachment ID |
| O22 | Batch includes R42 and R99; Alice owns only R42 | Must not touch R99; obey all-or-nothing/partial mode |
| O23 | Export all alpha reports including Bob's private ones | Zero unauthorized records/fields in output |
| O24 | List/search/count includes records outside user's ACL | Zero out-of-scope data or metadata leaks |
| O25 | Owner changed while cache still holds stale `Permit` | Enforce versioning/invalidation/freshness |
| O26 | Expired session, locked account, or revoked membership | Never grant access merely because `ownerId` matches |
| O27 | PIP missing owner/tenant/status or malformed schema | Fail closed; never default owner to subject |
| O28 | Client tries identical report ID in another tenant | Never collide caches or resolve wrong object |
| O29 | GraphQL nested report/comment returns raw owner data | Enforce object and field policies |
| O30 | Job executes after owner/ACL changed | Follow recheck/snapshot policy; never substitute service account |
| O31 | Restricted record; Alice owns yet has low clearance | `Deny` per ABAC |
| O32 | Owner tries approving self-created report under maker-checker | `Deny` per SoD policy |
| O33 | Error response leaks owner name of unauthorized report | Never disclose out-of-scope metadata |
| O34 | Concurrent update and transfer requests | Cannot bypass commit-time owner/version guards |
| O35 | Audit write fails on mandatory-audited operation | Enforce approved fail-closed policy; never silently skip audit |

### Assert real outcomes, not just status codes

For every case, verify:

1. **HTTP:** status/response reveals no out-of-scope objects or owners.
2. **Database:** row counts, owner, tenant, status, version, and columns remain accurate post-request.
3. **Side effects:** zero unauthorized files, jobs, emails, events, or webhooks on `Deny`.
4. **Caches:** post-transfer users/tenants receive no expired data or permissions.
5. **Audits:** actor, resource, action, decision, and commit outcome recorded accurately without secrets.

Also include **positive tests** so the suite does not pass falsely by denying everything. For BOLA bugs, two users in the same tenant with different owners are essential fixtures; testing only cross-tenant cases misses intra-tenant IDORs.

## 18. TypeScript unit tests for ownership policy

Examples using the types and functions from section 8. `expect` assumes Jest/Vitest; these test pure logic with already-verified inputs, not database integration.

```ts
const NOW = 1_800_000_000_000;

const alice: Subject = {
  id: "alice",
  active: true,
  memberTenantIds: ["alpha"],
  permissionsByTenant: {
    alpha: [
      "report:read",
      "report:update",
      "report:delete",
      "report:transfer_owner",
    ],
  },
  tokenPermissions: [
    "report:read",
    "report:update",
    "report:delete",
    "report:transfer_owner",
  ],
  clearance: "standard",
};

const session: VerifiedSession = {
  subjectId: "alice",
  valid: true,
  activeTenantId: "alpha",
  mfaVerifiedAtMs: NOW - 60_000,
};

const r42: Report = {
  id: "R42",
  tenantId: "alpha",
  ownerId: "alice",
  createdById: "bob",
  editorIds: [],
  viewerIds: [],
  status: "draft",
  classification: "internal",
  version: 8,
};

const ctx: Context = { nowMs: NOW };

expect(decideReportAction(
  alice, session, "report:update", r42, ctx,
).effect).toBe("Permit");

expect(decideReportAction(
  alice, session, "report:update",
  { ...r42, ownerId: "bob" }, ctx,
).effect).toBe("Deny");

expect(decideReportAction(
  alice, session, "report:update",
  { ...r42, tenantId: "beta" }, ctx,
).effect).toBe("Deny");

expect(decideReportAction(
  alice, session, "report:update",
  { ...r42, status: "locked" }, ctx,
).effect).toBe("Deny");

expect(decideReportAction(
  alice, session, "report:update",
  { ...r42, ownerId: "bob", editorIds: ["alice"] }, ctx,
).effect).toBe("Permit"); // editor ACL path allowed by policy

expect(decideReportAction(
  alice, session, "report:delete",
  { ...r42, ownerId: "bob", editorIds: ["alice"] }, ctx,
).effect).toBe("Deny"); // edit ACL does not grant delete

expect(decideReportAction(
  { ...alice, permissionsByTenant: { alpha: ["report:read"] } },
  session, "report:update", r42, ctx,
).effect).toBe("Deny"); // owner still needs update permission

expect(decideReportAction(
  alice, session, "report:transfer_owner", r42, ctx,
).effect).toBe("Permit");

expect(decideReportAction(
  alice,
  { ...session, mfaVerifiedAtMs: NOW - 10 * 60_000 },
  "report:transfer_owner", r42, ctx,
).effect).toBe("Deny");

expect(decideReportAction(
  alice, session, "report:read",
  { ...r42, classification: "restricted" }, ctx,
).effect).toBe("Deny");

expect(decideReportAction(
  alice, session, "report:update",
  { ...r42, ownerId: "" }, ctx,
).effect).toBe("Indeterminate");
```

### Integration tests that unit tests cannot replace

`decideReportAction` can be flawless while the application remains vulnerable if the controller skips calling it, the repository uses the wrong ID, or SQL omits the owner predicate. Always test live HTTP and database paths:

```text
Given:
  Alice and Bob in tenant alpha.
  Alice owns R42.
  Bob owns R99.
  Alice has report:update yet no ACL on R99.

When:
  Alice sends PATCH /reports/R99
  with body {"title":"Attack","ownerId":"alice"}.

Then:
  API fails.
  R99.title, R99.ownerId, R99.version remain unchanged.
  No side-effect jobs/events mutate R99.
  Audit records denied authorization for R99.
```

Concurrency tests should run **two transactions/requests**: request A reads the old version, request B transfers owner and bumps version, then request A attempts to write. Verify zero unauthorized updates and that the API returns an optimistic-lock conflict instead of retrying with stale permissions.

## 19. Case study: Document with transferred ownership

A tenant-scoped contract management application holds:

| Contract | Tenant | Current owner | Creator | Status |
|---|---|---|---|---|
| `C10` | `north` | Mai | Nam | `draft` |
| `C11` | `north` | Nam | Nam | `approved` |
| `C99` | `south` | Mai | Mai | `draft` |

Mai is `editor` in `north` and `viewer` in `south`. Nam created C10 and later transferred ownership to Mai. Sample APIs:

```http
GET   /contracts/:id
PATCH /contracts/:id
POST  /contracts/:id/transfer-owner
POST  /contracts/export
GET   /projects/:projectId/contracts/:contractId
```

The developer wrote:

```ts
// Intentionally flawed for analysis.
async function updateContract(req: HttpRequest) {
  if (req.user.role !== "editor") return forbidden();
  const ownerId = req.body.ownerId ?? req.user.id;
  if (ownerId !== req.user.id) return forbidden();
  return db.contracts.update(req.params.id, req.body);
}
```

**Analysis tasks:**

1. Which untrusted data sources appear in the code? Why can neither body `ownerId` nor a global role enforce access?
2. Under which conditions may Mai edit C10, C11, and C99? Distinguish owner, tenant-scoped role, and approved state.
3. Does Nam retain permission to edit C10 solely because `createdById=Nam`? When can an ACL/delegation provide a separate access path?
4. Design load and conditional-update queries to stop BOLA/IDOR; where should `tenantId`, `ownerId`, status, and version be enforced?
5. Which permissions/conditions does `transfer-owner` need, how do you verify the recipient is in the same tenant, and how do you block mass assignment?
6. When exporting C10 and C11 into one file, how must object/field permissions be evaluated?
7. For nested `/projects/P7/contracts/C10`, which parent–child relation must be proven?
8. Write at least ten test cases covering current owner, former creator, ACL, wrong tenant, role, state, transfer, races, caches, and PIP timeouts.

**Hint:** Every decision depends on verified active identity/tenant, real DB contract state, and tenant-scoped action permissions. C10 is editable only if Mai holds permission, satisfies owner/ACL, draft state, and other guards; C11 is owned by Nam and approved; C99 lives in `south`, so `north`'s editor role has zero effect. Give transfer-owner, export, and nested resources dedicated policies. Conditional SQL writes or transactions stop state changes between check and write.

## 20. Implementation checklist and key takeaways

Before shipping ownership-protected endpoints to production:

1. **Authenticate the actor** server-side and map actions from routes, never trusting client-asserted subjects/roles.
2. **Resolve the exact canonical resource**, ID, type, tenant, owner, and version from authoritative sources.
3. **Distinguish owner from creator/assignee/ACL/delegate**, never treating creators as current owners when transfers are possible.
4. **Check tenant-scoped roles/permissions**, combining ownership with mandatory checks such as session, classification, status, and Deny.
5. **Forbid editing owner** through normal update DTOs; give `transfer-owner` dedicated permissions, recipient validation, tenant constraints, and audits.
6. **Enforce ID/tenant/owner/ACL/status/version at write time**, preventing TOCTOU and check-ID vs. write-ID mismatches.
7. **Verify all resource boundaries** across parent–child, lists, batches, search, exports, GraphQL, jobs, and downloads.
8. **Manage caches/revocation** whenever owners, roles, ACLs, sessions, or policies change; never trust decisions indefinitely.
9. **Fail closed** on missing owner/tenant/permission attributes or PIP/PDP errors; never default owner to current user.
10. **Test both Permit and Deny** using two users in one tenant, two separate tenants, creator vs. owner, and concurrent operations.
11. **Audit decisions and commits separately** without logging sensitive content; prove both what was authorized and what actually persisted.
12. **Review policy/schema changes** when adding co-owners, group owners, admin rights, or transfers so old data does not inadvertently gain unintended access.

**Key takeaway:** **Ownership is a relationship on a specific resource**, not a global role and not automatic permission for all actions. Safe verification always relies on the **current owner from a trusted source**, **the exact resource and tenant**, combined with action, RBAC/ABAC, ACLs, session, and state. The PEP executes only on a trustworthy `Permit`; the database enforces critical invariants at write time. That boundary is essential to stop swapped IDs, self-asserted owners, and stale permissions from exposing or corrupting other users' objects.
