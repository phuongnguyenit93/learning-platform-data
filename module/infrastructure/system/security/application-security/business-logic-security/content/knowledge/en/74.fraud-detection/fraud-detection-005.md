# Fraud false positive handling — Handling false fraud alerts

## 1. Objectives and scope

A legitimate customer may make a high-value purchase on a new device, share a network with many others, or place multiple orders during a promotional campaign. These behaviors can resemble fraud signals and cause the system to hold the order for verification. If every alert resulted in permanent account suspension, the system would harm legitimate users and create pressure on support staff to bypass controls.

**False positive** in fraud detection refers to cases where the system predicts or flags fraud for an activity that is actually legitimate under the chosen definition and evaluation window. Handling false positives requires both reducing undue disruption to customers and preventing attackers from exploiting appeal flows to get blocks lifted.

This lesson belongs to module `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`, in the **Fraud Detection** chapter. The focus is on business invariants, state machines, object-level authorization, transactions, idempotency, and testing logic-abuse scenarios in false-alert handling flows.

After this lesson, you should be able to:

- Distinguish alerts, enforcement decisions, review outcomes, and confirmed fraud labels.
- Properly interpret false positive rate, precision, and customer impact.
- Design additional verification, review, appeal, and scoped hold-release flows.
- Prevent review decisions from being reused for modified transactions or duplicated by retries.
- Collect high-quality feedback to tune rules/models without re-learning faulty decisions.

Examples in this lesson use orders held before the next business execution step. States, limits, and durations are illustrative designs that must be adapted to real systems.

## 2. Distinguishing signals, decisions, and observed ground truth

An indicator such as a shared IP or a new device is merely a signal. It does not by itself prove an individual committed fraud.

| Concept | Meaning | What cannot be inferred automatically |
| --- | --- | --- |
| Risk signal | Data potentially related to risk | The subject is definitely fraudulent |
| Risk score | Ranking score or model estimate | A score of 0.9 always equals 90% fraud probability |
| Alert | Case meeting conditions requiring attention | Must be permanently rejected |
| Enforcement decision | Action chosen by the system: allow, verify, hold, or deny | The training label is right |
| Review outcome | Reviewer's judgment based on evidence available at that time | New information cannot emerge later |
| Observed outcome/label | Outcome with provenance, timestamp, and confidence level | Every case without a fraud report is legitimate |

A risk score carries probabilistic meaning only if properly calibrated and validated. Never surface probabilistic claims in the UI or cost logic merely because a model outputs a number between 0 and 1.

Also distinguish hard rules from risk evaluation:

- An order not belonging to the signed-in account is an object-level authorization issue.
- A refund exceeding the remaining refundable amount violates a business invariant.
- An order from a new device is a signal that may trigger additional verification.

Confirming an alert as a false positive does not make authorization, amount, state, approval, or deduplication conditions optional. Nor may a low risk score be used to bypass those conditions.

## 3. Measuring false positives with the right denominator

### 3.1. Illustrative confusion matrix

Suppose there are 10,000 activities with fully known final outcomes in a hypothetical example: 100 fraudulent activities and 9,900 legitimate activities. The detector alerts on 90 fraudulent activities and 198 legitimate activities.

| Actual outcome | Alerted | Not alerted | Total |
| --- | --- | --- | --- |
| Fraud | TP = 90 | FN = 10 | 100 |
| Legitimate | FP = 198 | TN = 9,702 | 9,900 |
| Total | 288 | 9,712 | 10,000 |

Metrics:

```text
False positive rate = FP / (FP + TN)
                    = 198 / 9,900 = 2%

Precision           = TP / (TP + FP)
                    = 90 / 288 = 31.25%

Recall              = TP / (TP + FN)
                    = 90 / 100 = 90%

False alert rate within alerted set
                    = FP / (TP + FP)
                    = 198 / 288 = 68.75%
```

A 2% false positive rate does not mean only 2% of alerts are wrong. When fraud is rare, the number of legitimate activities alerted can exceed the detected fraud count even when FPR looks low.

### 3.2. Choosing the unit of measurement and measured action

In the example above, "positive" means **alerted**, not yet blocked. A system might use the same alert to require verification in one cohort and hold for review in another.

Therefore, explicitly document:

- Whether the unit is business operation, order, account, or HTTP request.
- Whether detection quality or enforcement action impact is being measured.
- How long until outcomes are confirmed, from which source, and how many cases remain unknown.
- Which cohort, rule/model version, and handling policy applied.

Retries of the same operation should not be counted as multiple independent activities. Likewise, someone calling support three times about the same order does not create three separate false positives for order-level metrics.

In practice, not every activity has a reliable label. Cases without complaints or detected losses must be managed as inconclusive if they fail label criteria. Never force them all into `LEGITIMATE` just to make metrics look good.

## 4. Choosing responses by risk and disruption level

Effective false positive handling requires multiple options rather than only allowing or locking an entire account.

| Response | When potentially appropriate | Conditions to watch |
| --- | --- | --- |
| Allow and monitor | Low risk, controllable impact | Keep invariants and corresponding audits |
| Additional verification | Anomalies exist, but user has a reliable verification method | Bind challenge to the right subject and operation |
| Hold specific action for review | Judgment needed before a sensitive step | Enforce expiration, queue, and handling ownership |
| Partial restriction | Insufficient trust for high-risk actions | Clearly scope restricted capabilities and recovery conditions |
| Deny action | Strong evidence or mandatory conditions unmet | Provide appropriate reason and appeal path if policy allows |

Response scope must match the signal. One suspicious order does not automatically make all read-history endpoints dangerous for the account. Conversely, if there is evidence of account takeover, merely releasing an order without securing the account may be insufficient.

Successful verification increases confidence in one specific factor, such as control of a registered channel. It does not prove the transaction is fraud-free, that the customer owns every linked object, or that all approvals are complete.

Hold durations must tie into the business lifecycle: an order may lose inventory reservations, change price, or expire while awaiting review. Never hold indefinitely, and never default timeouts to allowing execution. Upon expiration, transition to an explicit outcome per policy, notify appropriately, and preserve traceability.

## 5. Invariants of the false-alert handling flow

| Code | Invariant | Scenario that must be blocked |
| --- | --- | --- |
| F1 | Only authorized subjects may view or appeal operations in their scope | Swapping `orderId` to request unblocking someone else's order |
| F2 | Review decision binds to the exact tenant, operation, and checked parameters | Reusing one order's decision to release many other orders |
| F3 | Clearing a risk hold never replaces mandatory business conditions | Shipping goods when payment is unconfirmed |
| F4 | Reviewer is authorized, decision is justified, and policy separation of duties holds | Staff creates an exception and approves it for a related transaction |
| F5 | Evidence, versions, and expiration remain valid at the release boundary | Using an old decision after amount or destination changed |
| F6 | Hold release takes effect at most once for the exact operation | Retries trigger duplicate business executions |
| F7 | Decision, state mutation, and mandatory audit commit atomically | Order released with no record of who decided |
| F8 | Exceptions have scope, expiration, and revocation conditions | One review turns into permanent check exemption |
| F9 | Feedback labels retain provenance and confidence level | Support decision treated immediately as ground truth for training |

Never store a blanket `isTrusted = true` flag that skips all checks for an account. If a trust mechanism is needed, define which signals get down-weighted, which action types qualify, the expiration, and which controls remain mandatory.

## 6. Designing verification, review, and appeal flows

### 6.1. Safe intake

User notifications should state which action is held, how to proceed, and processing expectations per policy. Give enough detail for remediation, such as needing additional verification or staff review. Never include full rule thresholds, internal features, or other users' data in notifications.

Appeal submission endpoints must authenticate the subject and check authorization on the exact operation. Knowing an order ID or possessing a forwarded link does not prove authority to request release. Separate permission to submit supplemental info from permission to record review verdicts.

Repeated submissions of the same appeal should be merged or deduplicated per operation/review round. Never grant exceptions merely because contact volume is high, nor let anti-spam controls strip legitimate customers of all recovery channels.

Any challenge must bind to the subject, operation, and critical parameters, with a nonce, expiration, and replay protection. Verification channels must be selected from trusted context. Letting a client enter a new phone number and immediately use it to verify an old transaction creates a worthless verification loop.

### 6.2. Collecting just-enough evidence

Reviewers should have access to relevant, authorized information:

- Order version, action type, value, and notable recent changes.
- Alert reason categories, rule/model versions, and evaluation timestamp.
- Additional verification results and evidence provenance, not verification secrets.
- Related review/exception history, including revoked or expired decisions.
- Exculpatory indicators and remaining unknown facts.

A shared IP or lack of purchase history should not be treated as self-sufficient proof. Likewise, a persuasive explanation does not replace evidence. Maintain consistent criteria for accepting, upholding restrictions, or escalating.

Do not collect maximum identity documents or personal data by default for every alert. Choose required info based on risk type and protect documents via appropriate channels. Reviewers do not need full payment details or tokens to confirm a challenge succeeded.

### 6.3. Review case lifecycle

An illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> OPEN
    OPEN --> IN_REVIEW: Reviewer claims case
    IN_REVIEW --> MORE_INFO_REQUIRED: Additional evidence needed
    MORE_INFO_REQUIRED --> IN_REVIEW: Valid new info received
    IN_REVIEW --> RELEASE_APPROVED: Conditional release approved
    IN_REVIEW --> RESTRICTION_UPHELD: Restriction upheld
    IN_REVIEW --> UNRESOLVED: Insufficient basis to conclude
    IN_REVIEW --> EXPIRED: Policy handling deadline expired
    MORE_INFO_REQUIRED --> EXPIRED: Supplemental info deadline expired
    RELEASE_APPROVED --> RELEASED: Re-verified and committed release
    RELEASE_APPROVED --> STALE: Object or context changed
    RELEASE_APPROVED --> EXPIRED: Decision expired
```

`RELEASE_APPROVED` only approves lifting a specific restriction if preconditions still hold. `RELEASED` confirms that restriction was lifted per contract; it does not mean payment was captured, the order shipped, or the account is exempt from future checks.

`UNRESOLVED` reflects insufficient evidence, not a fraud or legitimate label. Workflows must define escalation responsibility and remaining deadlines. `EXPIRED` likewise never defaults to allowance or fraud.

If a subsequent appeal arrives with new evidence, create a new review round or revision linked to prior history. Never overwrite prior decisions as if they never existed. Limit concurrent active reviews per operation/round per policy to prevent teams from issuing conflicting outcomes.

## 7. Binding decisions to the reviewed object and evidence

A release decision may contain:

```text
RiskReleaseDecision
  decisionId
  reviewCaseId
  reviewRevision
  tenantId
  operationId
  orderId
  expectedOrderVersion
  holdId
  expectedHoldVersion
  reviewedRiskContextVersion
  evidenceReferences
  policyVersion
  reviewerSubjectId
  outcome                 // RELEASE_APPROVED
  reasonCode
  decidedAt
  expiresAt
```

`reviewedRiskContextVersion` identifies the set of known risk info used at decision time, such as signal versions, prior decisions, or relevant account events. Define which events increment this version and force re-evaluation.

If the user changes amount, items, destination account, or other critical fields post-review, the old decision may no longer apply. Binding granularity depends on the operation, yet must be modeled explicitly—never rely on a single "confirmed by support" flag.

Risk context may ingest data asynchronously. Record evaluation timestamp, freshness, and scope of available data. Checking the version of known data does not prove the system already received every signal that might appear in the future.

A decision releases only the specific holds authorized. An order may still have payment, inventory, or other verification holds. Never call `clearAllHolds()` to resolve a single false alert.

Reviewers need sufficient scope over tenant, action type, and sensitivity. Major exceptions may require an independent second approver per policy. Support roles or case-read privileges do not automatically grant power to override every risk decision.

## 8. Releasing holds with transactions and idempotency

### 8.1. Processing pseudocode

The code below is Java-like pseudocode illustrating control boundaries, not directly compilable code:

```java
RiskReleaseReceipt releaseHold(Principal actor, ReleaseRiskHoldCommand cmd) {
    Tenant tenant = tenantAccess.requireAuthorizedTenant(actor, cmd.tenantId());
    validateRequest(cmd);

    return transaction.execute(() -> {
        // Lock in consistent protocol/order then re-read decision-critical data.
        LockedRiskContext ctx = riskLocks.loadAndLock(
            tenant.id(), cmd.reviewCaseId(), cmd.decisionId()
        );
        reviewPolicy.requireVisible(actor, ctx);

        CommandEntry command = idempotency.reserveOrLoad(
            tenant.id(), actor.id(), "RELEASE_RISK_HOLD", ctx.hold().id(),
            cmd.idempotencyKey(), canonicalFingerprint(cmd)
        );
        if (command.isCompleted()) {
            reviewPolicy.requireCanReadReceipt(actor, ctx, command);
            return command.savedReceipt();
        }

        reviewPolicy.requireCanRelease(actor, ctx);
        ctx.reviewCase().requireVersion(cmd.expectedReviewVersion());
        RiskReleaseDecision decision = ctx.decision();
        reviewPolicy.requireUsableDecision(ctx, decision, clock.instant());
        decision.requireOutcome(RELEASE_APPROVED);
        decision.requireExactOperationAndHold(ctx);

        ctx.order().requireVersion(decision.expectedOrderVersion());
        ctx.order().requireBusinessStateAllowsRiskRelease();
        ctx.hold().requireActiveVersion(decision.expectedHoldVersion());
        ctx.riskContext().requireVersion(decision.reviewedRiskContextVersion());
        riskPolicy.requireReleasableWithCurrentEvidence(ctx);

        ctx.hold().releaseBy(decision.id());
        holds.saveWithVersionCheck(ctx.hold());
        ctx.order().bumpVersionForRiskChange();
        orders.saveWithVersionCheck(ctx.order());
        ctx.reviewCase().markReleased(command.operationId());
        reviews.saveWithVersionCheck(ctx.reviewCase());

        AuditEvent event = auditFactory.riskHoldReleased(actor, ctx, command.operationId());
        auditRepository.append(event);
        outbox.append(event);
        RiskReleaseReceipt receipt = RiskReleaseReceipt.from(ctx, command.operationId());
        idempotency.complete(command, receipt);
        return receipt;
    });
}
```

Decisions and real objects are read server-side; never accept `falsePositive = true` or `allow = true` flags from the appellant and persist them directly. `requireUsableDecision` must verify scope, policy, expiration, revocation status, and reviewer requirements per chosen semantics.

Locking the case does not automatically prevent orders, holds, or risk contexts from mutating. Related update paths must follow the same locking/versioning protocol. If a new signal persisted before the release boundary, decisions based on the stale version must be re-checked instead of overwriting the new state.

If a signal arrives only after release, handle it via a fresh evaluation under current policy and business state. Never pretend a local transaction can lock unreceived info or undo external side effects that already occurred.

### 8.2. Conditional update example

The SQL below illustrates part of the transaction after locking context and checking relevant preconditions:

```sql
UPDATE order_risk_hold
SET state = 'RELEASED',
    release_decision_id = :approved_decision_id,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE tenant_id = :authorized_tenant_id
  AND id = :reviewed_hold_id
  AND order_id = :reviewed_order_id
  AND state = 'ACTIVE'
  AND version = :expected_hold_version
RETURNING id, order_id, state, version;
```

Updating zero rows indicates a conflict or state change needing handling; do not proceed to log a successful audit. This SQL does not replace checking the order, decision, and risk context within the same transaction.

Updating the hold, bumping the order version, transitioning the case, writing audit, outbox, and idempotency results must commit or roll back together. If mandatory audit fails to write, never let the restriction lift without its audit trail.

### 8.3. Retries and subsequent business steps

The same idempotency key and payload within published scope return the prior receipt if read permission still holds; the same key with a different payload must be rejected. If two different keys attempt to release the same hold, state/version checks must still prevent duplicate execution.

A release event may be replayed by the outbox. Consumers must deduplicate by event ID or business key and never apply effects twice. Do not infer exactly-once execution across all services merely by adding an outbox.

The next business step must verify its own preconditions: authorization, order state, payment, limits, inventory, or required approvals. Lifting a risk hold satisfies only one of those conditions.

If versions changed, never copy the new version and reuse the old decision for convenience. An authorized person or service must evaluate the new information and produce an appropriate decision.

## 9. Scoped exceptions and preventing support-channel abuse

Confirming a false alert may lead to releasing one hold, correcting a faulty signal, or granting a temporary exception. These are distinct actions requiring separate permissions and audits.

If exceptions are needed, model minimally:

```text
RiskException
  exceptionId
  tenantId
  subjectOrOperationId
  applicableActions
  affectedRuleIds
  maxAmountOrOtherLimits
  evidenceReference
  grantedBy
  grantedAt
  expiresAt
  revokedAt
  reasonCode
```

An exception for one rule does not disable other rules, strong new signals, or authorization controls. An exception for the current purchase does not unlock future higher-value transactions.

Behaviors that can abuse false positive workflows include resubmitting repeatedly until reaching a lenient reviewer, changing amounts after approval, borrowing a decision for another operation, or creating new accounts to evade review history. Control these via shared decision history, object-level authorization, reasonable limits, version bindings, and consistent escalation.

Never judge legitimacy by customer pressure, customer value, or requester job title. If a product offers tiered processing speed, prioritizing handling time must never implicitly waive business invariants.

If a primary verification channel is unavailable, provide an alternative with defined assurance. Failing to receive a code or promptly supply one document type may be an accessibility or technical issue; it does not automatically become a fraud label.

Exceptions should be reviewed upon new evidence of account takeover, subject changes, or out-of-scope behavior. Never propagate trust or suspicion indiscriminately to everyone sharing an IP, device, or address, as those links may not represent the same actor.

## 10. Feedback, labels, and tuning rules/models

### 10.1. Unblocking decisions are not complete ground truth

A reviewer's conclusion reflects evidence at review time. A label like `REVIEWED_LEGITIMATE` may be recorded with provenance and confidence, without turning it into an immutable final truth.

Separate:

| Data | Example | Purpose |
| --- | --- | --- |
| Decision outcome | `RELEASED_AFTER_REVIEW` | Explains how the system acted |
| Reviewer judgment | `LIKELY_LEGITIMATE`, `INSUFFICIENT_EVIDENCE` | Preserves attributed judgment at review time |
| Observed outcome | `CONFIRMED_FRAUD`, `CONFIRMED_LEGITIMATE`, `UNKNOWN` | Evaluates against business confirmation criteria |
| Label metadata | Source, timestamp, version, and confidence | Controls feedback data quality |

These names are illustrative conventions. Systems must define what constitutes sufficient confirmation; never assign `CONFIRMED_LEGITIMATE` simply because no fraud report arrived within a short window.

When new info alters a label, preserve version and revision provenance. Never silently mutate evaluation data so before-and-after reports stop reconciling. Customer-submitted info can supplement evidence, but must not enter trusted training pipelines directly as ground truth.

### 10.2. Avoiding bias from the appeal set

Appellants do not represent everyone blocked. Some give up, some do not know how to contact support, and some fraudsters actively exploit appeal channels.

Therefore:

- The release rate in reviewed cases is not the FPR across all legitimate activity.
- Lack of complaints does not prove a block decision was right.
- Lack of fraud reports on blocked transactions does not prove those transactions were legitimate.
- Evaluating only easily labeled cases can miss hard-to-verify groups or the most disrupted users.

Build independent evaluation sets, sample appropriately, and reconcile delayed outcomes under permitted access scopes. Publish label coverage, unknown portions, and inference limits. If metrics cover only the labeled subset, explicitly note that and potential selection bias.

### 10.3. Tuning by root cause

A surge in false alerts can come from ill-suited rules, legitimate behavioral shifts, bad input data, event lag, or misconfiguration. For example, an app release dropping device IDs can spike "new device" rates without any rise in fraud.

Before lowering thresholds or disabling rules, cross-check rule/model versions, data sources, rollout timestamps, and signal distributions. Fixing corrupted data is usually better than issuing permanent exceptions to all affected accounts.

Rule/model changes need versioning, evaluation criteria, and monitoring plans. Run shadow evaluations to observe projected outcomes, or bounded rollouts with defined stop conditions. Never relax mandatory invariants as an experiment to cut false positives.

Shadow data does not reveal full impact when new enforcement policies alter user or attacker behavior. Compare detection quality, enforcement impact, and observed outcomes over time.

## 11. Monitoring impact and auditing decisions

### 11.1. Metrics to track together

| Metric | Interpretation | Limitation to note |
| --- | --- | --- |
| Detector FPR | FP over total legitimate activity per chosen definition | Requires principled labels/estimates and clear coverage |
| Alert precision | True fraud within alerted set | Differs from share of customers impacted |
| Post-review overturn rate | Released cases over concluded reviewed cases in sample | Does not equal system-wide false positive rate |
| Legitimate disruption rate | Legitimate activities impacted by that action over total legitimate | Separate holds, challenges, and blocks |
| Handling time | Duration users face restrictions or wait for review | Track open cases too, not only completed ones |
| Drop-off and repeat contact | Experience impact and support workload | Many causes exist beyond fraud detection |
| Post-release confirmed loss/fraud | Observed outcomes after resolving alerts | Subject to lag and incomplete labels |
| Expired/out-of-scope exceptions | Exception governance quality | Low counts do not prove exceptions were right |

Never optimize overturn rate in isolation: low rates may mean overly strict reviews, while high rates may mean noisy detectors or a selectively sampled review set. Examine alongside trusted labels, losses, and legitimate-user impact.

Break down by rule version, action type, channel, value tier, and valid operational traits. Low-volume segments fluctuate sharply; report sample sizes and avoid concluding from single ratios. Segmentation must also respect data access rights and defined purposes.

The cost of false positives goes beyond lost orders: it includes hold delays, support effort, verification accessibility, and lost trust. False negative cost is more than a score either. When tuning policy, document assumptions and evidence for each cost type instead of picking one universal threshold for all actions.

### 11.2. Audit trails must enable reconstruction

An audit of a release decision should link:

- Executing actor, actual reviewer, and authorization/exception basis used.
- Tenant, operation, order, hold, decision, and case revision.
- Object version, risk context, and relevant rule/model and policy versions.
- Reason code, evidence references, expiration, and concrete outcome.
- Operation ID, event ID, and causal link to the next business step.

A release event only asserts the risk hold was lifted upon transaction commit. Payment capture, shipment, or refund are separate events with their own evidence. Never collapse everything into `success = true`.

Never log verification codes, tokens, secret payment credentials, or full customer documents in audits. Keep protected references and needed metadata. Search, detail views, and audit exports must enforce the same tenant/scope boundaries.

Also monitor pipeline failures: holds modified without required events, outbox backlogs, decisions used past expiration, and releases concentrated under one actor. A well-populated event does not prove the decision's substance was right; maintain reconciliation against evidence sources and business state.

## 12. Testing abuse and system failure scenarios

These scenarios guide testing for systems implementing false positive workflows. They verify both decision integrity and invariant preservation.

| Scenario | Result to verify |
| --- | --- |
| User swaps order/case ID to another account or tenant | Cannot view, appeal, or unblock unauthorized objects |
| Client sends `falsePositive = true`, reviewer ID, or override flag | Cannot fabricate review conclusions or release authority from claims |
| User changes contact channel and uses it as proof for an old transaction | Self-referential verification loop rejected per policy |
| Challenge expired, already consumed, or from another operation | Cannot be used to lift restrictions |
| Order amount, items, or destination changed post-review | Old decision does not apply to altered specs; requires re-evaluation |
| New risk signal persisted before release boundary | Stale version/context detected by concurrency protocol |
| Order cancelled or hold expired while awaiting review | Order cannot transition back into an invalid execution step |
| Review finds false alert while other holds remain | Only permitted hold is lifted; remaining conditions stay enforced |
| Two staff members decide or release concurrently | No silent overwrite; at most one valid transition per version |
| Timeout post-commit followed by retry with same key | Returns prior receipt if still authorized; no second execution |
| Two different keys try releasing the same hold | State machine/versioning prevents duplicate side effects |
| Audit/outbox fails before commit | Transaction rolls back; no release without mandatory trail |
| Consumer receives release event twice | Does not trigger duplicate downstream business execution |
| Exception expired or used outside action type/limits | Rejected and not applied |
| Resubmitting appeals across teams for a softer decision | History and review rounds linked; no independent overrides violating policy |
| No complaints or immature observation window | Never auto-labeled legitimate or fraud solely from missing data |
| Users/staff alter labels to manipulate training pipeline | Label permissions, provenance, and versions controlled |
| Device data corrupted after deployment | Root data cause identifiable, separated from fraud behavior shifts |
| Bulk APIs, workers, or secondary support endpoints touch same operation | Same invariants, permissions, and audits still apply |

Concurrency tests must create genuinely overlapping transactions, e.g., using barriers so two clients start from the same version. Sequential requests or mocked repositories cannot prove locking, uniqueness, or rollback behavior.

After each scenario, verify order state, hold, case, decision, versions, business effect counts, idempotency, audit, and outbox. For metrics, check denominators, units, unlabeled records, and retry deduplication.

Detector evaluation also needs easily confused legitimate examples—like new devices, shared IPs, or campaign traffic surges—alongside evidenced fraud examples. Do not test only that the "unblock" button hits the right API.

## 13. Design checklist

1. Clearly define whether "positive" means an alert or a block, and specify the business unit measured.
2. Separate signals, enforcement decisions, review judgments, and verified labels.
3. Provide tiered responses, handling deadlines, and recovery channels protected by object-level authorization.
4. Bind verifications and review decisions to the exact operation, parameters, evidence, and versions.
5. Lift holds while preserving other invariants, backed by transactions, idempotency, and audits.
6. Scope and time-limit exceptions; one review never becomes permanent check exemption.
7. Measure customer impact, review quality, and fraud outcomes with explicit label lag and coverage.
8. Version, test, and monitor rule/model changes and feedback data post-deployment.

False positive handling must provide a reliable recovery path for legitimate activity. That path must be guarded just as tightly as the detection flow itself, because an unblocking decision is also a business decision vulnerable to abuse.
