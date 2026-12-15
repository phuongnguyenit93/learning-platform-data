# Tenant switching: switching tenants safely without leaking permissions or data

In a multi-tenant SaaS application, a single user may work for multiple organizations. For instance, An is an **editor** in tenant `north`, yet only a **viewer** in tenant `south`. In the UI, An selects an organization from a menu to view its data. If the backend merely changes the displayed tenant name without re-verifying permissions, this very routine action can cause **cross-tenant data leaks**.

**Tenant switching** is the process of changing the **active tenant context** of a session, token, or request from one tenant to another. It is **not** an action that grants membership or automatically transfers permissions into the new tenant. The server must verify the user is permitted to operate in the target tenant, update/bind the context consistently, and **re-evaluate permissions on every resource** under the selected tenant.

This lesson belongs to the **Tenant isolation** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. We connect **subject – action – resource – context**, RBAC/ABAC, object-level permissions, tenant-scoped permissions, server-side enforcement, policy management, auditing, and testing access flaws such as IDOR/BOLA. The focus is on conditions arising **at the exact moment of switching tenants** and when requests/jobs use the new or old context.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish **identity**, **tenant membership**, **active tenant**, **per-tenant roles**, and **object-level permissions**.
2. Explain why a client-selected tenant ID is only a **context-switch request**, not proof of granted permissions.
3. Design tenant-switching flows via server-side sessions, tenant-bound tokens, or per-request tenant selection, noting trade-offs for each.
4. Prevent mixing permissions, objects, caches, API responses, and background tasks between the old tenant and the new tenant.
5. Implement membership, tenant status, and role/permission checks at the PEP/PDP/PIP, alongside queries/transactions upholding tenant boundaries.
6. Build test matrices covering multi-tenant switching, membership changes, multi-tab races, stale sessions/tokens, and auxiliary access paths.

## 2. Tenant switching differs from login and permission transfer

Suppose user `user:an` is authenticated and holds these memberships:

| Tenant | Membership | Role in tenant | What the role can contribute |
|---|---|---|---|
| `north` | Active | `editor` | `report:read`, `report:update` per policy |
| `south` | Active | `viewer` | `report:read` per policy |
| `east` | None | None | No permissions from tenant `east` |

When selecting `south`, An **remains the same identity**. However, **effective roles, object sets, and context policies** must be evaluated within `south`:

```text
subject.id = "an"                     // stable identity
context.activeTenantId = "south"       // newly verified tenant context
subject.roles["south"] = ["viewer"]     // never use north's editor role
resource.tenantId = "south"            // condition on actual object
action = "report:update"               // route decides, not client

Outcome: Deny if viewer lacks report:update.
```

**Authentication** confirms who An is. **Tenant membership** confirms which organizations An belongs to. **Active tenant** selects the current working scope. **Authorization** decides what An may do on which objects within that scope. These four concepts are related, yet never interchangeable.

### What tenant switching does NOT do

- Does not enroll An as a member of a new tenant.
- Does not copy roles, permissions, ACLs, or clearances from the old tenant to the new tenant.
- Does not change `resource.tenantId` on any record.
- Does not grant cross-tenant read access merely because the user belongs to both.
- Does not grant `tenant:admin` or platform-level permissions simply because the UI switched organizations successfully.
- Does not guarantee that all tabs, in-flight requests, running jobs, or caches immediately switch to the new context.

If the product genuinely needs to **transfer data to another tenant**, **share cross-tenant**, or **transfer ownership**, those are separate actions with dedicated policies; never perform them implicitly via a tenant-switch endpoint.

## 3. What must the switch step verify?

A switch request:

```http
POST /api/session/active-tenant
Authorization: Bearer <verified-token>
Content-Type: application/json

{"tenantId":"south"}
```

The `tenantId` field from the client means only **"I want to work in south."** The server must verify:

| Condition | Trusted data source | If unsatisfied |
|---|---|---|
| Subject/session is real and still valid | Identity/session authority | Disallow switch |
| Target tenant exists and is in service | Tenant directory | Disallow switch; avoid disclosing unauthorized tenants in response |
| Subject has active membership in target tenant | Membership/entitlement service | Disallow switch |
| Is membership suspended/pending approval? | Membership service | Do not treat as active |
| Does target tenant require extra login constraints? | Policy/tenant security configuration | Require valid step-up or reject |
| Is the session permitted to switch tenants per policy? | Session/PDP (e.g., tenant-bound session) | Disallow switch |
| Can new roles/permissions be retrieved safely? | Target tenant's entitlement service | Never silently retain old tenant's roles |
| Does the switch request match the session and have CSRF protection for cookies? | Session middleware + CSRF policy | Block forged operations |

If the tenant does not exist or the user is not a member, the response can use the same safe message to limit **tenant enumeration**. Internally, still record an appropriate reason code for operations.

### Does tenant ID come from URL, header, or body?

Depending on design, the tenant may sit in path `/tenants/south/reports`, hostname `south.example.test`, header `X-Tenant-Id`, or body. **The location of the ID does not create trust.** The server must check the target tenant, membership, and session conditions regardless of where the ID arrives from.

In APIs carrying tenant in both the path and an active-tenant session, define the **semantics when the two values differ**: whether requests must match the active tenant, or select a tenant per request after verifying membership. Never silently "prefer whichever value grants broader permissions."

## 4. Three models for managing tenant context

There is no single way to implement this. What matters is that **every request's context is determinable, comes from a trusted source, and cannot change mid-flight**.

| Model | How it works | Strengths | Risks to control |
|---|---|---|---|
| **Active tenant stored in server session** | `POST /session/active-tenant` updates a session attribute | Easy with traditional web apps | Multi-tab session mutation, stale/in-flight requests, CSRF, stale caches |
| **Tenant-bound token/session** | After selecting tenant, issue a tenant-scoped token from an authority | Requests self-carry verified tenant context | Must verify issuer/audience/expiry, scope, and revocation; old tokens still unexpired |
| **Verified per-request tenant** | URL/header holds candidate tenant; server checks membership and policy per request | Multiple tabs can cleanly work in two tenants simultaneously | Never trust client tenant ID; every path needs middleware and data scoping |

In the **server session** model, switching is a **session context state mutation**. In the **tenant-bound token** model, switching can be a server-verified **scoped token exchange**, never merely altering JWT claims on the frontend. In the **per-request tenant** model, changing UI selection needs no session mutation, yet middleware must ensure the request's tenant was verified.

**Do not mix models haphazardly.** For example, never validate a `tenant=north` token and then trust an `X-Tenant-Id: south` header to route the request into south, unless an explicit policy permits it with dedicated verification semantics.

### Multiple tabs and context stability

Suppose tab A is editing report `N-101` in `north`, while tab B switches the session's active tenant to `south`. If tab A sends `PATCH /reports/N-101` after the switch:

1. **Session-wide tenant:** the server sees active tenant is now `south` and rejects because `N-101` belongs to `north`. This is a safe result; the UI should clarify the state rather than redirecting the write to a `south` report with a similar ID.
2. **Per-request tenant:** tab A sends `north` as a verified parameter, so it can continue working in `north` while membership and permissions remain valid.
3. **Tenant-bound token:** tab A holds a token dedicated to `north`; the server verifies validity, permissions, and resource against that token, without treating tab B's switch as changing token A's scope.

Avoid code using a process-wide global `currentTenant` variable or attaching tenant to a singleton service reused across requests. **Tenant context is authenticated request/session data**, not shared global configuration.

## 5. Server-side tenant switching flow

```mermaid
sequenceDiagram
    autonumber
    participant U as Client
    participant E as API / PEP
    participant I as Identity + Membership PIP
    participant D as PDP
    participant S as Session store
    participant R as Resource DB
    U->>E: POST /session/active-tenant {tenantId: south}
    E->>I: Verify subject, session, target tenant
    I-->>E: Membership & tenant status from trusted source
    E->>D: authorize(subject, tenant:switch, south, context)
    D-->>E: Permit / Deny / StepUpRequired / Indeterminate
    alt Permit
      E->>S: CAS update activeTenant=south + session revision
      S-->>E: New session context/version
      E-->>U: Switch succeeded, return verified tenant
    else Not Permit
      E-->>U: Do not change tenant; appropriate deny/step-up
    end
    U->>E: GET /reports
    E->>S: Read/verify per-request tenant context
    E->>I: Subject's roles/permissions in new tenant
    E->>D: authorize(report:list, south, context)
    D-->>E: Permit if conditions met
    E->>R: Query tenant=south only + ACL/object policy
    R-->>E: Authorized data
    E-->>U: Results strictly within permitted scope
```

**PEP** enforces at the server; **PDP** evaluates `tenant:switch` and subsequent actions; **PIP** supplies account, membership, roles, tenant status, and resource metadata; **PAP** manages switching policies and per-tenant permission bounds.

Succeeding on `tenant:switch` **is not a permanent Permit** for every API in the target tenant. Post-switch, each `report:read`, `report:update`, `invoice:approve`, and `file:download` request must still check permissions, resources, and context.

### Recommended sequence

1. **Authenticate:** verify subject, session/token, account status, and anti-forgery protection if using cookies.
2. **Validate tenant candidate:** valid, canonical ID; never accept arbitrary strings to construct queries/URLs.
3. **Resolve membership/tenant status:** only from an authoritative PIP; membership must be active and currently effective.
4. **Evaluate switch policy:** is the user allowed to select this tenant, and are MFA/step-up or additional conditions required?
5. **Commit context safely:** update tenant in server session with version control, or issue a tenant-bound token from the proper authority. Avoid partial mutations producing the new tenant paired with old roles.
6. **Response and UI reset:** return verified tenant and context version; client clears old tenant's displayed data/selections/caches per design.
7. **All subsequent requests:** bind a fixed tenant for the request, load the right tenant's roles/ACLs, resolve objects within the tenant, and enforce server-side.

## 6. Pinning tenant context per request

Each request needs a **logically immutable authorization context** throughout evaluation and execution. If the session's active tenant switches between loading a record and writing it, the system must not check using the initial tenant while executing with the later tenant.

Wrong example:

```ts
// WRONG: reads mutable global/session multiple times; can change across awaits.
const report = await db.findReport(req.params.id, session.activeTenantId);
await checkRole(user.id, session.activeTenantId, "report:update");
await db.updateReport(req.params.id, patch, session.activeTenantId);
```

Better pattern:

```ts
// Requires verified session, version, and valid membership.
const ctx = await getVerifiedRequestTenantContext(req);
const tenantId = ctx.tenantId; // immutable snapshot for this request
const report = await db.findReportWithinTenant(req.params.id, tenantId);
if (!report) return notFound();

const decision = await authorizeUpdate(ctx, report);
if (decision.effect !== "Permit") return forbidden();

const updated = await db.updateDraftReportConditionally({
  tenantId, reportId: report.id,
  subjectId: ctx.subjectId, expectedVersion: report.version,
  patch: validateEditableFields(req.body),
});
return updated ? ok(updated) : conflict();
```

A context snapshot **does not freeze permissions forever**. Membership, roles, report state, or session may be revoked after the snapshot; sensitive actions must define consistency/freshness levels, re-check at write time, and use appropriate versioning. Snapshots prevent **mixing tenants within a single request**.

### Switching tenants while a slow request is in flight

Suppose at T1 request A resolves `north`; at T2 tab B switches session to `south`; at T3 request A resumes:

- If the product **allows already-started requests to finish under the context verified at T1**, A's tenant decisions must stay consistent and permissions must still hold per contract.
- If the product requires **all requests under the old session state to be blocked immediately upon switch**, check session context revision/epoch at the PEP or re-verify before side effects, rather than merely changing one variable.
- For high-impact or multi-step tasks, enforce consistency explicitly rather than letting slow requests automatically Permit just because they began before the switch.

## 7. Per-tenant roles/permissions and object-level conditions

In `north`, An has `editor`; in `south`, only `viewer`:

```text
roleAssignments:
  an@north → editor
  an@south → viewer

permissions:
  editor → report:read, report:update
  viewer → report:read
```

When An switches to `south`, `report:update` must be denied if `viewer` lacks that grant. Ownership, ACLs, classification, and actual report status must also be evaluated in **south**. There is no rule saying "someone who was an editor in north can edit south resources."

A decision condition can be described as:

```text
Permit(subject, report:update, resource, context) when:
  authenticated(subject)
  AND sessionValid(context)
  AND activeMember(subject, context.tenantId)
  AND roleHasPermission(subject, context.tenantId, report:update)
  AND resource.tenantId == context.tenantId
  AND (resource.ownerId == subject.id OR explicitObjectAcl(subject, resource))
  AND resource.status == draft
  AND requiredSessionAssuranceSatisfied(context)
  AND no mandatory Deny/Indeterminate
```

**Tenant switching does not turn membership into object permission.** A viewer in `south` may still not read someone else's private report in `south`. Nor can a `north` owner edit a `south` report merely because IDs collide or look alike.

### Platform admins and cross-tenant delegation

If a **platform administrator** role needs to operate across multiple tenants, build a **dedicated policy** with clear scope and auditing, rather than dropping all `tenant_id` predicates whenever seeing a `superadmin` role name. Cross-tenant operations, customer support, break-glass, and impersonation carry distinct risks and may require step-up auth, approvals, expiration, functional limits, and traceability.

Ordinary users' tenant-switching APIs **must not** be repurposed to create an unbounded superuser context. Likewise, delegation or cross-tenant sharing must have verified targets and recipients, never inferred from UI tenant selection.

## 8. TypeScript: verifying target tenant and controlled session updates

Example using the **active tenant in server session** model. The user calls an API to switch context, while the PIP fetches tenant, membership, and session from authoritative sources. On update, the server uses **compare-and-set (CAS)** on session version so two concurrent switch requests cannot silently overwrite each other.

```ts
type Role = "viewer" | "editor" | "approver";

type VerifiedIdentity = {
  subjectId: string;
  sessionId: string; // from verified authn middleware
};

type TrustedSession = {
  id: string;
  subjectId: string;
  subjectActive: boolean; // identity service confirms account not locked
  valid: boolean;
  revoked: boolean;
  expiresAtMs: number;
  activeTenantId: string | null;
  contextVersion: number;
  mfaVerifiedAtMs?: number; // from identity/session authority
};

type TenantFacts = {
  id: string;
  state: "active" | "suspended";
  requiresRecentMfaToSwitch: boolean;
};

type MembershipFacts = {
  subjectId: string;
  tenantId: string;
  state: "active" | "suspended" | "pending" | "removed";
  roles: Role[];
  revision: number;
};

// PIP adapters must validate source data at runtime and authenticate
// services. Code assumes types below have been verified.
interface TenantPip {
  getSession(sessionId: string): Promise<TrustedSession | null>;
  getTenant(tenantId: string): Promise<TenantFacts | null>;
  getMembership(
    subjectId: string, tenantId: string,
  ): Promise<MembershipFacts | null>;
}

interface SessionStore {
  compareAndSetTenant(input: {
    sessionId: string;
    expectedContextVersion: number;
    nextTenantId: string;
  }): Promise<
    | { ok: true; newContextVersion: number }
    | { ok: false }
  >;
}

type SwitchResult =
  | { effect: "Switched"; tenantId: string; contextVersion: number }
  | { effect: "Deny"; reason: string }
  | { effect: "StepUpRequired"; reason: string }
  | { effect: "Retry"; reason: string }
  | { effect: "Unavailable"; reason: string };

function isTenantId(value: unknown): value is string {
  // Format example only; production may use UUID/slug.
  return typeof value === "string" &&
    /^[a-z][a-z0-9-]{1,47}$/.test(value);
}

function recentMfa(session: TrustedSession, nowMs: number): boolean {
  const at = session.mfaVerifiedAtMs;
  return typeof at === "number" &&
    Number.isFinite(at) && at <= nowMs &&
    nowMs - at <= 5 * 60_000;
}

async function switchActiveTenant(
  identity: VerifiedIdentity,
  requestedTenant: unknown,
  pip: TenantPip,
  store: SessionStore,
  nowMs: number,
): Promise<SwitchResult> {
  const deny = (reason: string): SwitchResult => ({ effect: "Deny", reason });
  if (!isTenantId(requestedTenant)) return deny("invalid_tenant_id");
  if (!Number.isFinite(nowMs)) return deny("invalid_server_time");

  let session: TrustedSession | null;
  let tenant: TenantFacts | null;
  let membership: MembershipFacts | null;
  try {
    // Attributes must come from an authenticated PIP with deadlines.
    [session, tenant, membership] = await Promise.all([
      pip.getSession(identity.sessionId),
      pip.getTenant(requestedTenant),
      pip.getMembership(identity.subjectId, requestedTenant),
    ]);
  } catch {
    return { effect: "Unavailable", reason: "trusted_source_unavailable" };
  }

  if (!session || !session.subjectActive ||
      !session.valid || session.revoked ||
      session.subjectId !== identity.subjectId ||
      session.id !== identity.sessionId ||
      !Number.isFinite(session.expiresAtMs) ||
      nowMs >= session.expiresAtMs ||
      !Number.isSafeInteger(session.contextVersion) ||
      session.contextVersion < 0)
    return deny("invalid_session");

  if (!tenant || !membership ||
      tenant.id !== requestedTenant ||
      membership.tenantId !== requestedTenant ||
      membership.subjectId !== identity.subjectId ||
      tenant.state !== "active" || membership.state !== "active")
    return deny("tenant_not_available_to_subject");

  if (tenant.requiresRecentMfaToSwitch &&
      !recentMfa(session, nowMs)) {
    return { effect: "StepUpRequired", reason: "mfa_for_tenant_switch" };
  }

  // CAS must be implemented atomically in session store; never just
  // load, mutate field, and save without a version check.
  try {
    const update = await store.compareAndSetTenant({
      sessionId: session.id,
      expectedContextVersion: session.contextVersion,
      nextTenantId: requestedTenant,
    });
    if (!update.ok) return { effect: "Retry", reason: "context_changed" };
    return {
      effect: "Switched",
      tenantId: requestedTenant,
      contextVersion: update.newContextVersion,
    };
  } catch {
    return { effect: "Unavailable", reason: "session_store_unavailable" };
  }
}
```

### Limitations to understand clearly

- **Session CAS** guards versioned context writes. Real implementations must also assert inside the update operation that the session has not been revoked/expired, not merely compare `contextVersion`.
- **Membership can be revoked between PIP response and CAS commit.** Systems need freshness/revision contracts, invalidations, or authoritative checks; **every data API must still verify current membership** according to action risk.
- The example returns `StepUpRequired` when the target tenant requires MFA, without executing the switch simply because the client says "MFA done." The PEP must invoke a real step-up flow bound to subject/session/tenant and re-evaluate the switch request upon completion.
- If a token is **hard-bound to tenant** `north` and does not permit switching via session, the handler must reject or use a designed token exchange flow, never writing `south` to the session and changing the token's meaning.
- Code assumes `getSession`, `getTenant`, and `getMembership` validate runtime schemas; `subjectActive` from the identity source must never be a self-declared flag. Membership `roles` are needed only for subsequent API decisions; **never copy** `north` roles into a session-wide global roles field on switch.

### Handler executing the switch step

```ts
// Pseudocode: helpers/responses depend on framework, not standalone file.
async function switchTenantHandler(req: HttpRequest) {
  const identity = await requireVerifiedIdentity(req);
  await requireCsrfProtectionIfCookieSession(req);

  const outcome = await switchActiveTenant(
    identity,
    req.body.tenantId,
    tenantPip,
    serverSessionStore,
    Date.now(),
  );
  await auditTenantSwitch({
    actorId: identity.subjectId,
    sessionId: identity.sessionId,
    requestedTenant: isTenantId(req.body.tenantId)
      ? req.body.tenantId : undefined,
    effect: outcome.effect,
  });

  if (outcome.effect === "StepUpRequired")
    return beginVerifiedStepUpForTenant(req, outcome);
  if (outcome.effect === "Retry") return conflictResponse();
  if (outcome.effect === "Unavailable") return serviceUnavailableResponse();
  if (outcome.effect === "Deny") return forbiddenOrNotFoundResponse();
  return okResponse({
    activeTenantId: outcome.tenantId,
    contextVersion: outcome.contextVersion,
  });
}
```

A common bug is clients sending `{tenantId, role:"admin"}` and the server saving both fields into the session. The switch endpoint **may update only the verified tenant context**; roles, permissions, ownership, and entitlement attributes are always fetched from trusted sources in the new tenant.

## 9. Checking tenant boundaries in SQL and data writes

Even when request context is verified, object queries must keep **tenant ID in the predicate**, especially when IDs are UUIDs or numeric IDs reused across tenants.

### Reading and listing

```sql
-- reportId is a candidate ID. Tenant comes from verified request context.
SELECT id, tenant_id, owner_id, title, status, version
FROM reports
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId;
```

Lists must further filter by object permissions such as owner or ACL, not just membership:

```sql
SELECT r.id, r.title, r.status
FROM reports r
WHERE r.tenant_id = :verifiedTenantId
  AND (
    r.owner_id = :verifiedSubjectId
    OR EXISTS (
      SELECT 1
      FROM report_acl a
      WHERE a.report_id = r.id
        AND a.tenant_id = r.tenant_id
        AND a.subject_id = :verifiedSubjectId
        AND a.can_read = TRUE
    )
  )
ORDER BY r.id
LIMIT :limit OFFSET :offset;
```

This is an example owner/ACL policy; a system may also need to check classification, roles, status, and other conditions. Tenant-scoped SQL **does not replace** PDP/permission checks for `report:list` or `report:read`.

### Conditional writes: do not check tenant only once

```sql
UPDATE reports
SET title = :validatedTitle,
    version = version + 1
WHERE id = :reportId
  AND tenant_id = :verifiedTenantId
  AND owner_id = :verifiedSubjectId
  AND status = 'draft'
  AND version = :expectedVersion;
```

Treat as successful only if exactly one record is updated. Checking tenant, owner, status, and version **at write time** mitigates time-of-check to time-of-use (TOCTOU) if the report changes after the decision. Roles/memberships in another service still need their own freshness strategy; SQL in one database does not create cross-system transactions.

### Creating objects in the new tenant

`POST /reports` requires `report:create` permission in the **verified** tenant. The server must set `tenant_id` and `created_by/owner_id` from context, never trusting these values from the JSON body. After switching tenants, if a client still sends a payload from the old tenant containing `tenantId=north`, the server should reject forbidden/mismatched fields or ignore them per explicit contract, yet **never** use them as the write scope.

```sql
INSERT INTO reports (id, tenant_id, owner_id, title, status, version)
VALUES (
  :serverGeneratedId,
  :verifiedTenantId,
  :verifiedSubjectId,
  :validatedTitle,
  'draft',
  1
);
```

## 10. Database row-level security (RLS) and connection pooling

With databases supporting **row-level security**, an extra defense layer can be created. PostgreSQL example:

```sql
ALTER TABLE reports ENABLE ROW LEVEL SECURITY;
ALTER TABLE reports FORCE ROW LEVEL SECURITY;

CREATE POLICY reports_tenant_boundary
ON reports
FOR ALL
USING (tenant_id = current_setting('app.current_tenant', true))
WITH CHECK (tenant_id = current_setting('app.current_tenant', true));
```

In applications using connection pools, bind tenant **per transaction**:

```sql
BEGIN;

-- :verifiedTenantId must be server-verified data.
SELECT set_config('app.current_tenant', :verifiedTenantId, true);

SELECT id, title FROM reports WHERE id = :reportId;

COMMIT;
```

Protective value and limits:

- `set_config(..., true)` in PostgreSQL sets the value **locally for the transaction**. Ensure all protected queries use the exact transaction/connection. Never rely on connection-scoped `SET` and return the connection to the pool, as a subsequent request's tenant could inherit it by mistake.
- If `app.current_tenant` is unset, `current_setting(..., true)` returns `NULL`; the tenant comparison fails to match in this example. Still, review all policies and DB privileges; never assume all code paths auto-deny.
- The application database role **must not have `BYPASSRLS`** or own tables with uncontrolled policy bypass privileges. `FORCE ROW LEVEL SECURITY` makes owners obey policies in relevant cases, yet **superusers and `BYPASSRLS` roles** can still bypass RLS.
- RLS guards by **tenant row**, and does not automatically grant/restrict business permissions, object ACLs, column fields, or step-up decisions. Constraints are also needed on `comments`, `attachments`, and related tables/joins.
- Migration tools, admin/jobs, or analytics queries may use special connections/roles: design them separately rather than treating RLS as an excuse to skip authorization checks.

**During switching**, a dangerous bug is setting `app.current_tenant=north` on a shared connection, then having a `south` request borrow that same connection. Transaction-local context binding and pool reuse tests catch this class of leaks.

## 11. Cache, client state, and stale request responses

Even when the backend filters data properly, the UI and caches can mix data across two tenants:

```text
T1  Tab shows north, sends GET /reports (slow request).
T2  User selects south, UI clears north list.
T3  south's GET /reports returns, UI displays south.
T4  north's older GET /reports finishes later, UI overwrites south screen.
```

This is typically a **client state isolation** bug that can surface data granted for another tenant inside an unintended UI context. It **does not replace** backend protection, yet can trick the user into modifying the wrong data if subsequent actions use IDs from the stale screen.

Mitigations:

1. Key client caches/queries by **verified tenant** alongside subject, resource, filters, and conditions affecting permissions.
2. Upon tenant switch, reset selections, draft forms, pagination, report state, and previous tenant display data; cancel in-flight requests where possible.
3. Tag requests with a context generation/version; when a response arrives, **render only if the version/tenant still matches**. Cancellation alone does not guarantee an already-returned response will not render.
4. Do not store private data in global stores or `localStorage` shared across tenants without partitioning/clearing per policy.
5. Use HTTP/CDN caching carefully: authorization/tenant-dependent responses must not get public cache keys keyed solely on `/reports`.

### Server-side permission and object caches

| Cache | Keys/scope to consider | Risk if omitted |
|---|---|---|
| Role/membership | Subject ID, tenant ID, entitlement revision | Using north's `editor` role in south |
| Resource metadata | Tenant, type, canonical resource ID, version | Returning object with same ID from another tenant |
| Authorization decision | Subject, tenant, action, resource, policy version, dependent context/ACLs | Reusing old `Permit` across switch or revocation |
| Session context | Session ID, active tenant, context version, expiry | Request using mutated context unknowingly |
| API response | Tenant/subject and relevant filters/field permissions | Data leak in cache/CDN or another tab |

Adding only tenant to the cache key **is insufficient** when roles, ACLs, session assurance, or classifications change; TTL/invalidation must match revocation SLAs. Never use a cached `Permit` from the old tenant as a fallback if the new tenant's PIP times out.

## 12. Tenant context across auxiliary execution paths

Tenant switching affects more than ordinary REST requests. A complete system also has workers, WebSockets, GraphQL, file storage, search, and analytical reporting.

### 12.1. Background jobs and queues

Suppose An is in `north` and starts an export job, then immediately switches to `south`. If the worker at runtime reads a mutable `session.activeTenantId` instead of the tenant verified at job creation, it could export `south` data under `north` permissions or vice versa.

Jobs must carry **verified scoped context** and appropriate expiration, for example:

```json
{
  "jobId": "job_opaque_103",
  "requestedBy": "an",
  "tenantId": "north",
  "action": "report:export",
  "resourceScope": "authorized-report-selection-reference",
  "policyVersion": "report-export-v5",
  "requestedAt": "2026-11-28T09:00:00Z",
  "status": "queued"
}
```

`tenantId` on the job is **written by the server after verification**, not a client-declared string. When the worker executes, it needs an appropriate mechanism to **re-verify export permission, membership, and objects**, or an explicitly issued short-lived policy grant/snapshot. Never execute jobs under service account privileges while skipping user scope. Switching active tenant after job creation **does not automatically change the job's tenant**; cancelling prior jobs upon switching is a separate policy requiring enforcement and testing.

### 12.2. WebSockets, SSE, and subscriptions

A WebSocket connection may open in `north`, then the user switches the UI to `south`. Define:

- **Tenant-bound connections:** `north` subscriptions continue or terminate per policy, yet never automatically shift to receiving `south` events without re-verification.
- **Re-subscribing to new tenant:** server checks membership, per-topic/object permissions, and session conditions. Never accept `{"subscribeTenant":"south"}` as proof.
- **Revoked permissions:** the system needs mechanisms to refresh permissions, re-checking on subscribe and/or event emission per freshness SLAs.
- **Pub/sub caches/topics:** event keys must bind tenant and resource; never broadcast on one global topic and let the client filter data.

### 12.3. GraphQL, batch, and nested routes

A GraphQL query may request multiple resources:

```graphql
query {
  report(id: "N-101") { id title }
  recentReports { id title }
}
```

If the request is bound to `south`, all resolvers must share the request's **verified tenant context** and evaluate object-level rules per resource. Never let the root resolver use `south` while a nested resolver calls a service with all-tenant privileges and returns `north` reports.

With batch `POST /reports/bulk-update`, every ID must belong to the authorized tenant and satisfy per-object policy; never check only the first ID. Paths like `/folders/:id/reports/:reportId` must confirm the report genuinely belongs to the folder and verified tenant.

### 12.4. File storage and signed URLs

Never infer tenant from an arbitrary filename or client-passed storage path. When generating download links, the API must verify the caller has permission on the **file/job in the specific tenant**, and that the file belongs to the right resource/owner or ACL. Signed URLs can remain valid until expiration even after the user switched tenants or lost permissions; if immediate revocation is required, implement URL/object verification or revocation mechanisms rather than merely updating the session.

### 12.5. Search indices, analytics, and aggregated data

`search`, `count`, `dashboard`, and `export all` results must also filter by tenant and object. Even if responses omit report bodies, counts, topic names, or summary statistics of another tenant can still leak. Search indices may store records from multiple tenants; queries need tenant filters from trusted context, exposing only policy-permitted fields and search facets.

## 13. Tokens, sessions, CSRF, and switch context

### Tenant in access tokens

Suppose an access token is signed with `tenant_id=north`. When the UI selects `south`, **you cannot rewrite token claims yourself**. Use a mechanism supported by the authentication system:

1. Client requests a tenant switch via a server/IdP-managed flow.
2. Server/authority verifies membership and policy of the target tenant.
3. If allowed, issue a **suitably scoped** token/credential for the target tenant or switch to a defined per-request model.
4. API verifies signature, issuer, audience, expiration, token type, and tenant binding before processing.
5. Role/permission tokens must have clear semantics around tenant, freshness, and revocation; never carry old-tenant entitlements into the new tenant.

A valid token can still hold **stale** memberships/roles. When rapid revocation is required, use appropriate token lifetimes, introspection, versioning, or invalidation. Never use the `tenant_id` claim as proof that a resource belongs to that tenant — `resource.tenantId` must still be verified from the resource source.

### Cookie sessions and CSRF

With cookie authentication, `POST /session/active-tenant` mutates state. Apply framework-appropriate **CSRF** defenses, verify origin/referer where applicable, use `Secure`, `HttpOnly`, and appropriate `SameSite` cookies, and enforce session timeouts. **GET** requests meant just for tenant selection must not mutate session state.

Rotating the session ID after sensitive operations can be an added defense depending on the model; in particular, prevent session fixation at login. Never switch tenants by issuing a new cookie for a different account without re-binding identity, or using client-supplied session IDs.

### Step-up for target tenant

One tenant may enforce stronger MFA policies than another. If switching from `north` to `south` requires step-up, the PEP must issue a **real challenge** bound to subject, session, and target tenant. Once the challenge succeeds, the server **re-reads membership/tenant status and decides the switch**; never treat an MFA callback as a permanent Permit. If the user is not a member of `south`, avoid prompting for MFA only to reveal lack of access afterward in an information-leaking way.

### Logout, revocation, and session state

When a subject is locked or membership in the current tenant is revoked, subsequent operations must be blocked **even if the session's `activeTenantId` still holds the old ID**. Do not wait for the user to switch tenants before checking. If the user loses `south` membership while in `south`, the system may ask them to select another tenant, yet must never silently fall back to `north` and execute the old request under the new context. Denied requests must leave objects/actions untouched with zero side effects.

## 14. Common mistakes during tenant switching

| Mistake | Consequence | Prevention |
|---|---|---|
| Client sets `X-Tenant: other` and gets served | Bypasses membership, cross-tenant read/write | Resolve candidate tenant; check membership and token/session binding |
| Merging roles across all tenants | `admin` role in north becomes admin in south | Fetch entitlements by `(subject, tenant)` and action/resource |
| Using report ID without tenant predicate | BOLA/IDOR when IDs collide or are guessed | Query `WHERE id AND tenant_id`, check ACL |
| Session-wide tenant changes mid-request | Checks north, writes south or display error | Immutable request context, version/conditional writes |
| Two tabs share state without handling late responses | North data renders inside south UI | Reset state, tenant-scoped caches, context generation |
| Cache key uses only `userId` or `reportId` | Serves another tenant's permissions/data | Scope caches by tenant, resource, policy, entitlement |
| Connection pool retains old `current_tenant` | New tenant's query uses stale DB context | Set RLS context per transaction and test pool reuse |
| Worker reads new active tenant instead of job's tenant | Exports/modifies wrong tenant's data | Immutable job scope, reauthorize at execution |
| All WebSocket topics share `reports` | Events from multiple tenants mix | Tenant-scoped topics and subscription checks |
| UI hides tenants the user lacks | API still allows tenant access via URL | Server-side authorization, never rely on menus |
| Platform admin bypasses all policies by default | Leaks data unrelated to task | Scoped admin permissions, approvals, audits |
| Membership PIP times out and falls back to prior tenant's role | Fail open on missing data | Without Permit, do not execute |
| Using body tenant to write new object | Mass assignment on `tenantId` field | Take tenant from trusted request context |
| Reporting switch success before session commit | Client/backend out of sync | Return success only after CAS/transaction commits |

### A "confused deputy" scenario

Service A receives `tenantId=south` from the frontend and calls service B using full-privilege credentials. If B only checks "service A is authenticated" without verifying end subject/tenant/resource, A becomes a **confused deputy**: technical service privileges are abused to cross tenant boundaries.

Service-to-service designs must pass **verified authorization context or scoped tokens**, ensuring B also enforces required policies on subject, tenant, and action. Never rely solely on internal network origin or service name to grant access across all tenants.

## 15. Auditing, operations, and policy changes

A tenant switch is a context-changing event affecting subsequent operations. Audits should distinguish:

- **Switch attempted:** subject/session, requested target tenant, current tenant if permitted to log, timestamp, reason code.
- **Switch denied/step-up:** due to missing membership, invalid session, suspended tenant, required assurance, or PIP error; avoid disclosing sensitive metadata to clients.
- **Switch committed:** before/after tenant, before/after context version, and actual commit result.
- **Data action:** every read/write request still logs verified tenant, action, canonical resource ID/type, policy version, decision, and business outcome.
- **Background action/download:** which tenant the job/file was created in, when permissions were evaluated, who downloaded, and outcome.

Never log bearer tokens, cookies, MFA secrets, unnecessary internal tenant details, or full customer data payloads. For sensitive tenant IDs, apply log read-access restrictions.

Track metrics such as rejected switch counts, session/path/token tenant mismatches, membership source unavailability, cross-tenant cache contamination in tests, missing RLS context, and queries returning out-of-tenant objects. These signals detect regressions when adding features or changing policies.

### Role and membership changes

When a user is removed from a tenant, downgraded in role, a tenant is suspended, or policy permissions change, **do not update only the UI tenant menu**. Data decisions, subscriptions, workers, access tokens, and caches must adhere to permission revocation SLAs. A stale session with `activeTenantId=south` does not keep permissions alive forever in south.

When migrating a tenant to another shard/database, preserve the server-verified tenant→data store map. Never let clients pick connection strings, schemas, or shards arbitrarily via tenant ID. RLS, ACLs, unique constraints, and identifier mappings must be verified throughout migration.

## 16. Tenant switching test matrix

Suppose An is `editor` in `north`, `viewer` in `south`, and has no membership in `east`. Tenant `paused` is suspended. Some north/south reports share identical numeric IDs; for private reports, only owners/valid ACLs may read. The system uses **server session active tenant** with `contextVersion` and a database pool.

| ID | Scenario | Expected outcome |
|---|---|---|
| T01 | An switches `north → south`, south membership active | Switch succeeds, context version increments |
| T02 | An switches to `east` with no membership | Denied, session retains prior tenant |
| T03 | An switches to `paused` (suspended) | Denied despite previous membership |
| T04 | South membership is `pending` or `removed` | Denied, not treated as active |
| T05 | Client sends malformed/wrong-type tenant ID | Validation failure, session unchanged |
| T06 | Session revoked/expired, client sends switch | Denied, session not updated |
| T07 | Client sends `role=admin` with `tenantId=south` | Session roles/permissions unaffected by client |
| T08 | An reads permitted south report post-switch | Only south data per object policy |
| T09 | An tries updating south report using north's editor role | Denied because only viewer in south |
| T10 | An has south read rights yet tries reading north report by ID | Denied, no north metadata/records leaked |
| T11 | Two tenants share report ID `42` | Never returns wrong record due to missing tenant predicate/cache key |
| T12 | User has south viewer role yet report is Bob's private south report | Object-level still blocks |
| T13 | Concurrent switches `north→south` and `north→north` | CAS/version catches conflict; no blind overwrite |
| T14 | Tab A sends slow GET north, tab B switches to south | North response never overwrites south UI; server never mixes queries |
| T15 | North update starts before switch, finishes after switch | Obeys request context/revision policy; never writes south by mistake |
| T16 | Client changes `X-Tenant-Id` or URL while token stays bound to north | Rejected if binding disallows override; no privilege escalation |
| T17 | South token unsigned/wrong audience/expired | Does not become trusted context |
| T18 | North membership revoked while session stays active in north | Subsequent requests blocked per freshness SLA |
| T19 | South editor role revoked yet cache holds `Permit` | Never reuses stale decision violating SLA |
| T20 | Membership PIP times out during switch | Does not switch tenant; returns safe error |
| T21 | Resource/classification PIP fails on post-switch request | Fail closed; never emits guessed-permission data |
| T22 | Client sends `tenantId=north` in POST create under south context | Server never creates north record from body value |
| T23 | DB RLS context missing or reused from prior connection | Zero out-of-tenant rows; transaction resets properly |
| T24 | Export job created in north, UI switches to south before worker runs | Worker uses verified north job/scope, rechecks per policy |
| T25 | WebSocket subscribed to north before switching to south | Does not auto-emit out-of-scope south/north events |
| T26 | Downloading job file from another tenant with known job ID | Denied per job/file and tenant permissions |
| T27 | GraphQL nested resolvers, search/count/analytics post-switch | Returns zero out-of-tenant data/metadata |
| T28 | Switch via cookie session lacking valid CSRF token | Mutation rejected per CSRF mechanism |
| T29 | South tenant requires fresh MFA, An has not stepped up | Requests extra auth; does not commit context |
| T30 | Step-up completes yet south membership revoked before retry | Re-evaluates and denies switch |

**Testing only HTTP status is not enough.** For the cases above, check real outcomes:

1. **Session store**: did tenant, version, and session/identity retain the right state before/after failed switches?
2. **Database**: were unauthorized tenant reports read, updated, or created; do queries truly include tenant predicates?
3. **UI/cache**: did old tenant data appear after switching or after late responses arrived?
4. **Workers/events**: did files, jobs, WebSockets, GraphQL, and analytics stay within the right scope?
5. **Audit**: did logs distinguish switch requests, commits, Denies, and resource actions?

### TypeScript unit tests for controlled switching

The examples below use interfaces from Section 8; `expect` assumes Jest/Vitest and illustrates decision conditions only. Integration tests must use a real session store/DB/PIP.

```ts
const NOW = 1_800_000_000_000;

const baseSession: TrustedSession = {
  id: "sess-1", subjectId: "an", subjectActive: true,
  valid: true, revoked: false,
  expiresAtMs: NOW + 60 * 60_000,
  activeTenantId: "north", contextVersion: 3,
  mfaVerifiedAtMs: NOW - 60_000,
};
const identity: VerifiedIdentity = {
  subjectId: "an", sessionId: "sess-1",
};
const tenant: TenantFacts = {
  id: "south", state: "active", requiresRecentMfaToSwitch: false,
};
const membership: MembershipFacts = {
  subjectId: "an", tenantId: "south", state: "active",
  roles: ["viewer"], revision: 4,
};

function testPip(overrides: {
  session?: TrustedSession | null;
  tenant?: TenantFacts | null;
  membership?: MembershipFacts | null;
} = {}): TenantPip {
  return {
    getSession: async () =>
      Object.prototype.hasOwnProperty.call(overrides, "session")
        ? overrides.session ?? null : baseSession,
    getTenant: async () =>
      Object.prototype.hasOwnProperty.call(overrides, "tenant")
        ? overrides.tenant ?? null : tenant,
    getMembership: async () =>
      Object.prototype.hasOwnProperty.call(overrides, "membership")
        ? overrides.membership ?? null : membership,
  };
}

let commits = 0;
const store: SessionStore = {
  compareAndSetTenant: async input => {
    commits++;
    expect(input.expectedContextVersion).toBe(3);
    expect(input.nextTenantId).toBe("south");
    return { ok: true, newContextVersion: 4 };
  },
};

const success = await switchActiveTenant(
  identity, "south", testPip(), store, NOW,
);
expect(success).toEqual({
  effect: "Switched", tenantId: "south", contextVersion: 4,
});
expect(commits).toBe(1);

const noMember = await switchActiveTenant(
  identity, "south", testPip({ membership: null }), store, NOW,
);
expect(noMember.effect).toBe("Deny");
expect(commits).toBe(1);

const badTenant = await switchActiveTenant(
  identity, "south", testPip({
    tenant: { ...tenant, state: "suspended" },
  }), store, NOW,
);
expect(badTenant.effect).toBe("Deny");
expect(commits).toBe(1);

const needMfa = await switchActiveTenant(
  identity, "south", testPip({
    tenant: { ...tenant, requiresRecentMfaToSwitch: true },
    session: { ...baseSession, mfaVerifiedAtMs: NOW - 10 * 60_000 },
  }), store, NOW,
);
expect(needMfa.effect).toBe("StepUpRequired");
expect(commits).toBe(1);

const revoked = await switchActiveTenant(
  identity, "south", testPip({
    session: { ...baseSession, revoked: true },
  }), store, NOW,
);
expect(revoked.effect).toBe("Deny");
expect(commits).toBe(1);
```

These unit tests prove certain denials **never invoke store commits**, yet do not test atomic CAS or real session updates. For concurrency tests, use a store performing real version comparisons, fire two concurrent switch requests, and assert only the matching `expectedContextVersion` commits.

### Integration test for RLS connection pooling

In a test environment with **at least two tenants containing similar data**, repeatedly run `north` then `south` transactions across a small connection pool. Verify that queries without tenant context return **0 records**, `south` queries never return `north` records, and connections reused after commit/rollback retain no stale `app.current_tenant`. Also test with a DB role lacking `BYPASSRLS` and policies active on all relevant tables. This test targets bugs that appear only under high traffic and connection reuse.

## 17. Case study: Two tabs, two tenants, and an export job

An invoicing app has two tenants `alpha` and `beta`. User Hoa is `billing_admin` in `alpha`, yet only `viewer` in `beta`. Both tenants have an invoice with ID `INV-42` (ID unique only within a tenant).

The app stores `activeTenantId` in the server session, uses a React Query cache with key `["invoices"]`, and exposes APIs:

```http
POST  /session/active-tenant
GET   /invoices/:id
PATCH /invoices/:id
POST  /invoices/export
GET   /exports/:jobId/download
```

Timeline:

1. Tab A is in `alpha`, sends `GET /invoices/INV-42` over a slow network.
2. Tab B switches the session to `beta` and begins browsing the list.
3. Tab A receives the old `alpha` response, and the user clicks edit invoice.
4. An export job created in `alpha` is queued for a worker; post-switch, the worker reads current `session.activeTenantId`.
5. At this moment Hoa also tries sending `PATCH /invoices/INV-42` with body `{"tenantId":"alpha","status":"paid"}` under `beta` context.

**Questions:**

1. Where can tenants mix across the API, client cache, jobs, and database? Distinguish UI bugs from authorization vulnerabilities.
2. How should invoice `INV-42` be resolved so records between alpha and beta never collide?
3. At the edit step, which conditions must the backend check beyond `billing_admin`? May it trust `tenantId` from the body?
4. When using session-wide tenant, how should tab A behave when context version changes? What changes when using per-request tenant?
5. Which tenant and permission info should the export job carry? Should switching to beta turn the alpha job into beta or cancel it?
6. If the DB uses RLS via `app.current_tenant`, how would you design transactions and test connection reuse?
7. Write at least eight negative test cases and two positive cases checking responses, database, cache, jobs, and audit.

**Hints:** Protect tenant at every layer; canonical object keys must account for tenant. Cache key `["invoices"]` is insufficient; stale responses must check generation before rendering. Update requests must take the verified tenant for that exact request, check roles **in beta**, object owner/ACL/state, and execute conditional writes. The alpha job needs its own scope, never querying the session's mutable active tenant at runtime. RLS local tenant context must be set inside transactions; never rely on leftover connection values.

## 18. Implementation checklist and key takeaway

Before releasing tenant switching, confirm:

1. **Identity is authenticated** and target tenant is a verified selection; never trust client-declared roles, permissions, or memberships.
2. **Membership and tenant status** are loaded from an authoritative source, active, matching subject, sufficiently fresh, and meeting policy/assurance.
3. **Clear context model:** server session, tenant-bound token, or per-request tenant; never mix incompatible sources.
4. **Controlled mutations:** safe state changes, session version/condition checks, appropriate CSRF, returning success only after commit.
5. **Stable request context:** never read a mutable tenant variable separately for checks and writes; define behavior when switching mid-request.
6. **Per-tenant permissions:** roles/ACLs from the old tenant never leak to the new tenant; membership does not replace object or field permissions.
7. **Scoped data and SQL:** read/list/create/update/delete, joins, batches, search, exports, storage, and RLS all use verified tenant.
8. **Pools/caches never mix tenants:** RLS context is transaction-local; client/server cache keys and invalidations have full scope.
9. **Jobs and subscriptions carry their own context:** never use the session's mutable active tenant to determine a running worker's scope.
10. **Revocation and errors are deny-safe:** session/role/membership changes, PIP timeouts, Indeterminate policies, or resource mismatches never produce default `Permit`.
11. **Both switches and data operations are audited:** log real commit results, policy version, context version, tenant, and action with minimal data.
12. **Two-tenant cross-testing exists:** multiple tabs, slow requests, stale tokens, duplicate IDs, DB pool reuse, files/jobs, and auxiliary access paths.

**Key takeaway:** **Tenant switching is a verified change of context, not a change of identity or a grant of extra permissions.** On every request, the PEP/PDP must evaluate subject, action, resource, and context within the **valid current tenant**, with roles/permissions, objects, and data fields restricted to the right scope. Tenants from URLs/bodies/headers must never determine permissions on their own; session versions, caches, queries, RLS, background tasks, and file downloads require the same boundary. Whenever tenant/membership/permission or required facts cannot be confirmed, default to safe denial. That way, switching between organizations never compromises data isolation.
