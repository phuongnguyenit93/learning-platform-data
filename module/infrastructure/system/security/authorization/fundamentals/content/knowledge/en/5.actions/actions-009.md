# Admin action: administrative operations in an authorization system

## Learning objectives

A user may be allowed to view or edit a document while forbidden from changing other users' permissions. A tenant administrator may invite members and configure their organization's courses while forbidden from accessing, disabling policies, or assigning permissions in another tenant. Operations capable of **managing accounts, altering permissions, changing policies, controlling system state, or accessing sensitive data at scale** are commonly called **admin actions**.

An admin action is still an **action** in the `subject–action–resource–context` model. The difference lies in its high impact, potentially broad scope, and risk of privilege escalation if over-granted or insufficiently checked. The word “admin” does not automatically authorize every operation: the system must determine who is acting, whether authority is tenant-scoped or system-wide, which resources are affected, and which conditions must be satisfied.

After this lesson, you will be able to:

1. Distinguish **admin action**, **admin role**, and an API routed under `/admin`.
2. Classify administrative operations by scope, impact, and sensitivity.
3. Design RBAC/ABAC policies for admin actions based on subject, action, resource, and context; protect object-level and tenant permissions.
4. Prevent **self-elevation**, **granting permissions beyond one's authority**, **modifying members of another tenant**, and **approval bypass**.
5. Enforce server-side checks, protect background tasks, write audits, and build tests covering abuse scenarios.

## 1. What actually is an admin action?

Consider a multi-tenant course management platform. The following requests carry different meanings and consequences:

```text
course:read               View course content
course:update             Edit course content
course:publish            Publish a course
membership:invite         Invite a member to join a tenant
membership:assign_role    Change a member's role
policy:update             Modify authorization rules
audit:read                View activity logs
tenant:suspend            Suspend an organization
```

Normally, operations like `membership:assign_role`, `policy:update`, and `tenant:suspend` are considered **admin actions**, because they affect the permissions or operations of many people, many resources, or an entire administrative scope. However, **what counts as administrative depends on business context**: in a product with only public content, `course:publish` might also be an admin action; in a complex application, it might belong to an independent publishing role.

An admin action does not necessarily modify data. For instance, `audit:read`, `billing:view_sensitive`, or `student:export_all` are **read actions** yet carry high sensitivity due to information scope or privacy impact.

**Practical definition:** an admin action is a business operation classified by the system as privileged because it significantly affects configuration, permissions, accounts, sensitive data, or operational state within an administrative scope.

### Distinguishing three easily confused concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Admin action** | Operation requiring specific administrative authority | `membership:assign_role` |
| **Admin role** | A role assigned to a subject, usually holding a **bounded set** of admin permissions | `tenant_admin` of tenant A |
| **Admin endpoint/UI** | An API path or UI designed for administrative tasks | `PATCH /api/admin/members/{id}/role` |

An endpoint containing the word `admin` **does not protect itself**. Conversely, an endpoint without `admin`, such as `POST /api/reports/export`, can still execute a sensitive admin action.

Someone holding the `tenant_admin` role is also not necessarily allowed to call every admin action. For example, they may assign `viewer` and `editor` roles to members within their own tenant, yet **must not** grant `global_admin`, delete audit logs, or edit system-wide security policies.

## 2. Specifying an admin action using subject–action–resource–context

For the same `membership:assign_role` operation, the decision can change depending on the actor, affected member, new role, and tenant:

```text
authorize(
  subject = An, tenant_admin of tenant A,
  action  = membership:assign_role,
  resource = Binh's membership in tenant A,
  context = { newRole: "editor", mfaRecent: true }
) -> Permit

authorize(
  subject = An, tenant_admin of tenant A,
  action  = membership:assign_role,
  resource = Chi's membership in tenant B,
  context = { newRole: "editor", mfaRecent: true }
) -> Deny
```

Changing `resource` from a tenant A member to a tenant B member flips the decision, even though `subject` and `action` did not change. Changing `newRole` to `global_admin` must also yield `Deny` under the illustrative policy, even if the recipient is in tenant A.

| Component | Example | What to verify |
| --- | --- | --- |
| **Subject** | `user-17`, admin of tenant A | Authenticated identity, active roles/memberships, and account standing |
| **Action** | `membership:assign_role` | Is this action granted to the subject within the evaluated scope? |
| **Resource** | Membership `user-23@tenant-A` | Does the member exist, belong to the right tenant, and fall in the manageable set? |
| **Context** | Target role `editor`, fresh MFA auth, approval workflow | Are additional authorization requirements satisfied? |
| **Decision** | `Permit` or `Deny` | Does the server enforcement point actually block on `Deny`? |

**Authentication differs from authorization:** MFA increases confidence that the performer is the legitimate subject, yet **does not grant authority itself**. A user who completes MFA still needs `membership:assign_role`, the right tenant, and an allowed target role.

## 3. Classifying administrative actions by scope and risk

A production system should maintain an explicit catalog of admin actions with clear descriptions, instead of a catch-all `admin:*` permission for every administrator.

| Category | Example actions | Risk if over-granted |
| --- | --- | --- |
| Member management | `membership:invite`, `membership:disable` | Locking others out or inviting unwanted users |
| Permission management | `membership:assign_role`, `permission:grant`, `permission:revoke` | Privilege escalation, unauthorized data read/delete |
| Policy administration | `policy:publish`, `policy:update` | Weakening security rules across the whole system |
| Tenant administration | `tenant:update_settings`, `tenant:suspend` | Changing config or disrupting an organization's operations |
| Sensitive data | `student:export_all`, `audit:read` | Bulk extraction of personal data or investigative records |
| System operations | `system:rotate_keys`, `service:configure` | Impacting authentication, integrations, and availability |
| Recovery/emergency | `access:emergency_override` | Bypassing normal workflows if not tightly bounded |
| Content governance | `course:approve`, `course:publish`, `course:unpublish` | Publishing or retracting content improperly |

Two operations in the same category may require different permissions. **Permission to invite members does not mean permission to assign admin roles**; viewing audit logs does not mean deleting or altering log retention settings; viewing summary reports does not mean exporting personal rosters.

### Administrative scope: object, tenant, and system-wide

| Level | Typical resource | Permission example |
| --- | --- | --- |
| **Object/project/course** | `course-42` or specific collaboration group | Moderator approves comments in their assigned course |
| **Tenant** | `tenant-A` and tenant A's memberships/resources | `tenant_admin` manages members and settings of tenant A |
| **System/global** | Tenant catalog, global policies, entire infrastructure | `platform_admin` handles system-wide configuration |

Do not design a single `isAdmin === true` flag and reuse it across all three scopes. **An admin of tenant A is not an admin of tenant B**. Even a global admin may need per-action permissions, approval constraints, strong authentication, and auditing.

A system may use role hierarchies, but must declare **subsumption relationships** and **scopes** explicitly. If `tenant_admin` is granted member management, never infer that it has permission to create `global_admin` or read data across all tenants.

## 4. Designing RBAC and ABAC policies for admin actions

### 4.1. RBAC is the starting point, not the sole condition

Example role-to-action mapping inside a tenant:

| Role | Potentially granted actions | Key limits |
| --- | --- | --- |
| `member` | `course:read` | Per-course permissions |
| `editor` | `course:update` | Owned/assigned courses only |
| `tenant_admin` | `membership:invite`, `membership:assign_role`, `tenant:update_settings` | Within own tenant only; new role types restricted |
| `security_reviewer` | `audit:read` | Assigned scope only; no automatic edit rights |
| `platform_admin` | Designated set of system-wide admin actions | May require approvals or step-up auth depending on action |

This table is an **illustrative policy**, not a universal default for every application. Two roles might both view audits while only one edits policies; sensitive duties can be separated under **separation of duties**.

### 4.2. ABAC adds resource and contextual conditions

For `membership:assign_role`, beyond the `tenant_admin` role, the policy may require:

- **Same tenant:** `actor.tenantId == target.tenantId`.
- **Allowed target role set:** `newRole` is only `viewer` or `editor`; excludes `tenant_admin`/`platform_admin`.
- **No self-modification:** `actor.id != target.userId` for standard role-assignment flows.
- **Member status:** target must be active; do not alter roles of suspended accounts or protected groups without a separate workflow.
- **Step-up authentication:** session re-authenticated or MFA verified within a policy-defined time window.
- **Approval:** high-privilege changes must have an approval from another person when required by business rules.
- **Time/device/channel:** some operational actions may only be allowed under specific secure conditions.

The policy can be written as:

```text
Permit membership:assign_role when:
  actor is authenticated
  AND actor has role tenant_admin in target tenant
  AND target belongs to same tenant
  AND actor != target
  AND target is active
  AND target does not currently hold a protected role
  AND newRole IN {viewer, editor}
  AND actor's MFA verification is sufficiently fresh

Otherwise: Deny
```

Attributes must come from **trusted sources**: membership and roles from backend; tenant from verified context; MFA timestamp from session/auth evidence, never from a body like `{"mfa": true}`. Never let users self-assign `isGlobalAdmin` in the request.

### 4.3. Preventing privilege amplification beyond the grantor's authority

The **no privilege amplification** principle: an administrator must not use a permission-granting API to create authority they themselves are not authorized to delegate. For example, `tenant_admin` may manage `viewer/editor` in tenant A, but must not:

- Grant `platform_admin` or cross-tenant read access.
- Grant `tenant_admin` if policy requires higher authority or separate approval.
- Assign sensitive capabilities by swapping role names or role IDs in the payload.
- Abuse member invitations to silently set a privileged default role.
- Self-approve their own elevation request when policy requires two independent individuals.

Some systems allow admins to grant higher roles under controlled circumstances. In such cases, **an explicit delegation policy is required**, with bounded scope and full logging; never rely on the assumption “admins can do anything”.

## 5. Admin actions require appropriate authentication strength and workflows

Low-risk actions like editing a tenant's display name and high-risk actions like rotating system keys do not necessarily need the same workflow.

| Illustrative risk level | Action | Measures to consider |
| --- | --- | --- |
| Normal | `membership:invite` within tenant scope | Session auth, role, tenant, rate/count limits |
| High | `membership:assign_role` or `student:export_all` | Role/target checks, recent MFA, audit, scope limits |
| Very high | `policy:publish`, `tenant:suspend`, `system:rotate_keys` | MFA, two-person approval, separation of duties, alerts, and recovery plan |

These are **illustrative risk tiers**, not rigid standards. Base decisions on the true impact of the operation, organizational security policy, and business requirements.

### Step-up authentication differs from authorization

When MFA re-verification is needed, the right flow is: first the system recognizes this action is sensitive; then it requires sufficiently strong auth proof; finally it **still evaluates authorization** by role, resource, tenant, and policy. Passing MFA does not turn an `editor` into a `tenant_admin`.

Fields like `mfaVerifiedAt` or `authnAssuranceLevel` belong in server-controlled security context. A body field `mfaPassed=true` carries zero authorization value.

### Separation of duties and independent approval

For editing global policies, a workflow may consist of:

1. Someone with `policy:propose` creates a draft policy change.
2. An independent person with `policy:approve` reviews it, forbidden from approving their own proposal.
3. A deployment service verifies active approval, approved version, and `policy:publish` permission.
4. The system writes audits, deploys the policy, monitors impact, and maintains a rollback path.

Steps must be verified using server-side data and workflow state. Do not merely hide the “Approve mine” button in the UI; the API must also reject self-approval when policy forbids it.

### Emergency break-glass accounts

Some organizations need an incident path when the authorization management system is down. Emergency privileges must have a **documented purpose, scope, expiration, accountable owner, logging, and post-use review**, along with special credential protection. Never turn emergency overrides into a global role used routinely every day.

## 6. Modeling admin actions on the server

Role-change request flow:

```mermaid
flowchart TD
    A[Admin sends role change request] --> B[Server authenticates principal and MFA]
    B --> C[PEP at API receives action membership:assign_role]
    C --> D[Load actor membership, target membership, and tenant]
    D --> E[PDP evaluates RBAC + ABAC + scope + target role]
    E -->|Deny or missing data| F[PEP denies and audits]
    E -->|Permit| G[Service executes change in transaction]
    G --> H[Re-check guards and version at write time]
    H -->|Valid| I[Persist change and audit outcome]
    H -->|No longer valid| J[Deny or report conflict and audit]
```

**PDP (Policy Decision Point)** returns the authorization decision. **PEP (Policy Enforcement Point)** blocks execution on `Deny`. **PIP (Policy Information Point)** supplies membership, role, and state from backend; **PAP (Policy Administration Point)** manages policies, versions, and approval workflows. These components need not live in separate services, yet every path executing an admin action must enforce the same safety rules.

When changing roles, data may change between check and write: for example, the admin's permission is revoked, the member moves tenants, or the target becomes a protected account. Therefore, **the final write enforcement point must preserve policy invariants**, via transactions, guarded conditional updates, locks, or equivalent mechanisms.

## 7. TypeScript example: changing a role within a tenant

Suppose a platform lets a `tenant_admin` assign `viewer` or `editor` to **another active member in the same tenant**. They cannot elevate themselves, grant admin roles, or alter another admin's role through this flow. Role changes require MFA verified within the last 5 minutes.

### Policy decision function (PDP)

```ts
type Role = "viewer" | "editor" | "tenant_admin";

type Actor = {
  id: string;
  tenantId: string;                // Verified from backend/session.
  tenantRoles: ReadonlySet<Role>;   // Roles in the exact target tenant.
  mfaVerifiedAtMs: number | null;  // Set only by trusted auth source.
};

type TargetMembership = {
  userId: string;
  tenantId: string;
  role: Role;
  status: "active" | "suspended";
  version: number;
};

type AssignRoleContext = {
  nowMs: number;                   // Server clock.
  newRole: Role;
};

function canAssignRole(
  actor: Actor,
  target: TargetMembership,
  context: AssignRoleContext,
): boolean {
  if (!actor.tenantRoles.has("tenant_admin")) return false;
  if (actor.tenantId !== target.tenantId) return false;
  if (actor.id === target.userId) return false;
  if (target.status !== "active") return false;

  // Tenant admin cannot modify another admin through this flow.
  if (target.role === "tenant_admin") return false;

  // Allowed to delegate only the two lower-privilege roles.
  if (context.newRole !== "viewer" && context.newRole !== "editor") {
    return false;
  }

  const verifiedAt = actor.mfaVerifiedAtMs;
  if (verifiedAt === null) return false;
  const elapsed = context.nowMs - verifiedAt;
  if (elapsed < 0 || elapsed > 5 * 60 * 1000) return false;

  return true;
}
```

This check has no `isAdmin -> true` shortcut. The decision is bound to the **exact action, exact tenant, exact target, exact new role, and MFA**. The function intentionally does not support self-service granting of `tenant_admin`.

### Enforcement endpoint (PEP)

```ts
// RequestContext, ResponseContext, repository, and audit are
// illustrative interfaces, not a complete framework.
async function assignMemberRole(
  req: RequestContext,
  res: ResponseContext,
) {
  const actor: Actor = req.authenticatedActor;
  const tenantId: string = req.trustedTenantContext.tenantId;
  const memberId: string = req.params.memberId;
  const proposedRole: unknown = req.body.role;

  // Validate schema; never let clients inject arbitrary roles.
  if (
    proposedRole !== "viewer" &&
    proposedRole !== "editor" &&
    proposedRole !== "tenant_admin"
  ) {
    return res.sendStatus(400);
  }
  const newRole: Role = proposedRole;

  // Never take role/tenant/actorId from req.body for decisions.
  const target = await membershipRepository.findInTenant(
    tenantId,
    memberId,
  );
  if (!target) return res.sendStatus(404);

  const ctx = {
    nowMs: Date.now(),
    newRole,
  };

  if (!canAssignRole(actor, target, ctx)) {
    await auditAdminAction({
      actorId: actor.id,
      tenantId,
      targetId: target.userId,
      action: "membership:assign_role",
      decision: "Deny",
    });
    return res.sendStatus(403);
  }

  // Must enforce guards again inside the transaction.
  // Service verifies actor is STILL tenant_admin in this tenant,
  // target still belongs to same tenant, version unchanged, target is
  // not admin, and target role does not exceed allowlist.
  const result = await membershipRepository.assignRoleWithGuards({
    actorId: actor.id,
    tenantId,
    targetUserId: target.userId,
    expectedVersion: target.version,
    newRole,
    requiredMfaVerifiedAtMs: actor.mfaVerifiedAtMs,
  });

  if (result !== "updated") {
    await auditAdminAction({
      actorId: actor.id,
      tenantId,
      targetId: target.userId,
      action: "membership:assign_role",
      decision: "DeniedOrConflict",
    });
    return res.sendStatus(result === "conflict" ? 409 : 403);
  }

  await auditAdminAction({
    actorId: actor.id,
    tenantId,
    targetId: target.userId,
    action: "membership:assign_role",
    decision: "Applied",
    newRole,
  });
  return res.sendStatus(204);
}
```

**Important assumption:** `assignRoleWithGuards` is a contract requiring the service/repository to **actually verify invariants at write time**, rather than simply bearing that name and trusting pre-checked data. In a real implementation, ensure the actor's current role, target status, tenant, and version are verified within the same consistent mechanism, while updating the role, version, and reliable audit record atomically per transactional requirements. Otherwise, *time-of-check/time-of-use* risks remain.

The example uses server-side `Date.now()` to check MFA freshness. Production systems must ensure MFA timestamps cannot be spoofed, maintain clock-sync discipline, and handle session/grant revocation.

### Why not use a single `requireAdmin()` middleware for everything?

A `requireAdmin()` check usually only checks a generic role. It does not know **which tenant the target member belongs to**, **what the new role is**, **whether the caller is elevating themselves**, or **whether re-authentication is required**. If middleware is used, treat it only as an initial check; the resource-aware decision function and write point must still enforce the full policy.

## 8. Authorization policies must be protected from admin actions themselves

Admin actions can alter the **policies** that other actions rely upon. This is a distinct risk surface:

- **Policy bootstrap:** Who can create the first admin role? Initialization workflows must be controlled, never leaving bootstrap endpoints open to any logged-in user.
- **Role mutation:** Never allow users to change `role`, `tenantId`, or `isAdmin` via ordinary profile-update APIs (*mass assignment*).
- **Policy editing:** Only users granted `policy:update` in the right scope may edit rules, and editing must not automatically imply `policy:publish`.
- **Delegation/re-granting:** Prevent creating new roles that exceed the delegator's permission ceiling, even under different role names.
- **Self-approval:** Enforce separation of duties when high-impact changes require an independent proposer and approver.
- **Admin impersonation:** If “log in as user” is supported, it must be a separate action with expiration, scope, clear indication of the delegated session, and logging of the original actor.
- **Audit tampering:** Whoever alters policies or assigns roles must not be able to silently edit/delete audit records of their own actions.

For policy engines supporting `NotApplicable` or `Indeterminate` states, define decision combination rules explicitly: **never turn “no matching policy” or “unable to read policy” into Permit**. Critical failures normally follow *deny by default/fail closed*.

### Permission revocation and caching

Suppose an admin just had `tenant_admin` revoked, yet a token or policy cache still holds the old role. If the role-change API checks only the stale claim, the admin can keep granting roles. The system must define maximum validity lifetimes, invalidation mechanisms, live membership checks where appropriate, and emergency revocation behavior.

Similarly, authorization result caches must key on **subject, action, target, tenant, target role, policy version, and time conditions** whenever those attributes affect the decision. A naive `isAdmin=true` cache can easily be misapplied across tenants.

## 9. Common vulnerabilities and how to spot them

### 9.1. Vertical privilege escalation

An `editor` sends `PATCH /members/me` with `{"role":"tenant_admin"}` and the API applies it directly. The root cause is allowing authorization fields to be edited via a routine action. Separate role-change permissions and allowlist editable fields.

### 9.2. Horizontal and cross-tenant privilege escalation

An admin of tenant A swaps a member ID from tenant B in `PATCH /admin/members/{id}/role`. If the handler checks only the admin role without checking the tenant on the **exact target membership**, the user can alter another tenant's permissions. This is an object-level authorization bug, falling under BOLA/IDOR.

### 9.3. Assigning roles above the grantor's authority

An admin of tenant A sends `{"role":"platform_admin"}`, or sends a differently named role ID containing equivalent privileges. The server must inspect the role catalog and **effective permission set** allowed for delegation; avoid assuming role names always reflect privilege level.

### 9.4. Frontend check while API remains open

The UI hides the “Suspend tenant” button, yet the API lets any authenticated user invoke it directly. UI visibility does not replace a **backend PEP**.

### 9.5. Check-before-use without locking conditions

At request start the actor was an admin; while the job waited in queue, their role was revoked, yet the job still assigns roles to others. Workers and write services must handle revoked authority consistently: re-evaluate or use a strictly time-bounded, scoped delegation.

### 9.6. Unauthorized bulk operations

`POST /members/bulk-role-update` may contain hundreds of member IDs. Even a few IDs from another tenant are enough to cause data leakage or unauthorized role changes if checked only once at the list level. Every target must fall within the allowed scope; error handling and atomic/partial-success semantics must be cleanly designed and audited.

### 9.7. Service accounts as a privilege bypass

A job using a system-wide service principal accepts an arbitrary `tenantId` and assigns roles without checking the initiator. This is a *confused deputy* variant: a high-privilege service is exploited by an under-privileged caller. Bind the job to the original actor, action, tenant, target, policy/approval, and act strictly within delegated scope.

### 9.8. Reading sensitive data with generic admin access

`tenant_admin` can view a dashboard, yet an export API dumps full grades, emails, access logs, or learner profiles. **Permission to view a dashboard does not automatically authorize exporting personal data**. Separate actions, data classification, row/field permissions, and audits are needed.

## 10. Auditing and monitoring admin actions

Because admin actions can alter permissions and access scope, audits must answer: **who requested it, which action was performed, on which object/scope, under which policy, and whether the actual change occurred?**

Illustrative audit record:

```json
{
  "timestamp": "2026-06-01T09:30:00Z",
  "actorId": "user-17",
  "tenantId": "tenant-A",
  "action": "membership:assign_role",
  "resourceType": "membership",
  "targetUserId": "user-23",
  "previousRole": "viewer",
  "newRole": "editor",
  "authorizationDecision": "Permit",
  "operationStatus": "Applied",
  "policyVersion": "v3",
  "mfaMethod": "webauthn",
  "traceId": "req-abc123"
}
```

Values are illustrative. **Permit does not guarantee the update succeeded**: a request can be permitted yet fail due to version conflict, aborted transaction, or invalid state. Distinguish **authorization decision** from **execution outcome** in logs.

Operational recommendations:

- Log **denied** attempts as well when useful for investigation, especially attempts to grant admin roles, alter policies, or access other tenants.
- Protect logs with restricted access, integrity controls, and appropriate retention; actors must not be able to edit their own audit trails.
- Never log passwords, access tokens, secret keys, or full payloads containing unnecessary personal data.
- Configure alerts for bulk role changes, unusual off-hours changes, cross-tenant attempts, repeated privilege increases, or break-glass usage.
- Correlate multi-step actions via `traceId`, `requestId`, or `approvalId` to trace request, approval, execution, and result.

**Auditing only aids detection and investigation; it does not replace authorization and access control.** A log entry saying “unauthorized role change occurred” after commit is not a preventive control.

## 11. Testing admin actions using a permission matrix

For the `membership:assign_role` policy in section 7, assuming actor and target are loaded from a trusted backend:

| Subject | Resource/tenant | Target role and context | Expected result |
| --- | --- | --- | --- |
| `tenant_admin` A | Another active member in A, currently `viewer` | `editor`, recent MFA | `Permit` |
| `editor` A | Member in A | `viewer`, recent MFA | `Deny` due to missing admin role |
| `tenant_admin` A | Member in B | `editor`, recent MFA | `Deny` due to different tenant |
| `tenant_admin` A | Self in A | `editor`, recent MFA | `Deny` due to self-role modification |
| `tenant_admin` A | Member in A | `tenant_admin`, recent MFA | `Deny` due to exceeding grantable role |
| `tenant_admin` A | Member in A currently holding `tenant_admin` | `viewer`, recent MFA | `Deny` because target is protected |
| `tenant_admin` A | `suspended` member in A | `editor`, recent MFA | `Deny` due to target status |
| `tenant_admin` A | Member in A | `editor`, expired MFA | `Deny` per strong authentication requirement |
| Anonymous/invalid credential | Member in A | Any | Must not execute; handle authentication properly |
| `tenant_admin` A whose permission was just revoked | Member in A | `editor`, token/cache holds old role | `Deny` when enforcing revocation per system policy |

### Two testing layers required

**Policy tests (unit/PDP):** Call `canAssignRole` with combinations of subject, target, target role, and MFA; test `Permit/Deny`, missing attributes, unlisted roles, wrong tenant, and expired session conditions.

**API/execution tests (integration/PEP):** Call endpoints directly over HTTP, bypassing UI and tampering with ID/tenant/role in payloads. Confirm the server returns the proper status code **and membership records remain unchanged** when denied. Inspect audits and side effects such as invite emails, role-changed events, or membership caches.

Specification examples:

```text
Given: An is tenant_admin of A; Binh is viewer of A; An's MFA is fresh
When:  An requests assign_role(Binh, editor)
Then:  Binh's role changes to editor exactly once
And:   audit records actor, target, tenant, action, and Applied outcome

Given: An is tenant_admin of A; Chi is viewer of B
When:  An substitutes Chi's ID as memberId
Then:  server denies or conceals the resource
And:   Chi's membership in B remains unchanged
And:   no role-change event is emitted for Chi

Given: An is tenant_admin of A
When:  An sets role to tenant_admin/platform_admin directly in payload
Then:  request is rejected by validation/policy
And:   no additional privileges are created

Given: An still holds tenant_admin claim in token but role was revoked
When:  An calls role assignment API
Then:  write operation is disallowed per revocation policy
And:   target member's role remains unchanged
```

### Advanced testing

Add cases for:

1. **Race conditions:** actor loses `tenant_admin` or target changes status between check and write.
2. **Bulk actions:** payload contains multiple member IDs, including members of another tenant.
3. **Approval workflows:** proposer tries to self-approve or replay an already-approved/expired request.
4. **Secondary access paths:** REST, GraphQL, internal RPC, background jobs, operational CLIs, and webhooks all enforce the same action checks.
5. **Policy engine failures:** policy missing, attributes unavailable, cross-tenant cache pollution, or authorization service unresponsive.
6. **Audit:** sensitive actions are logged thoroughly without exposing credentials or unnecessary private data.

For destructive admin actions like `tenant:suspend` or `system:rotate_keys`, use mock resources or isolated test environments to verify blocks and approval flows without affecting real systems.

## 12. Practice exercise

A training platform has three scopes: course, tenant, and system-wide. Personas:

- **Instructor:** edits assigned courses and can moderate comments.
- **Tenant admin:** invites members, assigns `viewer/editor` roles, and manages their own tenant settings.
- **Platform security admin:** can propose system-wide policy changes, yet publishing policies requires an independent approver.

Design the following:

1. An action catalog such as `course:moderate_comments`, `membership:invite`, `membership:assign_role`, `tenant:update_settings`, `policy:propose`, `policy:approve`, and `policy:publish`. Mark which are admin actions, their scope, and risk level.
2. RBAC permission table and ABAC conditions for each action, including at minimum **tenant, owner/target, target role, and approval state**.
3. Processing flow for `membership:assign_role` from request to database, marking PDP, PEP, membership loading points, and transaction guards.
4. At least six test cases: valid editor assignment by admin, editor self-assigning admin, admin A modifying member B, admin self-elevating, expired MFA, and policy self-approval.
5. Sample log distinguishing a `Permit` decision from the actual update outcome, without logging tokens or auth secrets.

**Self-assessment:** If an admin of tenant A can alter a member's permissions in tenant B simply by guessing the ID, where is the bug? The system lacks **resource/tenant-level authorization or enforcement**. Checking that the caller has an “admin” role is insufficient; the system must check the **exact target membership** and block out-of-scope updates.

## Key takeaways

**An admin action is a privileged business operation, not a role or a URL path.** Authorizing it must always examine **subject, action, resource, context** and clearly separate object-level, tenant-level, and system-wide authority. RBAC supplies initial permissions; ABAC, delegation caps, MFA, independent approvals, and object-level permissions add guardrails matching risk. Every execution path across the server, background jobs, and data layer must enforce decisions timely, maintain write invariants, and provide audits/tests proving denied operations genuinely leave permissions and data unchanged.
