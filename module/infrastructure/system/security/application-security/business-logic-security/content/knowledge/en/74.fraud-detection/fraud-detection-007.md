# Fraud decision audit: tracing fraud prevention decisions

## 1. Objectives and scope

Fraud decision audit is the ability to trace a fraud prevention decision from the data known at evaluation time, through the policy or human decision-maker, to the action actually applied and the outcome observed afterward.

This lesson belongs to the **Fraud Detection** chapter of module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`. The scope covers protecting business rules against approval bypass, price tampering, unauthorized actions, and duplicate requests. Audits must link with business invariants, state machines, object-level authorization, transactions, and idempotency.

After this lesson, learners will be able to:

- Distinguish risk evaluation outputs from effective decisions and business side effects.
- Design decision records sufficient to explain data, versions, and rationale.
- Maintain links across automated decisions, manual reviews, overrides, and investigation outcomes.
- Handle stale decisions, resends, enforcement failures, and missing audit data.
- Reconstruct decisions within retained data limits without triggering real transactions.
- Test against hiding, tampering with, or abusing decision history.

Identifiers, deadlines, scores, and data structures in this lesson are illustrative designs. They are not universal fraud prevention policies or operational thresholds for all systems.

## 2. Introductory scenario: why was the refund request held?

A customer asks why their 700,000 VND refund request has not been processed. A support agent sees a line saying "risk score = 0.82" and a pending status. Later, a reviewer allows proceeding, yet the transaction still has not been sent.

Just two values—a score and a status—cannot answer the critical questions:

- Which data produced the 0.82 score, and what does it mean?
- Which policy chose to hold it, who deployed that policy, and when?
- Was payment data at evaluation time complete and fresh?
- Was the hold decision actually enforced or merely proposed?
- Did the person allowing it have authorization over the exact tenant, transaction, and amount?
- After clearing fraud checks, is the request still missing another business approval?

A good audit must explain the decision chain without guessing from current state. The same pending status could stem from fraud review, pending business approval, infrastructure errors, or external transaction reconciliation.

Audit scope must cover allow decisions, step-up verification requests, holds for review, denials, and fallback behaviors when the evaluator fails. Logging only denials misses cases the system let through that later caused issues.

## 3. Separating decision layers and outcomes

### 3.1. Layers that must be recorded separately

| Layer | Question answered | Example |
| --- | --- | --- |
| Authorization check | Is the actor permitted to request this action on this object? | Staff is authorized to handle cases in tenant A |
| Business invariant check | Is the action valid given current state, money, and approvals? | Never refund over limit; never skip approval steps |
| Risk evaluation | What risk level do observed data show? | Engine returns 0.82 with one stale feature |
| Handling decision | Which action does policy select from evaluation results? | `HOLD_FOR_REVIEW` |
| Decision enforcement | Did the target service apply the action yet? | Risk gate transitions to `REVIEW_REQUIRED` |
| Business effect | How did money or actual business state change? | No execution sent to the provider yet |
| Investigation outcome | What was learned after further review? | Insufficient fraud proof; discovered delayed data updates |

A low-risk decision does not automatically grant access or waive business approvals. Similarly, a reviewer may lift a risk hold yet still lack permission to alter prices or issue refunds beyond the permitted amount.

### 3.2. Actions must have clear semantics

An illustrative decision contract may use:

| Action | Meaning |
| --- | --- |
| `CLEAR_RISK_GATE` | Pass the risk check within the defined scope and timeframe |
| `HOLD_FOR_REVIEW` | Hold sensitive operation for an authorized human to review |
| `REQUIRE_STEP_UP` | Require completing a specific verification step before further evaluation |
| `DECLINE_OPERATION` | Decline operation per recorded policy |
| `DEFER` | Cannot conclude yet, e.g., because data or services are unavailable |

Avoid generic `ALLOW` if every service interprets it differently. If used, define clearly which layer it clears and which remaining conditions must still be checked.

In the refund example, `workflowState` and `riskDisposition` are two separate dimensions. A request may be in `PENDING_APPROVAL` while carrying risk disposition `CLEARED`. That state still does not allow transferring funds because business approval is incomplete.

## 4. Questions an audit record must answer

A decision record should answer eight groups of questions:

1. **Who and what:** requester, evaluated subject, executing service, tenant, command, and business object.
2. **When:** when data originated, became available, was evaluated, and took effect or expired.
3. **What was known:** features, sources, freshness, completeness, and evidence used at that moment.
4. **Which policy applied:** rule set, model if any, thresholds, precedence order, config, and deployment version.
5. **Why this action was chosen:** which rules took effect, structured reason codes, fallbacks, or exceptions used.
6. **What was enforced:** whether the target service accepted the decision, errored, expired, or rejected due to changed context.
7. **Who changed the decision:** reviewer, authority, evidence, approvals, and links to prior decisions.
8. **What was learned later:** transaction outcomes, investigations, appeals, or label revisions, with source and timestamp.

Control AU-3 in [NIST SP 800-53 Revision 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf) covers audit record content such as event type, timestamp, origin, source, outcome, and involved subjects. This lesson extends those fields into a dedicated contract for fraud prevention decisions.

A `decisionId` helps correlate records but does not replace content. If a record only points to mutable tables that can be overwritten, investigators can still lose essential historical data.

## 5. Designing data for an explainable decision

### 5.1. Key information groups

| Group | Illustrative fields or references | Requirement |
| --- | --- | --- |
| Identifiers | `decisionId`, `evaluationId`, `commandId`, `attemptId` | Distinguish evaluation, decision, invocation, and business command |
| Scope | Tenant, accountRef, paymentRef, amount, currency | Provenance and relationships verified by backend |
| Context | Command version, state, critical content digest | Detect stale decisions or misapplied targets |
| Input data | Feature snapshot, values, provenance, quality, availability time | Reflect what was known at decision time |
| Policy | Rule set, artifact digest, thresholds, config, precedence strategy | Preserve exact version executed |
| Engine | Evaluation type, build version, model artifact if any | Models are not required when rule-only |
| Rationale | Effective rules, reason codes, fallback paths | Separate matching conditions from the deciding rule |
| Outcome | Action, scope, expiration, obligations to fulfill | Never mix with transaction effects |
| Enforcement | Enforcement ID, before/after state, errors, and timestamp | Show whether the decision actually took effect |
| Review | Staff, grant, evidence, linked decisions | Trace accountability and object-level authority |

### 5.2. Feature snapshots must include timing and quality

A value like `refund_attempts_15m = 8` is not enough. One must know whether it counts attempts or commands, in which window, whether redeliveries were deduplicated, and whether data was complete.

Snapshots can embed required values directly or point to an immutable, versioned, access-controlled object with matching retention. Pointing only to a continuously updated feature store means tomorrow's read may differ from what was used today.

Useful timestamp fields include:

- `eventTime`: when the original event was recorded per source.
- `availableAt`: when the data actually became available for decision-making.
- `evaluatedAt`: when the engine evaluated.
- `recordedAt`: when the decision was durably persisted.
- `effectiveAt`: when the target service successfully enforced it.
- `validUntil`: validity limit if the decision type expires.

A feature may exist in historical reality yet not have reached the system at decision time. Never insert late-arriving data into an old snapshot and present it as if the system knew it beforehand.

### 5.3. Reasons must reflect the branch actually taken

If rule A outranks rule B, the audit must indicate which rule decided the final action. Listing every matching rule does not prove why the system chose to hold rather than challenge.

Reason codes should use a managed vocabulary, such as `REFUND_VELOCITY_REVIEW`, `FEATURE_STALE`, `MANUAL_REVIEW_REQUIRED`, or `ENGINE_TIMEOUT_FALLBACK`. Free-text descriptions can add context, but do not replace stable reason codes.

If a model is used, a score of 0.82 must accompany its scale definition. A 0–1 risk index does not mean 82% fraud probability. Post-hoc feature attributions or generated explanations do not prove actual causality either.

If a text-generation tool summarizes a case, the summary must cite persisted evidence. Never use post-hoc generated text as fake provenance for a reason the engine never used.

## 6. Example decision record and enforcement record

The example below illustrates a rule-only engine. The rule for stale payment data outranks the rule for submission velocity. No model or probability is inferred.

```json
{
  "schemaVersion": 1,
  "decisionId": "FD-701",
  "evaluationId": "FE-501",
  "decisionKind": "AUTOMATED",
  "tenantId": "TENANT-A",
  "subjectAccountRef": "ACCOUNT-61",
  "commandId": "RCMD-19",
  "commandVersion": 5,
  "paymentRef": "PAY-481",
  "requestedAmountMinor": 700000,
  "currency": "VND",
  "contextDigest": "SERVER_COMPUTED_CONTEXT_DIGEST",
  "evaluatedAt": "2026-11-22T10:00:00.120Z",
  "validUntil": "2026-11-22T10:05:00Z",
  "engine": {
    "type": "RULES",
    "buildVersion": "fraud-engine-12"
  },
  "policy": {
    "ruleSetVersion": "refund-risk-23",
    "artifactDigest": "POLICY_ARTIFACT_DIGEST",
    "priorityStrategy": "HIGHEST_PRIORITY_WINS"
  },
  "featureSnapshot": {
    "snapshotId": "FS-811",
    "featureDefinitionVersion": "refund-features-6",
    "values": {
      "refundCommandCount15m": 8,
      "paymentStatusAgeSeconds": 900
    },
    "quality": {
      "refundCommandCount15m": "AVAILABLE",
      "paymentStatusAgeSeconds": "STALE"
    },
    "availableAt": "2026-11-22T09:59:59.900Z"
  },
  "ruleResults": [
    {"ruleId": "RR-10", "matched": true, "selected": true},
    {"ruleId": "RR-20", "matched": true, "selected": false}
  ],
  "action": "HOLD_FOR_REVIEW",
  "reasonCodes": ["FEATURE_STALE", "MANUAL_REVIEW_REQUIRED"],
  "recordedBy": {
    "workloadId": "FRAUD-DECISION-SERVICE"
  },
  "correlationId": "CORR-401"
}
```

`refundCommandCount15m` counts distinct commands per feature definition, not broker messages received. The stale payment status is explicitly flagged; the system holds per data-quality policy without concluding fraud.

In this design, `validUntil` bounds when enforcement of the decision may begin. Once a hold action has been enforced, reaching expiration does not automatically lift the block; proceeding requires a new decision per policy. Other decision types must separately define the validity duration of permitted actions.

The enforcement record is a separate object:

```json
{
  "enforcementId": "ENF-901",
  "decisionId": "FD-701",
  "commandId": "RCMD-19",
  "status": "APPLIED",
  "riskDispositionBefore": "PENDING_EVALUATION",
  "riskDispositionAfter": "REVIEW_REQUIRED",
  "workflowState": "PENDING_APPROVAL",
  "commandVersionBefore": 5,
  "commandVersionAfter": 6,
  "effectiveAt": "2026-11-22T10:00:00.200Z",
  "financialExecutionId": null
}
```

This record proves the hold-for-review step was applied. It simultaneously shows no financial execution exists. If enforcement fails, emit a corresponding failure event; never mutate `APPLIED` to failed later and erase history.

[OPA Decision Logs](https://www.openpolicyagent.org/docs/management-decision-logs) provides a practical implementation example for decision IDs, policy version metadata, and redacting sensitive data before log export. The schema above is OPA-independent and designed for this lesson's business context.

## 7. Event chain and decision lifecycle

### 7.1. Recording history via append-only events

A typical chain might look like:

```text
fraud.evaluation.completed
    -> fraud.decision.recorded
    -> fraud.enforcement.applied
    -> fraud.review.recorded
    -> fraud.override.authorized
    -> fraud.decision.recorded (new decision)
    -> fraud.enforcement.applied
    -> fraud.outcome.observed
```

Events need not occur in the same service or transaction. Audits must store links, provenance, and status; never promise cross-chain atomicity merely because events share a correlation ID.

A new decision references the prior decision along with replacement rationale or scope changes. An append-only event confirming supersession can construct the current view while original historical records continue reflecting what the system decided at the time.

### 7.2. Enforcement state machine

```mermaid
stateDiagram-v2
    [*] --> RECORDED
    RECORDED --> APPLIED: Valid scope and preconditions
    RECORDED --> REJECTED_STALE_CONTEXT: Critical context changed
    RECORDED --> EXPIRED_UNUSED: Expired before enforcement
    RECORDED --> APPLY_FAILED: Enforcement error
    APPLY_FAILED --> APPLIED: Safe retry with valid conditions
    APPLY_FAILED --> REJECTED_STALE_CONTEXT: Conditions changed
    APPLY_FAILED --> EXPIRED_UNUSED: Expired
    APPLIED --> SUPERSEDED: Replacement decision applied
    APPLIED --> [*]
    SUPERSEDED --> [*]
    REJECTED_STALE_CONTEXT --> [*]
    EXPIRED_UNUSED --> [*]
```

This state is derived from enforcement events without overwriting immutable decision records. If the backend stores only a single "current decision" column, investigators struggle to see which enforcement failed or which decisions ever took effect.

Expiring unused must remain distinct from an effective decision being superseded. Behavior toward an existing block must be policy-defined; never auto-allow monetary actions simply because an old evaluation record expired.

## 8. Transactions, stale context, and enforcement points

### 8.1. Separating remote evaluation from short transactions

An illustrative three-phase workflow:

1. Build a context snapshot from authorized data and record relevant versions.
2. Call the engine, receive authenticated results, and store evaluation evidence at its source.
3. Open a short transaction to re-check context, persist the decision, enforce the risk gate, and write audit and outbox.

Never hold database locks while waiting on a remote engine. Upon return, verify critical mutable attributes such as amount, currency, recipient, tenant, command version, or approval status.

If the snapshot no longer matches, persist a "stale context, not enforced" outcome and re-evaluate per policy. Never apply a decision for 700,000 VND after the command changed to 900,000 VND.

Digests help compare content, but must be computed from a server-side canonical representation covering critical fields. Client-submitted digests do not replace authoritative data or object-relationship checks.

### 8.2. Java pseudocode for the enforcement point

The snippet below illustrates enforcing **risk disposition**, not creating a refund transaction. Types and repositories are pseudocode; locking, uniqueness, and outbox persistence require real implementations.

```java
ApplyReceipt applyDecision(
        RecordedEvaluation evaluation,
        TrustedServicePrincipal caller) {

    return transactions.required(() -> {
        RefundCommand command = repository.lockCommand(
                evaluation.commandId());
        authorization.requireDecisionApplyScope(caller, command);

        ApplyReceipt previous = enforcement.findReceipt(
                evaluation.decisionId());
        if (previous != null) {
            decisionRecords.requireSameEvaluation(evaluation);
            return previous;
        }

        decisionRecords.insertOrVerifySameEvaluation(evaluation);
        Instant now = clock.instant();
        ApplyPlan plan = decisionGate.plan(evaluation, command, now);

        if (!plan.applicable()) {
            ApplyReceipt rejected = enforcement.appendRejected(
                    evaluation, command, plan.reasonCode(), now);
            outbox.appendDecisionEnforcementRejected(rejected);
            return rejected;
        }

        // Only changes risk disposition; does not skip business approvals.
        command.applyRiskDisposition(plan.disposition());
        ApplyReceipt applied = enforcement.appendApplied(
                evaluation, command, now);
        outbox.appendDecisionEnforced(applied);
        return applied;
    });
}
```

`decisionGate.plan` must verify expiration, context version and digest, permitted actions, replacement constraints, and related conditions. `RecordedEvaluation` arrives over an authenticated channel; never construct it by trusting arbitrary fields in external requests.

Idempotency checks occur before post-apply version comparisons, because the first application may have incremented the command version. Resending the same decision returns the old receipt, whereas the same `decisionId` with different contents must be rejected.

If the transaction fails, the enforcement record and risk disposition change roll back together. The evaluation that already ran in the engine still needs its own audit source so it is not lost. Failures that cannot commit in that transaction must be logged via a separate error channel or journal per policy.

### 8.3. Cross-service guarantee limitations

Seeing `evaluation.completed` in the engine does not prove the business service enforced it. Conversely, the business service may have committed while the response to the caller was lost.

Reconcile using `evaluationId`, `decisionId`, and enforcement IDs to locate evaluations missing decisions, decisions missing enforcement outcomes, or successful enforcements with lost responses. Retries and reconciliation must rely on stable identifiers.

Immediately before any monetary action, the backend still verifies authorization, limits, approvals, and current state. Clearing the risk gate is not an indefinite license for every subsequent command version.

## 9. Idempotency and competing decisions

### 9.1. Deduplication units

| Scenario | Unit to keep stable | Audit behavior |
| --- | --- | --- |
| Broker redelivers same event | Producer and event ID | Create no extra logical event or inflate decision counters |
| Caller resends same decision | Decision ID and content digest | Return existing enforcement receipt |
| Re-evaluation with new data | New evaluation ID and decision ID | Reference prior decision or context |
| Reviewer revises conclusion | Review ID and new decision | Append history, retain old conclusion |
| Financial transaction retry | Command, obligation, and execution | Never treat retries as new refund decisions |

A resend must not count as a fresh engine evaluation. A valid re-evaluation must not be dropped because deduplication was scoped too broadly to account or payment.

If a consumer tracks processed events separately from updating derived state, crashes can drop or double-count records. Consumer design must keep processing markers and corresponding state updates consistent.

### 9.2. Two decisions for the same version

Suppose two engines simultaneously evaluate command version 5. One holds it; the other clears the risk gate. Never let accidental message arrival order decide the outcome.

Establish clear authority rules—for example, accepting evaluations only from the active orchestration, checking evaluation generation, and conditional versioned updates. Later-arriving decisions may be rejected for stale context or routed through an authorized replacement flow.

Relying solely on maximum timestamp is insufficient when clocks skew or inputs differ. Audits must record why one decision won and how the competing decision was discarded.

## 10. Manual review, overrides, and appeals

### 10.1. An override is an accountable decision

Reviewers need authorization scoped by tenant, case, action, and limits. Staff identity comes from the authenticated context, never from a self-declared `reviewerId` field.

An override record should contain:

- Affected decision, command, and reviewed version.
- Proposer, reviewer, and approver if policy requires independence.
- Reason code, inspected evidence, and when data became known.
- New action, scope, expiration, and remaining obligations.
- Grant or policy authorizing the privilege, plus actual enforcement result.

A note reading "VIP customer, let through" is not sufficient authorization or evidence. Exceptions require structured reasons and product-appropriate workflows.

### 10.2. Never erase history to represent revised conclusions

When reviewers confirm stale data caused a mistaken hold, create a new decision linked to the old one. Never edit the old snapshot to hold new data and pretend the system had the right conclusion all along.

If a data error is discovered in a record, append a correction event listing affected fields, verification source, and actor. Current views can display the revised conclusion while allowing authorized users to inspect history.

### 10.3. Appeals and separating public messaging

Appeal records must link to relevant decisions, supplemental evidence, handlers, and outcomes. A new conclusion does not automatically imply prior decisions lacked basis; inspect what data was available at each point in time.

Customer notifications should be rendered from an authorized public information layer using template versions or message references. Never send raw rules, thresholds, linked account details, or internal investigation notes.

If external messaging and internal decisions differ in granularity, audits should explain the mapping. Never send a notice claiming confirmed fraud when the case is merely pending review.

## 11. Reconstruction, replay, and re-evaluation

### 11.1. Three distinct activities

| Activity | Question | Data used |
| --- | --- | --- |
| Historical reconstruction | What did the system know and do? | Actual persisted records and snapshots |
| Historical recomputation | Do the old version and inputs reproduce the result? | Matching artifact, config, data, and runtime |
| What-if evaluation | How would a new policy decide on old data? | Old snapshots with new candidate evaluator version |

What-if results must use a separate namespace or record type and reference the original decision. They do not replace historical truth and must never dispatch commands to financial services.

### 11.2. Explicitly stating reproduction limits

Recomputation requires retaining rule or model artifacts, configs, feature definitions, snapshots, normalization logic, and engine versions. A version label is useful only if it uniquely resolves the exact executed artifact; store digests and protected artifact origins.

Digests prove content matches a trusted reference, not that the artifact is safe or approved. Deployment permissions and policy approval history must also remain traceable.

Not every system reproduces results bit-for-bit: randomness, environment dependencies, or changing external services may exist. Audits must document the level of reproducibility achieved and any missing components.

Once data expires past retention, remaining references and digests can check integrity but cannot restore input content. Reports must state this limitation clearly instead of promising full replay.

### 11.3. Avoiding future data leakage

An investigation finding or dispute arriving days later must only serve as a post-hoc outcome at the time it became known. Never treat it as a feature available in the initial decision.

When computing false positives or false negatives, document label provenance, lag, reviewed case scope, and definition versions. A disputed decision is not necessarily wrong; an undisputed decision is not necessarily right.

## 12. Protecting audits and limiting sensitive data

### 12.1. Separating routine data from restricted evidence

Divide into three tiers:

| Tier | Contents | Typical access |
| --- | --- | --- |
| Decision index | ID, action type, reason codes, timestamps, enforcement status | Support or ops within needed scope |
| Controlled snapshot | Features, quality, versions, normalized context | Authorized evaluation and investigation teams |
| Sensitive evidence | Supporting documents or raw data needed for investigation | Separate privileges, access logging, and retention |

Never write passwords, OTPs, access tokens, session cookies, secret keys, or raw payment credentials into decision records. Bound free-text fields and handle safely during persistence and display.

Pseudonymized references can still link to individuals or business relationships. They require proper access controls and lifecycles. A hash does not turn sensitive data into public data.

### 12.2. Separating write, read, and admin privileges

Someone authorized to review a transaction does not automatically have permission to delete decision history. Rule deployers should not be able to hide all traces of their deployments and enforcements.

AU-9 in [NIST SP 800-53 Revision 5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-53r5.pdf) addresses protecting audit information and tools from unauthorized access, modification, or deletion. Applied here, separate business operational privileges from evidence-store administration and monitor privileged audit actions.

Tenant searches, detail views, exports, and evidence accesses each require separate authorization checks. An unguessable ID does not replace object-level authorization. Sensitive queries or exports should emit usage trails.

### 12.3. Integrity and limitations of cryptographic mechanisms

Append-only storage, privilege-separated replicas, sequence numbers, and integrity verification may be used. An illustrative per-partition hash chain has the form:

```text
H_i = Hash(H_(i-1) || CanonicalEncode(event_i) || sequence_i)
```

If someone can alter all logs and verification values, they can recompute the entire chain. Detecting history rewrites or truncation therefore requires independently protected checkpoints, key management if signed, and sequence or count reconciliation.

Per-partition hash chains do not establish a global total order across all services. Record sequence scopes, timestamps, causal links, and reconciliation states appropriately.

An intact record proves content has not changed under the mechanism's guarantees. It does not prove features were accurate, rules were sound, or reviewers did not collude.

### 12.4. Retention and redaction

Retention policies must cover records, snapshots, artifacts, evidence, replicas, and exports. "Append-only" serves traceability within the retention window; expiration or authorized deletion still requires policy-compliant workflows.

When masking or purging sensitive data is required, record the operation and remaining reconstruction limits using permitted metadata. Never set snapshot retention shorter than audit needs without disclosing that explainability will degrade.

## 13. Handling audit failures and completeness reconciliation

### 13.1. Decisions when components fail

| Failure | Illustrative behavior |
| --- | --- |
| Cannot persist mandatory record at enforcement point | Do not commit risk disposition change in this illustrative architecture |
| Central audit collector down while local journal/outbox durable | Continue per policy, monitor backlog, and resync |
| Engine timeout | Emit fallback decision with appropriate reason code and policy version |
| Missing or stale feature | Record quality status and actual decision branch taken |
| Enforcement committed but response lost | Retry with same decision ID, return old receipt |
| Same decision ID received with different contents | Reject, log conflict, and investigate source |
| Manual review channel down | Preserve ownership and fallback escalation path; never fabricate an approval |

A system error must never be recorded as "confirmed fraud." If policy requires holding when unable to evaluate, reason codes must reflect the unevaluated state.

OWASP recommends testing logging failures, protecting sensitive data, and preventing log mechanisms from being abused to wrongly block users in the [Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html). For decision audits, this requires both failure policies and the ability to verify enforced actions.

### 13.2. Reconciling datasets

Reconcile after a defined propagation delay:

- Evaluation completed without a matching decision record.
- Decision recorded without an enforcement applied or rejected outcome.
- Risk disposition changed without an authoritative enforcement record.
- Override approved without a replacement decision applied.
- Financial execution accepted without a link to the mandatory risk decision for that version.
- Record references a snapshot, policy artifact, or evidence no longer accessible as promised.

Do not equate delayed data with permanent data loss. Reconciliation statuses should distinguish pending, overdue for action, and confirmed missing.

Decisions affecting users or money require complete auditing per defined criticality. Never silently sample records and report as if every decision were traceable. If auxiliary telemetry is sampled, explicitly document scope and limits.

## 14. End-to-end example: hold, review, and proceed

**T0 — Initial evaluation.** Engine emits `FD-701` for `RCMD-19` version 5. The stale payment data rule is selected, resulting in `HOLD_FOR_REVIEW`. Snapshot, rule set, and quality semantics are persisted.

**T1 — Enforcement.** The business service confirms matching context, records enforcement `ENF-901`, and moves risk disposition to `REVIEW_REQUIRED`. Workflow remains `PENDING_APPROVAL`. No financial execution occurs.

**T2 — Data updated.** Operations verifies fresh payment status. That data is recorded with its actual availability timestamp; T0's snapshot stays untouched.

**T3 — Review.** Staff authorized on tenant A creates a review with new evidence. Product policy requires an independent approver to lift holds in this case, so the approval record links to the review and current command version.

**T4 — New decision.** `FD-702` references `FD-701`, selecting `CLEAR_RISK_GATE` within the defined scope. After successful enforcement, history shows the prior decision was superseded. Redeliveries of T4's message create no extra decisions or enforcement effects.

**T5 — Business approval and execution.** The system still requires refund approval and checks refundable capacity. Only when eligible does it create an execution with proper idempotency and reservation. Provider outcomes are recorded separately.

If at T4 the amount or destination changed, a new decision must evaluate the new context. If at T5 the outbound call outcome is unclear, the audit records reconciliation-pending state; passing the risk gate is never called a successful refund.

When the customer asks why it was delayed, support can see the request was held for data quality, later cleared risk, and still awaits business approval. This enables an accurate answer without exposing detailed rules or another account's data.

## 15. Testing and operational checklist

Tests below use mock data in a controlled environment. Verify records, events, snapshots, reconstructed states, and actual business effects.

| Test scenario | Result to prove |
| --- | --- |
| Client self-claims high-privilege reviewer or workload | Audit identity and permissions still come from verified auth context |
| Querying another tenant's decision | Rejected at API and appropriate data layer; no evidence leaked |
| Amount changed post-evaluation pre-enforcement | Decision rejected for stale context or re-evaluated |
| Two competing decisions for the same version | Outcome follows authoritative rules, not random message order |
| Resending same decision ID with identical payload | Returns old receipt, does not increment enforcement count |
| Same decision ID with different action or snapshot | Rejects conflict and preserves evidence |
| Enforcement commit succeeds but response lost | Retry does not mutate risk disposition a second time |
| Transaction fails pre-commit | No fake applied status; evaluation remains traceable |
| Snapshot contains stale or missing feature | Record explicitly flags quality and corresponding decision branch |
| Engine timeout | Shows fallback rationale, never turns error into fraud verdict |
| Maker self-approves via another account of the same person | Independence rules remain enforced by appropriate identity |
| Review grant expires before enforcement | Backend rejects per designed validity boundary |
| Enforced hold decision expires past deadline | Does not auto-lift block if policy requires a new decision |
| New rule deployed during historical replay | Separates old-version recomputation from new-version what-if evaluation |
| Investigation data arrives days later | Does not become a feature assumed known at T0 |
| Partial audit modification or deletion | Reconciliation and verification detect tampering per designed guarantees |
| Snapshot expired past retention | Reports reconstruction limits without claiming full replay |
| Export contains tokens or unauthorized fields | Filtering and authorization prevent sensitive data egress |
| Risk decision clears without business approval | Creates no financial transaction violating workflow |

Checklist for investigating a case:

1. Identify the exact tenant, command, evaluation, decision, and enforcement.
2. Verify critical content and object versions at evaluation and enforcement time.
3. Read the persisted snapshot, data quality, and data availability timestamps.
4. Identify the exact artifact, rule, or model executed and why it was selected.
5. Reconcile the decision against enforcement status and any errors or retries.
6. Verify authority, evidence, and links for every review or override.
7. Separate financial outcomes, investigation findings, and later facts from initial inputs.
8. Record conclusions, evidence limits, and remediation actions via append-only events.

Metrics to monitor include rates of decisions missing snapshots or artifacts, age of unenforced decisions, enforcements rejected for stale context, ID conflicts, overrides lacking evidence, and time to reconcile audit gaps.

A useful audit record lets authorized personnel determine what the system knew, decided, and did, alongside what remains unverified. That capability supports fixing policies, detecting internal abuse, and handling errors while keeping an explainable business history.
