# Audit SOD violation — Auditing separation of duties violations

In the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module, authorization answers: may a **subject** perform an **action** on a **resource** within the current **context**? The **Separation of Duties (SoD)** mechanism adds a crucial question: **were related actions within the same workflow executed by independent subjects according to policy?**

The **Audit SOD violation** lesson belongs to the **Separation of duties** chapter and focuses on designing evidence, **detecting, classifying, investigating, and testing SoD violations**. This is not only about blocking someone from "self-approving their own request"; the system must also prove blocking took effect, detect unblocked paths, and explain the decision at the moment it occurred.

> **Core principle:** **An attempted SoD-violating action that was denied** differs from **an executed SoD violation**. Audits must record both the *decision* and the *actual outcome*; never mark "violation occurred" merely because a caller sent an unauthorized request, and never declare "safe" merely because an API returned HTTP `403`.

## 1. What is SoD, and what does SoD auditing answer?

SoD reduces the risk of a single principal controlling an entire sensitive sequence of steps, for example:

- The person **creating a refund request** does not self-**approve** that request.
- The person **proposing a policy change** does not self-**approve and apply** that change.
- The person **creating a payment order** differs from the person **confirming execution**.
- A **privileged administrator** cannot arbitrarily **delete their own audit evidence**.
- The person **requesting admin privileges** does not self-**approve** those privileges.

An SoD policy must answer:

| Question | Information required |
| --- | --- |
| Who performed each step? | Authenticated principal, and if applicable, the real person behind delegation/impersonation |
| Which step? | Canonicalized action, specific business event |
| On which object? | Resource ID, **real tenant**, workflow run/cycle ID |
| When? | Decision timestamp and commit timestamp, active policy version |
| Permissions at that time? | Membership, role assignments, ACLs, trusted policy/context |
| Did the system allow it? | `Permit`/`Deny`/`NotApplicable`/`Indeterminate` decision |
| What actually happened? | `BLOCKED`, `COMMITTED`, `ROLLED_BACK`, `PENDING`, job executed |
| Which rule was violated? | Rule ID, version, action pair, and conflicting actors |

Storing only `actorId` and HTTP status in access logs is **insufficient** to answer all of the questions above.

## 2. Static SoD, dynamic SoD, and how auditing differs

### Static Separation of Duties (SSD)

SSD prevents one person from **simultaneously holding** two conflicting roles within a defined scope. For example, the same principal must not hold both `vendor_creator` and `vendor_payment_approver` in the same tenant.

```text
SSD-RULE-01:
  FOR EACH principal AND tenant:
    NOT (role:vendor_creator AND role:vendor_payment_approver)
```

SSD audits typically compare **effective role assignments over time**: when granted, when expired/revoked, which tenant/project scope they held, and whether validity intervals **overlapped**. One cannot inspect only the current role table and claim no conflict ever existed.

### Dynamic Separation of Duties (DSD)

DSD allows one person to hold multiple capabilities or roles, while preventing them from **exercising conflicting actions on the same workflow/object**.

```text
DSD-RULE-01:
  requester(refund) != approver(refund)
```

Under DSD, an actor may hold both requester and approver roles in a tenant, yet **must not approve the specific request they created**. Therefore auditing must track each **workflow instance** rather than evaluating roles alone.

### Combining SSD and DSD

| Policy | When checked | Audit evidence |
| --- | --- | --- |
| **SSD** | At role grant/edit/revoke and periodic checks | Role, principal, scope, valid-from–to, grant action |
| **DSD** | Before each workflow step and in post-hoc reconciliation | Requester, approver, executor, workflow run, action/outcome |
| **Additional RBAC/ABAC** | On every request | Tenant-right role, object, context, MFA, amount, state |
| **Dual approval** | When independent headcount is required | Distinct approver list, vote count, and ordering |

SSD does not replace DSD: even without two conflicting roles, self-approval can happen if one role is designed too broadly. DSD does not replace SSD when the organization requires two responsibilities **never** to sit with the same person.

## 3. Distinguishing three types of evidence: attempt, decision, execution

A good audit does not collapse everything into one `sodViolation=true` flag.

| Event type | What it proves | Example |
| --- | --- | --- |
| **Attempt** | Actor requested to perform an action | Alice sends `refund:approve` on a refund Alice created |
| **Authorization decision** | PEP/PDP decided against inspected facts | `Deny: SOD_SELF_APPROVAL` |
| **Business outcome** | Whether business state or side effects occurred | `BLOCKED`, no approval/transfer/job |
| **Detective finding** | Audit engine concludes an indicator or violation from evidence | `CONFIRMED_SOD_VIOLATION` if same person's request and approve both committed |

### Three conclusion states to distinguish

1. **PREVENTED_ATTEMPT:** an SoD-violating action was blocked **before side effects**. This is a signal worth monitoring, **not** proof that controls were bypassed.
2. **CONFIRMED_VIOLATION:** a business operation committed against the rule and sufficiently trusted evidence confirms it.
3. **INCONCLUSIVE / EVIDENCE_GAP:** missing logs, missing original actor, unable to correlate workflow run, or conflicting data. **Never silently convert this into "no violation."**

A `403` request where the DB still recorded an approval must be investigated as an **unauthorized side effect**, not merely a blocked attempt. Conversely, an alert triggered by many `Deny`s does not mean invalid transactions completed.

## 4. Running example: three-step refund request

Suppose a commerce platform serves two tenants `org_a` and `org_b`. A refund request follows this workflow:

```mermaid
flowchart LR
    A["REQUESTED: Create request"] --> B["APPROVED: Approve"]
    B --> C["EXECUTED: Execute refund"]
    A -->|"Valid reject/cancel"| X["CANCELLED"]
    B -->|"Reject before execute"| X
```

**Illustrative** tenant policy, not a legal threshold:

- Every request: **requester** must **differ from** **approver**.
- Requests valued **50,000,000 VND or above**: **requester, approver, and executor must be three different people**.
- Requests below threshold: executor may match approver if the product intentionally allows it; executor **must still differ from requester** under this policy.
- Approver needs `refund:approve` permission in **the refund's real tenant**, sufficient limit, and no explicit deny; executor needs `refund:execute`.
- Approve/execute are valid only in the proper current state; actions must never exceed tenant, object, limits, or ABAC conditions.

### Actor matrix

| Requester | Approver | Executor | Amount | SoD outcome |
| --- | --- | --- | ---: | --- |
| Alice | Bob | Minh | 80,000,000 VND | Valid if permissions and other conditions hold |
| Alice | Alice | Minh | 80,000,000 VND | Self-approval violation |
| Alice | Bob | Alice | 80,000,000 VND | Violation: requester = executor |
| Alice | Bob | Bob | 80,000,000 VND | Three-person rule violation |
| Alice | Bob | Bob | 2,000,000 VND | May be valid under two-person rule |
| Alice | Alice | Alice | 2,000,000 VND | Self-approval violation |

**SoD does not grant permissions:** the table only evaluates actor independence. The transaction still needs the right role, tenant, resource, state, and context. Three different people where one lacks `refund:approve` must still be rejected.

## 5. Real actor identity: not just `userId` on the request

A common auditing bug is comparing `request.body.requestedBy` against `request.body.approvedBy`. Those fields can be filled in by the caller, so they are **untrustworthy**.

**Actor provenance must be server-verified** from the session or workload identity, such as:

- Principal ID from authentication that verified issuer, audience, expiry, and session.
- Effective human/actor ID if the action involves valid **on-behalf-of**, delegation, or impersonation.
- Workload identity and represented actor **together** when a service acts on a user's behalf.
- Tenant membership and role assignments **at action time**, from a trusted server source.
- Sub-account/alias relationships mapping to the same individual **if SoD policy requires human-level independence**, not merely distinct accounts.

For example, Alice has two accounts `alice_work` and `alice_admin`. If the rule requires **two independent people**, comparing two distinct account IDs can produce false negatives. An organization-verified person identifier or equivalent conflict governance is required; **never use matching display emails as sole proof**.

### Impersonation controls

A support operator using "impersonate Alice" must log **both the real operator** and **the represented principal**. For two-person independence rules, policy must specify whether to compare **effective human actor**, both, or prohibit impersonation at sensitive approval steps.

A service account named `svc_refund_worker` executing refunds after approval is not automatically an "independent third person." If it merely acts as the approver's execution tool, evaluate **the real decision-maker** and action type: automatic execution may be a distinct workflow from the example's three-person rule.

## 6. Tenant and workflow run must bind every event

Events containing only `resourceId=refund_17` can be ambiguous if IDs repeat across tenants or transactions reopen.

Include:

```text
tenant_id             = org_a             (real tenant verified by DB)
resource_type         = refund
resource_id           = refund_17
workflow_run_id       = run_2026_008      (immutable for this cycle)
action                = refund:approve
actor_id              = user_bob
effective_human_id    = human_bob
policy_id             = SOD-REFUND-01
policy_version        = 3
```

**Workflow run** or **cycle ID** distinguishes:

- Requests created, rejected, and recreated.
- Approvals revoked and needing re-approval.
- The same resource processed multiple times across workflows.
- Actions retried or replayed using the same idempotency key.

Never join a `request` from an earlier cycle with an `approve` from a later cycle and draw a false conclusion. If policy spans the entire resource history instead of a single run, define that explicitly and use a different correlation key.

## 7. Building a reliable audit event contract

Each step needs a structured event with provenance, not just a line of text:

```json
{
  "eventId": "evt_5142",
  "requestId": "req_908",
  "workflowRunId": "run_2026_008",
  "tenantId": "org_a",
  "resourceType": "refund",
  "resourceId": "refund_17",
  "action": "refund:approve",
  "actor": {
    "authenticatedPrincipalId": "user_bob",
    "effectiveHumanId": "human_bob",
    "principalType": "user",
    "onBehalfOfId": null
  },
  "policy": {
    "id": "SOD-REFUND-01",
    "version": "3",
    "decisionEffect": "Permit",
    "decisionReason": "DIFFERENT_FROM_REQUESTER"
  },
  "resourceContext": {
    "amountVnd": 80000000,
    "currency": "VND",
    "stateBefore": "REQUESTED",
    "stateAfter": "APPROVED",
    "authzVersion": 12
  },
  "enforcementOutcome": "COMMITTED",
  "occurredAt": "2026-11-28T08:07:00Z",
  "recordedAt": "2026-11-28T08:07:01Z",
  "schemaVersion": 1
}
```

This is **illustrative data**. `amountVnd` represents an integer amount in VND, matching the `50000000` threshold in the hypothetical policy. Multi-currency systems must apply **consistent currency, units, and conversion/threshold rules** before evaluating; never compare a number in another currency directly against a VND threshold. If currency/amount is an SoD condition, record an authoritative snapshot at decision time rather than reading today's amount and assuming it matches the past.

### Essential fields

| Group | Suggested fields | Reason |
| --- | --- | --- |
| Correlation | `eventId`, `requestId`, `workflowRunId` | Correlate exact workflow and avoid double counting |
| Subject | `authenticatedPrincipalId`, `effectiveHumanId` | Separate account/workload from human |
| Scope | `tenantId`, `resourceType`, `resourceId` | Never mix tenants, objects, or workflows |
| Permission | `action`, `policyId`/`policyVersion` | Know which rule applied at that time |
| Decision | `decisionEffect`, `decisionReason` | Distinguish Permit/Deny/Indeterminate |
| Outcome | `enforcementOutcome`, `stateBefore`/`stateAfter` | Determine whether side effect committed |
| Time/order | `occurredAt`, `recordedAt`, sequence/transaction ID | Never infer ordering solely from log ingestion time |
| Evidence | role/grant revision, approval ID, consistency token | Explain why actor was authorized and relationships at that time |

**Never log** access tokens, cookies, passwords, refund request narratives, account numbers, secrets, or unnecessary personal data. Audits can store **minimal identifiers** and references to access-controlled evidence records; only authorized reviewers may inspect details.

## 8. Blocking violations at PEP and post-hoc detection are two distinct layers

```mermaid
flowchart TD
    A["Client/workload requests approve or execute"] --> B["PEP authenticates actor"]
    B --> C["PIP loads refund, tenant, workflow, prior-step actors"]
    C --> D{"Snapshot/relations complete and trusted?"}
    D -->|"No"| I["Indeterminate, do not execute"]
    D -->|"Yes"| E["PDP checks RBAC/ABAC/object + SoD rule"]
    E -->|"Deny"| F["Blocked attempt + audit"]
    E -->|"Permit"| G["Transaction guard + commit"]
    G --> H["Write reliable outcome/outbox"]
    H --> J["Detector reconciles events with DB/workflow"]
    F --> J
    J --> K{"Evidence conclusion?"}
    K -->|"Blocked"| L["PREVENTED_ATTEMPT"]
    K -->|"Committed against rule"| M["CONFIRMED_VIOLATION"]
    K -->|"Missing/conflicting"| N["INCONCLUSIVE"]
```

**Preventive control:** server PEP prevents principal from self-approving, creating jobs, or updating DB on `Deny`. **Detective control:** independent audit tooling inspects events and real state, uncovering bypasses such as legacy routes, imports, job workers, hidden admin rights, or race bugs.

Never use "we have auditing" as an excuse to skip preventive authorization; post-hoc detection only catches issues after losses may have already happened.

## 9. Violation detection rules: actual state and independent actors

For illustrative `SOD-REFUND-01`:

| Rule | Checked step | Prohibited condition | Suggested risk level |
| --- | --- | --- | --- |
| `SOD-REFUND-01A` | Approve | effective requester = effective approver | High |
| `SOD-REFUND-01B` | Execute | effective executor = effective requester | High |
| `SOD-REFUND-01C` | Execute, amount ≥ 50M VND | effective executor = effective approver | High |
| `SOD-REFUND-01D` | Any | action in tenant outside actor's permissions | Tenant-boundary, potentially critical |
| `SOD-REFUND-01E` | Any | Missing mandatory event/actor/decision | Inconclusive; investigate evidence gap |

**Severity does not change the conclusion.** "High" is an illustrative internal label; organizations must score according to financial impact, assets, reversibility, frequency, and real compliance requirements.

### Temporal context

Roles/restrictions can change after an action. Detective audits need:

- **Policy version effective at action time**, not merely current policy.
- Role assignments/memberships/grants **at decision time** or a trusted snapshot/version.
- Amount, currency, tenant, and workflow state **at commit time**, never overwritten by later edits.
- Exact validity windows: `validFrom`, `validTo`, expiry, revocation, and event ordering.
- History of delegation, impersonation, and principal identity bindings.

If historical records cannot be retrieved, create an **EVIDENCE_GAP** finding rather than guessing permissions from current state.

## 10. TypeScript example: evaluating SoD conditions before each step

The model below **is not a full authorization engine**. It illustrates an **SoD policy check** invoked *after* the PEP has authenticated the principal and obtained trusted RBAC/object/tenant/ABAC evidence. A `Permit` result from this function is only an **SoD Permit**; the PEP must combine it with all remaining policies before executing.

### Server-normalized data types

```ts
type RefundAction = "refund:approve" | "refund:execute";
type HumanId = string;
type TrustedActor = {
  principalId: string;
  effectiveHumanId: HumanId;
  active: boolean;
  tenantMembershipActive: boolean;
  tenantId: string;
};

type RefundSnapshot = {
  id: string;
  tenantId: string;
  workflowRunId: string;
  amountVnd: bigint;
  status: "REQUESTED" | "APPROVED" | "EXECUTED" | "CANCELLED";
  requesterHumanId: HumanId;
  approverHumanId: HumanId | null;
  version: number;
};

type Fact<T> =
  | { kind: "known"; value: T }
  | { kind: "unavailable" };

type SodDecision =
  | { effect: "Permit"; ruleId: "SOD-REFUND-01" }
  | { effect: "Deny"; reason:
      "INVALID_SCOPE" | "WRONG_STATE" |
      "SELF_APPROVAL" | "REQUESTER_EXECUTOR" |
      "APPROVER_EXECUTOR_HIGH_VALUE" }
  | { effect: "Indeterminate"; reason: "SOD_FACTS_UNAVAILABLE" };

const THREE_PERSON_THRESHOLD_VND = 50000000n;
```

`TrustedActor` input must be verified by the identity/delegation system. `RefundSnapshot` must come from a repository in the **real tenant**, with prior-step actors recorded by the server. Never accept `requesterHumanId`/`approverHumanId` from body or query. The example assumes VND-only operations so `bigint` compares directly; multi-currency products must normalize/bind currency before applying thresholds.

### SoD evaluation function

```ts
function decideSodStep(
  action: RefundAction,
  actor: TrustedActor,
  refundFact: Fact<RefundSnapshot>
): SodDecision {
  if (refundFact.kind !== "known") {
    return {
      effect: "Indeterminate",
      reason: "SOD_FACTS_UNAVAILABLE"
    };
  }

  const refund = refundFact.value;
  if (!actor.active || !actor.tenantMembershipActive ||
      !actor.effectiveHumanId || !actor.principalId ||
      actor.tenantId !== refund.tenantId) {
    return { effect: "Deny", reason: "INVALID_SCOPE" };
  }

  // Production needs runtime schema validation and lineage checks
  // of effectiveHumanIds against verified workflowRunId.
  if (!refund.requesterHumanId || !refund.workflowRunId ||
      refund.amountVnd < 0n) {
    return {
      effect: "Indeterminate",
      reason: "SOD_FACTS_UNAVAILABLE"
    };
  }

  if (action === "refund:approve") {
    if (refund.status !== "REQUESTED" ||
        refund.approverHumanId !== null) {
      return { effect: "Deny", reason: "WRONG_STATE" };
    }
    if (actor.effectiveHumanId === refund.requesterHumanId) {
      return { effect: "Deny", reason: "SELF_APPROVAL" };
    }
    return { effect: "Permit", ruleId: "SOD-REFUND-01" };
  }

  if (action === "refund:execute") {
    if (refund.status !== "APPROVED" || !refund.approverHumanId) {
      return { effect: "Deny", reason: "WRONG_STATE" };
    }
    if (actor.effectiveHumanId === refund.requesterHumanId) {
      return { effect: "Deny", reason: "REQUESTER_EXECUTOR" };
    }
    if (refund.amountVnd >= THREE_PERSON_THRESHOLD_VND &&
        actor.effectiveHumanId === refund.approverHumanId) {
      return {
        effect: "Deny",
        reason: "APPROVER_EXECUTOR_HIGH_VALUE"
      };
    }
    return { effect: "Permit", ruleId: "SOD-REFUND-01" };
  }

  // No undeclared action exists in RefundAction type;
  // runtime PEP must still reject unknown actions instead of default Permit.
  return { effect: "Deny", reason: "WRONG_STATE" };
}
```

**Explanation:** someone other than the requester may pass **SoD** for approve, yet still needs the **`refund:approve` role in the right tenant**, sufficient limits, valid resource state, and valid context. The function intentionally denies `document owner`, tenant admin, or platform admin from bypassing SoD based solely on role name.

### Matching scenarios

| Workflow snapshot | Actor + action | Outcome |
| --- | --- | --- |
| REQUESTED by Alice | Alice approves | `Deny: SELF_APPROVAL` |
| REQUESTED by Alice | Bob approves | `Permit` for SoD; still requires RBAC/ABAC |
| APPROVED by Bob, requester Alice, 80M | Bob executes | `Deny` per three-person rule |
| APPROVED by Bob, requester Alice, 80M | Minh executes | `Permit` for SoD |
| APPROVED by Bob, requester Alice, 2M | Bob executes | `Permit` per two-person policy |
| APPROVED by Bob, requester Alice, 2M | Alice executes | `Deny` |
| Actor in org_b, refund in org_a | Any | `Deny: INVALID_SCOPE` |
| Cannot load refund/prior-step actor | Any | `Indeterminate`, do not execute |

## 11. PEP must protect side effects and log outcomes separately

An architecturally safe approval flow:

```ts
// Framework-agnostic integration pseudocode.
async function approveRefund(req: Request, reply: Reply) {
  const requestId = newTrustedRequestId();
  const principal = await authenticateRequest(req);
  if (!principal) {
    return reply.status(401).send({ error: "UNAUTHENTICATED", requestId });
  }

  const refundId = parseRefundId(req.params.refundId);
  if (!refundId) {
    return reply.status(404).send({ error: "NOT_FOUND", requestId });
  }

  // Authoritative read; never trust tenantId or actorId in body.
  let facts: TrustedRefundFacts;
  try {
    facts = await refundPip.loadForAction(principal, refundId);
  } catch {
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }

  // facts.actor: verified principal/delegation
  // facts.refund: snapshot of real refund + workflow run
  // facts.roleDecision: RBAC/ABAC/object/tenant decision
  if (facts.roleDecision.effect !== "Permit") {
    await recordUnexecutedAttempt({
      requestId, principalId: principal.id,
      action: "refund:approve",
      decisionEffect: facts.roleDecision.effect,
      reason: "ACTION_NOT_PERMITTED"
    });
    return safeAccessFailure(reply, facts.roleDecision.effect, requestId);
  }

  // Narrow facts from PIP before using snapshot in transaction.
  if (facts.refund.kind !== "known") {
    await recordUnexecutedAttempt({
      requestId, principalId: principal.id,
      action: "refund:approve",
      decisionEffect: "Indeterminate",
      reason: "SOD_FACTS_UNAVAILABLE"
    });
    return reply.status(503).send({
      error: "AUTHORIZATION_UNAVAILABLE", requestId
    });
  }
  const refund = facts.refund.value;
  const sod = decideSodStep(
    "refund:approve", facts.actor, facts.refund
  );
  if (sod.effect !== "Permit") {
    await recordUnexecutedAttempt({
      requestId, principalId: principal.id,
      action: "refund:approve",
      decisionEffect: sod.effect,
      reason: sod.reason
    });
    return safeAccessFailure(reply, sod.effect, requestId);
  }

  // Guard must re-verify workflow actor/role/state at commit time.
  const outcome = await refundCommands.approveWithAtomicGuards({
    tenantId: refund.tenantId,
    refundId,
    workflowRunId: refund.workflowRunId,
    expectedVersion: refund.version,
    approverHumanId: facts.actor.effectiveHumanId,
    principalId: principal.id,
    requestId,
    policyId: sod.ruleId
  });

  if (!outcome.committed) {
    return reply.status(409).send({ error: "STATE_CHANGED", requestId });
  }
  // Approval state + audit/outbox must commit consistently.
  return reply.status(200).send({
    data: { status: "APPROVED" }, requestId
  });
}
```

**This is pseudocode, not standalone runnable TypeScript.** Interfaces `Request`, `Reply`, `TrustedRefundFacts`, `refundPip`, `refundCommands`, and `safeAccessFailure` are integration points to design. In particular:

- Because `Fact<RefundSnapshot>` is a union, the handler checks **`kind === "known"` before reading `value`**; if PIP fails to supply a snapshot, return a safe error and record an unexecuted outcome. An `Indeterminate` failure in audits must never be counted as `CONFIRMED_VIOLATION` or a blocked self-approval.
- If `recordDeniedAttempt` is a mandatory audit, its failure must be handled per policy; never proceed with a sensitive action missing mandatory evidence.
- Exceptions during commit/audit/outbox must yield safe responses and reconciliation; **never return `200` without confirming transaction commit**.
- Checking role/tenant/SoD outside the transaction and writing by ID alone risks TOCTOU. `approveWithAtomicGuards` must protect version, prior-step actors, and all relevant permission data under a defined consistency model.
- Never treat an `X-Approved-By` header or payload `approvedBy` as the approver; actors come strictly from server verification.

### Commit-semantics auditing

If a transaction rolls back, a `refund:approve` event with outcome `COMMITTED` **must never be treated as having occurred**. Reliable implementations typically write **business state + outbox event** in the same transaction, then publish to the audit pipeline; outbox events may be redelivered, so consumers must be idempotent by `eventId`.

## 12. Post-hoc auditing: tracing committed steps

An independent detector running periodically or over an event stream can correlate:

```text
REQUESTED (Alice, COMMITTED)
  -> APPROVED (Alice, COMMITTED)
  -> EXECUTED (Minh, COMMITTED)

Conclusion:
  CONFIRMED_VIOLATION: SELF_APPROVAL
```

By contrast:

```text
REQUESTED (Alice, COMMITTED)
  -> APPROVE_ATTEMPT (Alice, DENIED/BLOCKED)
  -> APPROVED (Bob, COMMITTED)
  -> EXECUTED (Minh, COMMITTED)

Conclusion:
  PREVENTED_ATTEMPT on Alice's request;
  workflow completed without violating SOD-REFUND-01.
```

### Example detection SQL query

Suppose the system stores *committed* events in `audit_business_events` with `workflow_run_id`, `tenant_id`, `action`, `effective_human_id`, `amount_vnd`, and `outcome`. Each run in the example has exactly one create, approve, and execute event; if retries/re-approvals exist, **select the authoritative record per transition/version** before joining.

```sql
-- Illustrative PostgreSQL: compares only COMMITTED business steps
-- within the same tenant + workflow run; DOES NOT compare HTTP attempts.
SELECT
  req.tenant_id,
  req.workflow_run_id,
  req.resource_id,
  req.effective_human_id AS requester,
  appr.effective_human_id AS approver,
  exec.effective_human_id AS executor,
  req.amount_vnd
FROM audit_business_events AS req
JOIN audit_business_events AS appr
  ON appr.tenant_id = req.tenant_id
 AND appr.workflow_run_id = req.workflow_run_id
 AND appr.resource_id = req.resource_id
JOIN audit_business_events AS exec
  ON exec.tenant_id = req.tenant_id
 AND exec.workflow_run_id = req.workflow_run_id
 AND exec.resource_id = req.resource_id
WHERE req.action  = 'refund:request'
  AND appr.action = 'refund:approve'
  AND exec.action = 'refund:execute'
  AND req.outcome = 'COMMITTED'
  AND appr.outcome = 'COMMITTED'
  AND exec.outcome = 'COMMITTED'
  AND (
       req.effective_human_id = appr.effective_human_id
    OR req.effective_human_id = exec.effective_human_id
    OR (
      req.amount_vnd >= 50000000
      AND appr.effective_human_id = exec.effective_human_id
    )
  );
```

**Important limitations:** the query illustrates correlation, not a complete production detector. It sees only runs with **all three events**; a committed self-approval not yet executed is still an issue and needs a separate query for the request–approve pair. If `effective_human_id` is `NULL`, SQL equality may fail to flag a conflict; that must surface as **EVIDENCE_GAP**. For multiple approval cycles, partial failures, or refunds changing amount/currency, version/run/correlation and point-in-time snapshots are required; avoid Cartesian products from repeated events.

### Two additional necessary queries

1. **Approval audit:** join only `refund:request` and `refund:approve` on the same run, catching `requester = approver` as soon as approval commits without waiting for execution.
2. **Completeness audit:** compare business state (e.g., status `APPROVED`) against committed outbox/audits. If state shows approved without a trusted approver, flag **EVIDENCE_GAP** rather than treating it as valid evidence.

## 13. Auditing SSD: detecting conflicting role assignments over time

Suppose tenant A has this rule:

```text
SOD-ROLE-02:
  vendor:create-role and vendor:approve-payment-role
  must not be simultaneously assigned to the same effectiveHumanId
  in the same tenant.
```

Do not query only:

```sql
-- Anti-pattern: looks only at current role state.
SELECT principal_id
FROM current_role_assignments
GROUP BY principal_id
HAVING COUNT(DISTINCT role_name) > 1;
```

This query is **semantically wrong** because holding multiple roles does not imply conflict, it ignores tenants, and it ignores history.

### Proper data required for SSD

```text
role_assignments_history:
  tenant_id
  effective_human_id
  role_name
  resource_scope
  valid_from
  valid_to (nullable, exclusive)
  granted_by / revoked_by
  policy_version
  assignment_event_id
```

Under a rule forbidding two roles in the same tenant, validity intervals `[valid_from, valid_to)` overlap when:

```text
start_A < end_B AND start_B < end_A
```

Use a consistent interval-end sentinel for `valid_to=null` (unended). With project scope, verify whether the two assignments actually **overlap in prohibited scope**, not merely in the same tenant. If one role ended before the other began, **do not conclude simultaneous conflict**.

### Even after role assignment, SoD still needs checks at point of use

Assignment-level SSD does not protect against:

- A privileged service executing on an actor's behalf.
- Access via a legacy route not enforcing roles.
- Races between revocation and commit.
- Delegation or multiple accounts of one person.

Therefore you must both check **at role-grant time** and audit **history and actions** under DSD.

## 14. Evidence quality: completeness, ordering, integrity

An audit stream can become fragmented due to queue retries, lost events, DB rollbacks, or clock skew. Detective controls must manage:

### Completeness

- Every SoD-impacting transition must emit an event; not only the frontend or new routes.
- REST, GraphQL, gRPC, workers, batch/imports, admin consoles, and ops scripts must share the same enforcement/audit contract.
- Reconcile **records that actually transitioned state** against committed events.
- Audit pipelines need metrics for lag, dead-letters, replays, and missing-event alerts.
- When completeness cannot be proven, report **INCONCLUSIVE**, never assume valid.

### Ordering and idempotency

- `occurredAt` and `recordedAt` differ; queues can deliver events out of order.
- Use `workflow_run_id`, state version, or monotonic sequence/transaction IDs to reconstruct order, not timestamps alone.
- Deduplicate using `eventId` or a trusted business idempotency key.
- Never count a redelivered event twice as two approvals.
- Every replay must preserve attribution/provenance without generating new authorizations.

### Integrity and tamper resistance

- Separate audit write permissions from audit read permissions; business actors must not alter/delete their own evidence.
- Use **append-only storage**, restricted permissions, storage outside business accounts/roles, WORM/object-lock, or equivalent mechanisms per requirements.
- Hash chaining, digital signatures, and independent timestamps/anchors help **detect tampering** when properly implemented; hashing logs inside the same DB where an admin can edit both logs and hashes **does not guarantee immutability**.
- Protect audits from leaking personal data; enforce retention and legal holds per organizational policy.

**Trustworthy auditing is not just lots of logs:** evidence must have verified provenance, completeness, exact workflow binding, and protection against modification by the violating actor.

## 15. Investigating alerts and distinguishing false positives

When the detector raises an indicator:

1. **Scope:** identify tenant, resource, workflow run, actors, and actions.
2. **Check finding type:** blocked, committed against rule, or missing data.
3. **Cross-check actual state:** query authoritative DB/workflow and outbox, not only access logs.
4. **Verify identities:** delegation, impersonation, account aliases, workloads, and effective human mapping.
5. **Reconstruct point-in-time policy:** rule/version, amount/currency, role assignments, approval route, authorized exceptions.
6. **Assess impact:** was payout executed, permission granted, which tenants/data touched, any unauthorized export?
7. **Emergency containment per procedure:** close bypass paths or pause workflows as appropriate; never alter/delete evidence.
8. **Remediate and improve:** incident/case ID, investigation owner, conclusion, root cause, remediation, and regression tests.

### Common causes of false positives

| Signal | Why it might not be a violation |
| --- | --- |
| Requester ID = approver ID in JSON input | Spoofed client data, does not reflect server actor |
| User sent approve request and got `403` | Blocked attempt, no approval committed |
| Same service account executed both steps | Service may be a proxy; inspect effective human/workflow attribution |
| Same role holds requester/approver | DSD forbids same actor on **one run**, not necessarily assigning the role |
| Approval appears twice | Duplicate delivery or retry with same event ID |
| Current roles conflict | Might not have overlapped at action time; inspect history |
| One person approves two different refunds | Policy may only forbid self-approving **the same refund** |
| Two accounts share display name | Insufficient to prove same person |

And causes of **false negatives**:

- Querying only `EXECUTED` actions, missing self-approvals that `COMMITTED` without executing yet.
- Missing events from legacy routes or job workers.
- `effectiveHumanId` is `NULL` and queries use `=`.
- Approval rolled back, yet detector reads only "PDP Permit."
- Two different accounts belong to one person while policy compares only `principalId`.
- Someone with audit-edit access deleted events and the detector lacks independent reconciliation.

Never force a conclusion when evidence conflicts; flag the investigation with appropriate confidence.

## 16. Exceptions, break-glass, and compensating controls

Organizations sometimes need emergency handling when approvers are unavailable. **SoD exceptions must be a dedicated pre-approved policy**, never an unconditional "ignore SoD" button.

An exception may require:

- Specific scenario, action, and resource; tenant/amount/time limits.
- Approval by an authorized person/department **distinct from the beneficiary**.
- Strong authentication, justification, ticket/case, and expiration.
- Evidence of compensating controls such as independent post-hoc review.
- Preventing reuse across other resources/workflows; revocation capability.
- Explicit `EXCEPTION_APPLIED` event, trusted `approvedBy`, exception policy version, outcome.

**Never** silently treat an exception as "no violation." Reports must distinguish **policy violations**, **validly approved exceptions**, and **unsubstantiated exceptions**. If legal/audit rules mandate strict separation, technical exceptions cannot be created to bypass it.

## 17. Multi-tenancy and admin privileges must not blur SoD

A principal may be `tenant_admin@org_a` and `viewer@org_b`. When approving a B refund, admin permissions in A **grant no rights** in B, nor do they make the actor independent from themselves.

Tests and audits must verify:

- Role assignments have exact tenant scope, never picking "the user's highest role."
- Resource tenant comes from trusted DB, never trusting `X-Tenant-Id`, path, or body.
- Workflow runs never mix between A and B even if resource IDs collide.
- Group memberships or delegations are valid only within the granted tenant/scope.
- Platform admin/break-glass has separate actions and does not bypass SoD unless policy permits.
- Job workers executing on-behalf-of record both original actor and permissions at execution time.

**Cross-tenant sharing**, if supported, still requires explicit action/resource grants; a document read grant in B does not let an A user approve a refund in B.

## 18. Concurrency and TOCTOU: post-commit audits must reflect truth

Suppose Bob calls `approve` while refund is `REQUESTED`, while Alice simultaneously edits workflow data or Bob's role is revoked:

```text
t0: PIP reads requester=Alice, status=REQUESTED
t1: PDP concludes Bob may approve
t2: Bob loses approver role / workflow is edited
t3: Handler writes status=APPROVED using stale result
```

**Checking solely outside the transaction is insufficient** for high-risk flows. Design:

- Transitions using **state/version guards**, e.g. `WHERE status='REQUESTED' AND version=:expected`.
- Guards/transactions or consistency tokens covering **SoD-affecting relations**: requester, approver, tenant, amount, role, grant, policy version.
- Prevent two concurrent approvals from overwriting the actor or emitting inconsistent commit events.
- DB state and `APPROVED_COMMITTED` event written atomically or via reliable outbox reconciliation.
- On conflict, return semantically right errors; never return `200` and silently drop or retry with stale permissions.

**Auditing does not replace transactions.** A detector can uncover a flaw, yet cannot automatically undo disbursed funds or granted roles if preventive controls were bypassed.

## 19. SoD audit test matrix

Prepare at least two tenants, actors Alice/Bob/Minh, low- and high-value refunds, role/history records, an impersonation case, and an async workflow. Test **response**, **DB state**, **outbox**, and **detector conclusions**:

| # | Scenario | Expected outcome |
| --- | --- | --- |
| 1 | Alice requests, Alice approves | Denied; `PREVENTED_ATTEMPT` if uncommitted |
| 2 | Alice requests, Bob approves | SoD Permit if RBAC/ABAC satisfied |
| 3 | Alice requests, Bob approves, Minh executes 80M | Valid under three-person rule |
| 4 | Alice requests, Bob approves, Bob executes 80M | Denied if blocked; violation if committed |
| 5 | Alice requests, Bob approves, Alice executes 80M | Denied; no execution |
| 6 | Alice requests, Bob approves, Bob executes 2M | May be valid under two-person rule |
| 7 | Alice requests, Alice approves, API returns 403 and DB unchanged | Blocked attempt, no confirmed execution violation |
| 8 | Alice requests, Alice approves, API returns 403 yet DB changed | Detector must uncover unauthorized side effect |
| 9 | Rule-violating approval commits, not yet executed | Approval violation still detected |
| 10 | PDP Permits yet transaction rolls back | Do not treat business action as committed |
| 11 | Duplicate audit event from retry | Deduplicated by `eventId` |
| 12 | Request/approval from two different workflow runs | Do not join across runs |
| 13 | Same refund, reopened/re-approved | Correlate exact cycle/transition version |
| 14 | Actors share display name, different person IDs | Do not assume same person |
| 15 | Two accounts belong to one verified effective human | Detected if policy requires distinct humans |
| 16 | On-behalf-of missing original actor | `EVIDENCE_GAP`, never conclude valid |
| 17 | Workload executes on user's behalf | Record workload + effective human/authorization chain |
| 18 | Alice is admin of A, refund in B | Do not use A's permissions to approve B |
| 19 | Resource ID collides between A/B | Join on tenant + workflow run |
| 20 | Spoofed `X-Tenant-Id` header | Does not override real tenant source |
| 21 | Requester/approver roles assigned concurrently (SSD) | Detected by interval/scope |
| 22 | Two non-conflicting roles | Do not alert merely for multiple roles |
| 23 | Role assignments do not overlap in time | Do not report SSD violation |
| 24 | Grant revoked before commit | Guard blocks unauthorized operation |
| 25 | Concurrent approve on same run | Single valid transition, no double commit |
| 26 | Approval event missing yet DB shows APPROVED | `EVIDENCE_GAP`/reconciliation alert |
| 27 | Audit queue delivers events out of order | Reconstruct via run/state version |
| 28 | Event missing `effectiveHumanId` | Never mark clean; investigate gap |
| 29 | Detector applies new policy to old events | Test flags wrong conclusion; use historical policy version |
| 30 | Amount changes from low to high between approve and execute | Use point-in-time snapshot/version and guard |
| 31 | Currency is not VND | Do not apply VND threshold without conversion policy |
| 32 | Request Denied, yet job/email/outbox created | Test fails: unauthorized side effect |
| 33 | Legacy route fails to emit audit events | Route inventory/reconciliation catches it |
| 34 | GraphQL/gRPC/worker invokes workflow | Same SoD policy and audit contract |
| 35 | Violator attempts to alter/delete audit logs | Blocked/detected via integrity checks |
| 36 | Validly approved, scoped, unexpired exception | Explicitly classified `EXCEPTION_APPLIED` |
| 37 | Exception lacking independent approver | Not treated as valid exception |
| 38 | Tenant A reads SOD audits of tenant B | No cross-tenant log leak |
| 39 | Alert closed without evidence | Case record retains state and reviewer |
| 40 | Detector reruns on same event | Idempotent result, no duplicate case |

### Illustrative automated tests

```ts
// Integration test pseudocode, not standalone runnable.
test("self approval is blocked with no side effect", async () => {
  const before = await testDb.refund("org_a", "refund_17");
  const outboxBefore = await testOutbox.count("org_a", "refund_17");

  const response = await api.post(
    "/refunds/refund_17/approve",
    {},
    { as: "alice_requester_org_a" }
  );

  expect([403, 404]).toContain(response.status);
  expect(await testDb.refund("org_a", "refund_17")).toEqual(before);
  expect(await testOutbox.count("org_a", "refund_17"))
    .toBe(outboxBefore);
  expect(await auditFindings.forRequest(response.requestId))
    .toContainEqual(expect.objectContaining({
      category: "PREVENTED_ATTEMPT",
      ruleId: "SOD-REFUND-01"
    }));
});

test("committed self approval is detected, not called blocked", async () => {
  // Fixture deliberately seeds bad state/events via test-only seeding,
  // NEVER performing unauthorized business ops on real data.
  await fixture.seedCommittedSelfApproval("org_a", "run_bad_1");
  const result = await sodDetector.evaluateRun("org_a", "run_bad_1");
  expect(result.category).toBe("CONFIRMED_VIOLATION");
});
```

Negative tests need **positive controls**: Bob validly approves Alice's request and Minh validly executes so we know the API/fixture/detector actually work. Never write tests checking only `403` while ignoring DB, queues, role history, and events.

## 20. Monitoring, reporting, and incident response

An SoD dashboard can group metrics as:

| Metric | Meaning | Note |
| --- | --- | --- |
| `prevented_attempts` | Count of blocked SoD-violating requests | Do not add into committed violations |
| `confirmed_violations` | Count of workflows/actions committed against rule | Deduplicate by case/run/rule |
| `evidence_gaps` | Missing or conflicting audit information | Never treat as clean |
| `exceptions_applied` | Count of validly approved exceptions | Track scope, expiry, and reviewer |
| `detector_lag` | Latency from business commit to conclusion | Alert if exceeding monitoring SLA |
| `remediation_status` | New/investigating/contained/resolved | Conclusion must link case owner |

An appropriate response workflow:

1. Alert with severity based on rule, action, and impact; protect audit data in notifications.
2. Assign case ID, owner, and SLA; do not automatically assume every attempt is fraud.
3. Contain ongoing operations per procedure when harm is possible.
4. Verify evidence, identities, state, policy version, and exceptions.
5. Decide remediation: revoke grants, pause workflow, reverse if lawful, add guards, review related systems.
6. Record root cause, conclusion approver, and regression tests.

For financial or HR transactions, emergency actions must follow real operational and legal procedures; detectors should not automatically reverse committed transactions without proper authority.

## 21. Case studies

**Scenario A — Blocked self-approval.** Alice sends approve for a refund she created, PDP returns `Deny`, DB is unchanged, and audit records `SELF_APPROVAL`. Is this an occurred SoD violation?

**Answer:** This is a **PREVENTED_ATTEMPT**, not `CONFIRMED_VIOLATION`. Risk/behavior can be tracked, yet controls stopped the side effect.

**Scenario B — HTTP `403` yet committed.** A handler updates refund to APPROVED before checking SoD, then returns `403`. What should the detector conclude?

**Answer:** If evidence shows self-approval committed, it is a **CONFIRMED_VIOLATION** or at minimum an unauthorized side-effect incident requiring investigation. Looking solely at HTTP `403` is wrong.

**Scenario C — Different accounts, same person.** Alice uses `alice_work` to request and `alice_admin` to approve. The two `principalId`s differ. Does it satisfy SoD?

**Answer:** No, if policy requires **two independent humans** and the system verified both accounts belong to one person. Proper identity binding and storing effective human are needed; comparing only account IDs is insufficient.

**Scenario D — Rule changed.** Last month the three-person threshold was 100 million; this month it is 50 million. The detector reads last month's events and applies current policy. Is that accurate?

**Answer:** No. Historical evaluation must use the **policy version effective at event time**, plus amount/currency snapshot and relevant scope; if historical data is unavailable, record an evidence gap.

**Scenario E — Incomplete audit.** DB shows refund APPROVED without an approver event. Can we conclude no violation because no matching person was found?

**Answer:** No. Absence of evidence is not evidence of independence. Flag `EVIDENCE_GAP` and investigate log/outbox causes and action verification.

**Scenario F — SSD roles.** Bob was assigned `vendor_creator` from days 1–10 and `vendor_payment_approver` from days 11–20 in the same tenant. Is this an SSD violation because Bob held both roles in history?

**Answer:** If the rule forbids **simultaneous** assignment and intervals do not overlap, there is **no SSD violation** from these two assignments. Check scope and actual validity; DSD still evaluates related workflows.

**Scenario G — Worker acting for a human.** Service `svc_pay` calls the execute API, yet the job was submitted by approver Bob himself; the three-person rule requires executor ≠ Bob. Can `svc_pay` count as the third person?

**Answer:** Not by default. Define the effective actor of execution and delegation model. If the service only represents Bob, a different service ID does not prove independence; otherwise redesign policy for **automatic execution** with approved compensating controls.

**Scenario H — Two tenants share an ID.** Refund `refund_17` exists in `org_a` and `org_b`. An audit query joins solely on `resource_id` and sees `Alice@A` as requester and `Alice@B` as approver. Should an SoD violation be reported?

**Answer:** No conclusion can be drawn from that join. Correlate **tenant ID + workflow run ID + resource ID** and trusted actors, or else independent workflows get mixed into false positives.

## 22. Audit SOD violation implementation checklist

- [ ] Are SSD/DSD rules, conflicting roles/actions, scopes, thresholds, and policy versions listed?
- [ ] Does SoD check real actor, workflow run, and actual tenant without trusting body/header values?
- [ ] Are principal, effective human, on-behalf-of, workload/delegation, and multi-account rules defined?
- [ ] Are **attempt**, **authorization decision**, **business outcome**, and **detective finding** clearly separated?
- [ ] Do events carry `requestId`, `workflowRunId`, tenant/resource/action, policy version, actor, timestamps, and state version?
- [ ] Do audits record `BLOCKED`/`COMMITTED`/`ROLLED_BACK` from real outcomes rather than HTTP status alone?
- [ ] Do preventive PEPs check RBAC/ABAC/object/tenant **and** SoD before side effects?
- [ ] Do transactions/guards protect against races, revocations, and owner/state/amount changes between check and commit?
- [ ] Do business state and outbox/audit evidence share a consistent, idempotent, replayable, reconcilable model?
- [ ] Does detective logic check **both unexecuted approvals** and full workflows, not only completed transactions?
- [ ] Are missing/`NULL` actors, missing events, or repeated cycles flagged as **EVIDENCE_GAP**?
- [ ] Does the SSD detector check historical roles, scope, and overlapping intervals rather than current role counts alone?
- [ ] Do REST/GraphQL/gRPC/workers/batch/legacy paths all emit sufficient evidence and enforce equivalent rules?
- [ ] Are audits append-only/tamper-evident with separated writer/reader permissions, proper retention, and data protection?
- [ ] Are exceptions approved by independent principals with scope, expiry, and dedicated auditing?
- [ ] Do dashboards separate `prevented_attempts`, `confirmed_violations`, `evidence_gaps`, and `exceptions_applied`?
- [ ] Do tests cover positive controls, negative/no-side-effect, duplicate events, actor aliases, cross-tenant, timeouts, and concurrency?
- [ ] Are triage, historical policy verification, containment, remediation, and regression testing processes in place?

## 23. Conclusion

**Audit SOD violation** turns "separation of duties" into a **provable and investigable** mechanism. For **SSD**, verify conflicting role assignments and validity intervals within the same scope. For **DSD**, reconcile requester, approver, and executor across **the exact resource, tenant, and workflow run**, under **the policy version and conditions effective at that time**.

Above all, distinguish an action **that was blocked** from a **committed violation**, and treat missing evidence as a state requiring investigation rather than valid. By combining **PEP/PDP/PIP**, RBAC/ABAC, transaction guards, reliable audit/outbox pipelines, reconciliation, concurrency testing, and alert response workflows, a system can both **prevent privilege escalation** and **uncover bypass paths missed by single-request checks** — aligning with **least privilege**, **deny by default**, **fail closed**, and accountable auditing.
