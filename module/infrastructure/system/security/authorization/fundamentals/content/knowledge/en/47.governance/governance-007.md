# Separation of duties (supplement 2) — Separating duties in authorization and approval workflows

> **Chapter:** Governance  
> **Module:** `SECURITY_AUTHORIZATION_FUNDAMENTALS` — authorization across **subject, action, resource, context**, distinguishing authentication from authorization; practicing RBAC, ABAC, object/tenant-level permissions, server-side enforcement, policy governance, auditing, and access testing.

An application may enforce RBAC accurately on every endpoint yet still lack a critical control: the creator of a transaction can self-approve that very transaction. For instance, An is permitted to create refund requests and also permitted to approve them. If An can create a 30-million-VND request, self-approve it, and trigger payout, fraud or error risk goes unchecked by any independent person.

**Separation of duties (SoD)** prevents one principal from controlling all steps that create a conflict of interest. **Supplement 2** dives into enforcing SoD in multi-tenant systems: separating assigned vs. active permissions, maker–checker, quorum, resource-version-bound approvals, delegation, emergency access, transactional consistency, and testing.

SoD complements least privilege, RBAC, ABAC, and object-level permissions. It cannot be replaced by hiding UI buttons, adding MFA for one user, or naive role checks alone.

## 1. Learning objectives

After completing this lesson, learners will be able to:

1. Distinguish **Static Separation of Duties (SSD)**, **Dynamic Separation of Duties (DSD)**, and history/transaction-based SoD.
2. Design maker–checker, four-eyes principles, and risk-tiered approval quorums.
3. Model conflicts across **subject–action–resource–context**, role hierarchies, tenant-scoped roles, ACLs, and temporary delegations.
4. Prevent self-approval, role self-elevation, duplicate approval counting, and post-approval content tampering.
5. Enforce SoD in APIs/services, database transactions, and background workers without race conditions.
6. Design break-glass exceptions, audits, and change-management processes for SoD policies themselves.
7. Build negative tests, concurrency tests, revocation tests, and side-effect assertions.

## 2. What problem does SoD solve?

**Authorization** checks whether a subject may perform an action on a resource in the current context. **SoD** additionally checks whether the combination of actions and actors across a workflow violates accountability boundaries.

For example, Binh holds `refunds:approve`. Binh is also the creator of refund `R27`. Checking permissions alone passes Binh; checking SoD ensures Binh **cannot approve `R27` which he created**.

| Workflow | Functions to separate | What to prevent |
| --- | --- | --- |
| Refunds | Create request, approve, execute | One person completing an entire refund unilaterally |
| Procurement | Propose, approve vendor, disburse | Self-dealing with related parties |
| Account management | Request role, approve, provision role | Requester self-granting privileges |
| Policy changes | Author, review, deploy | Pushing overly broad permit rules to production alone |
| Software delivery | Write code, review, release | Bypassing independent review on sensitive changes |
| Data export | Request export, approve, download | Extracting data beyond approved purpose |
| Audit | Execute transaction, reconcile, delete logs | Concealing one's own mutations |

**Authentication differs from SoD.** Valid login and MFA verify who is acting (within the method's assurance guarantees); one person completing MFA twice does not make two independent approvers.

**Least privilege also differs from SoD.** Least privilege minimizes each person's permission set; SoD governs toxic combinations and sequences of actions even when each individual permission is justified.

## 3. Three SoD models to distinguish

### 3.1. Static Separation of Duties (SSD)

SSD prohibits a subject from being **simultaneously assigned** conflicting roles or permissions within the same scope.

```text
SSD Rule:
Within the same tenant, one person cannot simultaneously hold
  payment_creator
and
  payment_reconciler
if the two roles could create and conceal a transaction.
```

This rule is evaluated during role assignment, group addition, role-hierarchy changes, and access reviews. Check more than directly assigned role names: a higher role may **inherit** both conflicting permissions.

SSD suits structural separations, though it can be restrictive when a legitimate specialist needs to create transaction A and approve transaction B.

### 3.2. Dynamic Separation of Duties (DSD)

DSD lets one person hold multiple roles yet **prohibits activating conflicting roles simultaneously** within a single session or working context.

```text
User assigned: requester, approver
Session 1: activates requester only
Session 2: activates approver only
```

DSD must be enforced server-side. Client-sent `activeRoles` lists are never sufficient authorization proof. Address multi-session activation explicitly: if a user creates a transaction in session 1 and approves it in session 2, **session-level DSD alone fails to stop self-approval**.

### 3.3. History-based or workflow-based SoD

This model inspects **history on a specific object**. One person may create and approve different transactions, yet never perform both on **the same transaction**.

```text
canApprove(refund, actor) =
  hasPermission(actor, "refunds:approve")
  AND actor.id != refund.createdBy
  AND actor.id not already among approvers of this refund
  AND refund.status == "submitted"
  AND all tenant, object, context conditions hold
```

Some organizations also apply **temporal SoD**: for instance, someone who just edited beneficiary details cannot approve a disbursement using those details within a cooldown window. This relies on verified action trails and trusted timestamps.

| Model | When evaluated? | Strength | Limitation |
|---|---|---|---|
| SSD | Role/grant assignment | Prevents conflicts upfront | Can be rigid for flexible duties |
| DSD | Role/session activation | Flexible, limits concurrent active rights | Bypassable across sessions unless bound to transactions |
| Workflow SoD | Each step on a resource | Prevents specific self-approval | Requires immutable history and transactions |
| Temporal SoD | Based on elapsed time / prior action | Reduces post-edit conflicts | Needs trusted clock and audit trail |

High-risk systems often combine multiple models simultaneously.

## 4. Maker–checker and the four-eyes principle

**Maker** creates or proposes a transaction. **Checker** inspects and independently approves it. A worker or executor may be a third party acting post-approval.

- **Four-eyes principle** typically requires at least one independent checker distinct from the maker.
- **Dual control** may require two principals jointly participating in a sensitive operation per protocol.
- **Quorum approval** requires a threshold of valid approvals, such as two distinct checkers out of three authorized reviewers.
- **Approval chain** may mandate specific role tiers, not merely headcount.

Illustrative example in tenant A:

| Refund amount | Proposed approval condition |
|---|---|
| Under 5 million VND | One checker distinct from maker |
| 5 million to under 50 million VND | Two independent checkers, distinct from maker |
| 50 million VND and above | Two checkers plus an additional risk-governance step |

These thresholds are solely for policy-design study, not legal or universal standards.

### 4.1. Count independent humans, not button clicks

| Maker | Approval 1 | Approval 2 | Sufficient for two independent checkers? |
|---|---|---|---|
| An | Binh | Chi | Potentially, if both hold proper permissions |
| An | Binh | Binh | No |
| An | An | Chi | No; maker's approval is invalid |
| An | Binh | Second account also owned by Binh | No if two real people are required |
| An | Binh | Worker signing on Binh's behalf | Does not create an independent checker |
| An | Binh | Delegate authorized by Binh | Depends on approved independence/delegation rules |

**Distinct account IDs do not guarantee two independent people.** Systems may need identity linking and trusted org data if policy requires separation by real human, department, or conflict of interest. Collect only attributes strictly necessary for enforcement.

### 4.2. Quorum does not replace authorization

Two people claiming to be checkers is not enough. Every approval must also verify permission, tenant, resource scope, actor status, MFA/approval context if applicable, and the approved content version. If a checker lacks `refunds:approve`, their approval is invalid.

## 5. Modeling SoD with subject–action–resource–context

An illustrative approval request:

```json
{
  "subject": {
    "id": "user_binh",
    "tenantId": "tenant_A",
    "permissions": ["refunds:approve"]
  },
  "action": "refunds:approve",
  "resource": {
    "id": "refund_27",
    "tenantId": "tenant_A",
    "createdBy": "user_an",
    "amountVnd": 20000000,
    "version": 3,
    "status": "submitted"
  },
  "context": {
    "mfaFresh": true,
    "policyVersion": "refund-sod-v4"
  }
}
```

| Component | What to check | Trusted source |
|---|---|---|
| **Subject** | Stable ID, active membership, effective permissions | Identity and entitlement stores |
| **Action** | Create/approve/execute/role grant | Server-side endpoint mapping |
| **Resource** | Tenant, maker, amount, version, status | Workflow database |
| **History** | Prior approvers, editors, executors | Event/audit/workflow store |
| **Context** | MFA, time, purpose, incident, delegation | Trusted session/approval providers |
| **Obligation** | Audit, quorum, expiration, notifications | Policy and enforcing service |

Never use `subjectId` from the request body to identify the checker. The server must resolve the actor from verified authentication. Similarly, never trust client-declared `approved: true`, `tenantId`, or `role` as authorization proof.

### 5.1. Authorization policy and SoD policy must combine

```text
ALLOW approve if:
    identity and token are valid
AND actor is active
AND actor holds refunds:approve in exact tenant
AND actor is authorized for the specific refund
AND refund is pending approval
AND actor differs from maker
AND actor has not already approved this version
AND context/additional conditions hold
AND no mandatory deny rule applies
```

SoD is not a standalone `OR` branch bypassing tenant/ACL checks. In multi-rule policy engines, verify and test the exact allow/deny combining algorithm used by your engine.

## 6. Role hierarchies, groups, and tenant scopes

### 6.1. Indirect permission conflicts

Suppose SSD prohibits holding `maker` and `checker`. A `finance_manager` role inheriting both permissions violates SSD even though the user was assigned only one role name. Controls must compute **effective permissions**, including role hierarchies, group memberships, direct grants, and temporary grants.

| Permission source | Conflict path | Control |
|---|---|---|
| Assigning two direct roles | Maker + checker | Check SSD at assignment |
| Inherited role | Manager holds both create/approve | Check effective permissions |
| Group membership | Groups A and B grant conflicting rights | Check during group sync |
| Direct permission | Ad-hoc grant bypasses role check | Share unified conflict policy |
| Delegation | Maker receives checker's delegation | Check both actor and represented principal |
| Temporary elevation | 30-minute privilege creates SSD conflict | Check at grant, activation, and renewal |
| Service account | Job uses broad rights to self-approve | Scope duties and business authorization |

### 6.2. Multi-tenant SoD

A user may hold `maker` in tenant A and `checker` in tenant B. Do not automatically treat roles in two separate tenants as conflicting; check **policy scope**. However, the user must never use tenant B's checker rights to approve tenant A's refund.

Every request must verify the active tenant, membership/permissions in that tenant, and the resource's real tenant. For legitimate shared/delegated cross-tenant transactions, policy must define who may approve; never rely on an arbitrary client-sent header.

### 6.3. Platform admins are not inherently exempt from SoD

Platform-wide operational roles may carry technical access yet still require independent approval to edit policies, grant privileges, or export customer data. Any exception must be explicitly designed, time-bounded, scoped, justified, and audited—never `if isAdmin then allow`.

## 7. Workflow state machine and approved content

```mermaid
flowchart TD
    A[Draft] --> B[Submitted - lock content version]
    B --> C{Independent & authorized checker?}
    C -->|No| X[Deny and audit]
    C -->|Yes| D[Record approval bound to request/version]
    D --> E{Independent quorum met?}
    E -->|Not yet| B
    E -->|Met| F[Approved]
    F --> G{Worker still authorized & version matches?}
    G -->|No| Y[Block, require re-review]
    G -->|Yes| H[Executing]
    H --> I[Executed and audited]
    B --> J[Cancelled]
```

Example transitions:

| From state | Action | Condition | To state |
|---|---|---|---|
| Draft | Submit | Maker authorized, valid data | Submitted |
| Submitted | Approve | Checker ≠ maker, valid tenant/ACL, version | Submitted or Approved |
| Submitted | Edit | Authorized actor edits | New Draft version, void prior approvals |
| Approved | Execute | Quorum still valid, content/version unchanged | Executing |
| Executing | Complete | External transaction succeeds idempotently | Executed |
| Approved | Change beneficiary | Cannot edit silently | Return to inspection and re-approval |
| Executed | Approve/Edit | Invalid | Deny |

### 7.1. Preventing post-approval data tampering

If a checker approves 2 million for beneficiary X, the maker must not be able to change it to 200 million for beneficiary Y while keeping `approved` status.

Protections:

1. Store all business-significant fields with a request version.
2. Upon submission, have the server compute a snapshot or digest from canonicalized payload data.
3. Approvals reference exact request ID, version, and digest/snapshot.
4. Altering amount, beneficiary, or critical conditions increments the version and invalidates prior approvals.
5. Workers verify version/digest before execution; reject mismatches.
6. Audit revision history and approved versions.

Digests must be computed server-side from a canonical representation; never accept a client-supplied digest as independent proof. Monetary amounts need exact integer/decimal types to avoid floating-point errors.

### 7.2. Approval expiration and revocation

Approvals may expire or be revoked. Policy must specify whether an approval valid at decision time stays valid if the checker's permissions are revoked before execution. There is no single rule for every business; define a consistent model and test it accordingly. A boolean `approved=true` lacking actor, timestamp, or version rarely proves SoD.

## 8. TypeScript: Typed, fail-closed SoD policy

This is standalone policy-logic example code, not a full framework. Inputs for actor, resource, and approvals must be loaded server-side from trusted sources.

```ts
type Permission =
  | "refunds:create"
  | "refunds:approve"
  | "refunds:execute";

type Principal = {
  id: string;
  tenantId: string;
  active: boolean;
  permissions: ReadonlySet<Permission>;
};

type Approval = {
  actorId: string;
  tenantId: string;
  requestVersion: number;
  approvedAtMs: number;
  expiresAtMs: number;
  revoked: boolean;
};

type Refund = {
  id: string;
  tenantId: string;
  createdBy: string;
  amountVnd: number;
  beneficiaryId: string;
  version: number;
  status: "draft" | "submitted" | "approved" | "executed";
  approvals: readonly Approval[];
};

type TrustedContext = {
  nowMs: number;
  mfaFresh: boolean;
};

type Decision =
  | { allow: false; reason: string }
  | { allow: true; checkerCountRequired: number };

function requiredApprovals(amountVnd: number): number {
  return amountVnd >= 5_000_000 ? 2 : 1;
}

function validApproval(
  approval: Approval,
  refund: Refund,
  nowMs: number
): boolean {
  return approval.tenantId === refund.tenantId &&
    approval.requestVersion === refund.version &&
    approval.actorId !== refund.createdBy &&
    !approval.revoked &&
    Number.isFinite(approval.expiresAtMs) &&
    nowMs < approval.expiresAtMs;
}

function authorizeApproval(
  actor: Principal,
  refund: Refund,
  context: TrustedContext
): Decision {
  if (!actor.active) {
    return { allow: false, reason: "inactive_principal" };
  }
  if (actor.tenantId !== refund.tenantId) {
    return { allow: false, reason: "cross_tenant" };
  }
  if (!actor.permissions.has("refunds:approve")) {
    return { allow: false, reason: "missing_approve_permission" };
  }
  if (refund.status !== "submitted") {
    return { allow: false, reason: "invalid_state" };
  }
  if (actor.id === refund.createdBy) {
    return { allow: false, reason: "self_approval" };
  }
  if (refund.approvals.some(a => a.actorId === actor.id)) {
    return { allow: false, reason: "duplicate_checker" };
  }
  if (!context.mfaFresh || !Number.isFinite(context.nowMs)) {
    return { allow: false, reason: "context_not_verified" };
  }
  if (!Number.isSafeInteger(refund.amountVnd) ||
      refund.amountVnd <= 0) {
    return { allow: false, reason: "invalid_amount" };
  }
  return {
    allow: true,
    checkerCountRequired: requiredApprovals(refund.amountVnd)
  };
}

function independentApprovalCount(
  refund: Refund,
  nowMs: number
): number {
  return new Set(
    refund.approvals
      .filter(a => validApproval(a, refund, nowMs))
      .map(a => a.actorId)
  ).size;
}
```

**Model limitations:** this function checks independence by actor ID only. If real-person or department separation is required, add relationship/conflict checks. Object/ACL permissions must also be verified before applying this function; matching tenant alone is insufficient. The 5-million threshold is illustrative and should come from active policy versions. `mfaFresh` must be server-verified, not a request-body boolean.

### 8.1. Action rules determined on the server

APIs must not trust payloads like:

```json
{
  "approverId": "user_binh",
  "role": "finance_approver",
  "approved": true
}
```

A client can fabricate that payload. The server identifies the actor from verified session/token data, queries permissions, tenant, approval history, and refund state, and records the approval only when every check passes.

## 9. Transactions, unique constraints, and race prevention

Two concurrent requests from the same actor could both read "not yet approved" and both insert approvals. If the system counts rows naively, one person could count as two checkers.

### 9.1. PostgreSQL example schema

```sql
CREATE TABLE refund_requests (
  id TEXT NOT NULL,
  tenant_id TEXT NOT NULL,
  created_by TEXT NOT NULL,
  amount_vnd BIGINT NOT NULL CHECK (amount_vnd > 0),
  beneficiary_id TEXT NOT NULL,
  status TEXT NOT NULL,
  version BIGINT NOT NULL,
  PRIMARY KEY (tenant_id, id)
);

CREATE TABLE refund_approvals (
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  request_id TEXT NOT NULL,
  request_version BIGINT NOT NULL,
  actor_id TEXT NOT NULL,
  approved_at TIMESTAMPTZ NOT NULL,
  expires_at TIMESTAMPTZ NOT NULL,
  revoked_at TIMESTAMPTZ,
  FOREIGN KEY (tenant_id, request_id)
    REFERENCES refund_requests(tenant_id, id),
  UNIQUE (tenant_id, request_id, request_version, actor_id)
);
```

The unique constraint prevents **two approvals from the same actor on the same request version** at the database layer; it does not inherently know whether the actor is the maker or holds the right role. Those business rules belong in policy/service logic. If workflows support revoking and re-approving, model history/revisions cleanly instead of deleting audit traces.

### 9.2. Transaction pseudocode

```ts
async function approveRefund(
  verifiedActorId: string,
  requestedTenantId: string,
  refundId: string,
  expectedVersion: number
) {
  return database.transaction(async tx => {
    const actor = await loadCurrentPrincipal(
      tx, verifiedActorId, requestedTenantId
    );
    if (!actor) throw new HttpError(403, "Forbidden");

    // SELECT ... FOR UPDATE; tenant predicate is mandatory.
    const refund = await loadRefundForUpdate(
      tx, requestedTenantId, refundId
    );
    if (!refund) throw new HttpError(404, "Not found");
    if (refund.version !== expectedVersion) {
      throw new HttpError(409, "Refund changed");
    }

    const context = await buildTrustedContext(actor, refund);
    const decision = authorizeApproval(actor, refund, context);
    if (!decision.allow) throw new HttpError(403, "Forbidden");

    await insertApproval(tx, {
      tenantId: refund.tenantId,
      refundId: refund.id,
      requestVersion: refund.version,
      actorId: actor.id,
      approvedAtMs: context.nowMs,
      expiresAtMs: context.nowMs + 900000
    });

    const updated = await loadRefundWithApprovals(tx, refund);
    const count = independentApprovalCount(
      updated, context.nowMs
    );
    if (count >= decision.checkerCountRequired) {
      await transitionToApproved(tx, {
        tenantId: refund.tenantId,
        refundId: refund.id,
        expectedVersion: refund.version
      });
    }
    await appendAudit(tx, {
      actorId: actor.id,
      action: "refunds:approve",
      refundId: refund.id,
      version: refund.version
    });
  });
}
```

Production systems need explicit locking/transaction isolation and unique/version conflict handling. If entitlement or approval providers live outside the database, local transactions do not automatically guarantee source data stays valid; design consistency and revalidation accordingly. Denied-decision audits must be written outside rolled-back transactions if policy requires logging denials. Payout workers may need transactional outboxes and idempotency to avoid duplicate disbursements.

### 9.3. Quorum based on independent actors

Never use API call counts as vote counts. Count distinct eligible principals on the **exact same version**, unrevoked, unexpired, distinct from maker, and satisfying conflict-of-interest rules. When policies require 2-of-3 or an auditor sign-off, counting distinct actors is only the first step.

## 10. TOCTOU: Permissions or data changing before execution

**Time-of-check/time-of-use** occurs when authorization conditions change between approval and execution.

```text
10:00 An creates refund R27, 2 million VND, beneficiary X
10:03 Binh approves R27, version 2
10:04 An edits beneficiary to Y without bumping version
10:05 Worker executes using the modified data
```

To prevent this:

- Post-submission, block editing sensitive fields—or force edits to create a new version and void prior approvals.
- Approvals must reference a server-verified version/digest.
- Workers re-verify state, tenant, scope, version, quorum, and approval validity.
- Transitioning to `executing` must be atomic so two workers never execute one refund twice.
- Use idempotency keys scoped by tenant/request/version for external calls.
- Link business actor, checkers, and executor in audit logs.

A worker's `ServiceAccount` may have technical database privileges, yet **is not an independent checker** and must not bypass job business authorization. Jobs must carry references to scoped/time-bounded grants or be re-authorized at execution time.

## 11. Delegation and conflict of interest

**Delegation** lets one principal perform tasks on behalf of another within approved limits. This introduces SoD hazards: a maker might receive delegation from a checker, or two approvers might effectively represent the same principal.

A delegation record should include:

| Attribute | Meaning |
|---|---|
| Delegator | Principal granting delegation |
| Delegatee | Principal receiving delegation |
| Tenant | Tenant scope |
| Actions/resources | Specific delegated permissions |
| Start/expiry | Effective time window |
| ApprovedBy | Independent approver when required |
| RevokedAt | Revocation state |
| Reason/policyVersion | Rationale and governing policy |

Rules to evaluate:

- Never delegate above the delegator's current permissions or across tenants.
- Never allow a maker to become checker via delegation.
- When a delegatee approves, audit both the **real actor** and the **represented principal**.
- If two different actors represent the same underlying principal, do not count them as two independent checkers.
- Check conflicts of interest using defined organizational attributes; never guess personal relationships.
- Revoking underlying source permissions may invalidate delegations under the chosen authorization model.

### 11.1. Individual vs. organizational independence

Two accounts owned by one human can both pass `actorId !== makerId` without achieving real independence. For sensitive transactions, manage identity lifecycle and account linking when someone holds two work accounts. Some organizations also require approvers from a separate department, which must be defined clearly using trusted data.

## 12. Break-glass and temporary privileges

During emergencies, sufficient approvers may be unavailable. **Break-glass** is a pre-defined controlled exception, not an `if emergency then allow all` branch.

A valid emergency path should specify:

1. Who may request and activate emergency permissions.
2. Justification/incident ID and action, tenant, and resource scope.
3. MFA or additional verification where feasible.
4. Short TTL, execution limits, and revocation conditions.
5. Durable auditing and immediate alerts to independent monitors.
6. Post-incident review and verification that related grants and tokens/caches are revoked.
7. No disabling auditing or opening platform-wide access beyond incident scope.

Temporary grants can also violate SSD: someone holding `maker` could receive `checker` for 15 minutes. Check conflicts **at grant time**, without waiting for the role to expire. Cached allows must never outlive grant expiry or approval conditions.

## 13. Governance for SoD policies themselves

If the same engineer can author, self-approve, and deploy a policy removing SoD checks, policy governance itself breaks down.

| Stage | Accountable party | Evidence |
|---|---|---|
| Propose | Business owner describes risk | Ticket, risk analysis |
| Design | Security/architect defines conflict matrix | Policy specification |
| Implement | Engineer writes rules/tests | Diff, test matrix |
| Review | Independent reviewer | Approval record |
| Deploy | Release owner applies approved artifact | Version, digest, rollout log |
| Monitor | Ops/security review decisions and errors | Metrics, audit |
| Recertify | Owner inspects roles/grants and exceptions | Access recertification |

A policy edit can expand the `allow` set without granting any new roles. Reviews must compare before/after allow/deny outcomes—especially maker self-approval, cross-tenant behavior, and handling of pending approvals.

### 13.1. Operational metrics

Track SSD conflicts at role assignment, denied self-approvals, unmet quorums, expired approvals, active/overdue break-glass grants, p95 approval latency, and workflows missing audit. If approvals are too slow, increase checker capacity or safe delegation—never turn off SoD to boost throughput.

## 14. Audits proving maker, checker, and executor

An audit event must trace real identity, tenant, action, resource, version, decision, and outcome. Example:

```json
{
  "event": "refund.approval",
  "requestId": "refund_27",
  "tenantId": "tenant_A",
  "requestVersion": 3,
  "makerId": "user_an",
  "checkerId": "user_binh",
  "decision": "allow",
  "policyVersion": "refund-sod-v4",
  "payloadDigestRef": "digest_ref_3",
  "correlationId": "req_8a42",
  "approvedAt": "2026-11-28T09:00:00Z"
}
```

Separate **authorization decisions** from **workflow transitions** and **side effects**:

- A decision might be `deny` yet the DB still mutated due to misordered checks—this remains a violation.
- An approval might commit while an external execution fails—you need visibility into true state.
- Workers may retry; audit must show whether funds moved once or multiple times.
- Never log raw access tokens, secrets, full payment details, or unnecessary personal data.
- Audit logs must be protected against unauthorized editing/deletion with proper retention.

Checkers must see the exact content version they are approving, including amount, beneficiary, rationale, and recent edits; the UI helps visibility, while the server guarantees integrity.

## 15. Advanced SoD testing matrix

Fixtures include tenants A/B; An as maker; Binh and Chi as checkers; a user with multi-tenant roles; a worker with a service identity; refund `R27` in tenant A.

| Test | Scenario | Expectation |
|---|---|---|
| Positive control | Authorized Binh approves `R27` created by An | Allow |
| Self-approval | An holds approve permission and is maker | Deny |
| Missing permission | Binh differs from An yet lacks approve permission | Deny |
| Wrong tenant | Tenant B checker approves tenant A refund | Deny |
| Wrong object grant | Role sufficient yet ACL excludes this refund | Deny |
| Duplicate | Binh approves same version twice | Counts as one valid vote |
| Quorum | Binh approves twice, Chi absent | Two-checker threshold unmet |
| Valid quorum | Authorized Binh and Chi on same version | Threshold met |
| Two accounts, one person | Distinct checker IDs sharing linked human identity | Deny if policy requires two humans |
| Role hierarchy | Manager indirectly holds two SSD-conflicting rights | Block grant/activation accordingly |
| Multi-session DSD | Maker creates in session A, approves in B | Does not bypass transaction SoD |
| Tenant-scoped role | Approver in B tries applying role to A | Deny |
| Amount edited post-approval | Version increments | Old approval ignored |
| Beneficiary edited post-approval | Digest differs | Does not execute |
| Expired approval | `now >= expiresAt` | Ignored |
| Revoked approval | Approval was revoked | Ignored |
| Role revoked | Checker loses permission before new request | Deny |
| Delegation | Maker delegated by checker | Does not bypass self-approval |
| Provider outage | Unable to load ACL or approval history | Fail-closed |
| Race | Two concurrent Binh approve requests | Unique/transaction prevents double vote |
| Worker retry | Execute message delivered twice | Does not disburse twice |
| Expired break-glass | Cached allow still lingers | Does not execute |
| Side effects on deny | API returns 403 for An self-approving | No DB/job/event changes |

### 15.1. Positive controls are crucial

Using an expired maker token might return `401`, which **fails to prove** the system enforces self-approval checks. Good tests ensure:

1. Valid maker token, authorized to approve refunds **created by others**.
2. Maker calls approve on a refund they created themselves.
3. Outcome is denied due to SoD, not authentication or schema errors.
4. No unauthorized approval, state transition, event, or job occurs.

## 16. Illustrative unit and integration tests

The code uses Jest style; fixtures and HTTP clients are hypothetical and must connect to real application components.

```ts
const NOW = Date.parse("2026-11-28T09:00:00Z");

const maker: Principal = {
  id: "user_an",
  tenantId: "tenant_A",
  active: true,
  permissions: new Set(["refunds:create", "refunds:approve"])
};
const checker: Principal = {
  id: "user_binh",
  tenantId: "tenant_A",
  active: true,
  permissions: new Set(["refunds:approve"])
};
const refund: Refund = {
  id: "refund_27",
  tenantId: "tenant_A",
  createdBy: maker.id,
  amountVnd: 20_000_000,
  beneficiaryId: "beneficiary_X",
  version: 3,
  status: "submitted",
  approvals: []
};
const context: TrustedContext = { nowMs: NOW, mfaFresh: true };

describe("refund separation of duties", () => {
  it("denies maker self-approval", () => {
    expect(authorizeApproval(maker, refund, context).allow)
      .toBe(false);
  });

  it("allows independent checker approval", () => {
    expect(authorizeApproval(checker, refund, context).allow)
      .toBe(true);
  });

  it("denies checker from another tenant", () => {
    const other = { ...checker, tenantId: "tenant_B" };
    expect(authorizeApproval(other, refund, context).allow)
      .toBe(false);
  });

  it("does not count two approvals from the same person", () => {
    const approval: Approval = {
      actorId: checker.id,
      tenantId: refund.tenantId,
      requestVersion: refund.version,
      approvedAtMs: NOW,
      expiresAtMs: NOW + 600000,
      revoked: false
    };
    expect(independentApprovalCount(
      { ...refund, approvals: [approval, approval] }, NOW
    )).toBe(1);
  });

  it("does not count approvals for an old version", () => {
    const oldApproval: Approval = {
      actorId: checker.id,
      tenantId: refund.tenantId,
      requestVersion: 2,
      approvedAtMs: NOW,
      expiresAtMs: NOW + 600000,
      revoked: false
    };
    expect(independentApprovalCount(
      { ...refund, approvals: [oldApproval] }, NOW
    )).toBe(0);
  });
});
```

For integration tests, call APIs with real fixture tokens, test positive/negative controls, and inspect the DB after each request. Add concurrency tests when two checkers approve, when a maker edits amount between check and commit, when permissions are revoked, and when workers retry. Pure policy unit tests do not prove endpoints actually invoke the PEP.

## 17. Lab exercise: SoD in a multi-tenant financial SaaS

**Context:** Platform has `viewer`, `finance_operator`, `finance_approver`, `tenant_admin`, and `platform_admin`. APIs:

```text
POST /tenants/{tenantId}/refunds
POST /tenants/{tenantId}/refunds/{id}/submit
POST /tenants/{tenantId}/refunds/{id}/approvals
POST /tenants/{tenantId}/refunds/{id}/execute
POST /tenants/{tenantId}/role-requests
POST /tenants/{tenantId}/role-requests/{id}/approve
```

Hypothetical rules: makers cannot self-approve; refunds of 5 million or more require two independent checkers; editing amount/beneficiary invalidates approvals; granting admin roles follows a separate workflow; emergency exceptions must be logged and post-reviewed.

**Tasks:**

1. Write SSD, DSD, and workflow SoD matrices for critical permissions.
2. Model subject–action–resource–context for each endpoint; identify trusted data sources.
3. Draw the state machine and transition conditions covering versions/approvals.
4. Design the approval table, unique constraints, quorum checks, and revocation handling.
5. Write policies blocking self-approval, cross-tenant approval, conflicting role hierarchies, and improper delegation.
6. Design transactions so two concurrent approve requests cannot create two votes.
7. Bind approvals to content/version so workers cannot execute modified payloads.
8. Design idempotency when workers receive duplicate execute commands.
9. Describe break-glass with TTL, alerts, and independent auditing.
10. Write positive/negative tests, concurrency tests, and DB, queue, event, and audit assertions after each request.

**Completion criteria:** creators cannot unilaterally complete risky transactions; every approval comes from a valid, policy-independent checker in the right tenant/resource/version; workers execute only with valid live evidence; exceptions have scope, duration, and audit.

## 18. Key principles to remember

1. **SoD governs permission combinations and action sequences**, complementing RBAC, ABAC, ACLs, tenant isolation, and least privilege.
2. **SSD governs assigned permissions, DSD governs activated permissions, and workflow SoD governs who acted on each object.**
3. **MFA or two accounts do not automatically create two independent approvers**; quorums must count valid checkers per business criteria.
4. **Holding a valid approve permission is not enough:** you must still check maker, object, tenant, version, state, and context.
5. **Approvals must bind to approved content**, and sensitive edits must invalidate prior approvals.
6. **Transactions, unique constraints, versions, and idempotency** prevent duplicate approvals, TOCTOU, and repeated execution.
7. **Delegation, role hierarchies, service accounts, break-glass, and caches** can create SoD bypass paths unless threat-modeled.
8. **Governance requires independent reviews, auditing, and regression testing**; a UI ID comparison never replaces server-side constraints.
