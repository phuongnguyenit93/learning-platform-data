# Approval policy documentation

"High-value orders must be approved by a manager" sounds clear to the author, yet leaves room for many interpretations: how much counts as high-value, a manager of which tenant, approved before or after payment capture, and can the requester self-approve using another account? If documentation does not answer, each API, worker, and operational tool may enforce a different policy.

In the **Documentation** chapter of the Business Logic Security module, approval policy documentation means describing a business approval policy precisely enough for operators to understand, developers to implement, and testers to verify. It must link object-level permissions, business invariants, state machine, approved content, transactions, and idempotency.

This lesson focuses on documenting the approval of **business operations**, such as refunds, price changes, or order releases. Who approves the policy document itself is a separate governance process, which must also be documented but does not substitute for per-transaction approvals.

## 1. A good policy must produce verifiable decisions

### 1.1. Write clearly enough that two independent people reach the same conclusion

Given the same actor, object, state, data, and policy version, a reader must be able to determine whether the action is allowed, which approvals are still missing, and which data changes alter the decision.

| Vague statement | What is unclear | Verifiable formulation |
|---|---|---|
| Managers may approve refunds | Which manager, permission on which order? | Principal with `FINANCE_MANAGER` in the refund's tenant satisfying independence counts toward the manager slot |
| Large transactions need two approvals | Two clicks or two people? | Two independent principals by identity key, distinct from maker; each fills at most one slot |
| Once approved, it may run | Which version approved, still valid? | Dispatch only when approval binds the exact protected revision, is unexpired, and satisfies all execution-gate conditions |
| Editing data requires re-approval | Which fields, do comments count? | Changing amount, currency, payment reference, or mandatory reason increments approval revision and invalidates prior approvals |
| Retry on error | Retry approval or refund? | Retrying same intent looks up same decision/operation per scope; provider timeout must not create a new refund obligation |
| Overdue items auto-handle | Overdue waiting on whom, auto-approved? | Expiring before dispatch transitions to `EXPIRED`; exceeding SLA only alerts/escalates, never self-creates approval |

The specific numbers and roles in this lesson are **hypothetical policies for learning**, not universal requirements for every organization or industry.

### 1.2. Documentation must state both permitted and forbidden conditions

An approval matrix listing only allowed roles does not express the full rule. Negative conditions must also be recorded: different tenant, self-approval, expired approval, wrong object version, total amount exceeding obligation, or already dispatched operation.

According to the [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html), permissions must be checked consistently, following least privilege and deny-by-default. When translated into business documentation, subject, resource, action, and conditions must be described clearly; listing role names or hiding UI buttons alone is insufficient.

## 2. Standardizing terminology before creating the approval table

| Term | Definition used in this lesson |
|---|---|
| Maker/requester | Person who creates or submits a business intent requiring approval |
| Approver | Person authorized to make decisions for the right scope who meets independence conditions |
| Quorum | Required set of slots/decisions, comprising roles and independent people, not click counts |
| Protected revision | Version of fields protected by approval; distinct from every technical row update |
| Approval snapshot | Content and context presented to the approver for confirmation |
| Decision | One approve/reject action with specific actor, object, revision, policy, and outcome |
| Execution gate | Final check before accepting an approved obligation for execution |
| Operation | Durable identifier of an execution intent, surviving retries and restarts |
| Delegation | Scoped and time-bounded delegation; must be explicitly permitted by policy |
| Break-glass | Separately controlled emergency exception workflow, if permitted by the organization |

Authentication establishes identity; authorization determines permissions; approval is a business decision inside a workflow. Re-authenticating or completing MFA does not automatically substitute for an approve decision bound to the right content.

If policy requires two people, define "independent person" by organization-managed identity key. Two different accounts belonging to the same person do not by default satisfy quorum. Shared accounts weaken the ability to prove independence and accountability; documentation must specify limits or prohibitions per the chosen model.

## 3. Structure of an approval policy document

### 3.1. Governance metadata

The document should include policy ID, version, governance status, owner, policy approver, effective date, scope, and superseded versions. State clearly whether this is an accepted normative policy or an unapplied draft.

Document status is not transaction state. A file labeled "published" does not make a refund `APPROVED`; an `APPROVED` refund also does not prove the current policy is deployed properly across all entry points.

### 3.2. Items that must be discoverable

1. Purpose, operations, and objects in scope; unsupported cases.
2. Business invariants and consequences to prevent.
3. Trusted data sources, monetary units, threshold calculation, and aggregation rules.
4. Actors/roles/relationships, tenant/object scope, and independence conditions.
5. Approval matrix with clear thresholds and boundaries.
6. State machine, guards, side effects, and where approvals are consumed or invalidated.
7. Protected fields, expiration, revocation, permission changes, and policy migration.
8. Transaction, concurrency, idempotency, and unknown-outcome handling contracts.
9. Exceptions, delegation, timeout/SLA, and escalation.
10. Audit/evidence, sensitive data, and links from rule → implementation → test.

If an item remains unresolved, record the open question, owner, and impact. Never implicitly use "admin can handle it" as the answer for missing rules.

## 4. Running example: refund approval policy

### 4.1. Fixture and scope

Hypothetical policy `REFUND-APPROVAL` version 3 applies to refunds in VND back to the original payment method within the same tenant. Refunding in another currency or transferring to a different recipient/method is denied in this scope; if business needs it, a separate policy is required.

The fixture has:

- Order `ORD-900` belongs to tenant `T1`, verified captured payment is 5,000,000 VND.
- Confirmed refunds total 500,000 VND; initially there are no other refund reservations.
- Maker `A` creates refund `RF-63` for 1,500,000 VND.
- `B` holds `FINANCE_REVIEWER`, `C` holds `FINANCE_MANAGER` in `T1`; `A`, `B`, `C` are three distinct identity keys.
- Approvers must be shown order/payment reference, amount, currency, refund method, reason, and revision under review.

Roles and amounts are for the fixture only. Do not infer from role names that `B` or `C` has permission across all tenants or all refund functions.

### 4.2. Invariants of the sample policy

```text
AP-01: Maker must not self-approve an intent they created/submitted.
AP-02: Every decision and execution must belong to the exact tenant/object scope.
AP-03: Quorum must fill all slots with permitted independent identity keys.
AP-04: Approval is valid only for the recorded protected revision and policy.
AP-05: Refunded amount + reserved amount must not exceed refundable captured amount.
AP-06: One refund operation has at most one permitted refund effect.
AP-07: Do not dispatch from a state not validly approved or already expired.
AP-08: Do not change the meaning of retries to create new operations/decisions beyond the original intent.
```

### 4.3. Amount definitions and anti-splitting aggregation

In the fixture, `amount` is a positive integer in VND validated by the server; negative numbers, decimals, or other currencies must not be accepted or silently cast. Payment/refund/reservation data comes from reconciled durable state, never totals sent by the client.

Two formulas serve two distinct purposes:

```text
availableRefund = capturedRefundableAmount
                - confirmedRefundAmount
                - activeReservationAmountOfOtherRequests

approvalBasis = confirmedRefundAmount
              + activeReservationAmountOfOtherRequests
              + requestedRefundAmount
```

`availableRefund` checks whether enough refundable balance remains; `approvalBasis` selects the approval tier based on cumulative order total in the sample policy. Other reservations include submitted, approved, dispatched, or unknown requests not yet validly finalized/released. Unsubmitted drafts do not hold reservations in this model.

At submission, the server checks balance and creates the reservation alongside recording basis/quorum requirements. Summing and reserving must be concurrency-protected. Including the current request's own reservation a second time would double-count; documentation and tests must explicitly exclude it during re-evaluation.

For `RF-63`:

```text
availableRefund = 5,000,000 - 500,000 - 0 = 4,500,000 VND
approvalBasis   = 500,000 + 0 + 1,500,000 = 2,000,000 VND
```

The sample policy therefore requires the high tier in Section 5. Defining "large transaction" by cumulative order total is a business choice of the fixture; real documentation must state if another basis is used, such as per request, per customer, or per time window.

## 5. Writing the approval matrix and object-level permissions

### 5.1. Common conditions evaluated before every matrix row

A decision is accepted only if the actor is active, authorized in the refund's tenant, scoped on the object, distinct from the maker, and has not already filled another slot of the same protected revision. Callers must not send role, approver ID, or policy version to force server acceptance.

If common conditions fail, the outcome is denial; do not look for another matrix row to bypass the conditions. System accounts calling the provider do not count toward approver quorum in the fixture.

### 5.2. Hypothetical matrix

| Server-determined condition | Minimum quorum | What is prohibited |
|---|---|---|
| `0 < approvalBasis <= 1,000,000 VND` and sufficient balance | One valid `FINANCE_REVIEWER` | Maker self-approving or using a service account instead of an approver |
| `approvalBasis > 1,000,000 VND` and sufficient balance | One `FINANCE_REVIEWER` and one `FINANCE_MANAGER`, being two distinct identity keys | One person holding both roles filling both slots |
| Invalid amount, exceeds `availableRefund`, wrong currency, or non-original method | No approval path in this policy | Manager using approve permission to override amount invariants |
| Missing permission/policy/object verification info | Block approve/dispatch and record error/handling path | Lowering quorum or allowing by default when permission service fails |

Exactly 1,000,000 VND belongs to the low tier; 1,000,001 VND belongs to the high tier. For the high tier, the fixture allows reviewer and manager to decide in any order, yet becomes `APPROVED` only once both valid slots are filled.

Someone holding both roles may count for **one explicitly recorded slot**, never both. Quorum sufficiency requires an assignment of independent approvers to required slots; counting approval rows or token roles is insufficient.

### 5.3. Anti-splitting and basis changes

Two 800,000 VND requests on an order with no prior refunds can fall into different tiers: the first reserves 800,000; the second has a basis of 1,600,000. The second request must not be treated as low tier merely because its individual amount is below the threshold.

The sample policy stipulates that each request's required tier **does not automatically drop** after submission. At the execution gate, the server recomputes the current basis and requires a tier at least as high as the higher of the recorded tier and the current tier. If the tier increases, an undispatched request transitions to `NEEDS_REAPPROVAL` and cannot execute until new requirements are met.

Thus, a request that already has one approval may need additional quorum when another reservation raises the total. Existing approvals may be retained as history, yet whether they count toward the new requirement revision must be specified; in this fixture, incrementing requirement revision invalidates the old approval set and requires full re-approval.

### 5.4. Separating approval permission from execution permission

| Action | Actor in fixture | Additional guards |
|---|---|---|
| Create/edit draft | Maker permitted to create refund on order | No external effect or approval created yet |
| Submit | Maker permitted in tenant/object scope | Valid amount, sufficient balance, create reservation and snapshot |
| Approve/reject | Eligible reviewer/manager per slot | Right revision, independent, unexpired |
| Dispatch | Worker authorized to execute the exact operation | Execution gate checks quorum, snapshot, policy, and invariants |
| Cancel before dispatch | Maker or actor permitted to cancel | Before execution acceptance boundary; release reservation atomically |
| Retry/reconcile operation | Scoped worker/ops | Preserve identity and content; create no fake approvals |
| Edit policy/delegation/exception | Corresponding admin principal | Separate policy change workflow with versioning and audit |

A manager role does not implicitly include permission to change recipients, edit approved amounts, or skip the execution gate. Documentation must state independent permissions explicitly rather than relying on seniority assumptions.

## 6. Documenting the state machine and approved data

### 6.1. States and transition conditions

| From state | Action/event | To state | Guards and effects to document |
|---|---|---|---|
| `DRAFT` | Submit | `PENDING_APPROVAL` | Check permission/balance, create reservation, lock snapshot and requirement revision |
| `PENDING_APPROVAL` | Approve one slot | `PENDING_APPROVAL` or `APPROVED` | Scoped/revision-matched decision; `APPROVED` only when valid quorum is complete |
| `PENDING_APPROVAL` or `APPROVED` | Valid reject before dispatch | `REJECTED` | In fixture, one reject ends the revision; release reservation when certain no external effect occurred |
| `PENDING_APPROVAL` or `APPROVED` | Valid cancel before dispatch | `CANCELLED` | Contention with dispatch needs a tie-breaker; no fake cancel after operation accepted |
| `PENDING_APPROVAL` or `APPROVED` | Expired before dispatch | `EXPIRED` | Do not dispatch; handle reservation in an appropriate transaction |
| `PENDING_APPROVAL` or `APPROVED` | Protected data/requirement changes | `NEEDS_REAPPROVAL` | Increment corresponding revision, old approvals do not count for new set |
| `NEEDS_REAPPROVAL` | Valid resubmit | `PENDING_APPROVAL` | Re-check policy/basis/balance, new snapshot and deadline with audit |
| `APPROVED` | Dispatch accepted | `DISPATCHED` | Execution gate passes; create/claim operation and outbox per defined boundary |
| `DISPATCHED` | Verified refund success evidence | `SUCCEEDED` | Verify exact operation/amount/currency, update ledger and reservation |
| `DISPATCHED` | Uncertain outcome | `EFFECT_UNKNOWN` | Keep reconciliation path, create no new refund or arbitrarily release obligation |
| `DISPATCHED` or `EFFECT_UNKNOWN` | Confirmed failure with no effect | `FAILED_NO_EFFECT` | Grounded per provider contract; finalize operation and handle reservation |
| `EFFECT_UNKNOWN` | Verified success evidence | `SUCCEEDED` | Record same effect, do not rerun approval as a new refund |

Unlisted state transitions require an additional rule or must be rejected. The fixture disallows editing protected data in `DISPATCHED`/`EFFECT_UNKNOWN`; if changes are needed, resolve the current operation and use a defined new workflow.

### 6.2. Protected fields and revisions

The approval snapshot in the fixture includes tenant, order/payment reference, requested amount, currency, original refund method, mandatory business reason, policy version, and accepted requirement/basis. Documentation must distinguish snapshot version from technical row version.

Reducing an amount from 1,500,000 to 900,000 must not by default preserve the old approval just because it "reduces risk." It is still a different intent; the sample policy requires a new revision. Adding an internal note that does not affect decisions might not increment protected revision if so defined and separately audited.

Digests can help bind snapshots yet need schema/canonicalization versioning and verifiable source content. Hashing client-submitted data and calling it "server-approved" does not solve source or permission verification.

Principles of binding execution rights to critical data and performing a final check before execution are covered in the [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html). In the multi-approver model here, each decision must bind the same intent and the execution gate must re-verify that decision set.

### 6.3. Expiration, withdrawal, and permission changes

The fixture specifies that an approval set is valid for 30 minutes from the current submission, provided `now < approval_valid_until` at the time dispatch is accepted. At the exact expiration time, dispatch is not allowed. Retries do not auto-extend; valid resubmission creates a new revision/deadline with history.

Before dispatch, an actor may withdraw a decision per defined permissions; a withdrawal that breaks quorum must move the request out of `APPROVED`. Approver permissions in the fixture are checked at decision time and re-checked at the execution gate; an approver whose permission was revoked before the gate no longer counts.

Once dispatch is atomically accepted, approval expiration or role changes do not automatically cancel the in-flight external effect. The system continues reconciling the same operation per recovery rules. If stopping an already dispatched operation in an emergency is needed, a separate stop/void/compensation mechanism and its limits must be documented.

## 7. Documenting transaction, concurrency, and retry contracts

### 7.1. Documentation must point out decision acceptance boundaries

Saying "check then approve" does not specify what happens if data changes between the two steps. The contract must describe which consistency boundary covers checking revision/permission/slot, writing the decision, and updating state.

Related local updates must succeed or fail together per the transaction model. For instance, never commit a decision for revision 5 while updating request revision 6 to `APPROVED`. Mechanisms may include conditional updates, locks, constraints, or equivalents; policy states mandatory outcomes, while design docs specify implementation and test evidence.

Concurrency schedules to document:

- Two approvers simultaneously submitting decisions for different slots.
- Same approver submitting twice or two accounts sharing an identity key submitting in parallel.
- Maker editing protected data while approver views a stale snapshot.
- A new request raising basis while another request is about to dispatch.
- Reject, cancel, withdrawal, or expiry racing with dispatch.
- Approver permission revoked while the worker evaluates conditions.

For the rule checking active permissions at the gate, architecture documentation must explain permission sources, version/freshness, and coordination with revocation. Reading from a prior cache or permission service does not automatically guarantee immediate semantics. If the system only supports bounded revocation lag, document and evaluate the gap rather than silently claiming a stronger rule is met.

### 7.2. The dispatch point must have clear outcomes

In the fixture, a local transaction accepting dispatch will:

```text
check request is still APPROVED, matching protected/requirement revision
check quorum, scope, active permissions, and approval deadline
check tier/basis, balance, and reservation under concurrency control

write/claim refund operation with stable identifier
transition request to DISPATCHED
write outbox refund request bound to operation and snapshot
write required decision/execution audit
COMMIT
```

If the gate detects a tier increase, the transaction does not dispatch; it records state/re-approval requirements per the designed branch. Never simultaneously invalidate approval and send a refund from the stale snapshot.

The outbox worker calls the provider outside this transaction. Committing `DISPATCHED` only confirms the system accepted execution, not that the provider completed the refund. The approval policy must note this distinction so APIs and operators do not misinterpret it.

### 7.3. Distinguishing decision idempotency from effect idempotency

| Action | Identifier/scope to document | Valid replay must not create additional |
|---|---|---|
| Submit request | Tenant, maker, action, key, and fingerprint | New request/reservation for the same intent |
| Approve/reject | Tenant, approver identity, request, revision, decision type, and key | New decision counted toward quorum |
| Dispatch | Business operation and corresponding execution claim | New refund operation or logical outbox for the same execution |
| Call provider | Provider account, operation/action, and stable external key | Second refund effect |
| Callback/reconcile | Provider event/effect ID with scope | Duplicate payment/refund record or logical state transition |

Same key with changed request, revision, amount, or decision type must be handled as a conflict per contract, without altering the old intent. Replaying cached responses still requires checking result-view permissions per policy; a key is not proof of ownership.

Different keys also must not allow one person to fill two slots or one operation to refund twice. State machine, uniqueness, and object constraints are an independent layer from key-based deduplication.

### 7.4. Timeouts, unknowns, and decision-source failures

If a decision committed yet the API lost the response, the caller must have a way to look up or replay the same intent. Do not ask the user to click approve again and count it as a different independent person.

If the provider already refunded and lost the response, keep `EFFECT_UNKNOWN` and reconcile the same operation. Do not return the reservation to available merely because of an HTTP timeout; doing so could allow another request to refund beyond the obligation.

When policy/permissions cannot be verified, block new decisions/dispatches within that scope and document the recovery path. Do not mix this with recovering already validly dispatched operations: old obligations still need reconciliation rather than being abandoned just because the policy service temporarily errored.

## 8. Recording evidence of the exact decision

### 8.1. Decision records must carry sufficient context

The example below is synthetic data for B's decision on `RF-63`. It is one approval for the reviewer slot, insufficient by itself for the high tier to become `APPROVED`.

```json
{
  "decision_id": "DEC-201",
  "request_id": "RF-63",
  "tenant_id": "T1",
  "action": "refund.approve",
  "decision": "APPROVE",
  "decision_time": "2026-11-23T03:05:00Z",
  "policy_id": "REFUND-APPROVAL",
  "policy_version": 3,
  "protected_revision": 5,
  "requirement_revision": 2,
  "maker_identity_key": "PERSON-A",
  "approver": {
    "principal_id": "USER-B",
    "identity_key": "PERSON-B",
    "slot": "FINANCE_REVIEWER",
    "authorization_decision_ref": "AUTHZ-81"
  },
  "approved_snapshot": {
    "order_id": "ORD-900",
    "payment_reference": "PAY-900",
    "refund_amount": 1500000,
    "currency": "VND",
    "amount_unit": "VND_integer",
    "destination": "ORIGINAL_PAYMENT_METHOD",
    "reason_code": "ITEM_RETURNED",
    "approval_basis": 2000000,
    "required_slots": ["FINANCE_REVIEWER", "FINANCE_MANAGER"]
  },
  "approval_valid_until": "2026-11-23T03:30:00Z",
  "outcome": "RECORDED_QUORUM_INCOMPLETE",
  "correlation_id": "REQ-APPROVE-81"
}
```

In this fixture, the current submission happened at 03:00Z so the 03:30Z deadline is not extended to 03:35Z merely because B approved at 03:05Z. C's decision must bind the same protected/requirement revision and still be valid when the execution gate accepts dispatch.

Schemas, policy versions, and identity keys in the example need corresponding definitions and protection. Never store passwords, OTPs, bearer tokens, or full account/card data in decision records just to "prove approval."

### 8.2. Audit must distinguish attempt, commit, and effect

Documentation should specify at least these events:

- Approve/reject/withdraw requested and accept/deny outcome.
- Protected/requirement revision changed, old approvals invalidated, and reason.
- Applied policy/version, actor/scope, and authorization decision source.
- Quorum satisfied, quorum lost, or expired.
- Dispatch accepted, operation created/claimed, and external call outcome.
- Retries, conflicts, duplicate callbacks, compensation, and operational interventions.

An "approver clicked Approve" log is only an interaction trace; it does not prove a decision committed or a refund took effect. Reconstructible audits must link to durable data and indicate verifiable outcomes.

Retention schedules, access permissions, and minimum data for decisions/audits must follow applicable policy. Avoid keeping only current role names while losing the policy/decision context needed to understand a historical decision.

## 9. Documenting exceptions, delegation, and escalation

### 9.1. Explicitly choose whether supported or unsupported

The sample policy does not support delegation or break-glass for refunds; missing an approver requires waiting for an authorized person or going through an approved policy change workflow. This is a fixture choice, not a universal rule for every system.

If a real system supports delegation, documentation must specify:

- Who may grant/revoke delegation and what baseline qualifications the delegate must hold.
- Tenant/object/action, limits, start/end times, and whether sub-delegation is allowed.
- Under whose identity the decision is recorded, who directly acted, and who was represented.
- Whether makers are excluded from delegation paths too; whether one person representing multiple roles counts for multiple slots.
- How revocation/expiry affects undispatched decisions and already dispatched operations.

Delegation must not create extra independent people out of thin air. If the same person approves directly and then acts as a manager's delegate, the policy's identity/quorum definition still applies.

### 9.2. Do not turn SLA into auto-approve

SLA defines when to alert, reroute queues, or page responsible staff. Approval rules define who may decide. Exceeding an SLA does not grant permission for a requester, bot, or operator to mark `APPROVED`.

If auto-approval exists for low-risk cases, it must be its own policy branch with explicit scope, guards, thresholds, service actor, audit, and tests. Never describe it as "system handles automatically when no one responds."

### 9.3. Break-glass must keep remaining mandatory invariants

When permitted in real policy, exceptions must state the reason/case, requester, authorizer, scope, duration, substituted conditions, and invariants that remain unwaivable. For example, waiving waiting for a manager does not implicitly allow refunding past refundable amounts or re-executing the same operation.

Document how exceptions end, monitoring, and post-review; post-review is not proof that the earlier transaction was approved under normal policy. Avoid client parameters such as `skipApproval=true` or admin/batch paths skipping defined guards.

## 10. Starter template for documentation

The following template is a structure to fill and review, not a runnable policy. Items in `<...>` must be resolved per real business needs.

```text
Policy ID / version / governance status:
    <identifier, version, draft or effective>
Owner / policy approver / effective date:
    <responsibilities and rollout milestone>
Scope / out of scope:
    <tenant, object, action, currency, channel, batch/admin/worker>

Invariants:
    <rule ID, mandatory content and rationale>
Data sources and calculations:
    <amount unit, authoritative source, aggregation, boundary>
Matrix:
    <common conditions, tier, slot, distinct identity, denial conditions>
Snapshot and revision:
    <protected fields, schema, invalidation, safe metadata changes>
State machine:
    <from, action, actor, guard, to, side effect, terminal/unknown>
Expiration and revocation:
    <clock, boundary, reset, revoked permission, new policy>
Execution and retry:
    <transaction boundary, execution gate, operation, idempotency>
Exceptions:
    <delegation, break-glass, SLA, escalation or unsupported>
Evidence:
    <decision/event schema, proof source, read access, retention>
Traceability:
    <rule -> enforcement point -> test -> deployed version evidence>
Rollout/migration:
    <old requests, old approvals, mixed versions, rollback>
Open questions and limitations:
    <owner, target resolution time, impact if unresolved>
```

Do not cram every implementation detail into the main policy. Design docs and runbooks can be linked, yet every normative rule must trace to guards, tests, and accountable owners. A link to source code does not replace explaining a rule's business meaning.

## 11. Linking each rule to tests and abuse scenarios

### 11.1. Traceability matrix

API/component names and test IDs below are illustrative references, not executed test results for a real application.

| Rule | Required enforcement points | Representative tests | Expected evidence |
|---|---|---|---|
| AP-01 no self-approval | Approve service and all equivalent entry points | A approves A's request; A uses another account with same identity | Denied, quorum not incremented; clear audit reason |
| AP-02 right scope | Lookup, authorization, and decision/dispatch gates | Swap T1 tenant/object/approval ID when caller belongs to T2 | No snapshot read leak, no decision or refund written |
| AP-03 independent quorum | Slot assignment and per-revision uniqueness | B holds both roles, clicks twice or uses different keys | At most one slot for identity B |
| AP-04 right revision | Decision commit and execution gate | Approve revision 5, change amount to revision 6 then dispatch | Old decision ineffective for new revision |
| AP-05 conserve money | Submit reservation, basis, and gate | Two concurrent refunds exceeding balance or splitting threshold | No over-refund; no wrong-total low tier |
| AP-06 no duplicate refund | Operation ledger/provider adapter | Provider refund succeeds then response lost | Same operation/effect, no second refund |
| AP-07 valid state/deadline | State machine and dispatch transaction | Dispatch from draft, missing manager, expired, or rejected | No execution-authorized outbox/operation created |
| AP-08 intent-preserving replay | Idempotency and fingerprint check | Same key changing revision/action; replay by another person | Conflict or deny per contract; no added decision/effect |

### 11.2. Boundary cases that must be explicitly documented

- Basis of 999,999, 1,000,000, and 1,000,001 VND, with sufficient-balance fixtures and no other blocking conditions.
- Amount of 0, negative, exceeding balance, different currency, and unsupported numeric inputs.
- At exact expiration time, right before expiration, and when worker lags after dispatch.
- Two decisions for two slots arriving concurrently; two decisions from the same identity arriving concurrently.
- Maker editing a protected field while an approver has an old screen open.
- Approver role revoked before the gate and after dispatch was accepted.
- Another reservation raising the tier; a cancelled reservation not automatically lowering locked requirements.
- Reject/cancel/withdraw racing with dispatch.
- Retries after restart, duplicate callbacks, and `EFFECT_UNKNOWN` provider outcomes.
- Bulk imports, admin tools, legacy APIs, and background workers enforcing the same business guards.

A test must assert durable data and effects, not just HTTP status. "403" while a decision committed or an outbox was emitted is still a violation; "timeout" does not prove the provider did not refund.

### 11.3. Example acceptance scenario

```text
Given:
    RF-63 belongs to T1, maker A, protectedRevision=5, requirementRevision=2
    amount=1,500,000 VND, basis=2,000,000 VND
    valid decision from B exists for reviewer, no manager yet

When:
    worker requests dispatch

Then:
    RF-63 is not transitioned to DISPATCHED
    no refund effect or provider-authorized outbox is created
    B's decision remains evidence of one slot, does not itself complete quorum

When:
    C independent from A and B approves same revision, unexpired
    execution gate re-checks and accepts dispatch

Then:
    one operation and one logical outbox intent exist per design
    retrying same intent finds that operation
    provider effect is tracked separately to final outcome
```

This scenario needs to be supplemented with revision and concurrency tests. A happy path with B then C does not prove two slots are always independent or that the gate cannot be bypassed.

## 12. Policy versioning and keeping docs aligned with the system

### 12.1. Documenting behavior of pending requests on policy change

Changing thresholds, roles, protected fields, or aggregation can strip old approvals of their meaning. Release documentation must explicitly choose handling for each cohort: unsubmitted requests, pending requests, approved-but-undispatched requests, and dispatched/unknown operations.

One option may be keeping the old version for pending requests within an accepted scope; another is moving them to `NEEDS_REAPPROVAL` under the new version. No single default fits every system. Decisions must have rationale, audit, migration rules, and tests.

Already dispatched operations should continue being reconciled under the accepted intent. Do not create a new operation merely because the current policy version changed; if stopping or compensating is needed, use a separately defined workflow.

### 12.2. Do not let mixed versions create bypass paths

API nodes, workers, policy engines, and admin tools may run different versions during rollout. Document the version/generation passed along with requests/operations, behavior when a node does not understand a new schema, and conditions that must block execution.

Updating docs before or after deployment both require clear effective statuses. Rollout reports should distinguish approved policy, deployed implementation per scope, and tests verifying that behavior. Never use file modification dates as proof the system enforces the new policy.

Code rollbacks also do not undo committed decisions/refunds. Verify whether old code can read new revisions/schemas/policies and does not revert to weaker rules for requests whose requirements were already raised.

### 12.3. Reviewing docs with answerable questions

Before putting a policy into use, reviewers should be able to determine:

1. Which objects can a specific caller read, submit, approve, reject, cancel, or dispatch?
2. How is quorum counted by person and slot; are there self-approval or delegation paths bypassing independence?
3. Where do amount/basis come from, how are boundaries evaluated, and how is splitting prevented?
4. Which changes invalidate approvals, and which gate prevents running stale snapshots?
5. At which boundary are races between reject/expiry/revocation/cancel and dispatch resolved?
6. Do retries recreate responses/decisions/operations or look up old intents; how are unknowns reconciled?
7. Which conditions do exceptions substitute, which invariants remain mandatory, and who holds authority?
8. Can rule IDs, enforcement points, tests, and deployed version evidence be found without guessing?

Unanswerable questions must become tracked items with owners and concrete impacts. Do not replace them with words like "secure," "authorized," or "valid" without defining the corresponding conditions.

## 13. Applied exercises

1. Rewrite "large orders need manager approval" into a rule with scope, amount formula, threshold, slots, distinct identity, deadline, and outcome when data is missing.
2. For `RF-63` in the fixture, explain why B's decision is insufficient. If C is actually maker A under another account, how must the system handle it?
3. Design a protected field list for a price-modification flow. Distinguish changes requiring re-approval from notes that do not affect the snapshot.
4. Write two execution schedules for racing cancel and dispatch; indicate the transaction/guard deciding the winner and remaining external obligations.
5. Describe upgrading policy from version 3 to version 4 while `APPROVED` requests and `EFFECT_UNKNOWN` operations exist. List cohorts, migration, and required tests.
6. Choose one rule and build the chain rule → entry points → guards → negative/concurrency tests → evidence. State which data must be retained to explain the decision later.

An effective document must make it possible to answer **who may decide, on which intent, under which conditions, until when it remains valid, and what evidence proves the system executed that exact decision**.
