# Resource Resolution in the Request Lifecycle: Deciding Permissions on the Right Object

An API request often contains a path like `GET /api/reports/R42`. However, the string `R42` in the URL is merely **an identifier supplied by the client**. Before granting access, the server must determine which object `R42` actually represents, which tenant it belongs to, what its owner and state are, and how the requested action affects that object.

In the **request lifecycle**, the **resource resolution** step turns an incoming identifier or path into a **resource context with a trusted origin** for the authorization decision. If this step goes wrong, even a properly written RBAC/ABAC policy can be bypassed by swapping IDs, mixing tenants, or checking one object while operating on another.

This lesson belongs to the **Request lifecycle** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. We combine subject, action, resource, and context with RBAC, ABAC, object-level permissions, and tenants, emphasizing server-side enforcement, auditing, and testing for vulnerabilities such as IDOR/BOLA.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish a **resource identifier** (the requested ID) from a **resolved resource** (the server-verified object and metadata).
2. Resolve resources for read, update, delete, create, collection query, nested access, and bulk operations.
3. Retrieve `tenantId`, `ownerId`, state, classification, and version from authoritative sources; never trust self-asserted authorization fields from the client.
4. Design the sequence authentication → action mapping → resource resolution → permission evaluation → execution, with proper error handling and minimal disclosure of object existence.
5. Prevent cross-tenant/cross-object access and **time-of-check to time-of-use (TOCTOU)** bugs.
6. Test APIs by swapping IDs, mixing tenants, manipulating nested resources, and changing state between check and execution.

## 2. What Is a Resource, and Why Is an ID Not Enough?

A **resource** is an object or business scope protected by policy. In a report-management API, it might be a specific report, a tenant's collection of reports, a comment on a report, or an exported data file.

| Concept | Example | Significance for authorization |
|---|---|---|
| Resource type | `report`, `comment`, `export` | Selects the applicable policy set |
| Resource identifier | `R42` taken from path | Lookup key only; must be verified |
| Canonical resource identity | `report:R42` in tenant `alpha` | Identifies the real object for evaluation and auditing |
| Resource attributes | `ownerId`, `tenantId`, `classification`, `status` | Used in ABAC, ownership, and tenant boundaries |
| Resource relationship | `comment:C7` belonging to `report:R42` | Evaluates permissions along hierarchy/parent relationships |
| Resource scope | Set of reports visible within tenant `alpha` | Applies to list, search, aggregate, and export |
| Resource version | `version=18` | Detects changes after the authorization decision |

Example request:

```http
PATCH /api/reports/R42
Authorization: Bearer <access-token>
Content-Type: application/json

{"title":"Q4 Outlook","tenantId":"beta","ownerId":"u-admin"}
```

The server may take `R42` as a lookup candidate. However, `tenantId=beta` and `ownerId=u-admin` in the body are **untrusted** for permission checks; if clients could pick the owner or tenant arbitrarily, they could manipulate the decision.

The real object may be:

```json
{
  "id": "R42",
  "type": "report",
  "tenantId": "alpha",
  "ownerId": "u-17",
  "classification": "restricted",
  "status": "draft",
  "version": 18
}
```

These fields must be fetched from the authoritative database/resource service or PIP (Policy Information Point). Only then does the PDP (Policy Decision Point) have the facts to evaluate: does the subject belong to `alpha`, hold `report:update`, own the report, and is the document editable while in `draft` state?

## 3. Where Resource Resolution Sits in the Request Lifecycle

Typical flow for an API reading or updating an existing resource:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant S as Session / Identity
    participant R as Resource repository / PIP
    participant D as PDP
    participant DB as Storage

    C->>E: PATCH /reports/R42
    E->>S: Verify token/session, obtain subject and active tenant
    S-->>E: Verified identity
    E->>E: Map route to report:update, validate ID
    E->>R: Resolve report:R42 within trusted tenant scope
    R->>DB: Look up resource metadata/state
    DB-->>R: Record or NotFound
    R-->>E: Verified resource attributes
    E->>D: Authorize(subject, report:update, resource, context)
    D-->>E: Permit / Deny / Indeterminate
    alt Permit
        E->>DB: Write conditioned on tenant, status, and version
        DB-->>E: Execution result
        E-->>C: Allowed response
    else Deny / error / invalid resource
        E-->>C: Reject, do not execute business logic
    end
```

The **PEP (Policy Enforcement Point)** on the API/server blocks unauthorized actions; the **PDP** decides permissions; the **PIP** can provide roles, memberships, and resource metadata; the **PAP (Policy Administration Point)** manages the policies used by the PDP. Depending on the architecture, the PDP may call the PIP directly to load the resource instead of the PEP loading it upfront. What is mandatory is that **authorization data comes from trusted sources and is checked before execution**.

### The Order Is Not Always Identical

- **Subject authentication** typically runs before reading resources; anonymous requests should not be allowed to probe for sensitive documents.
- **Coarse permission checks** such as "can this token call `report:update`?" can run before loading the object to reduce load.
- **Object-level permission checks** require the resolved resource, including tenant, owner, classification, and state.
- **Execution/writes** must guard conditions at time of use rather than assuming loaded metadata stays immutable.

Successful authentication establishes identity—it is not proof of permission on `R42`.

## 4. Mapping Requests to Actions and Resource Types

Before looking up a record, the server must know **which resource type** and **which business action** the request actually intends. Permissions should not be inferred solely from the HTTP method; many actions share `POST` yet carry very different risks.

| Request | Server-determined action | Resource/target to resolve |
|---|---|---|
| `GET /reports/R42` | `report:read` | Existing report `R42` |
| `PATCH /reports/R42` | `report:update` | Existing report `R42` |
| `DELETE /reports/R42` | `report:delete` | Existing report `R42` |
| `POST /reports` | `report:create` | Report collection in verified target tenant |
| `GET /reports` | `report:list` | Set of reports permitted to view in tenant |
| `POST /reports/R42/approve` | `report:approve` | Report `R42` and approval state |
| `GET /reports/R42/comments/C7` | `comment:read` | Comment `C7` and relationship to report `R42` |
| `POST /reports/R42/comments` | `comment:create` | Report `R42` as parent/creation target |
| `POST /reports/export` | `report:export` | Record set and fields allowed for export |
| `POST /reports/bulk-delete` | `report:delete` per record | Each ID in the batch, not just the collection |

**Action** must be defined by the handler/route or a controlled policy registry. Do not accept a client-asserted `action` like `{"action":"report:read"}` to bypass an `approve` function.

### A Request May Involve Multiple Related Resources

For example, `POST /reports/R42/comments` creates a new comment. The comment **does not have an ID yet**, so the resource to check here is the **parent report `R42`** and the ability to perform `comment:create` within its scope. Once created, the new comment must carry `reportId` and `tenantId` from verified sources. If the application enforces "no commenting on locked reports," `report.status` must be checked before writing.

For `POST /reports`, policy on the **report collection in tenant A** decides whether creation is allowed. Policy for reading/editing the newly created report afterward is a separate decision based on the actual report's metadata.

## 5. Resolving IDs from Trusted Sources and Keeping the Right Tenant

When receiving `reportId` from the URL, the server should run a sequence of checks:

1. **Validate ID format:** enforce length and format limits, rejecting invalid values before querying. If IDs are UUIDs, ULIDs, or slugs, use an appropriate parser; never convert arbitrarily between formats without rules.
2. **Determine active tenant:** obtain from the authenticated session and verify membership. Do not trust a tenant in headers/path merely because the client sent it.
3. **Query the real resource:** use an authoritative repository/PIP to fetch metadata; constrain by tenant where appropriate.
4. **Verify object identity:** the retrieved ID must match the requested type, parent, and tenant; verify aliases/canonical IDs if the system uses alternative identifiers.
5. **Evaluate permissions on the real record:** roles, owner, ACL, classification, status, and context are combined at the PDP.
6. **Execute on the exact resolved resource:** avoid dropping the tenant/ID filter or using a different ID in the final query.

### Example: Tenant-Scoped Query

```sql
SELECT id, tenant_id, owner_id, classification, status, version
FROM reports
WHERE id = :reportId
  AND tenant_id = :verifiedActiveTenantId;
```

In this model, an ID belonging to tenant B typically returns "not found" while operating in tenant A. Queries must use **bound parameters**, never string concatenation from path inputs. Membership/role checks are still required: finding a report in the same tenant does not prove the user is allowed to read or edit it.

If the database generates IDs that are unique only **within each tenant**, the true identifier key may be the pair `(tenantId, reportId)`. Both components must be included in queries and caches; caching by `reportId` alone when IDs overlap across tenants can lead to wrong decisions or data leaks.

### Two Approaches to Non-Existent vs. Unauthorized Resources

- **Tenant-scoped lookup:** query by the verified tenant upfront; objects in other tenants and non-existent IDs can both return `404`, minimizing out-of-scope existence leaks.
- **Internal metadata lookup first, then PDP decision:** in some architectures the PDP needs facts to evaluate comprehensively; ensure this metadata is never disclosed to the client prior to authorization.

Choosing `403` or `404` is an API contract decision that should be applied consistently to hinder ID enumeration. Never return the owner's name, tenant, or classification of an unauthorized resource in error messages.

## 6. TypeScript Example: Resolving the Resource Before Authorization

The following example builds a resource descriptor from the database and verified session. It focuses on the *resource resolution step*; the policy is illustrative to show proper data usage. In a real application, the PIP/repository must enforce runtime JSON schema validation, timeouts, and explicit error handling.

```ts
type Action = "report:read" | "report:update";
type Role = "viewer" | "editor";

type VerifiedSubject = {
  id: string;
  active: boolean;
  activeTenantId: string;     // from verified session
  memberTenantIds: string[];  // from membership service
  rolesByTenant: Record<string, Role[]>;
  clearance: "standard" | "restricted";
};

type Report = {
  id: string;
  tenantId: string; // from DB, never from request body
  ownerId: string;
  classification: "public" | "restricted";
  status: "draft" | "locked";
  version: number;
};

type Resolution =
  | { kind: "found"; resource: Report }
  | { kind: "not_found" }
  | { kind: "invalid_id" }
  | { kind: "unavailable" };

interface ReportRepository {
  findInTenant(reportId: string, tenantId: string): Promise<Report | null>;
}

const REPORT_ID = /^R[0-9]{1,12}$/; // illustrative application format

async function resolveReport(
  candidateId: string,
  tenantId: string,
  repo: ReportRepository,
): Promise<Resolution> {
  if (!REPORT_ID.test(candidateId)) return { kind: "invalid_id" };

  try {
    const report = await repo.findInTenant(candidateId, tenantId);
    if (!report) return { kind: "not_found" };

    // Defense in depth: verify the repository's own return value.
    if (report.id !== candidateId || report.tenantId !== tenantId)
      return { kind: "unavailable" };

    const validMetadata =
      typeof report.ownerId === "string" && report.ownerId.length > 0 &&
      ["public", "restricted"].includes(report.classification) &&
      ["draft", "locked"].includes(report.status) &&
      Number.isSafeInteger(report.version) && report.version >= 0;
    if (!validMetadata) return { kind: "unavailable" };
    return { kind: "found", resource: report };
  } catch {
    // Query/verification errors must never turn into a public resource.
    return { kind: "unavailable" };
  }
}

type Decision = { effect: "Permit" | "Deny"; reason: string };

function decide(
  subject: VerifiedSubject,
  action: Action,
  resource: Report,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });
  if (!subject.active || !subject.memberTenantIds.includes(subject.activeTenantId))
    return deny("inactive_or_not_member");
  if (resource.tenantId !== subject.activeTenantId)
    return deny("cross_tenant");

  const roles = subject.rolesByTenant[subject.activeTenantId];
  if (!Array.isArray(roles)) return deny("missing_roles");
  if (resource.classification === "restricted" &&
      subject.clearance !== "restricted")
    return deny("insufficient_clearance");

  if (action === "report:read") {
    const hasRole = roles.includes("viewer") || roles.includes("editor");
    return hasRole ? { effect: "Permit", reason: "can_read" } : deny("no_grant");
  }

  if (resource.status !== "draft") return deny("resource_locked");
  const canUpdate = roles.includes("editor") && resource.ownerId === subject.id;
  return canUpdate
    ? { effect: "Permit", reason: "can_update" }
    : deny("not_owner_editor");
}
```

`resolveReport` never allows a URL ID to dictate `tenantId` or owner. Both repository errors and invalid metadata prevent the PEP from **proceeding with an allow decision**. In a full policy engine, such failures can be represented as `Indeterminate`; the PEP must reject following fail-closed principles.

### Illustrative Handler Binding the Exact Checked Resource

```ts
// API integration pseudocode: helpers depend on specific framework and database.
async function patchReport(req: HttpRequest, repo: ReportRepository) {
  const subject: VerifiedSubject = await requireVerifiedSubject(req);
  const candidateId = req.params.reportId;

  const resolved = await resolveReport(
    candidateId, subject.activeTenantId, repo,
  );
  if (resolved.kind === "invalid_id") return badRequestResponse();
  if (resolved.kind === "not_found") return notFoundResponse();
  if (resolved.kind !== "found") return serviceUnavailableResponse();

  const resource = resolved.resource;
  const decision = decide(subject, "report:update", resource);
  await auditAuthzDecision({
    subjectId: subject.id,
    action: "report:update",
    resourceId: resource.id,
    tenantId: resource.tenantId,
    decision,
  });
  if (decision.effect !== "Permit") return forbiddenResponse();

  // Only title is editable by the client in this example.
  const title = validateTitle(req.body.title);
  const result = await updateDraftReportConditionally({
    reportId: resource.id,
    tenantId: resource.tenantId,
    ownerId: subject.id,
    expectedVersion: resource.version,
    title,
  });
  return result ? okResponse(result) : conflictOrNotFoundResponse();
}
```

`HttpRequest`, response helpers, audit, and database calls in the handler are illustrative interfaces. The `report:update` permission must be determined by the route; `req.body.tenantId` or `req.body.ownerId` must never grant permission or transfer ownership/tenant. Authorization checks must cover every real business path, not just this single handler.

## 7. Protecting the Link Between Checked Resource and Executed Action

A dangerous mistake is **checking resource A while writing to resource B**:

```ts
// Wrong: checks report from path but updates report chosen by body.
const checked = await loadReport(req.params.reportId);
if (canUpdate(user, checked)) {
  await db.updateReport(req.body.reportId, req.body); // ID may have changed!
}
```

To prevent this, the write query must use the **ID and tenant of the resolved resource**; restrict the body using an allowlist. Use the request body strictly for business fields actually permitted to change.

### Re-Checking at Write Time to Prevent TOCTOU

If a report is still `draft` when the PDP evaluates it, yet gets locked just before the write, the old decision is stale:

```text
T1: Resolve report R42, tenant A, version 18, status draft.
T2: PDP returns Permit report:update.
T3: Another request locks the report, incrementing version to 19.
T4: First request attempts to update based on version 18.
```

Optimistic locking/conditional updates can be used:

```sql
UPDATE reports
SET title = :validatedTitle, version = version + 1
WHERE id = :resolvedReportId
  AND tenant_id = :resolvedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :resolvedVersion;
```

If the affected row count is `0`, the operation **failed** and must return an appropriate error or re-evaluate. When policies depend on data from another permission service, adopt an appropriate consistency/re-verification strategy; this SQL statement protects only constraints residing in the updated table and does not guarantee absolute synchronization across distributed systems.

## 8. Resource Resolution in Complex APIs

### 8.1. Nested Resources

The request `GET /tenants/alpha/reports/R42/comments/C7` carries **three identifier candidates**: tenant, report, and comment. Checking `comment:read` on `C7` alone without proving that the comment belongs to `R42` and both belong to a valid tenant opens an access vulnerability.

The query should bind the entire relationship:

```sql
SELECT c.id, c.report_id, c.tenant_id, c.author_id,
       r.id AS parent_id, r.tenant_id AS report_tenant_id
FROM comments c
JOIN reports r ON r.id = c.report_id AND r.tenant_id = c.tenant_id
WHERE c.id = :commentId
  AND r.id = :reportId
  AND c.tenant_id = :verifiedTenantId;
```

If `C7` exists under `R99`, a request referencing it under `R42` must be blocked. Do not trust the `/tenants/alpha` path as proof of membership in `alpha`; active tenant and membership must be verified via the identity/membership service.

### 8.2. Creation: Target Resource Is the Collection or Parent

On `POST /reports`, there is no report ID to look up yet. The server determines the **target tenant/collection** from the session, then checks `report:create` on that scope; if permitted, it initializes `tenantId`, `ownerId`, and `visibility` per policy. The client may supply title/content, but cannot arbitrarily pick sensitive authorization attributes.

When creating a comment under `/reports/R42/comments`, the target resource for evaluating `comment:create` is the **parent report** and current context. Once created, the comment must reference the exact checked report and the same tenant. For requests creating relational resources, check permissions on both the parent and any client-specified input links.

### 8.3. List, Search, and Export: Resource Is a Scoped Collection

For `GET /reports`, there is no single `reportId`. The server must determine the set of reports the subject is allowed to see and **push the boundary into the query**:

```sql
SELECT id, title, status
FROM reports
WHERE tenant_id = :verifiedTenantId
  AND (
    owner_id = :verifiedSubjectId
    OR visibility = 'tenant'
  )
ORDER BY created_at DESC
LIMIT :limit OFFSET :offset;
```

This is an example assuming policy grants read access to the owner or tenant-shared documents. Roles/scopes and ABAC conditions (such as clearance for `restricted` data) must still be checked; include those conditions in the query or filter via a sound mechanism before returning the response. The same rule applies to `count`, pagination, search, analytics, exports, and cached results. Never fetch all records and hide unauthorized ones on the frontend.

### 8.4. Batch, GraphQL, and Background Tasks

- **Bulk update/delete:** client sends multiple IDs. The server must resolve and decide permissions for **each object**, or use a collection policy proven to cover every record. Explicitly choose all-or-nothing vs. partial success; an out-of-tenant item must never be modified simply because 9 other items are valid.
- **GraphQL:** field-level or list resolvers can reach objects without passing through a REST handler. Every resolver must identify the resource and apply appropriate rules rather than checking permissions only on the root query.
- **Background jobs:** a resource specified at job creation may change owner/tenant/status before the worker runs. Workers must use identity, delegation scope, and re-evaluation suited to execution time rather than blindly honoring expired permissions.
- **Alias/slug/redirect:** if a resource has multiple names (legacy slug, short ID, external ID), resolve to a single **canonical ID** on the server before decision and audit. All aliases must map to the same object and tenant; never let an alias bypass checks.

## 9. Security Bugs Originating from Resource Resolution

| Bug | Failure pattern | Prevention |
|---|---|---|
| **IDOR/BOLA** | Changing `R42` to `R43` to view someone else's report | Resolve real record, check owner/ACL/tenant per ID |
| **Cross-tenant access** | Using tenant A `editor` role to modify tenant B resource | Verify membership + `resource.tenantId` |
| **Mass assignment** | Sending `{"ownerId":"me","tenantId":"A"}` to seize ownership | Allowlist editable fields, take authorization metadata from server |
| **Parent-child mismatch** | Placing comment `C7` under another report in the path | Join/check `comment.reportId` against real parent |
| **Type confusion** | Same ID on report route resolves a dataset | Resource type is part of identity/policy key |
| **Wrong cache key** | Caching decisions by `resourceId` without tenant/action | Key by subject, action, resource, tenant, version, and relevant attributes |
| **Existence leak** | `403` reveals owner/tenant of someone else's ID | Consistent 403/404 without leaking metadata |
| **TOCTOU** | Checked `draft`, wrote after it became `locked` | Conditional update/transaction and version |
| **Secondary access path** | Export or background job skips resource resolution | Protect every server-side access path |

**Unpredictable IDs are not an authorization mechanism.** UUIDs/ULIDs reduce ID guessing, yet users can still obtain others' URLs via logs, emails, or links; the API must verify permissions for every requested ID.

## 10. Resource Resolution Test Matrix

For testing, set up two tenants `alpha` and `beta`. Alice is an `editor` in `alpha`, allowed to edit reports she owns. `R42` is owned by Alice in `alpha`, `draft`, `public`; `R43` belongs to `beta`; `R44` belongs to `alpha` but is owned by Bob. Configure these cases:

| Case | Request / condition | Expectation |
|---|---|---|
| R01 | Alice edits `R42` with valid ID, matching version | `Permit` and only `R42` changes |
| R02 | Alice edits `R43` belonging to tenant `beta` | Reject/`404`; `R43` unchanged |
| R03 | Alice edits `R44` in same tenant but different owner | `Deny`; no write |
| R04 | Malformed ID | `400` or defined input error; no lookup |
| R05 | Well-formed ID that does not exist | `404`; no implicit creation |
| R06 | Body submits `ownerId`/`tenantId` conflicting with DB | Permission metadata unchanged; no privilege escalation |
| R07 | `resource.tenantId` from PIP missing/invalid | Block safely, never treat as any tenant |
| R08 | Resource flips `draft` → `locked` between check and write | No write; return appropriate conflict/error |
| R09 | Path attaches comment `C7` to non-parent report | Reject; do not leak comment content |
| R10 | Two tenants have colliding local report IDs | Do not mix data or decision caches across tenants |
| R11 | `GET /reports` with private and cross-tenant reports | Return only records/fields within permission scope |
| R12 | Batch with 2 valid IDs and 1 out-of-tenant ID | Do not touch unauthorized ID |
| R13 | New route or alternate resolver accesses report | Still passes through PEP and resolves exact resource |
| R14 | Repository/PIP timeout | No automatic `Permit`, no sensitive metadata leaked |

Beyond status codes, inspect **before/after database state**, record versions, response bodies, event queues, and audits. Include a valid `Permit` case to avoid "passing" solely because the system denies everything.

Unit test example for `resolveReport` (Jest/Vitest; small helpers here can work directly with `resolveReport` from Section 6):

```ts
const goodReport: Report = {
  id: "R42", tenantId: "alpha", ownerId: "alice",
  classification: "public", status: "draft", version: 18,
};
const repo: ReportRepository = {
  findInTenant: async (id, tenant) =>
    id === "R42" && tenant === "alpha" ? goodReport : null,
};

expect((await resolveReport("R42", "alpha", repo)).kind).toBe("found");
expect((await resolveReport("R42", "beta", repo)).kind).toBe("not_found");
expect((await resolveReport("invalid-id", "alpha", repo)).kind).toBe("invalid_id");

const brokenRepo: ReportRepository = {
  findInTenant: async () => ({ ...goodReport, tenantId: "beta" }),
};
expect((await resolveReport("R42", "alpha", brokenRepo)).kind)
  .toBe("unavailable");
```

These are only unit tests for the resource resolution layer. Integration tests must confirm the repository queries the right tenant, the handler **uses the exact resolved ID**, the PDP enforces owner/role/ABAC rules, and the transaction does not modify a resource whose state has changed.

## 11. Auditing and Operations

Authorization decision audit records should include:

- `requestId`, timestamp, verified subject ID, active tenant, action.
- Resource type and **canonical resource ID**; parent ID if applicable, avoiding confusion with client-input IDs.
- Decision code (`Permit`/`Deny`/`Indeterminate`), reason code, policy version.
- Minimal investigative metadata such as resource version and attribute source where needed.
- Actual execution outcome (read/write succeeded, not found, version conflict), separated from the authorization decision.

Do not log tokens, entire documents, sensitive data, or fields the caller is unauthorized to read. If the resource is not found, never fabricate owner/tenant metadata. For sensitive APIs, correlate PEP/PDP logs with database and business traces using the correlation ID.

Monitor anomalous patterns such as repeated cross-tenant ID attempts, high `not_found` rates, invalid ID formats, parent-child mismatches, missing-attribute decisions, and version conflicts. These signals help detect ID enumeration, integration bugs, or inconsistent permission boundaries.

## 12. Scenario Exercise

An application has two tenants `north` and `south`. Mai is an `editor` in `north` and owns report `R100`, which is in `draft` state. `R200` belongs to `south`, and comment `C9` belongs to report `R200`. Mai sends:

1. `PATCH /reports/R100` with body `{"title":"Q4","ownerId":"mai","tenantId":"south"}`.
2. `PATCH /reports/R200`, even though the path has a valid ID.
3. `GET /reports/R100/comments/C9`, even though the comment exists.
4. `POST /reports` with target tenant `south` in the JSON.
5. `PATCH /reports/R100` right after the report transitions to `locked`.

**Questions:** Which resource must be resolved for each request? Which attributes must come from trusted sources? Which cases must be blocked before or at the PDP? How do you ensure request (5) does not write based on stale data?

**Hints:** For (1), the server uses the real `R100` and updates only allowed fields; never accept owner/tenant from the body. (2) is blocked by the tenant boundary. (3) must verify `C9.reportId = R100`, so it must not return `R200`'s comment. (4) checks `report:create` in the verified tenant; clients cannot switch tenants themselves. (5) must check status/version within the same conditional write or equivalent consistency mechanism.

## 13. Key Takeaway

**Resource resolution** is the step of converting **client-supplied IDs and paths** into **server-verified objects, scopes, and attributes**. A resource needs a type, canonical ID, tenant, owner, state, parent/child relationships, and version when relevant to policy. For creation operations, the authorization resource is typically the collection or parent; for list, export, and batch operations, the entire collection or each individual object must be checked. The PEP/PDP applies policy on the right subject, action, resource, and context, and the data layer preserves those exact boundaries during execution. This prevents cross-object access, cross-tenant leaks, and mismatches between check time and use time.
