# API-Based Permissions: Mapping Endpoints to Clear Business Permissions

An API can authenticate callers flawlessly and still get authorization wrong if it only asks "is this user logged in?" or "does this user have the `editor` role?". Endpoints for reading, editing, approving, exporting data, and deleting affect different privileges. Even when two APIs use the same HTTP method, they may require completely different business permissions.

**API-based permissions** define the **protected action** at each entry point of a system, map that action to a named permission, and verify that permission alongside **subject, resource, and context** before execution. This model helps development teams know what permissions a new route needs, administrators know which role receives which permissions, and testers know precisely what must be allowed or denied.

This lesson belongs to the **Permission model** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. We design API-level permissions on top of RBAC, ABAC, object-level permissions, and multi-tenancy, enforce checks on the server, manage policies, record audits, and test access vulnerabilities such as IDOR/BOLA and broken function level authorization.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **endpoint**, **HTTP method**, **business action**, **permission**, **role**, and **OAuth scope**.
2. Build a permission catalog alongside a route -> action -> resource mapping table, avoiding vague or overly broad permission names.
3. Identify appropriate permissions for APIs that read a single object, list, create, update, approve, delete, export data, and perform bulk operations.
4. Combine permission checks with **tenant, ownership/ACL, attributes, and resource state** to render decisions on the exact object.
5. Design a server-side PEP and route policy table with a default-deny branch when declarations or data are missing.
6. Test all routes and secondary execution paths, while tracking permission changes via versioning, auditing, and regression testing.

## 2. Naming Permissions After Business Actions

Permissions typically take the form `<resource>:<action>`, such as `report:read` and `report:approve`. This syntax is just a convention; what matters is that the **semantics and scope of each permission are defined consistently**.

| Concept | Example | Role in the system |
|---|---|---|
| HTTP endpoint | `PATCH /api/reports/:id` | HTTP protocol entry point |
| Business action | "Edit report content" | True meaning of the operation |
| Permission | `report:update` | Capability to perform an action on a defined resource type |
| Role | `editor` | Set of permissions assigned to a subject within a scope |
| OAuth scope | `reports.write` | Limit on delegated token/client capabilities |
| Resource | Report `R42` | Specific object to which the decision applies |
| Context | Active tenant, MFA, session state | Conditions at request time |

A role can grant multiple permissions; a permission can belong to multiple roles. However, **having a permission does not mean being allowed to perform the action on every object**. For example, `report:update` must still check whether the document belongs to the user's tenant and ownership, and whether it is still editable.

**An HTTP method is not a permission.** Using the same `POST` method, endpoints can do very different things:

```http
POST /api/reports                     # report:create
POST /api/reports/R42/approve         # report:approve
POST /api/reports/R42/share           # report:share
POST /api/reports/export              # report:export
POST /api/reports/bulk-delete         # report:delete on multiple objects
```

If there is only a single `reports:write` permission applied to every `POST` request, a user allowed to create reports could accidentally approve or export data. Choose granularity based on risk and business logic, without mechanically inventing a new permission for every URL that has no substantive difference.

## 3. Mapping Endpoint -> Permission -> Resource

Suppose a multi-tenant report management system exists. The first design step is to tabulate **every endpoint touching protected data** and determine the action on the server:

| Endpoint | Required permission | Resource/decision target | Typical additional conditions |
|---|---|---|---|
| `GET /reports` | `report:list` | Set of visible reports | Filter each object by tenant, ACL/visibility, classification |
| `GET /reports/:id` | `report:read` | Report with real ID in database | Tenant, owner/ACL, clearance |
| `POST /reports` | `report:create` | Report collection in verified tenant | Membership; server assigns tenant and owner |
| `PATCH /reports/:id` | `report:update` | Existing report | Owner/assignment, `draft` status, field allowlist |
| `POST /reports/:id/approve` | `report:approve` | Report pending approval | Approver role, `submitted` status, maker-checker |
| `POST /reports/:id/share` | `report:share` | Report and recipient user/group | Has share permission and allowed to expand scope to recipient |
| `POST /reports/export` | `report:export` | Set of exported records and fields | MFA, object/field limits, size limit |
| `DELETE /reports/:id` | `report:delete` | Existing report | Separate delete permission, status, audit |
| `POST /reports/bulk-delete` | `report:delete` | **Each** report in batch | Every object must be allowed; explicit batch policy |
| `GET /reports/:id/audit` | `audit:read` | Audit log of report | Audit view permission, tenant scope, and sensitive data checks |

Do not automatically map `GET /reports` to `report:read` without consideration. **List** can expose names, counts, or metadata of many reports. Some systems merge list/read permissions yet still filter the result set record by record; others separate `report:list` to manage risk better. Choose intentionally and document it in the catalog.

### New Entry Points Must Have a Permission

When the development team adds `POST /reports/:id/publish`, they must explicitly determine whether this is `report:publish` or an existing business action with equivalent semantics. If no policy exists yet, **deny by default**—do not allow it just because the user "can update." A new route missing permission metadata must be blocked at runtime or prevented from entering service by configuration checks.

## 4. Designing the Permission Catalog and Role Matrix

A **permission catalog** is the canonical directory of permissions understood by the system. Each permission should include:

- **Unique, stable name:** e.g., `report:approve`; avoid multiple names for the same action without reason.
- **Business description:** what actions the permission allows, and what it excludes.
- **Resource type and scope:** report, collection, audit, tenant; system-wide or single-tenant scope.
- **Mandatory conditions:** ownership/ACL, state, clearance, MFA, or separation of duties.
- **Impact/sensitivity:** viewing, bulk exporting, modifying share rights, and deleting carry different impact levels.
- **Policy owner and version:** who can approve changes and which tests must accompany them.

Example RBAC table illustrating **only the permission part**, before deciding access on a specific resource:

| Role in tenant | `report:list/read` | `report:create` | `report:update` | `report:approve` | `report:export` | `report:delete` |
|---|---|---|---|---|---|---|
| `viewer` | Yes | No | No | No | No | No |
| `editor` | Yes | Yes | Conditional | No | No | No |
| `approver` | Yes | No | No | Conditional | No | No |
| `auditor` | Conditional | No | No | No | Conditional | No |
| `tenant_owner` | Per separate policy | Per policy | Per policy | Per policy | Per policy | Per policy |

Do not assume `tenant_owner` is all-powerful; even high-level roles need exact specifications. A "Conditional" entry in the table means **the role provides a basis for evaluating access**, while the final decision must inspect the resource and context.

### Combining Role, Permission, Scope, and Conditions

A decision for `report:update` can be expressed as:

```text
Permit only when:
  subject is authenticated and account/session is valid
  AND subject has membership in active tenant
  AND token/client is delegated an appropriate write scope
  AND role/ACL grants report:update permission in active tenant
  AND resource.kind == report and resource.tenantId == active tenant
  AND subject owns or is assigned to edit the exact resource
  AND resource.status permits editing
  AND no overriding Deny policy or mandatory evaluation error exists
Otherwise: do not execute.
```

**Scope** and **business permission** do not necessarily have a 1:1 mapping. OAuth scopes limit **at what level a client/token can call**, whereas permissions belong to the subject's policy on a resource. A client with scope `reports.write` may call a write API, yet the user must still be checked for `report:update`; conversely, a user with the editor role using a read-only token must not be allowed to write.

In service-to-service mechanisms, define which actions a service performs under its **service identity**, and which actions must preserve the **delegating user's permissions**. Do not use an overly privileged service token to silently elevate user permissions.

## 5. API-Based Permissions Do Not Replace Object-Level Authorization

An endpoint protected by the appropriate permission is only the **first gate**. Inside, the PDP must still inspect the **actual resource**:

| Situation | Permission check result | Final decision |
|---|---|---|
| Alice is editor in tenant A, edits report owned by Alice, `draft` | `report:update` valid | `Permit` if all conditions are met |
| Alice is editor in tenant A, edits tenant B report | `report:update` valid in A | `Deny` due to tenant B |
| Alice is editor in tenant A, edits Bob's report without assignment | `report:update` valid | `Deny` due to wrong object |
| Alice is editor and owner, but report is `locked` | `report:update` valid | `Deny` due to state |
| Bob only has viewer role, sends approve request | Missing `report:approve` | `Deny` before business logic runs |
| Alice can approve, but created this report herself | `report:approve` valid | `Deny` per maker-checker rule |
| System fails to load `resource.tenantId` | RBAC permission may be valid | Cannot verify permission; fail closed |

This is the distinction between **Broken Function Level Authorization (BFLA)** — calling an ungranted function/API — and **Broken Object Level Authorization (BOLA/IDOR)** — operating on an unauthorized object even when the endpoint itself is allowed. A secure API must enforce both.

### Data Fields Also Have Permissions

`report:read` may only allow viewing `title` and `status`; fields like `salary` or `customerIdentity` may require separate clearance. With `PATCH`, clients must not be able to alter `tenantId`, `ownerId`, `approvedBy`, or `classification` if the action does not permit it. Never mass-assign the entire request body into the database.

An approval operation may require `report:approve`; it should not be executed by sending `PATCH {"status":"approved"}` if `report:update` is meant only for editing title/content. Use an editable field allowlist and separate business APIs for high-risk state transitions.

## 6. Protecting APIs with PEP–PDP–PIP–PAP

Separating responsibilities ensures consistency across routes:

- **PEP – Policy Enforcement Point:** enforcement point in middleware/handler/service, blocking any operation unless a valid `Permit` decision is received.
- **PDP – Policy Decision Point:** receives subject, action, resource, and context; combines policies to render an access decision.
- **PIP – Policy Information Point:** queries roles/permissions, tenant memberships, owner, status, classification, and attributes from authoritative sources.
- **PAP – Policy Administration Point:** manages the permission catalog, role–permission relationships, and policies, along with change/version workflows.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant I as PIP / trusted data
    participant D as PDP
    participant S as Storage

    C->>E: POST /reports/R42/approve
    E->>E: Authenticate and map report:approve
    E->>I: Fetch report metadata and trusted role/tenant
    I->>S: Query report, membership, status
    S-->>I: Current data
    I-->>E: Subject + resource attributes
    E->>D: decide(subject, report:approve, R42, context)
    D-->>E: Permit / Deny / Indeterminate
    alt Permit
      E->>S: Approve conditioned on tenant, status, version
      E-->>C: Execution result
    else Deny or Indeterminate
      E-->>C: Denied; no write
    end
```

Some architectures let the PDP call the PIP **itself**, receiving only IDs from the PEP rather than having the PEP load attributes and pass them to the PDP as drawn. Both must validate source data, freshness, schemas, and tenant boundaries; clients must never self-assert authorization conditions.

### Checkpoints for Authorization

1. **Route admission:** caller is authenticated, action is recognized by the registry, scope/token permits calling this function group.
2. **Resource resolution:** load resource with exact ID, type, tenant, owner, and state from the server; for create/list, resolve the collection/parent/record set.
3. **Policy decision:** evaluate RBAC/ACL permissions and ABAC conditions; deny by default without `Permit`; block on `Deny` or mandatory errors.
4. **Enforcement:** execute only on the exact verified object, preserving critical conditions at write time; audit both decision and execution outcome.

## 7. TypeScript Example: Server-Side Permission Catalog and Decision

The snippet below illustrates a shared permission catalog across endpoints. It assumes subject and resource are loaded from trusted server sources and **runtime-validated**; network/token payloads must not be cast and trusted directly.

```ts
type Permission =
  | "report:list"
  | "report:read"
  | "report:create"
  | "report:update"
  | "report:approve"
  | "report:export"
  | "report:delete";

type Role = "viewer" | "editor" | "approver" | "auditor";

// Each role has a set of business permissions within a tenant.
const rolePermissions: Record<Role, readonly Permission[]> = {
  viewer: ["report:list", "report:read"],
  editor: ["report:list", "report:read", "report:create", "report:update"],
  approver: ["report:list", "report:read", "report:approve"],
  auditor: ["report:list", "report:read", "report:export"],
};

type Subject = {
  id: string;
  active: boolean;
  activeTenantId: string;            // from verified session
  memberTenantIds: string[];         // from entitlement/membership service
  rolesByTenant: Record<string, Role[]>;
  tokenPermissions: Permission[];    // verified token/client permissions
  clearance: "standard" | "restricted";
};

type Report = {
  id: string;
  tenantId: string;                  // from DB/resource service
  ownerId: string;
  createdById: string;               // creator, may differ from current owner
  visibleToTenant: boolean;
  classification: "public" | "restricted";
  status: "draft" | "submitted" | "approved" | "locked";
  version: number;
};

type ResourceTarget =
  | { kind: "collection"; tenantId: string }
  | { kind: "report"; report: Report };

type Context = {
  sessionValid: boolean;
  mfaVerifiedAtMs?: number;          // from trusted session/identity service
  nowMs: number;                     // from server-side clock
};

type Decision = {
  effect: "Permit" | "Deny";
  reasonCode: string;
};

function decide(
  subject: Subject,
  permission: Permission,
  target: ResourceTarget,
  context: Context,
): Decision {
  const deny = (reasonCode: string): Decision => ({ effect: "Deny", reasonCode });
  const permit = (): Decision => ({ effect: "Permit", reasonCode: "granted" });

  if (!context.sessionValid || !subject.active) return deny("invalid_identity");
  const tenant = subject.activeTenantId;
  if (!subject.memberTenantIds.includes(tenant)) return deny("not_tenant_member");
  if (target.kind === "collection" && target.tenantId !== tenant)
    return deny("tenant_boundary");
  if (target.kind === "report" && target.report.tenantId !== tenant)
    return deny("tenant_boundary");

  // Token/client must not exceed granted capability bounds.
  if (!subject.tokenPermissions.includes(permission))
    return deny("missing_token_permission");

  const roles = subject.rolesByTenant[tenant];
  if (!Array.isArray(roles)) return deny("missing_role_attributes");
  const effective = new Set<Permission>(
    roles.flatMap(role => rolePermissions[role] ?? []),
  );
  if (!effective.has(permission)) return deny("missing_role_permission");

  // Collection permissions must be evaluated at collection scope.
  if (target.kind === "collection") {
    return permission === "report:list" || permission === "report:create"
      ? permit()
      : deny("resource_required");
  }

  const report = target.report;
  if (permission === "report:list" || permission === "report:create")
    return deny("collection_required");

  // ABAC constraints apply prior to permit decisions.
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("insufficient_clearance");

  const visible = report.ownerId === subject.id || report.visibleToTenant;
  if (permission === "report:read") {
    return visible ? permit() : deny("not_visible");
  }

  if (permission === "report:update") {
    const canUpdate = roles.includes("editor") &&
      report.ownerId === subject.id &&
      report.status === "draft";
    return canUpdate ? permit() : deny("not_editable_by_subject");
  }

  if (permission === "report:approve") {
    const canApprove = roles.includes("approver") &&
      report.createdById !== subject.id &&
      report.status === "submitted";
    return canApprove ? permit() : deny("approval_conditions_not_met");
  }

  if (permission === "report:export") {
    const mfaAt = context.mfaVerifiedAtMs;
    const recentMfa = mfaAt !== undefined && mfaAt <= context.nowMs &&
      context.nowMs - mfaAt <= 5 * 60_000;
    return visible && roles.includes("auditor") && recentMfa
      ? permit()
      : deny("export_conditions_not_met");
  }

  // report:delete conditions not yet defined: do not implicitly allow.
  return deny("no_explicit_delete_policy");
}
```

**Assumptions of the example:**

- `tokenPermissions` is the verified list of token capabilities already mapped to business permissions. In real OAuth, scopes may be named differently and require an explicit mapping table; never assume they are identical.
- `report:list` on the collection only permits calling the list API; **individual records must still be filtered by the read policy**. `report:export` on a single record is shown to verify permissions and MFA, whereas multi-record export must enforce policy on every element/dataset.
- For `report:delete`, even though no role grants it in the table, the final branch still returns `Deny`. If a role is later granted delete permission, explicit rules must be implemented to truly authorize it; a single RBAC permission must not be treated as sufficient.
- The code intentionally avoids `admin:*` or "if unmatched, allow." When new policies/resources are added, unconfigured paths are rejected by **default deny**.
- If attributes are missing/malformed, the PIP times out, or the PDP errors, the integration layer must return an outcome that blocks execution (e.g., `Indeterminate` followed by PEP failing closed). Never default to `active=true` or `classification=public` when sources cannot be read.

## 8. Route Registry: Preventing Missed Permission Checks

A useful pattern is binding every route to its action and resource-resolution method **at route registration time**. Routes lacking metadata or not yet supported by the policy catalog must be blocked.

```ts
// Route descriptor table; concrete handler/framework details are outside the example.
type RoutePolicy = {
  method: "GET" | "POST" | "PATCH" | "DELETE";
  path: string;
  permission: Permission;
  target: "collection" | "report";
};

const routePolicies: readonly RoutePolicy[] = [
  { method: "GET", path: "/reports", permission: "report:list", target: "collection" },
  { method: "GET", path: "/reports/:id", permission: "report:read", target: "report" },
  { method: "POST", path: "/reports", permission: "report:create", target: "collection" },
  { method: "PATCH", path: "/reports/:id", permission: "report:update", target: "report" },
  { method: "POST", path: "/reports/:id/approve", permission: "report:approve", target: "report" },
  { method: "POST", path: "/reports/export", permission: "report:export", target: "collection" },
];

// Collection export policy must be separately defined and check each exported
// report/field, rather than using the collection Permit branch of decide().
// If the registry has no entry for a route, middleware must deny.
```

The table above is only a **mapping descriptor**, not standalone runnable middleware. During implementation, verify:

1. Actual routes map to the **correct** method and action, never confusing `approve` with `update`.
2. Routes use the **correct** target loader (collection vs. object), loading tenant, owner, and state from trusted sources.
3. Permission checks happen across **all** execution paths, including GraphQL resolvers, RPCs, background jobs, event handlers, and admin APIs.
4. No route is reachable without a valid permission declaration; tests can compare the route registry against the approved permission table.
5. Routes like export, bulk, and share have dedicated scope policies, since outputs may include multiple objects or grant access to others.

Notably, `report:export` in the registry targets `collection`, whereas `decide` in section 7 **intentionally does not permit export at collection level**. This highlights that the route table and policy function must align: a dedicated `authorizeExportCollection` branch must be built for filters/limits and per-report checks before taking that endpoint to production. Never "fix" it by allowing all collection actions when a role has `report:export`.

### Illustrative API Flow

```ts
// Pseudocode: the application layer provides its own authn, PIP, DB, and responses.
async function updateReportHandler(req: HttpRequest) {
  const subject = await loadVerifiedSubject(req); // subject + membership + scope
  const report = await findReportInTenant(req.params.id, subject.activeTenantId);
  if (!report) return notFoundResponse();

  const decision = decide(
    subject,
    "report:update",                  // from route, not from body
    { kind: "report", report },
    await loadVerifiedContext(req),
  );
  await auditAuthorization(subject.id, "report:update", report.id, decision);
  if (decision.effect !== "Permit") return forbiddenResponse();

  const patch = validateEditableFields(req.body); // e.g., title/description only
  // Enforce decision conditions at write time to prevent TOCTOU.
  const updated = await updateDraftReportIfCurrent({
    id: report.id,
    tenantId: report.tenantId,
    ownerId: subject.id,
    expectedVersion: report.version,
    patch,
  });
  return updated ? okResponse(updated) : conflictResponse();
}
```

Here, `ownerId`, `tenantId`, and `status` must come from the real record. A client sending `{"tenantId":"other","ownerId":"self","status":"approved"}` must not cause the API to change or bypass those fields. Transitioning status to approved requires `report:approve`, going through a separate handler and policy.

## 9. Permissions for Collections, List, Export, Batch, and Nested APIs

### 9.1. List and Search

`GET /reports` requires `report:list`, yet the returned list must still enforce tenant/object boundaries. For example, a policy allowing users to view reports they own or reports shared within the tenant:

```sql
SELECT id, title, status
FROM reports
WHERE tenant_id = :verifiedTenantId
  AND (owner_id = :verifiedSubjectId OR visible_to_tenant = TRUE)
ORDER BY created_at DESC
LIMIT :limit OFFSET :offset;
```

This is only a **basic filter**. If policy also requires classification clearance, group ACLs, or field-level restrictions, those conditions must be built into the query/filtering mechanism before returning the response. Page counts, search, statistics, and caches must obey the same scope; hiding records only on the frontend is insufficient.

### 9.2. Exporting Multiple Objects

For `POST /reports/export`, verify `report:export` permission, session conditions like MFA, field scope, and quantity limits; then apply view/export policy to **each record** or a query whose correctness has been proven. If exporting asynchronously, the worker must receive a scoped delegation context and evaluate permission validity at runtime; do not use a job credential to bypass user permissions.

### 9.3. Batching and Concurrent Changes

A `bulk-delete` API may receive 10 IDs, one of which belongs to another tenant. Check `report:delete` on every object or via a proven constrained query. Clearly choose **all-or-nothing** (one unauthorized item aborts the whole batch) or **partial success** (operate only on valid objects); never process unauthorized items alongside valid ones in a batch.

For updates/approvals, the resource may change state between PDP approval and database write. Combine permission decisions with **conditional writes**:

```sql
UPDATE reports
SET title = :title, version = version + 1
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

Only treat it as successful if the number of updated rows matches expectations. This blocks many **time-of-check to time-of-use (TOCTOU)** bugs on report state; for roles and memberships in another service, an appropriate freshness/revocation strategy is required.

### 9.4. Nested Resources and Create

`POST /reports/R42/comments` requires `comment:create` **on parent report `R42`** along with the report's state conditions. When creating the comment, the server sets `reportId` and tenant from the verified parent. `GET /reports/R42/comments/C7` must prove that comment `C7` genuinely belongs to report `R42`, within the same tenant, and then check `comment:read`. Do not just check whether the user can read "some comment."

For `POST /reports`, the resource has no ID yet; `report:create` applies to the **collection in the target tenant**, and the server must assign `tenantId`, `ownerId`, visibility, classification, and safe initial state. After creation, `read` and `update` permissions are still evaluated separately on the new resource.

## 10. Permission Model and Common Mistakes

| Mistake | Symptom | Prevention |
|---|---|---|
| **Broken Function Level Authorization** | Viewer calls `approve` endpoint directly even though button is hidden | Every action/route has server-side permission |
| **Broken Object Level Authorization (IDOR/BOLA)** | Editor changes ID to edit another report | Check real resource, owner/ACL, tenant |
| **Using role instead of permission** | `role=admin` automatically opens all old/new APIs | Clear permission catalog and scoped roles |
| **One overly broad permission** | `report:write` covers create, approve, delete, export | Split actions with different risks |
| **Unregistered route** | New endpoint hits an `Allow` fallback branch | Default deny and route coverage tests |
| **Trusting metadata in body** | Client sends owner/tenant/role | Load trusted sources, field allowlist |
| **Checking only token scope** | Token has scope, but user lacks resource permission | Combine scope, role/permission, resource |
| **Cross-tenant cache confusion** | Tenant A permission reused for tenant B | Cache key by subject, tenant, action, resource, and policy version |
| **Policy/PIP error leads to allow** | Lookup timeout, handler skips check | Fail closed; PEP executes only after valid Permit |
| **Reading/writing different objects** | Checks ID in path but writes ID from body | Use canonical checked resource when executing |

Worth noting: `403` or `404` may be used depending on design when a subject lacks object permission, but APIs must never leak owner, tenant, or sensitive data in error responses. `401` is for missing/invalid authentication; PDP/PIP errors can return an appropriate service error code as long as the protected action does not execute.

## 11. Testing Permissions Across the Entire API

A solid test matrix combines **subject x permission/action x resource x context** and verifies outcomes on **real HTTP paths**, not just testing the `decide` function directly.

| ID | Scenario | Expected |
|---|---|---|
| P01 | Viewer reads shared report, same tenant, matching clearance | Allowed |
| P02 | Viewer calls `PATCH /reports/R42` | Denied due to missing `report:update` |
| P03 | Editor has read scope but calls update | Denied because token/client cannot write |
| P04 | Editor has update permission, but report has different owner | Denied at object level |
| P05 | Editor edits report of another tenant | Denied, no reading/writing other tenant's data |
| P06 | Editor edits `locked` report | Denied due to state |
| P07 | Approver tries to approve report they created | Denied per maker-checker |
| P08 | Viewer calls `POST /reports/export` | Denied due to missing export permission |
| P09 | Auditor exports without MFA required by policy | Denied |
| P10 | `POST /reports/:id/publish` route has no policy yet | Denied by default |
| P11 | PIP fails to provide mandatory membership or classification | Denied safely |
| P12 | List/search returns a report from another tenant | Test catches leak; results must filter properly |
| P13 | Bulk contains an unauthorized object | Unauthorized object is not processed |
| P14 | Client sends `ownerId`, `tenantId`, `status` in PATCH | Fields outside allowlist are not written |
| P15 | Report changes from `draft` to `locked` before write | Conditional write does not update |
| P16 | Role revoked while token/cache not yet expired | Complies with committed revocation timing |

Unit test example for the illustrative policy:

```ts
const alice: Subject = {
  id: "alice",
  active: true,
  activeTenantId: "A",
  memberTenantIds: ["A"],
  rolesByTenant: { A: ["editor"] },
  tokenPermissions: ["report:read", "report:update"],
  clearance: "standard",
};
const report: Report = {
  id: "R42", tenantId: "A", ownerId: "alice", createdById: "alice",
  visibleToTenant: false, classification: "public",
  status: "draft", version: 3,
};
const ctx: Context = { sessionValid: true, nowMs: Date.now() };

expect(decide(alice, "report:update", { kind: "report", report }, ctx).effect)
  .toBe("Permit");
expect(decide(alice, "report:update", {
  kind: "report", report: { ...report, tenantId: "B" },
}, ctx).effect).toBe("Deny");
expect(decide(alice, "report:update", {
  kind: "report", report: { ...report, ownerId: "bob" },
}, ctx).effect).toBe("Deny");
expect(decide(alice, "report:update", {
  kind: "report", report: { ...report, status: "locked" },
}, ctx).effect).toBe("Deny");
expect(decide({ ...alice, tokenPermissions: ["report:read"] },
  "report:update", { kind: "report", report }, ctx).effect).toBe("Deny");
```

These `expect` calls assume Jest/Vitest, not a standalone configured test file. Integration tests are needed to prove that route metadata, PEP middleware, PIP, tenant queries, list filtering, writer transactions, and audits actually work. A policy unit test alone does not guarantee controllers do not bypass the policy.

### Route Coverage and Missing-Policy Tests

Maintain an inventory of actual routes to reconcile `(method, path, permission, target loader)` against the approved registry. Tests should detect new routes without declared permissions, actions missing from the catalog, nested routes using the wrong target loader, and export endpoints configured with `read` instead of `export`. **Do not merely compare route counts**; verify methods, paths, actions, and the data each endpoint actually touches.

## 12. Managing Permissions Across the Product Lifecycle

The permission model changes as the product gains features. Without governance, a role granted years ago might unexpectedly gain access to a new endpoint simply due to wildcards or broadened permission names.

Recommended workflow:

1. **Propose action:** describe business need, resource type, data impact, target objects, and context.
2. **Choose permission:** reuse an existing permission if semantics are truly equivalent; split into a separate permission if risk or scope differs.
3. **Update catalog and role matrix:** specify which roles receive the permission in which tenant/scope, and who approves.
4. **Implement PEP/PDP and data filters:** load attributes from trusted sources, default deny when policy is missing, check action and object.
5. **Pre-release testing:** test allowed and denied cases, role–tenant–resource matrix, new endpoints, revoked permissions, and PIP/PDP failures.
6. **Version and roll out:** track policy versions, role assignment changes, and verify which services still run old policies.
7. **Audit and review:** inspect wildcard permissions, unused permissions, overly broad service accounts, and unusual denials.

For permissions already granted to customers, **changing semantics** can cause unintended access grants. For example, if `report:update` previously only edited titles, expanding it to allow approval gives old editor roles extra privileges. Instead, add a dedicated `report:approve`, check policy migrations, and audit authorization decisions before/after rollout.

Authorization logs should capture `requestId`, subject ID, tenant, action/permission, canonical resource ID, decision, reason code, policy version, and operation outcome as needed. Never write tokens, full report data, or sensitive internal details into responses/logs. Auditing makes it possible to answer "why did this API call succeed?" without guessing from role names.

## 13. Practical Exercise: Designing Permissions for a Task API

A multi-tenant task management app has these endpoints:

```http
GET    /tasks
GET    /tasks/:id
POST   /tasks
PATCH  /tasks/:id
POST   /tasks/:id/assign
POST   /tasks/:id/complete
POST   /tasks/export
DELETE /tasks/:id
```

Planned roles: `member` can read and create tasks; `assignee` can update tasks assigned to them; `team_lead` can assign and mark complete within team scope; `auditor` can export task reports within approved scope. Each task has `tenantId`, `ownerId`, `assigneeId`, `teamId`, `status`, and `version`.

**Requirements:**

1. Name the permission for each endpoint. Should `task:assign`, `task:complete`, and `task:export` be separated from `task:update`? Explain.
2. Build a role -> permission table; state mandatory ownership, assignee, team, tenant, and status conditions for each action.
3. Design the PEP/PDP/PIP flow for `POST /tasks/T42/complete`, where a task might change state right before write time.
4. If `GET /tasks` returns a tenant B task while the user is in tenant A, which layer needs checking and what tests should be written?
5. When adding route `POST /tasks/T42/reopen` without a corresponding permission yet, what is the safe outcome?

**Hint:** Separate `task:assign`, `task:complete`, and `task:export` because they change responsibilities or data scope differently from ordinary edits. The PEP determines the action on the server; the PIP loads trusted task and role/membership data; the PDP checks permission, tenant, assignee, status, and context. Writes must bind verified `taskId`, `tenantId`, and `version`. List/search/export APIs must only return objects within scope. A new route without policy must be denied until designed and tested.

## 14. Key Takeaways

**API-based permissions** bridge an endpoint's **business action** and the **authorization decision** on real resources. Every route needs a clear action, stable permission semantics, tenant boundaries, and server-side object/context checks. Roles and OAuth scopes only contribute inputs to the decision; they do not replace ownership, ACLs, ABAC, or resource state. A permission catalog, route registry, default deny, negative testing, auditing, and versioning prevent new features from silently expanding user or service privileges.
