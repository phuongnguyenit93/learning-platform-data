# Tenant admin

## Learning objectives

After this lesson, learners will be able to:

1. Explain that a **tenant admin** is an administrator whose permissions are **restricted to a single tenant**, distinguishing them from a **platform admin**, **tenant owner**, ordinary user, and service principal.
2. Identify which actions a tenant admin may manage (members, roles, certain settings, audit reports) and which actions require separate permissions or approvals; avoid confusing a role name with system-wide privileges.
3. Design **subject – action – resource – context** decisions combining RBAC, ABAC, ACLs, and tenant scope, especially when granting/revoking roles, inviting users, or switching tenants.
4. Prevent **cross-tenant access**, privilege escalation via grants, self-promotion, ownership changes, tenant ID spoofing, and authentication bypasses in backends/workers.
5. Implement server-side authorization via PEP/PDP, auditing, consistency controls, and testing of real-world tenant-isolation vulnerabilities.

## 1. Who is a tenant admin?

In a **multi-tenant** system, each tenant typically represents a customer, organization, or workspace with its own data and governance. A **tenant admin** is a principal granted permission by an organization to manage certain functions **within a specific tenant**.

Example of a document-management SaaS with two tenants:

```text
Tenant North                         Tenant South
-----------------------------        ----------------------------
Lan: tenant_admin                    Hoa: tenant_admin
Minh: editor                         Binh: editor
Documents: N-D42, N-D43              Documents: S-D21, S-D22
North policies/staff                 South policies/staff
```

Lan may be authorized to manage memberships, roles, or settings in **North**, yet that **does not automatically grant** permission to administer South. Likewise, Hoa holding admin rights in South does not by default permit reading North's documents, invoices, or member details.

Key point: **`tenant_admin` is a scoped role**. It is an input fact to authorization, **not an `isSuperuser=true` flag used to bypass all checks**.

A person can simultaneously be a tenant admin in North and a viewer in South. Permissions are determined separately per `(principal, tenant, role, duration)` relationship.

## 2. Distinguishing tenant admin, tenant owner, and platform admin

| Subject / role | Typical scope | Illustrative capabilities | Not automatically permitted |
| --- | --- | --- | --- |
| **Tenant member** | One tenant | Read/edit resources per RBAC and ACL | Manage other people's roles |
| **Tenant admin** | **Only the assigned tenant** | Manage members, assign roles within allowed set, edit routine configs | Enter other tenants; assign platform roles; bypass sensitive data ACLs |
| **Tenant owner** | Owned tenant | Highest administrative rights *within tenant* and certain transfer workflows | Modify platform policies or other tenants' data |
| **Platform admin** | Infrastructure/platform-wide per dedicated policy | Operate services, incidents, billing/platform configuration | Automatically read customer data without workflow/consent |
| **Support operator** | Approved support scope | Assist tenant with valid ticket, scope, and expiration | Act as unlimited tenant admin |
| **Service principal** | Specific workload, action, and tenant | Run separately authorized jobs | Use human admin roles or bypass initiator's permissions |

These roles are **illustrative design models**; a product need not include all of them. Tenant owner may be a distinct role or an ownership state; if present, it must be protected against accidental deletion, losing the last owner, or unauthorized owner replacement.

**Platform admin does not mean permission to open all tenant content.** Incident handling and reading customer data are distinct capabilities; when support access is needed, design **break-glass/JIT, approvals, scope limits, expiration, and auditing** rather than defaulting to bypasses.

## 3. Where must tenant context be verified?

Request:

```http
PATCH /tenants/North/members/M42/role HTTP/1.1
Authorization: Bearer <token>
Content-Type: application/json

{"role":"editor"}
```

These values carry different meanings:

- **Actor (`subjectId`)**: must come from a verified session/token, not from `body.actorId`.
- **Target tenant (`North`)**: client's **choice of where to operate**, not proof that the actor administers North.
- **Target member (`M42`)**: selector that must be loaded using **membership ID + tenant ID**, avoiding BOLA/IDOR.
- **New role (`editor`)**: a requested permission change, **not automatically granted** merely because the body is valid.
- **Tenant admin relationship**: must come from an authoritative membership/grant store, bound to the exact subject + tenant and still active.
- **Tenant and recipient status**: must come from the tenant/membership/account store, not declared by the caller.

A request with `tenantId=North` in the path and `tenantId=North` in the body **does not prove** North privileges. The server must verify that the actor holds the grant in North and that the target resource genuinely belongs to North.

### Tenant selection vs. tenant permission

When a user selects a tenant in the UI, it may change their working context, yet **does not automatically change role assignments**:

```text
Lan:
  membership North = tenant_admin, active
  membership South = viewer, active

Current UI tenant = North
PATCH /tenants/South/members/M9/role
  -> must evaluate Lan's role in South (viewer)
  -> DENY, must not borrow North's tenant_admin
```

Avoid a global `session.isAdmin` variable untied to tenant. If the system uses **role activation**, switching tenants must re-evaluate active roles in the session/context for the right scope; North assignments never become active roles in South.

## 4. What can a tenant admin do? Defining explicit actions

Avoid a vague `admin:all` permission covering every operation. Define actions by business capability:

| Action | Illustrative permission | Additional conditions |
| --- | --- | --- |
| View member list | `tenant:member:list` | Admin role in tenant; omit over-privileged sensitive fields |
| Invite member | `tenant:member:invite` | Only invitable roles, email/domain policy, quota, and expiry |
| Change member role | `tenant:member:role:set` | Target role within delegated set; no self-promotion |
| Remove member | `tenant:member:remove` | Cannot remove owner/last admin; prevent leaving tenant unmanaged |
| Update routine settings | `tenant:settings:update` | Allowed fields only; SSO/security settings require separate policy |
| View tenant audit | `tenant:audit:read` | Only logs of the right tenant and permitted fields |
| Export all tenant data | `tenant:data:export` | Dedicated permission, step-up, approval/DLP depending on risk |
| Transfer owner | `tenant:ownership:transfer` | Special workflow, recipient verification, approval |
| Manage system policies | `platform:policy:publish` | **Not part of `tenant_admin`**; requires dedicated platform principal |
| Delete tenant | `tenant:delete` | Special privilege, confirmation/approval, accidental-deletion protection |

**Separate "holding an admin role" from "holding special permissions."** For example, even though Lan manages North members, Lan does not automatically get to export payroll data, read private documents, or delete the tenant. Those permissions may require secondary roles, object ACLs, ABAC, and separate approvals.

Manage the **role → permission catalog** via a versioned, audited PAP with revocation rules; do not let APIs alter role catalogs solely on `tenant_admin` unless the product intentionally supports custom roles with safeguards.

## 5. Tenant isolation boundaries at each layer

```mermaid
flowchart TD
    C[Client selects tenant/action/member ID] --> G[Gateway / API PEP]
    G --> AUTHN[Session/IdP: authenticate actor]
    G --> PIP[PIP: actor's per-tenant membership]
    G --> DB[(DB: tenant + target member)]
    AUTHN --> FACTS[Trusted facts]
    PIP --> FACTS
    DB --> FACTS
    G --> FACTS
    FACTS --> PDP[PDP: action + tenant + target + context]
    PDP --> DEC{Final PERMIT?}
    DEC -->|No| DENY[No unauthorized write/read; audit]
    DEC -->|Yes| TX[PEP transaction + scoped update]
    TX --> CHECK[Guard: tenant, version, grant, and status]
    CHECK --> OUT[Commit outcome + audit/outbox]
```

| Layer | Required protection | Do not assume |
| --- | --- | --- |
| **Gateway/API** | Request auth, route/action, rate limits, input schema | Authenticated means tenant admin |
| **Service/PEP** | Check actor + action + tenant + target member/object | A role named admin is global |
| **PDP** | Decide via RBAC, ABAC, role grant ceiling, owner/ACL | Client-declared `tenantId` is trustworthy |
| **DB** | Query/update `WHERE tenant_id = ...`; composite keys/RLS if appropriate | Global UUIDs automatically prevent cross-tenant access |
| **Queue/worker** | Server-created job record, workload identity, tenant/action scope, revalidation | A service inside a VPC can perform any function |
| **Cache/search/storage** | Partition/cache keys by tenant and permissions; restrict URLs/objects | Data filtered in UI means all exports are safe |
| **Audit/observability** | Include actor, tenant, action, target, policy version, and outcome | Logs can never disclose another tenant |

**Tenant isolation is not a single check.** Checking admin permissions in the API while forgetting a tenant filter in the DB can still modify a South membership; having a tenant filter in the DB while the PDP lets an admin self-grant `platform_admin` still allows privilege escalation.

## 6. Tenant admin role must bind to exact scope and duration

A minimal binding:

```text
membership:
  subjectId = user:lan
  tenantId = North
  role = tenant_admin
  active = true
  expiresAtMs = ...
  grantVersion = 12

request:
  subjectId = user:lan (authenticated)
  tenantId = North (selected)
  action = tenant:member:role:set (mapped by handler)
  target = member:M42@North (loaded by DB)
```

**Invariant:** Only when the actor holds an active membership/grant for the **target tenant** and matching permission may the PDP return `PERMIT`. If the actor is locked, the tenant is suspended, the grant is expired, the role is disabled, or active role belongs to another tenant, deny per policy.

**Role hierarchy:** if `tenant_owner` inherits tenant admin permissions, clearly define inheritance scope, deny resolution, and effective policy. Never let `tenant_admin@North` "inherit" from `platform_admin` in a way that accidentally grants cross-tenant rights, or vice versa.

**Caching:** `isTenantAdmin(userId)` is an under-scoped cache key. At minimum bind principal, tenant, action, version/expiry, and relevant facts. If policy requires immediate revocation, cache TTL alone cannot replace invalidation/authorization epochs.

## 7. Preventing privilege escalation via role assignment

`tenant:member:role:set` is particularly sensitive because it alters **another user's permissions** and can turn an ordinary user into an admin.

A safe delegated permission model:

- `tenant_admin` in the example is allowed to switch ordinary members **in that tenant** **between `viewer` and `editor`**.
- Must not grant `tenant_admin`, `tenant_owner`, `platform_admin`, or any role outside the policy-defined **grant ceiling**.
- Must not alter **their own**, the owner's, a platform principal's, or another admin's role via the ordinary member endpoint.
- Appointing a new tenant admin or transferring ownership goes through a **separate workflow** with approval, recent MFA, audit, and remaining-admin count checks.
- Must not transfer North's `editor` role into South's `editor` role through a request relying on a North grant.

The **grant ceiling** must be governed by the PDP/PAP and enforced server-side. It can depend on the admin's role, tenant scope, organizational unit, recipient, current role, approval requirements, and expiration.

| Attempt | Result |
| --- | --- |
| Lan (North admin) changes Minh from viewer → editor in North | May `PERMIT` if policy and state are valid |
| Lan (North admin) changes Minh to `tenant_admin` North | `DENY` via ordinary role-set endpoint |
| Lan (North admin) changes Lan herself to `tenant_owner` | `DENY`, no self-escalation |
| Lan (North admin) edits Binh's role in South | `DENY` due to tenant mismatch |
| Lan (North admin) submits `platform_admin` | `DENY`, role outside grant ceiling |
| Hoa (South admin) attempts to change North's owner | `DENY`, even with MFA |

Merely **hiding role options** in a UI dropdown is insufficient. Attackers can call PATCH directly, tamper with the body, or use SDKs/gRPC. Role-grant permissions must be checked identically at the service/PEP.

## 8. Invite, remove, and owner transfer are separate workflows

### 8.1. Inviting members

`POST /tenants/North/invitations` may carry an email and proposed role. The server must:

1. Verify the actor holds `tenant:member:invite` in North.
2. Check that the proposed role is within the allowed set, plus email/domain/seat/quota and tenant policies.
3. Issue an invitation **valid only for North**, binding role, recipient, expiration, and status.
4. On acceptance, verify the recipient and invitation; **re-check** necessary rules before creating the membership.
5. Audit create/accept/revoke; prevent using an invite token for another tenant or reusing an expired one.

An **invitation token** can be a signed/unguessable scoped capability; it is a separate model requiring signature, expiry, audience, and acceptance checks, not proof that the user is a tenant admin.

### 8.2. Removing members

Never allow any admin to remove the **tenant owner** or the **last admin**, leaving the tenant unmanageable. Check business rules before writing; guard with transactions/constraints so two concurrent requests cannot delete the last admin simultaneously.

### 8.3. Ownership transfer

Ownership transfer typically requires a separate action, fresh MFA, recipient acceptance, notifications, and auditing; it may require two-party confirmation. Do not let clients PATCH `tenant.ownerUserId` in a generic settings endpoint.

### 8.4. JIT and break-glass

For support/operators, support permissions should have scope/ticket/tenant/time bounds and an approved reason; never use a permanent `global_admin` role able to view all tenants without auditing. Upon expiration, permissions must cease taking effect in both APIs and workers.

## 9. Tenant admin and permissions on tenant data

Being admin of a tenant **does not automatically** permit viewing every object or field in the tenant:

| Resource/action | Required conditions |
| --- | --- |
| View member list | `tenant:member:list` permission, appropriate field projection |
| Read Minh's private document | `document:read` and owner/ACL/ABAC or explicit admin override policy |
| View payroll/PII | Dedicated field-level permission, valid purpose, and context conditions |
| Approve self-created invoice | Requires SoD/object policy; tenant admin role does not bypass |
| Export all data | Separate `tenant:data:export` action, tenant/field/object scope, audit/DLP |
| Delete data/tenant | Privileged workflow with dedicated conditions and waiting period |

This preserves **least privilege**: admins managing members/settings do not automatically become readers of all internal data. If a product chooses to let tenant admins override certain ACLs, **define the exact action, resource type, conditions, audit, and tests**, rather than a generic `if admin then true`.

**Field-level:** a members endpoint may let an admin view `displayName`, `workEmail`, and per-tenant roles, yet must not reveal passwords, tokens, MFA secrets, billing accounts, or sensitive HR records. A user belonging to a tenant does not mean their entire global profile is visible.

## 10. TypeScript: modeling member role change decisions

Illustrative secure policy for endpoint:

```http
PATCH /tenants/North/members/M42/role
Content-Type: application/json

{"role":"editor"}
```

**Example invariants:**

- Actor holds an active `tenant_admin` membership in the target tenant.
- Tenant and actor account are active; authenticated session belongs to actor.
- Target membership exists **in the same tenant**, is active, and its current role is `viewer`/`editor`.
- New role can only be `viewer`/`editor`; cannot change own role.
- Cannot alter owner/admin or grant platform roles; role-change permission is computed on the server, not taken from the body.
- Sensitive policies may require recent MFA, grant expiration, and membership version.

### 10.1. Types and verified facts

```ts
type TenantRole =
  | "viewer"
  | "editor"
  | "tenant_admin"
  | "tenant_owner";
type Effect = "PERMIT" | "DENY";

type Subject = {
  id: string;
  active: boolean;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
  version: number;
};
type Membership = {
  id: string;
  subjectId: string;
  tenantId: string;
  role: TenantRole;
  active: boolean;
  expiresAtMs: number;
  version: number;
};
type Context = {
  verifiedSubjectId: string;
  tenantId: string;
  action: string;
  nowMs: number;
  verifiedMfaAtMs: number | null;
};
type RoleChangeFacts = {
  subject: Subject | null;
  tenant: Tenant | null;
  actorMembership: Membership | null;
  targetMembership: Membership | null;
  requestedRole: unknown;
  context: Context | null;
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "tenant-role-management-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;

const decide = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

function isAssignableOrdinaryRole(role: unknown):
  role is "viewer" | "editor" {
  return role === "viewer" || role === "editor";
}
function isRecentMfa(ms: number | null, nowMs: number): boolean {
  return typeof ms === "number" &&
    Number.isSafeInteger(ms) &&
    ms >= 0 && ms <= nowMs &&
    nowMs - ms <= MFA_MAX_AGE_MS;
}
```

### 10.2. PDP for the role:set operation

```ts
function authorizeTenantRoleChange(f: RoleChangeFacts): Decision {
  const { subject, tenant, actorMembership: actor,
    targetMembership: target, requestedRole, context: c } = f;
  if (!c || c.action !== "tenant:member:role:set" ||
      typeof c.tenantId !== "string" || !c.tenantId ||
      !Number.isSafeInteger(c.nowMs) || c.nowMs < 0) {
    return decide("DENY", "INVALID_CONTEXT_OR_ACTION");
  }
  if (!subject || subject.active !== true ||
      typeof subject.id !== "string" || !subject.id ||
      subject.id !== c.verifiedSubjectId) {
    return decide("DENY", "INVALID_ACTOR");
  }
  if (!tenant || tenant.id !== c.tenantId ||
      tenant.status !== "active" ||
      !Number.isSafeInteger(tenant.version) ||
      tenant.version < 0) {
    return decide("DENY", "TENANT_NOT_ACTIVE_OR_MISMATCHED");
  }
  if (!actor || actor.active !== true ||
      actor.subjectId !== subject.id ||
      actor.tenantId !== tenant.id ||
      actor.role !== "tenant_admin" ||
      !Number.isSafeInteger(actor.expiresAtMs) ||
      actor.expiresAtMs <= c.nowMs ||
      !Number.isSafeInteger(actor.version) ||
      actor.version < 0) {
    return decide("DENY", "NO_TENANT_ADMIN_PERMISSION");
  }
  if (!target || target.active !== true ||
      typeof target.id !== "string" || !target.id ||
      typeof target.subjectId !== "string" || !target.subjectId ||
      target.tenantId !== tenant.id ||
      !Number.isSafeInteger(target.version) ||
      target.version < 0 ||
      !Number.isSafeInteger(target.expiresAtMs) ||
      target.expiresAtMs <= c.nowMs) {
    return decide("DENY", "INVALID_TARGET_MEMBERSHIP");
  }
  if (target.subjectId === subject.id) {
    return decide("DENY", "SELF_ROLE_CHANGE_FORBIDDEN");
  }
  if (!isAssignableOrdinaryRole(target.role) ||
      !isAssignableOrdinaryRole(requestedRole)) {
    return decide("DENY", "ROLE_OUTSIDE_DELEGATION_CEILING");
  }
  if (!isRecentMfa(c.verifiedMfaAtMs, c.nowMs)) {
    return decide("DENY", "RECENT_MFA_REQUIRED");
  }
  return decide("PERMIT", "SCOPED_ROLE_CHANGE_ALLOWED");
}
```

**Explanation:** This is a PDP for **one specific administrative action**, not a general permission suite. It refuses permission if the target belongs to another tenant, the actor is only an editor/viewer, the actor modifies their own role, or the requested role is tenant admin/owner/platform role. Managing `tenant_owner` through a separate workflow is **intentional design**, not an omission.

**Example limitations:** `RoleChangeFacts` represents **server/PIP/DB-verified facts**; TypeScript types do not validate runtime inputs. If the system uses **role activation**, add a check for the actor's active role in the right tenant/session. Policies may also require SoD, quotas, approvals, actor grant version, target's account status, and per-organization limits; never assume this `PERMIT` suffices for other functions.

## 11. PEP at the endpoint: verifying exact actor, tenant, and target

Example `PATCH /tenants/:tenantId/members/:memberId/role` endpoint:

```ts
// PSEUDOCODE: helpers, HTTP, and transactions must be implemented in production.
async function changeTenantMemberRole(request) {
  const session = await verifyUserSession(request);
  if (!session) return http(401);

  const path = parseTenantMemberPathStrict(request.params);
  const body = parseRoleChangeBodyStrict(request.body);
  if (!path.ok || !body.ok) return http(422);

  const { tenantId, memberId } = path.value;
  // Action from handler, never from request.body.action.
  const action = "tenant:member:role:set";

  try {
    return await db.transaction(async tx => {
      const nowMs = tx.trustedNowMs();
      const tenant = await tx.loadTenantForUpdate(tenantId);
      const actorMembership = await tx.loadMembershipForUpdate({
        subjectId: session.subjectId,
        tenantId,
      });
      // Target lookup must include both memberId and tenantId.
      const targetMembership = await tx.loadMemberForUpdate({
        membershipId: memberId,
        tenantId,
      });
      const active = await tx.loadAccountActive(session.subjectId);
      const mfaAt = await loadVerifiedMfaFromSession(session);

      const facts: RoleChangeFacts = {
        subject: { id: session.subjectId, active: active === true },
        tenant,
        actorMembership,
        targetMembership,
        requestedRole: body.value.role,
        context: {
          verifiedSubjectId: session.subjectId,
          tenantId, action, nowMs,
          verifiedMfaAtMs: mfaAt,
        },
      };
      const policy = authorizeTenantRoleChange(facts);
      if (policy.effect !== "PERMIT") {
        await tx.auditDeniedRoleChangeSafely({
          actorId: session.subjectId,
          tenantId,
          targetMembershipId: memberId,
          action, policy,
        });
        return http(403);
      }

      // PDP does not automatically narrow TypeScript types.
      // Explicit guard before using target and role in DB write.
      if (!targetMembership ||
          !isAssignableOrdinaryRole(body.value.role)) {
        return http(403);
      }

      // Only the policy-permitted role; never copy the entire body.
      const updated = await tx.updateMemberRoleScoped({
        membershipId: targetMembership.id,
        tenantId,
        expectedVersion: targetMembership.version,
        newRole: body.value.role,
        nextVersion: targetMembership.version + 1,
      });
      if (updated !== 1) {
        return http(409); // Conflict; never return success.
      }

      await tx.insertRoleChangeAuditAndOutbox({
        actorId: session.subjectId, tenantId,
        targetMembershipId: targetMembership.id,
        oldRole: targetMembership.role,
        newRole: body.value.role,
        policyVersion: policy.policyVersion,
      });
      return http(200, {
        memberId: targetMembership.id,
        role: body.value.role,
      });
    });
  } catch (error) {
    auditRoleChangeFailureSafely({ actorId: session.subjectId, error });
    return safeRoleChangeError(error); // 403/404/409/503 depending on error.
  }
}
```

**Not standalone:** Helpers must implement runtime validation, session/IdP verification, transactions, auditing, and error handling. `parseRoleChangeBodyStrict` accepts only the exact `role` field with the endpoint's allowed enum; it does not verify that the actor has permission.

**Transaction note:** In this example, locked actor/target/tenant queries and the decision sit inside the same transaction. To prevent stale permissions, **role revocation, tenant status change, and membership change** paths must follow compatible consistency protocols. If MFA, account, or permission stores live outside the transaction, check freshness/authorization epoch, revocation effective point, and synchronization. **Transactions alone do not protect data stored in external systems.**

**Auditing on DENY:** Writing denial events inside a transaction can roll back when the transaction aborts; real applications must ensure DENY/error audit events are persisted or dispatched via an appropriate safe mechanism even when no business write occurs. Never return detailed policy logs or target information to unauthorized callers.

**Atomicity:** Never return HTTP 200 if the role write fails or the transaction has not committed. In real execution, build/return the response after commit, avoiding external I/O or emitting events pre-commit. Publishing events via a **transactional outbox** separates emission intent from committed side effects.

## 12. Queries and data structures preventing cross-tenant updates

Even when `memberId` is a globally unique UUID, every operation must maintain tenant boundaries.

```sql
-- Load target membership within the right tenant, not by ID alone.
SELECT id, subject_id, tenant_id, role, active,
       expires_at, version
FROM tenant_memberships
WHERE id = :member_id
  AND tenant_id = :tenant_id
FOR UPDATE;

-- Write only after PERMIT with verified target record and actor.
UPDATE tenant_memberships
SET role = :authorized_role,
    version = version + 1
WHERE id = :member_id
  AND tenant_id = :tenant_id
  AND active = TRUE
  AND version = :expected_version
  AND role IN ('viewer', 'editor')
RETURNING id, role, version;
```

This SQL protects **scope, target role, and version**, yet **does not replace** actor/MFA/grant checks in the PDP. `:authorized_role` must pass an allowlist and permission check; use parameterized queries. PostgreSQL supports `FOR UPDATE`/`RETURNING`; other databases differ in locking syntax and semantics.

**Tenant-scoped composite keys and foreign keys** prevent a North member from referencing a South resource. In shared-database systems, **row-level security (RLS)** can provide an additional defense layer if DB roles, request context, policies, and connection pooling are configured accurately. Do not treat RLS as a full replacement for action/field authorization or role-granting workflows.

### Beware of session-scoped tenants on DB connections

If an application sets a tenant variable on a DB session and then returns the connection to a pool, the old value can affect another request unless reset properly. When using RLS, set tenant context **per request inside its transaction**, never accept tenant context from unverified headers, and test connection reuse/cross-request contamination.

## 13. Tenant admin in list reads, exports, and field-level access

An admin may read a membership list yet must not read every field of a **global user account**:

```text
GET /tenants/North/members
  -> North memberships only
  -> field projection: memberId, displayName, role, status
  -> do not return MFA recovery codes, tokens, salary, secrets

GET /tenants/South/members
  -> must check actor's admin permission in South
  -> if admin only in North: DENY/404 per API contract
```

Likewise:

- **Search:** Avoid searching users/members in other tenants and leaking emails, counts, or account status.
- **Filter/sort/aggregate:** Sensitive columns can be inferred from counts, autocomplete, and filters.
- **CSV Export:** `tenant:member:list` does not grant `tenant:data:export` or permission to export PII; check columns, rows, format, destination, and jobs.
- **Audit logs:** A tenant admin may be allowed to view North logs, yet events and fields must be filtered to disclose zero South info.
- **Billing:** The `tenant_admin` role does not automatically permit viewing card numbers, another tenant's invoices, or altering payment methods unless specialized permissions are granted.

**Never run `SELECT * FROM users` and return raw entities** merely because the actor is a tenant admin. Use DTO/projection allowlists, tenant-filtered queries, and explicit object/field policies.

## 14. Updating tenant settings: avoiding privileged field changes

A settings endpoint might allow an admin to edit a tenant's display name, locale, and timezone:

```json
{
  "displayName": "North Workspace",
  "locale": "vi-VN",
  "timezone": "Asia/Ho_Chi_Minh"
}
```

Yet another request could try injecting:

```json
{
  "displayName": "North Workspace",
  "ownerUserId": "user:lan",
  "securityPolicy": "disabled",
  "billingAccountId": "other-tenant-billing",
  "tenantId": "South"
}
```

**Mass assignment** can turn routine settings access into ownership transfer, disabling protections, or modifying another tenant's data.

Mitigations:

1. Strict parser per action with an explicit field set; never map raw request bodies into the ORM.
2. For sensitive settings (SSO, IP allowlist, data residency, retention, audit export), define **separate actions and approvals**.
3. Tenant/owner and system keys may change only through authoritative workflows, never a generic PATCH.
4. Guard version/ETag; audit before/after within necessary scope without logging secrets.
5. Test duplicate fields, nested paths, JSON Patch, and alternative encodings so parsers are not bypassed.

**A tenant admin may be allowed to edit field A without having permission on field B.** A function-level permit on `tenant:settings:update` does not imply permission to write all configuration.

## 15. Background jobs, queues, automation, and service-to-service

A `tenant_admin` role can initiate jobs like `tenant:members:export` or `tenant:reindex`, yet the worker needs separate checks:

```mermaid
sequenceDiagram
    actor A as Lan, North admin
    participant API as Tenant API / PEP
    participant PDP as PDP
    participant DB as Tenant/Job DB
    participant Q as Queue
    participant W as Worker / PEP
    A->>API: POST /tenants/North/members/export
    API->>DB: Load Lan@North role + tenant facts
    API->>PDP: tenant:member:export for North?
    PDP-->>API: PERMIT / DENY
    alt PERMIT
        API->>DB: Create job bound actor+tenant+action+expiry
        DB-->>Q: Outbox relay jobId
        Q->>W: jobId
        W->>DB: Load trusted job; revalidate actor/scope
        W->>PDP: service principal + export action + fields
        PDP-->>W: PERMIT / DENY
        W->>DB: Read/export only North members if PERMIT
    else DENY
        API-->>A: Do not create job
    end
```

A worker running with a service identity allowed to read the database **must never** export all tenants based on a `{"tenantId":"*"}` message. Treat the queue message solely as a pointer to a **server-created job record** holding actor, action, scope, object/field set, TTL, and version.

If a job is enqueued while Lan is North's admin yet Lan's role is removed before the worker executes, the permission contract must specify whether to **revalidate at execution** or use a time-bound delegation validly issued at enqueue. For sensitive data, re-check current effective policy; never honor an earlier `PERMIT` indefinitely.

**Cron/system jobs** must not spoof `requestedBy=superadmin`. They need their own workload principal, tenant allowlist, action, and resource limits. Service-to-service gRPC also needs a PEP; private networks or mTLS only prove transport/identity, never granting business permissions automatically.

## 16. Revocation, role activation, and concurrency

Selected lifecycle scenarios:

| Event | Risk | Required behavior |
| --- | --- | --- |
| Lan loses `tenant_admin` North role | Stale token/session still claims admin | Revalidate grant per revocation contract |
| Tenant North is suspended | Admin keeps changing roles/reading data | Deny disallowed actions during suspended state |
| Lan switches UI to South | North's admin role remains in active set | Active roles must bind to tenant/session |
| Recipient M42 has membership moved/removed | Stale membership updated by mistake | Scoped lookup + version/CAS/recheck |
| Two admins concurrently change M42's role | Uncontrolled overwrite | Locking/versioning and conflict handling |
| Two admins simultaneously remove the last admin | Tenant loses all administrators | Exact transaction/constraint counting and locking |
| Role granted yet event dispatch fails | Cache keeps stale role; audit inconsistent | Transactional outbox and invalidation/versioning |
| PIP query times out | Backend treats missing facts as allowed | Fail closed, log, and retry cleanly |

**Permission freshness:** A validly signed JWT can still hold a revoked role. If rapid revocation is required, use short-lived tokens, introspection, authz epochs, cache invalidation, or equivalent mechanisms. TTL alone **does not guarantee immediate revocation**.

**Concurrency:** A `PERMIT` decision at T1 does not guarantee a safe write at T2. Grant/revoke operations must evaluate at commit with transactions/conditional writes and grant-change synchronization. When authorization data spans multiple services, explicitly define **effective points** and consistency guarantees; never assume one DB lock protects permissions in an external PIP.

## 17. Typical tenant admin anti-patterns

| Flawed design | Vulnerability | Fix |
| --- | --- | --- |
| `if (user.isAdmin) allow()` | Global privilege from single-tenant role | `isTenantAdmin(userId, tenantId, action)` with trusted source |
| Trusting `X-Tenant-Id` or body `tenantId` as permission | Callers pick another tenant | Load membership using authenticated actor and resource tenant |
| `UPDATE memberships SET role... WHERE id=:id` | Modifies another tenant's member via Object ID | Add `tenant_id` + policy + guard |
| Admin can assign any role name | Self-escalates platform/owner/admin privileges | Grant ceiling, role enum, separate workflows |
| Admin edits own role via generic API | Self-escalation, SoD bypass | Forbid self-change in routine workflows |
| Admin can remove owner/last admin | Tenant left without administrators | Constraints/transactions + ownership transfer workflow |
| `tenant_admin` views all documents/billing/HR | Bypasses ACLs and field-level controls | Explicit action/resource/field policies |
| North and South share `isAdmin(userId)` cache | Cross-tenant privilege leak | Cache key bound to tenant/grant version |
| DB RLS connection retains old tenant | Data leaks across pooled connections | Set exact context per transaction |
| Worker reads tenant from queue and runs as root | Confused deputy, cross-tenant export | Job record + workload principal + revalidation |
| Role revoked yet session stays active indefinitely | Stale privileges | Invalidation/epoch/short TTL per risk |
| UI hides button while REST/gRPC skips check | BFLA | Server-side PEP on all call paths |
| PAP modifies policy without auditing | No traceability for who opened permissions | Version, approve, and audit policy changes |

**Architecture check question:** If a tenant admin changes the URL from `/tenants/North` to `/tenants/South`, or swaps `memberId` to someone in South, does the system still block at both PDP **and** DB/transaction? If only the UI disables the button, tenant isolation is not enforced.

## 18. Auditing, anomaly detection, and privacy

Privileged administrative commands need dedicated audits, not just generic request logs:

| Field | Example | Purpose |
| --- | --- | --- |
| `requestId`, `timestamp` | Server ID, server time | Correlate API, PDP, DB, outbox |
| `actorId`, `principalType` | `user:lan`, `user` | Who made the request |
| `tenantId` | North | Administrative scope |
| `action` | `tenant:member:role:set` | Requested function |
| `targetMembershipId`, `targetSubjectId` | M42, `user:minh` | Administrative target |
| `oldRole`, `newRole` | viewer → editor | Grant change |
| `policyVersion`, `authorizationEpoch` | `v1`, epoch N | Policy/permission state at decision time |
| `decision`, `reason` | `DENY`, `ROLE_OUTSIDE_DELEGATION_CEILING` | Decision traceability |
| `executionOutcome` | `committed`, `blocked`, `conflict` | Distinguish PDP permit from commit |
| `approvalId`, `ticketId` (if applicable) | Verified ref | Audit JIT/ownership transfer |

Do not log passwords/tokens, MFA recovery codes, private notes, IBANs, or full user profiles. Actors in other tenants must never see South info via a North audit response. Public APIs can return generic `403`/`404` errors while keeping detailed reasons inside protected audit logs.

Monitor signals: repeated probing of different `tenantId`s, spikes in `DENY` with `ROLE_OUTSIDE_DELEGATION_CEILING`, self-promotion attempts, last-admin modifications, invite anomalies, break-glass counts, expired delegations still attempted, or requests for resources in other tenants.

## 19. Tenant admin test matrix

**Fixture:** Lan has active `tenant_admin@North` membership; in South, Lan is only `viewer@South`. Hoa is `tenant_admin@South`. Minh is `viewer@North` with membership M42; Binh is `editor@South` with M99. North's owner is Ngoc, a protected membership excluded from routine role-set. Users and tenants are active; Lan's MFA was verified by IdP 2 minutes ago unless stated otherwise. The role-set endpoint allows North/South admins to toggle **viewer ↔ editor** only on other members in the same tenant.

| Case | Request / scenario | Expected outcome |
| --- | --- | --- |
| 1 | Lan changes Minh (M42) viewer → editor in North | May `PERMIT` if transaction guard passes |
| 2 | Lan changes M42 editor → viewer in North | May `PERMIT`, audit before/after |
| 3 | Lan uses North admin role to modify M99 in South | `DENY`, Binh unchanged |
| 4 | Lan calls `/tenants/South/members/M99/role` while South viewer | `DENY` |
| 5 | Hoa (South admin) attempts to edit M42 in North | `DENY` |
| 6 | Lan sends North path with South target M99 | `404`/`DENY`, no update |
| 7 | Body claims `actorId=Hoa`, token is Lan | Does not assume Hoa's identity; reject extra input |
| 8 | Body `role=tenant_admin` for Minh | `DENY`/reject, no grant ceiling bypass |
| 9 | Body `role=tenant_owner` | `DENY`/reject, requires separate ownership workflow |
| 10 | Body `role=platform_admin` | Reject, lacks platform permissions |
| 11 | Lan edits her own role | `DENY`, routine self-change forbidden |
| 12 | Lan tries to edit owner Ngoc's role | `DENY` via routine endpoint |
| 13 | Attempt to delete the last remaining admin | Must fail; preserve tenant manageability |
| 14 | North admin deletes South user via URL ID | `DENY`, no deletion |
| 15 | Lan's North admin role is revoked | Cannot continue role-set once revocation takes effect |
| 16 | JWT still claims admin while DB membership is gone | `DENY` per freshness/revocation contract |
| 17 | Actor account disabled | `DENY` |
| 18 | Tenant North suspended | `DENY` per policy |
| 19 | M42 membership expired/inactive | `DENY`; cannot resurrect via routine role-set |
| 20 | Lan's MFA was 30 minutes ago | `DENY` when policy requires within 5 minutes |
| 21 | Client sends `mfaVerified=true` in body | Does not validate MFA |
| 22 | M42 version changes between check and UPDATE | Conflict, no overwrite |
| 23 | Two admins concurrently update M42's role | Each commit enforces version/lock; no lost update |
| 24 | PIP/PDP/DB timeout | No final `PERMIT`, no update |
| 25 | Grant ceiling policy changes before commit | Does not apply stale `PERMIT` violating current contract |
| 26 | Lan views North membership list | Returns only North and allowed field projection |
| 27 | Lan views South membership list | `DENY`, cannot use North permissions |
| 28 | Lan has `tenant:member:list`, tries exporting payroll/PII | Does not imply `PERMIT` for `tenant:data:export`/field-level |
| 29 | Lan PATCHes normal settings with `ownerUserId` | Reject mass assignment |
| 30 | Lan PATCHes settings adding `securityPolicy=disabled` | Requires separate action/policy; disallowed |
| 31 | Admin invites `platform_admin` role in North | `DENY`, no privileged invitation issued |
| 32 | North invitation used to claim South rights | `DENY` due to token/scope mismatch |
| 33 | Expired/revoked invitation accepted | Does not create membership |
| 34 | Worker receives job with self-declared `tenantId=South` in North message | Does not trust message; no cross-tenant processing |
| 35 | `isAdmin(Lan)` cache returns true when Lan accesses South | Fails; cache must scope by tenant |
| 36 | Pooled DB connection retains North RLS tenant for South request | Fails; context must be per request/transaction |
| 37 | API returns `403` yet DB modified M42 | Fails; zero side effects permitted |
| 38 | North audit returns South action logs | Fails; audit needs tenant scope and field policy |
| 39 | Support operator lacks ticket/TTL, uses break-glass | `DENY`, no staff-only bypass |
| 40 | GraphQL/gRPC `role-set` mutation bypasses REST middleware | Fails; service PEP must enforce equivalently |

### Layer-by-layer testing

1. **Unit PDP:** subject/role/tenant, target role grant ceiling, self-change, owner protection, MFA, expiry, unknown action, missing/null facts.
2. **API integration:** tampering path/body `tenantId`, cross-tenant `memberId`, out-of-allowlist role, extra fields, fake MFA; assert **DB membership and audit** show zero unauthorized changes.
3. **DB/RLS:** test composite tenant filters, pooled connections, RLS context, and query builders; ensure tests/transactions do not share tenant context.
4. **Concurrency/revocation:** admin revocation, tenant disablement, concurrent role changes, removing last admin, CAS conflicts, stale caches.
5. **Alternative entry points:** REST/GraphQL/gRPC, invite acceptance, queues/workers, exports, search, logs, admin panels; zero bypass paths.
6. **Privacy:** responses and audits match the right tenant; sensitive fields never appear in lists, aggregates, or traces.

**Do not stop at status codes.** Denied cases must prove **zero DB writes, events, invitations, exports, or side effects**. Allowed cases must prove **the exact target, exact tenant, exact granted role, and committed audit outcome**.

## 20. Case study

A SaaS company has tenants North and South. Lan is North's tenant admin and South's viewer. Hoa is South's tenant admin. Minh is North's editor; Ngoc is North's owner. Routine admin tasks may only assign viewer/editor to ordinary members, without altering owner/admin or platform roles.

1. Lan uses South's role-set endpoint with body `tenantId=North`, `role=editor`. Is it allowed?
2. Lan is North admin and wants to read a private North document owned by Minh that is not shared with Lan.
3. Lan sends body `{"role":"platform_admin"}` to grant a role to Minh in North.
4. Lan changes her own role to `tenant_owner` via role-set PATCH.
5. Hoa holds South admin rights, knows Minh's membership ID in North, and calls South's endpoint.
6. Lan invites a user into North with role editor; the invitee uses the invitation link after it expires.
7. Two admins try to delete the last two remaining admins, leaving the tenant without admins. How should this be handled?
8. A worker receives a job to export North's member list, yet the message was tampered to `tenantId=South`.
9. Lan's JWT still contains `tenant_admin@North` after another admin revoked Lan's role.

**Reference answers:**

| Question | Conclusion | Reason |
| --- | --- | --- |
| 1 | `DENY` | Permissions evaluate in **target tenant South**; body does not prove North/South rights |
| 2 | Not automatically allowed; needs `document:read` and ACL/object policy | Tenant admin governing the org does not implicitly bypass private data |
| 3 | `DENY` | Grant ceiling excludes platform roles |
| 4 | `DENY` | Self-escalation/ownership must go through a separate workflow |
| 5 | `DENY`/`404` | Target member belongs to North, cannot be updated with South permissions |
| 6 | Reject accept; issue new invite after reauthorization | Invitations have scope and expiry |
| 7 | Use transactions/constraints and admin/owner transfer workflows | Preserve manageability, avoid races |
| 8 | Worker trusts only server job record and checks workload/scope | Message is a selector, not permission |
| 9 | Cannot remain admin past revocation effective point | Valid token does not prove grant is still fresh |

## 21. Design and testing checklist

- [ ] Tenant admin is a **tenant-scoped role**, never a global `isAdmin`.
- [ ] Authentication differs from authorization; client-supplied tenant/path/target IDs never grant rights.
- [ ] Every administrative action has a dedicated permission, not just `admin:all`.
- [ ] PDP verifies actor, tenant, target, status, role, expiry, and context.
- [ ] Roles may only be assigned within the **delegation ceiling**; owner, admin, and self-role changes are protected.
- [ ] Membership queries/updates enforce **tenant filters**, versions, and transaction guards.
- [ ] PEPs cannot be bypassed via UI bypasses, REST/GraphQL/gRPC, or workers.
- [ ] Admin role does not automatically read all objects/fields/PII.
- [ ] Invite, remove, owner transfer, tenant deletion, and support access use separate workflows.
- [ ] Last-admin/owner and concurrency are protected.
- [ ] Role revocation, stale tokens/caches, tenant switching, and policy changes are tested.
- [ ] Audit records actor, action, tenant, target, decision, and outcome without logging secrets.
- [ ] Queries/lists/exports/caches/search/RLS protect against cross-tenant and sensitive data leaks.
- [ ] Tests verify not just status codes, but also DB, outbox, invitations, and output files.

## 22. Key takeaway

**A tenant admin holds administrative permissions only within the granted tenant scope.** The `tenant_admin@North` role **never** grants South privileges or platform privileges, nor does it **automatically** permit reading every North object/field. Authorize via **subject – action – resource – context**, combining RBAC, ABAC, owner/ACL, and tenant; map actions on the server, load memberships/targets from trusted facts, enforce the **grant ceiling** on role assignments, and preserve invariants at commit time. Never trust client- or queue-declared tenant IDs, roles, or subject IDs. To uphold tenant isolation and least privilege, systems require **deny by default, permission revocation, admin/owner protections, auditing, and cross-tenant and concurrency testing** across all execution paths.
