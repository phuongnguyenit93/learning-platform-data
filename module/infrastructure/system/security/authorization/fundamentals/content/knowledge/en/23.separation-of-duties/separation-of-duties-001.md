# Static separation of duties: preventing simultaneous assignment of conflicting roles

In a payment system, the person who **creates a payment request** should not simultaneously hold the permission to **approve that disbursement**. If one individual can both create and approve a transaction, independent control processes risk being neutralized. One preventive measure from the outset is **not allowing the same subject to be assigned two conflicting roles**. That is the idea behind **Static Separation of Duties (SSD)**.

For example, tenant `T1` has the roles `payment_preparer` (creates payment orders), `payment_approver` (approves payment orders), and `payment_auditor` (audits payment orders). The SSD policy states: a person in `T1` **must not be simultaneously assigned** `payment_preparer` and `payment_approver`; the approver also must not simultaneously hold the independent auditor role. When an administrator attempts to assign a new role that creates a conflict, **the server must reject the role assignment operation**, even if the grantee has never executed a single transaction.

The lesson **Static separation of duties** belongs to the chapter **Separation of duties** of the module `SECURITY_AUTHORIZATION_FUNDAMENTALS`. The content applies the **subject – action – resource – context** authorization model, distinguishes authentication from authorization, uses RBAC as the foundation, and combines ABAC, resource/tenant-scoped permissions, policy management, auditing, and privilege-escalation testing.

> **Core distinction:** SSD protects **the set of roles assigned to a subject**. It does not replace checking that **two different people perform two steps on a specific transaction**. Rules such as no self-approval and not approving what one proposed must still be checked at the business execution point.

## 1. Learning objectives

After this lesson, you can:

1. Describe the SSD principle and identify **conflicting role sets**, **assigned role limits**, **principals**, and **application scope**.
2. Distinguish **SSD**, **Dynamic Separation of Duties (DSD)**, and **per-transaction separation rules**.
3. Design tenant-scoped SSD constraints, including **role hierarchy**, inherited roles, user groups, administrative permissions, and service accounts.
4. Check SSD **before and within the role-assignment transaction**, defending against concurrent grants, stale caches, and administrative paths that bypass policy.
5. Read SQL/TypeScript examples, identify where PEP/PDP are enforced, and manage policy versions, auditing, and grant revocation.
6. Write a test suite covering conflicting roles, multi-tenant scope, inherited roles, role transitions, alternate accounts, and race conditions.

## 2. Where does SSD sit in authorization?

A basic RBAC system has two relations:

```text
User/subject --(role assignment)--> Role --(permission assignment)--> Permission

Example:
Lan --assigned--> payment_preparer --grants--> payment:create
Binh --assigned--> payment_approver --grants--> payment:approve
```

**SSD places a constraint on the role assignment relation**: before adding `payment_approver` to Lan, the system must check whether this violates any conflicting role group with the existing `payment_preparer`.

```mermaid
flowchart TD
    A[Admin requests role assignment for Lan] --> B[Verify actor and tenant scope]
    B --> C[Load assigned roles and active SSD policy]
    C --> D[Add proposed role and compute effective roles]
    D --> E{Role set violates SSD?}
    E -->|Yes| X[DENY: do not write assignment]
    E -->|No| F[Check admin authority and additional conditions]
    F --> G{All conditions met?}
    G -->|No or error| X
    G -->|Yes| H[Write assignment atomically and audit]
```

SSD is a **constraint on the permission-granting model**, distinct from the permission to execute the `payment:approve` action on a request. The role assignment check may succeed, but the API call must still verify the tenant, object, transaction state, the subject who performed the prior step, and all relevant policies.

### 2.1. Why separate duties?

Common goals:

- **Reduce fraud risk:** the transaction creator does not self-complete the verification or approval step.
- **Reduce errors:** critical responsibilities require independent verification.
- **Ensure internal controls:** prevent a single individual from controlling an entire high-risk action chain.
- **Facilitate auditing:** roles and conflicting relationships can be explained, reviewed, and checked automatically.
- **Limit privilege accumulation:** as a user receives additional roles over time, the system prevents incompatible permissions from accumulating.

SSD **does not guarantee** the detection of all fraudulent behavior. Collusion between two people, a user operating two accounts, poorly controlled service accounts, or an API that bypasses authorization can still defeat the goal of independence.

### 2.2. Roles, permissions, and business responsibilities

| Concept | Example | Key takeaway |
| --- | --- | --- |
| **Role** | `payment_preparer` | Group of capabilities assigned to a user within a scope |
| **Permission** | `payment:create` | Ability to invoke a protected type of action |
| **Role assignment** | Lan holds `payment_preparer` in `T1` | Information controlled by SSD |
| **SSD constraint** | Forbids simultaneously assigning `preparer` + `approver` | Constraint on the role set, independent of the current transaction |
| **Resource policy** | Only approve transactions in `T1` that are `pending` | Checked on a specific request |
| **Transaction SoD** | `approverId != createdById` | Separates two actors for **a single transaction** |

If a `finance_manager` role inherits the `payment:approve` permission, the SSD policy must compute **effective roles and inherited permissions**, rather than only looking for the exact string `payment_approver` in the role assignment table.

## 3. Distinguishing SSD, DSD, and per-transaction separation

The three mechanisms operate at different layers:

| Mechanism | Where is the constraint applied? | Example | Primary check timing |
| --- | --- | --- | --- |
| **SSD — static** | **Roles assigned** to a principal | A user cannot simultaneously hold the `preparer` and `approver` roles | When assigning/modifying roles, changing role hierarchy, reviewing policy |
| **DSD — dynamic** | **Roles activated** within an active session/context | A user is assigned both roles but cannot activate them simultaneously | When activating roles, switching session/context |
| **Transaction/operational SoD** | **Relationship between actions on the same resource** | The approver of a payment cannot be the creator of that payment | When executing the approve/commit step |

### 3.1. SSD: forbid at role assignment time

```text
AssignedRoles(Lan, T1) = { payment_preparer }

Request to add payment_approver:
ProposedRoles = { payment_preparer, payment_approver }

SSD constraint: at most 1 of these 2 roles.
=> DENY before saving.
```

SSD does not care which tab Lan currently has open or whether she has clicked the approve button yet. **The assigned role set must not contain a prohibited combination**.

### 3.2. DSD: allow assignment, restrict activation

In an illustrative DSD policy, a user **may be assigned both roles** but at any given time may only **activate one role**:

```text
AssignedRoles(Lan, T1) = { payment_preparer, payment_approver }
ActiveRoles(session S1) = { payment_preparer }  -> may satisfy DSD
ActiveRoles(session S2) = { payment_approver } -> may satisfy DSD for S2 alone
```

**Warning:** If a user has two concurrent active sessions, checking `ActiveRoles` **only per session** may not guarantee independence across the entire account. A DSD policy needs to define the session/user scope and synchronization mechanism. Even then, DSD alone cannot prove that two **different humans** participated in the same payment.

### 3.3. Per-transaction rule: two distinct actors required

```ts
// Server-side business check when approving a specific transaction:
if (payment.createdBy === approver.id) {
  return { effect: "DENY", reason: "SELF_APPROVAL_FORBIDDEN" };
}
```

A similar rule can apply to the invoice creator, refund requester, release creator, or role-grant approver. This is a **constraint based on transaction history/attributes**, not the complete definition of SSD.

**Important point:** SSD can make self-approval harder by preventing a user from holding both creator and approver roles. However, `createdBy` and `approverId` must still be checked on each transaction if the product requires two independent people, especially when inherited roles, alternate accounts, delegation, imports, and background jobs exist.

## 4. Designing conflicting role sets and cardinality

An SSD constraint can be described by:

```text
Constraint = {
  id: "PAYMENT_MAKER_CHECKER",
  scope: "tenant",
  roles: ["payment_preparer", "payment_approver"],
  maxAssigned: 1
}

Requirement: within each tenant, the number of effective roles
belonging to constraint.roles for a principal <= maxAssigned.
```

In this lesson, `maxAssigned` means **the maximum number of roles allowed simultaneously**. This is an explicit phrasing to avoid confusion over cardinality conventions across RBAC literature; some other SSD definitions use **the minimum number of roles that causes a violation** instead of a maximum limit.

### 4.1. Common SSD patterns

| Role set | Illustrative limit | Purpose |
| --- | --- | --- |
| `payment_preparer`, `payment_approver` | Max 1 | Separate maker and approver |
| `payment_approver`, `payment_auditor` | Max 1 | Approver does not self-audit their own responsibilities |
| `role_grant_requester`, `role_grant_approver` | Max 1 | Role-grant proposer does not self-approve the request |
| `policy_author`, `policy_publisher` | Max 1 | Rule author does not self-publish when policy requires independent review |
| `vendor_creator`, `vendor_payment_authorizer` | Max 1 | Prevent creating a fake vendor and authorizing transfers to it |

These are policy examples, not mandatory requirements for every organization. A small department might choose DSD or per-transaction approval instead of SSD at certain stages, but must evaluate risk, enforceability, and bypass points.

### 4.2. k-of-n constraints

Suppose there are four conflicting roles in a configuration-change workflow: `config_author`, `config_reviewer`, `config_publisher`, and `config_auditor`. A policy might choose **at most 2 out of 4 roles**, instead of forbidding every pair:

```text
SSD group S = { author, reviewer, publisher, auditor }
maxAssigned = 2

{ author, reviewer }                 => does not violate SSD group
{ author, reviewer, publisher }      => violates SSD group
```

**At most 2 out of 4 does not mean every pair is safe.** If the policy specifically forbids `author` + `publisher`, a pairwise constraint or another rule must be added. Identify the **actual risky combinations** rather than picking an arbitrary number.

### 4.3. Tenant, project, and organization-wide scopes

A constraint must explicitly state its **scope of application**:

| Scope | Example | Consequence |
| --- | --- | --- |
| **Tenant-scoped** | Cannot be both `preparer` and `approver` in the same `T1` | A user may hold different roles in `T1`/`T2` if the two tenants are independent |
| **Project-scoped** | Separate creator and checker within the same project | Must store and verify the assignment's `projectId` |
| **Organization/global** | Production operator cannot simultaneously approve platform-wide security control changes | Conflicts can span multiple tenants/projects |
| **Transaction-scoped** | Cannot approve a transaction created by oneself | This is a per-request rule; it does not replace static role constraints |

A role in `T1` does not automatically carry over to `T2`. However, if the same individual controls both tenants through cross-tenant flows, or if business logic aggregates data across multiple tenants, the policy may require **global SSD** or additional workflow constraints; do not assume tenant-scoped is always sufficient.

## 5. Role hierarchy, user groups, and effective permissions

Checking direct role names alone is insufficient when the RBAC model includes inheritance and indirect grant mechanisms.

### 5.1. Role hierarchy can create hidden conflicts

Example:

```text
senior_approver --inherits--> payment_approver
payment_preparer --inherits--> payment_reader

Lan is already assigned payment_preparer.
Admin wants to assign senior_approver to Lan.

If only direct role names are compared:
  {payment_preparer, senior_approver} -> appears non-conflicting

If effective roles are computed:
  {payment_preparer, senior_approver, payment_approver, payment_reader}
  -> VIOLATES PAYMENT_MAKER_CHECKER
```

To enforce SSD, **effective roles** must be computed from all currently assigned roles and permission-relevant inheritance relations; at the same time, **changes to role hierarchy/permission definitions** must also be reviewed, because adding a single inheritance edge can create violations across thousands of users without any new role assignment operation.

### 5.2. Groups/IdP and indirect grant channels

If the system maps `group/finance_approvers` from the IdP to the `payment_approver` role, SSD must evaluate **roles derived from groups** alongside directly assigned roles. A user who holds `payment_preparer` cannot be allowed to receive the approver group and bypass the constraint simply because the change happened in the IdP or a sync job.

Channels that must be controlled include: admin UI, direct APIs, bulk import, SCIM/directory sync, service account provisioning, role hierarchy updates, policy migrations, and backup restores. **If even one channel skips the SSD check, the static constraint is no longer guaranteed.**

### 5.3. Alternate accounts and service identities

SSD is often modeled on a **principal/user ID**. If the same person has accounts `lan.employee` and `lan.admin`, two conflicting roles could be assigned to two different principals and bypass a user-ID-only constraint. When the goal requires separating **real humans**, it is necessary to manage linkages of accounts to an accountable identity, rules for privileged accounts, and corresponding audits.

Service accounts, bots, or workers also need policies: a service that self-creates and self-approves can break maker-checker even when humans are separated. Designs can separate service identities, require independent approval, and restrict delegation; do not exempt service accounts from SSD by default.

### 5.4. Platform admins should not be an escape hatch from SSD

If a `platform_admin` can arbitrarily assign two conflicting roles to themselves or modify SSD policies without approval, the constraint is merely cosmetic. Changes to roles, permission mappings, role hierarchies, and SSD policies require **separate administrative permissions**, proposer/approver SoD, and auditing. Emergency (*break-glass*) flows, if any, must have a purpose, expiration, alerts, and approval/post-review; do not turn them into a permanent `ignoreSSD=true`.

## 6. SQL and transactions: checking SSD at role assignment time

In a multi-tenant system, role assignments must store the tenant; a user may hold valid roles in multiple tenants. Minimal example schema:

```sql
CREATE TABLE tenant_memberships (
  tenant_id VARCHAR(64) NOT NULL,
  user_id VARCHAR(64) NOT NULL,
  active BOOLEAN NOT NULL,
  role_version BIGINT NOT NULL DEFAULT 0,
  PRIMARY KEY (tenant_id, user_id)
);

CREATE TABLE tenant_role_assignments (
  tenant_id VARCHAR(64) NOT NULL,
  user_id VARCHAR(64) NOT NULL,
  role_code VARCHAR(64) NOT NULL,
  granted_by VARCHAR(64) NOT NULL,
  granted_at TIMESTAMP NOT NULL,
  PRIMARY KEY (tenant_id, user_id, role_code),
  FOREIGN KEY (tenant_id, user_id)
    REFERENCES tenant_memberships(tenant_id, user_id)
);

CREATE TABLE ssd_constraints (
  id VARCHAR(64) PRIMARY KEY,
  scope_kind VARCHAR(24) NOT NULL,
  max_assigned INTEGER NOT NULL CHECK (max_assigned >= 1),
  policy_version BIGINT NOT NULL,
  CHECK (scope_kind IN ('TENANT', 'GLOBAL'))
);

CREATE TABLE ssd_constraint_roles (
  constraint_id VARCHAR(64) NOT NULL REFERENCES ssd_constraints(id),
  role_code VARCHAR(64) NOT NULL,
  PRIMARY KEY (constraint_id, role_code)
);
```

**Note:** the `ssd_constraints` table only illustrates a policy catalog. Production systems must manage which tenants a group applies to, role/hierarchy definitions, currently active policy versions, and how global + tenant constraints combine. Having role codes in these tables **does not automatically enforce SSD**; a policy evaluator, transactions, and/or properly designed database triggers are required.

### 6.1. Avoiding non-atomic check-then-insert

Suppose two admins simultaneously assign roles to Lan:

```text
Transaction A reads roles(Lan) = {}
Transaction B reads roles(Lan) = {}
A checks adding payment_preparer -> valid
B checks adding payment_approver -> valid
A commits payment_preparer
B commits payment_approver

Result: two conflicting grants coexist even though each check PASSED.
```

This is a **race condition**. Role changes for the same subject and scope must be locked/serialized, or an equivalent constraint mechanism must be used.

### 6.2. Illustrative transaction with membership lock

```sql
BEGIN;

-- Lock the (tenant, user) membership record as the serialization point.
-- All role grant/revoke paths in this scope must follow the same convention.
SELECT tenant_id, user_id, role_version
FROM tenant_memberships
WHERE tenant_id = :tenant_id AND user_id = :target_user_id
  AND active = TRUE
FOR UPDATE;

-- Read the role set after acquiring the lock.
SELECT role_code
FROM tenant_role_assignments
WHERE tenant_id = :tenant_id AND user_id = :target_user_id;

-- Application/PDP computes proposed set, role hierarchy closure, all SSD groups.
-- If conflict, invalid admin permission, or policy error: ROLLBACK.

INSERT INTO tenant_role_assignments
  (tenant_id, user_id, role_code, granted_by, granted_at)
VALUES
  (:tenant_id, :target_user_id, :new_role_code,
   :authenticated_admin_id, CURRENT_TIMESTAMP);

UPDATE tenant_memberships
SET role_version = role_version + 1
WHERE tenant_id = :tenant_id AND user_id = :target_user_id;

-- Write durable audit/outbox within the transaction if required.
COMMIT;
```

This is an **illustrative SQL sequence with policy steps**, not a self-contained safe script: **INSERT only if all preceding checks PASSED**. If the membership does not exist or is inactive, it must roll back. All writers (including admin APIs, sync workers, migrations, and restores) must use the same locking/constraint mechanism. For global constraints or roles granted via groups/IdP, locking a single tenant membership row is **not enough**; principal/global-scope serialization or an equivalent invariant-preserving mechanism is needed.

### 6.3. Why a simple SQL CHECK is not enough

A `CHECK (role_code <> 'payment_approver')` on **a single row** cannot know whether another row for the same user already holds `payment_preparer`. SSD is a constraint **across multiple assignments**, sometimes through role inheritance and groups, so it typically requires serialized transactions, protective triggers, a centralized entitlement service, or a data model that enables appropriate strong constraints.

**Do not skip database-side checks just because the UI hides conflicting roles.** Clients can call the API directly, multiple administrators can grant permissions simultaneously, and out-of-UI sync jobs can modify roles.

## 7. TypeScript: checking SSD before granting a role

The following example uses a predefined role set and two constraints:

- `PAYMENT_MAKER_CHECKER`: cannot simultaneously hold payment creation and approval roles.
- `APPROVAL_AUDIT_INDEPENDENCE`: cannot simultaneously hold payment approval and auditing roles.

A `senior_approver` role **inherits** `payment_approver`, so it also conflicts with `payment_preparer`. The check function is designed as a **pure PDP**: it receives verified data, returns `PERMIT` or `DENY`, and does not write to the database itself.

### 7.1. Declaring roles and constraints

```ts
type Role =
  | "payment_reader"
  | "payment_preparer"
  | "payment_approver"
  | "payment_auditor"
  | "senior_approver";

type SsdConstraint = Readonly<{
  id: string;
  roles: readonly Role[];
  maxAssigned: number;
}>;

const ROLE_INHERITS: Readonly<Record<Role, readonly Role[]>> = {
  payment_reader: [],
  payment_preparer: ["payment_reader"],
  payment_approver: ["payment_reader"],
  payment_auditor: ["payment_reader"],
  senior_approver: ["payment_approver"],
};

const TENANT_SSD: readonly SsdConstraint[] = [
  {
    id: "PAYMENT_MAKER_CHECKER",
    roles: ["payment_preparer", "payment_approver"],
    maxAssigned: 1,
  },
  {
    id: "APPROVAL_AUDIT_INDEPENDENCE",
    roles: ["payment_approver", "payment_auditor"],
    maxAssigned: 1,
  },
];

type Decision =
  | { effect: "PERMIT" }
  | { effect: "DENY"; reason: string };

function effectiveRoles(assignedRoles: readonly Role[]): Set<Role> {
  const result = new Set<Role>();
  const visit = (role: Role): void => {
    // Reject runtime roles outside the trusted catalog.
    if (!Object.prototype.hasOwnProperty.call(ROLE_INHERITS, role)) {
      throw new Error("UNKNOWN_ROLE");
    }
    if (result.has(role)) return;
    result.add(role);
    for (const inherited of ROLE_INHERITS[role]) visit(inherited);
  };
  assignedRoles.forEach(visit);
  return result;
}

function evaluateStaticSeparation(assignedRoles: readonly Role[]): Decision {
  let effective: Set<Role>;
  try {
    effective = effectiveRoles(assignedRoles);
  } catch {
    return { effect: "DENY", reason: "UNKNOWN_ROLE_OR_POLICY" };
  }

  for (const constraint of TENANT_SSD) {
    // Roles the user actually holds, including inherited ones.
    const count = constraint.roles.filter(r => effective.has(r)).length;
    if (count > constraint.maxAssigned) {
      return {
        effect: "DENY",
        reason: "SSD_CONFLICT:" + constraint.id,
      };
    }
  }
  return { effect: "PERMIT" };
}
```

**Design note:** `ROLE_INHERITS` is treated as reviewed configuration. When publishing policy, one must verify **there are no invalid inheritance cycles**, the role catalog exists, and all SSD constraints are valid. The function uses a `Set` to prevent infinite recursion when reading misconfigured data, but silently ignoring cycles should not be treated as accepting a faulty policy; invalid policies must be rejected at publish time.

### 7.2. Checking admin role-grant authority

In the example, the admin has a list of roles **authorized to grant** per tenant, fetched from an authoritative administrative source. Additional policies prohibit self-assignment of roles and require fresh MFA within 5 minutes.

```ts
type RoleGrantAuthority = Readonly<{
  tenantId: string;
  active: boolean;
  grantableRoles: readonly Role[];
}>;

type AdminActor = Readonly<{
  id: string;
  authenticated: boolean;
  active: boolean;
  verifiedMfaAtMs: number | null;
  grantAuthorities: readonly RoleGrantAuthority[];
}>;

type TargetMembership = Readonly<{
  userId: string;
  tenantId: string;
  active: boolean;
  roleVersion: number;
  assignedRoles: readonly Role[];
}>;

type GrantRequest = Readonly<{
  tenantId: string;
  targetUserId: string;
  requestedRole: Role;
  expectedRoleVersion: number;
  nowMs: number;
}>;

function freshMfa(atMs: number | null, nowMs: number): boolean {
  return atMs !== null && Number.isFinite(atMs) &&
    Number.isFinite(nowMs) && atMs <= nowMs &&
    nowMs - atMs <= 5 * 60_000;
}

function authorizeRoleGrant(
  actor: AdminActor | null,
  target: TargetMembership | null,
  request: GrantRequest,
): Decision {
  const deny = (reason: string): Decision => ({ effect: "DENY", reason });
  if (!actor?.authenticated || !actor.active) return deny("INVALID_ADMIN");
  if (!target?.active) return deny("INACTIVE_TARGET");
  if (target.tenantId !== request.tenantId ||
      target.userId !== request.targetUserId) {
    return deny("TARGET_SCOPE_MISMATCH");
  }
  if (actor.id === target.userId) return deny("SELF_GRANT_FORBIDDEN");
  if (!Number.isSafeInteger(target.roleVersion) ||
      target.roleVersion < 0 ||
      target.roleVersion !== request.expectedRoleVersion) {
    return deny("STALE_ROLE_VERSION");
  }

  const authority = actor.grantAuthorities.find(a =>
    a.active && a.tenantId === target.tenantId &&
    a.grantableRoles.includes(request.requestedRole)
  );
  if (!authority) return deny("ROLE_GRANT_NOT_AUTHORIZED");
  if (!freshMfa(actor.verifiedMfaAtMs, request.nowMs)) {
    return deny("FRESH_MFA_REQUIRED");
  }
  if (target.assignedRoles.includes(request.requestedRole)) {
    return deny("ROLE_ALREADY_ASSIGNED");
  }

  // Important: include only roles of the exact tenant membership,
  // then compute all inherited roles of the proposed set.
  return evaluateStaticSeparation([
    ...target.assignedRoles,
    request.requestedRole,
  ]);
}
```

In production, role assignment must verify **policy version**, user state, and current admin authority from **PIP/IAM**. `grantAuthorities` is server-verified information, **not** a client-submitted `grantableRoles` field. `TargetMembership` must be read within a consistent transaction; do not use a snapshot taken when the administrator opened the page.

### 7.3. Testing the policy directly

```ts
const t0 = Date.parse("2026-11-28T03:00:00Z");
const actor: AdminActor = {
  id: "admin_1", authenticated: true, active: true,
  verifiedMfaAtMs: t0 - 60_000,
  grantAuthorities: [{
    tenantId: "T1", active: true,
    grantableRoles: [
      "payment_reader", "payment_preparer", "payment_approver",
      "payment_auditor", "senior_approver",
    ],
  }],
};
const target: TargetMembership = {
  userId: "usr_lan", tenantId: "T1", active: true,
  roleVersion: 8, assignedRoles: ["payment_preparer"],
};
const request: GrantRequest = {
  tenantId: "T1", targetUserId: "usr_lan",
  requestedRole: "payment_approver",
  expectedRoleVersion: 8, nowMs: t0,
};

authorizeRoleGrant(actor, target, request);
// DENY: SSD_CONFLICT:PAYMENT_MAKER_CHECKER.

authorizeRoleGrant(actor, target, {
  ...request, requestedRole: "senior_approver",
});
// DENY: senior_approver inherits payment_approver.

authorizeRoleGrant(actor, target, {
  ...request, requestedRole: "payment_auditor",
});
// PERMIT under the two illustrative constraints: preparer + auditor do not conflict.

authorizeRoleGrant(actor, { ...target, tenantId: "T2" }, {
  ...request, tenantId: "T2", requestedRole: "payment_auditor",
});
// DENY: ROLE_GRANT_NOT_AUTHORIZED (actor is only authorized to administer T1).

authorizeRoleGrant(actor, target, {
  ...request, requestedRole: "payment_auditor",
  expectedRoleVersion: 7,
});
// DENY: STALE_ROLE_VERSION.
```

When a user transitions from `payment_preparer` to `payment_approver`, the workflow must **remove the old role and validate the resulting role set before assigning the new role**, ideally within a single transaction. Never assign the new role first and "remove the old role later" if the policy requires that SSD never be violated in any committed state.

## 8. Server-side PEP and commit-time constraints

Role assignment is a **privileged administrative operation**, for example `role:assign`. A secure API must distinguish three decisions:

1. **Actor authorization:** does the admin have permission to assign **the requested role** to **the target in the tenant**?
2. **SSD:** does the target's proposed role set satisfy all constraints in that scope?
3. **Persistence consistency:** are the target's state, policy, and actor authorization still valid at commit time?

### 8.1. Pseudocode for the role-grant endpoint

```ts
// Pseudocode: framework, DB, IAM, audit, and parser are implemented separately.
app.post("/tenants/:tenantId/members/:userId/roles", requireAuth,
  async (req, res) => {
    const requestedRole = parseKnownRole(req.body?.role);
    const expectedVersion = req.body?.expectedRoleVersion;
    if (!requestedRole ||
        !Number.isSafeInteger(expectedVersion) || expectedVersion < 0) {
      return res.sendStatus(400);
    }

    try {
      const outcome = await database.transaction(async tx => {
        // Lock membership at (tenant, target) to serialize all writers.
        const target = await tx.lockMembership(
          req.params.tenantId, req.params.userId
        );
        if (!target) return { status: "NOT_FOUND" };

        const actor = await iam.currentVerifiedRoleAdmin(
          req.auth.subjectId, req.auth.sessionId, tx
        );
        const decision = authorizeRoleGrant(actor, target, {
          tenantId: target.tenantId,
          targetUserId: target.userId,
          requestedRole,
          expectedRoleVersion: expectedVersion,
          nowMs: Date.now(),
        });
        if (decision.effect !== "PERMIT") {
          return { status: "DENIED" };
        }

        // Same policy/version is locked or confirmed still valid.
        await tx.assertCurrentSsdPolicyAndActorGrant(actor, target);
        await tx.insertRoleAssignment({
          tenantId: target.tenantId,
          userId: target.userId,
          role: requestedRole,
          grantedBy: actor!.id,
        });
        await tx.incrementRoleVersion(target);
        await tx.appendAuditOutbox({
          action: "role:assign",
          actorId: actor!.id,
          tenantId: target.tenantId,
          targetId: target.userId,
          role: requestedRole,
        });
        return { status: "COMMITTED" };
      });

      if (outcome.status === "NOT_FOUND") return res.sendStatus(404);
      if (outcome.status === "DENIED") return res.sendStatus(403);
      return res.sendStatus(204);
    } catch (err) {
      reportRoleGrantFailure(err);
      return res.sendStatus(503); // Do not grant role when verification fails.
    }
  });
```

This is **integration pseudocode**, not standalone runnable code. A real repository must ensure `lockMembership`, `insertRoleAssignment`, and version updates run **in the same transaction**; if policy or actor-grant verification fails, it must roll back. Policy distribution and admin authority must be governed by a **consistency contract**, rather than relying on a name-only assertion or a cache that cannot detect revocations.

**Mandatory auditing** should be tied to commit via a transaction/outbox or equivalent durable mechanism; if the role is written and auditing fails, returning an HTTP error does not automatically undo the change. For retries or two admins submitting concurrently, design idempotency/concurrency handling and log actual state.

### 8.2. Do not check SSD only on the frontend

UI controls that "disable conflicting roles" help users avoid mistakes. But the backend must check independently because clients can:

- Call the API directly over HTTP, GraphQL, or RPC.
- Modify the request body to inject `role=payment_approver`.
- Use a stale tab after current roles have changed.
- Send two concurrent role-grant requests.
- Use bulk import or directory sync that bypasses admin forms.

A middleware that only checks `isAdmin` is also insufficient: an admin may be authorized to manage roles in `T1` but not in `T2`, or only be allowed to assign `payment_reader` rather than `senior_approver`.

## 9. SSD does not replace action-, object-, and context-level authorization

A person holding an SSD-compliant role set **is not automatically permitted** to perform every action granted by those roles. Full evaluation is required:

```text
authorize(subject, action, resource, context)
  subject is authenticated and active
  AND action permission in the correct tenant
  AND resource belongs to allowed scope
  AND resource state is valid
  AND per-transaction SoD condition is met
  AND other ABAC/ACL/MFA conditions are met
  -> PERMIT; otherwise DENY
```

### 9.1. Example: payment approval still requires a different creator

```ts
// Pseudocode evaluating a specific payment, beyond assignment-time SSD.
function authorizePaymentApproval(
  actor: { id: string; active: boolean; tenantId: string;
           effectiveRoles: readonly string[] },
  payment: { id: string; tenantId: string; createdBy: string;
             status: "draft" | "pending" | "approved" },
): Decision {
  if (!actor.active || actor.tenantId !== payment.tenantId) {
    return { effect: "DENY", reason: "TENANT_OR_ACTOR_INVALID" };
  }
  if (!actor.effectiveRoles.includes("payment_approver")) {
    return { effect: "DENY", reason: "APPROVE_PERMISSION_MISSING" };
  }
  if (payment.status !== "pending") {
    return { effect: "DENY", reason: "PAYMENT_NOT_PENDING" };
  }
  if (payment.createdBy === actor.id) {
    return { effect: "DENY", reason: "SELF_APPROVAL_FORBIDDEN" };
  }
  return { effect: "PERMIT" };
}
```

Both role and payment must come from **trusted server sources**. If impersonation or alternate accounts exist, attribution must resolve to the **real accountable actor**, not just compare a user ID string that an attacker could self-declare. The approve operation must update conditionally on tenant, status, version, and the creator rule; if the resource changes between check and commit, **TOCTOU** must be prevented.

### 9.2. Tenant-scoped and object-level permissions

The example SSD applies in `T1`, so an approver does not automatically gain permission to approve `T2` payments. Even within `T1`, an approver may only be authorized to approve transactions belonging to an assigned department, amount tier, or currency. **ABAC and object-level** policies still evaluate payment attributes, context, limits, MFA, and workflow.

### 9.3. Admin and service accounts must still have limits

If a platform admin or service account is allowed to call `payments.approve()` directly without checking creator/approver separation, user-level SSD becomes meaningless. Every execution path capable of transitioning a transaction to `approved` must have an appropriate PEP, including jobs, webhooks, business-impacting migrations, and support tooling.

## 10. SSD lifecycle management and auditing

### 10.1. When granting, changing, or revoking roles

| Event | Mandatory control |
| --- | --- |
| Assigning a new role to a user | Check authority, scope, proposed role set, hierarchy closure, SSD |
| Switching from an old role to a new role | Remove and assign **atomically** per policy; leave no conflicting committed state |
| Adding roles via group/IdP | Reconcile effective roles and constraints before applying the grant |
| Modifying role hierarchy | Simulate effective roles of all affected users; reject publish if violations arise |
| Modifying role–permission mapping | Assess whether new permissions break separation of duties even if role names stay the same |
| Modifying SSD policy | Version, review, impact assessment on existing grants, explicit migration |
| User leaves tenant | Revoke membership/roles, synchronize tokens/caches/workers accordingly |
| Break-glass or delegation | Separate policy with scope, expiration, approval/audit; do not bypass SSD by default |

A policy change can turn two previously valid roles into a **conflict** even when nobody assigns a new role. Therefore **checking only at role-assignment time is not enough**: pre-publish validation, migration for existing assignments, and consistent auditing are needed.

### 10.2. Revocation, caches, and validity windows

If Lan is moved off `payment_preparer` and granted `payment_approver`, access tokens or caches containing the old role must be handled according to freshness requirements. Conversely, do not rely on a cache missing `payment_preparer` to allow granting `payment_approver` when the store has already granted the first role.

Decision caches for role assignments must account for target, tenant, role set/version, hierarchy/SSD policy version, and actor authority. For high-risk actions, if current grants or policies cannot be verified, **fail closed**; do not fall back to a more permissive old policy when the policy service fails.

### 10.3. Auditing reasons for blocking grants

```json
{
  "event": "authorization.role_assignment_decision",
  "requestId": "req_813",
  "actorId": "admin_1",
  "targetUserId": "usr_lan",
  "tenantId": "T1",
  "action": "role:assign",
  "requestedRole": "senior_approver",
  "currentRoles": ["payment_preparer"],
  "effectiveConflictRole": "payment_approver",
  "constraintId": "PAYMENT_MAKER_CHECKER",
  "policyVersion": "ssd-v3",
  "decision": "DENY",
  "enforcement": "NO_GRANT"
}
```

Logs should show the real actor, target, tenant, current and proposed roles, violated constraint, policy version, and **database enforcement outcome**. Minimize personal data, and do not log access tokens, MFA secrets, or information outside the audit scope. `DENY` events should not leak the entire role/hierarchy structure to unauthorized clients.

### 10.4. Auditing existing grants as well

Periodically check:

- How many direct and inherited roles each user holds in each scope.
- Whether any case exceeds `maxAssigned` or has grants via groups/sync that were not counted.
- Whether one person holds multiple accounts that effectively cover two conflicting duties.
- Whether a `superuser` role or service holds permissions equivalent to both roles undetected by SSD.
- Whether new policies, new hierarchies, tenant migrations, or restores broke SoD boundaries.
- Whether maker/checker history on actual transactions genuinely reflects **two independent actors**.

## 11. Static separation of duties test matrix

To prove SSD works, test **both the PDP and actual role changes after transaction commit**. Do not only assert that the API returns `403`; verify that the database **contains no prohibited role combinations** after any request or race.

| Test case | Condition | Expected |
| --- | --- | --- |
| Assign first role | User in `T1` has no roles, add `payment_preparer` | **PERMIT** if actor has authority |
| Assign maker then checker | Already holds `payment_preparer`, add `payment_approver` | **DENY** |
| Assign checker then maker | Already holds `payment_approver`, add `payment_preparer` | **DENY** |
| Assign reader with maker | Already holds `payment_preparer`, add `payment_reader` | **PERMIT** if other policies pass |
| Approver and auditor | Holds `payment_approver`, add `payment_auditor` | **DENY** |
| Preparer and auditor | Holds `payment_preparer`, add `payment_auditor` | **PERMIT** under illustrative constraints |
| Inherited role | Holds `payment_preparer`, add `senior_approver` | **DENY**, effective roles include approver |
| Hierarchy change | Add edge `senior_approver → approver` while users hold maker | Detect violation before publish |
| New group mapping | IdP group grants approver to user holding maker | Do not materialize effective role violating SSD |
| Equivalent renamed role | New role has approve permission but is outside SSD group | Policy review catches equivalent grant path |
| Two independent tenants | Preparer in T1, approver in T2 | May be valid if SSD is strictly tenant-scoped |
| Global constraint | Same user holds conflicting roles across two tenants under global rule | **DENY** if global policy specifies |
| Self-grant | Admin assigns role to self | **DENY** per illustrative admin rule |
| Wrong-tenant admin | Admin of T1 grants role to target in T2 | **DENY** |
| Admin lacks grant authority | Viewer actor calls role assignment API | **DENY** |
| Stale MFA | Admin has authority but MFA expired | **DENY/step-up**, no grant |
| Inactive user | Target is no longer active | **DENY** |
| Role already assigned | Add duplicate role | Do not create duplicate; explicit contract handling |
| Wrong role version | Client sends stale version | Do not overwrite newer change |
| Two concurrent admins | One grants maker, the other grants checker | At most one transaction commits, no SSD violation |
| Alternate HTTP entry point | GraphQL/bulk/legacy API grants role | Must not bypass SSD |
| SCIM/directory sync | External group adds conflicting role | Must not materialize grant violating policy |
| Mid-transaction rollback | Error after INSERT before COMMIT | No partial grant remains |
| Remove maker then grant checker | Role transition inside transaction per policy | **PERMIT**, no committed state violates SSD |
| DSD does not replace SSD | User has two assigned roles but only activates one | Still **DENY** if policy is SSD |
| Self-approve transaction | Payment created by actor despite valid role | **DENY** per transaction SoD rule |
| Two accounts for same person | One account maker, the other checker | Must apply identity-linkage policy if two real humans required |
| Service account bypass | Worker approves without checking creator/authorization | Integration test detects missing PEP path |
| Platform admin bypass | Admin role used as `allowAll` | **DENY** without separately governed exception |
| Stale role cache | Cache misses active maker | Do not grant checker based on stale cache |
| PDP/PIP failure | Cannot read current roles/hierarchy | **Fail closed**, do not grant role |
| Invalid policy | Hierarchy cycle, unknown role, invalid constraint | Block publish or **DENY** at runtime |
| Mandatory audit failure | Cannot guarantee recording role-grant event | Do not commit violating contract; durable outbox |
| Cross-tenant object | Approver of T1 calls approve on T2 payment | **DENY** |
| TOCTOU on payment | Payment changes state after authorization | Conditional update blocks invalid commit |

**Unit tests** verify constraint groups, hierarchy closure, actor authority, tenant, and policy version. **Integration tests** must run two role-grant requests in parallel, check the DB after commit, test GraphQL/SCIM/worker flows, revocation/caches, and business APIs; never rely solely on UI mocks.

### Practice exercise

In tenant `T1`, the following constraints exist:

```text
SSD_1: {payment_preparer, payment_approver}, maxAssigned = 1
SSD_2: {payment_approver, payment_auditor}, maxAssigned = 1

senior_approver inherits payment_approver
```

Lan currently holds `payment_preparer`, Binh holds `payment_approver`, and An holds `payment_auditor`. A valid admin in `T1` requests:

1. Assign `payment_auditor` to Lan.
2. Assign `senior_approver` to Lan.
3. Assign `payment_auditor` to Binh.
4. Assign `payment_preparer` to An.
5. Assign `payment_approver` to Lan in tenant `T2`, where Lan has no roles and another authorized admin performs the grant.
6. Accept a request to approve a payment created by Binh himself while Binh currently holds the `payment_approver` role.

**Answers and explanations:** (1) **May PERMIT** under the two SSD groups since `preparer` does not conflict with `auditor`; actor authorization is still required. (2) **DENY** because `senior_approver` inherits `payment_approver`, which conflicts with `preparer`. (3) **DENY** under SSD_2. (4) **May PERMIT** under the two illustrative constraints since `auditor` does not conflict with `preparer`. (5) **May PERMIT** if SSD is only tenant-scoped and `T2` is independent; if global SSD applies, further evaluation is needed. (6) **DENY** under **transaction SoD** if policy forbids self-approval: a valid approver role does not allow approving a payment one created.

## 12. Key takeaways

- **SSD protects the assigned role set**, not just active roles in a session. Adding a conflicting role must be **rejected before commit**.
- **DSD controls activated roles**, whereas the rule requiring **two different people on a transaction** belongs to resource/history-based business checks; the three layers complement one another.
- **Constraints must declare the role set, cardinality, and scope**. Compute **inherited roles**, group-derived roles, and all grant channels; renamed roles or roles given new permissions also require review.
- **RBAC is the baseline permission; ABAC, object-level, and tenant boundaries remain mandatory** when executing actions. SSD does not replace creator/approver checks, state, MFA, or limits.
- **Role grants/revocations must be serialized in a transaction** with versioning/fencing, deny-by-default, and auditing; two concurrent requests must never produce a prohibited role combination.
- **Policy lifecycle, caches, service accounts, admins, and alternate accounts** can all invalidate SSD if left uncontrolled; test real access paths and audit periodically.
