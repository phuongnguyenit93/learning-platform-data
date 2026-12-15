# Admin endpoint: protecting administrative functions with server-side authorization

A customer management system exposes the API `POST /tenants/T1/members/U2/roles` to assign roles to members. The UI displays the **Assign role** button only to administrators, yet regular users can still send HTTP requests directly to the API. If the backend relies on the button being hidden, checks only login status, or accepts an `isAdmin=true` field in the request body, a user can escalate their own privileges to administrator.

This is a **function-level authorization** flaw: the application fails to check **who is allowed to invoke a sensitive operation**, even though the API may function properly syntactically and functionally. Admin endpoints carry especially high risk because they typically manage accounts, roles, policies, configurations, and sensitive data, or perform actions affecting an entire tenant.

**Core principle:** Every admin endpoint must be protected on the **server** with a specific permission/action, administrative scope, and object/context conditions. Having a valid session, hitting a URL containing `/admin`, or using an admin UI **is not proof of authorization**.

The **Admin endpoint** lesson belongs to the **Function-level** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. We apply the **subject – action – resource – context** model, distinguish authentication from authorization, and practice RBAC/ABAC, object- and tenant-level permissions, PEP/PDP, policy management, auditing, and access vulnerability testing.

## 1. Learning objectives

After this lesson, you will be able to:

1. Identify admin endpoints and **Broken Function Level Authorization (BFLA)** flaws, distinguishing them from object-level **BOLA/IDOR** flaws.
2. Design dedicated permissions for administrative operations instead of checking a generic `admin` flag.
3. Distinguish **platform admin**, **tenant admin**, **resource owner**, and **service account** by their actual granted scope.
4. Implement API/worker checks covering role, action, tenant, target object, session/MFA state, and delegation ceilings.
5. Audit, revoke, operate emergency access, and test privilege-escalation paths across REST, GraphQL, batch, and background tasks.

## 2. What is an admin endpoint?

An admin endpoint is an entry point for an **administrative function or privileged operation**. It may live under `/admin`, or it may be a normal route, GraphQL mutation, RPC method, or worker command.

| Endpoint/function example | Suggested authorization action | Primary risk |
| --- | --- | --- |
| `POST /tenants/:id/members/invite` | `member:invite` | Adding unauthorized users to a tenant |
| `POST /tenants/:id/members/:uid/roles` | `member:assign-role` | Self-escalation or granting overly high roles |
| `DELETE /tenants/:id/members/:uid` | `member:remove` | Locking out others, losing administrative capability |
| `GET /tenants/:id/audit-events` | `audit:read` | Exposing data and operational trails |
| `POST /tenants/:id/settings/security` | `security-settings:update` | Disabling security controls |
| `POST /platform/policies/publish` | `policy:publish` | Changing system-wide authorization rules |
| `POST /platform/impersonation-sessions` | `support:impersonate` | Acting under another user's identity |
| `POST /platform/break-glass` | `emergency:activate` | Special privileges during emergency incidents |

Do not infer permissions from the **HTTP method**: `GET /admin/audit-events` can still contain confidential data; `POST /invoices/search` may only be a query. **A business action must be explicitly mapped on the server**, even when the endpoint has no `admin` in its URL.

### 2.1. The admin UI is not a security boundary

Hiding buttons, locking screens, using JavaScript router guards, or checking roles in the browser improves UX but **does not replace** API authorization. Users can send requests directly with cURL, modify requests in DevTools, call GraphQL, or reuse a valid token on another client.

```http
POST /tenants/T1/members/U2/roles HTTP/1.1
Authorization: Bearer <session-token>
Content-Type: application/json

{"role":"tenant_admin"}
```

This is a **user-controllable request**, not proof of authorization. The backend must decide whether the sender is allowed to perform `member:assign-role` on member `U2` of `T1` and whether they are permitted to grant the **specific role** `tenant_admin`.

### 2.2. Successful authentication is not enough

Authentication verifies which account or service is calling. Authorization determines whether **that subject has permission to perform the specific admin action**. A valid user may be allowed to view documents without managing roles; a tenant admin allowed to invite members does not automatically gain permission to publish platform-wide policies.

```text
Valid token                   -> Principal is known
Principal is tenant_admin?    -> Verify membership in target's tenant
Action granted?               -> Check member:assign-role
Role permitted to assign?     -> Check delegation ceiling / SoD
MFA and extra conditions?     -> Check per action sensitivity
Final decision                -> Execute only on valid PERMIT
```

## 3. Function-level vs. object-level authorization

These two check layers complement each other:

| Check layer | Question | Failure example |
| --- | --- | --- |
| **Function-level** | May the user invoke the **action** `member:assign-role`? | A `viewer` user calls the admin role-assignment API: **BFLA** |
| **Object-level** | Given a valid action, may the user act on this **specific object/tenant**? | Tenant admin of `T1` modifies membership of a user in `T2`: **BOLA/IDOR** |
| **Property-level** | May the user modify this **field/property**? | `member:profile-update` writes `roles=["admin"]`: property-level privilege escalation/mass assignment |

A single function-level evaluation is not enough. For example, a tenant admin holds `member:remove`, yet removing the last administrator, removing themselves, or removing a member of another tenant may still be forbidden by policy.

### 3.1. Common attack patterns

- **Vertical privilege escalation:** a regular user invokes an admin-only endpoint.
- **Horizontal privilege escalation:** a tenant `T1` admin invokes an administrative function on tenant `T2`.
- **Self-escalation:** an admin with limited role-granting ability assigns themselves a higher role.
- **Privilege delegation:** someone permitted to invite members can create accounts with privileges exceeding their own ceiling.
- **Mass assignment:** a profile-update endpoint accepts `isAdmin`, `tenantId`, or `roleIds` in the body.
- **Alternate path bypass:** a legacy route, GraphQL resolver, or background job invokes the same logic without a PEP.

Each pattern requires dedicated testing because a check like `if (isAdmin)` might block regular users yet **fail to stop a tenant admin from crossing tenant scope or exceeding delegation authority**.

## 4. Permission model for administrative functions

Instead of an `admin` role holding every capability, define specific actions:

| Permission | Function | Not implicitly granted |
| --- | --- | --- |
| `member:invite` | Invite new members within a tenant | Granting `tenant_admin`, reading all private data |
| `member:assign-role` | Assign roles within allowed scope and catalog | Self-granting high roles, editing another tenant's roles |
| `member:remove` | Revoke valid memberships | Removing the last admin or acting across tenants |
| `audit:read` | View logs within granted scope | Viewing all tenants, reading secrets, modifying logs |
| `security-settings:update` | Change selected security settings | Disabling org MFA without separate approval |
| `policy:publish` | Publish authorized policy versions | Skipping review or granting self-access on broken policy |
| `support:impersonate` | Support under approved workflow | Becoming another user unconditionally or indefinitely |

**RBAC** can attach permissions to roles such as `tenant_admin`, `membership_manager`, and `security_admin`. **ABAC** further checks tenant, resource type, target role, object state, MFA level, time, and approval requirements. Having the action permission is a **necessary but insufficient condition**.

### 4.1. Separating platform admin and tenant admin

Suppose a platform serves multiple tenants:

| Subject | Typical granted scope | Forbidden examples |
| --- | --- | --- |
| **Regular member in T1** | Business functions granted by T1 role | Calling `member:assign-role` |
| **Tenant admin of T1** | Managing **T1** members/settings within limits | Managing T2, publishing platform-wide policies |
| **Platform security admin** | Explicitly granted platform security functions | Automatically reading private customer data without that permission |
| **Service account** | Machine-to-machine actions with specific scope, purpose, and lifetime | Any admin action merely for calling from the internal network |

**Do not define `platformAdmin = unrestrictedDataAccess` when administrative duties do not require it.** Managing system-wide policies may not require reading private contracts or decrypting customer data. Any exceptions require a dedicated policy, approval, limits, and auditing.

### 4.2. Role assignment has a ceiling

A tenant admin may assign `viewer` and `editor` to members in their own tenant, yet **cannot assign `tenant_admin`**, `security_admin`, or a higher-privilege permission. A platform security admin may be permitted to assign `tenant_admin` under a separate policy, but cannot automatically grant every role in every system.

An illustrative role-management rule:

```text
PERMIT member:assign-role WHEN
    actor.active = true
    AND target.active = true
    AND actor.id != target.id
    AND target.tenantId is a verified tenant
    AND actor holds a role-management grant at target.tenantId
    AND requestedRole is in the set the actor is permitted to assign
    AND fresh and valid MFA proof is present
    AND membership status/version is still valid

OTHERWISE DENY
```

This policy **only** describes assigning a role; it does not implicitly allow editing the `role_permissions` table, creating custom roles, deleting the last administrator, or bypassing approval workflows.

## 5. Authorization boundaries in the architecture

```mermaid
flowchart TD
    A[Client sends admin request] --> B[Authentication at API]
    B --> C[PEP determines fixed action]
    C --> D[PIP fetches principal, membership, and resource]
    E[PAP: published policy] --> F[PDP evaluates RBAC + ABAC]
    D --> F
    F --> G{Trustworthy PERMIT?}
    G -->|No, error, missing data| H[PEP denies, logs audit]
    G -->|Yes| I[Check execution preconditions and obligations]
    I -->|Not met| H
    I -->|Met| J[Guarded admin operation]
    J --> K[Audit outcome and monitor]
```

- **PEP (Policy Enforcement Point)**: present at the API/gateway/worker; enforces decisions and mandatory obligations.
- **PDP (Policy Decision Point)**: evaluates `subject + action + resource + context` against active policies.
- **PIP (Policy Information Point)**: returns roles, tenant memberships, user status, target object, and trustworthy MFA evidence.
- **PAP (Policy Administration Point)**: manages versioning, approval, and publishing of policies. Revoked older policies must no longer issue permits.

### 5.1. Checking at the right entry points

A `POST /tenants/T1/members/U2/roles` request must check `member:assign-role` in the API. If a GraphQL `assignMemberRole` mutation, legacy admin console, or queue command performs the same business operation, all of them must pass through an equivalent enforcement point.

A frontend PEP is insufficient. Even generic `requireAuthenticated()` middleware only verifies the session; each handler needs **the exact action**, **the exact tenant/resource**, and **the required context**.

### 5.2. Do not let path names or HTTP methods dictate permissions

```ts
// WRONG: any request starting with /admin runs after login.
app.use("/admin", requireAuthenticated);

// WRONG: app trusts the client claiming to be an admin.
if (req.body.isAdmin === true) await grantRole(req.body);

// WRONG: checking read permission instead of role-assignment permission.
if (hasPermission(actor, "member:read")) await assignRole();
```

`GET /admin/audit` may require `audit:read`, while `POST /admin/roles` may require `role:configure` or `policy:publish`. Avoid an overly broad `admin:*` wildcard when responsibilities should remain separated.

## 6. TypeScript example: safe role-assignment authorization

Scenario: a tenant admin can only assign `viewer` or `editor` within their own tenant; a platform security admin has a separate permission to also assign `tenant_admin`. Nobody may **assign a role to themselves** via this operation. All roles and memberships must be verified from server sources.

### 6.1. Pure decision function

```ts
type GrantableRole = "viewer" | "editor" | "tenant_admin";
type PlatformRole = "none" | "security_admin";

type AdminActor = Readonly<{
  userId: string;
  authenticated: boolean;
  active: boolean;
  platformRole: PlatformRole;
  tenantAdminOf: readonly string[];
  verifiedMfaAtMs: number | null;
}>;

type TargetMember = Readonly<{
  userId: string;
  tenantId: string;
  active: boolean;
  roles: readonly GrantableRole[];
  version: number;
}>;

type AssignRoleQuery = Readonly<{
  action: "member:assign-role";
  tenantId: string;
  targetUserId: string;
  requestedRole: GrantableRole;
  expectedMembershipVersion: number;
  nowMs: number;
}>;

type Decision =
  | { effect: "PERMIT" }
  | { effect: "DENY"; reason: string };

function hasRecentMfa(verifiedAtMs: number | null, nowMs: number): boolean {
  return verifiedAtMs !== null &&
    Number.isFinite(verifiedAtMs) &&
    Number.isFinite(nowMs) &&
    verifiedAtMs <= nowMs &&
    nowMs - verifiedAtMs <= 5 * 60_000;
}

function authorizeRoleAssignment(
  actor: AdminActor | null,
  target: TargetMember | null,
  query: AssignRoleQuery,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });

  if (!actor?.authenticated || !actor.active) {
    return deny("INVALID_ADMIN_PRINCIPAL");
  }
  if (!target || !target.active) return deny("TARGET_NOT_ACTIVE");
  if (!query.tenantId || !query.targetUserId ||
      target.tenantId !== query.tenantId ||
      target.userId !== query.targetUserId) {
    return deny("TARGET_SCOPE_MISMATCH");
  }
  if (actor.userId === target.userId) return deny("SELF_ASSIGNMENT_FORBIDDEN");
  if (!Number.isSafeInteger(target.version) || target.version < 0 ||
      query.expectedMembershipVersion !== target.version) {
    return deny("STALE_MEMBERSHIP_VERSION");
  }

  const isSecurityAdmin = actor.platformRole === "security_admin";
  const isTenantAdmin = actor.tenantAdminOf.includes(target.tenantId);
  if (!isSecurityAdmin && !isTenantAdmin) return deny("ADMIN_PERMISSION_MISSING");

  // Tenant admin cannot grant tenant administration capabilities to others.
  if (query.requestedRole === "tenant_admin" && !isSecurityAdmin) {
    return deny("ROLE_NOT_DELEGABLE_BY_TENANT_ADMIN");
  }

  // Illustrative step-up condition: 5 minutes since most recent MFA.
  if (!hasRecentMfa(actor.verifiedMfaAtMs, query.nowMs)) {
    return deny("FRESH_MFA_REQUIRED");
  }

  // For this illustrative operation, assigning an existing role causes no change.
  if (target.roles.includes(query.requestedRole)) {
    return deny("ROLE_ALREADY_ASSIGNED");
  }
  return { effect: "PERMIT" };
}
```

In this example, `tenantAdminOf` holds **verified, currently active** memberships; `platformRole` is an authoritative administrative grant. Never construct `AdminActor` directly from client data, and never treat TypeScript types as runtime verification.

**Important limitation:** This logic forbids self-assignment and restricts `tenant_admin`, yet real products may also need to restrict **assigning roles to someone at a higher admin tier**, separate proposers/approvers, enforce tenant policies, delegation chains, and SoD rules. If other roles or custom roles exist, update the policy explicitly; never treat arbitrary role strings as assignable roles.

### 6.2. Testing the decisions

```ts
const now = Date.parse("2026-11-28T03:00:00Z");
const tenantAdmin: AdminActor = {
  userId: "usr_lan", authenticated: true, active: true,
  platformRole: "none", tenantAdminOf: ["T1"],
  verifiedMfaAtMs: now - 60_000,
};
const target: TargetMember = {
  userId: "usr_binh", tenantId: "T1", active: true,
  roles: ["viewer"], version: 8,
};
const request: AssignRoleQuery = {
  action: "member:assign-role", tenantId: "T1",
  targetUserId: "usr_binh", requestedRole: "editor",
  expectedMembershipVersion: 8, nowMs: now,
};

authorizeRoleAssignment(tenantAdmin, target, request);
// PERMIT: T1 tenant admin assigns editor to T1 member, recent MFA.

authorizeRoleAssignment(tenantAdmin, target, {
  ...request, requestedRole: "tenant_admin",
});
// DENY: ROLE_NOT_DELEGABLE_BY_TENANT_ADMIN.

authorizeRoleAssignment(tenantAdmin, { ...target, tenantId: "T2" }, {
  ...request, tenantId: "T2",
});
// DENY: ADMIN_PERMISSION_MISSING because actor administers only T1.

authorizeRoleAssignment(tenantAdmin, { ...target, userId: "usr_lan" }, {
  ...request, targetUserId: "usr_lan",
});
// DENY: SELF_ASSIGNMENT_FORBIDDEN.

authorizeRoleAssignment(tenantAdmin, target, {
  ...request, expectedMembershipVersion: 7,
});
// DENY: STALE_MEMBERSHIP_VERSION.
```

These outcomes illustrate one specific policy set. A system may specify that a tenant admin can nominate another administrator **through a separate approval workflow**; that is a different action/policy and does not mean direct self-assignment is allowed in this endpoint.

### 6.3. PEP and change control at database write time

```ts
// Pseudocode: requireAuth, identity, members, audit, metrics are implemented by the app.
app.post("/tenants/:tenantId/members/:userId/roles", requireAuth,
  async (req, res) => {
    try {
      // Role allowlist defined by API; do not accept arbitrary strings.
      const role = req.body?.role;
      const allowedRoles = ["viewer", "editor", "tenant_admin"];
      if (!allowedRoles.includes(role)) return res.sendStatus(400);

      const expectedVersion = req.body?.expectedVersion;
      if (!Number.isSafeInteger(expectedVersion) || expectedVersion < 0) {
        return res.sendStatus(400);
      }

      const actor = await identity.loadVerifiedAdminActor(
        req.auth.subjectId, req.auth.sessionId,
      );
      const target = await members.findByTenantAndUser(
        req.params.tenantId, req.params.userId,
      );
      if (!target) return res.sendStatus(404);

      const decision = authorizeRoleAssignment(actor, target, {
        action: "member:assign-role", // Endpoint fixes the action.
        tenantId: target.tenantId,
        targetUserId: target.userId,
        requestedRole: role as GrantableRole,
        expectedMembershipVersion: expectedVersion,
        nowMs: Date.now(),
      });
      await audit.recordAuthorizationAttempt(actor?.userId, target, decision);
      if (decision.effect !== "PERMIT") return res.sendStatus(403);

      // Repository must execute atomically with version and tenant constraints;
      // protects against races between authorization and persistence.
      const changed = await members.assignRoleIfVersionMatches({
        tenantId: target.tenantId,
        userId: target.userId,
        role: role as GrantableRole,
        expectedVersion,
        actorId: actor!.userId,
      });
      if (!changed) return res.sendStatus(409);
      await audit.recordRoleAssigned(actor!.userId, target.userId, role);
      return res.sendStatus(204);
    } catch (error) {
      reportAdminEndpointFailure(error);
      return res.sendStatus(503); // Never grant access if policy/data fails.
    }
  });
```

**This is integration pseudocode**, not runnable API code out of the box. `assignRoleIfVersionMatches` must check **the same membership version, tenant scope, and invariants within the transaction**; client-supplied `expectedVersion` is only for conflict detection and **does not prove the caller has permission**. If the *actor*'s privileges can be revoked between check and commit, the system needs a version/epoch fence or re-check meeting the revocation consistency contract.

**Note on auditing and failures:** If the role write succeeds and a subsequent mandatory audit write fails, returning `503` **does not mean the operation rolled back**. For mandatory audit obligations, use a transactional outbox or durable evidence mechanism **prior to or atomic with commit**, capable of determining final state and handling idempotency. Do not claim fail-closed solely from an HTTP status code when a side effect already occurred.

## 7. Preventing self-escalation and out-of-scope grants

### 7.1. Role managers must not edit their own role-assignment policy

If someone with `member:assign-role` can arbitrarily edit the `role_permissions` table or grant themselves `role:assign`, they can bypass delegation limits. Separate the operations clearly:

```text
member:assign-role  -> Assign allowed roles to a specific membership
role:configure      -> Change role definitions and permission sets
policy:publish      -> Publish a new authoritative policy
```

Each operation requires its own permission, review workflow, and boundary. Never let a tenant admin modify shared platform-wide role definitions if that affects other tenants.

### 7.2. SoD and the last administrator

Some admin actions require **Separation of Duties (SoD)**: proposers do not self-approve special privileges, self-escalate, or both configure a policy and approve that exact change. Also guard against removing/locking the last administrator and leaving a tenant unmanageable, unless a designed and approved recovery procedure exists.

### 7.3. Step-up authentication for sensitive actions

For instance, `policy:publish`, `member:assign-role`, or `security-settings:update` may require fresh MFA, additional approval, or a compliant device. Completing MFA **does not implicitly grant** admin permissions. After step-up, the server must **re-evaluate the entire request** because the role, target, policy, or tenant may have changed during authentication.

### 7.4. Break-glass and impersonation are not check bypasses

Emergency access channels (*break-glass*) may be needed for incident recovery, yet must be **separately governed**: strong identity, documented reason and approval, minimal scope, time bounds, alerting, and immutable auditing. Never use `catch { return true; }` or an `X-Superuser` header as a fallback path.

Customer-support impersonation also requires a dedicated permission, possibly consent/approval depending on policy, restricted actions, and clear recording of both the actual actor and the represented identity. Never erase the trail of who actually performed the admin action.

## 8. Protecting every path to an admin action

| Execution path | Characteristic risk | Protection |
| --- | --- | --- |
| **REST** | Legacy `/api/v1/admin` endpoints, ID-based routes | Consistent PEP, fixed action, scope checks |
| **GraphQL** | `assignRole` mutation bypassing REST middleware | Resolver/service policy and object checks |
| **RPC/gRPC** | Exposed internal methods, overly broad service accounts | mTLS/authentication, service identity, and action authorization |
| **Background job** | Role-grant job running after actor revocation | Execution-time check or scoped/expiring delegation |
| **Bulk API** | A batch containing targets across multiple tenants | Per-target checks; protect per-item outcomes |
| **Admin console** | UI hides button while API lacks checks | Frontend only aids UX; server is enforcement point |
| **Webhook/integration** | External event with `admin=true` field | Authenticate source and action scope; distrust self-asserted payload |

### 8.1. CSRF and CORS are complementary concerns

For admin APIs using automatically attached cookies, appropriate **CSRF** protection is required (e.g., anti-CSRF tokens and SameSite cookies depending on architecture). Strict CORS configuration helps govern web origins, yet **does not replace authorization**: non-browser clients can send HTTP directly. For bearer tokens, protect tokens from XSS/leakage and check scopes on the server.

### 8.2. Enumeration and error information

Error messages should not reveal memberships or resources of another tenant. An API may return `404` for resources absent from the permitted scope and `403` for determined lack of permission, per contract. If the PIP/PDP is unresponsive, returning `503` can be appropriate, **without executing the admin action**. Internal logs need sufficient cause to distinguish permission denial from infrastructure failure.

### 8.3. Rate limiting, idempotency, and abuse prevention

Admin endpoints still require rate limits, anomaly detection, and protection for side-effecting operations. A role-grant request retried after a timeout can create duplicate events or corrupt state if not idempotent; use idempotency keys, expected versions, or equivalent mechanisms where appropriate. However, rate limits and idempotency **do not replace authorization checks**.

## 9. Policy governance and admin permission lifecycle

Attaching `member:assign-role` to a role is a high-risk change because it can expand privileges for many users. You need:

1. **Explicit action catalog:** every endpoint/worker is bound to a specific security action, never derived from paths or UI names.
2. **Least privilege:** the `tenant_admin` role holds only genuinely needed admin permissions; platform admins do not implicitly get private data access.
3. **Change approval:** role-permission updates, policy publishing, or delegation rule changes must be reviewed, versioned, and tested.
4. **Timely revocation:** when an admin leaves the organization or tenant, tokens, caches, workers, sidecars, and grants must reflect the required revocation level.
5. **Controlled rollback:** do not fall back to a broader last-known-good policy when the PDP fails.
6. **Deny by default:** new actions or unapplicable/unevaluable policies must be blocked until a valid permit is obtained.

If an admin permission is valid in one tenant, switching to another tenant in the UI does not carry that permission across. `tenantId` must always be verified from the target object and corresponding membership.

## 10. Auditing and observing admin endpoints

Auditing must record **both the decision and the actual change**, including denied requests, because these actions carry privilege-escalation potential. A sample event:

```json
{
  "requestId": "req_904",
  "actorId": "usr_lan",
  "actorScope": "tenant:T1",
  "action": "member:assign-role",
  "targetUserId": "usr_binh",
  "targetTenantId": "T1",
  "requestedRole": "tenant_admin",
  "policyVersion": "admin-functions-v4",
  "decision": "DENY",
  "reason": "ROLE_NOT_DELEGABLE_BY_TENANT_ADMIN",
  "enforcement": "BLOCKED"
}
```

When role assignment succeeds, record the real actor, target, tenant, before/after roles, timestamp, policy version, transaction result, and trace ID. For impersonation, distinguish the **original actor** from the **represented subject**. Never log access tokens, cookies, MFA codes, API keys, or unnecessary sensitive data. Protect logs, define retention periods, and restrict read access.

Signals worth monitoring: count of denied admin requests, self-assignment attempts, cross-tenant role grants, high-tier role updates, legacy endpoint hits, PDP/PIP errors, permit caches remaining valid after revocation, and mismatches between authorization decisions and actual database changes.

## 11. Admin endpoint protection test matrix

Do not unit-test only `authorizeRoleAssignment()`: test **real REST/GraphQL/workers**, databases, transactions, auditing, and permission caches.

| Test case | Condition | Expected outcome |
| --- | --- | --- |
| Regular user calls admin API | `viewer` member calls role assignment | **DENY**; DB unchanged |
| Tenant admin grants allowed role | `T1` tenant admin assigns `editor` in `T1` | **PERMIT** if all conditions pass |
| Tenant admin grants excessive role | Tenant admin assigns `tenant_admin` | **DENY** |
| Platform admin grants role per policy | Security admin allowed to assign `tenant_admin` | **PERMIT** within approved bounds |
| Cross-tenant | `T1` tenant admin assigns role to `T2` user | **DENY** |
| Self-assignment | Admin assigns `editor`/`tenant_admin` to self via route | **DENY** per illustrative policy |
| Non-existent target | ID not found in tenant scope | Do not create arbitrary membership/role |
| Inactive target | Target is disabled | **DENY** |
| Actor role revoked | Token still valid but membership changed | **DENY** per revocation mechanism |
| Stale MFA | Admin holds permission but MFA expired | **DENY/STEP-UP**; no operation executed |
| Forged client MFA | `mfaFresh=true` header | Ignored; use server evidence |
| Unregistered role | Client sends `role=super_owner` | Reject input and do not write DB |
| Mass assignment | Body contains `isAdmin`, `permissions`, `tenantId` | Not used to escalate privileges |
| Action spoofing | Client sends `action=member:read` to role-assign route | Server still checks `member:assign-role` |
| Stale version | Membership changed from version 8 to 9 | Conditional update fails, no overwrite |
| Revocation race | Actor loses permission after check, before commit | Designed consistency/epoch mechanism blocks unauthorized write |
| New role via wildcard | Sensitive permission added to legacy role | Do not auto-grant action without explicit policy |
| GraphQL mutation | `assignRole` called via GraphQL | Must enforce same boundary as REST |
| RPC/worker bypass | Service calls grant logic bypassing PEP | Test detects and blocks bypass |
| Multi-tenant bulk | Target list spans T1 and T2 | Do not grant roles to out-of-scope targets |
| Missing policy | Policy load fails, PDP times out | **Fail closed**, do not grant role |
| Mandatory audit fails | Cannot guarantee persisting role-change evidence | Do not commit or handle via guaranteed transaction/outbox |
| Deleting last admin | Calling `member:remove` on last admin | Block or apply explicit recovery/approval flow |
| Direct call bypassing UI | Account sends HTTP via cURL | Still checked by server policy |
| Legacy route | `/api/v1/admin/...` still exists | Must not become a privilege-bypass path |

**Test consequences**, not only status codes: for denied requests, verify role/membership tables **remain unchanged**, no policy was published, no data was leaked, and audit records reflect reality. An API can return `403` after already mutating the DB—that is still a security vulnerability. For asynchronous or multi-service operations, check emitted jobs and events as well.

### Case study exercise

A system has two tenants `T1`, `T2`. Lan is `tenant_admin` in `T1`; Binh is `viewer` in `T1`; An is `viewer` in `T2`. Rules: a tenant admin can only assign `viewer` or `editor` to **another person** in their own tenant, and MFA must be within 5 minutes. Platform `security_admin` has a separate permission to assign `tenant_admin`, but does not automatically have permission to view private contracts.

**Question:** Can Lan (1) assign `editor` to Binh, (2) assign `tenant_admin` to Binh, (3) assign `editor` to An, (4) assign `editor` to herself? If Lan just completed valid MFA, does that alter any denied decisions?

**Answer:** (1) **May PERMIT** if MFA is recent, target is active, version matches, and remaining conditions pass. (2) **DENY** because a tenant admin cannot grant the `tenant_admin` role. (3) **DENY** because An is in tenant `T2`, out of scope. (4) **DENY** because the sample policy forbids self-assignment. Fresh MFA **satisfies only one context condition**; it does not grant extra permissions, cross tenants, or waive role-ceiling rules.

## 12. Key takeaways

- **Admin endpoints are privileged functions**, not just routes prefixed with `/admin`. Every REST, GraphQL, RPC, and worker entry point must have a server-side PEP.
- **BFLA** is invoking an ungranted function; **BOLA/IDOR** is acting on an out-of-scope object/tenant. A safe admin action must guard against both.
- **Bind permissions to specific actions** and clearly scoped roles: `member:assign-role` does not imply `policy:publish`, `role:configure`, or private data access.
- **RBAC is only baseline authorization**; tenant, target, assignable role ceiling, MFA, SoD, and current state further constrain admin operations.
- **Deny by default, fail closed, and revocation** keep the system safe when policy/PIP fails, roles are revoked, or tokens/caches hold stale privileges. Never grant access merely because a request is authenticated.
- **Audit and test actual DB changes**, keep permissions synchronized across all execution paths, and prevent mass assignment, self-escalation, cross-tenant access, and race conditions.
