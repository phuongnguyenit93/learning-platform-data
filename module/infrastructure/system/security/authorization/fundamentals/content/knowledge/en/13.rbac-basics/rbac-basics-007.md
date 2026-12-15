# Role Activation

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **role activation** in RBAC and distinguish it from **role assignment**, **authentication**, and **permission checks**.
2. Describe how a working session uses only **a subset of validly assigned roles**, applying tenant scope, expiration, context, and **least privilege**.
3. Distinguish **Static Separation of Duty (SSD)** from **Dynamic Separation of Duty (DSD)**; explain the benefits and limits of preventing simultaneous activation of conflicting roles.
4. Design role activation/deactivation endpoints with authentication, membership verification, MFA checks where appropriate, server-side state persistence, and role revocation handling.
5. Enforce server-side authorization across **subject – action – resource – context**, combining RBAC with ABAC, object-level permissions, and tenancy; test against privilege escalation and access vulnerabilities.

## 1. What Is Role Activation?

In **Role-Based Access Control (RBAC)**, a **role** is a set of business permissions such as `invoice:read`, `invoice:prepare`, or `invoice:approve`. Users may be **assigned** multiple roles; however, not all assigned roles are necessarily **used simultaneously** within one working session.

**Role activation** is the step of selecting and placing one or more **validly granted roles** into the active role set (**active roles**) of a **session or execution context**. RBAC-derived permissions for that session are evaluated from active roles rather than defaulting to every role assigned to the account.

Example: An is assigned two responsibilities in tenant North: `invoice_preparer` and `invoice_approver`. While preparing invoices, An activates `invoice_preparer`. To switch to approving, the system may require deactivating the prior role before activating `invoice_approver`, while verifying MFA and separation-of-duty policy.

**Note:** "Session" in the RBAC model is a context tracking which roles are currently in use; it **does not necessarily map one-to-one** to a login cookie or TCP/HTTP session. An application may store active roles in a server-side session, a short-lived task context, or a freshly minted narrowed credential. Representations vary, yet role checks must still be enforced by the server.

### Concepts That Must Not Be Confused

| Concept | Question | Example |
| --- | --- | --- |
| **Authentication** | Who is requesting? | Token/session verified as belonging to An |
| **Role assignment** | Which roles has the organization granted An, and in what scope? | An is assigned `invoice_preparer` and `invoice_approver` in North |
| **Role activation** | Which roles is An using in this working context? | Current session activates only `invoice_preparer` |
| **Authorization decision** | Is the specific action allowed on the specific resource? | May An approve invoice I17 in North? |

**Being assigned a role does not mean the role is active; an active role does not by itself guarantee every operation is allowed.** The PDP must still evaluate action, resource, tenant, state, owner/ACL, and relevant contextual conditions.

## 2. The RBAC Model: Users, Roles, Permissions, and Sessions

A simple model can be expressed with sets:

- `U`: set of users/subjects.
- `R`: set of roles defined in the system.
- `P`: set of permissions, e.g., `(action, resourceType)` pairs.
- `UA ⊆ U × R`: **user–role assignment** relation, also bound to tenant/scope and expiry in multi-tenant systems.
- `PA ⊆ R × P`: **role–permission assignment** relation.
- `S`: set of sessions/working contexts, each tied to a principal.
- `activeRoles(s)`: set of roles currently active in session `s`.

In basic RBAC, the key invariant is:

```text
activeRoles(session) ⊆ rolesAssignedTo(user, scope)

permissionInSession(action, resourceType) may only be drawn from
roles that are active and hold a valid grant.
```

If a **role hierarchy** is used, permissions may be inherited across junior/senior roles per organizational structure. Clearly define whether inheritance expands at permission-check time or role-selection time, and **never** allow activating a senior role solely because the user holds a junior role. Separation-of-duty rules must also inspect relevant inherited permissions.

In real applications, `permissionInSession` **is not the final decision**. For example, even when the active role carries `invoice:approve`, an invoice belonging to another tenant or created by An themselves must still be denied by supplemental policy.

### Relationship Diagram

```mermaid
flowchart TD
    U[User / An] --> UA[Tenant-scoped role assignments]
    UA --> R1[invoice_preparer]
    UA --> R2[invoice_approver]
    U --> S[Session / working context]
    S --> A[Active roles: invoice_preparer]
    A --> PA[Permission mapping]
    PA --> P[invoice:prepare]
    R2 -. Not yet active .-> S
    P --> PDP[PDP checks tenant, resource, ABAC]
    PDP --> PEP[PEP enforces decision]
```

**Why use role activation?** Users with multiple duties do not need every privilege active at once. Limiting the privileges active in a context helps prevent accidental mistakes and supports separation-of-duty controls, especially for financial or administrative operations.

## 3. Assignment, Activation, Enabled Role, and Revocation Differ

A role can exist under different states and conditions:

| Condition | Interpretation | Can Role Permissions Be Used? |
| --- | --- | --- |
| Role exists in catalog, not assigned to An | System configuration only | **No** |
| Role assigned to An in North, not active | Valid assignment, unused by session | **No**, under policies requiring explicit activation |
| Role assigned in North, active in North session | Permissions may be evaluated, subject to policy | **Possibly**, if action/resource/context are valid |
| Role disabled at system/tenant level | Grant or role no longer permitted for use | **No**, even if session retains role name |
| Role assigned in South, session is in North | Role scope mismatch | **No** for North resources |
| Role revoked while session cache retains old role | Stale session state | **No** once revocation takes effect per contract |
| Role active yet activation window expired | Context no longer valid | **No**; re-activation required |

Some applications **auto-activate default roles** upon session creation. That is still an **activation policy**, not proof that assignment and activation are identical. Sensitive roles are generally recommended to be **activated only on demand**, with time limits and strengthened conditions.

## 4. The Role Activation Workflow

Suppose An wants to activate `invoice_approver` in tenant North:

1. **Authentication:** PEP knows the true actor is An from a verified session/token.
2. **Tenant selection:** North is the target tenant; server verifies active membership in North.
3. **Assignment check:** Reads An's role assignments from the entitlement store, confirming the role is not revoked/disabled/expired.
4. **Activation constraints:** Checks whether the role is permitted to activate in the current session, including DSD conflicts, recent MFA requirements, session limits, and extra approvals if required by policy.
5. **Atomic session update:** Adds the role to active roles of **the exact session, actor, and tenant** using concurrency-safe writes.
6. **Audit:** Records actor, session ID, tenant, role, decision, reason, policy version, and expiration.
7. **Authorization at use time:** At the approval endpoint, the PDP **still** evaluates active role, permission, resource, and context. Activation does not replace this check.

```mermaid
sequenceDiagram
    actor An as An / client
    participant PEP as Activation API / PEP
    participant PIP as Membership + Session Store
    participant PDP as Activation Policy / PDP
    An->>PEP: POST /me/role-activations (tenant=North, role=approver)
    PEP->>PEP: Authenticate actor and session
    PEP->>PIP: Load assignments, entitlement version, active roles
    PIP-->>PEP: Trusted facts
    PEP->>PDP: Evaluate assignment, tenant, MFA, DSD
    PDP-->>PEP: PERMIT or DENY + reason
    alt PERMIT
        PEP->>PIP: Atomic update active roles + expiresAt
        PIP-->>PEP: Success or conflict
        PEP-->>An: Activation result
    else Not PERMIT / error
        PEP-->>An: Deny, active roles unchanged
    end
```

A `role=invoice_approver` request is an **intent to select a role**, not proof of entitlement. The server must never write `session.activeRoles.push(req.body.role)`.

## 5. Separation of Duties: SSD and DSD

RBAC commonly uses **Separation of Duty (SoD)** to prevent a single principal from accumulating or exercising dangerous combinations of privileges.

### Static Separation of Duty (SSD)

**SSD** constrains **role assignments**. For example, policy forbids assigning both `payment_requester` and `payment_auditor` to the same user within an organization. Even without activating both simultaneously, holding both assignments violates the constraint.

### Dynamic Separation of Duty (DSD)

**DSD** constrains **roles active together in a session/context**. For example, a user is assigned both `invoice_preparer` and `invoice_approver` to cover shifts or dual functions, yet **cannot activate both simultaneously** in the same session.

| Mechanism | Where Is It Enforced? | Example |
| --- | --- | --- |
| SSD | When granting/revoking roles and checking assignment sets | Do not assign both `security_admin` and `security_auditor` to one person |
| DSD | When activating roles, after role changes, and inspecting active sets | Do not activate `invoice_preparer` and `invoice_approver` together |
| Object-level business control | When operating on specific records | Do not allow the creator of invoice I17 to approve I17 |

**Important limitation:** Per-session DSD **does not by itself guarantee a "two distinct people" rule**. One user could prepare an invoice in session S1, deactivate the role, open session S2, and self-approve; session-only DSD would let that slip through. To prevent self-approval, add an invariant `invoice.createdBy !== actor.id` (or workflow participant tracking) **in the PDP and at commit time**.

Role hierarchies, group memberships, and multiple concurrent sessions complicate SoD further. If one role inherits two conflicting permission sets, or an actor opens multiple sessions, evaluate constraints across permissions, groups, sessions, or objects according to SoD intent rather than comparing direct role names alone.

## 6. Tenant and Object Scope During Role Activation

In multi-tenant applications:

- An holding `invoice_approver` in **North** does not imply holding that role in **South**.
- `tenant_admin` in South does not open access to invoices in North.
- When switching tenants, the session needs a new tenant context and active roles must be **re-bound or cleared** per policy; never carry old-tenant roles onto a new tenant.
- Membership and assignment checks must bind `actorId + tenantId + role`, not `role` alone.

Example:

| Actor | Assigned Role | Active Roles | Request | Outcome |
| --- | --- | --- | --- | --- |
| An | `invoice_approver@North` | `invoice_approver@North` | Approve North's I17 | May `PERMIT` if other business checks pass |
| An | `invoice_approver@North` | Approver role not active | Approve North's I17 | `DENY` |
| An | `invoice_approver@North` | `invoice_approver@North` | Approve South's I99 | `DENY` |
| Bình | `invoice_viewer@North` | `invoice_viewer@North` | Approve North's I17 | `DENY` |
| South admin | `tenant_admin@South` | `tenant_admin@South` | Approve North's I17 | `DENY` |

**RBAC does not replace object-level permissions.** Even when an active role includes `document:read`, still evaluate ACLs, ownership, share labels, or container rights per policy. Swapping `resourceId` in the URL to access another record is a **BOLA/IDOR** vulnerability when the system checks roles alone.

## 7. Active Roles and ABAC Context

Role activation can enforce **contextual conditions**:

| Condition | Usage |
| --- | --- |
| **Recent MFA** | Before activating roles with approval/payout privileges, verify MFA evidence from a trusted IdP/session |
| **Expiration** | Sensitive roles remain active only for an approved duration |
| **Active tenant** | Never carry North active roles into a South session |
| **Device or environment** | Use only verified attestation/environment signals when policy requires |
| **Privilege elevation / JIT** | Role works only with a temporary grant and valid approval workflow |
| **User standing** | Suspended users or tenant memberships forfeit role usage |
| **Execution timestamp** | Re-check freshness if the action occurs long after activation |

**ABAC must not be collapsed into a fake "MFA_OK" role.** MFA is a contextual attribute with freshness and trust provenance; a role is a governed authorization concept. If invoice approval policy requires recent MFA **at approval time**, checking MFA only when activating the role an hour earlier is insufficient.

Activation does not create or alter **role assignments**. If temporary access is needed for an **unassigned** user, run a separate governed grant workflow (PAP/approval) first, then activate per policy.

## 8. Integrating PEP/PDP/PIP/PAP

| Component | Responsibility for Role Activation |
| --- | --- |
| **PAP** | Governs role catalog, permissions, SSD/DSD, assignment rules, and durations; audits policy changes |
| **PIP** | Supplies assignments, memberships, role status, entitlement versions, session/MFA context from trusted sources |
| **PDP** | Decides whether activation is allowed; at action time, evaluates permissions from **active roles** and resource/context conditions |
| **PEP** | Authenticates actor; blocks client tampering with active state; persists/revokes activations and blocks requests lacking a final `PERMIT` |

Critical enforcement points:

1. **PEP at activation endpoint:** Blocks activating unassigned roles; enforces DSD, tenant, MFA, and expiry.
2. **PEP at business endpoints:** Rejects inactive roles; checks permissions on **real action/resource**.
3. **PEP on backend/workers:** gRPC, GraphQL, and background jobs must never bypass policy just because they skip the role-activation UI.
4. **Entitlement state source:** Active-role caches require revocation contracts, TTL/epoch, and version checks as needed; stale state never keeps expired access alive.

A PDP permitting role activation **is not** a PDP permitting approval of every invoice. Those two decisions have different targets and inputs and require separate audit trails.

## 9. Designing Secure Sessions and Activation State

`role_activations` can be stored server-side with:

```text
sessionId
subjectId
tenantId
activeRole
activatedAt
expiresAt
membershipVersion / authorizationEpoch
activationPolicyVersion
activationReason / approvalId (if JIT)
```

**Invariants to uphold:**

- Only the authenticated actor owning the session may request modifying that session's active roles; the client cannot specify arbitrary `subjectId`/`sessionId`.
- Every active role must belong to valid assignments in **the right tenant** and remain within its time window.
- Active roles must never contain combinations violating DSD. Stored session state must also be re-validated on request handling, not only at creation.
- An activation in one tenant must never be used for requests in another tenant.
- Revoked or disabled roles must not stay usable merely because an activation record persists.
- Enforce session/time bounds and support deactivation or role switching.

**Concurrency:** Two concurrent requests may both observe an empty active set and activate conflicting roles. If DSD validation and saving the active set are not atomic, both requests can succeed. Use transactions/session locks, optimistic version/CAS, or equivalent mechanisms to bind **validation + update**. If membership changes outside the session store, establish versioning/revalidation aligned with revocation requirements.

## 10. TypeScript Example: Evaluating a Role Activation Request

The following example models tenant North with three roles: `invoice_viewer`, `invoice_preparer`, and `invoice_approver`. Users can be assigned both preparer and approver, yet **DSD prohibits activating both at once**. The approver role requires MFA verified within the last 5 minutes.

**Assumption:** The PEP has authenticated the user/session, loaded assignments and session from authoritative server stores, and verified MFA provenance. These structures represent **internal trusted facts**, never raw client-submitted JSON.

```ts
type Role =
  | "invoice_viewer"
  | "invoice_preparer"
  | "invoice_approver";

type Effect = "PERMIT" | "DENY";

type RoleGrant = {
  subjectId: string;
  role: Role;
  tenantId: string;
  active: boolean;
  expiresAtMs: number;
};

type SessionState = {
  id: string;
  subjectId: string;
  tenantId: string;
  activeRoles: Role[];
  activeRoleExpiryByRole: Partial<Record<Role, number>>;
  expiresAtMs: number;
  version: number;
};

type ActivationFacts = {
  verifiedSubjectId: string;
  tenantMembershipActive: boolean;
  session: SessionState;
  grants: RoleGrant[];
  requestedRole: Role;
  nowMs: number;
  verifiedMfaAtMs: number | null;
};

type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "role-activation-v1";
const MFA_MAX_AGE_MS = 5 * 60_000;
const ALL_ROLES: Role[] = [
  "invoice_viewer", "invoice_preparer", "invoice_approver",
];

const decide = (effect: Effect, reason: string): Decision => ({
  effect, reason, policyVersion: POLICY_VERSION,
});

function isRole(value: unknown): value is Role {
  return typeof value === "string" &&
    ALL_ROLES.includes(value as Role);
}

function incompatible(a: Role, b: Role): boolean {
  return (a === "invoice_preparer" && b === "invoice_approver") ||
    (a === "invoice_approver" && b === "invoice_preparer");
}

function evaluateActivation(facts: ActivationFacts): Decision {
  const { verifiedSubjectId, session, grants,
    requestedRole, nowMs, verifiedMfaAtMs } = facts;

  if (!verifiedSubjectId || !isRole(requestedRole) ||
      !Number.isSafeInteger(nowMs) || nowMs < 0 ||
      !session || !session.id ||
      session.subjectId !== verifiedSubjectId ||
      !session.tenantId || facts.tenantMembershipActive !== true ||
      !Number.isSafeInteger(session.expiresAtMs) ||
      session.expiresAtMs <= nowMs ||
      !Number.isSafeInteger(session.version) ||
      session.version < 0 ||
      !session.activeRoleExpiryByRole ||
      typeof session.activeRoleExpiryByRole !== "object" ||
      !Array.isArray(session.activeRoles) ||
      !session.activeRoles.every(isRole) ||
      !Array.isArray(grants)) {
    return decide("DENY", "INVALID_IDENTITY_OR_SESSION");
  }

  // Ensure ALL already-active roles still hold valid grants.
  // Prevent a stale active set from bypassing revoked privileges.
  const hasValidGrant = (role: Role) => grants.some(grant =>
    grant.subjectId === verifiedSubjectId &&
    grant.role === role &&
    grant.tenantId === session.tenantId &&
    grant.active === true &&
    Number.isSafeInteger(grant.expiresAtMs) &&
    grant.expiresAtMs > nowMs
  );
  if (!session.activeRoles.every(hasValidGrant)) {
    return decide("DENY", "STALE_ACTIVE_ROLE_SET");
  }
  if (!session.activeRoles.every(role => {
    const until = session.activeRoleExpiryByRole[role];
    return Number.isSafeInteger(until) &&
      typeof until === "number" && until > nowMs;
  })) {
    return decide("DENY", "ACTIVE_ROLE_EXPIRED");
  }
  if (session.activeRoles.some((role, i) =>
      session.activeRoles.slice(i + 1).some(other =>
        incompatible(role, other)))) {
    return decide("DENY", "PREEXISTING_DSD_CONFLICT");
  }
  if (!hasValidGrant(requestedRole)) {
    return decide("DENY", "ROLE_NOT_ASSIGNED_IN_TENANT");
  }

  if (session.activeRoles.some(role =>
      incompatible(role, requestedRole))) {
    return decide("DENY", "DYNAMIC_SOD_CONFLICT");
  }

  if (requestedRole === "invoice_approver") {
    if (!Number.isSafeInteger(verifiedMfaAtMs) ||
        verifiedMfaAtMs > nowMs ||
        nowMs - verifiedMfaAtMs > MFA_MAX_AGE_MS) {
      return decide("DENY", "RECENT_MFA_REQUIRED");
    }
  }

  // If already active and conditions hold, can return idempotently
  // without creating a new activation record.
  return decide("PERMIT", "ACTIVATION_ALLOWED");
}
```

**Code limitations:** Runtime type checks here are only illustrative. Real systems must validate `RoleGrant`, `SessionState`, tenant IDs, versions, MFA, and data provenance at trust boundaries. `verifiedMfaAtMs` must never come from `req.body.mfaAt`. `activeRoleExpiryByRole` must be managed by the session store, never from the client; expired roles must be deactivated and rejected on business API calls. Checking active roles **does not automatically update the session**; the PEP must commit changes via concurrency-safe mechanisms.

## 11. PEP at the Activation Endpoint and Business Operations

### 11.1. Activating a Role on the Server

```ts
// PSEUDOCODE: transaction, session store, and IdP require real implementations.
async function activateRoleHandler(request) {
  const identity = await verifySession(request);
  if (!identity) return http(401);

  const requestedRole = parseRoleAllowlist(request.body.role);
  const tenantId = parseTenantId(request.body.tenantId);
  if (!requestedRole || !tenantId) return http(422);

  try {
    return await db.transaction(async tx => {
      // Session ID is verified by auth middleware, never read from body.
      const session = await tx.lockSession(identity.sessionId);
      if (!session || session.subjectId !== identity.subjectId ||
          session.tenantId !== tenantId) {
        return http(403);
      }

      const membership = await tx.loadActiveMembership(
        identity.subjectId, tenantId
      );
      const grants = await tx.loadRoleGrants(identity.subjectId, tenantId);
      const mfaAt = await loadVerifiedMfaTime(identity);
      const nowMs = trustedServerNow();
      const decision = evaluateActivation({
        verifiedSubjectId: identity.subjectId,
        tenantMembershipActive: membership?.active === true,
        session,
        grants,
        requestedRole,
        nowMs,
        verifiedMfaAtMs: mfaAt,
      });
      if (decision.effect !== "PERMIT") return http(403);

      if (session.activeRoles.includes(requestedRole)) {
        // Permission check just passed: no need to re-issue activation.
        return http(200, { activeRoles: session.activeRoles });
      }

      const expiresAtMs = determineActivationExpiry(
        requestedRole, grants, session
      ); // min(session expiry, grant expiry, policy JIT limit)
      if (!Number.isSafeInteger(expiresAtMs) ||
          expiresAtMs <= nowMs) return http(403);
      const activeRoles = Array.from(
        new Set([...session.activeRoles, requestedRole])
      );
      // Atomic compare-and-set or session lock; re-verify privilege
      // and DSD constraints at commit point in real implementations.
      const changed = await tx.updateSessionActiveRoles({
        sessionId: session.id,
        expectedVersion: session.version,
        activeRoles,
        activeRoleExpiryByRole: {
          ...session.activeRoleExpiryByRole,
          [requestedRole]: expiresAtMs,
        },
        nextVersion: session.version + 1,
      });
      if (changed !== 1) return http(409);

      await tx.insertActivationAudit({
        actorId: identity.subjectId, tenantId,
        sessionId: session.id, role: requestedRole,
        decision, outcome: "committed",
      });
      return http(200, { activeRoles });
    });
  } catch (error) {
    auditActivationFailureSafely(identity.subjectId, error);
    return http(503); // Fail closed when PIP/PDP/DB fails.
  }
}
```

**Important note on transactions:** The pseudocode assumes `tx.lockSession` and assignment/revocation updates share appropriate synchronization. If `loadVerifiedMfaTime` or membership lives outside the transaction database, define **freshness and privilege effective points**; locking only the session table does not guarantee instant revocation. Real endpoints must send responses only after commit, handle failure logging and audit semantics cleanly, and replace illustrative `http` helpers.

### 11.2. Using Active Roles When Operating on Resources

Even after activation, the approval endpoint needs its own checks:

```ts
function authorizeApprove(
  subjectId: string,
  sessionTenantId: string,
  activeRoles: readonly Role[],
  invoice: {
    tenantId: string;
    createdBy: string;
    status: "draft" | "pending" | "approved";
    frozen: boolean;
  }
): Decision {
  if (!activeRoles.includes("invoice_approver")) {
    return decide("DENY", "APPROVER_ROLE_NOT_ACTIVE");
  }
  if (invoice.tenantId !== sessionTenantId) {
    return decide("DENY", "TENANT_MISMATCH");
  }
  if (invoice.createdBy === subjectId) {
    return decide("DENY", "CANNOT_APPROVE_OWN_INVOICE");
  }
  if (invoice.status !== "pending" || invoice.frozen) {
    return decide("DENY", "INVOICE_NOT_APPROVABLE");
  }
  return decide("PERMIT", "APPROVE_ALLOWED");
}
```

**This function illustrates only supplemental authorization conditions.** Real endpoints must **reload and re-verify** active roles (bound to the right session, tenant, expiry, and grant/authorization epoch), memberships, limits, invoice state, and context/MFA if policy requires, while guarding state at commit time. Never let clients send an `activeRoles` array to self-assert active roles. Nor does `PERMIT` from this helper imply the business transaction has succeeded.

## 12. Lifecycle Management: Activate, Deactivate, Switch, Expire, Revoke

| Event | Recommended Action | Risk If Skipped |
| --- | --- | --- |
| **Session creation** | Activate only default roles per policy, typically minimal privilege | Sensitive roles stay active immediately upon login |
| **Activate** | Verify assignment, tenant, DSD, MFA/JIT, and duration | Client self-escalates |
| **Deactivate** | Remove role from active set; bump version and log | Unneeded privileges stay active |
| **Switch tenant** | Verify new tenant membership, refresh active set for target scope | Carrying North roles into South |
| **Session timeout/logout** | Clear/invalidate activation state | Privileges outlive the session |
| **Role expiration** | Reject permissions from expired roles | Temporary privileges become indefinite |
| **Assignment revoke/disable** | Block new activations, invalidate stale active roles per revocation contract | Exercising revoked privileges |
| **Policy change** | Refresh policy/caches and re-evaluate sessions as needed | Old role retains permissions removed in new policy |

For sensitive roles, consider **just-in-time (JIT) activation**: users activate privileges only for a specific task and may provide justification, MFA, or extra approval, with automatic expiration. JIT activation differs from JIT assignment/grant: if a user lacks the underlying role assignment, a separate governed workflow must grant a **temporary assignment** first.

A token carrying active roles may be signed and short-lived, yet if the server needs immediate revocation, pair it with token/epoch checks or a denylist; a valid signature never proves a role has not been revoked.

## 13. Common Security Mistakes

| Anti-pattern | Consequence | Prevention |
| --- | --- | --- |
| Activating roles via `req.body.role` alone | A viewer turns on approver/admin | Verify role grants against DB/PIP |
| Using all assigned roles instead of active roles | Loses DSD and least-privilege benefits | PDP relies on trusted active set |
| Checking DSD only in the UI | Direct API calls activate conflicting roles | Enforce in PEP and transactions |
| Checking DSD then writing state without locking | Two concurrent requests activate conflicting roles | CAS/locking in the same consistency boundary |
| Omitting tenant when reading assignments/active roles | North role works in South | Bind actor, session, tenant, and role |
| Caching `PERMIT` by userId alone | Role privilege reused across actions/objects | Key cache by action, resource, tenant, entitlement version |
| Not refreshing session after revocation | Revoked role stays active in session | Revalidation/invalidation/epoch checks |
| Trusting `mfaVerified=true` in body | Bypasses step-up controls | Trust only verified IdP/session assertions |
| Checking role without owner/status checks | BOLA/IDOR or self-approval | Add object-level and ABAC checks in PDP |
| Treating "Admin" as exempt from all checks | Violates tenant/SoD and business workflows | Scope admin by tenant/action/policy |
| Protecting REST only, not workers/gRPC | Bypassed via alternate call paths | Shared PEP at service/command layer |

**Sign of flawed design:** A "Switch to Admin Mode" toggle in the UI merely flips a variable in the browser, and the backend trusts the role name sent by the browser. Role activation is a **security state transition** and must have a server-side source of truth.

## 14. Auditing and Monitoring Role Activation

Log enough to answer **who activated which role, in which tenant, in which session, when, why, and whether it actually succeeded**.

| Audit Field | Example | Purpose |
| --- | --- | --- |
| `timestamp`, `requestId` | Correlation ID | Link activation to request |
| `subjectId`, `sessionId` | `user:an`, session S1 | Identify actor and granted context |
| `tenantId`, `role` | `North`, `invoice_approver` | Scope of activated role |
| `assignedRoleVersion`, `policyVersion` | Epoch/grant version, `v1` | Investigate revocations or policy changes |
| `decision`, `reason` | `DENY`, `DYNAMIC_SOD_CONFLICT` | Explain why it was denied |
| `expiresAt`, `activationReason` | Expiry, JIT justification | Reconcile purpose and privilege lifetime |
| `executionOutcome` | `committed`, `rejected`, `conflict` | Distinguish PDP permit from actual activation |

If policy requires MFA, log **verification status or relevant timestamp**, never OTPs, secrets, or full tokens. Role names, memberships, and tenant info can be sensitive; protect logs and restrict details returned to clients.

Signals to monitor: repeated `DENY` activations; attempts to activate unassigned roles; DSD conflicts; privileged activations outside business hours per policy; unusual active-tenant switches; expired or revoked roles not invalidated within SLA.

## 15. Role Activation Testing Matrix

**Fixture:** An is authenticated in tenant North and assigned `invoice_viewer`, `invoice_preparer`, and `invoice_approver` in North; session S1 currently has `invoice_preparer` active. Bình holds only `invoice_viewer` in North. Invoice I17 belongs to North, was created by An, and is `pending`. DSD policy forbids preparer and approver from being active simultaneously; approver activation requires MFA verified within 5 minutes.

| Case | Action / Condition | Expected Outcome |
| --- | --- | --- |
| 1 | An activates `invoice_viewer` in North | `PERMIT`; active set adds viewer if no conflict |
| 2 | An activates `invoice_approver` while `invoice_preparer` is active | `DENY` due to DSD; session unchanged |
| 3 | An deactivates preparer, MFA is fresh, then activates approver | May `PERMIT` if remaining conditions hold |
| 4 | Bình requests activating approver without assignment | `DENY`; no new grant created |
| 5 | An uses North assignment to activate role in tenant South | `DENY` due to wrong tenant |
| 6 | Client sends `subjectId=Binh` in body with An's token | Only An's session evaluated; Bình's session untouched |
| 7 | Client sends `role="tenant_admin"` outside allowlist | Reject input, never fabricate roles |
| 8 | Client sends `mfaVerified=true` without IdP MFA proof | `DENY`; approver not activated |
| 9 | Valid MFA from 20 minutes ago | `DENY`; require fresh step-up |
| 10 | Session S1 expired | Cannot activate or use roles |
| 11 | Approver assignment revoked before activation | `DENY` |
| 12 | Approver active, then underlying grant is revoked | Cannot continue using privilege past revocation SLA |
| 13 | Two concurrent requests activate preparer and approver on empty active set | Cannot commit an active set violating DSD |
| 14 | An activates approver in S2 and preparer in S1 | Per-session DSD may not block; business rule must still forbid self-approving I17 |
| 15 | An activates approver and tries to approve I17 created by An | `DENY` in business policy regardless of active role |
| 16 | An has North approver active, requests approving South invoice | `DENY`, no write |
| 17 | South tenant admin tries to approve North I17 | `DENY` without North grant |
| 18 | PIP/DB fails while loading grants or session | No `PERMIT`; fail closed |
| 19 | Active role expires while client holds old token | Role unusable past effective expiry |
| 20 | Session role activation gets `PERMIT` yet CAS version update fails | Do not report success; re-evaluate on retry |
| 21 | New action `invoice:refund` has no permission | Not inferred from approver; deny by default |
| 22 | Worker uses service account to run approval job for An | Must verify delegation, service rights, and actor/tenant/resource per policy |

**Required test layers:**

1. **Policy unit tests:** assigned/unassigned roles, tenant, DSD, expiration, MFA, invalid inputs, and default `DENY`.
2. **Integration tests with session/grant stores:** activation, deactivation, revocation, CAS conflicts, concurrent requests; verify **persisted active set**, not just status codes.
3. **Business authorization tests:** exercising active roles on specific invoices/documents, rejecting inactive or cross-tenant roles, preventing self-approval and BOLA/IDOR.
4. **Revocation/cache tests:** disabled roles, policy updates, session timeouts, stale tokens, and documented immediate/delayed enforcement rules.
5. **End-to-end tests:** UI may hide buttons, yet REST, GraphQL, gRPC, and workers still block unauthorized requests.

## 16. Scenario Exercise

In an enterprise with two tenants North and South, Lan is assigned `report_editor` and `report_publisher` in North. A DSD policy forbids both roles from being active simultaneously. Report R5 belongs to North, was created by Lan, and is in `draft` state; workflow policy also prohibits **the creator from publishing their own report**.

Analyze:

1. Lan currently has `report_editor` active and requests activating `report_publisher` without deactivating editor.
2. Lan deactivates editor, activates publisher with valid MFA, and then tries to publish R5, which Lan created.
3. Lan switches to tenant South and sends `report_publisher` from North in the request body.
4. Bình has not been assigned publisher yet sends `role=report_publisher` with a valid login token.
5. Two independent sessions of Lan activate editor and publisher respectively; does per-session DSD guarantee "another person publishes"?
6. An administrator revokes publisher after Lan activated it, while the session cache has not refreshed.

**Reference Answers:**

| Question | Outcome | Reason |
| --- | --- | --- |
| 1 | `DENY` activation | DSD conflict in the same session |
| 2 | Role may activate, **yet publishing R5 must `DENY`** | Object-level policy forbids self-publishing; activation does not replace authorization |
| 3 | `DENY` | Active roles are tenant-scoped and must rely on trusted sessions/grants |
| 4 | `DENY` | Valid login does not imply role assignment or permission |
| 5 | **No** | Per-session DSD does not stop one actor using two sessions; enforce `creator != publisher` in business logic |
| 6 | Reject role usage once revocation takes effect; refresh/check epoch or session | Caches and stale tokens must not exceed the revocation contract |

## 17. Key Takeaways

**Role assignment means "granted a role"; role activation means "currently using the role in this session/context."** The active role set must be a subset of valid roles **in the right tenant**, free of SSD/DSD conflicts, and compliant with conditions such as MFA, JIT, or expiration. Never let clients self-assert or self-update active roles; the PEP must enforce activation server-side and the PDP evaluates both activation and business actions. When exercising roles, still evaluate **subject, action, resource, context**, RBAC plus ABAC, object permissions, tenancy, and record-level separation of duties. A complete design requires **least privilege, deny by default, revocation, auditing, and concurrency testing** so an assigned or active role is never mistaken for unrestricted access.
