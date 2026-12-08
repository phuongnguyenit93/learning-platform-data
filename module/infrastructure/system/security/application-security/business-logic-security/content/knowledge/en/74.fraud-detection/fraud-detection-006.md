# Fraud case resolution

In the **Fraud Detection** chapter, case resolution is the process of turning a suspicion into a justified conclusion, authorized measures, and reconciled outcomes. Work may include confirming a false alert, preventing duplicate refund requests, handling promotion abuse, restoring access for legitimate users, or transferring part of the work to an authorized team.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The focus is preserving business rules when closing a case: never skipping approval steps, acting on wrong objects, refunding twice, or lifting restrictions created by another case. State machines, object-level authorization, transactions, and idempotency must remain enforced inside investigation tools.

After this lesson, you will be able to:

- Distinguish risk signals, investigation conclusions, measures, and execution results.
- Write sufficient conditions for resolving a case and conditions for reopening.
- Design a resolution plan bound to evidence, versions, and approvals.
- Handle retries, operator concurrency, late callbacks, and indeterminate outcomes.
- Build test cases for abuse of the case resolution workflow.

The roles, status codes, amounts, and deadlines in this lesson are design examples. They must be adapted to each product and organizational policy; they are not default rules for every fraud prevention system.

## 1. What must case resolution produce?

An alert for "multiple refund requests submitted" does not mean the user committed fraud. The cause could be post-timeout retries, a client bug, someone intentionally issuing distinct commands, or duplicate event processing in the detection system.

If support staff merely click "close case", the system may leave problems unresolved:

- It remains unknown whether the refund actually executed.
- Temporary customer restrictions were never lifted.
- Another case still needing a restriction had its hold lifted by mistake.
- The decision recorded no rationale, preventing later investigators from reconstructing it.
- A "fraud" label was sent to analytics without sufficient evidence.

A complete resolution should produce four outputs:

| Output | Question to answer |
| --- | --- |
| Scoped conclusion | What was determined, for which target objects and event range? |
| Decision basis | Which sources were checked, and what uncertainties remain? |
| Action plan and outcomes | What was the system authorized to do, and how far did execution get? |
| Post-resolution ownership | Are there pending follow-up tasks, review schedules, or appeal rights? |

Case status is an operational status. It does not replace the status of payments, accounts, promotions, or refund requests.

## 2. Separating signals, conclusions, actions, and losses

### 2.1. Four distinct data layers

| Layer | Example | Interpretation |
| --- | --- | --- |
| Detection signal | Five refund requests in two minutes | Condition requiring review, not a conclusion |
| Investigation conclusion | Requests are retries of one reconciled operation | Scoped, evidence-backed judgment |
| Handling measure | Create no new refund; lift one case hold | Action requiring separate permissions and checks |
| Actual outcome | Original refund succeeded; case hold lifted | Fact confirming impact |

A high risk score is input for prioritizing or applying temporary measures per policy. If the system has not calibrated scores into probabilities, never interpret a score as "95% fraud probability." Even with calibrated scores, resolving a case still requires evaluating data quality and business conditions.

Having transactions blocked does not prove fraud either. Preventive measures and behavioral conclusions need separate data fields.

### 2.2. Illustrative conclusion set

| Conclusion | Meaning | Recording requirement |
| --- | --- | --- |
| `CONFIRMED_FRAUD` | Sufficient evidence per policy for specific fraudulent behavior | Record judgment, evidence, and authorized actor |
| `FALSE_POSITIVE` | Alert under review explained by legitimate activity or detection bug | Specify which alert was wrong and supporting evidence |
| `POLICY_ABUSE` | Product-rule abuse without adding unsupported conclusions | Map to specific policy and action |
| `INCONCLUSIVE` | Insufficient basis to confirm or refute | Record missing items and next handling path |

This is an example taxonomy. Production systems must define boundaries and relationships among labels so two investigators do not use the same term for different meanings.

`DUPLICATE`, `MERGED`, or `TRANSFERRED` should describe case handling mechanics, never become customer fraud labels. A transferred case still needs a receiving owner and clear tracking responsibility.

### 2.3. Losses must not be counted from alert volume

Separate value at risk, confirmed loss, recovered amounts, and amounts still disputed or under reconciliation. An amount triggering multiple alerts or cases must not be double-counted in total loss.

Never treat a blocked command as realized loss that was then recovered. Likewise, a provider accepting a recovery request does not prove funds were successfully recovered.

Figures must link to authoritative ledger entries or operations and keep exact currencies. Conversion rules for aggregate reporting must be defined separately from raw transaction data.

## 3. Business invariants during case resolution

| Invariant | How expressed in the system |
| --- | --- |
| Right authorization and object | Handler is authorized for tenant, case, and each proposed action |
| Evidence-backed conclusion | Conclusion references a verified, versioned evidence set |
| Never treat suspicion as proven fact | Signals, confidence, and conclusions are stored separately |
| No duplicate value creation | Refunds, clawbacks, or payouts carry deduplicating business IDs |
| Never lift out-of-scope restrictions | Act only on holds or restrictions covered by the authorized decision |
| Never erase history | Revisions, reopenings, and revocations create new versions or events |
| Never close with unclear mandatory impact | Unresolved operations must be reconciled or handed off under explicit rules |
| Never apply old approvals to new content | Conclusions, actions, and critical parameters bind to the same version |
| No erroneous duplicate handling under race | Concurrent investigators or workers still preserve invariants |
| Never drop follow-up ownership | Every open task has an owner, deadline, and separate status |

OWASP recommends modeling workflows server-side, checking object-context authorization, and protecting read–check–write sequences against concurrency. These principles apply directly to case resolution operations that modify funds, privileges, or states. See [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

For example, a refund must continue obeying:

```text
successfulRefunds + activeRefundReservations + requestedRefund
    <= refundableCapturedAmount
```

All terms must match the same payment, currency, and minor unit, with rules preventing subtracting the same item twice. A "confirmed fraud" conclusion does not authorize violating this condition or editing ledgers to fit an investigation narrative.

## 4. What data does a case need to decide?

### 4.1. Structured evidence set

A case should link:

- Raw signals, rule or model versions, timestamps, and relevant input data.
- Business objects such as account, order, payment, promotion, and operation.
- Confirmed actual events with provenance and reconciliation timestamps.
- Hypotheses under check, supporting evidence, and contradicting evidence.
- Applied temporary measures, owners, and review conditions.
- History of assignments, verifications, proposals, approvals, and state transitions.

For each assertion, separate observed facts from inferences. For instance, "three requests share the same idempotency key and digest" is a fact; "this is a valid retry" is a conclusion needing verification against caller, operation, and context.

### 4.2. Quality and provenance

| Source | Potential role | Limitations to check |
| --- | --- | --- |
| Ledger and internal operations | Determine system-recorded impact | Data may still await external reconciliation |
| Provider results via authenticated channel | Confirm related operation state | Must match merchant, tenant, and transaction ID |
| Admin audit logs | Explain who changed permissions or states | Verify coverage and access controls |
| Customer-provided info | Clarify context, add evidence | May be mistaken, altered, or belong to wrong object |
| Detection scores or rules | Prioritize review and explain alerts | Does not prove subject guilt |

Never count multiple copies of the same source as independent confirmations. An email, screenshot of that email, and a note quoting it may all stem from a single unverified claim.

Hashes verify integrity against a recorded copy, not truthfulness or who is authorized to use it. Imported data must be rendered safely; note contents must never become authoritative directives causing tools to skip checks.

### 4.3. Timing and late-arriving data

Store event time, ingestion time, and verification time separately. A late callback can explain an earlier retry request; never infer business order purely from row order on screen.

When sources conflict, identify the authoritative system for each data type and create a reconciliation task. If refund completion is unknown, the case must not conclude "no transaction occurred" simply because no callback has arrived yet.

## 5. Version-bound resolution plan

Conclusions should not be saved as a single "Fraud/Not fraud" toggle that implicitly fires multiple actions. Create a versioned plan separating the conclusion from the action list.

Example case for a duplicate refund alert after timeout:

```json
{
  "caseId": "FRC-6006",
  "tenantId": "TENANT-A",
  "caseVersion": 12,
  "resolutionVersion": 3,
  "subject": {
    "accountId": "ACC-101",
    "paymentId": "PAY-7001"
  },
  "disposition": "FALSE_POSITIVE",
  "reasonCode": "RETRY_OF_RECONCILED_REFUND",
  "evidenceSetVersion": 5,
  "verificationRefs": ["VER-301", "VER-302", "VER-303"],
  "originalRefundOperationId": "REF-2001",
  "actions": [
    {
      "actionId": "ACT-01",
      "type": "RELEASE_CASE_HOLD",
      "holdId": "HOLD-FRC-6006",
      "expectedHoldVersion": 8
    }
  ],
  "financialDecision": "NO_ADDITIONAL_REFUND",
  "policyVersion": "fraud-resolution-v4",
  "makerPersonId": "PERSON-21",
  "approvalRef": "APR-301",
  "expiresAt": "2026-11-22T04:00:00Z"
}
```

This is an illustrative server-managed snapshot, not client-asserted attributes. `financialDecision` explicitly records creating no new refund; the original financial operation is tracked via `originalRefundOperationId`.

Plans must bind to tenant, case, objects, evidence, policy, and expiration. Changing the conclusion, target, amount, holds, or key evidence must create a new version and re-evaluate approvals.

Maker and approver identities come from authenticated context. If policy requires independence, one person using two accounts must not count as two people merely because of different `userId`s.

If no action is needed, the plan must still record `NO_ACTION_REQUIRED` with closing conditions. "No action due to insufficient evidence" and "no action because the request was already handled properly" are distinct outcomes that must stay separate.


## 6. Decision workflow and separation of duties

### 6.1. Triage and ownership assignment

At intake, determine scope, priority, ongoing impact, and owner. Duplicate alerts may merge into one case while preserving links to each source signal.

Claim or lease mechanisms reduce two people working on the same case simultaneously. They do not replace authorization, version checks, or concurrency controls at execution time. An investigator who opened the screen earlier has no right to overwrite a newer decision.

### 6.2. Investigating and testing alternative hypotheses

For a duplicate refund alert, consider:

| Hypothesis | Data to cross-check |
| --- | --- |
| Valid retry | Key, digest, caller, original operation, and timeout timestamp |
| Client intentionally issuing new commands | Distinct keys, payloads, client flow, and created operations |
| Detection pipeline double-counting | Source event IDs, consumer status, and processing logs |
| Request targeting wrong payment | Tenant relationship, requester, order, and payment |
| Abnormal administrative action | Audits of permission changes, approvals, or limit overrides |

Using different keys could be a client bug or deliberate behavior. It is a fact needing explanation, not proof of motive. Conclusions should stay bounded to substantiated facts—such as "detected over-limit request and blocked"—rather than adding unproven claims.

### 6.3. Impact-appropriate approvals

Policy may allow investigators to record low-risk conclusions independently, while requiring an independent approver for exception refunds, sensitive hold releases, asset clawbacks, or major privilege changes.

Specify:

- Who may propose and who may approve each action.
- Whether the approver has matching tenant and object scope.
- Whether person- or role-based independence is required.
- Whether decisions remain valid when permissions, evidence, or policies change.
- Whether actions stay within allowed limits and exception types.

OWASP recommends server-side transaction authorization, enforcing step order, and tying final checks to execution. If transaction data changes, prior authorization info must be re-handled appropriately. See [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html).

### 6.4. Missing evidence and handling deadlines

Place cases in a waiting state with an owner, missing items, and review milestone. For temporary measures, define expiration, who may extend them, and expiration or escalation conditions.

Never flip `INCONCLUSIVE` to `CONFIRMED_FRAUD` merely because the customer did not reply. Non-response may inform a specific operational policy decision, but must not erase conclusion uncertainty.

Similarly, breaching a handling deadline does not auto-close tasks or extend restrictions indefinitely. Require an escalation path and authoritative decision for unfinished work.

## 7. Case and action state machines

### 7.1. Case lifecycle

```mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> TRIAGED: Scope and owner assigned
    TRIAGED --> UNDER_REVIEW: Investigation started
    UNDER_REVIEW --> WAITING_FOR_EVIDENCE: Missing basis
    WAITING_FOR_EVIDENCE --> UNDER_REVIEW: New data arrived
    UNDER_REVIEW --> RESOLUTION_PROPOSED: Conclusion and plan finalized
    RESOLUTION_PROPOSED --> PENDING_APPROVAL: Independent approval needed
    RESOLUTION_PROPOSED --> APPROVED: Policy needs no separate approval
    PENDING_APPROVAL --> APPROVED: Exact version approved
    PENDING_APPROVAL --> UNDER_REVIEW: Revision requested
    APPROVED --> UNDER_REVIEW: Conditions or basis changed
    APPROVED --> RESOLVING: Passed final check gate
    RESOLVING --> OUTCOME_UNKNOWN: Impact unclear
    OUTCOME_UNKNOWN --> RESOLVING: Reconciled to continue
    RESOLVING --> ACTION_FAILED: Action failure confirmed
    ACTION_FAILED --> UNDER_REVIEW: Draft new plan
    RESOLVING --> RESOLVED: Completion criteria met
    RESOLVED --> REOPENED: Basis to reopen
    REOPENED --> UNDER_REVIEW: New investigation round
```

This diagram is an illustrative model. Duplicate-merging or team-transfer paths need separate rules and must never serve as shortcuts past mandatory work.

`APPROVED` only means the plan is eligible to be considered for execution. Current authorization, object data, and invariants must still be checked at execution time.

### 7.2. Per-action lifecycle

A case may contain multiple actions with different outcomes:

```text
PLANNED -> QUEUED -> RUNNING -> SUCCEEDED
                          -> FAILED_CONFIRMED
                          -> OUTCOME_UNKNOWN

PLANNED or QUEUED -> CANCELLED, if before commitment point
```

External actions may be uncancellable once sent. Workflows must define the commitment point and reconciliation method rather than letting a cancel button always report success.

A plan containing "lift hold, send notification, claw back promotion" must track each item's outcome. Never use a single `done` flag to mask an action whose outcome remains unknown.

### 7.3. Conditions to transition to RESOLVED

In this illustrative policy, criteria include:

- Conclusion, rationale, scope, and versions are finalized.
- Mandatory approvals are valid and bound to exact content.
- Mandatory actions have confirmed outcomes or were handed off via an authorized path with a clear owner.
- Case temporary measures were resolved or continued under an owned decision with a review date.
- Relevant financial operations are reconciled sufficiently for the closing conclusion and actions.
- Mandatory audits and required notification jobs are durably created.

If the system chooses to allow closing only when all mandatory actions finish, do not bypass this by flipping them to optional. If handoff is allowed, handed-off work status must remain visible and linked from the original case.

## 8. Executing plans while preserving invariants

### 8.1. Final checks at the point of impact

At execution, the server reads the finalized plan rather than trusting fresh parameters from the UI. Verify executor authorization, case version, evidence, decision, target objects, and current state.

For instance, proposing to release `HOLD-FRC-6006` does not permit releasing `HOLD-OTHER-88`. If the hold was modified or transferred to another workflow, re-evaluate instead of searching for a similar hold to mutate.

Investigation privileges do not automatically grant refund or account-lock permissions. Each sensitive action needs its own permissions and preconditions, even when invoked from a screen labeled "Resolve case."

### 8.2. Cause-scoped restriction model

An account may carry multiple concurrent restrictions:

```text
ACC-101
  HOLD-FRC-6006: created by case FRC-6006, awaiting retry explanation
  HOLD-OTHER-88: created by case FRC-6088, needs independent verification
```

When resolving `FRC-6006` as a false alert, lift only the hold within that decision's scope. Effective account restrictions are recomputed from remaining active causes. `HOLD-OTHER-88` can still keep the account restricted.

The design must store owner, restriction type, object, blocked action scope, and expiration criteria. A global `blocked=false` flag easily wipes out independent causes.

If multiple services manage restrictions, define aggregation rules and authoritative sources. Locking only the case table in one service does not prevent another service from adding a restriction concurrently.

### 8.3. Local transaction for lifting a hold

The Java-style pseudocode below illustrates the case where case data, holds, decisions, and reconciliation results reside within the same transaction scope. Methods represent design contracts, not copy-pasteable runnable Java.

```java
ResolutionRef resolveFalsePositive(ResolveCommand cmd, AnalystContext actor) {
    return tx.required(() -> {
        var fraudCase = cases.lockInTenant(actor.tenantId(), cmd.caseId());
        access.requireCurrentResolutionScope(actor, fraudCase);

        var slot = idempotency.lockOrCreate(
            actor.tenantId(), actor.id(), "RESOLVE_FRAUD_CASE", cmd.key());
        slot.requireSameDigest(canonicalDigest(cmd));
        if (slot.hasResolution()) {
            return resolutions.visibleReference(actor, slot.resolutionId());
        }

        fraudCase.requireVersion(cmd.caseVersion());
        fraudCase.requireState(APPROVED);
        var plan = fraudCase.frozenResolution(cmd.resolutionVersion());
        var decision = decisions.lockFor(plan);
        decision.requireValidUnusedAndBoundTo(plan, clock.instant());
        evidence.requireVerifiedCurrentSet(plan);
        policy.requireCurrentAuthorityAndAllowedActions(actor, plan);
        approvals.requireIndependentReviewWhenNeeded(plan, decision);
        refunds.requireReconciledOriginalOperation(plan.originalRefundRef());

        var restrictions = restrictionsRepo.lockAggregate(plan.accountId());
        var hold = restrictions.requireHoldOwnedByCase(
            plan.holdId(), fraudCase.id(), plan.expectedHoldVersion());
        var operation = operations.createUniqueFor(
            fraudCase.id(), plan.version(), plan.releaseActionId());

        hold.releaseFor(operation.id());
        restrictions.recomputeEffectiveRestrictions();
        decision.consumeFor(operation.id());
        var resolution = fraudCase.markResolvedFromCompletedLocalPlan(
            plan, operation, "NO_ADDITIONAL_REFUND");
        slot.attach(resolution.id());
        audit.appendResolution(actor, fraudCase, plan, operation);
        outbox.appendCaseResolved(resolution);
        return resolution.reference();
    });
}
```

Requirements to realize in implementation:

- Account and hold queries remain scoped by tenant and case relation; an account ID is not access permission.
- Locking the restriction aggregate works only if all paths adding, lifting, and computing restrictions follow the same protocol.
- Mutable permissions, decisions, and evidence sets must participate in appropriate concurrency control; if held in external services, a local transaction cannot lock them.
- Operations have database-enforced unique constraints, not merely `exists()` checks before inserting.
- The completion marker verifies all mandatory plan actions; this example has only one local action and creates no additional refund.
- Business writes, idempotency, mandatory audits, and outbox entries in this example commit or roll back atomically.
- Rejections must be logged via a mechanism surviving business rollbacks, with appropriate minimal details.

On deadlocks or version conflicts, retries must re-read and re-check preconditions. Never blindly replay stale values assuming the plan stays valid.

### 8.4. Multi-layer deduplication

| Layer | Illustrative constraint | Purpose |
| --- | --- | --- |
| API request | Key scoped by tenant, subject, and action; bound to digest | Return old result for identical retries |
| Resolution action | Unique by case, plan version, and actionId | Different keys do not recreate the same action |
| Monetary or value operation | Business ID at execution service | Multiple cases do not duplicate the same impact |
| Integration events | Event ID and valid state transitions | Repeated callbacks or messages do not re-apply effects |

Two different cases can involve the same payment. Case-level uniqueness alone does not prevent double refunds; the payment service must enforce payment-wide invariants and reconcile related operations.

Same idempotency key with changed conclusion, version, or target must raise a conflict. Before returning cached results, verify the caller still has read permission at the current time.

## 9. External actions, timeouts, and reconciliation

### 9.1. Persist intent first, track outcomes afterward

For actions calling providers or external services, a local transaction may persist the operation, consume the decision per contract, transition the case to `RESOLVING`, and write an outbox entry. Workers execute post-commit.

Define the commitment point: whether the decision durably authorized the operation or the worker must re-verify before acting. Revocation, expiration, and cancellation rules must match that choice. An `approved=true` field in a message is insufficient to skip required checks.

An outbox does not guarantee external systems execute once. Use stable operation IDs and receiver-side idempotency where supported, matching the integration's TTL and parameter-matching rules.

### 9.2. Timeout does not prove non-impact

After sending a request, any of these can occur:

- Receiver never executed and did not respond.
- Receiver executed, but the response was lost.
- Receiver is still processing and will send a result later.

Therefore, keep the operation in `OUTCOME_UNKNOWN` and reconcile using the old ID. Never create a new operation just to get a faster response. An action is confirmed failed only with basis matching the integration protocol, accounting for late results.

If funds are reserved, keep them properly counted in invariants until defined release criteria are met. Cases must never release reservations arbitrarily simply because an investigator chose a conclusion.

### 9.3. Duplicate or out-of-order callbacks

Verify callback provenance, tenant–object–operation relationships, and state transition validity. Replayed events must not credit/debit funds or lift restrictions a second time.

Do not assume the last-arriving event holds the truest state. A stale late callback must not revert a confirmed-succeeded operation back to processing. Conflicting outcomes must be reconciled and logged as history, never overwritten to clear dashboard alerts.

## 10. Revisions, reopening, and merging cases

### 10.1. Reopening with new basis

Reopen when substantial new evidence emerges, reconciliation conflicts arise, authorized staff spot errors, or users submit info warranting re-evaluation.

Record the reopening reason, actor, prior conclusion, and new version. Never delete old decisions. Already succeeded operations remain historical facts; reopening a case does not erase them or authorize re-running them.

If compensating changes are needed, create a new justified action with its own expected state and authority. For example, accidentally lifting a restriction is not fixed by editing history as if it was never lifted.

### 10.2. Merging duplicates must preserve relations and accountability

A duplicate case may link to a primary case instead of duplicating investigations. However, verify:

- Exactly where the two cases overlap and where they differ.
- How evidence, ownership, and pending tasks transfer.
- Which case owns holds, and whether ownership transfers explicitly.
- Whether financial operations or clawbacks could be double-counted or re-executed.
- Whether users in each scope are authorized to view the primary case.

Merging does not automatically confirm two subjects are the same person, nor lift all holds on the secondary case. Cross-tenant cases require dedicated cross-tenant investigation permissions; never open access merely because data is related.

### 10.3. Transfers still require tracking

If work moves to payments, account security, or dispute teams, record the receiving unit, linked case ID, work scope, deadline, and feedback criteria. "Transferred" does not mean external measures are complete.

With `INCONCLUSIVE`, an investigation round may close per policy while keeping the indeterminate label and clear decisions for temporary measures. Never default to extending restrictions indefinitely or turning the user into a confirmed fraudster.


## 11. Notifications, reconsiderations, and legitimate user experience

### 11.1. Notifications grounded in confirmed facts

Notifications must reflect confirmed reality. If a hold-release command was only just queued to another system, do not tell the user their account is already fully restored.

In the retry false-alert example, notify that the request was checked, the original refund has an outcome, and this case created no extra refund. If the account remains restricted for another issue, wording must not imply all restrictions were lifted.

Notifications should explain outcome scope, pending items, next response milestones, and how to submit more info properly. Never disclose other users' data, auth secrets, or rule details aiding detection evasion.

### 11.2. Reconsideration requests

A reconsideration flow may accept supplemental evidence, check conclusions, and route to another reviewer per policy. Such requests must link to the prior case and decision, never acting as an automatic unblock command.

Avoid letting repeated reconsideration requests bypass limits or trigger extra payouts. Requests may group into one workflow while preserving new content, receipt timestamps, and responsible owners.

If reconsideration is denied, log the policy reason. A customer disagreeing is not by itself sufficient signal to confirm fraud.

### 11.3. Proportionate and verifiable measures

A false-alert finding should trigger reviewing consequences created by that alert: holds, status scores, pending queues, and prior notices. Adjust only consequences within the justified scope.

For unclear cases, policy must define appropriate temporary measures, deadlines, and review paths. Never ask users to share passwords, OTPs with staff, or system secrets to lift restrictions; verification must run through protected flows returning scoped outcomes.

## 12. Auditing and protecting case data

### 12.1. Trail required to reconstruct decisions

A useful audit chain includes:

| Group | Data to link |
| --- | --- |
| Signals | Alert, rule or model version, timestamp, and scope |
| Case | Case, tenant, objects, and versions |
| Investigation | Owner, hypotheses, verifications, and evidence-set version |
| Decision | Conclusion, reason code, plan, and policy version |
| Approval | Maker, approver, timestamp, scope, and validity |
| Impact | Action, operation, referenced idempotency record, before/after results |
| Follow-up | Transfers, notifications, review milestones, reopenings, and revisions |

OWASP recommends logging sufficient context—timestamp, subject, action, and outcome—and monitoring unusual business activities. Data from other trust boundaries requires checking provenance and trustworthiness. See [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html).

Audits should distinguish proposals from executions, and local commits from external outcomes. Events like `RESOLUTION_PROPOSED`, `RESOLUTION_APPROVED`, `ACTION_REQUESTED`, `ACTION_RECONCILED`, and `CASE_RESOLVED` have distinct meanings.

### 12.2. Preserving history and proper read access

Conclusion revisions must retain old versions, reasons, editors, and links to new info. Permissions to edit decisions, execute actions, and delete audit data should be separated so no one person can erase all their traces.

Viewing a case does not necessarily allow downloading all raw documents or exporting full case files. Enforce tenant-, object-, and field-level permissions alongside access trails for sensitive data.

Original documents should live in controlled storage; notes and logs store references or masked data where appropriate. Avoid copying full identity records, payment credentials, or secrets across systems merely for lookup convenience.

Retention, deletion, and investigation-hold timelines must be defined by the organization. Closing a case does not mean deleting all evidence; nor does it mean keeping everything forever.

### 12.3. Closed cases still require reconciliation

The system must remain able to look up related operations and decisions even after a case leaves active queues. Callbacks or new info arriving post-closure must attach to the right case and trigger re-evaluation paths when needed.

Never quietly mutate old conclusions so metrics match late outcomes. Revisions are separate accountable events that can impact feedback labels for detection systems.

## 13. Feedback to detection systems and measuring resolution effectiveness

### 13.1. Operational conclusions are not automatically standard training labels

A case may close as duplicate, transferred, timed out of a cycle, or lacking evidence. Those reasons are not "non-fraud" or "fraud" labels.

When sending outcomes to rule engines or analytics pipelines, define a label contract:

```text
case_id, resolution_version
label, label_scope, label_status
reason_code, evidence_set_version
reviewer_or_approver_ref
policy_version, decided_at
source_alert_refs, rule_or_model_version
supersedes_label_ref, if this is a revision
```

`label_scope` must specify whether the label applies to a request, transaction, behavior type, or time range. Concluding one retry alert was false does not prove all actions on that account are legitimate.

Receiving systems must handle revoked or superseded labels. Duplicate update events must not generate multiple confirmation votes for the same decision.

### 13.2. Avoiding self-reinforcing loops

If a model assigns a high score, the account is blocked, and that blocked state is fed back as proof the model was right, the system creates an unverified feedback loop.

Likewise, forcing every `INCONCLUSIVE` case into a fraud label for easier training strips feedback data of real uncertainty. Preserve indeterminate states and separate label-quality selection criteria.

Manual review data also suffers selection bias: usually only alerted or high-risk segments get investigated. Never extrapolate quality directly across all transactions from this subset without an appropriate evaluation design.

### 13.3. Metrics must state explicit denominators

| Metric | Meaning to define |
| --- | --- |
| Intake time | From alert generation/receipt to owner assignment |
| Conclusion time | From investigation start to finalized conclusion |
| Actual resolution time | Until completion criteria and reconciliation are satisfied |
| False-alert share in concluded set | Which cases are included, which labels count, and whether inconclusive cases are excluded |
| Reopening rate | Reopened cases over cases resolved within a defined period |
| Actions with unclear outcomes | Count and waiting age of operations, by source and impact type |
| Impact on legitimate users | Restrictions or wait times from alerts later determined false |
| Confirmed loss and recovery | Reconciled ledger entries or operations, with deduplication rules |

In binary evaluation with reference labels, false positive rate is typically `FP / (FP + TN)`, i.e., over truly non-fraudulent cases. The false-alert share among reviewed alerts has a different denominator and must not be conflated with FPR. If only partial investigation data exists, state limitations before using ratios to modify rules.

Case closure speed must be read alongside reopening rates, unresolved impacts, and conclusion quality. Optimizing daily closed cases by skipping reconciliation defeats business protection.

## 14. Testing workflow abuse scenarios

The table below specifies behaviors to test in an authorized environment. Inspect case state, decision, hold, operation, ledger, audit, and outbox.

| Scenario | Test setup | Expected outcome |
| --- | --- | --- |
| Cross-tenant resolution | Handler with only tenant A access calls tenant B case | Cannot read or mutate unauthorized data |
| Read-only access attempts action | Invoke refund or hold release from case screen | Blocked by action- and object-level authorization |
| Client-forged state | Send `approved=true` or terminal state | Server uses persisted state and decisions |
| Skip investigation or approval | Call execution from `NEW` or `PENDING_APPROVAL` | Produces no side effect |
| Prohibited self-approval | Maker uses a different account or role to approve | Policy independence check remains enforced |
| Modify plan post-approval | Change hold, amount, or conclusion | Old decision cannot be used |
| Revoked evidence | Revoke verification before execution | Dependent plan blocked or re-evaluated |
| Expired decision | Invoke after `expiresAt` | No new effect created from old decision |
| Revoked permissions | Narrow scope before execution | Enforces current permissions per contract |
| Concurrent edits by two analysts | Two decisions based on same case version | No silent overwrite; one must re-evaluate |
| Retry same key and content | Resolution response lost | Returns same resolution, does not re-run actions |
| Same key, different content | Change version or conclusion on retry | Reports conflict |
| Two keys, same action | Send concurrent executions | At most one effect for the same action |
| Two cases, same refund | Two plans propose refunding one payment | Payment service preserves invariants and cross-case deduplication |
| Release wrong hold | Case A references case B's hold | Blocked due to mismatched owner and scope |
| Independent hold remains | Release resolved case's hold | Other hold stays active; aggregate status remains accurate |
| Concurrent hold addition | One flow adds restriction while another lifts | Does not overwrite and lose the new cause |
| External action timeout | No response after dispatch | `OUTCOME_UNKNOWN`, reconciles old operation |
| Duplicate callback | Replay same event | Does not credit/debit funds or apply impact twice |
| Stale late callback | Send old status after terminal result | Does not reverse valid state transitions |
| Partial plan success | One action succeeds, one remains unclear | Case does not report full completion prematurely; tracks per-item outcomes |
| Failure before commit | Inject failure after lifting hold pre-commit | No released-hold state mismatched with case and decision |
| Reopen case | New evidence arrives after `RESOLVED` | Preserves old history, creates new round, does not replay succeeded operations |
| Merge cases with separate holds | Merge two related cases | Does not auto-release or reassign holds without explicit decision |
| Missing evidence deadline expired | User has not responded | Never auto-assigns `CONFIRMED_FRAUD`; follows policy routing |
| Indeterminate label | Close round with `INCONCLUSIVE` | Never forced into binary confirmed-fraud label |
| Duplicate label revision | Redeliver label replacement event | Receiver applies exact version without double-counting |
| Direct document access | Out-of-scope user supplies real evidenceId | Blocked with appropriate access audit |
| Premature notification | Worker just accepted action | Never claims impact already completed |

For race conditions, actively synchronize requests so they contend for the same version or record. Two successful responses may validly point to one idempotent outcome, so always check operation counts and real side effects.

Alongside blocked cases, include valid happy-path tests: well-evidenced, authorized, and approved cases resolve; actions complete once; retries return identical outcomes; unclear cases reconcile and resume; legitimate users have only case-scoped restrictions lifted.

## 15. End-to-end example: explaining a duplicate refund alert

### 15.1. Context

`PAY-7001` in `TENANT-A` captured 2,000,000 VND. Operation `REF-2001` requested refunding the full amount. The client timed out and resent the same idempotency key and payload. The refund service returned the same operation, yet the alert pipeline counted HTTP requests and opened `FRC-6006`.

The case created `HOLD-FRC-6006` to restrict certain operations during review. The account also carries `HOLD-OTHER-88` managed by an independent case.

In this example, monetary data uses the smallest configured minor unit for VND, where one unit equals one dong. Do not infer other currency conventions from this example.

### 15.2. Investigation and scoped conclusion

| Step | Fact or decision | Consequence |
| --- | --- | --- |
| 1. Cross-check requests | Same key, digest, caller, and payment | Grounded to treat as retries of one operation |
| 2. Reconcile operation | Provider and ledger confirm `REF-2001` refunded 2,000,000 VND | No new refund needed |
| 3. Inspect pipeline | Alert counted requests instead of unique effects | Explains false-alert source |
| 4. Finalize scope | `FALSE_POSITIVE` for retry alert of `FRC-6006` | Draws no conclusion for independent case |
| 5. Build plan | `NO_ADDITIONAL_REFUND`; lift only `HOLD-FRC-6006` | Preserves all other business conditions |
| 6. Approve and execute | Check permissions, versions, evidence, and hold | Single transactional hold-release operation |
| 7. Verify result | Case hold lifted, independent hold still active | Notifies user of exact recovery scope |
| 8. Complete | Persist audit, scoped feedback label, and rule-fix task | Case resolves once criteria are met |

Because all 2,000,000 VND were refunded, any further refund request must be blocked by invariants even while operators resolve the false alert. If `REF-2001`'s outcome were unclear at step 2, keep a reconciliation task and never default to creating a new refund.

### 15.3. When a different issue is uncovered

If checks reveal a request referenced a payment outside the caller's authorization, that is a separate fact to investigate. The system blocks the unauthorized request immediately via object-level authorization, while behavioral conclusions follow evidence and policy.

If two operations genuinely produced over-limit effects, investigate the invariant gap, confirm amounts, and plan remediation. Labeling a user does not replace fixing deduplication or properly restoring data.

### 15.4. Questions to answer before resolving

- To which alerts, actions, objects, and timeframe does the conclusion apply?
- Which evidence supports, which contradicts, and what remains unclear?
- Who is authorized to decide and execute each action; is an independent approver needed?
- Do case, evidence, plan, and policy versions still match?
- Does each action have a unique ID, confirmed outcome, or reconciliation path?
- Are restrictions or tasks from other cases preserved in their own scopes?
- Do reopenings, label feedback, and notifications preserve history with equal rigor?

A high-quality case resolution connects **signal → verified evidence → scoped conclusion → authorized action → reconciled outcome → follow-up accountability**. This chain must live in both data models and execution paths so investigation tools continue upholding the system's business rules.
