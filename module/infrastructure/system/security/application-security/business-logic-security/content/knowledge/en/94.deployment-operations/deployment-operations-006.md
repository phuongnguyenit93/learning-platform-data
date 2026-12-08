# Rollback after rule defect — Recovery after a business rule defect

## 1. Objectives and typical scenarios

In the **Deployment Operations** chapter, rollback after a rule defect is the process of returning the system to a safe execution state when a new version improperly allows or denies actions. The defect may reside in code, policy, feature flags, configuration data, or interactions among multiple running versions.

For business logic security, the goal is not merely reducing HTTP errors. The system must stop making faulty decisions, preserve an impact trail, restore invariants, and handle already-occurred effects without creating additional unauthorized or duplicate operations.

After this lesson, learners will be able to:

- Isolate and block affected actions across APIs, workers, batches, and retries.
- Choose rollback or roll-forward based on compatibility and security risk.
- Distinguish software recovery, data repair, and compensation for business effects.
- Reconcile commands, approvals, reservations, ledgers, outbox items, and external service outcomes.
- Preserve identity, object-level permissions, workflows, and idempotency throughout recovery.
- Define sufficient evidence to reopen business flows and close an incident.

### Running example: refunding beyond the captured amount

A payment has a captured amount of 1,000,000 VND, 600,000 VND already successfully refunded, and 200,000 VND actively reserved for another refund command. A new release checks only that each refund command does not exceed 1,000,000 VND, so it accepts another 300,000 VND command.

The invariant to protect is:

```text
successfully settled refunds
+ actively reserved funds for unresolved commands
+ newly requested refund amount
<= valid captured amount
```

Illustrative Java expression with same-currency values:

```java
boolean withinRemainingAmount = settledRefunds
    .add(activeReservations)
    .add(requestedRefund)
    .compareTo(capturedAmount) <= 0;
```

This is only the arithmetic condition. Values must come from authoritative sources, be non-negative, and be read/written under proper concurrency control. Reservations and settled amounts must be disjoint sets; a command transitioning from pending to settled must never be double-counted.

Rolling back code can stop new commands from using the wrong formula. It does not claw back refunds already sent through the provider, clear stuck reservations, or purge stale messages in queues. All version numbers, resource names, and timestamps in this lesson are hypothetical examples.

## 2. Separating three types of recovery

| Work category | Target | Desired outcome |
|---|---|---|
| Execution recovery | Code, policy, flags, configuration, running workers | New decisions obey the right rule |
| Reconciliation and data repair | Commands, approvals, states, reservations, ledger, outbox | Data reflects actual outcomes and invariants are restored per plan |
| Business effect compensation | Refunds, reservations, shipments, or effects in external systems | Consequences handled via valid, trackable, deduplicated actions |

An uncommitted database transaction can roll back via transaction mechanisms. A committed business command that already called an external system usually requires a dedicated repair/compensation workflow.

Compensation depends on business rules and concurrent changes; it does not necessarily reset the entire system to an initial snapshot. Compensation workflows themselves can fail and require resumability and deduplication. [Microsoft Azure Architecture Center — Compensating Transaction pattern](https://learn.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction).

Never restore the entire database to pre-release merely to erase bad commands if doing so deletes valid orders, payments, or edits from other users. Snapshots support investigation and scoped recovery plans; feasibility must be judged against actual data and effects.

Rule defects can also be overly strict, rejecting massive volumes of valid commands. Even then, restoring availability must preserve identity, tenant boundaries, and invariants. Never disable authorization entirely just to bring success rates back up.

## 3. Block new effects before changing versions

### 3.1. Scope the affected business area

Identify affected actions, tenants, object groups, command types, and actual call paths. If the defect affects only new refunds, read flows or unrelated operations can stay up while safe.

Containment must sit on effect-creating paths, not just the UI:

| Execution path | What to control |
|---|---|
| API | Stop accepting/executing affected commands per pause contract |
| Consumer | Stop picking up or executing commands in the blocked scope |
| Scheduler/batch/import | Prevent a data write path from bypassing the gate |
| Outbox publisher | Stop publishing events capable of causing unhandled faulty effects |
| Retry/DLQ replay | Prevent re-triggering the same defect through a replay path |
| Admin/support tools | Prevent out-of-process state updates or permission overrides |

Do not blindly stop every publisher by default. Some events must keep flowing to record provider outcomes or unblock unrelated work. Classify events and effects before blocking so reconciliation capability is not lost.

### 3.2. Gates, kill switches, and in-flight commands

Kill switches have propagation lag. Track which instances/workers have acknowledged the new state, which have not, and which commands already passed checks without completing.

With epoch-based fencing, each operational state transition increments a monotonic generation number. Old executors must not produce new effects when failing the epoch check contract. Even so, reading an epoch and then calling an external service still leaves a race window; appropriate coordination and tracking of commands past the dispatch boundary are needed.

Distinguish clearly:

- **Stop intake:** create no new commands.
- **Stop execution:** existing commands are not yet allowed to create new effects.
- **Handle in-flight:** identify transactions already written/dispatched that may still complete.

Stopping ingress does not stop workers. Stopping queue polling does not cancel a request already sent to a provider. Killing a process after timeout does not prove the provider never executed the request.

Recovery gates should be managed independently from the configuration set being rolled back. Never let rolling back a flag snapshot accidentally reopen an action before sufficient evidence exists. If an old build does not understand the current gate, apply a barrier that build respects or choose a different deployment approach.

## 4. Determining actual versions and impact windows

### 4.1. A release is more than an image tag

Record or correlate the following for critical decisions/commands:

```text
releaseId, imageDigest, buildId
policyVersion, policyBundleDigest
flagSnapshotVersion, configVersion
schemaCompatibilityVersion
instanceId, workerVersion, region
decisionId, commandId, tenantId, resourceId, resourceRevision
actorId / initiatedBy / executedBy
evaluatedAt, committedAt, sentAt, providerReference
operationGateEpoch
```

Never log raw credentials, tokens, or sensitive payloads merely for extra traceability. Versions must point to the exact artifact/snapshot used—not just current dashboard values.

For instance, an API may have reverted to a safe image while still reading a bad policy from cache; or the API rolled back while consumers still run the new release. Checking only the API Deployment version is insufficient to identify which decisions remain affected.

### 4.2. Decision windows and effect windows can differ

| Milestone | Meaning |
|---|---|
| Earliest time the defect could trigger | Could be canary, flag activation, or policy reload prior to main rollout |
| Detection time | When evidence of an invariant violation or wrong decision appeared |
| Containment issue time | When the control plane first requested blocking the action |
| Effective barrier time | Relevant execution paths confirmed and in-flight items classified per design |
| Full safe artifact coverage | All required executors run the chosen safe version combination |
| Old effects resolved | Affected queues/providers/retries reconciled or routed to controlled handling |

A command evaluated at 10:02 may be sent by a worker at 10:20 even if the API rolled back at 10:10. Therefore, never use rollback time as a hard cutoff for all affected side effects.

Build a timeline across deployments, flags, policies, audits, command logs, queues/outbox, and target systems. When timestamps or versions are missing, widen the candidate set and mark uncertainty rather than assuming those commands are safe.

## 5. Choosing rollback vs. roll-forward

### 5.1. Criteria for a viable rollback target

A previously stable release is not automatically safe in the current state. Verify that it:

- Correctly enforces the broken rule and preserves other mandatory security controls.
- Understands schemas, workflow states, and commands/events written by the new version.
- Respects active gates/fencing and understands required idempotency contracts.
- Still has accessible artifacts, policy bundles, and matching configurations.
- Does not overwrite or lose valid data created by the new version.

| Situation | Options to evaluate |
|---|---|
| Bug is in new code; old version is compatible and still safe | Roll back artifact together with related config |
| Code unchanged; new policy/flag is faulty | Restore versioned policy/flag and confirm executor reload |
| Old version does not understand new schema/events | Maintain containment, roll forward, or deploy compatible adapter |
| Rollback would remove a needed security patch | Roll forward or backport the fix into a safe artifact |
| Rule is fixed again, but data remains corrupted | Continue data reconciliation/repair; do not treat rollback as incident resolved |

Do not turn the choice into a race measured solely in deploy minutes. Compare time to a provably safe state, including workers, policies, caches, and affected data.

### 5.2. Do not pair application rollback with data-destroying down migrations

Expand-before-contract migrations preserve mixed-version viability. If the new version altered structures or wrote new enums, verify the old version's read/write capability before putting it back into service.

Never automatically drop columns, delete states, or restore tables just so an old image can boot. If schema/data adjustments are required during an incident, treat them as a scoped workstream with reconciliation and recovery plans.

## 6. Reconciling by business object, not only failed requests

### 6.1. Building the candidate set and classifying evidence

The candidate set includes decisions that may have used the faulty rule, commands spawned by them, and downstream effects. Filters typically combine versions, actions, timestamps, tenants, and record links. Filtering only `HTTP 500` misses faulty operations that returned `200` or `202`.

For each payment in the example, gather prior valid refunds, active reservations, and suspect new refunds together. The invariant belongs to the whole payment; inspecting each refund in isolation repeats the exact bug that caused the incident.

A reconciliation record may include:

```text
incidentId, tenantId, paymentId, currency
originalCommandId, originalIdempotencyKey, requestFingerprint
decisionVersion, approvalReference, approvedResourceRevision
reservationId, reservationState
outboxEventId, deliveryAttemptIds
providerReference, providerOutcome, evidenceObservedAt
localState, expectedResourceRevision
classification, proposedAction, repairActionId, assignedOwner
```

Never treat a single log entry as complete truth. A "preparing to send" log does not prove the provider received the call; an internal `FAILED` state does not prove no money moved if failure happened after sending.

### 6.2. Distinguishing unsent, completed, and unknown outcomes

| Classification | Required evidence | Handling approach |
|---|---|---|
| Not past send boundary and still controllable | Command/outbox, executor status, and execution barrier prove no uncontrolled send path remains | Re-evaluate; cancel invalid command or return to approval-needed step via valid transition |
| Provider confirms success | Outcome reliably correlates to the exact command, payment, amount, and currency | Record real effect; evaluate business compensation |
| Provider confirms terminal failure, no execution possible | Final outcome per provider contract and exact reference | Close command as failed; release reservation in appropriate transaction |
| Outcome unknown | Timeout, lost response, delayed webhook, or conflicting data between sides | Hold pending obligation, isolate scope, and continue reconciling |
| Command unaffected by defect | Sufficient data to verify rule and versions involved | Preserve valid result with evidence excluding it from impact set |

`NOT_FOUND` on one lookup does not always equal terminal failure. The provider may not yet reflect a newly received request, or the system may be querying the wrong reference. Only release an obligation when evidence and integration contracts justify that conclusion.

In this lesson, `UNKNOWN` is a command's undetermined outcome state. Its reservation remains in the active set until grounds exist to transition it. Never use timeouts to both free available funds and leave an old request able to complete at the provider.

### 6.3. Re-measuring invariants without double-counting rows

The SQL below illustrates a read query on a hypothetical model. Amounts use integer minor units of one currency; `refund_ledger` reflects confirmed refunds and `refund_reservation` holds only obligations not yet converted to settled refunds. Table and state names are not prescriptive for every system.

```sql
WITH settled AS (
    SELECT tenant_id, payment_id, currency,
           SUM(amount_minor) AS settled_minor
    FROM refund_ledger
    WHERE entry_kind = 'REFUND_SETTLED'
    GROUP BY tenant_id, payment_id, currency
), reserved AS (
    SELECT tenant_id, payment_id, currency,
           SUM(amount_minor) AS reserved_minor
    FROM refund_reservation
    WHERE state = 'ACTIVE'
    GROUP BY tenant_id, payment_id, currency
)
SELECT p.tenant_id, p.id, p.currency, p.captured_minor,
       COALESCE(s.settled_minor, 0) AS settled_minor,
       COALESCE(r.reserved_minor, 0) AS reserved_minor
FROM payment p
LEFT JOIN settled s
  ON s.tenant_id = p.tenant_id
 AND s.payment_id = p.id
 AND s.currency = p.currency
LEFT JOIN reserved r
  ON r.tenant_id = p.tenant_id
 AND r.payment_id = p.id
 AND r.currency = p.currency
WHERE p.tenant_id = :tenant_id
  AND p.id = :payment_id;
```

Parameters must be bound. Both sets are aggregated independently before joining to avoid multiplying refund rows by reservation rows. Never omit `tenant_id` or sum different currencies together.

Results provide partial evidence, not an algorithm determining total impact. They do not detect missing approvals, wrong owners, wrongly denied commands, or provider effects not yet posted to the ledger. If the system has multiple adjustment entry types, redefine aggregation per the real ledger model.

During reconciliation, use an appropriate data source and consistency level. Lagging replicas can show a reservation gone before the settled entry appears. When repairing data, re-read conditions from the authoritative source under concurrency control; never write based on stale reporting queries.

## 7. Repairing data via a controlled recovery workflow

### 7.1. Separating recovery case state from transaction state

A recovery case may move through these states:

```mermaid
stateDiagram-v2
    [*] --> COLLECTING_EVIDENCE
    COLLECTING_EVIDENCE --> READY: Sufficient evidence and valid plan
    COLLECTING_EVIDENCE --> MANUAL_REVIEW: Unclear or cannot auto-handle
    READY --> APPLYING: Permissions and revision still valid
    READY --> COLLECTING_EVIDENCE: Underlying data changed
    APPLYING --> AWAITING_PROVIDER: Has external effect
    APPLYING --> VERIFYING: Internal change only
    AWAITING_PROVIDER --> VERIFYING: Terminal outcome received
    AWAITING_PROVIDER --> MANUAL_REVIEW: Exception handling required
    VERIFYING --> RESOLVED: Reconciliation criteria met
    VERIFYING --> MANUAL_REVIEW: Discrepancy remains
```

This is the **recovery case** workflow, not the refund state machine. Closing a case does not make a refund succeed, and `MANUAL_REVIEW` must never permit releasing a reservation. Repair action outcomes must be verified separately before marking `RESOLVED`.

Plans should fix the target object list, action type, preconditions, and expected changes. A preview only describes what will happen if conditions still hold. If revision, provider outcome, or permissions change, recompute the plan rather than blindly applying a stale list.

### 7.2. Repair permissions do not replace original transaction permissions

Repair tools must have an execution identity, action permissions, and explicit object/tenant scopes. Deployment operator rights do not inherently authorize issuing refunds, editing prices, or approving on someone else's behalf. Least privilege and per-request authorization checks are covered in [OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

For stuck commands, distinguish two questions:

1. Was the prior decision valid under data and business contracts at that time?
2. Is the command still authorized to create effects at the time execution resumes?

Some workflows require re-checking current permissions; others rely on committed authorization with bounded expiration and fixed scope. Designs must state which conditions persist, which are re-evaluated, and what happens when evidence is missing. Never assume all old approvals remain valid, nor cancel all valid commitments solely due to a version change.

If approved amount, recipient, or revision changed, never reuse the approval to execute a different payload. OWASP stresses step-ordering controls and binding authorization to transaction execution time. [OWASP — Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

If a command already completed without approval, a post-incident approval does not make the historical action valid. It can only authorize follow-up handling per policy. Preserve original decision history, initiating identity, repairing identity, and recovery rationale so the two remain distinct.

### 7.3. Choosing actions based on actual effects

| Proven state | Potentially appropriate action | What must not be inferred |
|---|---|---|
| Faulty refund unsent and still blockable | Cancel via valid transition, neutralize outbox delivery capability, release reservation in matching atomic change | Deleting the command row stopped old queued messages |
| Valid refund denied by overly strict rule | Allow resubmission or continuation per idempotency contract after checking prerequisites | Every previously denied request should auto-rerun |
| Provider refunded, local still pending | Record confirmed outcome; move reservation to settled in one transaction | Must call refund again to update local state |
| Faulty refund actually executed | Preserve factual history; open authorized compensation/exception case | Funds can be clawed back via a reverse request automatically |
| Unknown whether provider executed | Keep isolation and reservation; query/receive outcome then reclassify | Timeouts or worker restarts prove no effect happened |

In the opening example, if the 300,000 VND command is unsent and safely cancelled, total obligation drops back to 800,000 VND. If it already completed while the other 200,000 VND remains pending, total settled plus reserved is 1,100,000 VND. The system must block new refunds on that payment and handle the overage—never raise `capturedAmount` to 1,100,000 VND just to make checks pass.

If the remaining 200,000 VND also completed, actual refunded funds total 1,100,000 VND. Arbitrary accounting entries shrinking reports do not recover money. Offsets may only be booked per real events and accounting rules; some cases must remain open with an owner until the consequence is resolved.

## 8. Transactions and idempotency for recovery work itself

### 8.1. Keep three distinct identifiers separate

| Identifier | Purpose | Rule on rerun |
|---|---|---|
| Original request's idempotency key | Identify the client's original business intent within contract scope | Keep bound to original command and fingerprint; never delete due to rollback |
| `repairActionId` | Identify one specific repair action on a command/object | Stable across reruns of the same action; uniqueness enforced in persistent store |
| Provider dispatch key | Prevent duplicate external effects for one operation per provider contract | Retrying the same operation uses the same key; compensation is a separate operation with its own key |

A uniqueness key for a repair action might be `(tenantId, incidentId, originalCommandId, repairKind)` with non-null mandatory parts. This scope fits only when each repair type may occur once per incident. If business rules allow partial compensations, identify each part individually and guard total amounts rather than generating random keys per retry.

The same key with a different payload must be caught via a stable fingerprint over meaningful fields: target object, action type, amount, currency, and relevant conditions. Idempotency never grants authorization: users lacking object access must not read prior outcomes merely by guessing keys.

During rollback, never wipe deduplication tables, change key namespaces, or restore snapshots dropping recent commands without preserving anti-duplication protection. Provider key retention and internal retention may differ. If an external key has expired while outcomes remain unknown, automatic retries can create duplicate effects; reconcile by reference or escalate to exception handling.

### 8.2. One internal transaction per repair action

The following is Java-style pseudocode illustrating transaction boundaries—not a copy-pasteable implementation. Check and lock helpers represent contracts that must be implemented in the concrete system.

```java
RepairResult prepareRepair(RepairPlan plan, Operator operator) {
    return transaction.execute(() -> {
        authorization.requireRepairPermission(
            operator, plan.tenantId(), plan.paymentId(), plan.kind());

        Payment payment = payments.lockForUpdate(
            plan.tenantId(), plan.paymentId());

        RepairAction action = repairs.getOrCreateUnique(
            plan.repairActionId(), plan.actionScope(), plan.fingerprint());
        action.requireSameFingerprint(plan.fingerprint());

        if (action.isCompleted() || action.isAwaitingProvider()) {
            return action.currentResult();
        }

        plan.requireMatchingRevision(payment.revision());
        recoveryGate.requireAllowed(plan.actionScope(), plan.kind());
        evidence.requireSufficientAndCurrent(plan, payment);
        workflow.requireAllowedRepairTransition(plan, payment);
        invariants.requireAllowedResult(plan, payment);

        if (plan.requiresExternalEffect()) {
            outbox.insertUnique(action.id(), plan.externalCommand());
            action.markAwaitingProvider();
        } else {
            applyLocalRepair(plan, payment);
            action.markCompleted();
        }

        audit.appendRepair(operator, plan, action, payment.revision());
        repairs.save(action);
        return action.currentResult();
    });
}
```

Key assumptions of this illustrative design:

- Locks sit on the invariant-bearing aggregate; all related write paths must share the same or equivalent coordination mechanism. Locking only individual refund rows does not stop two refunds from exceeding a payment's limit.
- Uniqueness is enforced by the database, not merely in-memory `if (!exists)`. `getOrCreateUnique` must handle concurrency per database transaction semantics, including rolling back and retrying when needed.
- Business changes, repair outcomes, durable audits, and required outbox entries must commit or roll back atomically within the described transaction.
- Cancelling unsent commands must coordinate with dispatching executors. An internal DB lock cannot recall an in-flight network request; if cancellation preconditions cannot be proven, route to the unknown-outcome branch.
- `requireAllowedResult` applies rules fitting each repair type. Recording a refund that already occurred may expose an over-limit balance; never refuse to record reality just to keep numbers tidy. That action must keep the payment isolated and establish an obligation to handle the overage.

Never call the provider inside the transaction and assume DB rollback will reverse disbursed funds. Dispatchers process the outbox separately, check recovery scope and execution criteria, send with a stable key, and persist outcomes via conditional updates. A gate may permit reconciliation or specific compensations while still blocking ordinary refunds.

Process crashes after provider execution but before local recording must return to reconciling that exact operation's outcome. Outbox guarantees durable storage of send intent; it does not by itself guarantee an external effect occurs only once.

### 8.3. Repair in small batches and halt when assumptions break

A repair batch should cap object count and total value, maintain durable checkpoints, record per-action results, and define stop conditions. Start with a small batch backed by clear evidence, re-measure invariants and discrepancies, and only then expand.

If a payment changes revision after preview, skip or pause it with logging so the plan can be recomputed for that payment. Never force-reset revisions backward. If `UNKNOWN` rates, conflicts, or discrepancies climb, halt the batch instead of retrying indefinitely.

Perform direct data updates only under an explicitly defined repair plan preserving required checks. Ad-hoc statements like `UPDATE ... SET status = 'SUCCESS'` across an incident window cannot substitute for transitions, authorization, ledgers, and real provider outcomes.

## 9. Runbook for rollback and reopening business flows

The steps below are an illustrative runbook for a refund-rule incident, not a mandatory sequence for every platform. Blocking new effects and collecting initial evidence can proceed in parallel when non-interfering.

| Step | Key actions | Evidence to advance |
|---|---|---|
| 1. Log incident | Identify broken invariant, action, suspected scope, and incident coordinator | Incident ID, initial impact estimate, and ops/business leads assigned |
| 2. Containment | Block faulty effect paths, manage in-flight items, preserve needed result-intake paths | Executors confirm gate; potentially completable items tracked separately |
| 3. Select target | Evaluate code, policy, flags, schema, security, and compatibility with new data | Specific artifact combination and rationale for rollback vs. roll-forward |
| 4. Execute version change | Deploy while containment holds; handle caches and workers | Every required execution path runs the selected combination |
| 5. Reconcile impact | Classify commands, reservations, ledger, outbox, and provider outcomes | Candidate set, evidence states, handling plan, and unknown-outcome list |
| 6. Controlled recovery | Execute authorized repair/compensation batches | Deduplication results, audits, and post-repair checks per scope |
| 7. Reopen incrementally | Enable a small eligible cohort while isolating unsafe subsets | Expected business decisions observed within defined stop thresholds |
| 8. Close and hand over | Close resolved items, hand over open exceptions, update preventive controls | Clear distinction between service restored and all consequences resolved |

### 9.1. Reopening criteria go beyond healthy pods

Before reopening a scope, answer:

- Do executors, policy caches, flags, and command handlers share the same safety contract? Are surviving old versions blocked from producing effects?
- Do new commands verify tenant, object permissions, approvals, state transitions, authoritative values, and invariants under concurrency?
- Have old commands been cancelled, re-evaluated, or bound to proper execution criteria? Can late-arriving old messages bypass the gate?
- Are idempotency tables, provider keys, and repair outcomes still traceable across version boundaries?
- Are `UNKNOWN` or still-violating objects durably isolated with assigned owners and active outcome-intake paths?
- Can the reopened subset be stopped immediately if new faulty decisions appear?

Every global exception need not finish before reopening an independent safe scope. However, isolation must cover shared resources: an otherwise clean tenant can still be impacted if sharing a broken limit, wallet, or quota. Reopen based on real invariant boundaries, not merely tenant labels.

Never use test traffic to execute real transactions against suspect objects. Start with synthetic data in verification environments, non-mutating evaluations, and then small authorized production cohorts with tight limits. Non-mutating evaluations do not fully prove behavior under concurrency or external provider effects.

### 9.2. Observing both decisions and effects

| Signal | What to know | Response on anomaly |
|---|---|---|
| New invariant violations in reopened scope | Are over-limit obligations still being created? | Close scope gate and preserve evidence |
| Executions missing approval or using wrong revision | Did a state-machine bypass survive rollback? | Stop affected executor/branch and classify escaped commands |
| `UNKNOWN` count and unresolved command age | Is the system accumulating unconfirmed obligations? | Curb new effects, investigate provider/recording path |
| Ledger, reservation, and provider discrepancies | Do internal figures match reality? | Keep object isolated; never delete discrepancies |
| Duplicate effects and fingerprint conflicts | Are retries turning into new actions or changing payloads? | Stop replay source; preserve keys and commands for investigation |
| Valid commands denied by action/tenant group | Is the restored build still falsely blocking? | Check reason codes and decision samples; never relax authorization wholesale |

Thresholds and observation windows must match business cadence, queue/provider latency, and specific risk. "Zero errors for five minutes" is meaningless if commands take thirty minutes to reach workers. Track new violations separately from historical discrepancies so old data is not mistaken for new bugs or vice versa.

### 9.3. Incident closure evidence

Closure records must document the actual restored version, when containment took effect, inspected object sets, each repair action result, and final reconciliation results. Open exceptions require rationale, active restrictions, assigned owners, and lift criteria.

Distinguish two milestones: **safe serving capability restored** and **all business consequences resolved**. A system may resume serving clean payments while an improperly executed refund remains under exception handling. Never declare "rollback succeeded, data recovered" when only deployment was verified.

### 9.4. Example progression when a command has an unknown outcome

Continuing the 1,000,000 VND payment example: command A already refunded 600,000 VND, command B reserved 200,000 VND, and faulty command C reserved 300,000 VND. Suppose B and C were sent; C timed out so local outcome is unknown. These timestamps illustrate decision-making, not SLA commitments.

| Hypothetical time | Newly arrived evidence | Decision and state to preserve |
|---|---|---|
| 10:03 — defect detected | Settled plus reservations equal 1,100,000 VND; C used faulty rule | Isolate payment, block new refunds and effect-creating retries; keep result-intake paths open for B and C |
| 10:07 — containment confirmed | Relevant executors confirmed gate; B and C listed as sent | Keep both reservations; never infer from timeout that C did not refund |
| 10:12 — version change complete | API, workers, and policies run safe compatible combination | Keep this payment isolated even if independent eligible objects reopen |
| 10:17 — provider confirms C succeeded | Reference, amount, currency, and payment match C | In appropriate transaction, record 300,000 VND settled and close C's reservation once; total is now 900,000 VND settled plus 200,000 VND reserved |
| 10:24 — provider confirms B failed terminally | Contractual proof B can no longer complete | Close B and release 200,000 VND reservation via valid transition; total obligation drops to 900,000 VND |
| Post-reconciliation — evaluate reopen | Zero unknown outcomes; ledger, reservations, and provider match; other reopen criteria met | May lift isolation per process; arithmetic remainder is 100,000 VND, still subject to permissions, approval, and concurrency checks when used |

If a duplicate success webhook for C arrives after 10:17, it must resolve to the same command and recorded effect. Never add another 300,000 VND to the ledger or release the reservation twice. If B still lacks a final result at 10:24, keep the payment isolated with 1,100,000 VND total obligation; never reopen early on expected outcomes.

This illustrative case recovers the current invariant thanks to B's terminal failure. That does not make the original decision accepting C valid. Records still keep the rule used, the historical discrepancy, and the occurred effect; closing the case still requires assessing real consequences and completing relevant handling conditions.

## 10. Scenarios to verify in recovery drills

The scenarios below guide test design for deployed systems. They do not represent that QA or drills have been run against this lesson.

| Scenario | Business outcome to observe |
|---|---|
| Directly call execute step after rollback, skipping approval | No effect produced without sufficient valid approval evidence |
| Alter amount, price, or recipient on an approved command | Old approval cannot execute altered payload; transitions to appropriate step per contract |
| Change object ID to another tenant's payment in repair tool | Rejected by object scope; no prior outcome leaked via idempotency key |
| Two refunds race for the last remaining balance | Settled plus reserved never exceeds captured due to concurrency bugs |
| Retry pre-rollback command on restored version | Same intent retains deduplication binding and creates no extra effect |
| Rerun repair batch after process crash | Each `repairActionId` resumes or returns prior result per durable state |
| Provider succeeds then response is lost | Never release reservation and send a new operation solely on timeout |
| Duplicate or late webhook after reconciliation | Same outcome never posts settled twice or regresses valid state |
| Message from faulty version arrives after reopening | Executors still verify execution conditions; never assume old messages are trustworthy |
| API rolled back while worker or policy cache still holds faulty version | Operational barriers prevent unsafe branches from creating effects |
| Data contains new enums/columns while old build runs | Deployment rejected or handled compatibly; never misread and overwrite data |
| Faulty rule previously mis-rejected valid requests | Requests reprocessed per contract without accidentally resurrecting validly cancelled commands |
| Compensation fails or provider key expired | Keep trackable exception; never retry blindly or mark resolved |

Verification must measure effect counts, monetary totals, permissions, states, and audits across event sequences; checking only HTTP status or ready pod counts does not prove business logic security. Intentionally reorder messages, inject faults at commit/send/recording boundaries, and run concurrent branches to uncover gaps happy paths miss.

## 11. Common pitfalls and principles to uphold

| Pitfall | Consequence | Better handling approach |
|---|---|---|
| Equating image rollback with closing incident | Leaves faulty policies, workers, old commands, and bad data behind | Verify every decision path and effect-creating path |
| Deleting idempotency records so clients can retry | Old requests can turn into duplicate effects | Preserve history; separate new intent and repair actions with clear contracts |
| Marking all pending items as failed | Releases obligations while provider may still execute | Reconcile per outcome and keep unknown state when needed |
| Replaying entire DLQ with an admin account | Bypasses object permissions and revives invalid commands | Replay classified subsets with narrow permissions and execution checks |
| Editing price or original limit to match bad totals | Hides violations and corrupts source of truth | Preserve authoritative data; log discrepancies and audited repair actions |
| Locking only individual commands during repair | Two distinct commands still race on the same limit | Coordinate on the invariant-bearing aggregate and re-check inside transactions |
| Opening gate before processing queues | Queued messages keep producing effects from bad data | Classify backlogs and establish execution conditions before reopening |

Rollback after a business rule defect must restore safe new decisions, preserve truth about occurred effects, and repair object by object with clear authorization, transactions, and idempotency. Restored versions, reconciled data, and resolved consequences are three distinct outcomes that must each be proven independently.
