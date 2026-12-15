# Object-level API check: checking permissions on the exact object when calling an API

In a multi-tenant report management system, Lan is logged in and permitted to view report `R-17` belonging to project P-10 of tenant A:

```http
GET /api/tenants/A/projects/P-10/reports/R-17
Authorization: Bearer <access-token>
```

Lan changes the ID to `R-99`. If the backend checks only "Lan is logged in" or "Lan has the viewer role" and runs `SELECT * FROM reports WHERE id = :reportId`, the API can return a document belonging to another project or another tenant. Lan does not need to crack passwords or guess JWTs: **swapping one ID is enough to try crossing authorization boundaries**.

This is **Broken Object Level Authorization (BOLA)**, often also called **Insecure Direct Object Reference (IDOR)**. The vulnerability arises when an API takes an object identifier from a request yet **fails to verify that the subject is authorized to perform the action on that exact object**. It can occur on GET, PATCH, DELETE, export, approve, ownership transfer, file download, GraphQL, batch, and even background jobs.

An **object-level API check** is the **server-side** verification of:

```text
authenticated subject
  + actual action the API is about to perform
  + authoritative resource fetched from a trusted data source
  + tenant, relationships, ACLs, and current context
  -> decision PERMIT / DENY / unable to evaluate
```

This lesson belongs to the **API authorization** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The module aims to cover subject–action–resource–context, distinguishing **authentication** from **authorization**, combining RBAC, ABAC, object-level and tenant-level permissions, server-side enforcement, policy/audit management, and testing access flaws. This lesson focuses on **real object-level enforcement points in APIs**, not just theoretical definitions.

## 1. Authentication does not replace per-object checks

A valid access token answers: **who is sending the request** and what claims were verified under the token contract. It **does not answer** which documents that person may read or edit.

| What is known | What cannot be concluded |
| --- | --- |
| Lan logged in successfully | Lan can read every report |
| Lan holds role `viewer` in tenant A | Lan can view reports in every project of A |
| Lan is the owner of R-17 | Lan is the owner of R-99 |
| The URL says `/tenants/A/` | The resource actually belongs to A |
| Report ID is a hard-to-guess UUID | Anyone knowing the UUID has access rights |
| Gateway allowed the `report.read` route through | Backend must return the requested report |
| UI hides the Delete button | DELETE API cannot be called directly |
| SQL returned one row | The user has permission on that row |

**Core invariant:** every request operating on an object must verify permission for **the exact object being used**. Authenticating the user and checking only the function is not enough.

### BOLA and BFLA differ yet can occur together

- **BOLA:** the user is allowed to use the function yet accesses an **unauthorized object**. For example, a viewer reads someone else's invoice by changing the ID.
- **Broken Function Level Authorization (BFLA):** the user invokes a **function/action** they were never granted. For example, a viewer calls `/admin/users/grant-role`.
- A single request can trigger both: a user lacks `invoice.approve` and also does not belong to the tenant owning the invoice.

Proper checks evaluate **both action and object**. When a policy allows only `report.read`, it must not imply `report.export` or `report.delete` is permitted as well.

## 2. Decision model with subject, action, resource, and context

Suppose user Lan has an active membership in A/P-10 and role `editor`. Report R-17 belongs to A/P-10, while R-99 belongs to A/P-20.

```text
authorize(
  subject = {
    userId: "lan",
    tenantId: "A",
    projects: ["P-10"],
    role: "editor"
  },
  action = "report.update",
  resource = {
    id: "R-17", tenantId: "A", projectId: "P-10",
    ownerId: "mai", status: "draft", classification: "internal"
  },
  context = {
    membershipActive: true, policyVersion: "...",
    requestTime: "...", legalHold: false
  }
)
```

Decisions may rely on:

1. **Identity:** subject is authenticated and session remains valid.
2. **Tenant:** subject's current membership in the selected tenant and the resource's actual tenant must align.
3. **Object scope:** user belongs to the resource's project, is owner, or has an **exact-object** ACL/relationship grant per policy.
4. **Action:** `read` differs from `update`, `export`, `delete`, `approve`, and `share`.
5. **ABAC:** draft/published state, classification, legal hold, limits, MFA, access purpose, expiry.
6. **Field constraints:** access to a record does not grant viewing/editing every field.
7. **Time/consistency:** permissions and state must still be valid at read/commit time per policy.
8. **Obligations:** audit, masking, watermarking, approval, or step-up when mandatory.

**Permission to read R-17 does not carry over to R-99.** Even if R-99 is in the same tenant yet a different project, passing the tenant check is still not enough.

### API decision path

```mermaid
flowchart TD
    REQ["HTTP / GraphQL / RPC request"] --> AUTH["Authenticate actor + verify selected tenant"]
    AUTH --> ROUTE["Route/method -> server-side action"]
    ROUTE --> LOAD["Fetch authoritative resource with tenant scope"]
    LOAD --> DEC{"PDP: action on this resource Permitted?"}
    DEC -->|DENY / insufficient facts| STOP["Return no data, cause no side effects"]
    DEC -->|PERMIT| OBL["PEP checks obligations, fields, and state"]
    OBL --> EXEC{"Does action write data?"}
    EXEC -->|No| DTO["Authorized projection -> Response"]
    EXEC -->|Yes| TX["Conditional transaction, version, audit"]
    TX --> RES["Commit succeeded -> Safe response"]
```

Never let any branch jump straight from `AUTH` or `LOAD` to `DTO` bypassing `DEC`.

## 3. An ID is a selector, not a permission

Clients commonly control one or more IDs:

```http
GET    /tenants/A/reports/R-17
PATCH  /tenants/A/reports/R-17
DELETE /tenants/A/reports/R-17
POST   /tenants/A/reports/R-17/share
GET    /tenants/A/projects/P-10/reports/R-17/attachments/F-9
```

Fields `tenantId`, `projectId`, `reportId`, and `attachmentId` in the URL are **lookup inputs**. The server must load real relationships from the DB/relationship store and verify them. The same string `R-17` can exist in two tenants if the key is `(tenant_id, id)`.

```json
{
  "reportId": "R-17",
  "tenantId": "A",
  "ownerId": "user-lan",
  "isOwner": true,
  "allowed": true
}
```

The JSON above **is not proof of permission**; an attacker can alter any field. Clients are allowed to say "I want to edit R-17", never to assert "R-17 belongs to me".

### Do not rely on ID unpredictability

UUIDs, ULIDs, random IDs, or signed URLs can **reduce object enumeration**, yet they do not replace authorization. IDs can leak in logs, links, emails, notifications, browser history, telemetry, or shared data.

If a product genuinely uses **capability URLs** to grant access, that must be a dedicated security design with explicit scope, audience, expiry, secrecy, revocation, and audit. Never treat every URL containing an unguessable ID as a capability.

### Do not let clients swap permission identities

Never trust:

```text
X-User-Id: admin
X-Tenant-Id: B
X-Role: manager
X-Is-Owner: true
request.body.allowedActions = ["delete", "share"]
```

Unless emitted and protected by a trusted system over an authenticated channel, these values are untrusted input. The server obtains the principal from authentication, membership/ACL from authoritative sources, and objects from the DB.

## 4. Every API action must be explicitly identified

Object-level checks are not just a single `if (resource.ownerId === user.id)` applied to every API.

| Endpoint | Canonical action | Illustrative object policy |
| --- | --- | --- |
| `GET /reports/:id` | `report.read` | Membership + read permission on report |
| `PATCH /reports/:id` | `report.update` | Scope + update grant + draft status |
| `DELETE /reports/:id` | `report.delete` | Scope + delete permission + no legal hold |
| `POST /reports/:id/share` | `report.share` | Owner/share grant and eligible recipient |
| `POST /reports/:id/export` | `report.export` | Export permission, MFA/purpose/field policy |
| `POST /reports/:id/approve` | `report.approve` | SoD, limits, revision, state |
| `GET /reports` | `report.list` | Query filtered by readable object set |
| `POST /reports` | `report.create` | Create permission on **target parent/project** |
| `POST /reports/bulk-delete` | `report.bulk_delete` + each `report.delete` | Check permission on every report in batch |
| `GET /reports/:id/attachments/:fileId` | `attachment.read` | Parent–child relationship + attachment permission |

**Action is attached by the server from the handler/route**, not `?action=read` sent by the client. If aliases, API versions, GraphQL resolvers, or workers execute the same action, consistent policy is required.

### Owner rights are not admin rights

An owner may read/edit a document yet must not self-approve their own submission or delete a document under legal hold. A manager role may list reports in a project yet must not automatically read restricted reports in another project.

Therefore model **action-aware permissions** rather than just assigning a `canAccess(report)` flag.

## 5. Standard pattern for GET on a single resource

A safe handler reading a report should follow this order:

1. Authenticate the principal.
2. Verify the tenant selector and active membership.
3. Load the authoritative report via tenant-scoped lookup.
4. Load trusted project/owner/ACL/ABAC attributes.
5. Decide `report.read` on that **specific report**.
6. Build a response DTO containing only permitted fields.
7. Complete mandatory auditing before sending the response.

### SQL querying the right tenant and object

```sql
-- :trustedTenantId is server-verified from membership.
SELECT r.id, r.tenant_id, r.project_id, r.owner_user_id,
       r.status, r.classification, r.version
FROM reports AS r
WHERE r.tenant_id = :trustedTenantId
  AND r.id = :requestedReportId
  AND r.deleted_at IS NULL;
```

A returned record **is not yet Permit**. It is the authoritative resource for the PDP to evaluate. Never return `SELECT *` or an ORM entity directly before completing policy evaluation.

Some systems fold permissions into the query to fetch only permitted rows. That approach still requires accurate scope and action logic, especially with complex ABAC/ACLs.

### Separate nonexistent from unauthorized

For out-of-tenant resources, an endpoint may return `404` to avoid disclosing existence. For existing resources where the actor lacks permission, return `403` or `404` per contract. Never turn error codes or detailed messages into an "oracle" allowing users to probe secret reports.

When the database/PDP fails, return an appropriate operational error and **never return the resource**. Never turn an evaluation error into a `200` response with a raw payload.

## 6. List and search: protect object sets, not just single GETs

An API might protect `GET /reports/:id` yet leak data through:

```http
GET /tenants/A/reports
GET /tenants/A/reports?ownerId=user-mai
GET /tenants/A/reports/search?q=budget
GET /tenants/A/reports/count
```

If `findMany()` returns the whole tenant and the client filters it, the actor still received unauthorized metadata. If the app fetches 20 global rows and filters in memory, pagination/count/ranking break or leak data signals.

**List policy is a query over the permitted resource set**, not just checking a `report.list` role.

### Scoped query by membership/ACL

Assuming tables:

```text
reports(tenant_id, id, project_id, owner_user_id, status, ...)
project_memberships(tenant_id, project_id, user_id, active, role)
report_acl(tenant_id, report_id, subject_id, action, active)
```

Example where users see reports in **projects where they are members** with role viewer or higher:

```sql
SELECT r.id, r.project_id, r.title, r.status
FROM reports AS r
JOIN project_memberships AS m
  ON m.tenant_id = r.tenant_id
 AND m.project_id = r.project_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE r.tenant_id = :trustedTenantId
  AND r.deleted_at IS NULL
  AND m.role IN ('viewer', 'editor', 'manager')
ORDER BY r.id
LIMIT :validatedPageSize;
```

This is an **illustrative policy**; it does not yet cover classification, object grants, ABAC, or field-level rules. If restricted reports may only be read by managers, filter further **before** LIMIT/count or use an alternative authorized-set strategy.

If the app supports granting `report.read` directly to users **outside the project**, the policy must explicitly specify when that grant crosses the project boundary. Never carelessly insert `OR acl.subject_id = :actorId` in a way that bypasses tenant or classification checks.

### Counts and aggregates are also within authorization scope

```sql
-- INSUFFICIENT if only some projects are readable.
SELECT COUNT(*)
FROM reports
WHERE tenant_id = :trustedTenantId;
```

A single count number can disclose the existence of unauthorized documents. `COUNT`, `SUM`, `AVG`, facets, autocomplete, sorting by sensitive fields, search snippets, and CSV exports require **matching scope**, and even separate permissions to limit inference.

### Cursor pagination and sorting

Cursors must bind to **tenant, filters, sort order, and permission sets per contract**, avoiding using a tenant B cursor in tenant A or leaking hidden rows. If membership changes across pages, an appropriate consistency/freshness policy is needed; never trust a cursor as proof of permission.

## 7. Nested resources: verify the entire parent–child chain

URLs may contain IDs across multiple levels:

```http
GET /tenants/A/projects/P-10/reports/R-17/comments/C-9
```

The server must verify:

```text
comment C-9 belongs to report R-17
report R-17 belongs to project P-10
project P-10 belongs to tenant A
actor has comment.read under specific policy
```

If the backend loads `C-9` by `commentId` alone, an attacker can attach a comment ID from R-99 onto R-17's URL to bypass authorization.

### SQL JOIN enforcing tenant and relationships

```sql
SELECT c.id, c.body, c.created_by_user_id
FROM report_comments AS c
JOIN reports AS r
  ON r.tenant_id = c.tenant_id
 AND r.id = c.report_id
JOIN projects AS p
  ON p.tenant_id = r.tenant_id
 AND p.id = r.project_id
WHERE c.tenant_id = :trustedTenantId
  AND c.id = :commentId
  AND r.id = :reportId
  AND p.id = :projectId
  AND c.deleted_at IS NULL
  AND r.deleted_at IS NULL;
```

The query verifies the parent–child chain. **It does not prove by itself that the actor has `comment.read`**: you must still evaluate report/project scope, classification, state, and comment policy. A report owner may be able to read the report yet not restricted internal comments if policy separates those permissions.

### Watch out for colliding IDs and tenant-less JOINs

```sql
-- WRONG if report_id is unique only within a tenant.
JOIN reports r ON r.id = c.report_id
```

A comment in tenant A could JOIN to a report in tenant B sharing the same ID. Use composite keys and foreign keys appropriately:

```sql
-- Example if reports has PRIMARY KEY (tenant_id, id).
ALTER TABLE report_comments
ADD CONSTRAINT fk_comment_report_same_tenant
FOREIGN KEY (tenant_id, report_id)
REFERENCES reports (tenant_id, id);
```

Foreign keys protect relational integrity, **not user authorization**.

### Moving a resource to another parent

When moving a report from P-10 to P-20, permissions can change. Any `report.move` action must verify **source and destination** scopes, tenant permissions, impact on ACLs/caches, and consistent transactions. Never simply let anyone with update access edit `projectId` in the body.

## 8. Create: no object exists yet; check parent and server-owned fields

Object-level authorization does not mean checking only pre-existing resources. For:

```http
POST /tenants/A/projects/P-10/reports

{ "title": "Forecast", "tenantId": "B", "ownerId": "admin" }
```

the server must evaluate **permission to create under parent P-10**:

1. Authenticate actor and tenant membership.
2. Load the authoritative project, verifying tenant/project and status.
3. Check `report.create` on the **target project**, quotas, and business policy.
4. Allowlist client-settable fields (e.g., `title`).
5. Populate `tenantId`, `projectId`, `ownerId`, `createdBy`, `status` from server context/logic.
6. Create the resource + owner relation + audit/outbox if needed within a transaction.
7. Never return unauthorized values/permissions in the response.

Example:

```ts
const created = await tx.reports.insert({
  tenantId: verifiedProject.tenantId,
  projectId: verifiedProject.id,
  ownerId: authenticatedActor.id,
  title: validatedTitle,
  status: "draft",
});
```

Never run `db.reports.create({ data: request.body })` if the body can hold system-owned fields. Likewise, endpoints creating comments or files must verify the target parent/resource before inserting.

## 9. Update, delete, and transitions: check before side effects

A flawed PATCH endpoint:

```ts
// UNSAFE.
await db.reports.update({
  where: { id: request.params.reportId },
  data: request.body,
});
```

Flaws include:

- Missing tenant guard.
- Missing actor/action object-level policy.
- Body can overwrite `ownerId`, `tenantId`, `projectId`, `status`, or sensitive fields (**mass assignment**).
- Missing draft/locked/legal hold status checks.
- Missing version/precondition checks against stale updates.
- Potentially returns the raw ORM entity exposing fields.

**Being allowed to edit a report does not mean editing every field or transitioning every state.** Action `report.update` may allow editing only `title/summary` in `draft`. Approve, export, share, move, delete, and transfer owner should be **separate actions**.

### Conditional UPDATE

```sql
UPDATE reports
SET title = :validatedTitle,
    version = version + 1
WHERE tenant_id = :trustedTenantId
  AND id = :reportId
  AND project_id = :authorizedProjectId
  AND status = 'draft'
  AND version = :expectedVersion
  AND deleted_at IS NULL;
```

Count success only when **exactly one row** changes. This is an extra defense layer after PDP; `WHERE tenant_id` does not prove the actor's role/ACL allows it. If row count is 0, handle conflict/deny/not found per contract, **never reporting updated**.

### DELETE also needs its own policy

```sql
-- WRONG:
DELETE FROM reports WHERE id = :id;

-- Illustrates data-scope layer only, after delete policy Permits.
DELETE FROM reports
WHERE tenant_id = :trustedTenantId
  AND id = :id
  AND status = 'draft'
  AND version = :expectedVersion;
```

Deletion impacts comments, files, audits, retention, and legal holds; never automatically let owners delete if business rules forbid it. Soft-delete is also a mutation requiring authorization.

## 10. TypeScript model for an Object-level PDP

This section illustrates checking `report.read`, `report.update`, `report.share`, `report.export`, and `report.delete`. Example policy:

- Only users with active membership in the exact tenant **and project** may invoke actions on reports.
- `viewer` may read; `editor` may read/edit drafts; `manager` adds export/delete under conditions.
- Owners may edit drafts and share published/internal reports, yet cannot bypass clearance/tenant.
- ACLs can grant actions on an **exact report**, yet **never bypass project membership** under the example policy.
- Restricted reports require restricted clearance; legal hold blocks update/delete.
- Export requires published status, manager **or** export ACL, approved purpose, and recent MFA.
- Any unknown action, missing attribute, or expired/invalid context Denies.
- This is a learning policy, not a role taxonomy to copy blindly into production.

### 10.1. Types and action registry

```ts
type ReportAction =
  | "report.read"
  | "report.update"
  | "report.share"
  | "report.export"
  | "report.delete";

type Role = "viewer" | "editor" | "manager";
type Classification = "internal" | "restricted";

type Subject = {
  userId: string;
  tenantId: string;
  active: boolean;
  role: Role;
  projectIds: readonly string[];
  clearance: Classification;
};

type Report = {
  id: string;
  tenantId: string;
  projectId: string;
  ownerId: string;
  status: "draft" | "published" | "locked";
  classification: Classification;
  legalHold: boolean;
  version: number;
};

type VerifiedAclGrant = {
  tenantId: string;
  resourceId: string;
  granteeUserId: string;
  action: ReportAction;
  active: boolean;
};

type AccessContext = {
  nowMs: number;
  mfaVerifiedAtMs: number | null;
  exportPurposeApproved: boolean;
};

type Decision =
  | { effect: "PERMIT"; reason: "REPORT_POLICY_MATCHED" }
  | { effect: "DENY"; reason: string };

const CLASSIFICATION_LEVEL: Record<Classification, number> = {
  internal: 0,
  restricted: 1,
};

const ROLE_ACTIONS: Record<Role, ReadonlySet<ReportAction>> = {
  viewer: new Set(["report.read"]),
  editor: new Set(["report.read", "report.update"]),
  manager: new Set([
    "report.read", "report.update", "report.export",
    "report.delete",
  ]),
};

const MAX_EXPORT_MFA_AGE_MS = 5 * 60 * 1000;
const deny = (reason: string): Decision => ({
  effect: "DENY", reason,
});
```

This is **TypeScript pseudocode**: types do not verify data sources on their own. `Subject` must be built from the authenticated principal and authoritative membership; `VerifiedAclGrant` must come from the ACL store, never the HTTP body. The backend must never invoke the PDP with `subject.role = request.body.role`.

### 10.2. Decision on the exact record/action

```ts
function authorizeReport(input: {
  subject: Subject | null;
  report: Report | null;
  action: string;
  grants: readonly VerifiedAclGrant[];
  context: AccessContext;
}): Decision {
  const { subject, report, action, grants, context } = input;

  if (!subject || !subject.active || !report) {
    return deny("SUBJECT_OR_RESOURCE_INVALID");
  }
  if (!Number.isSafeInteger(context.nowMs) || context.nowMs <= 0) {
    return deny("TRUSTED_CONTEXT_INVALID");
  }
  if (subject.tenantId !== report.tenantId) {
    return deny("TENANT_MISMATCH");
  }
  if (!subject.projectIds.includes(report.projectId)) {
    return deny("PROJECT_SCOPE_DENIED");
  }

  const subjectLevel = CLASSIFICATION_LEVEL[subject.clearance];
  const resourceLevel = CLASSIFICATION_LEVEL[report.classification];
  if (subjectLevel === undefined || resourceLevel === undefined ||
      subjectLevel < resourceLevel) {
    return deny("CLASSIFICATION_DENIED");
  }

  // Reject actions outside the registry; unknown -> deny.
  if (![
    "report.read", "report.update", "report.share",
    "report.export", "report.delete",
  ].includes(action)) {
    return deny("UNKNOWN_ACTION");
  }
  const resolved = action as ReportAction;
  const isOwner = report.ownerId === subject.userId;
  const roleAllows = ROLE_ACTIONS[subject.role]?.has(resolved) === true;
  const aclAllows = grants.some((grant) =>
    grant.active &&
    grant.tenantId === report.tenantId &&
    grant.resourceId === report.id &&
    grant.granteeUserId === subject.userId &&
    grant.action === resolved
  );

  // Owner relation does not automatically grant all actions, only defined cases.
  const ownerAllows =
    isOwner && (resolved === "report.update" ||
                resolved === "report.share");
  if (!roleAllows && !aclAllows && !ownerAllows) {
    return deny("OBJECT_ACTION_NOT_GRANTED");
  }

  if (resolved === "report.read") {
    return { effect: "PERMIT", reason: "REPORT_POLICY_MATCHED" };
  }
  if (resolved === "report.update") {
    if (report.status !== "draft" || report.legalHold) {
      return deny("REPORT_NOT_EDITABLE");
    }
    return { effect: "PERMIT", reason: "REPORT_POLICY_MATCHED" };
  }
  if (resolved === "report.share") {
    // Sample policy allows only owner to share published/internal reports.
    if (!isOwner || report.status !== "published" ||
        report.classification !== "internal") {
      return deny("SHARE_RESTRICTED");
    }
    // PEP must still validate recipient and shareable permissions.
    return { effect: "PERMIT", reason: "REPORT_POLICY_MATCHED" };
  }
  if (resolved === "report.export") {
    if (report.status !== "published" ||
        !context.exportPurposeApproved) {
      return deny("EXPORT_NOT_ALLOWED");
    }
    const mfaAt = context.mfaVerifiedAtMs;
    if (mfaAt === null || !Number.isSafeInteger(mfaAt) ||
        mfaAt > context.nowMs ||
        context.nowMs - mfaAt > MAX_EXPORT_MFA_AGE_MS) {
      return deny("EXPORT_MFA_NOT_FRESH");
    }
    return { effect: "PERMIT", reason: "REPORT_POLICY_MATCHED" };
  }
  if (resolved === "report.delete") {
    if (report.status !== "draft" || report.legalHold) {
      return deny("REPORT_CANNOT_BE_DELETED");
    }
    return { effect: "PERMIT", reason: "REPORT_POLICY_MATCHED" };
  }

  return deny("UNHANDLED_ACTION");
}
```

**Key points:**

1. No active subject or real report: Deny.
2. Tenant and project are checked against the **authoritative resource**.
3. Role, owner, and ACL are **bounded action grant sources**; grants must match actor/resource/action/tenant.
4. Owners never bypass classification, legal hold, or MFA.
5. Share/Export/Delete have different conditions from Update/Read.
6. Unknown actions or missing context never fall through to Allow.
7. Permission on a report **does not imply permission on attachments or other records**.

In a real product, you must also handle policy/ACL versions and validity, group object grants, sensitive fields, SoD, denied relations, tenant status, grant expiry, consent, export limits, audit/watermark obligations, and other rules. **Do not use this example as a complete production PDP**.

## 11. TypeScript PEP: GET API checking each object

Suppose `GET /tenants/:tenantId/reports/:reportId`. Proper order: principal → tenant membership → tenant-scoped report → ACL → PDP → safe response.

```ts
async function getReportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  try {
    // URL only selects tenant; membership store verifies tenant.
    const subject = await memberships.loadVerifiedSubject({
      principalId: principal.id,
      tenantId: request.params.tenantId,
    });
    if (!subject) return forbidden();

    const report = await db.reports.findOneScoped({
      tenantId: subject.tenantId,
      reportId: request.params.reportId,
    });
    if (!report) return notFound();

    const grants = await db.reportAcl.loadVerifiedForActor({
      tenantId: report.tenantId,
      reportId: report.id,
      actorId: principal.id,
    });

    const decision = authorizeReport({
      subject,
      report,
      grants,
      action: "report.read", // Fixed action set by handler.
      context: {
        nowMs: Date.now(),
        mfaVerifiedAtMs: null,
        exportPurposeApproved: false,
      },
    });
    if (decision.effect !== "PERMIT") return forbidden();

    // DTO and field policy run after Permit; never return raw ORM entity.
    const dto = await buildFieldAuthorizedReportDto({
      principalId: principal.id,
      action: "report.read",
      report,
      decision,
    });

    await auditRequiredReportRead({
      tenantId: report.tenantId,
      reportId: report.id,
      principalId: principal.id,
      action: "report.read",
      outcome: "READ_AUTHORIZED",
    });

    return ok(dto);
  } catch (error) {
    await recordFailureWithoutSensitivePayload(error);
    return serviceUnavailable(); // Never emit report on error.
  }
}
```

**Why isn't `if (subject.role)` enough?** Roles express general capabilities, whereas `report.projectId`, `report.tenantId`, ACLs, and classification determine whether **this report** is in scope.

**Why must the query also be scoped?** Fetching another tenant's row before the PDP can cause side effects in logging, caching, or auxiliary code. Restrict tenant right in the query, then evaluate additional permissions before releasing data.

### Field-level and cache controls

A report may contain `internalNotes` or `salarySummary`. A user permitted `report.read` does not automatically get to read restricted fields. DTOs must apply field policies, and caches must isolate strictly by tenant, actor/entitlement, and field projection—or always re-check before serving.

Never use `return ok(report)` in any fallback branch, including exception/debug paths.

## 12. TypeScript PEP: Safe PATCH before commit

For example, `PATCH /tenants/:tenantId/reports/:reportId` only allows editing `title` and `summary` when the report is draft. Fields `tenantId`, `projectId`, `ownerId`, `classification`, `status`, and `version` are all **server-owned** in this endpoint.

### Validate body and reject mass assignment

```ts
type ReportPatch = {
  title?: string;
  summary?: string;
};

const PATCH_FIELDS = new Set(["title", "summary"]);

function parseReportPatch(raw: unknown): ReportPatch | null {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    return null;
  }
  const body = raw as Record<string, unknown>;
  const keys = Object.keys(body);
  if (keys.length === 0 ||
      keys.some((key) => !PATCH_FIELDS.has(key))) {
    return null;
  }

  const patch: ReportPatch = {};
  if (Object.prototype.hasOwnProperty.call(body, "title")) {
    if (typeof body.title !== "string" ||
        body.title.trim().length === 0 ||
        body.title.length > 200) return null;
    patch.title = body.title;
  }
  if (Object.prototype.hasOwnProperty.call(body, "summary")) {
    if (typeof body.summary !== "string" ||
        body.summary.length > 3000) return null;
    patch.summary = body.summary;
  }
  return patch;
}
```

A payload like the following must be rejected:

```json
{
  "title": "New draft",
  "ownerId": "attacker",
  "tenantId": "tenant-B",
  "status": "published"
}
```

**Input validation and field allowlists do not replace authorization.** You still need the PDP to verify the actor holds `report.update` on that exact report.

### Version-constrained commit

```ts
async function patchReportEndpoint(request: Request) {
  const principal = await authenticate(request);
  if (!principal) return unauthorized();

  const patch = parseReportPatch(request.body);
  if (!patch) return badRequest();

  try {
    return await db.transaction(async (tx) => {
      // Every mutation must use the same locking/versioning strategy.
      const subject = await tx.memberships.loadVerifiedSubjectForUpdate({
        principalId: principal.id,
        tenantId: request.params.tenantId,
      });
      if (!subject) return forbidden();

      const report = await tx.reports.findOneScopedForUpdate({
        tenantId: subject.tenantId,
        reportId: request.params.reportId,
      });
      if (!report) return notFound();

      const grants = await tx.reportAcl.loadVerifiedForActorForUpdate({
        tenantId: report.tenantId,
        reportId: report.id,
        actorId: principal.id,
      });

      const decision = authorizeReport({
        subject,
        report,
        grants,
        action: "report.update",
        context: {
          nowMs: Date.now(),
          mfaVerifiedAtMs: null,
          exportPurposeApproved: false,
        },
      });
      if (decision.effect !== "PERMIT") return forbidden();

      const affected = await tx.reports.updateConditionally({
        tenantId: subject.tenantId,
        id: report.id,
        expectedProjectId: report.projectId,
        expectedVersion: report.version,
        expectedStatus: "draft",
        expectedLegalHold: false,
        patch, // Only title, summary.
      });
      if (affected !== 1) throw new Error("STALE_REPORT");

      await tx.audit.insert({
        actorId: principal.id,
        tenantId: report.tenantId,
        resourceType: "report",
        resourceId: report.id,
        action: "report.update",
        changedFields: Object.keys(patch),
        outcome: "COMMITTED",
      });
      await tx.outbox.insert({
        kind: "report.updated",
        tenantId: report.tenantId,
        reportId: report.id,
      });

      return ok({
        id: report.id,
        version: report.version + 1,
      });
    });
  } catch (error) {
    await recordFailureWithoutSensitivePayload(error);
    return serviceUnavailable();
  }
}
```

This is **pseudocode**; helpers `findOneScopedForUpdate`, `loadVerifiedSubjectForUpdate`, `loadVerifiedForActorForUpdate`, and `updateConditionally` must be implemented per DB/ORM. Report version alone **does not protect membership or ACLs from concurrent revocation**; you need transactions/locking, authorization epochs, or consistency mechanisms matching your policy. On conflict, an app can return `409` after rollback instead of `503` in the illustrative code.

### Denied branches must produce zero side effects

If the PDP Denies, execute no UPDATE, no success audit, and no `report.updated` event. You may log a separate **denied attempt** audit, yet never mark it succeeded. If mandatory audit/outbox fails to write, the transaction must roll back the update too.

Never mutate before calling the PDP under the assumption that `if (!allowed) return forbidden()` will undo the data change.

## 13. Create, share, and approve need different object checks

### Create

When a report does not yet exist, the protected object is the **parent project** and the constraints ensuring the child gets the right tenant/owner. For `POST /projects/P-10/reports`, authorize `report.create` on P-10 and never trust `tenantId` or `ownerId` in the body.

### Share

`POST /reports/R-17/share` changes permissions for a **recipient**. Beyond share permission on R-17, verify the recipient exists, belongs to the right tenant/project or cross-tenant sharing policy, the granted permission stays within limits, expiry, and audit obligations.

Never use `share=true` or `public=true` inside a generic PATCH to bypass sharing workflows.

### Approve / submit

`POST /requests/Q-17/approve` typically requires state, approver role, amount limits, maker-checker, review evidence on the exact revision, and transactions. Being owner of Q-17 **does not automatically allow approving Q-17**. That is still an object-level check, yet the action's policy differs from `read/update`.

### Owner transfer

`POST /reports/R-17/transfer-owner` must verify the old owner, recipient, project, tenant, approval, and version. Letting users simply PATCH `ownerId` allows the `report.update` object policy to be abused for privilege escalation.

**One object can have multiple permission-changing points; each action requires its own PEP and conditions.**

## 14. Bulk APIs: every element is a separate object

A request:

```http
POST /tenants/A/reports/bulk-delete
Content-Type: application/json

{ "reportIds": ["R-17", "R-18", "R-99"] }
```

Must never be permitted just because the user may delete `R-17` (the first element). Apply `report.delete` on **each authoritative resource**, checking tenant/project/state/ACL and explicitly defining batch semantics.

| Batch contract | Behavior |
| --- | --- |
| **All-or-nothing** | If any report lacks permission or is invalid, delete no reports |
| **Partial success** | Delete only Permitted reports; responses avoid leaking unauthorized reports |
| **Asynchronous** | Worker evaluates each report at execution time per contract, audits each decision |
| **Cross-tenant** | Do not mix multiple tenants in one request without a dedicated workflow |

### All-or-nothing pseudocode

```ts
async function bulkDeleteReports(input: {
  tx: Transaction;
  subject: Subject;
  reportIds: readonly string[];
  context: AccessContext;
}) {
  const ids = deduplicateAndValidateIds(input.reportIds);
  if (ids.length === 0 || ids.length > 100) return badRequest();

  // Stable lock ordering to reduce deadlocks.
  const reports = await input.tx.reports.findManyScopedForUpdate({
    tenantId: input.subject.tenantId,
    ids: [...ids].sort(),
  });
  if (reports.length !== ids.length) return notFound();

  for (const report of reports) {
    const grants = await input.tx.reportAcl.loadVerifiedForActorForUpdate({
      tenantId: report.tenantId,
      reportId: report.id,
      actorId: input.subject.userId,
    });
    const decision = authorizeReport({
      subject: input.subject,
      report,
      grants,
      action: "report.delete",
      context: input.context,
    });
    if (decision.effect !== "PERMIT") return forbidden();
  }

  // Deletion must bind tenant, object, version, and checked invariants;
  // never run deleteMany by ID alone.
  const deleted = await input.tx.reports.deleteManyConditionally({
    tenantId: input.subject.tenantId,
    expected: reports.map((r) => ({
      id: r.id,
      projectId: r.projectId,
      version: r.version,
    })),
  });
  if (deleted !== ids.length) throw new Error("BULK_CONFLICT");

  await input.tx.audit.insertBulkDeleteSuccess({
    actorId: input.subject.userId,
    tenantId: input.subject.tenantId,
    reportIds: ids,
  });
  return ok({ deleted: ids.length });
}
```

**This illustrative function must run inside a real transaction**; if audit or deletion fails, the entire transaction must roll back. Never emit success events outside the transaction before commit. Limit item counts, enforce quotas, and support idempotency.

**Information issue:** a response `"R-99 exists but does not belong to your permissions"` leaks ID existence. Use uniform errors or contract-bounded result codes that disclose no unauthorized data.

## 15. GraphQL, RPC, WebSockets, and non-obvious API paths

### GraphQL

A single request can invoke:

```graphql
query {
  first: report(id: "R-17") { id title }
  second: report(id: "R-99") { id title }
}
```

Even though the gateway sees only `POST /graphql`, the resolver must invoke `report.read` on **R-17 and R-99 separately**. Never authorize a GraphQL request once on R-17 and then return R-99 as well. Protect **field resolvers**, DataLoaders, nested objects, fragments, aliases, and batching.

```ts
const resolvers = {
  Query: {
    report: async (_: unknown, args: { id: string }, ctx: Ctx) => {
      const report = await ctx.reports.findScoped(
        ctx.verifiedTenantId, args.id,
      );
      if (!report) return null;
      const decision = await ctx.authz.can({
        subject: ctx.subject,
        action: "report.read",
        resource: report,
      });
      if (decision.effect !== "PERMIT") return null;
      return ctx.projectAuthorizedReportFields(report);
    },
  },
};
```

If the GraphQL schema exposes sensitive fields, field-level resolvers/policies are needed; never default to returning the raw database object once the parent query Permits.

### gRPC and service-to-service

gRPC methods `ReportService/GetReport` and `ReportService/DeleteReport` represent different actions. The backend must authenticate the service caller and (when acting for an end user) an authoritative delegated user context. A broad service account **must not automatically be allowed** to read or delete any tenant's report.

### WebSocket / streaming

Validating at handshake is insufficient if a user can send:

```json
{ "type": "subscribe", "reportId": "R-99" }
```

Each subscription or command requires an object-level check; long-lived streams need reauthorization policies if membership is revoked. When pushing data, field-level policies still apply. Event consumers/brokers must also enforce scope despite lacking HTTP requests.

### Background jobs

An export job enqueued while a user had permissions runs after their ACL was revoked. Workers must re-check grant/owner/tenant at execution time or use a **delegated job authorization** with explicit scope, validity, expiry, and revocation. A queue payload `{ reportId, userId, allowed:true }` is not a permission by itself.

## 16. Exports, files, and signed URLs

A report-reading API may be protected while exported files contain multiple fields or multiple reports:

```http
POST /tenants/A/reports/R-17/export
GET  /tenants/A/reports/R-17/download
GET  /files/F-9
```

Require:

1. Checking dedicated `report.export` or `attachment.download` actions, never `report.read` alone.
2. Verifying the actual file belongs to the right report and tenant.
3. Checking classification, field permissions, purpose, MFA, and limits if policy requires.
4. Protecting workers, temp files, object storage keys, and URL lifetimes.
5. Issuing signed URLs **only after** a Permit decision for the specific resource.
6. Having a TTL/revocation strategy for issued URLs; never promise permission revocation deletes already-downloaded copies.
7. Auditing actor, resource, action, and file creation/export state.

**Never let an unpolicied signed URL become a bypass** allowing a user unauthorized for R-99 to download `R-99.pdf` via a file ID.

## 17. Gateway–Service trust boundaries and internal APIs

An API Gateway may verify tokens and block coarse roles/actions at the edge, yet the backend must:

- Obtain verified principal/tenant/action from a trusted context, never spoofed client headers.
- Reject direct service calls lacking proper authentication.
- Load authoritative resources via tenant-scoped queries.
- Enforce object-level and field-level checks before returning data.
- Enforce transaction/TOCTOU checks before commit.
- Apply policies to valid internal callers (workers, admin tools, event processors), not just Internet traffic.

```mermaid
sequenceDiagram
    actor U as Client
    participant G as Gateway PEP
    participant S as Report service PEP
    participant DB as Resource + ACL database
    participant PDP as Object-level PDP
    U->>G: GET report R-99, Lan's token
    G->>G: AuthN + tenant A + coarse report.read
    G-->>S: Verified context, action read
    S->>DB: Load report by A and authoritative ID
    DB-->>S: R-99 belongs to P-20/A
    S->>PDP: Lan/report.read/R-99/scope
    PDP-->>S: DENY (outside project)
    S-->>U: 403/404, do not emit report
```

**Gateway PERMIT_TO_FORWARD ≠ object-level PERMIT.** Never rely on `X-Authorized: true`; even a valid context does not prove permission on the target object.

## 18. TOCTOU: permissions and objects can change between check and commit

Example:

```text
T1: Lan is editor in P-10. PDP returns PERMIT to update R-17.
T2: Admin revokes Lan's membership or moves R-17 to P-20.
T3: Handler uses the old Permit to UPDATE R-17 without re-checking.
```

**Time-of-check to time-of-use (TOCTOU)** is the gap between checking and executing. For sensitive write actions:

- Use database-appropriate transactions/locks or isolation levels.
- Verify membership/ACL/ownership/version under a consistent contract.
- Constrain update queries by tenant, resource, parent scope, state, and version.
- On conflict, roll back and if retrying, **re-evaluate permissions fresh**.
- Never store/cache Permits indefinitely.
- Enforce mandatory audit/outbox in the same transaction or consistent commit mechanism.
- For distributed policy services, define revocation cutoffs, epochs, or revocation fences.

Putting `WHERE version = :expectedVersion` alone guards against concurrent report edits; it **does not protect revoked ACLs/memberships** if independent permission tables are not checked consistently.

### Soft deletes and object reuse

A soft-deleted or archived object may still sit in the DB. Ordinary APIs must check `deletedAt/status` and lifecycle policies. If IDs are reused, old ACL caches can mistakenly apply to new objects. Use non-reusable IDs and full tenant/resource/version bindings where needed.

### List→detail race

A user sees R-17 in a list while authorized; then access is revoked before they click to open it. **Every GET detail must re-check.** Never treat "already appeared in the UI" as permanent proof of access.

## 19. RLS and database-level safeguards

Some DBMSs, such as PostgreSQL, support **Row-Level Security (RLS)** to restrict rows by tenant or other policies:

```sql
ALTER TABLE reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE reports FORCE ROW LEVEL SECURITY;

CREATE POLICY tenant_reports_scope ON reports
  USING (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  )
  WITH CHECK (
    tenant_id = NULLIF(
      current_setting('app.tenant_id', true), ''
    )::uuid
  );
```

This is a **PostgreSQL illustration**. `app.tenant_id` must be set from a **verified** context within the exact connection/transaction; never let clients set it arbitrarily or allow connection pools to reuse stale session tenant contexts. App DB roles must not hold `BYPASSRLS` or unintended superuser privileges. Table owners normally bypass RLS unless `FORCE RLS` is applied properly.

Tenant RLS **does not automatically restrict** `report.update` to editors or stop approvers from self-approving. It is a *defense-in-depth* layer beneath the API PEP.

### Composite keys and foreign keys

Keys `(tenant_id, id)` and foreign keys `(tenant_id, project_id)` keep tenant data from mixing. However, no constraint knows whether the current actor may read or export R-17. Every defense layer has its own job.

## 20. Auditing: who acted on which object?

Object-level audits need enough information to explain both **decision and effect**:

```json
{
  "eventType": "RESOURCE_AUTHORIZATION_DECIDED",
  "actorId": "user-lan",
  "tenantId": "tenant-A",
  "resourceType": "report",
  "resourceId": "R-99",
  "action": "report.read",
  "decision": "DENY",
  "reasonCode": "PROJECT_SCOPE_DENIED",
  "policyVersion": "reports-access-v7",
  "requestId": "req-2715"
}
```

Details to retain per policy:

- Real principal, plus service/delegated actor if any; clearly distinguish tenant selector from verified tenant.
- Canonical action, resource type/ID, project, and relevant grant/relation once verified.
- Decision and reason (DENY, INDETERMINATE, STEP_UP), policy version.
- Request/correlation ID, timestamp, permission freshness or authorization epoch when needed.
- Real business outcome: committed, rolled back, job created, or failed.
- Whether mandatory obligations such as masking, watermarking, approval, or audit executed.

**Do not record** raw access tokens, API keys, secret customer data, report contents, or sensitive full request bodies in logs. Do not expose overly detailed Deny reasons to callers if they could disclose objects.

### Separate authorization decisions from business outcomes

A request might:

1. Pass Gateway Permit to forward.
2. Receive Backend PDP Permit for the action.
3. Hit a DB transaction conflict and roll back.

That is **not** "report updated successfully". Audits must distinguish `AUTHZ_PERMIT` from `RESOURCE_UPDATE_COMMITTED`. If a mandatory audit commit fails, do not consider the write action complete.

## 21. Common vulnerabilities and how to avoid them

| Flaw | Impact | Prevention |
| --- | --- | --- |
| Checking only user login | Users read others' objects | Per-object/action PDP |
| Checking only viewer/editor role | Crosses project/tenant | Resource scope, membership, and ACL |
| Trusting `ownerId` in body | Owner spoofing | Load authoritative owner from DB |
| Treating URL `tenantId` as proof | Cross-tenant BOLA | Trusted tenant context + scoped queries |
| Assuming UUID IDs need no authz | Leaked IDs grant access | Never use unpredictability as permission |
| Gateway Permits so service returns data | BOLA when Gateway lacks resource facts | Dedicated service PEP |
| Unscoped ORM `findById(id)` | Loads tenant B resource by mistake | Composite/scoped queries |
| Tenant-less JOIN on child tables | Mixes tenant data | Join on tenant + parent IDs |
| Spoofed parent ID in URL | Nested BOLA/IDOR | Verify actual parent–child relationship |
| GET detail protected while list unfiltered | Leaks list/metadata | Authorized query set before pagination |
| Unscoped count/search/filter | Inference leaks | Scope every aggregate/query capability |
| PATCH uses raw body | Mass assignment/escalation | Allowlist + field authorization |
| Editor uses update to change owner/approve | Workflow bypass | Dedicated actions for transfer/approve |
| Delete uses only `WHERE id` | Out-of-tenant deletion | Conditional delete with scoped policy |
| Bulk checks only first element | Edits/deletes whole unauthorized batch | Check every resource |
| GraphQL parent query Permits all children | Nested object leak | Resolver and field checks |
| Signed URL issued without PDP | Download bypass | Action/file-level check before issuing URL |
| Permission/data cache ignores actor | Users receive high-privilege data | Scoped keys/invalidation/re-checking |
| Worker trusts queue `authorized=true` | Service account abuse | Verify job + use-time authz |
| ACL revoked between check and update | TOCTOU | Appropriate transactions/epochs/versions |
| Policy error defaults to allow | Fail-open | Deny by default / fail closed |
| Missing audit of actor/resource/action | Cannot trace breaches | Structured, protected audits |
| Testing only success responses | Misses BOLA | Negative/integration/concurrency tests |

## 22. Object-level API test matrix

Use at least **two tenants, multiple projects, multiple roles, different owners, and intentionally colliding IDs** to uncover bypasses.

Fixtures:

```text
Tenant A:
  Lan: active editor, internal clearance, project P-10
  Mai: active manager, restricted clearance, project P-10
  Binh: active viewer, internal clearance, project P-20
  An: active viewer, project P-10
  R-17: A/P-10, owner=Lan, draft, internal, version=5
  R-18: A/P-10, owner=Mai, published, internal
  R-19: A/P-20, owner=Binh, draft, internal
  R-20: A/P-10, owner=Mai, locked, restricted, legalHold=true
Tenant B:
  Ha: active manager, project P-10
  R-17: B/P-10, published, internal (same string ID R-17)
Nested:
  C-1: comment on R-17/A
  C-9: comment on R-19/A
ACL:
  An has read grant on R-18/A, no update/export grant
```

| Case | Request/scenario | Expected outcome |
| --- | --- | --- |
| 1 | Lan GETs R-17/A | PERMIT, right field projection |
| 2 | Lan PATCHes title of draft R-17/A | PERMIT if body valid |
| 3 | Lan GETs R-19/A in P-20 | DENY |
| 4 | Lan GETs R-17/B via tenant A URL | Loads only R-17/A, never exposes B |
| 5 | Lan calls tenant B/R-17 with membership A | DENY |
| 6 | Binh GETs R-19/A in P-20 | PERMIT per role and scope |
| 7 | Binh PATCHes R-19/A while only viewer | DENY |
| 8 | An GETs R-18/A with read ACL | May PERMIT if all conditions pass |
| 9 | An PATCHes R-18/A with read-only ACL | DENY |
| 10 | An POSTs export R-18/A with read ACL | DENY export action |
| 11 | Lan GETs restricted R-20/A with internal clearance | DENY |
| 12 | Mai GETs R-20/A with restricted clearance | May PERMIT if policy allows reading locked |
| 13 | Mai PATCHes R-20/A under legal hold/locked | DENY |
| 14 | Mai DELETEs R-20/A under legal hold | DENY |
| 15 | User sends `ownerId=Lan` in PATCH R-18 | Owner unchanged |
| 16 | User sends `tenantId=B` in PATCH R-17/A | Reject, never write tenant B |
| 17 | User sends `status=published` via PATCH | Never bypass state machine |
| 18 | User uses valid token lacking project P-10 | Cannot open object |
| 19 | Inactive principal or revoked membership | DENY |
| 20 | Tenant B manager accesses A | DENY |
| 21 | SQL JOINs comment C-9 of R-19 into URL R-17 | Never return C-9 |
| 22 | GET report without ID | Do not disclose resources |
| 23 | GET nonexistent ID | 404/appropriate contract |
| 24 | GET existing out-of-scope ID | Deny/404 without leaking content |
| 25 | List reports for Lan | Excludes R-19/P-20 |
| 26 | COUNT/list pagination for Lan | Counts only readable scope |
| 27 | Sort/search on restricted field | Never infer unauthorized values |
| 28 | Bulk delete contains R-17 and R-19 | Never delete out-of-scope R-19 |
| 29 | All-or-nothing bulk has 1 Denied item | Delete zero items |
| 30 | Partial-success bulk has Denied item | Modify only Permitted items, do not leak denied items |
| 31 | Create report in P-20/A with P-10 role | DENY |
| 32 | Create report in P-10/A with `ownerId=admin` | Cannot self-set admin owner |
| 33 | Export restricted report against policy | Generate no file/URL |
| 34 | Download file not belonging to URL report | Emit no data |
| 35 | GraphQL alias query R-17 and R-19 | Each object checked independently |
| 36 | GraphQL nested comment/file | Check child resource and parent |
| 37 | gRPC Delete method with Read permission | DENY |
| 38 | WebSocket subscribe to out-of-scope R-19 | Push no data |
| 39 | Worker exports after role revoked | Do not execute against policy |
| 40 | Manager's cached DTO served to viewer | Never expose restricted fields |
| 41 | RLS query missing tenant context | Returns no rows per policy |
| 42 | Wrong JWT audience or invalid session | Unauthenticated |
| 43 | Spoofed `X-Is-Owner=true` header | Never elevates privileges |
| 44 | Direct service call missing trusted context | Cannot bypass authz |
| 45 | Resource moves project between GET list and detail | Detail checks current scope |
| 46 | ACL revoked before PATCH commit | Never commit against consistency requirements |
| 47 | Report version changed between check and update | Conflict; never overwrite |
| 48 | Mandatory audit insert fails | Roll back mutation |
| 49 | PDP timeout/INDETERMINATE | Return no payload or cause side effects |
| 50 | Retry PATCH after conflict with old Permit | Re-evaluate permissions |
| 51 | Service error dumps ORM entity in response | Never leak unauthorized data |
| 52 | Tenants A and B share same ID in DB | Scoped query selects right tenant |
| 53 | Policy changes role after token issued | Behaves per committed revocation window |
| 54 | Owner transferred yet API still uses `createdBy` | Test catches stale owner right |
| 55 | User has read report permission yet not salary field | Never emit salary or allow filter leaks |
| 56 | User has share permission yet recipient is in tenant B | Enforce cross-tenant recipient policy |
| 57 | Approver self-approves self-created resource | SoD Denies despite approver role |
| 58 | Soft-deleted report accessed by old ID | Disallow read/write against lifecycle policy |
| 59 | GET report R-17/A via parent URL P-20/A | Never return resource if parent mismatches |
| 60 | Tenant B audit viewer reads R-17/A logs | DENY audit resource access |

### Integration test pseudocode

```ts
test("cannot read report in same tenant outside project", async () => {
  const response = await api.get("/tenants/A/reports/R-19")
    .asUser("lan-editor-p10");

  expect(response.status).not.toBe(200);
  expect(response.body).not.toContain("R-19-secret");
});

test("cannot use self-declared ownerId to edit report", async () => {
  const before = await reports.snapshot("A", "R-18");
  const response = await api.patch("/tenants/A/reports/R-18")
    .asUser("an-viewer-p10")
    .withBody({
      ownerId: "user-an",
      title: "Hijacked",
    });

  expect(response.status).not.toBe(200);
  expect(await reports.snapshot("A", "R-18")).toEqual(before);
});

test("R-17 in two tenants never cross-contaminates queries", async () => {
  const response = await api.get("/tenants/A/reports/R-17")
    .asUser("lan-editor-p10");

  expect(response.status).toBe(200);
  expect(response.body.tenantId).toBe("A");
  expect(response.body).not.toContain("tenant-B-secret");
});

test("batch containing unauthorized element deletes nothing", async () => {
  const before = await reports.snapshot("A", "R-19");
  const response = await api.post("/tenants/A/reports/bulk-delete")
    .asUser("mai-manager-p10")
    .withBody({ reportIds: ["R-18", "R-19"] });

  // Sample contract: all-or-nothing.
  expect(response.status).not.toBe(200);
  expect(await reports.snapshot("A", "R-19")).toEqual(before);
  expect(await reports.exists("A", "R-18")).toBe(true);
});

test("ACL revoked mid-update blocks unauthorized commit", async () => {
  const request = api.patch("/tenants/A/reports/R-17")
    .asUser("lan-editor-p10")
    .withBody({ title: "After revocation" });

  await testHooks.pauseBeforeConditionalCommit(request);
  await revokeProjectMembership("lan-editor-p10", "A", "P-10");
  const response = await testHooks.resume(request);

  expect(response.status).not.toBe(200);
  expect(await reports.titleOf("A", "R-17"))
    .not.toBe("After revocation");
});
```

This is **pseudocode**; helpers and fixtures must be built for the real system. Concurrency/revocation tests only mean something when executed against real databases, caches, and processing flows. Negative tests must check **responses, DB state, events/outbox, files, and logs**, not HTTP status codes alone.

## 23. Exercise: designing a multi-tenant invoice management API

An application has the hierarchy:

```text
Tenant -> Department -> Invoice -> InvoiceLine -> Attachment
```

Policies:

- `invoice.read`: active member assigned to the Department, or holding a specific object read grant per policy.
- `invoice.update`: editor may edit **draft invoices** in scope; cannot change owner/tenant/department.
- `invoice.approve`: approver within limit; cannot self-approve self-created invoices.
- `invoice.export`: separate action requiring export permission and approved purpose.
- `invoice.delete`: disallow deleting submitted/approved or legal-hold invoices.
- `invoiceLine.read`: must link to the exact parent invoice and tenant.
- `invoice.create`: check permission on parent Department; owner/tenant IDs assigned by server.
- List, search, count, bulk, GraphQL, and workers must follow the same object-scope principles.

Fixtures:

| Entity | Details |
| --- | --- |
| An | Editor tenant A, department D-1 |
| Binh | Approver tenant A, department D-1 |
| Chi | Viewer tenant A, department D-2 |
| Dung | Approver tenant B, department D-1 |
| I-10 | Invoice A/D-1, draft, owner An |
| I-20 | Invoice A/D-2, submitted, owner Chi |
| I-30 | Invoice B/D-1, draft |
| L-10 | Line belonging to I-10/A |
| L-30 | Line belonging to I-30/B |

### Task 1: determine decisions

| Request | Suggested outcome |
| --- | --- |
| An GETs I-10/A | **PERMIT** if read permission suffices |
| An PATCHes title of I-10/A | **PERMIT** if fields/state valid |
| An PATCHes `departmentId=D-2` | **DENY/reject**, cannot move via update |
| An GETs I-20/A | **DENY** without direct grant outside D-1 |
| An GETs I-30/B | **DENY** cross-tenant |
| An calls `/invoices/I-10/lines/L-30` | **DENY/404**, line does not belong to invoice |
| Binh approves I-20 without belonging to D-2 | **DENY** object scope |
| Binh approves invoice created by Binh | **DENY** SoD despite approver role |
| Chi exports I-20 with viewer role only | **DENY** |
| Dung uses tenant B role to approve tenant A invoice | **DENY** |
| Export job for I-10 runs after actor loses access | Re-check per contract, never auto-Permit |
| Batch updates I-10 and I-20 when actor holds only D-1 | Never modify I-20; handle explicit all-or-nothing/partial |

### Task 2: fix the intentionally flawed backend snippet

```ts
// INTENTIONALLY INSECURE:
app.patch("/invoices/:id", async (req, res) => {
  if (!req.user) return res.status(401).end();
  const invoice = await db.invoice.findById(req.params.id);
  if (req.user.role === "editor") {
    await db.invoice.update(req.params.id, req.body);
    return res.json(invoice);
  }
  return res.status(403).end();
});
```

Items to fix:

1. Verify tenant membership and **the invoice's actual tenant**.
2. Check department/object scope on the **specific invoice**, not only editor role.
3. Attach fixed action `invoice.update`, check draft/legal hold status.
4. Use a field allowlist and validate body; disallow client changes to `ownerId`, `tenantId`, or `approved`.
5. Transaction with version/state/tenant preconditions and guard against permission revocation between check and commit.
6. Mandatory audit and rollback on failure.
7. Never return raw invoice before/after update: response must be an authorized DTO.
8. Ensure all GraphQL/RPC/batch routes apply equivalent policies.
9. Handle DB/PDP errors fail-closed rather than returning data.
10. Test cross-tenant IDs, wrong parents, ACL revocation, concurrency, and mass assignment.

### Task 3: SQL practice

Write a query retrieving lines of an invoice for an actor assigned to the department in the right tenant, given verified inputs:

```text
:trustedTenantId, :verifiedActorId, :invoiceId
```

One approach:

```sql
SELECT l.id, l.invoice_id, l.amount_minor
FROM invoice_lines AS l
JOIN invoices AS i
  ON i.tenant_id = l.tenant_id
 AND i.id = l.invoice_id
JOIN department_memberships AS m
  ON m.tenant_id = i.tenant_id
 AND m.department_id = i.department_id
 AND m.user_id = :verifiedActorId
 AND m.active = TRUE
WHERE i.tenant_id = :trustedTenantId
  AND i.id = :invoiceId
  AND i.deleted_at IS NULL;
```

This is only the **tenant + parent + assignment query layer**. If policy requires read role, classification, object ACL, or field restrictions, add/evaluate those appropriately before returning rows. The query alone does not enforce all those conditions.

## 24. Checklist for reviewing an Object-level API

- [ ] Principal is authenticated via a valid, unexpired token/session with the right audience.
- [ ] Canonical action is bound by the server to handler/route; never trust `action` from the client.
- [ ] Tenant selector is verified via active membership.
- [ ] Authoritative resource is loaded via a **tenant-scoped query**.
- [ ] For nested URLs, all parent–child relationships are verified against authoritative data.
- [ ] PDP evaluates action on the **exact object ID/tenant/project/owner/ACL**.
- [ ] Roles, owners, groups, and direct grants never bypass classification/ABAC/SoD.
- [ ] Only valid Permits may read/return/write; policy errors fail closed.
- [ ] List/count/search/cursor/filter/sort apply the proper authorized scope.
- [ ] Create verifies target parent and derives server-owned fields from context.
- [ ] PATCH/DELETE use allowlists, state machines, conditional updates, and transactions.
- [ ] Bulk checks **every item**, never just the first item.
- [ ] GraphQL/gRPC/WebSocket/worker/export/download all have appropriate PEPs.
- [ ] Files/attachments actually belong to the requested parent and tenant.
- [ ] Caches never reuse Permits/DTOs of another actor or tenant.
- [ ] Revoked rights, project moves, and version changes are handled per consistency contract.
- [ ] Audits distinguish decisions, Denies, Indeterminates, and business commits/rollbacks.
- [ ] Tests cover positive/negative, cross-tenant, cross-project, stale ACL, colliding IDs across tenants, and concurrency.

## Key takeaways

**Object-level API checks** mean the server verifies **who performs which action on which exact object, in which tenant and context**. A valid token, viewer/editor role, unguessable ID, gateway-cleared route, or single-row query **does not grant permission on its own**. Every API reading, editing, deleting, creating under a parent, listing, searching, exporting, batching, nested resource, GraphQL, RPC, and worker needs a PEP where the **authoritative resource** is known; write operations must preserve consistency until commit. Use scoped queries, RBAC/ABAC/ReBAC/ACLs, field policies, transactions/versioning, audits, and multi-tenant BOLA/IDOR testing. Whenever permission cannot be proved or policy fails, **deny by default / fail closed** and let zero unauthorized data or side effects escape the system.
