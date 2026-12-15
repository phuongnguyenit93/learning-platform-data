# Policy conflict detection — Detecting policy conflicts in separation of duties

## Learning objectives

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, access decisions must evaluate **principal, action, resource, and context**, including RBAC, ABAC, object- and tenant-level permissions, and server-side enforcement. The **Separation of duties** chapter asks an additional question: **which duties must not be concentrated in the same person, role, or action sequence?**

The **Policy conflict detection** lesson enables learners to:

1. Distinguish **PERMIT/DENY rule conflicts** from **Separation of Duties (SoD) violations**; understand why policy-combining algorithms alone cannot prevent self-approval.
2. Explain **Static SoD (SSoD)**, **Dynamic SoD (DSoD)**, transaction-history SoD, and toxic permission combinations.
3. Detect conflicts from **effective permissions** across roles, groups, ACLs, ReBAC, ownership, delegation, and service principals, rather than comparing only role names.
4. Check for conflicts at **policy design/publish time, permission assignment, group membership changes, session activation, and workflow commit**.
5. Design SoD rules with tenant/object scope, DENY semantics, trusted data, consistency, auditing, and fail-closed behavior.
6. Apply diagrams, TypeScript, PostgreSQL, test matrices, and payment prepare–approve–release scenarios.

## 1. What is a policy conflict?

A **policy conflict** occurs when permission policies or constraints produce inconsistent outcomes, creating the potential to grant unintended access or allow a state that violates security invariants.

Not all conflicts are of the same kind:

| Category | Example | Meaning |
| --- | --- | --- |
| **Decision conflict** | One rule PERMITs `invoice.export`, another rule DENYs the same request | Must know how rules combine |
| **SoD assignment conflict** | A user can both create vendors and verify vendor bank accounts in the same scope | Effective permission set violates separation of duties |
| **SoD transaction conflict** | A user creates a payment and self-approves that payment | Conflict based on object/transaction history |
| **Policy inconsistency** | Conditions require both MFA and NOT MFA on the same branch | A rule cannot apply as the author intended |
| **Shadowing/gap** | Broad PERMIT masks DENY, or `batch.export` lacks protection | Creates vulnerability from incomplete config/policy |

**Detecting a conflict is not the same as granting permission.** It identifies a state or request violating a defined rule; allowing or blocking at runtime is still enforced by the **PEP** after the **PDP** issues a valid decision.

### 1.1. Individually valid actions that become dangerous in combination

A payment system has three actions:

~~~text
vendor.create
vendor.bankAccount.verify
payment.release
~~~

If a single principal holds all three permissions within the same scope and can independently complete everything from onboarding a vendor to transferring funds, independent control layers can be defeated.

Each permission may be valid for a specific role; yet **holding all three on the same principal** may be a combination prohibited by SoD policy.

**An SoD conflict can exist even when every individual `authorize` call returns PERMIT.**

## 2. Why separate duties?

**Separation of Duties** splits capabilities that could enable fraud, self-approval, errors, or abuse of authority if concentrated in one subject.

Real-world examples:

- Vendor creator differs from bank account verifier.
- Payment proposer differs from payment approver or releaser.
- Admin privilege requester differs from the approver of their own request.
- Security change author differs from the approver and publisher of that policy.
- Invoice creator differs from invoice approver or deleter/adjuster.
- Sensitive data export requester differs from export approver.

**SoD does not mean everyone must hold different roles in every situation.** The organization must explicitly define conflicting action sets, tenants, objects, time scopes, risk thresholds, and approved exceptions.

### 2.1. Difference from least privilege

- **Least privilege:** does the principal hold only the permissions needed for their duties?
- **SoD:** does the set of permissions or steps performed by a principal break the independence required between duties?

Someone wearing two hats may legitimately need each permission for business duties, yet combining them may **still violate SoD**.

### 2.2. Do not compare only usernames

If one person holds two accounts or a service acts on their behalf, comparing only usernames may let them self-create and self-approve.

When two independent people must be guaranteed, the workflow needs a verified **accountableHumanId** or accountable identity, along with **actor/effective principal/delegation scope**. Never infer human identity from IP addresses, display names, or client-supplied headers.

## 3. Static, dynamic, and history-based SoD

### 3.1. Static SoD (SSoD)

**SSoD** prevents **simultaneously assigning** a conflicting set of roles/permissions to the same principal within policy scope.

~~~text
Conflict:
  payment_requester
  payment_approver

Rule:
  a user must not simultaneously hold
  payment.request AND payment.approve
  within the same mutually-exclusive policy scope.
~~~

Checks must run when an admin **assigns roles, adds to groups, creates ACLs, grants delegation, or modifies role hierarchies**. Only commit the grant if valid.

SSoD reduces risk proactively, though it may be too rigid for someone performing both functions across two independent projects; scope must therefore be stated explicitly.

### 3.2. Dynamic SoD (DSoD)

**DSoD** restricts **simultaneous activation or use** of conflicting permissions within a session, job, or transaction, even though the user may hold both roles.

For example, An may create one invoice and approve another. However:

~~~text
invoice-81.createdBy = human:An
invoice-81.approvedBy = human:An
  -> DENY per maker-checker rule

invoice-82.createdBy = human:Binh
invoice-82.approvedBy = human:An
  -> may PERMIT if other conditions hold
~~~

**Blocking two simultaneous roles in a session is insufficient** if the user can log out and log back in with the other role. History on the same object must be checked at approval time.

### 3.3. History-based or transaction-scoped SoD

Some requirements depend on prior steps:

~~~text
payment-81:
  requestedBy = human-17
  checkedBy   = human-23
  releasedBy  = human-42

Constraint:
  requestedBy != checkedBy
  AND releasedBy != requestedBy
  AND releasedBy != checkedBy
~~~

This is only **an illustrative policy**. In another application, policy might only require approver ≠ creator, or require two approval tiers above a monetary threshold.

### 3.4. Comparison table

| Type | Timing | Required data | Limitation |
| --- | --- | --- | --- |
| **SSoD** | Grant/revoke permissions; modify group/role hierarchy | Effective permissions, scope | Does not replace per-transaction historical constraints |
| **Session DSoD** | Activate permissions/roles in a session | User/session/activated roles | A new session can reset state |
| **Transaction DSoD** | Submit/approve/release/commit | Actors of prior steps, object, workflow | Requires transactions and trusted identities |
| **History-based** | Multi-step workflows or post-commit | Sufficiently protected immutable history | Stale/wrong history leads to wrong decisions |
| **Continuous review** | Scheduled and on role/policy/graph changes | Snapshots, entitlement provenance | Post-hoc detection does not replace runtime blocking |

**Robust architectures typically combine SSoD and per-transaction checks**, plus auditing and monitoring.

## 4. Must analyze effective permissions and scope

Suppose policy forbids a user from both **vendor.create** and **vendor.bankAccount.verify** within the same tenant.

~~~text
An directly holds role vendor_creator.
An does not directly hold role vendor_verifier.

However:
  An belongs to group finance.
  Group finance holds permission vendor.bankAccount.verify.
  An also receives a direct ACL verifier on vendor-81.
  A manager can delegate verifier to An.
~~~

Comparing only **direct role names** misses indirect paths.

| Permission source | Example | Risk if omitted |
| --- | --- | --- |
| Direct role | requester @ tenant north | Misses other roles from groups |
| Group/nested group | group finance contains user An | Indirect permission still creates conflict |
| Role hierarchy | finance_admin includes requester and reviewer | Composite role carries both permissions |
| Object ACL | vendor-81 directly grants verify | Object-level conflict |
| ReBAC/owner | owner relation grants approve | Relation grants permission without role name |
| ABAC | approve when amount below threshold | Conflict may depend on context |
| Delegation | manager temporarily delegates approve | Actor gains effective rights without direct binding |
| Service principal | worker approves on user's behalf | Must separate technical actor from accountable human |
| Break glass | time-bound elevated privilege | Must handle exception and monitor |

**Identical role names do not prove identical permissions.** Roles have specific scopes, IDs, versions, and action mappings.

### 4.1. Permissions conflict only when scopes intersect per policy

~~~text
Grant A: payment.request @ project:alpha
Grant B: payment.approve @ project:beta
~~~

If projects are independent under scoped policy, the two grants may not conflict.

~~~text
Grant A: payment.request @ tenant:north
Grant B: payment.approve @ project:alpha inside tenant:north
~~~

The two scopes intersect, so a conflict can arise in project alpha.

Mental model:

~~~text
toxic(A, B) =
  incompatibleActions(A.action, B.action)
  AND sameAccountablePrincipal(A, B)
  AND authorizedScopesOverlap(A.scope, B.scope)
  AND conditionsCouldCoexist(A, B)
~~~

Under global policies, two grants in different tenants **may still conflict**; never assume all SoD is tenant-isolated.

**Coexistence of ABAC conditions** may depend on time, device, object state, approvals, and dynamic data. If unverifiable, never assume it is safe when granting sensitive permissions: route to review or fail closed per contract.

## 5. Conflicts between PERMIT and DENY

A PDP has two rules:

~~~text
R1:
  effect = PERMIT
  target = document.export
  condition = principal.role == finance_exporter

R2:
  effect = DENY
  target = document.export
  condition = resource.legalHold == true
~~~

If the user is `finance_exporter` and the document has `legalHold`, both rules apply with **different effects**. The system must define a **policy combining algorithm**:

- **Deny-overrides:** DENY can beat PERMIT.
- **Permit-overrides:** PERMIT can beat DENY per configuration semantics; dangerous if DENY is a mandatory guardrail.
- **First-applicable:** rule order determines outcome.
- **Only-one-applicable or custom:** must handle multiple applicable rules.

There is no default combining algorithm across all PDPs. Test **target mismatch, condition false, NOT_APPLICABLE, and INDETERMINATE**, not merely PERMIT/DENY.

### 5.1. Deny-overrides does not replace SoD

~~~text
P1: PERMIT invoice.create for role invoice_creator.
P2: PERMIT invoice.approve for role invoice_approver.
~~~

Every single decision can return PERMIT. **There is no DENY within the same request for combining to resolve**, yet the user can still create and self-approve an invoice.

Separate SoD constraints are needed at assignment or workflow level.

### 5.2. Overlap, shadowing, gaps, and policy contradictions

| Phenomenon | Example | Risk |
| --- | --- | --- |
| Overlap | Two rules match the same principal/action/resource/context | Unclear precedence |
| Contradiction | Policy requires MFA while another rule allows bypass | Unintended permission path |
| Shadowing | Broad PERMIT precedes DENY in first-applicable | DENY is rarely or never reached |
| Unreachable | Condition `A AND NOT A` | Rule never matches |
| Gap | `bulk.export` lacks protection | Secondary action path opens access |
| Overbroad target | Rule `PERMIT invoice.*` | Accidentally opens approve/release |
| Missing actor identity | SoD compares only login username | Misses one person using two accounts |
| Scope mismatch | Rule checks only project, grant is tenant-wide | Fails to detect intersection |

## 6. At what points should detection run?

~~~mermaid
flowchart TD
    A["PAP: Design rules and role mappings"] --> B["Static analysis + policy tests"]
    B --> C{"Dangerous conflict?"}
    C -->|"Yes"| D["Block publish, review and fix"]
    C -->|"No"| E["Publish approved version"]
    E --> F["IAM: grant role/group/ACL/delegation"]
    F --> G["Compute effective grants + SoD scope overlap"]
    G --> H{"Assignment valid?"}
    H -->|"No"| I["DENY grant + audit"]
    H -->|"Yes"| J["Commit + invalidate cache"]
    J --> K["PEP: business request"]
    K --> L["PDP: action permissions and workflow SoD"]
    L --> M{"Valid PERMIT?"}
    M -->|"No"| N["Do not execute"]
    M -->|"Yes"| O["Commit state with proper consistency"]
    O --> P["Audit and continuous detection"]
~~~

At minimum, check at these points:

1. **Design time:** when creating roles/policies, check toxic pairs, rule targets, and action coverage.
2. **Publish time:** before releasing a new policy, run tests, compare impact, obtain approval, and prepare rollback plan.
3. **Assignment time:** when granting roles, adding groups, creating ACLs, or delegating, evaluate **post-change effective entitlements**.
4. **Activation time:** when DSoD restricts which roles may be active in a session.
5. **Transaction time:** when submitting/approving/releasing, use current actor history and object status.
6. **Continuous monitoring:** re-scan because policy/role hierarchy/group changes can turn previously granted permissions toxic.

**Continuous detection does not replace runtime blocking**: detecting a conflict after funds have been disbursed can be too late.

## 7. Modeling conflict policies into testable rules

Before building a detector, translate business requirements into **concrete constraints**. Example:

~~~yaml
# Illustrative syntax, not an official DSL of a specific engine.
policyId: finance-sod-v4
scope:
  boundary: tenant
  resourceTypes: [vendor, payment]

staticConstraints:
  - id: no-create-and-bank-verify
    leftAction: vendor.create
    rightAction: vendor.bankAccount.verify
    overlap: intersecting-authorized-scope
    appliesTo: accountable-human

transactionConstraints:
  - id: maker-not-checker
    action: payment.approve
    actorMustDifferFrom: payment.preparedByHumanId
  - id: checker-not-releaser
    action: payment.release
    actorMustDifferFrom: payment.approvedByHumanId

onConflict: DENY
onUnknown: INDETERMINATE
audit: required
~~~

Explicitly define **policy ID/version, resource types, canonicalized actions, scope, principal equivalence, ABAC conditions, thresholds, rule combining, missing-data handling, exceptions, and approval processes**.

### 7.1. Toxic pairs, toxic sets, and cardinality

~~~text
Toxic pair:
  vendor.create + vendor.bankAccount.verify

Toxic set:
  payment.prepare + payment.approve + payment.release
  must not all concentrate on one person in the same scope.

Cardinality:
  require at least two independent accountable humans
  or two approval tiers when value exceeds threshold.
~~~

A rule forbidding **all three permissions together** differs from a rule forbidding **every pair**. Policy must state clearly which subsets are prohibited; never let the detector guess.

### 7.2. ABAC conditions that may or may not coexist

~~~text
Rule A: PERMIT payment.approve IF amount <= 10000
Rule B: PERMIT payment.release IF amount > 10000
~~~

If both evaluate **the same amount, unit, and state** of one request, those two conditions cannot be true simultaneously. Yet that **does not prove history-based SoD is safe** if amount can change after approval or the user exercises the two permissions across different transactions.

When overlap cannot be proven due to dynamic attributes, unavailable PIP, or overly complex policies, the detector must return **INDETERMINATE/review**, never defaulting to "no conflict."

## 8. Detecting SoD when granting roles or permissions

Before granting permissions, the system must evaluate **post-change effective entitlements**:

~~~text
candidate entitlements =
  currently effective permissions
  + permissions from proposed role/group/ACL/delegation
  - permissions expired under verified semantics

evaluate:
  prohibited action pairs/sets
  AND scope overlap
  AND same accountable principal
  AND conditions can coexist
~~~

If data needed to reach a conclusion is incomplete, **do not report CLEAR**.

### 8.1. TypeScript example: static SoD detector

The example assumes IAM/PIP has already computed **effective entitlements of one accountable human**, aggregating roles, groups, ACLs, ReBAC, and delegation. Scopes are server-verified, with no arbitrary client-defined input.

~~~typescript
type Action =
  | "vendor.create"
  | "vendor.bankAccount.verify"
  | "payment.prepare"
  | "payment.approve"
  | "payment.release";

type Scope =
  | { kind: "tenant"; tenantId: string }
  | { kind: "project"; tenantId: string; projectId: string };

type Entitlement = {
  action: Action;
  scope: Scope;
  source: "direct" | "group" | "acl" | "rebac" | "delegation";
  active: boolean;
  // Value supplied by policy analysis/PIP, never self-declared by client.
  applicability: "possible" | "proven_disjoint" | "unknown";
};

type Conflict = {
  first: Action;
  second: Action;
  reason: "toxic_actions_with_overlapping_scope";
};

type Result =
  | { state: "CLEAR"; conflicts: [] }
  | { state: "CONFLICT"; conflicts: Conflict[] }
  | { state: "INDETERMINATE"; conflicts: [] };

const TOXIC_PAIRS: readonly (readonly [Action, Action])[] = [
  ["vendor.create", "vendor.bankAccount.verify"],
  ["payment.prepare", "payment.release"]
];

function isToxicPair(a: Action, b: Action): boolean {
  return TOXIC_PAIRS.some(([left, right]) =>
    (left === a && right === b) ||
    (left === b && right === a)
  );
}

function scopesOverlap(a: Scope, b: Scope): boolean {
  if (a.tenantId !== b.tenantId) return false;
  if (a.kind === "tenant" || b.kind === "tenant") return true;
  return a.projectId === b.projectId;
}

function detectStaticSoD(
  effective: readonly Entitlement[],
  snapshotComplete: boolean
): Result {
  if (!snapshotComplete) {
    return { state: "INDETERMINATE", conflicts: [] };
  }

  if (effective.some(e =>
    e.active && e.applicability === "unknown"
  )) {
    return { state: "INDETERMINATE", conflicts: [] };
  }

  const usable = effective.filter(e =>
    e.active && e.applicability === "possible"
  );

  const conflicts: Conflict[] = [];
  for (let i = 0; i < usable.length; i++) {
    for (let j = i + 1; j < usable.length; j++) {
      const a = usable[i], b = usable[j];
      if (isToxicPair(a.action, b.action)
          && scopesOverlap(a.scope, b.scope)) {
        conflicts.push({
          first: a.action,
          second: b.action,
          reason: "toxic_actions_with_overlapping_scope"
        });
      }
    }
  }

  return conflicts.length > 0
    ? { state: "CONFLICT", conflicts }
    : { state: "CLEAR", conflicts: [] };
}
~~~

Example with PIP-verified data:

~~~typescript
const finding = detectStaticSoD([
  {
    action: "vendor.create",
    scope: { kind: "tenant", tenantId: "north" },
    source: "direct", active: true, applicability: "possible"
  },
  {
    action: "vendor.bankAccount.verify",
    scope: { kind: "project", tenantId: "north", projectId: "alpha" },
    source: "group", active: true, applicability: "possible"
  }
], true);

// finding.state === "CONFLICT"
~~~

### 8.2. Important limitations of the example

1. **Never take effective entitlements from the request.** Source must be authoritative IAM/PIP, covering nested groups, role hierarchies, ACLs, delegations, and account status.
2. **Scope covers only tenant/project**, omitting object, folder, resource inheritance, org-wide scope, or cross-tenant sharing.
3. **scopesOverlap** is only valid when projects belong to a verified tenant; many systems must query a real resource hierarchy.
4. **proven_disjoint** must be proven from condition semantics, never inferred from a condition evaluating false in a single snapshot.
5. When applicability is unknown, conclude INDETERMINATE. Systems wishing to report known conflicts alongside uncertainty can use a richer result type.
6. The code does not yet handle three-permission toxic sets, principal equivalence, exceptions, explicit DENYs, or workflow **dynamic SoD**.
7. The detector does not commit grants. **Two concurrent grant requests** may both read an old snapshot and bypass the rule; versioning/transactions or locks on the relevant entitlement set are needed.
8. If policy applies globally, do not treat different tenants as disjoint; adjust the scope model for global rules.
9. CLEAR does not mean the user holds permission to run a specific action: **action authorization** must still be evaluated separately by the PDP.
10. If policy changes, an existing grant can become newly toxic; run reconciliation across effective entitlements.

### 8.3. Indirect grant cases

When an admin adds An to the **finance-team** group, the group grants reviewer permissions. Checking only whether An holds a direct reviewer role is insufficient. Compute the permission set **after the group membership change**, check role hierarchies and other grants, and only then commit.

When two permission changes happen concurrently, ensure adequate consistency of the snapshot/authorization epoch. One preflight policy check followed by writing multiple grants without concurrency control can still introduce conflicts.

## 9. Runtime SoD: never self-approve your own transaction

A payment workflow has states:

~~~text
DRAFT -> SUBMITTED -> APPROVED -> RELEASED
                      |
                      +-> REJECTED
~~~

The illustrative **maker–checker** policy requires the approver to differ from the preparer of the same payment.

To approve, the server must verify:

- Principal is active and holds **payment.approve permission** for the right tenant, project, amount, and object.
- Actual payment is in **SUBMITTED** state, not cancelled or subject to other blocks.
- Actor's **accountable human** differs from **preparedByHumanId** recorded by the server during preparation.
- If a service processes on a user's behalf, both service actor and effective principal/delegation are verified.
- Maker data, payment state, policy, and grants are sufficiently fresh at commit time.
- PEP **DENYs** even if the user is an admin, unless mandatory SoD policy has an approved exception.

### 9.1. TypeScript: enforcing maker–checker on the server

~~~typescript
type Decision =
  | "PERMIT" | "DENY" | "NOT_APPLICABLE" | "INDETERMINATE";

type VerifiedActor = {
  principalId: string;
  accountableHumanId: string | null;
  activeTenantId: string;
  active: boolean;
  actorServiceId?: string;
  delegatedForPrincipalId?: string;
};

type Payment = {
  id: string;
  tenantId: string;
  projectId: string;
  preparedByHumanId: string;
  status: "DRAFT" | "SUBMITTED" | "APPROVED" | "RELEASED";
  amountMinorUnits: number;
  version: number;
};

interface PaymentTx {
  loadForUpdate(paymentId: string): Promise<Payment | null>;
  updateIfVersion(
    payment: Payment,
    nextStatus: "APPROVED",
    approvedByHumanId: string
  ): Promise<boolean>;
  appendOutbox(event: {
    paymentId: string;
    tenantId: string;
    actorPrincipalId: string;
    accountableHumanId: string;
    action: "payment.approve";
    outcome: "committed";
  }): Promise<void>;
}

interface PaymentServices {
  transaction<T>(operation: (tx: PaymentTx) => Promise<T>): Promise<T>;
  authorize(
    actor: VerifiedActor,
    action: "payment.approve",
    payment: Payment
  ): Promise<Decision>;
}

async function approvePayment(
  actor: VerifiedActor,
  paymentId: string,
  services: PaymentServices
): Promise<"committed" | "denied" | "conflict"> {
  if (!actor.active || actor.accountableHumanId === null) {
    return "denied";
  }

  return services.transaction(async tx => {
    const payment = await tx.loadForUpdate(paymentId);
    if (payment === null) return "denied";
    if (payment.status !== "SUBMITTED") return "conflict";
    if (payment.tenantId !== actor.activeTenantId) return "denied";

    if (payment.preparedByHumanId === actor.accountableHumanId) {
      return "denied"; // Same accountable human, even across accounts.
    }

    const decision = await services.authorize(
      actor, "payment.approve", payment
    );
    if (decision !== "PERMIT") return "denied";

    const updated = await tx.updateIfVersion(
      payment, "APPROVED", actor.accountableHumanId
    );
    if (!updated) return "conflict";

    await tx.appendOutbox({
      paymentId: payment.id,
      tenantId: payment.tenantId,
      actorPrincipalId: actor.principalId,
      accountableHumanId: actor.accountableHumanId,
      action: "payment.approve",
      outcome: "committed"
    });

    return "committed";
  });
}
~~~

**This code only illustrates the contract, not a production transaction adapter.** Mandatory conditions:

1. **VerifiedActor** must be built by the identity/session layer from trusted data, never from body/headers. Never let users self-declare `accountableHumanId`.
2. **preparedByHumanId** must be recorded by the server at prepare time, never editable by callers via JSON Patch or raw row updates.
3. **services.authorize** must verify real permissions, groups/ACLs/ABAC, tenant, object, DENY policies, and delegated scope; **SoD does not replace roles/grants**.
4. **PaymentTx** must implement real transactions/locking or consistency ensuring state checks and updates share scope; a non-transactional callback will race.
5. **Locking the payment transaction does not lock grants in another system.** If revoking a permission must take effect immediately at commit, an authorization epoch or appropriate consistency coordination is needed.
6. **Accountable human** may not apply to automated bots; when automation is permitted, define separate policies, approvals, and accountability. Never fabricate a fake human to dodge SoD.
7. Commit audits should sit inside the same transaction/outbox whenever possible; on rollback, never report approved. DENYs also need events on another audit path.
8. Amount, currency, risk, legal holds, approval limits, and business obligations must be checked separately on the commit path.
9. **updateIfVersion** must bind ID, tenant, expected status/version, and new status; never update a row solely by client-submitted ID.
10. If there is a release phase, persist the approver durably and compare `accountableHumanId` at release time.
11. PERMIT must bind exact actor/action/resource/context; never reuse one decision for another payment.
12. Calling an external PDP inside a database transaction risks timeouts and prolonged locks; design an architecture ensuring consistency rather than naively putting network calls inside transactions.

### 9.2. Mistake: checking client-declared data

~~~typescript
// WRONG: both creatorUserId and approverUserId are sent by client.
if (body.creatorUserId !== body.approverUserId) {
  await database.approve(body.paymentId);
}
~~~

Clients can alter both IDs, or workflow state may already differ in the database. Correct flow:

~~~text
Authenticate actor
  -> Resolve real payment ID and tenant
  -> Load state & trusted creator history
  -> Check accountable identity differs from maker
  -> Evaluate payment.approve permission + ABAC/SoD
  -> Commit conditional transition + audit/outbox
  -> Return committed / denied / conflict
~~~

**Hiding the Approve button in the UI provides zero security** if the API still accepts self-approval requests.

## 10. PostgreSQL: querying candidate static permission conflicts

Suppose the system has an **effective_entitlements** table aggregated by IAM/PIP from direct roles, groups, ACLs, ReBAC, ownership, and valid delegations:

~~~text
effective_entitlements(
  accountable_human_id,
  tenant_id,
  action,
  scope_kind,         -- tenant | project
  scope_id,
  source_kind,
  active,
  expires_at,
  snapshot_revision
)
~~~

This table must reflect **all relevant permission paths computed completely**; a query returning 0 rows proves nothing if the snapshot is incomplete or stale.

Example finding the toxic pair **vendor.create** and **vendor.bankAccount.verify** within the same tenant and intersecting scopes:

~~~sql
SELECT
    a.accountable_human_id,
    a.tenant_id,
    a.action AS first_action,
    b.action AS second_action,
    a.scope_kind AS first_scope_kind,
    a.scope_id AS first_scope_id,
    b.scope_kind AS second_scope_kind,
    b.scope_id AS second_scope_id,
    a.source_kind AS first_source,
    b.source_kind AS second_source,
    a.snapshot_revision
FROM effective_entitlements AS a
JOIN effective_entitlements AS b
  ON b.accountable_human_id = a.accountable_human_id
 AND b.tenant_id = a.tenant_id
 AND b.snapshot_revision = a.snapshot_revision
WHERE a.action = 'vendor.create'
  AND b.action = 'vendor.bankAccount.verify'
  AND a.active = TRUE
  AND b.active = TRUE
  AND (a.expires_at IS NULL OR a.expires_at > CURRENT_TIMESTAMP)
  AND (b.expires_at IS NULL OR b.expires_at > CURRENT_TIMESTAMP)
  AND (
    a.scope_kind = 'tenant'
    OR b.scope_kind = 'tenant'
    OR (
      a.scope_kind = 'project'
      AND b.scope_kind = 'project'
      AND a.scope_id = b.scope_id
    )
  )
ORDER BY a.tenant_id, a.accountable_human_id;
~~~

**The output consists of candidate conflicts**, not absolute conclusions of violation.

- Accountable human IDs must be verified; someone with two accounts must not be treated as two independent people merely due to different logins.
- Scope kind covers only tenant/project; permissions inherited across workspaces/folders/objects require a different algorithm.
- Does not consider explicit DENY, ABAC, role activation, exceptions, or global SoD.
- An active grant may still never apply due to dynamic conditions; the detector must evaluate whether conditions can coexist.
- A snapshot missing role hierarchies or group-derived grants must never be concluded CLEAR.
- Clock/expiry must stay consistent with source data.
- Never join data across incompatible snapshot revisions to infer current permissions.
- Running a query at runtime does not replace a policy evaluator/PEP.

### 10.1. Race when granting two permissions

~~~text
An's initial permission set = {}.

Request A: grants requester, checks no approver -> PASS.
Request B: grants approver, checks no requester -> PASS.

Both requests commit -> toxic pair appears.
~~~

Two pre-transaction checks do not protect the invariant. A synchronization point on **principal and permission scope** is required, such as locks/transactions, authz epochs, or a serialized grant-management service. When group hierarchies or grants live in another system, locking one row in the IAM database may be insufficient.

**Updating role-definition policies can also create toxic pairs** without any new role-grant request; re-run the detector whenever role permissions, ABAC rules, or graphs change.

## 11. SQL: maker–checker guard right at write time

Suppose the payments table has:

~~~text
payments(
  id, tenant_id, status,
  prepared_by_human_id, approved_by_human_id, version
)
~~~

A conditional update can add an extra layer of defense:

~~~sql
-- $1: payment_id
-- $2: verified real tenant_id
-- $3: accountable_human_id from server identity/session
-- $4: expected payment.version
-- PEP/PDP must still verify payment.approve permission
-- along with additional business/ABAC/SoD conditions.

UPDATE payments AS p
SET status = 'APPROVED',
    approved_by_human_id = $3,
    version = p.version + 1
WHERE p.id = $1
  AND p.tenant_id = $2
  AND p.status = 'SUBMITTED'
  AND p.version = $4
  AND p.prepared_by_human_id <> $3
RETURNING p.id, p.tenant_id, p.version;
~~~

This SQL helps block **the same accountableHumanId** from approving a payment they prepared, provided `$3` is a trusted identifier and `prepared_by` was properly set by the server. It **does not verify the approver holds permission** or MFA, scope, limits, legal holds, or anti-delegation-abuse rules.

Check that `RETURNING` yields exactly one row, commit outbox/audit within the appropriate transaction, and never report succeeded if the update did not occur.

### 11.1. Multiple approvers

If at least two independent approvers are required:

~~~text
approval_records(
  payment_id,
  approver_accountable_human_id,
  approved_at,
  approval_level,
  policy_version
)
~~~

Check **COUNT(DISTINCT approver_accountable_human_id)** across qualified approvals at the right level, never plain `COUNT(*)`. Also prevent someone who approved tier one from approving tier two when policy forbids, and handle concurrency when release occurs simultaneously.

### 11.2. Actor history must never be written by the client

A request:

~~~json
{
  "preparedByHumanId": "someone-else",
  "approvedByHumanId": "current-human",
  "status": "APPROVED"
}
~~~

must never apply via a PATCH vulnerable to mass assignment. Maker/checker/releaser history attributes must be written by **the server on authorized transitions**. If historical data needs fixing due to an error, use a separate correction workflow with approval and auditing.

## 12. Detecting conflicts before publishing policy

A policy update can turn existing grants into a toxic combination **without any new role-grant request**:

~~~text
Role finance_viewer before change:
  invoice.read

Role finance_viewer after change:
  invoice.read
  payment.release

User An already holds finance_viewer and payment.prepare.
=> A toxic pair can emerge after modifying the role definition.
~~~

Therefore, conflict detection solely at the **role grant** API is insufficient. PAP must analyze the impact of **policy definitions, role hierarchies, group grants, and inheritance** before publishing.

### 12.1. Analysis pipeline

~~~mermaid
flowchart TD
    A["Propose policy / role update"] --> B["Schema, type and permission validation"]
    B --> C["Normalize target, action, scope, effect"]
    C --> D["Check overlap, contradiction, shadowing"]
    D --> E["Compute effective grants after change"]
    E --> F["Toxic sets + transaction SoD + ABAC tests"]
    F --> G{"Serious findings?"}
    G -->|"Yes"| H["Block publish / review and fix"]
    G -->|"No"| I["Approval, version, staged rollout"]
    I --> J["Audit, decision diff, monitor regressions"]
~~~

| Check group | Example |
| --- | --- |
| **Schema** | Undeclared action, invalid scope kind |
| **Rule overlap** | Two rules apply to same principal/action/resource/context |
| **Contradictory effects** | One rule PERMITs, another DENYs the same request |
| **Shadowing** | Broad first-applicable PERMIT masks sensitive DENY |
| **Unreachable rule** | Condition `A AND NOT A` |
| **SSoD** | Role update adds release to user already holding prepare |
| **DSoD regression** | Creator can self-approve via worker |
| **Policy gap** | Batch or GraphQL endpoint bypasses approval |
| **ABAC satisfiability** | Can two conditions be simultaneously true |
| **Tenant/scope** | Tenant-level role misclassified as project-only |
| **Obligation** | A PERMIT branch drops mandatory MFA/audit |
| **Privilege creep** | Count of PERMITted principals jumps unexpectedly |

### 12.2. Analysis techniques

- **Linting and schema/type checks:** catch invalid enums, wildcards, targets, and structures.
- **Test matrices:** execute representative principals, objects, actions, tenants, timestamps, and workflow states.
- **Policy diff testing:** compare decisions and effective entitlements before vs. after changes.
- **Symbolic/SAT/SMT analysis:** test satisfiability across modeled conditions; never claim proofs beyond the modeled semantics and supplied data sources.
- **Graph/entitlement analysis:** role hierarchy, nested groups, ACLs, ownership, relations, delegation.
- **Shadow evaluation:** simulate the new policy without enforcing grants to observe behavioral diffs.
- **Staged rollout:** deploy incrementally with approvals and rollback.

**Passing tests do not prove every state is safe.** An UNSAT result from a solver is trustworthy only within the modeled scope, data types, and assumptions provided. Unmodeled dynamic rules can still create conflicts in practice.

### 12.3. Finding risk tiers

| Tier | Example | Action |
| --- | --- | --- |
| **Critical** | Maker self-approves/releases payment, global admin accidentally opened | Block rollout, investigate |
| **High** | Clear toxic pair with intersecting scope and feasible conditions | Block / strict exception approval |
| **Medium** | PERMIT/DENY overlap with defined combining but ambiguous intent | Review and negative tests |
| **Low** | Unreachable rule creating no bypass | Clean up after review |
| **Unknown** | Incomplete snapshot, PIP failure, inconclusive solver | Never mark safe; review/fail closed |

This is an **illustrative risk classification**, not a universal industry taxonomy.

## 13. Policy exceptions and break-glass are not backdoors

When staffing is short, controlled exceptions are sometimes needed. **Never disable SoD for an entire tenant** for a single emergency.

~~~yaml
# Illustrative config, not a standard DSL.
exceptionId: sod-exception-17
constraint: maker-not-checker
tenantId: north
resourceId: payment-81
reason: emergency-settlement
requestedBy: human-17
approvedBy: human-42
validUntil: "2026-11-28T16:00:00Z"
maxUses: 1
requiresMfa: true
audit: mandatory
postReview: mandatory
~~~

An exception must have trusted issuance and integrity, approval by an authorized person, exact actor/action/resource/tenant match, unexpired/unrevoked state, and usage caps. If `maxUses=1`, **exception consumption must be atomic** so two concurrent requests cannot both use it.

**Beneficiaries must not self-approve their own exceptions when policy forbids.** Break-glass is an explicitly defined special permission path with limits and audits, not a default admin role overriding SoD.

### 13.1. Exception states

- **Requested:** newly proposed, not yet active.
- **Approved:** approved, still requires scope/time checks.
- **Valid for request:** matched against current action/resource/actor and context.
- **Expired/revoked:** unusable.
- **Unknown:** PIP cannot verify; never assume approved.
- **Consumed:** quota exhausted; cannot be reused.
- **Post-review pending:** requires review after the emergency event.

## 14. PEP, PDP, PIP, and PAP in SoD

~~~mermaid
sequenceDiagram
    participant U as User / Service Actor
    participant E as Business API / PEP
    participant D as PDP
    participant P as PIP: IAM + Workflow
    participant B as Transaction DB
    participant A as Audit

    U->>E: POST /payments/pay-81/approve
    E->>E: Verify actor/session/identity
    E->>P: Resolve payment, tenant, creator, version
    P-->>E: Trusted object metadata
    E->>D: principal/action/resource/context
    D->>P: Effective grants, SoD rule, exceptions
    P-->>D: Grant history + workflow actors
    D-->>E: PERMIT / DENY / INDETERMINATE
    alt Valid PERMIT
        E->>B: Conditional transition in transaction
        B-->>E: committed / conflict
    else Not PERMIT
        E->>E: Do not execute mutation
    end
    E->>A: decision + enforcement + execution outcome
    E-->>U: HTTP response per contract
~~~

| Component | Responsibility |
| --- | --- |
| **PEP** | Enforces decisions on the server along with audit/approval obligations |
| **PDP** | Combines grants, SoD, ABAC, DENYs, and policy combining |
| **PIP** | Effective grants, object tenant, creator/checker/releaser, accountable actors, exceptions |
| **PAP** | Manages toxic sets, role mappings, exception approvals, publish/versioning |
| **Transaction store** | Preserves transaction history and state transitions with consistency guarantees |
| **Audit/outbox** | Separates authorization, commit, and propagation |

Never trust client-submitted fields like **approvedByUserId**, **samePerson=false**, **role=admin**, **tenantId**, or **policyConflict=false**.

### 14.1. False, missing, and INDETERMINATE

- **Confirmed conflict:** maker and checker share the same `accountableHumanId`.
- **No grant:** lacks `approve` permission even if reviewer differs from maker.
- **Unknown identity:** cannot verify whether two accounts belong to the same person.
- **Unknown history:** cannot load creator/approver records.
- **Incomplete entitlement snapshot:** cannot determine SoD assignments.
- **PIP/PDP timeout:** cannot conclude safely.
- **Exception unavailable:** cannot prove an exception was approved.

For protected operations, **without a trusted PERMIT, fail closed**; choose 403/404/503 per API contract and log the audit reason code. Never catch errors and allow by default.

**MFA does not create an independent approver:** the same person using two accounts both protected by MFA still violates SoD.

## 15. SoD across tenant, project, object, and delegation

SoD can bind to:

- **Tenant:** prohibit toxic pairs within the same tenant.
- **Organization/global:** prohibit across tenants when enterprise-wide policy demands.
- **Project/workspace:** prohibit only when resource scopes overlap.
- **Object:** a user cannot approve the exact invoice they created.
- **Workflow instance:** reviewer and releaser must differ within the same transaction.
- **Batch:** each item must have separate actor history and permissions.
- **Delegated operation:** service acting for user must have trusted effective principal and scope.

Example:

~~~text
An requester @ north/project-A.
An approver @ north/project-B.
  -> May not conflict if SoD applies only within the same project.

An requester @ north tenant-wide.
An approver @ north/project-B.
  -> Scopes overlap and conflict must be checked.
~~~

With **global SoD**, two roles in different tenants can still conflict. Never assume "two tenants are always independent" when policy states otherwise.

### 15.1. SoD is an additional condition, not a replacement for object permission

A user lacking **payment.approve** on a payment in tenant south must still be blocked **even when they differ from the maker**.

~~~text
principal active
AND exact payment.approve grant on real resource
AND exact tenant/project/ACL scope
AND payment state permits approval
AND actor differs from maker per SoD
AND ABAC + DENY + approval obligations satisfied
~~~

Never treat **SoD check = pass** as sole proof to PERMIT.

## 16. Permission changes after decision: caching, revocation, and TOCTOU

An SoD decision valid at **t0** may become invalid at **t1**. A user holds grants in two separate projects; once a payment moves projects, the two scopes may intersect. Or a new role hierarchy adds reviewer permission to a group the user already belongs to.

### 16.1. Changes requiring conflict re-evaluation

| Change | Risk |
| --- | --- |
| New role/grant | Creates toxic pair |
| New role definition | Turns existing grants into prohibited combination |
| Group membership change | Indirect permissions expand |
| Nested group/role hierarchy change | Multi-level conflict |
| Resource moves project/tenant | Previously disjoint scopes now intersect |
| Owner/ReBAC relation change | Adds approve/release grant path |
| Delegation created | Maker receives checker rights on someone else's behalf |
| Explicit DENY removed | Previously blocked PERMIT path activates |
| Exception expired/revoked | Emergency path no longer valid |
| Payment amount/classification change | ABAC/approval threshold conditions change |
| SoD policy updated | Previously valid combination becomes prohibited |
| Actor history edited | Maker–checker conclusion may change |

### 16.2. Caches must never key solely by action or resource

Wrong:

~~~text
cache["payment.approve"] = PERMIT
cache["pay-81"] = "not_conflicted"
~~~

A cached entry must bind exact principal/effective actor, tenant, action, resource, workflow history, policy version, and context attributes affecting the decision.

~~~text
principalId, accountableHumanId, effectivePrincipalId,
actorServiceId, delegationScope, action,
resourceId, resourceTenantId, workflowVersion,
historyRevision, authzEpoch, policyVersion,
groupMembershipRevision, relevantABACContext
~~~

These are data groups to consider, not a single universal key for every system. **Even a right key still needs invalidation/TTL/revalidation.** Especially for approve, release, `policy.publish`, or `privilege.grant`, a stale PERMIT after revocation is high risk.

### 16.3. TOCTOU when granting two permissions

~~~text
t0  An has neither requester nor approver.
t1  Grant requester checks -> CLEAR.
t2  Grant approver checks -> CLEAR.
t3  Both transactions commit.
t4  An holds a toxic combination.
~~~

Synchronize **check + commit** over the constrained permission set via transactions/locks/authorization epochs or a grant service with proper serialization. Locking one IAM row **is insufficient** if groups/delegation/role hierarchy change in another uncoordinated system.

### 16.4. TOCTOU at approval time

~~~text
t0 payment.status = SUBMITTED.
t1 An and Binh both read SUBMITTED record.
t2 Both differ from maker and hold permission.
t3 Without conditional/versioned UPDATE, both can record approvals.
~~~

The write path needs versioning/locking, protecting approval cardinality and actor history at commit time. Calling the PDP a second time **does not eliminate races** if state can still change between the final check and commit.

A validly signed access token can carry stale roles. Token validity **does not prove current permissions** once a role is revoked; sensitive actions require an authz epoch, online PDP, or token invalidation strategy.

## 17. Execution paths outside the UI must also enforce SoD

### 17.1. Batch and background jobs

~~~http
POST /api/payments/approve-batch HTTP/1.1
Authorization: Bearer <verified-token>
Content-Type: application/json

{"paymentIds":["pay-81","pay-82","pay-83"]}
~~~

Check **payment.approve** permission, tenant, maker history, status, and SoD **for each payment**. The API must define atomic vs. partial batch semantics and never silently approve a DENIED item.

A worker running with a broad service principal must never substitute for the requesting user's permissions. For delegated workflows, track actor, effective principal, action/resource scope, expiration, and revocability. When a job runs hours later, policy must state whether permissions are checked at execution time or via bounded pre-authorized delegation.

### 17.2. Policy administration also needs SoD

A PAP workflow may include:

~~~text
policy.author
policy.review
policy.publish
policy.exception.grant
~~~

Authors of sensitive rules must not self-approve/publish rules they wrote if policy requires four-eyes. Holders of `exception.grant` must not by default grant themselves exceptions to evade their own SoD checks.

**SoD protecting PAP must be enforced on the policy-publishing API**, not merely audited after the policy is deployed.

### 17.3. Common bypass paths

- REST approve, GraphQL mutations, bulk approve, or legacy API versions.
- Internal CLIs, backoffice tools, webhooks, and maintenance scripts.
- Workers, schedulers, retry queues, imports from external systems.
- Direct database access via privileged accounts bypassing the service layer.
- PATCH APIs allowing edits to `approvedBy`, `preparedBy`, `status`, or `approvalHistory`.
- Feature flags disabling SoD for "temporary bug fixes."
- Sessions switching accounts or delegated principals to self-approve.

If **payment.update** lets clients set `status=APPROVED`, guarding only **payment.approve** is insufficient. Enforce property-level authorization and protected workflow transitions, including JSON Patch, nested updates, and imports.

### 17.4. Multi-tenant and object-level checks remain mandatory

A user lacking **payment.approve** in tenant south must still be DENIED even when they differ from the maker.

~~~text
PERMIT payment.approve ONLY WHEN
  principal active
  AND action granted for exact tenant/object
  AND payment in valid state
  AND accountable actor differs from maker
  AND ABAC and mandatory DENY do not block
  AND obligations fulfilled
~~~

**SoD is an added condition**, never a substitute for RBAC/ACL/ReBAC and tenant isolation.

## 18. Auditing, explaining conflicts, and monitoring

A good detector returns more than `conflicted=true`. When triggered, it should explain **which rule was violated, which permissions conflicted, which scopes intersected, and which data was used**.

### 18.1. Auditing blocked actions

~~~json
{
  "eventId": "sod-audit-937",
  "requestId": "req-752",
  "actorPrincipalId": "usr-an-secondary",
  "accountableHumanReference": "human-17",
  "action": "payment.approve",
  "resourceId": "pay-81",
  "resourceTenantId": "north",
  "policyId": "finance-sod-v4",
  "policyVersion": "v4",
  "constraintId": "maker-not-checker",
  "authorizationDecision": "DENY",
  "reason": "same_accountable_human_as_maker",
  "enforcementOutcome": "blocked",
  "executionOutcome": "not_started"
}
~~~

For **SSoD assignment conflicts**, audits should also record permission sources (direct/group/ACL/delegation), scope IDs, grant/proposed change references, and entitlement snapshot revisions. Never log unnecessary sensitive data such as invoice contents, bank account numbers, access tokens, or HR dossiers.

**Accountable human references** also require privacy protection. Use IDs or appropriate pseudonymous forms, partition by tenant, and restrict who can read audits.

### 18.2. Permission decision differs from execution outcome

~~~text
Authorization: DENY
PEP enforcement: blocked
Business execution: not_started
~~~

differs from:

~~~text
Authorization: PERMIT
PEP enforcement: allowed
Business execution: transaction_conflict / rolled_back / committed
~~~

A `PERMIT` from the PDP **does not mean** the payment was approved. Conversely, a **DENY followed by committed execution** is a severe alert requiring investigation into PEP bypasses, unchecked transactions, or inaccurate auditing.

### 18.3. Metrics and alerts

| Metric | Meaning |
| --- | --- |
| **sod_static_conflicts_total** | Count of toxic assignments found |
| **sod_runtime_denials_total** | Actions blocked in workflow |
| **sod_indeterminate_total** | Missing data or PDP/PIP failures |
| **sod_policy_publish_block_total** | Policy changes blocked due to conflict |
| **sod_exception_approvals_total** | Approved exceptions |
| **sod_exception_uses_total** | Exception uses, cross-checked against quotas |
| **sod_stale_entitlement_total** | Stale/inconsistent entitlement snapshots |
| **sod_identity_mapping_errors_total** | Unable to verify accountable actor |
| **sod_enforcement_mismatch_total** | DENY yet side effect occurred |
| **sod_grant_conflicts_total** | Races/conflicts when granting permissions |
| **sod_policy_diff_unexpected_total** | Unexpected new PERMITs after policy update |
| **sod_workflow_reopened_total** | Resets/reopens that could create re-approval paths |

Do not put high-cardinality `resourceId`/`userId`/raw financial values into metric labels; keep details in a protected audit system.

Alerts do not prove fraud on their own: toxic assignments can stem from migrations, new roles, or valid exceptions. Correlate policy version, actor identity, effective grants, tenant, resource, and execution outcome.

### 18.4. Responding when a conflict already exists

1. Verify genuine scope overlap and applicable effective permissions, not just two role names.
2. Triage risk, sensitive actions, and potentially affected transactions.
3. Block exercising the conflict at the PEP when policy requires; do not merely display a dashboard finding.
4. Adjust/revoke grants at the right source, checking remaining grant paths.
5. Inspect workflow history and transactions committed prior to detection.
6. Invalidate/revalidate caches, sessions, delegations, and entitlement snapshots.
7. Record approvals, changes, remediation results, and post-reviews.

Never delete approval history or strip all roles blindly if doing so destroys evidence or breaks in-flight processes.

## 19. Policy conflict detection test matrix

Setup:

- Tenants **north** and **south**; projects **alpha** and **beta** under north.
- User An holds requester in north/alpha; user Binh holds approver in north/alpha.
- Group **finance** holds approver in north and has nested subgroups.
- User Chi holds vendor creator.
- Payment **pay-81** prepared by An; payment **pay-82** prepared by Binh.
- Includes REST client, GraphQL mutations, batch API, background worker, policy management API, and audit.
- SSoD policy forbids **vendor.create + vendor.bankAccount.verify** on overlapping scopes; DSoD forbids self-approving prepared payments.

| Test | Expected outcome |
| --- | --- |
| An has requester in alpha, no approver | No static toxic pair from these two actions |
| An requests approver in same scope banned by separate SSoD | DENY grant if policy bans that pair |
| An has requester in alpha, approver in beta with disjoint scope | May be CLEAR if policy bans only overlap |
| An is requester tenant-wide north, approver in alpha | Scopes intersect, detector catches it |
| An is requester in north, approver in south | Follows policy scope; never assume global conflict is CLEAR |
| Group finance grants approver to An indirectly | Detector computes effective entitlements |
| Nested group adds release permission | Detector traverses required depth |
| Role hierarchy adds approver permission | Re-run detector even without new role grants |
| Object ACL allows An to approve pay-81 | Evaluate alongside object and other permissions |
| Indirect owner relation grants approve action | Do not skip ReBAC |
| Manager delegates approve permission to An | Check effective principal and delegation scope |
| Client sends `role=approver` without grant | No PERMIT |
| Two accounts of An prepare and approve | Compare stable accountableHumanId, not username |
| An has MFA on both accounts | MFA does not make two independent humans |
| An creates pay-81 then self-approves | DENY on server |
| Binh approves pay-81, valid role and state | May PERMIT if other conditions pass |
| An approves pay-82 created by Binh without grant | DENY despite different maker |
| User with approver in north tries approving south payment | DENY per real tenant |
| Client spoofs `payment.tenantId` in body | Does not override DB tenant |
| Client edits `preparedByHumanId` via PATCH | Must not alter audit/workflow history |
| GraphQL alias/mutation sets APPROVED directly | Server still blocks if violating SoD |
| PUT/JSON Patch writes `approvalStatus`/`approvedBy` | Field allowlist/workflow policy prevents bypass |
| Batch contains pay-81, pay-82 | Check permission/SoD per item |
| Worker holds broad service role after user lost permission | Cannot exceed delegated scope |
| Scheduled job runs after role revocation | Enforce per execution-time/fixed delegation policy |
| Concurrent requester and approver grants | Transaction/versioning blocks final toxic pair |
| Two users approve one payment concurrently | Guard state/version/cardinality at commit |
| Payment status changes after read before commit | Never commit against stale state |
| User already holds toxic roles when new policy publishes | Pre-publish analysis detects it |
| Broad PERMIT shadows DENY under first-applicable | Finding flags shadowing/precedence |
| PERMIT and DENY both match under deny-overrides | Decision is DENY per semantics |
| Only PERMIT create and PERMIT approve, no DENY | SoD constraint still blocks self-approval |
| ABAC conditions proven mutually exclusive | Analysis concludes only within modeled bounds |
| ABAC condition missing/unclear | Never mark CLEAR if evidence is needed |
| PIP group membership timeout | INDETERMINATE/fail closed |
| Incomplete graph entitlement snapshot | Never falsely report no-conflicts |
| PDP timeout at approval endpoint | Do not commit payment |
| Exception still Requested, not Approved | Never PERMIT |
| Approved exception for wrong tenant/payment | No effect |
| Expired or revoked exception | No PERMIT |
| `maxUses=1` exception invoked twice concurrently | At most one consumption succeeds if policy applies |
| User blocked by SoD self-approves exception | DENY |
| Break-glass missing required reason/audit | DENY per policy |
| Service principal spoofs `delegatedForPrincipalId` | Never trust client input |
| User A's approval history reused for payment B | Reject wrong resource binding |
| User's grant/role revoked while token unexpired | Never use stale rights past SLA |
| Cached PERMIT for An used by Binh | Never reuse cross-principal |
| Cached decision in north used in south | Never reuse cross-tenant |
| SoD cache of pay-81 used on pay-82 | Never reuse cross-resource |
| Audit says DENY yet DB shows APPROVED | Test catches PEP/enforcement mismatch |
| Audit reports committed when transaction rolled back | Test catches wrong outcome |
| User lacks view access on payment, error leaks maker | Avoid leaking unauthorized metadata |
| Role mapping change causes privilege creep | Diff tests + mandatory approval |

**Run negative tests against the real API/PEP and real database**, not solely against isolated detectors or the UI. Inspect responses, transaction state, audit/outbox, tokens/caches, and secondary paths.

### 19.1. Maker–checker invariants

~~~text
For each payment P in APPROVED or RELEASED:
  P.preparedByHumanId is verified;
  P.approvedByHumanId is verified;
  P.preparedByHumanId != P.approvedByHumanId;

If RELEASED requires independent releaser:
  P.releasedByHumanId is verified;
  P.releasedByHumanId != P.preparedByHumanId;
  P.releasedByHumanId != P.approvedByHumanId;
~~~

If an exception policy exists, express the invariant together with verified and properly consumed **exception evidence**, rather than simply dropping the inequality check.

### 19.2. Property-based tests and policy evolution

Generate test cases combining grants, nested groups, tenant/project scopes, two to three principals, payment states, and workflow transitions. Adding a new role/permission must by default **preserve SoD** unless an explicit rule/approval exists.

A particularly useful test is **actor swapping**: if the same person appears under two different `principalId` values with matching accountable identity, maker–checker must still block.

## 20. Case study: releasing payments with indirectly granted permissions

**Context:** A financial management SaaS has two tenants **atlas** and **nova**.

- An is **payment_requester** in atlas/project-A and creates payment **PAY-A**.
- Binh is **payment_approver** in atlas/project-A.
- Chi is **vendor_creator** in atlas, and also belongs to group `finance`; group `finance` was just granted **vendor.bankAccount.verify** across all of tenant atlas.
- Dung is admin in atlas/project-B, lacking approve permission in project-A.
- An owns a second account `An-admin`, granted approver permission via role hierarchy.
- PAY-A is a large payment requiring maker ≠ checker and release by a third person.
- Role `finance_viewer` is about to be edited to add `payment.release`.
- An administrator tries to publish a policy while testing only direct role bindings.
- The REST approve API is guarded, while a batch endpoint and workflow worker use a broadly privileged service principal.
- An emergency exception was self-requested by An and not yet approved.
- PIP occasionally times out; cached PERMITs on old tokens remain.
- PAY-B belongs to tenant nova, yet the client sends `tenantId=atlas` in the request.

**Questions:**

1. What conflict does group `finance` create for Chi? Why would a detector checking only direct roles miss it?
2. Can An use `An-admin` to self-approve PAY-A? Which identifier must be compared?
3. Can Binh approve PAY-A if all grants and other conditions hold?
4. Does Dung being project-B admin automatically allow approving PAY-A?
5. Why does approver permission in project-A not apply to PAY-B in nova?
6. If An alters `preparedBy` in JSON before approving, how must the server respond?
7. What conflicts can editing `finance_viewer` to add `payment.release` cause for users already holding requester/approver?
8. Why doesn't `deny-overrides` policy combining automatically block someone holding separate PERMIT rules for create and approve?
9. Does An's exception in `Requested` state open permissions? Who should approve it?
10. If PIP times out while verifying membership, what must the PEP do?
11. If two conflicting grants are issued concurrently, why is an application-level pre-check insufficient?
12. Can the worker service principal approve on An's behalf after An's permissions are revoked?
13. PAY-A needs a third person to release: which identities must be stored in history?
14. Can PAY-A's cached PERMIT be reused for PAY-B or another user?
15. What audit proves whether an action was blocked by SoD or actually committed?
16. What are the most critical integration tests for batch, worker, and policy publishing?

**Solution hints:**

1. Chi has **vendor.create** directly and **vendor.bankAccount.verify** indirectly via group `finance`, with intersecting scopes in atlas. The detector must compute effective grants.
2. **No** if `An-admin` and An represent the same accountable human; a different login does not create an independent approver.
3. **May PERMIT** if Binh holds approve permission on PAY-A, belongs to the right tenant/scope, payment is in valid state, and other conditions hold.
4. **No.** Project-B admin scope does not cover project-A.
5. Real tenant and object come from server/PIP, never headers/body. Without a grant in nova, DENY.
6. Never let clients edit maker history. Only authorized server workflow transitions write that field.
7. Users already holding `payment.prepare` or related permissions may gain new toxic pairs; pre-publish analysis must inspect current grants and role hierarchies.
8. Two separate PERMIT rules do not conflict in effect on the same request; explicit SoD constraints at assignment/workflow are needed.
9. **No.** Exceptions must be approved by an independent authorized person per policy, within scope/time, and audited.
10. **INDETERMINATE/fail closed**, never falling back to stale cached allows or client-declared roles.
11. Both checks may read the same old snapshot; commit requires synchronization/versioning over the constrained permission set.
12. Not by default. Must reauthorize the effective user at execution time or hold valid scoped/time-bound/revocable delegated authorization.
13. Maker, checker, and releaser **accountable human IDs**, plus separate service/delegation actors where needed.
14. No. Decisions must bind principal/action/resource/tenant/context and relevant revisions.
15. Audits need policy/constraint, principal, real tenant/resource, decision, enforcement, and execution outcome; committed must match the real transaction.
16. Test per-item batch checks, service identities, revocation, concurrency, false/unknown handling, policy diffs, client field spoofing, and secondary GraphQL/worker paths.

## 21. Policy conflict detection implementation checklist

- [ ] Explicitly define decision conflicts, SSoD, DSoD, and history-based SoD.
- [ ] Define toxic pairs/sets, cardinality, tenant/project/object scopes, and applicability conditions.
- [ ] Distinguish least privilege from separating one person's conflicting duties.
- [ ] Compute **effective grants** from direct roles, groups, ACLs, ReBAC, ownership, and delegation.
- [ ] Identify trusted accountable principals rather than comparing plain usernames.
- [ ] Verify real resource/tenant, never trusting client-supplied role, maker, approver, or scope.
- [ ] Analyze overlap, shadowing, unreachable rules, PERMIT/DENY precedence, and policy gaps.
- [ ] Define deny-overrides/combining, without using it as a substitute for explicit SoD constraints.
- [ ] Check conflicts before publishing policies and before any grant/group/role change.
- [ ] Check maker–checker and approver–releaser on the server at transaction time.
- [ ] Use transactions/locking/versioning/authorization epochs to prevent races.
- [ ] Never reuse a PERMIT across wrong principal, action, resource, or context.
- [ ] Missing, failed, or stale snapshots/PIPs never falsely conclude CLEAR/PERMIT.
- [ ] Independently approve break-glass/exceptions with scope, expiry, quota, audit, and review.
- [ ] Ensure batch, GraphQL, workers, CLIs, webhooks, and direct updates never bypass SoD.
- [ ] Prevent clients from altering actor history and workflow fields via mass assignment.
- [ ] Manage freshness of caches, tokens, delegated scopes, and revoked grants.
- [ ] Audit rule, reason, principal/scope, decision, enforcement, and commit outcome.
- [ ] Cover indirect roles, two accounts of one human, cross-tenant, concurrent grants, TOCTOU, and outages in negative tests.
- [ ] Reconcile existing toxic entitlements after policy/grant changes, measure propagation lag, and remediate findings.

## Key takeaways

**Policy conflict detection in Separation of Duties goes beyond finding a PERMIT rule colliding with a DENY rule.** It also detects **permissions that must not combine under the same principal/scope** and **steps that must not be executed by the same person in a workflow**. Evaluation must rely on **effective permissions, principal/action/resource/context, tenant/object scope, action history, and authoritative data sources**. Static SoD must be caught at grant time or policy-edit time; dynamic/history-based SoD must be enforced on the server when transactions transition state. **Without trusted PERMIT evidence or when conflicts cannot be verified, deny by default / fail closed**, while protecting concurrency, caches, delegation, exceptions, audits, and all API paths against self-approval or privilege escalation.
