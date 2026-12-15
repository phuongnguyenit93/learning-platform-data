# Least privilege for APIs: Granting the right permissions for the right operations

**Least privilege** (the principle of least privilege) requires that each subject be allowed to perform only **the necessary actions**, on **the necessary resources**, within **the necessary scope and time**. For APIs, this principle must be expressed through per-request authorization decisions on the server side. An API with login authentication can still expose data if any logged-in user can call every endpoint.

This lesson belongs to the **Least privilege** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. We apply the **subject, action, resource, context** authorization model to design API permissions; combine RBAC, ABAC, object-level, and tenant permissions; enforce them on the server, audit them, and test common access flaws.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **authentication** (verifying identity) and **authorization** (deciding permissions) in an API call flow.
2. Design small API permissions with clear names and scopes instead of broad permissions like `admin:*` or `read:*` when not needed.
3. Analyze decisions based on **who** is calling, **what** they want to do, **on which resource**, **under which tenant**, and **in which context**.
4. Distinguish OAuth scope, role, permission, ownership, attributes, and tenant boundaries; understand why no single factor alone is sufficient.
5. Place permission checks at the right server layer, handle default deny, and protect data at both the object and field levels.
6. Test horizontal privilege escalation, vertical privilege escalation, cross-tenant access, and revoked permissions.

## 2. Why do APIs especially need least privilege?

Consider a multi-tenant report management system. The endpoints might be:

```http
GET    /api/reports
GET    /api/reports/:reportId
POST   /api/reports
PATCH  /api/reports/:reportId
POST   /api/reports/:reportId/approve
POST   /api/reports/export
DELETE /api/reports/:reportId
```

Someone who needs to **view team reports** should not thereby be able to **edit**, **approve**, **bulk export**, or **delete** reports. An employee who is an `editor` in tenant A likewise does not have permission to edit tenant B's reports. And even within tenant A, locked or already-approved reports may be forbidden from being edited.

If the system only checks `user != null`, every endpoint can be called by every logged-in account. If it only checks `role === "editor"`, users can change the resource ID in the URL to modify objects they do not manage. These flaws relate to **Broken Object Level Authorization (BOLA/IDOR)** and **Broken Function Level Authorization (BFLA)**.

| Question | Check example | If omitted |
|---|---|---|
| **Subject:** who is requesting? | Authenticated, active account, current membership | Disabled account can still call the API |
| **Action:** what is allowed? | `report:read` differs from `report:approve` | View-only user can approve |
| **Resource:** on which object? | `reportId`, owner, status, sensitivity level | User swaps ID to read/modify another object |
| **Tenant:** which administrative domain? | Membership and `report.tenantId` from a trusted source | Read or write another organization's data |
| **Context:** conditions at call time? | Valid session, recent MFA, lock status | Permission is used outside allowed conditions |

Resources and attributes must be loaded from an authoritative server-side source; the client may supply an ID to *specify* an object, but must never self-declare `ownerId`, `tenantId`, `role`, or `classification` to determine authorization.

## 3. Split API permissions into specific operations

Permissions should be named by **resource + business action**. The HTTP method is a hint, not a substitute for the business action: `POST /reports/export` uses `report:export`, while `POST /reports/:id/approve` uses `report:approve`.

| Permission | Action | Recommended minimum scope |
|---|---|---|
| `report:list` | List reports | Only reports the caller is allowed to know exist and view |
| `report:read` | Read one report | By tenant, object, and classification level |
| `report:create` | Create a report | In a tenant where the subject is a member, with server-determined attributes |
| `report:update` | Edit content | Correct owner/assigned team; status still allows editing |
| `report:approve` | Approve | User with approval authority, no self-approval if workflow forbids it |
| `report:export` | Export multiple reports | Separate permission, per-record and per-field filtering, may require MFA |
| `report:delete` | Delete | Only a specially authorized group; audited and conditionally restricted |
| `audit:read` | View logs | Audit role with appropriate tenant and data scope |

Do not grant `export` by default just because `read` is granted: bulk export increases both scope and impact if the permission is abused. Similarly, an endpoint that updates only one attribute such as `report:rename` can be separated from permissions that modify sensitive state such as `report:approve`.

### A role-based permission matrix is only the first step

| Role in a tenant | List/Read allowed reports | Create | Update | Approve | Export | Delete |
|---|---|---|---|---|---|---|
| `viewer` | Yes | No | No | No | No | No |
| `editor` | Yes | Yes | Only assigned or owned reports | No | No | No |
| `approver` | Yes | No | No | Reports within assigned scope | No | No |
| `auditor` | Yes, per duty | No | No | No | Yes, conditional | No |

This table is an **application policy example**, not a universal standard. Having the `editor` role is not enough to edit *every* report; the PDP still checks the right tenant, object-level permission, status, and context.

## 4. Distinguish scope, role, permission, attributes, and ownership

These concepts complement one another:

- **Scope**: limits the capabilities granted to a client/token, such as `report:read`. It answers *to what extent the application/session calling the API is delegated authority*. Scope does not by itself prove the subject may read report `R42`.
- **Role (RBAC)**: a business permission set of a subject within a scope, e.g., `editor` **in tenant A**, not global `editor`.
- **Permission**: the right to perform a specific action, aggregated from roles, ACLs, or other policies. For example, `report:update`.
- **Ownership/ACL**: relationship to a specific object, e.g., `report.ownerId === subject.id`. It does not guarantee bypassing all other protection rules.
- **ABAC**: attribute conditions, e.g., the report is in `draft` status, the subject has `restricted` clearance, or the session recently verified MFA.
- **Tenant boundary**: a mandatory boundary of a data domain. A role or scope from tenant A does not automatically grant access in tenant B.

The final decision is usually the **intersection of multiple conditions**, not "satisfying one condition is enough."

```text
Permit report:update only when:
  identity is authenticated and subject is active
  AND token/session permits report:update
  AND subject is a member of the active tenant
  AND report belongs to that same tenant
  AND role allows editing in the tenant
  AND subject has a valid relationship with the report
  AND report is still in an editable state
  AND no higher-priority Deny policy applies
Otherwise: Deny.
```

A policy may grant permissions from multiple sources (for example, assigned `editor` **or** owner granted via ACL). However, mandatory checkpoints such as tenant boundaries, account status, and lock status must be applied consistently across every grant path.

## 5. Place enforcement points on the server and on real objects

A controllable design distinguishes:

1. **Authentication middleware** verifies the token/session, audience, issuer, expiration, and identity. It does not automatically turn "logged in" into business permissions.
2. **PEP (Policy Enforcement Point)** at the route/service requests an authorization decision with the authenticated subject, server-mapped action, resource ID, and context.
3. **PDP (Policy Decision Point)** evaluates policies, and may call a **PIP (Policy Information Point)** to fetch membership, role, owner, tenant, and real state from the server/database; **PAP (Policy Administration Point)** manages the policies.
4. **Data access layer** restricts queries by tenant/object and ensures conditions still hold during reads/writes. Database permissions or row-level security add defense in depth, but do not completely replace business-level authorization checks.

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant E as API / PEP
    participant D as PDP
    participant I as PIP
    participant DB as Database
    C->>E: PATCH /reports/R42
    E->>E: Authenticate and resolve action report:update
    E->>D: authorize(subjectId, action, R42, session)
    D->>I: Read role, membership, resource metadata
    I->>DB: Query authoritative data source
    DB-->>I: tenantId, ownerId, status, version
    I-->>D: Verified attributes
    D-->>E: Permit / Deny / Indeterminate
    alt Permit
        E->>DB: UPDATE with tenant, owner, status, version conditions
        DB-->>E: Number of affected rows
        E-->>C: Success or safe conflict error
    else Deny or Indeterminate
        E-->>C: Deny
    end
```

Hiding buttons in the UI, configuring CORS, or checking only at the API gateway is **not enough** for object-level authorization. A gateway usually knows the endpoint and token, but may not know the record's owner, tenant, or `locked` status; the enforcement point must have the information to check all required conditions.

### Default deny and fail closed

Choose safe rules for evaluation outcomes:

| Outcome | How the PEP handles it |
|---|---|
| Valid `Permit`, obligations satisfied | Execute action within the decision scope |
| `Deny` | Block action |
| No matching granting policy (`NotApplicable`) | Block under **default deny** |
| PDP/PIP error, missing required attributes (`Indeterminate`) | Block under **fail closed** |

Never return `Permit` because "no prohibiting policy was found" or because a membership lookup timed out. If multiple policies apply, combining rules such as **deny-overrides** must be clearly defined and tested; a broad allowing policy does not automatically override explicit deny rules.

## 6. TypeScript example: least privilege for a reports API

The minimal example below demonstrates a server-side decision on **an object loaded from the database**. In a real application, `Subject` must be constructed from authoritative identity/session/entitlement data and `Report` from a schema-validated data store; never copy these fields from the request body.

```ts
type Action = "report:read" | "report:update" | "report:export";
type Role = "viewer" | "editor" | "auditor";

type Subject = {
  id: string;
  active: boolean;
  activeTenantId: string;       // from verified session
  memberTenantIds: string[];    // PIP / membership service
  rolesByTenant: Record<string, Role[]>;
  scopes: Action[];             // from verified token or trusted entitlement
  clearance: "standard" | "restricted";
};

type Report = {
  id: string;
  tenantId: string;              // DB, not client body
  ownerId: string;
  status: "draft" | "approved" | "locked";
  classification: "public" | "restricted";
  version: number;
};

type AccessContext = {
  sessionValid: boolean;
  mfaVerifiedAtMs?: number;      // from authoritative session/IdP
  nowMs: number;                 // trusted server time
};

type Decision = {
  effect: "Permit" | "Deny";
  reason: string;
};

function authorize(
  subject: Subject,
  action: Action,
  report: Report,
  context: AccessContext
): Decision {
  const deny = (reason: string): Decision => ({ effect: "Deny", reason });
  const permit = (reason: string): Decision => ({ effect: "Permit", reason });

  if (!context.sessionValid || !subject.active) return deny("inactive_identity");
  const tenantId = subject.activeTenantId;
  if (!subject.memberTenantIds.includes(tenantId)) return deny("not_tenant_member");
  if (report.tenantId !== tenantId) return deny("cross_tenant");
  if (!subject.scopes.includes(action)) return deny("missing_scope");

  const roles = subject.rolesByTenant[tenantId];
  if (!Array.isArray(roles)) return deny("role_data_unavailable");

  // Classification constraint applies to read, update, and export alike.
  if (report.classification === "restricted" &&
      subject.clearance !== "restricted") {
    return deny("insufficient_clearance");
  }

  if (action === "report:read") {
    const canRead = roles.some(role =>
      role === "viewer" || role === "editor" || role === "auditor"
    );
    return canRead ? permit("read_allowed") : deny("no_read_grant");
  }

  if (action === "report:update") {
    if (report.status !== "draft") return deny("not_editable");
    // Example policy: editor may only edit reports they own.
    const canUpdate = roles.includes("editor") && report.ownerId === subject.id;
    return canUpdate ? permit("update_allowed") : deny("not_owner_editor");
  }

  // Export has higher impact than read: dedicated role and recent MFA.
  const mfaAt = context.mfaVerifiedAtMs;
  const recentMfa = mfaAt !== undefined &&
    mfaAt <= context.nowMs && context.nowMs - mfaAt <= 5 * 60_000;
  const canExport = roles.includes("auditor") && recentMfa;
  return canExport ? permit("export_allowed") : deny("export_restricted");
}
```

In this example, a `viewer` cannot edit a report even if they know its ID; an `editor` cannot edit someone else's document; and an `auditor` does not automatically have export rights if the token lacks the `report:export` scope or the session lacks recent MFA. Choose these conditions based on real business policy.

**Limitations of the example:** TypeScript signatures only express static types; PIP data fetched over the network still requires runtime validation, timeouts, and error handling. When required attributes cannot be retrieved, the calling layer must deny rather than inventing permissive defaults. A larger PDP engine may return a separate `Indeterminate` result; here `Deny` is used to illustrate fail-closed enforcement.

### Integrating into a handler without trusting the client body

```ts
// Pseudocode: database/session function names are illustrative interfaces.
async function patchReport(req: HttpRequest) {
  const subject = await loadSubjectFromVerifiedSession(req);
  const report = await loadReportFromDatabase(req.params.reportId);
  if (!report) return notFoundResponse();

  const decision = authorize(subject, "report:update", report, {
    sessionValid: subject.sessionValid,
    mfaVerifiedAtMs: subject.mfaVerifiedAtMs,
    nowMs: Date.now(),
  });
  await recordAuthorizationAudit(subject.id, report.id, decision);
  if (decision.effect !== "Permit") return forbiddenResponse();

  // Accept only editable fields; DO NOT accept ownerId, tenantId, status.
  const patch = validateEditableReportFields(req.body);
  const updated = await updateDraftReportIfVersionMatches({
    reportId: report.id,
    tenantId: subject.activeTenantId,
    ownerId: subject.id,
    expectedVersion: report.version,
    patch,
  });
  if (!updated) return conflictOrNotFoundResponse();
  return okResponse(updated);
}
```

Here `loadSubjectFromVerifiedSession` may return additional session data for the handler; in a real implementation, define an explicit return type. Allow only fields permitted for editing (field allowlist). A client sending `{"tenantId":"other","ownerId":"attacker","status":"approved"}` must be rejected or ignored according to the API contract, never written via mass assignment.

### Locking conditions at write time to prevent TOCTOU

If a report is locked after the authorization check but before the update executes, the prior check is no longer valid. The SQL snippet below illustrates embedding the conditions directly into the write operation:

```sql
UPDATE reports
SET title = :newTitle, version = version + 1
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

If the updated row count is `0`, the API must not report success: the resource may not exist, may have changed version, changed ownership, or been locked. `version` protects the resource state; for fast-changing subject attributes (such as a recently revoked role or membership), you also need a permission refresh strategy or an authoritative check within the transaction/consistency guarantees promised by the system. A single SQL predicate does not guarantee atomicity across authorization data stored in separate systems.

## 7. List, search, export endpoints and field-level authorization

Checking `GET /reports/:id` is not enough. APIs returning **multiple records** easily cause mass data leaks if they only check "has permission to read reports" and then run `SELECT * FROM reports`.

For example, with a policy where an `editor` can only read owned reports:

```sql
SELECT id, title, status, updated_at
FROM reports
WHERE tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
ORDER BY updated_at DESC
LIMIT :limit OFFSET :offset;
```

If a `viewer` is allowed to view reports across a team, add the team/ACL conditions required by policy. Do not use the owner filter above as a default rule for every role. Search, analytics, count, autocomplete, and export APIs must also apply **the same data boundaries**, because even total record counts or report titles can leak information.

**Field-level** authorization is also part of least privilege: someone allowed to see titles and statuses does not automatically have permission to see monetary amounts, customer details, internal classification fields, or audit metadata. Design permission-aware DTOs/response allowlists and perform server-side data projection; avoid returning the entire entity and merely hiding fields in the UI.

For bulk exports, verify `report:export` separately, filter every record, select valid fields, and cap volume/scope. If an export runs asynchronously, the export worker must be bound to a verified identity/delegated scope and re-check whether permissions remain valid at execution time; never let background tasks accidentally run with full-database read privileges.

## 8. Least privilege for tokens, service accounts, and internal APIs

The principle of least privilege applies to **users**, **applications**, **services**, and **background jobs**.

### Tokens and OAuth scopes

- **Restrict `aud` (audience)**: a token issued for `report-api` must not automatically be accepted by `billing-api`.
- **Restrict scopes**: an application that only reads reports receives `report:read`, not `report:delete`, `tenant:admin`, or wildcards.
- **Time limits and revocation**: access tokens have appropriate lifetimes; use revocation, introspection, or live permission checks if the system needs to reflect privilege removal quickly.
- **Do not treat scopes as object-level permissions**: a token verified for `report:update` still requires checking owner, tenant, resource state, and other conditions.
- **Do not trust arbitrary headers or claims**: the server verifies signature/issuer/audience/token type by design; a self-asserted `X-Role: admin` header is not proof of permission.

### Service-to-service and machine identities

Suppose `notification-service` only needs to read `reportId`, `title`, and `ownerId` to send notifications. It does not need `report:delete`, access to all sensitive fields, or tenant administration rights. Issue a dedicated service identity per workload, specific scopes/permissions, and minimal database privileges.

When one service calls another on behalf of a user, **distinguish the service's permissions from the user's permissions**. A stronger service token must never automatically elevate the calling user's privileges. Use a trustworthy delegation mechanism and base decisions on the delegating subject, allowed task, and resource boundaries—never just forwarding a client-supplied `userId` string.

For background jobs, batch processors, CI/CD, or webhooks, scope credentials by environment, function, and resource. Do not share one global admin API key across all services. Credentials must be stored and rotated securely, with isolated permissions so revocation does not disrupt unrelated functions.

## 9. Temporary permissions, special tasks, and exceptions

Some actions require elevated permissions briefly: incident response, audit data exports, or emergency configuration fixes. Least privilege does not forbid those operations; it requires bounding **who**, **what**, **which objects**, and **for how long**.

For example, a sensitive data export policy might require:

1. The subject holds the `auditor` role in the resource's tenant.
2. The token/session has the `report:export` scope and recently verified MFA.
3. The request specifies the reports and fields to export.
4. Exported data is restricted by tenant/ACL; an audit log records who requested it and with what scope.
5. The additional permission expires after a short period or once the task finishes.

Emergency `break-glass` privileges must be designed via dedicated policy, with predefined approvals or controls, expiration, documented justification, and auditing. Simply adding a `superadmin` role is not a complete design. If the system uses **deny-overrides**, exceptions must be expressed transparently in policy conditions/precedence; a new `Permit` does not automatically override mandatory `Deny` rules such as tenant boundaries.

## 10. API responses and authorization auditing

| Case | Common response | Note |
|---|---|---|
| Missing/invalid authentication credentials | `401 Unauthorized` | Do not confuse `401` with "logged in but lacks permission" |
| Authenticated identity with insufficient permissions | `403 Forbidden` | Do not leak policies or sensitive attributes |
| Object does not exist or existence must be hidden | `404 Not Found` | Apply consistently to avoid revealing IDs in other tenants |
| Expired session / revoked token | `401` or equivalent mechanism | Check current token/session validity |
| Version condition unmet during write | `409 Conflict` or appropriate business code | Do not treat as updated |
| Authorization system error | Deny execution; client error code per API policy | Never convert a PIP/PDP failure into `Permit` |

Log audit records with `requestId`, subject, tenant, action, resource ID, decision, reason code, policy version, and timestamp. For sensitive operations, also log the allowed scope and execution outcome. Do not include tokens, full report contents, secrets, or unnecessary personal data in logs.

To maintain control over time, organizations should periodically review granted permissions, rarely used roles, wildcard scopes, ownerless service accounts, and unrevoked emergency privileges. Policy changes require review, versioning, and regression testing.

## 11. Test matrix for a least-privilege API

Testing must cover **both endpoints and specific resources**. Send requests directly to the API rather than only checking whether UI buttons are visible.

| Test case | Input / scenario | Expected result |
|---|---|---|
| Viewer attempts edit | Role `viewer`, scope `report:read`, calls `PATCH` | Denied |
| Scope present without role | Token has `report:update`, subject is not `editor` | Denied |
| Role present without scope | Valid `editor`, token lacks `report:update` | Denied |
| Cross-tenant access | Tenant A subject edits `reportId` in tenant B | Denied; no read/write of B's data |
| Same tenant, different owner | `editor` A edits B's report without relevant ACL | Denied under example policy |
| Locked resource | Owner is `editor`, but `status = locked` | Denied |
| Reading restricted data | `viewer` has read scope but insufficient clearance | Denied |
| Function-level escalation | `viewer` calls `POST /reports/:id/approve` directly | Denied |
| Bulk export | Token has `report:read` but lacks `report:export` | Export denied |
| Sensitive fields | Client sends `tenantId`, `ownerId`, `status` on PATCH | Fields outside allowlist remain unchanged |
| Permission lookup error | PIP timeout / missing membership | Fails closed (denied) |
| Permission change mid-flight | Role revoked or report version changed before write | No write based on stale decision |
| Listing and pagination | User lists/searches/exports reports | No out-of-scope records or fields returned |

Example unit tests for the evaluator in section 6, using fixtures matching the declared types:

```ts
const subject: Subject = {
  id: "u1", active: true, activeTenantId: "A",
  memberTenantIds: ["A"], rolesByTenant: { A: ["editor"] },
  scopes: ["report:read", "report:update"],
  clearance: "standard",
};
const report: Report = {
  id: "R1", tenantId: "A", ownerId: "u1",
  status: "draft", classification: "public", version: 2,
};
const context: AccessContext = {
  sessionValid: true, nowMs: Date.now(),
};

expect(authorize(subject, "report:update", report, context).effect)
  .toBe("Permit");
expect(authorize(subject, "report:update", { ...report, tenantId: "B" }, context).effect)
  .toBe("Deny");
expect(authorize(subject, "report:update", { ...report, ownerId: "u2" }, context).effect)
  .toBe("Deny");
expect(authorize(subject, "report:update", { ...report, status: "locked" }, context).effect)
  .toBe("Deny");
expect(authorize({ ...subject, scopes: ["report:read"] },
  "report:update", report, context).effect).toBe("Deny");
```

The `expect` calls assume a test runner such as Jest/Vitest. You also need **integration tests** against real sessions, PIP, database, and endpoints to verify that attributes come from trusted sources, list filters actually apply, and update guards are atomic. A unit test only proves that `authorize` behaves properly for the given inputs—not that the API refuses forged client data.

## 12. Process for applying least privilege to an existing API

When hardening an existing system, proceed in risk-reducing order:

1. **Inventory** endpoints, business actions, subject types (users/services), existing scopes/roles, and affected data.
2. **Define a permission matrix** by action, object, tenant, and context; separate high-impact permissions like export, approve, and delete.
3. **Identify authoritative attribute sources** for roles, membership, owner, status, policies, and data freshness.
4. **Enforce centralized, reusable checks** in APIs/services while constraining database queries by tenant/object and field allowlists.
5. **Enforce default deny** for undeclared routes/actions and PDP/PIP failures; audit alternate paths (batch, internal, GraphQL, admin APIs).
6. **Build a test suite covering all escalation dimensions**, and verify behavior before/after permission revocation or resource state changes.
7. **Deploy and monitor**: audit denial reasons, lookup errors, rarely used permissions, overly broad scopes, and emergency exceptions. When narrowing from broad to tight permissions, assess client impact and roll out versioned policies.

For example, if a legacy service uses a `reports:*` token for both reading titles and deleting reports, measure which actions it actually uses, then issue a new token/service identity carrying only `report:read`. Test the change against all relevant endpoints and jobs so legitimate functionality is not broken and secondary call paths are not missed.

## 13. Case study exercise

An API has three tenants: `alpha`, `beta`, and `gamma`. Lan is an `editor` in `alpha`, owns report `R-10`, and holds a token with scopes `report:read report:update`. Lan makes the following calls in sequence:

1. `GET /reports/R-10` when the report is `public`.
2. `PATCH /reports/R-10` after the report transitions to `locked`.
3. `PATCH /reports/R-11` where `R-11` is owned by a colleague in `alpha`.
4. `GET /reports/R-20` where `R-20` belongs to `beta`.
5. `POST /reports/export` requesting export of all reports in `alpha`.
6. `PATCH /reports/R-10` with body `{"title":"Edit","tenantId":"beta","ownerId":"lan"}`.

**Determine Permit/Deny for each request under the example policy in this lesson**, identify which attributes the PDP must fetch from the PIP, and explain how the PEP should handle the body in case 6.

**Hint:** Case 1 is permitted if identity, session, tenant, and role are all valid; cases 2–5 are denied due to locked status, different owner, different tenant, and missing `report:export`. In case 6, the API does not allow the client to modify `tenantId` or `ownerId`; furthermore, the update still fails because `R-10` is `locked`. If resource status or roles change between check and write, evaluation/writes must use an appropriate consistency mechanism.

## 14. Key takeaways

**Least privilege for APIs** restricts permissions by **action, resource, tenant, data field, and context**, for both users and service accounts. Authentication only verifies identity; scopes, roles, ownership, and attributes must combine into a consistent authorization decision. The PEP must protect the real server endpoint, the PIP provides trustworthy data, and the PDP denies whenever permissions are lacking or cannot be safely evaluated. Database queries and write operations must preserve those boundaries; auditing and testing escalation scenarios ensure the policy holds in practice, not just in theory.
