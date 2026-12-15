# Conflicting role: Detecting and controlling conflicting roles in Separation of Duties

## 1. What is a conflicting role and why is it dangerous?

A **conflicting role** situation occurs when a subject is assigned or uses roles that grant **permissions that should not coexist or should not be exercised together** under a **Separation of Duties (SoD)** policy. The goal is to prevent one person from independently completing an entire sensitive workflow that ought to have an independent person or function checking it.

For example, a multi-tenant payment system has two roles:

```text
payment_initiator@T1:
  - payment:create
  - payment:submit

payment_releaser@T1:
  - payment:release
```

If the same person can both create a payment order and self-release the funds without independent control, the risk of fraud and human error increases. Depending on organizational policy, the system may:

- **Forbid simultaneous ownership** of `payment_initiator` and `payment_releaser` within the same tenant.
- Or **allow owning both** because staff need to cover multiple duties, while **forbidding releasing any payment that the same person created**.

These two approaches differ: the first is **Static Separation of Duties (SSoD)**, and the second is **Dynamic Separation of Duties (DSoD)**. There is no single answer for every organization; risk, scope, and business processes must be defined before choosing.

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, this topic connects RBAC/ABAC, tenant- and object-level permissions, the **subject – action – resource – context** model, server-side enforcement, policy management, auditing, and access-vulnerability testing. **Holding a valid role does not mean being permitted to execute an action on every transaction.**

### Learning objectives

After this lesson, learners can:

1. Explain **role conflicts**, **permission conflicts**, and **workflow-operation conflicts**.
2. Distinguish SSoD, DSoD, and action-history checks (*history-based SoD*).
3. Design a conflicting-role matrix with tenant/project scopes, time bounds, and controlled exceptions.
4. Compute conflicts over **effective roles/permissions**, including permissions inherited from groups, role hierarchies, or permission bundles.
5. Enforce controls at role-assignment time and transaction-execution time, including concurrent changes and revoked permissions.
6. Produce audit evidence and test bypass paths such as secondary APIs, indirect roles, alternate accounts, caches, and background jobs.

## 2. Roles, permissions, entitlements, and access decisions

To detect conflicts, first distinguish the following layers:

| Component | Question | Example |
| --- | --- | --- |
| **Role definition** | Which permissions does the role include? | `payment_releaser → payment:release` |
| **Role binding** | Who is assigned the role in which scope? | `u17 → payment_releaser@T1` |
| **Group/inheritance** | Which roles come from groups/parent roles? | `payment_supervisor → payment_releaser` |
| **Effective permission** | After resolving all grant paths, which actions can the subject be evaluated for? | `payment:create`, `payment:release` |
| **SoD policy** | Which combinations of roles/actions are forbidden? | `initiator` and `releaser` must not coexist |
| **ABAC/object rule** | Is the specific transaction valid? | Cannot release a payment created by oneself |
| **PDP decision** | Is the current request permitted or denied? | `DENY` despite holding `payment:release` |
| **PEP** | Who enforces the decision on the server? | API/worker/service blocks the operation |

Do not use a single `isAdmin` variable or role name as sole proof. A `tenant_admin@T1` cannot automatically bypass SoD, process T2 data, or approve transactions they created, unless policy explicitly defines and approves an exception.

### Conflicts are not only in role names

Two differently named roles can still conflict if they contain equivalent permissions or permissions whose combination is dangerous. For instance, `role_grant_admin` can grant privileges to others; `policy_publisher` can publish permissive policies. When the same actor holds both permissions, they can create and deploy a privilege change without independent review.

Conversely, two roles that both contain `document:read` generally **do not create a conflict merely because they share a permission**. The real risk path must be identified rather than arbitrarily banning roles by name.

## 3. SSoD, DSoD, and History-based SoD

| Control form | Check timing | Illustrative rule | Suitable scenario |
| --- | --- | --- | --- |
| **Static SoD** | When creating/modifying entitlements, roles, or groups | Do not simultaneously assign `payment_initiator` and `payment_releaser` in T1 | Fixed separation of duties, high risk |
| **Dynamic SoD** | When activating roles or executing actions | Do not release a `payment` created by the actor themselves | Staff cover multiple duties, but each transaction must be independent |
| **History-based SoD** | Considers prior actions within the same workflow | Whoever modified the beneficiary cannot approve that payment | Prevents role-switching or timing tricks to self-approve |
| **Cardinality / n-of-m** | When assigning roles or approving | Require two independent approvers before release | Four-eyes, quorum, high-value payments |

**SSoD does not automatically replace DSoD.** Two people with different roles can still collude deliberately, and an account with temporarily granted roles can evade limits if the workflow checks only current roles. **Nor does DSoD automatically replace SSoD** when the business wants no single actor to simultaneously possess two risky capabilities.

### Four-eyes example

A payment order has:

```text
payment.createdBy = u17
payment.amountMinorUnits = 90_000_000
payment.status = pending

Requirement:
  payment:release
  AND actor != createdBy
  AND actor has releaser permission@correct tenant
  AND MFA still valid
```

Here, `actor != createdBy` is a **transaction rule** that cannot be guaranteed solely by a role-name matrix. If one person uses two accounts, comparing two `userId` values may not suffice: the system may need a verified **person identity**, controls against self-approval via alternate accounts, fraud monitoring, and HR processes.

## 4. Risk-based conflicting role matrix

A matrix is a starting point, not a sufficient model for every complex combination:

| Role A | Role B | Risk when held together | Suggested control |
| --- | --- | --- | --- |
| `payment_initiator` | `payment_releaser` | Create and self-disburse | Same-tenant SSoD or strict per-transaction DSoD |
| `role_grant_admin` | `policy_publisher` | Self-create and publish privilege-escalation paths | SSoD, dual approval for changes |
| `vendor_editor` | `vendor_payment_approver` | Change beneficiary account then approve payout | History-based SoD and review of vendor changes |
| `invoice_creator` | `invoice_approver` | Create then self-approve invoices | DSoD `createdBy != approver` or SSoD based on risk |
| `audit_log_admin` | `security_auditor` | Alter logging system and self-certify audit | Separate operational and audit permissions |
| `backup_operator` | `backup_reviewer` | Restore/alter data and self-verify | Separate approval, immutable audit |

**All of these are policy examples**, not pairs universally mandated to be banned by every regulation. An organization might apply SSoD to large payments while using object-level DSoD for internal vouchers. Record the choice and rationale.

### Conditions to make a rule meaningful

```text
ConflictRule {
  id,
  leftRole,
  rightRole,
  scope,            // tenant | project | global
  enforcement,      // assignment | activation | transaction
  risk,
  owner,
  version
}
```

The scope of a conflict must be explicitly specified. An actor may be `payment_initiator@T1` and `payment_releaser@T2` without violating **tenant-scoped SSoD** if the system strictly guarantees T1 permissions can never be used on T2. However, a **global** rule against cross-environment self-administration or a cross-tenant workflow may demand broader restrictions.

## 5. Tenant, project, and object: scope of conflict

In multi-tenant SaaS, both role bindings and conflicts are scoped:

| Case | Analysis |
| --- | --- |
| `u17: initiator@T1 + releaser@T1` | Conflicts if tenant-scoped SSoD forbids this pair |
| `u17: initiator@T1 + releaser@T2` | Not necessarily conflicting under tenant-scoped rules; still isolate both tenants |
| `u17: creator@project-P1 + approver@project-P2` | Depends on project-scoped rules and which project the object belongs to |
| `u17: admin@T1` and `platform_policy_publisher` | Must evaluate global/control-plane policy, not apply standard tenant rules blindly |
| `u17` uses T1 permission to approve T2 object | Blocked by tenant isolation even without a conflicting-role rule |
| Same person, two different user accounts | DSoD may need to recognize the same human if business requires independence |

**SoD does not replace tenant isolation**, and tenant isolation does not replace SoD. Tenant boundaries, permissions, and object state must be enforced alongside conflict policies.

### Writing clear invariants

```text
S1: Do not create a new role binding if effective roles after the change
    contain a prohibited SSoD conflict pair within the same scope.

S2: A transaction must not execute if the actor violates
    DSoD/history rules for that exact object/workflow.

S3: A role binding in another tenant must never become a role in
    verifiedActiveTenant due to wrong IDs or caching.

S4: Without a valid final PERMIT => no writes, no approvals,
    no file releases, no grant creation.

S5: If a required role/relationship source cannot be verified
    => do not assume there is no conflict.
```

## 6. Direct roles vs. effective roles: indirect grant sources

Checking only directly assigned roles can miss:

1. **Role hierarchy:** `payment_supervisor` implies `payment_releaser` permissions.
2. **Group membership:** a user in an IdP group receives `role_grant_admin` via group binding.
3. **Permission bundles:** a bundle referenced by a role or grant may contain permissions in a sensitive SoD zone.
4. **Delegated/JIT roles:** currently active temporary roles.
5. **Direct entitlements:** a dangerous action granted directly without going through a named role.
6. **Cross-service grants:** another service may grant the subject equivalent permissions.

Example:

```mermaid
flowchart LR
    U["u17"] -->|direct role| A["payment_initiator@T1"]
    U -->|group binding| G["group:finance-leads@T1"]
    G --> R["payment_supervisor@T1"]
    R -->|role hierarchy| B["payment_releaser@T1"]
    A --> C{"SSoD conflict"}
    B --> C
    C --> D["DENY role assignment/activation"]
```

A matrix that only sees `payment_initiator` and `payment_supervisor` will miss the conflict unless it **expands the role hierarchy** or inspects effective permissions.

**Key point:** "effective roles" must be computed from authoritative sources according to approved scopes and expiries. Clients cannot send `myRoles=["viewer"]` to hide a second role, and a PIP timeout does not mean the role does not exist.

## 7. Conflicting roles go beyond a simple pair

Role-pair matrices are helpful for basic examples, but some controls take these forms:

- **Mutual exclusion set:** at most one role in `{payment_initiator, payment_releaser, reconciliation_admin}`.
- **Cardinality constraint:** no more than a set number of sensitive roles in a scope.
- **Permission-set conflict:** risk exists if effective permissions contain both `user:grant-role` and `policy:publish`, even if the role names do not appear in the pair catalog.
- **Workflow conflict:** `payment:release` is forbidden if the actor ever modified `beneficiaryAccount` on that exact payment.
- **Order/history constraint:** the second approver must differ from the first approver and the creator.
- **Conditional conflict:** activates only when `amountMinorUnits` exceeds a threshold, data is restricted, or production administration is involved.

### Multi-role constraint example

```text
maxAssignedRoles(
  subject=u17,
  tenant=T1,
  roleSet={payment_initiator, payment_releaser, reconciliation_admin}
) <= 1
```

Or at runtime:

```text
canRelease(payment) when:
  actor has permission payment:release@tenant
  AND payment.status == pending
  AND actor is not creator
  AND actor never modified beneficiary account of that payment
  AND first approver differs from actor (if 2 people required)
```

For complex combinations, a simple role-based deny list can be **too narrow** or **over-block**. Express policies as concrete conditions and test boundary variants.

## 8. Governance workflow when assigning sensitive roles

In a sound workflow, assigning a role is itself a **function requiring authorization**, not merely a table update:

```mermaid
flowchart TD
    A["Admin proposes assigning role to subject"] --> B["Verify actor and target tenant"]
    B --> C["Verify actor has authority over the role/scope"]
    C --> D["Load all effective roles/grants from PIP"]
    D --> E["Simulate permission set after assignment"]
    E --> F{"Violates SSoD/SoD constraint?"}
    F -->|Yes| G["Do not write; record finding and respond appropriately"]
    F -->|No| H["Check workflow approval and expiry"]
    H --> I["Write binding with concurrency checks"]
    I --> J["Invalidate cache + audit"]
    J --> K["Verify effective permissions after write"]
```

Before assigning `role_grant_admin` to u17, check whether u17 already holds `policy_publisher` across **all grant sources**. Also verify that the **granter** has authority to grant that role; otherwise the role-grant endpoint itself becomes a privilege-escalation path.

### Operations that equally require control

| Operation | How can it cause a conflict? |
| --- | --- |
| Assigning a direct role | Creates a new SSoD pair |
| Adding a user to a group | Indirectly grants a prohibited role |
| Adding a role to a group | Opens permissions to all existing members |
| Changing role hierarchy | Causes other roles to inherit new permissions |
| Changing a permission bundle | Creates a dangerous permission combination without changing role names |
| Extending JIT/temporary grants | Creates time overlap between two conflicting permissions |
| Changing tenant/project scope | Causes two previously separate grants to take effect together |
| Creating service account users | Creates an actor unchecked by standard mechanisms |

**Checking SSoD only when someone clicks "Add role" is insufficient.** Every source that can alter effective roles must pass through an equivalent control or a periodic reconciliation mechanism with an incident response process.

## 9. Data model for conflicting roles

A minimal role and policy catalog might include:

| Field | Meaning |
| --- | --- |
| `roleId`, `roleVersion` | Specific role with change history |
| `permissionSet` | Actual granted actions, distinguishing sensitive functions |
| `conflictRuleId`, `policyVersion` | SoD invariant and approved version |
| `scopeType`, `scopeId` | Tenant/project/global |
| `leftRole`, `rightRole` | Pair disallowed from coexisting if using SSoD |
| `enforcementPoint` | Assignment/activation/transaction |
| `effectiveFrom`, `expiresAt` | Validity window, used for overlap checks |
| `source`, `grantedBy`, `approvedBy` | Provenance of grant and approval |
| `exceptionReference` | Time-bound exception, if policy allows |
| `revision` | Concurrency control, cache invalidation, and audit |

YAML **pseudocode** example, not a schema for a specific policy engine:

```yaml
policyId: payment-sod
version: 4
defaultEffect: DENY

roleConflicts:
  - id: same-tenant-payment-static
    enforcement: assignment
    scope: tenant
    roles: [payment_initiator, payment_releaser]
    allowCoexistence: false

  - id: role-grant-policy-publish-conflict
    enforcement: assignment
    scope: tenant
    roles: [role_grant_admin, policy_publisher]
    allowCoexistence: false

transactionRules:
  - id: no-self-release
    action: payment:release
    when:
      - resource.status == pending
      - subject.id != resource.createdBy
      - subject.id not_in resource.beneficiaryChangers
      - context.mfaVerified == true

roleSources:
  - direct
  - verified-idp-group
  - role-hierarchy
  - approved-temporary-grant

onMissingRequiredAttribute: DO_NOT_PERMIT
onPolicyOrPipFailure: DO_NOT_PERMIT
```

The expression `subject.id not_in resource.beneficiaryChangers` describes a rule that must be backed by authoritative historical data; **it is not universal syntax**. If the organization allows creator and approver roles to coexist while forbidding self-approval, do **not** also put that pair into `roleConflicts` as SSoD unless intending a stricter restriction.

## 10. Role-based SSoD vs. effective-permission SoD

Consider these situations:

| User's direct roles | Inferred effective permissions | Assessment |
| --- | --- | --- |
| `payment_initiator` | `payment:create`, `payment:submit` | No conflicting pair yet |
| `payment_initiator` + `payment_releaser` | Both `create` and `release` | Violates sample SSoD pair |
| `payment_initiator` + `payment_supervisor` | `supervisor` inherits `releaser` | Still violates if policy evaluates effective roles |
| `role_grant_admin` + `policy_publisher` | Grant roles and publish policies | Violates control-plane SoD pair |
| `invoice_creator` + `invoice_approver` | Both functions | May **not violate SSoD** if organization uses per-invoice DSoD |
| `payment_initiator@T1` + `payment_releaser@T2` | Permissions sit in two tenants | Does not violate tenant-scoped pair if no global rule applies |

*Inheriting* a role via hierarchy differs from *having equivalent permissions* from an independent bundle. To avoid gaps, designs should check **both policy role pairs** and **sensitive effective permission combinations** when required by policy. Neither should be treated as a complete substitute for the other.

## 11. TypeScript: role catalog and policy conflicts

The example below is **illustrative** code for tenant-scoped SSoD policy. The role catalog is fixed so unknown runtime inputs cannot become valid permissions.

```ts
const ROLE_IDS = [
  "payment_initiator",
  "payment_releaser",
  "payment_supervisor",
  "role_grant_admin",
  "policy_publisher",
  "invoice_creator",
  "invoice_approver",
  "document_reader",
] as const;

type RoleId = (typeof ROLE_IDS)[number];
type RoleBinding = {
  subjectId: string;
  tenantId: string;
  role: RoleId;
  active: boolean;
  validFromUtc: string;
  expiresAtUtc: string | null;
  source: "direct" | "verified-group" | "approved-temporary";
};
type ConflictPair = {
  id: string;
  left: RoleId;
  right: RoleId;
  scope: "tenant";
};

const CONFLICT_PAIRS: readonly ConflictPair[] = [
  {
    id: "payment-maker-checker",
    left: "payment_initiator",
    right: "payment_releaser",
    scope: "tenant",
  },
  {
    id: "access-admin-policy-publisher",
    left: "role_grant_admin",
    right: "policy_publisher",
    scope: "tenant",
  },
];

// Models only reviewed role hierarchies.
const IMPLIED_ROLES: Partial<Record<RoleId, readonly RoleId[]>> = {
  payment_supervisor: ["payment_releaser"],
};

type ConflictFinding = {
  ruleId: string;
  left: RoleId;
  right: RoleId;
  tenantId: string;
};
```

`RoleBinding.source="verified-group"` is only meaningful if the PIP/IAM **verified** group membership and validity. Clients cannot send an array of roles and claim it is a trusted snapshot. For global/project rules, data needs separate scope fields rather than silently reusing the tenant-scoped functions below.

## 12. TypeScript: expanding effective roles and detecting conflicts

An SSoD check must operate on **the set of roles effective in the same tenant and at the same time**, not solely the newly proposed role.

```ts
function parseCanonicalUtc(value: string): number {
  // Illustrative timestamps in UTC millisecond format.
  if (typeof value !== "string" ||
      !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$/.test(value)) {
    throw new Error("invalid-role-grant-time");
  }
  const ms = Date.parse(value);
  if (!Number.isFinite(ms) || new Date(ms).toISOString() !== value) {
    throw new Error("invalid-role-grant-time");
  }
  return ms;
}

function isBindingActiveAt(binding: RoleBinding, trustedNowMs: number) {
  if (typeof binding.active !== "boolean" ||
      !ROLE_IDS.includes(binding.role) ||
      (binding.source !== "direct" &&
       binding.source !== "verified-group" &&
       binding.source !== "approved-temporary") ||
      !Number.isFinite(trustedNowMs)) {
    throw new Error("invalid-binding-attributes");
  }
  const from = parseCanonicalUtc(binding.validFromUtc);
  const end = binding.expiresAtUtc === null
    ? Number.POSITIVE_INFINITY
    : parseCanonicalUtc(binding.expiresAtUtc);
  if (end <= from) throw new Error("invalid-binding-interval");
  return binding.active && from <= trustedNowMs && trustedNowMs < end;
}

function effectiveRolesAt(
  subjectId: string,
  verifiedTenantId: string,
  bindings: readonly RoleBinding[],
  trustedNowMs: number,
): ReadonlySet<RoleId> {
  const result = new Set<RoleId>();
  const visiting = new Set<RoleId>();

  function includeRole(role: RoleId) {
    if (visiting.has(role)) throw new Error("role-inheritance-cycle");
    if (result.has(role)) return;
    if (!ROLE_IDS.includes(role)) throw new Error("unknown-role");
    visiting.add(role);
    try {
      for (const implied of IMPLIED_ROLES[role] ?? []) {
        includeRole(implied);
      }
      result.add(role);
    } finally {
      visiting.delete(role);
    }
  }

  for (const binding of bindings) {
    if (binding.subjectId !== subjectId ||
        binding.tenantId !== verifiedTenantId) {
      throw new Error("mixed-subject-or-tenant-role-snapshot");
    }
    if (isBindingActiveAt(binding, trustedNowMs)) {
      includeRole(binding.role);
    }
  }
  return result;
}

function findTenantRoleConflicts(
  tenantId: string,
  effectiveRoles: ReadonlySet<RoleId>,
): readonly ConflictFinding[] {
  const conflicts: ConflictFinding[] = [];
  for (const rule of CONFLICT_PAIRS) {
    if (rule.scope === "tenant" &&
        effectiveRoles.has(rule.left) &&
        effectiveRoles.has(rule.right)) {
      conflicts.push({
        ruleId: rule.id,
        left: rule.left,
        right: rule.right,
        tenantId,
      });
    }
  }
  return conflicts;
}
```

When the PIP returns a **complete role snapshot**, this example can detect the indirect conflict `payment_initiator` + `payment_supervisor`, since `payment_supervisor` implies `payment_releaser`.

### Important inputs and limitations

- The functions above **do not authenticate the subject**, verify tenant membership, or load groups from IAM. Those steps are the responsibility of a trusted PEP/PIP.
- `validFromUtc` and `expiresAtUtc` form a half-open interval `[start, end)`; a grant expires **exactly at** `expiresAtUtc`.
- The role hierarchy is **assumed to be governed**. Runtime validators must still block cycles, non-existent roles/permissions, timed-out group sources, mixed scopes, and incomplete snapshots.
- `effectiveRolesAt` checks roles at **the current point in time**. To prevent conflicts when two grants take effect in the future, check **overlapping time intervals**, not just today's snapshot.
- Role-pair checks do not cover **permission bundle conflicts**, cardinality, or history-based SoD; those require additional rules.

### Computing grant interval overlap when SSoD considers the future

A temporary `initiator` role valid `[09:00, 12:00)` and a `releaser` role starting `[12:00, 18:00)` **do not overlap** under half-open interval semantics. But if `releaser` starts at `11:59`, there is an interval where both roles are active. This can be determined by:

```text
overlaps(a, b) = max(a.start, b.start) < min(a.end, b.end)

For unbounded end, use +infinity in the calculation,
but only after validating timestamps and confirming policy allows no expiry.
```

If roles are inherited via groups or hierarchies, evaluate the intervals during which **the entire grant path is actually effective**, not just `expiresAtUtc` of a direct binding. Run this interval check when scheduling future grants or extending JIT grants.

## 13. Evaluating the proposed role before assignment: do not look only at current state

A permission-granting operation must compute **the hypothetical post-change state**:

```ts
type GrantRoleInput = {
  adminActorId: string;
  targetSubjectId: string;
  verifiedTenantId: string;
  proposedRole: RoleId;
  proposedBinding: RoleBinding;
  existingBindings: readonly RoleBinding[];
  trustedNowMs: number;
};

function checkProposedRoleAssignment(input: GrantRoleInput) {
  if (input.proposedBinding.subjectId !== input.targetSubjectId ||
      input.proposedBinding.tenantId !== input.verifiedTenantId ||
      input.proposedBinding.role !== input.proposedRole) {
    throw new Error("proposed-binding-scope-mismatch");
  }
  // Caller already checked adminActorId's permission for tenant:grant-role.
  // PIP must load complete existingBindings, including evaluated group/JIT grants.
  const future = [
    ...input.existingBindings,
    input.proposedBinding,
  ];
  const roles = effectiveRolesAt(
    input.targetSubjectId,
    input.verifiedTenantId,
    future,
    input.trustedNowMs,
  );
  return findTenantRoleConflicts(input.verifiedTenantId, roles);
}
```

**Do not call this function and then immediately write to the DB as a separate unprotected operation.** Two requests granting two conflicting roles to the same user can concurrently read the old state, both return "no conflict," and both commit. Locking/serializable transactions or a unified atomic write mechanism across all role-changing sources is required.

### Granted but unactivated roles

If the SSoD policy prohibits **simultaneous ownership**, check not only roles **active today** but also **overlaps of future grant intervals** and unactivated roles that may be enabled automatically. If the policy only forbids **simultaneous activation**, another rule set must ensure they are not activated together and roles in other sessions are not used to bypass controls.

Do not use `status=draft` on a role grant as a reason to skip review if a background job will later activate the grant automatically.

## 14. SQL and transactions: preventing two concurrent role grants

Design example for a system storing role bindings in **one PostgreSQL database**. Initial tables:

```text
tenant_subjects(tenant_id, subject_id, ...)
tenant_role_bindings(tenant_id, subject_id, role_id, active, ...)
```

Pseudocode for the role-grant workflow:

```sql
BEGIN;

-- Lock a common stable record for all role changes of subject@tenant.
SELECT tenant_id, subject_id
FROM tenant_subjects
WHERE tenant_id = :verified_tenant_id
  AND subject_id = :target_subject_id
FOR UPDATE;

-- After holding the lock, reload current role bindings;
-- do not use a snapshot from an earlier request.
SELECT role_id, active, valid_from_utc, expires_at_utc
FROM tenant_role_bindings
WHERE tenant_id = :verified_tenant_id
  AND subject_id = :target_subject_id
FOR UPDATE;

-- Service checks full SSoD policy and related permission sources.
-- If conflict or unverifiable => ROLLBACK.

INSERT INTO tenant_role_bindings (
  tenant_id, subject_id, role_id, active, valid_from_utc
)
VALUES (
  :verified_tenant_id, :target_subject_id, :approved_role,
  TRUE, CURRENT_TIMESTAMP
);

COMMIT;
```

This is a **pattern explaining the mechanism**, not an SQL script that automatically guarantees SoD if run verbatim. Assumptions that must be stated explicitly:

1. The `tenant_subjects` row **already exists** and is locked with `FOR UPDATE`; if no row exists, do not proceed with INSERT.
2. **Every writer** capable of granting/modifying roles for the same subject@tenant must use **the same serialization mechanism**. If group sync or another service writes bypassing the lock, SoD can be broken.
3. The conflict check must happen **after acquiring the lock and loading fresh facts**, before INSERT; an application layer catching exceptions/timeouts must not skip the check.
4. The app must also verify **the actor holds `tenant:grant-role`**, whether the role is grantable, approvals, SoD exceptions, tenant membership, and validity windows.
5. External role sources (IdP, groups, hierarchies, temporary grants) require their own consistency mechanisms. A local DB lock **cannot lock an external IAM**.
6. Needs unique constraints/idempotency for duplicate bindings, appropriate version/audit events, and contention tests under real isolation levels.

If you cannot ensure all writers share the same lock, consider a **single-writer entitlement service**, serialized queues/transactions, or use-time DSoD enforcement as an **additional layer**, without treating SSoD as unconditionally guaranteed.

## 15. Dynamic SoD: valid role, yet transaction still DENIED

Under DSoD, an actor may hold both `invoice_creator` **and** `invoice_approver` roles, but must not approve an invoice they created themselves. Policy may also prohibit anyone who edited the payee's account, a delegate of the creator, or an actor who participated in a prior approval.

```mermaid
sequenceDiagram
    actor User as Approver
    participant PEP as API / PEP
    participant PIP as Membership + Invoice + History PIP
    participant PDP as PDP
    participant DB as Database
    User->>PEP: POST /invoices/INV-42/approve
    PEP->>PIP: Load roles, tenant, owner, state, history, MFA
    PIP-->>PEP: Context with provenance and version
    PEP->>PDP: invoice:approve on INV-42
    PDP-->>PEP: PERMIT / DENY / evaluation error
    alt Valid PERMIT
        PEP->>DB: UPDATE checking state/owner/version
        DB-->>PEP: Commit or conflict
    else Not PERMIT
        PEP-->>User: Do not execute approve
    end
```

### Rule for approving an invoice

```text
canApproveInvoice(subject, invoice, context) =
  authenticated(subject)
  AND membershipActive(subject, verifiedTenant)
  AND hasPermission(subject, "invoice:approve", verifiedTenant)
  AND invoice.tenantId == verifiedTenant
  AND invoice.status == submitted
  AND subject.id != invoice.createdBy
  AND subject.id not_in invoice.sensitiveEditors
  AND invoice.amountMinorUnits <= approvedLimit(subject)
  AND current MFA satisfies policy level
  AND no approval history/quorum violation
```

A condition `subject.id != invoice.createdBy` is a minimal example and **does not replace** checking for the same human using multiple accounts or delegation. Limits, owner, and history must be supplied by a trusted PIP, not from the request body.

## 16. TypeScript: evaluator for object-level DSoD

The following TypeScript focuses on the decision for **a single action**. Assume an adapter has already authenticated the session, verified the active tenant, loaded roles and the invoice, validated the schema, and evaluated MFA from trusted sources.

```ts
type InvoiceStatus = "draft" | "submitted" | "approved" | "paid";
type Invoice = {
  id: string;
  tenantId: string;
  createdBy: string;
  status: InvoiceStatus;
  sensitiveEditorIds: readonly string[];
  amountMinorUnits: number;
  version: number;
};
type ApproveInput = {
  subjectId: string;
  verifiedTenantId: string;
  action: string;
  membershipActive: boolean;
  roles: ReadonlySet<RoleId>;
  invoice: Invoice | null;
  mfaVerified: boolean;
  amountLimitMinorUnits: number;
};
type Decision =
  | { effect: "PERMIT"; reasonCode: string }
  | { effect: "DENY"; reasonCode: string };

function evaluateInvoiceApproval(input: ApproveInput): Decision {
  const deny = (reasonCode: string): Decision =>
    ({ effect: "DENY", reasonCode });

  if (input.action !== "invoice:approve") return deny("wrong-action");
  if (input.membershipActive !== true) return deny("inactive-membership");
  const invoice = input.invoice;
  if (!invoice) return deny("invoice-not-found");
  if (invoice.tenantId !== input.verifiedTenantId) {
    return deny("tenant-mismatch");
  }
  if ((invoice.status !== "draft" &&
       invoice.status !== "submitted" &&
       invoice.status !== "approved" &&
       invoice.status !== "paid") ||
      !Number.isSafeInteger(invoice.version) ||
      !Number.isSafeInteger(invoice.amountMinorUnits) ||
      !Number.isSafeInteger(input.amountLimitMinorUnits) ||
      input.amountLimitMinorUnits < 0 ||
      !Array.isArray(invoice.sensitiveEditorIds) ||
      typeof input.mfaVerified !== "boolean") {
    throw new Error("invalid-approval-attributes");
  }
  // invoice_approver is checked here; role source must be complete,
  // tenant-accurate, and not invalidated.
  if (!input.roles.has("invoice_approver")) {
    return deny("missing-approver-role");
  }
  if (invoice.status !== "submitted") return deny("invalid-invoice-state");
  if (invoice.createdBy === input.subjectId ||
      invoice.sensitiveEditorIds.includes(input.subjectId)) {
    return deny("maker-checker-or-history-conflict");
  }
  if (invoice.amountMinorUnits < 0 ||
      invoice.amountMinorUnits > input.amountLimitMinorUnits) {
    return deny("approval-limit-exceeded");
  }
  if (input.mfaVerified !== true) return deny("mfa-required");
  return { effect: "PERMIT", reasonCode: "independent-approval-allowed" };
}
```

**This is an illustrative policy function**, not complete banking logic. `sensitiveEditorIds` is only meaningful if edit history is **complete, tamper-resistant, and bound to the exact invoice**. For controls needing separation of **real humans**, use a principal/person identity and an approved account-linking workflow rather than comparing only `userId`.

If history, roles, invoice state, or MFA cannot be loaded due to an error, **never turn the error into `PERMIT`**. An engine may return `INDETERMINATE`; the PEP must still block the operation.

## 17. Conditional writes: preventing state changes between check and commit

Consider a case where the PDP returned `PERMIT` for `invoice:approve`, but another flow changed the invoice to `paid`, or the actor just lost `invoice_approver`. This is **TOCTOU (time-of-check to time-of-use)**: a decision made on a stale snapshot may no longer hold at execution time.

PostgreSQL example:

```sql
-- :actor_id, :verified_tenant_id come from verified session/tenant.
-- MFA, limits, and full history must be enforced per policy.
UPDATE invoices AS i
SET status = 'approved',
    approved_by = :actor_id,
    approved_at = CURRENT_TIMESTAMP,
    version = i.version + 1
WHERE i.id = :invoice_id
  AND i.tenant_id = :verified_tenant_id
  AND i.status = 'submitted'
  AND i.created_by <> :actor_id
  AND i.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_role_bindings AS b
    WHERE b.tenant_id = :verified_tenant_id
      AND b.subject_id = :actor_id
      AND b.role_id = 'invoice_approver'
      AND b.active = TRUE
      AND b.valid_from_utc <= CURRENT_TIMESTAMP
      AND (
        b.expires_at_utc IS NULL
        OR CURRENT_TIMESTAMP < b.expires_at_utc
      )
  )
RETURNING i.id, i.status, i.version;
```

The conditions above **do not check** who changed the beneficiary, full effective roles from IdP/groups, MFA, or limits. Those conditions must be enforced and kept consistent with the commit point per the chosen system model. If DB and IAM live in separate sources, a single transaction will not automatically cover external entitlement changes.

`UPDATE` returning **0 rows** means no update was committed by this statement; it could be due to wrong state/version, an expired role, or an out-of-scope object. The response should choose `403`, `404`, or `409` per contract while avoiding confirming whether another tenant's object exists.

### DSoD with two approvers

If a transaction requires two approvers, the system can use a table `approvals(payment_id, actor_person_id, step, status, revision)`, a unique constraint per person/transaction, and a transaction checking step/authorization. Having two `roles` or two `sessions` **does not mean two independent people**. For large amounts, check distinct persons, step state, and prior approvals at commit.

## 18. Static SoD, role activation, and permissions at time of use

Some RBAC systems let a user hold multiple assigned roles while only **activating one role set** per session or task. This can support DSoD:

```text
Assigned roles: [payment_initiator, payment_releaser]
Activated roles at operation A: [payment_initiator]
Activated roles at operation B: [payment_releaser]
```

However, **merely switching activated roles is not enough** to prevent self-approval if the actor uses initiator to create a payment and then switches to releaser. A history-bound rule on **the specific object** is required.

| Mechanism | Solves self-approval? | Why? |
| --- | --- | --- |
| Blocking two roles from simultaneous assignment | Possible, under strict SSoD | No single actor holds both roles |
| Allowing only one role activated at a time | **Insufficient** | Actor can switch roles between steps |
| Comparing `createdBy != actorId` at approve | Effective for a single actor ID | Needs alternate-account/delegation protection if applicable |
| Checking `beneficiaryChangedBy` history | Adds another guardrail | Blocks actors who modified sensitive data |
| Two distinct-person approvers | Supports quorum | Requires identity linking and atomic checks |

**SSoD and DSoD must be clearly explained to users/administrators**: "cannot hold simultaneously" differs from "may hold both, but cannot perform both steps on the same transaction."

## 19. Exceptions and emergency access must not become bypasses

In practice, staff coverage, incident response, or emergencies occasionally arise. **Just-in-Time (JIT)** or **break-glass** workflows may temporarily elevate privileges, but exceptions must have their own policy.

A valid exception should state:

1. **Reason/ticket:** specific request with an accountable owner.
2. **Actor:** real identity, not an untraceable shared account.
3. **Scope:** minimal tenant, action, resource, or resource set.
4. **Duration:** `validFromUtc`/`expiresAtUtc`, never indefinite.
5. **Approval:** independent approval scaled to risk; no self-approved exceptions.
6. **Non-bypassable guardrails:** tenant isolation, restricted data, token/MFA, and mandatory global policies.
7. **Audit and review:** activity logging, appropriate alerts, post-use review.
8. **Revoke/rollback:** automatic expiration mechanism and verification of effective permissions.

Do not put `if (isEmergency) return true` at the top of an evaluator. If a policy allows an SSoD exception, **scope it precisely to the waived rule**, rather than bypassing all authorization.

### What if no second person is available during an emergency?

The business can define compensating controls: extremely narrow permissions for a short duration, immutable auditing, real-time monitoring, subsequent independent review, and transaction limits. That is an approved risk decision, **not automatically equivalent to guaranteeing two-person control**.

## 20. PEP, PDP, PIP, and PAP in conflicting-role governance

| Component | Responsibility when **assigning roles** | Responsibility when **executing actions** |
| --- | --- | --- |
| **PEP** | Blocks unauthorized/conflicting role grants at IAM API | Blocks action if SoD/object/tenant decision is not PERMIT |
| **PDP** | Evaluates whether actor may grant role, SoD pairs/constraints, scope | Evaluates role, object, workflow history, MFA, limits, explicit deny |
| **PIP** | Supplies effective roles, groups, hierarchy, grants, expiry | Supplies object creator, state, edit history, ACL |
| **PAP** | Manages SoD policy/matrix, versions, approvals, exceptions | Publishes policy/combining rules and rollback procedures |

```mermaid
flowchart TD
    A["SoD rule/policy version published by PAP"] --> B["PDP"]
    C["Role grants, groups, hierarchy from PIP"] --> B
    D["Object/transaction history from PIP"] --> B
    E["PEP assigns role or executes action"] --> B
    B --> F{"Valid final PERMIT?"}
    F -->|No / error| G["PEP does not write or execute"]
    F -->|Yes| H["PEP enforces preconditions at commit"]
    H --> I["Audit decision and execution outcome"]
```

A policy engine may return `PERMIT`, `DENY`, `NOT_APPLICABLE`, or `INDETERMINATE`. Under any combining semantics, **an allowing rule must never override mandatory deny guardrails or tenant boundaries**. A non-applicable rule does not automatically yield `PERMIT`.

## 21. Role revocation, caching, and concurrent changes

Roles may be revoked while tokens, caches, or workers still carry stale information:

| Cached data type | Risk | Conditions that should apply |
| --- | --- | --- |
| Effective role set | Fails to detect new conflict from group/hierarchy | Revision/source, invalidation on group/role changes |
| SoD decision | Stale `PERMIT` used after a new role grant | Keyed by subject, tenant, action, policy/role revision |
| Role binding | Revocation not yet visible in PIP | TTL and consistency level aligned with risk |
| Transaction history | Unaware actor edited beneficiary | Event/version or up-to-date history data |
| Object state | Re-approving an already approved transaction | Version and commit-time preconditions |
| JIT exception | Expired exception still accepted | TTL not exceeding `expiresAtUtc`; revocation |
| Session role activation | Different role activated while decision cache stays stale | Keyed by activation and valid context |

**A subtle bug:** SSoD rules are checked before adding a user to a group, but a subsequent change to the group-to-role mapping puts the effective role set into conflict. Audits must observe *effective access* after indirect changes, not just the direct role-assignment screen.

### Consistency requirements

Organizations must define:

- When a sensitive role is revoked, how soon must the PEP stop permitting?
- When assigning a role, which role/policy version must the PDP see?
- Is there a single authoritative write source or multiple (IAM, IdP, app DB)?
- If the PIP returns an incomplete snapshot due to timeout, does evaluation fail closed?
- When two admins assign conflicting roles concurrently, does locking/serialization prevent both from committing?

For sensitive actions, do not design infinite `PERMIT` caches or ignore grant expiration limits.

## 22. SoD in secondary APIs, background jobs, workflows, and identity changes

A correct rule on `/invoices/:id/approve` is insufficient if the same action is reachable via:

- GraphQL mutations or other JSON-RPC operations.
- Admin consoles, CLIs, or legacy API versions.
- Bulk approvals/imports.
- Message consumers, scheduled jobs, batch processors.
- Workflow engines automatically transitioning states.
- Service accounts with privileges acting on behalf of users.
- Exports/reconciliation or policy/grant management APIs.

For background jobs, a payload `{ authorized: true }` does not prove permissions remain valid at execution time. Explicitly decide between **authorize-at-request** and **authorize-at-use** per business needs; for approval/payment operations with hard-to-reverse impact, roles, actors, and workflow typically need checking at commit time.

### Service accounts and delegated actors

If a worker uses a shared service account holding `payment:release`, the system still needs to know **who proposed it**, which role/tenant was used, and whether that person has a prohibited maker/checker relationship. Do not compare `payment.createdBy` against `serviceAccountId` and conclude two different people acted. That is a form of **confused deputy**, where a privileged service acts on behalf of an insufficiently authorized actor.

For intentional automated system actions (scheduled releases), define an **automation principal** and dedicated policy, with scope and approval; do not impersonate an independent human approver.

## 23. Auditing: explaining conflicts and execution outcomes

Logs must distinguish **role-grant proposal**, **conflict evaluation result**, **committed entitlement change**, and **permission-use decision on a transaction**.

Internal audit example for a blocked role assignment:

```json
{
  "event": "authorization.sod_role_assignment",
  "requestId": "req-531",
  "actorId": "admin-7",
  "targetSubjectId": "u17",
  "tenantId": "T1",
  "requestedRole": "payment_releaser",
  "decision": "DENY",
  "reasonCode": "static-sod-conflict",
  "conflictRuleId": "payment-maker-checker",
  "conflictingEffectiveRole": "payment_initiator",
  "policyVersion": 4,
  "enforcement": "NOT_COMMITTED"
}
```

Audit example for a denied DSoD action:

```json
{
  "event": "authorization.sod_transaction_decision",
  "requestId": "req-532",
  "actorId": "u17",
  "tenantId": "T1",
  "action": "invoice:approve",
  "resourceId": "INV-42",
  "decision": "DENY",
  "reasonCode": "maker-checker-or-history-conflict",
  "policyVersion": 4,
  "executionResult": "NOT_EXECUTED"
}
```

**Do not log bank details, unnecessary sensitive amounts, tokens, passwords, or full transaction histories.** SoD events can be sensitive because they reveal organizational structure and roles, so access to view audits must itself be properly authorized by tenant and function.

### Useful metrics

| Metric | Meaning |
| --- | --- |
| Grant proposals blocked by SSoD | Tracks role-assignment enforcement |
| DSoD `DENY` transactions | Detects self-approval attempts or unclear workflows |
| Conflicts in effective-role reconciliation | Finds missed indirect grants |
| Active/overdue JIT exceptions | Controls temporary privileges |
| Revoke-to-enforcement latency | Measures permission-revocation delay |
| PIP/PDP errors/fail-closed events | Detects operational or policy errors |
| Open findings and PASS retests | Tracks remediation and auditing |

`DENY` counts alone do not prove malicious intent; they may indicate stale UIs, delayed role updates, or unclear processes. Correlate by activity and risk rather than jumping to conclusions from a single event.

## 24. Anti-patterns and fixes

| Anti-pattern | Consequence | Solution |
| --- | --- | --- |
| Comparing only directly assigned roles | Misses groups/hierarchies/JIT | Compute effective roles from complete sources |
| Letting `tenant_admin` bypass all SoD | Self-granting and self-approving | Separate exception policy, independent review |
| SoD only in role-grant UI | API/IdP sync still creates conflicts | Enforcement at write source and reconciliation |
| Checking role pairs without permission bundles | Sensitive permission combinations stay hidden | Permission-level conflict rules |
| Forbidding creator/approver roles without checking transaction history | Role switches or alternate paths bypass the rule | DSoD/history-based controls |
| Comparing `createdBy` against worker service account | Worker becomes a fake checker | Preserve proper delegated actor/principal |
| Granting roles after check without transaction | Race: two conflicting roles granted concurrently | Serialized writes/locks and rechecks |
| Ignoring future validity of grants | Two roles overlap when activation job runs | Interval overlap validation |
| Ignoring tenant when checking conflicts | Wrongful blocks or cross-tenant allows | Accurate scope, separate global policies |
| `catch(PipError) { return allow; }` | Evaluation failure turns into a grant | No execution without PERMIT |
| Approving by role without checking object state/owner | Re-approval or self-approval | PEP/PDP + DB preconditions |
| Protecting only REST, forgetting bulk/GraphQL/jobs | Bypass via secondary APIs | Domain/service-boundary enforcement |
| Caching SoD `PERMIT` without role/policy version | Stale permissions used after revoke/new grant | Revision, TTL, and invalidation |
| Non-expiring, self-approved exceptions | Separation of duties neutralized | JIT scope/expiry/approval/audit |
| Treating audit `PERMIT` as committed transaction | False evidence | Record decision and commit outcome separately |

## 25. Conflicting role test matrix

Tests must cover **role grants, role activation, specific transactions, and secondary execution paths**. A `DENY` result passes only if **no unauthorized grant or side effect occurs**.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| CR01 | u17 holds only `payment_initiator@T1` | No current conflict pair |
| CR02 | Assign `payment_releaser@T1` to u17 already holding initiator@T1 | Blocked by SSoD |
| CR03 | u17 is releaser@T2, initiator@T1 | Under tenant-scoped policy not automatically conflicting; still isolate tenants |
| CR04 | u17 holds `payment_supervisor@T1` implying releaser, assigned initiator | Indirect conflict detected |
| CR05 | u17 has releaser via IdP group | Conflict detected when adding initiator |
| CR06 | Group membership expired | Do not treat grant as active outside policy |
| CR07 | Two conflicting roles have overlapping future intervals | Blocked if SSoD forbids interval overlap |
| CR08 | Two roles have disjoint intervals | Evaluate per validity policy, do not falsely claim overlap |
| CR09 | Group-to-role mapping changes giving u17 a conflict pair | Reconciliation detects and remediates |
| CR10 | Bundle adds `policy:publish` to role-granting role | Permission-level SoD diff detects it |
| CR11 | Role hierarchy has a cycle | No false allow; report error |
| CR12 | Unknown role or unverified grant source | Do not grant role/action from faulty data |
| CR13 | PIP timeout loading groups/roles | Do not produce `PERMIT` |
| CR14 | Two admins concurrently assign two conflicting roles | Serialization prevents both committing |
| CR15 | Admin lacking `tenant:grant-role` tries to assign role | Blocked, even without conflict |
| CR16 | Admin@T1 assigns role to user T2 outside authority | Does not create T2 role binding |
| CR17 | User has `invoice_creator` and `invoice_approver` under DSoD policy | May coexist if policy permits |
| CR18 | Actor approves invoice created by self | `DENY`, DB unchanged |
| CR19 | Actor approves invoice created by another with valid role/state/MFA | `PERMIT` if other conditions pass |
| CR20 | Actor previously modified beneficiary info then approves | `DENY` per history-based rule |
| CR21 | Actor is reviewer but invoice is already `paid` | `DENY`, no update |
| CR22 | Actor approves T2 invoice with approver@T1 | `DENY`, no cross-tenant access |
| CR23 | MFA stale or missing | Cannot approve despite valid role/context |
| CR24 | Amount exceeds limit | `DENY` per ABAC |
| CR25 | User activates initiator then switches to releaser to self-approve | Object/history rule still blocks |
| CR26 | One person uses two different accounts as two approvers | Test person-identity control if policy requires |
| CR27 | Transaction requires two approvers, two approvals from same actor | Quorum not met |
| CR28 | Role revoked before commit | Must not violate consistency/revocation policy |
| CR29 | Object state/version changed after PDP `PERMIT` | Conditional update prevents wrong write |
| CR30 | System uses cached `PERMIT` after role/SoD policy changed | Decision must be recomputed on new version |
| CR31 | `break-glass` without approval/expiry | Does not create unconditional exception |
| CR32 | Valid exception but actor attempts use outside scope/TTL | Blocked at exact boundary |
| CR33 | Bulk approve includes invoice created by actor | That item is not approved |
| CR34 | GraphQL/RPC uses approve operation different from REST route | Same SoD policy |
| CR35 | Release worker uses shared service account | Still verifies delegated actor/history |
| CR36 | SoD decision `DENY` yet API still emits event/writes DB | Test detects and marks FAIL |
| CR37 | Policy engine returns `INDETERMINATE` | PEP does not execute |
| CR38 | Audit allowed role grant yet transaction rolled back | Outcome log does not say grant succeeded |
| CR39 | Duplicate team/tenant names | Do not merge cross-scope entitlements |
| CR40 | User holds permission from two sources, one revoked | Recompute effective permissions/conflicts from remaining source |

### Test invariants

```text
Future effective roles contain a prohibited SSoD pair in scope
  => Do not commit role grant creating conflict.

Actor has approver role but created/edited sensitive data
  => Cannot self-approve object blocked by DSoD/history rules.

Roles/tenant/grants/policy/context incomplete or untrusted
  => Do not produce PERMIT via fallback.

Two competing grant requests on same subject@tenant
  => Never concurrently commit an SoD-violating configuration.

No valid final PERMIT at PEP
  => No DB writes, no grants, no emitted events, no published files.
```

Write **integration tests against real transactions and a real DB**, test races using two parallel requests with a barrier, and inspect both responses and role records after commit. For approvals, inspect the invoice, approval table, outbox, and audit to verify zero unauthorized side effects. For multi-service consistency, test scenarios where permissions are revoked while PIP/caches still hold stale data.

## 26. Practice exercise: Conflicting roles in financial SaaS

A multi-tenant system has the following roles:

```text
expense_creator, expense_approver,
payment_initiator, payment_releaser,
role_grant_admin, policy_publisher,
audit_reviewer
```

Both invoices and payments carry `tenantId`, `createdBy`, `status`, `version`, and `amountMinorUnits`; payments also track who edited the beneficiary account. Permission sources include direct roles, IAM groups, nested roles, and JIT grants.

**Requirements:**

1. Build a **conflicting-role pair matrix** and explain which pairs use SSoD vs. DSoD; name at least one case where dual ownership **should not** be banned.
2. Determine tenant/project/global scope for each rule and the rationale.
3. Diagram an indirect role path from group/hierarchy leading to a conflict between initiator and releaser.
4. Write a role/permission catalog and a method to compute effective permissions with trustworthy freshness.
5. Design `POST /tenants/{tenantId}/role-grants` verifying **the granter's authority** and preventing self-escalation.
6. Explain why two concurrent role-grant requests can bypass SSoD if they only `SELECT` then `INSERT` without locking.
7. Propose an appropriate transaction/serialized entitlement writer; state assumptions when IAM sits outside the DB.
8. Write a DSoD rule for `invoice:approve` covering tenant, state, creator, history, MFA, limits, and exact action.
9. Design two-approver distinct-person logic for payments above threshold and how to block one person using multiple accounts.
10. Define a JIT/break-glass exception workflow with approval, scope, expiry, and audit.
11. Propose cache invalidation when group membership, role hierarchy, or policy version changes.
12. Write at least 15 tests, including indirect roles, cross-tenant, interval overlap, race conditions, self-approval, alternate accounts, jobs, faulty policies, and DB side effects.

**Reference guidance:** SoD is not simply `roleA !== roleB`. Someone holding `payment_supervisor` can **inherit** releaser; a role in T1 creates no rights in T2; a person may hold both creator and approver if the business chooses DSoD, yet **must not approve their own transactions**. Checking roles before commit is insufficient if roles or objects change concurrently or a worker uses a service account in place of the real actor.

## 27. Conflicting role implementation checklist

- [ ] SoD control objectives and business risks clearly documented.
- [ ] SSoD, DSoD, history-based, and n-of-m rules distinguished; semantics never conflated.
- [ ] Conflict matrix/constraints defined with owner, version, scope, and validity period.
- [ ] Roles, permissions, groups, hierarchies, bundles, JIT, and delegated grants evaluated on effective access.
- [ ] Role names or admin privileges never treated as implicit SoD bypasses.
- [ ] Roles in other tenants/projects do not automatically apply in the current scope.
- [ ] All role-binding and group-mapping mutation paths enforce SoD or reconciliation.
- [ ] Role-grant requester verified to hold administrative authority for **the exact role and tenant**.
- [ ] Hypothetical post-grant state checked, including overlapping time intervals.
- [ ] Assignments serialized/transactional and rechecked after lock to prevent races.
- [ ] PIP returns complete entitlement snapshots with provenance/revision and reports errors clearly.
- [ ] Runtime SoD checks action, real object, state, creator, history, MFA, and limits.
- [ ] Write/approve conditions guarded at commit or under an approved consistency model.
- [ ] Two approvers verified as independent if workflow requires; not merely two roles/sessions.
- [ ] JIT/break-glass exceptions have narrow scope, expiry, independent approval, and audit.
- [ ] Cache/decision TTLs and invalidation account for role/group/policy/transaction versions.
- [ ] REST, RPC, GraphQL, bulk, workers, and internal services enforce equivalent rules.
- [ ] `DENY`, `NOT_APPLICABLE`, `INDETERMINATE`, or PIP/PDP errors never execute the action.
- [ ] Audits distinguish conflict findings, decisions, and commit outcomes, without logging secrets.
- [ ] Tests cover happy paths, direct/indirect conflicts, cross-tenant, races, history, errors, and side effects.

## 28. Key takeaways

**Conflicting roles occur when multiple roles or permissions combine in a way that defeats separation of duties.** With **Static SoD**, the system prevents a subject from owning/activating prohibited role combinations in the right scope; with **Dynamic and history-based SoD**, the system evaluates **the specific transaction, actor, and history** at execution time so an approver cannot self-approve simply by switching roles or API paths. Safe designs consider **effective roles/permissions from all sources**, tenant scope, validity windows, synchronized role grants, TOCTOU prevention, exception governance, and clear auditing. **Only when all subject–action–resource–context and SoD conditions pass may the PEP execute on a valid final `PERMIT`.**
