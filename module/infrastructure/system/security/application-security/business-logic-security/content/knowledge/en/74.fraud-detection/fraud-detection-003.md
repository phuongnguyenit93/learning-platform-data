# Fraud decision confidence — Confidence of fraud prevention decisions

## 1. Objectives and scope

In the **Fraud Detection** chapter, *fraud decision confidence* is the degree of justification for using a fraud evaluation result for a specific action: allowing to proceed, requiring additional verification, holding for review, or denying.

A system may return a very high risk score while relying on stale data, missing signals, or a model never evaluated on the current customer cohort. Conversely, a low risk score does not grant permission to skip approvals, refund beyond limits, or re-execute the same transaction.

This lesson focuses on how to build and use decision confidence in business logic security. After this lesson, learners will be able to:

- Distinguish risk score, calibrated probability, evidence quality, and confidence to act.
- Assess the impact of base fraud rates, false positives, and false negatives.
- Design appropriate responses when data is missing, models are out of scope, or results are uncertain.
- Bind decisions to the right customer, object, amount, state, and request revision.
- Keep transactions, idempotency, and object-level authorization independent of scoring outcomes.
- Monitor effectiveness using labels with clear provenance, lag handling, and evaluation scope.

Systems in this lesson may use rules, machine learning models, or both. Decision correctness depends on the entire chain from signal collection to execution, not just the scoring algorithm.

## 2. Four concepts easily conflated

| Concept | Question answered | Limitation to understand |
| --- | --- | --- |
| Risk score | How high or low is this request ranked by the scorer? | Scale does not inherently carry probability semantics |
| Calibrated fraud probability | On suitable data, do predictions roughly match observed fraud rates? | Does not guarantee the outcome for any individual request |
| Evidence quality | Are signals trustworthy, fresh enough, complete, and for the right object? | Multiple signals may stem from a single faulty source |
| Confidence to act | Given available evidence and error bounds, which action does policy allow? | Also depends on impact, authorization, invariants, and recoverability |

### 2.1. A score of 90/100 is not a 90% probability

A rule engine might sum points:

```text
New device:                +20
Many requests per minute:  +40
Anomalous network address: +30
Total:                      90
```

The number 90 is merely a sum under illustrative rules. To interpret it as a probability requires a mapping method evaluated on appropriate data.

Even an API field named `fraudProbability` is not enough to prove probability quality. One must know how fraud labels are defined, which outcome window is predicted, which cohort the model applies to, and whether calibration remains valid.

### 2.2. A high score does not mean certainty

A model can predict close to 1 when encountering an unseen request type or a malformed input field. Extreme output values do not inherently reflect model knowledge.

Distinguish uncertainty caused by inherently ambiguous signals from epistemic uncertainty caused by sparse data or out-of-distribution cohorts. Not every model provides reliable estimates for both.

If the system uses a `HIGH_CONFIDENCE` label, define the criteria using verifiable evidence. Never assign that label solely via `score > 0.9`.

### 2.3. A well-defined result structure

Instead of returning an undefined `confidence` number, store:

```text
riskScore:                 ranking value per scorer version
estimatedFraudProbability: may be null if lacking basis for interpretation
evidenceStatus:            SUFFICIENT / LIMITED / UNUSABLE
calibrationStatus:         SUPPORTED / STALE / UNSUPPORTED
cohortSupport:             SUPPORTED / UNKNOWN
recommendedAction:         ALLOW / STEP_UP / REVIEW / DENY / NO_DECISION
reasonCodes:               internal reason codes
evaluatedAt:               evaluation timestamp
validUntil:                expiration per policy
modelVersion:              model or rule set version
policyVersion:             action policy version
contextFingerprint:        binding to evaluated context
```

This is an illustrative model, not a mandatory standard. The goal is to keep quantities with different meanings separate. Leave probability explicitly missing when unavailable; never substitute 0.

## 3. End-to-end scenario: a misjudged refund request

Suppose a customer is entitled to request a 4,000,000 VND refund to the original payment method. The backend confirmed the request belongs to the right account and lies within the valid refund limit.

The app hits a network error and resends the same intent multiple times. The signal pipeline counts every HTTP request as a "refund attempt", even though all share the same business request and idempotency key.

Result:

```text
Risk score: 0.92
Reason: rapidly rising request count
Feature source: un-deduplicated HTTP request counter
Calibration scope: not evaluated for this retry pattern
```

If the system concludes "92% certain fraud" and locks the account, it turns a measurement bug into a high-impact decision.

A more justified approach:

1. Properly identify the business intent, separating network retries from new behavior.
2. Mark velocity features as unreliable in this case.
3. Re-evaluate with valid data or switch to a policy-defined fallback response.
4. Keep authorization, state, approval, and refund-limit checks intact.
5. Ensure that despite multiple requests and evaluations, only one business execution is created.

If the customer changes the destination to an account prohibited by business rules, the request must be blocked by that rule even if the risk score is 0. Model confidence cannot fix an inherently invalid request.

## 4. Evidence quality underpins decisions

### 4.1. Checking provenance, target object, and timing

| Aspect | Verification question | Example distortion |
| --- | --- | --- |
| Source | Who generated the data; can the client tamper with it? | Client sends `trustedDevice=true` and server trusts it directly |
| Object linkage | Do signals belong to the right tenant, account, and transaction? | Pulling history of an account sharing the same display email |
| Freshness | What point in time does the data reflect? | Stale risk list treated as current |
| Completeness | Which fields are missing, and why? | Device service times out and gets encoded as "good device" |
| Event ordering | Was data known at decision time or only revealed later? | Using future dispute results to evaluate past decisions |
| Uniqueness | Was one action counted multiple times? | Broker redelivery inflating counters |
| Support scope | Was the scorer evaluated on this transaction type? | Using a purchase model for manual refunds |

Every critical signal should carry provenance and timestamp. *Event time* can differ from *processing time*. When computing "operations in 10 minutes", specify which timestamp is used, how late events are handled, and what clock skew is tolerated.

Client-provided data can be useful as a signal assessed with appropriate trust. It should never become authoritative fact merely because it sits inside JSON or gets re-signed by the backend upon receipt.

### 4.2. Multiple signs are not necessarily independent evidence

A new IP, a new IP country, and a large geographic jump can all be derived from a single network change. Multiplying their weight threefold as three independent sources can make the system overconfident.

A shared IP may belong to an enterprise, ISP, or household. Multiple accounts appearing on the same IP is a signal needing context, insufficient by itself to assert one person controls them all.

When combining rules or probabilities from multiple sources, do not arbitrarily add, multiply, or average them and call the result a calibrated probability. Use a combination method evaluated on data with similar correlations.

### 4.3. Missing data must have distinct states

Distinguish at least:

```text
Value equals 0
No events within a fully observed window
Data could not be collected
Data source is currently failing
Data not applicable to this request type
```

Collapsing all of these into 0 can let an abuser receive a low risk score simply by making a signal source unresponsive.

The system must also monitor whether missing data spikes by tenant, app version, or device group. A deployment bug can degrade decision reliability across an entire transaction segment.

## 5. Base fraud rate and what an alert means

A rule catching most fraud can still generate many false alerts when fraud is rare.

Consider a hypothetical dataset with sufficiently reliable labels:

```text
Total requests:                          10,000
Actual fraudulent requests:                 100
Actual legitimate requests:               9,900

True Positives (TP):                         90
False Negatives (FN):                        10
False Positives (FP):                       495
True Negatives (TN):                      9,405
```

Metrics:

```text
Recall    = TP / (TP + FN) = 90 / 100 = 90%
FPR       = FP / (FP + TN) = 495 / 9,900 = 5%
Precision = TP / (TP + FP) = 90 / 585 ≈ 15.4%
```

Thus, an alert in this example does not mean "90% chance of fraud." The 90% figure describes the detection rate among fraudulent cases; only about 15.4% of alerts are actual fraud in this sample.

Formulas and definitions for precision, recall, and false positive rate are covered in [Google Machine Learning Crash Course — Classification metrics](https://developers.google.com/machine-learning/crash-course/classification/accuracy-precision-recall).

When the base fraud rate changes, precision can shift even if recall and FPR stay nearly constant. Consequently, performance on an artificially balanced test set must not be treated directly as the alert precision on live traffic.

For imbalanced data, standalone accuracy is misleading. Inspect precision, recall, false positive rate, loss value, and performance at the actual operating threshold. Precision–recall curves must also be interpreted alongside the evaluation dataset's base fraud rate.

## 6. Probability calibration and measurement certainty

### 6.1. What does calibration answer?

If predictions around 0.8 are valid and well calibrated, the observed fraud rate among that prediction group should be close to 80% on representative labeled data. This is a property of the prediction group, not a guarantee for a single transaction.

This can be checked with a *reliability diagram*, comparing mean predicted probability against observed fraud rate across bins. See [scikit-learn — Probability calibration](https://scikit-learn.org/stable/modules/calibration.html).

The hypothetical table below illustrates a poorly calibrated model:

| Prediction bin | Labeled count | Mean predicted probability | Observed fraud rate |
| --- | --- | --- | --- |
| 0.00–0.10 | 800 | 0.04 | 0.03 |
| 0.40–0.60 | 200 | 0.50 | 0.22 |
| 0.80–1.00 | 100 | 0.90 | 0.56 |

The top bin averages a 90% prediction yet observes only 56% fraud. On this illustrative sample, do not display the output as a trustworthy probability for automated decisions.

The model may still rank the last group higher risk than the first. **Ranking ability** and **probability accuracy** are two distinct properties.

### 6.2. Sample size and scope affect conclusions

Two cohorts both have a 90% accuracy rate, yet one has 10 cases and the other has 1,000. They do not provide equal amounts of evidence.

When reporting rates, include sample size, time range, transaction cohort, and label maturity. Appropriate statistical confidence intervals can express rate uncertainty over the target population.

A confidence interval for a cohort's true rate is not "this customer's fraud probability interval." If data contains correlated transactions from the same account or attack campaign, independence assumptions may fail; uncertainty estimation must account for that structure.

Also inspect business-critical segments: operation type, transaction value, account age, market served, and payment source. Strong system-wide metrics can hide a low-sample or poorly calibrated segment.

### 6.3. Evaluating outside training data

Training, calibration tuning, and final evaluation datasets must have clear boundaries. Do not repeatedly tune thresholds on the same test set and keep treating the result as an independent evaluation.

For fraud, time-based splitting is often vital because behavior evolves. Also assess leakage risks across linked accounts, devices, or transaction groups depending on deployment goals.

Features at decision time must use only information available then. Later investigation outcomes or disputes can serve as labels, but must never leak backward into past decision inputs.

If training oversamples fraud above the real base rate, recalibrate or re-evaluate probability meaning on the real serving distribution. Probabilities from an artificially balanced set do not transfer directly to live traffic.

### 6.4. Do not rely on a single metric for everything

Brier score and log loss evaluate probabilistic prediction quality. Because they combine multiple components, a better overall value does not by itself prove better calibration. The [scikit-learn calibration documentation](https://scikit-learn.org/stable/modules/calibration.html) notes this limitation.

Beyond aggregate scores, inspect calibration curves, per-bin sample counts, label quality, ranking performance, and decision effectiveness at the operating threshold. Binned calibration error metrics also depend on binning choices; reporting a small summary number can mask sparse high-risk regions.

## 7. From risk evaluation to business action

### 7.1. Mandatory rules are always checked separately

Three sequential questions apply:

```text
1. Is the request valid regarding authorization, state, and invariants?
2. Is fraud evidence sufficient in this context?
3. Which action is allowed under risk policy?
```

Conditions such as object authorization, cumulative refunds within limits, required approvals, and deduplication must remain independent of models. An `ALLOW` result from the fraud system only clears the risk gate; it does not mean a refund has already been granted.

For unauthorized actions or hard-rule violations, the backend rejects without needing a model to prove malicious intent. "The request is unauthorized" and "this person is confirmed fraudulent" are two distinct conclusions.

### 7.2. Choosing responses by evidence and impact

| Condition | Potentially appropriate response | What must be preserved |
| --- | --- | --- |
| Authorization or mandatory invariant violation | `DENY` | Never let risk scores override |
| Low risk, complete evidence, evaluated scope | `ALLOW` per policy | Re-verify business conditions at execution |
| Additional evidence needed and safely collectible | `STEP_UP` | Bind verification to the exact intent |
| High risk but insufficient basis for automated denial | `REVIEW` or hold request pending | Set deadline and handling owner |
| Strong evidence, policy permits automated denial | `DENY` | Store justification and proper review path |
| Missing data, out of scope, or evaluation error | `NO_DECISION` and fallback response | Never turn missing values into 0 probability |

These responses are design examples. No single numeric threshold fits every action. Permanently banning an account, delaying a refund, and requiring extra verification carry different impacts, requiring different evidence standards and decision authorities.

### 7.3. Misclassification costs help explain thresholds

In a simplified allow-or-deny model:

```text
p       = properly evaluated fraud probability
C_FN    = cost of allowing a fraudulent request
C_FP    = cost of blocking a legitimate request

ExpectedLoss(ALLOW) = p × C_FN
ExpectedLoss(DENY)  = (1 − p) × C_FP

Prefer DENY when:
p > C_FP / (C_FP + C_FN)
```

This formula assumes zero cost for both correct outcomes, that blocking prevents 100% of loss, and that costs are expressed in the same unit. It is an explanatory model, not a ready-to-deploy threshold.

For example, assuming `C_FN = 1,000,000` and `C_FP = 100,000`, the model threshold is roughly 9.1%. In practice, support costs, customer harm, recoverable amounts, probability error, and options like verification or manual review also apply.

Never plug an uncalibrated risk score into this formula as a probability. Never equate requested refund amount to total expected loss when actual workflows involve recoveries, fees, or broader impacts.

### 7.4. Review team capacity is also a constraint

If policy routes 10,000 cases per day to a team able to process only 1,000, `REVIEW` becomes stagnation rather than control.

Define priorities, deadlines, escalation paths, and overload responses. Prioritize by impact and value of additional information. Never auto-release all cases to `ALLOW` upon timeout.

High-value, out-of-scope, or inconsistent-data cases may require higher-privilege reviewers. Reviewer authority remains bounded by business invariants.

## 8. Outcome labels and feedback loops

### 8.1. System decisions are not ground truth

A blocked transaction does not automatically earn a "fraud" label. An allowed transaction does not automatically earn a "legitimate" label.

An illustrative label model:

```text
CONFIRMED_FRAUD       Evidence meets the fraud definition
CONFIRMED_LEGITIMATE  Legitimate evidence meets product criteria
UNKNOWN               Insufficient data or observation time
DISPUTED              Conflicting conclusions needing resolution
```

Store label provenance, timestamp, evidence, criteria version, and mutability after investigation. A complaint or chargeback can be an important outcome signal, though not every case equals fraud under the system's definition.

### 8.2. Respecting label maturity lag

Today's decision may only reveal its outcome days later or after a billing cycle. Evaluating too early and treating "no report yet" as legitimate makes the system report inflated performance.

Each product must define observation windows and label maturity criteria. When reporting by decision week, separate provisional figures from mature figures with sufficient follow-up time.

Never mix mature data from an old model with immature data from a new model to conclude the new model performs better.

### 8.3. Controlling bias caused by the system's own actions

Reviewed cases are rarely chosen randomly. Blocked transactions may never produce payment outcomes to observe. Thus, the fraud rate in reviewed cases does not directly represent all traffic.

Reviewers can also be anchored by displayed risk scores. If every decision agreeing with the model becomes ground truth, the feedback loop reinforces initial errors.

Record case selection policies, applied actions, and independent evidence sources. Controlled random auditing within safe bounds may be used; never let unauthorized or invariant-violating requests through just to collect labels.

## 9. Binding decisions to the exact context

### 9.1. A decision is not a reusable token

A valid result for refunding 400,000 VND must not apply to refunding 4,000,000 VND. Account A's result must not apply to Account B, even on the same device.

A context fingerprint may bind:

```text
tenantId
actorId and relevant business subject
operationType
requestId and requestRevision
orderId / paymentId
amountMinor and currency
destinationRef
riskRelevantStateVersion
featureSnapshotId
modelVersion
policyVersion
evaluatedAt and validUntil
```

Snapshots and fingerprints are generated server-side from trusted data. If decisions cross services, protect the issuer and verify full scope, contents, and validity at the executor. A `decisionId` or valid signature alone is insufficient if object checks are skipped.

### 9.2. Expiration does not replace change detection

A decision valid for 60 seconds still becomes unusable if the amount or destination changed. Conversely, changing an unrelated descriptive field need not invalidate it if policy defines that field as risk-irrelevant.

Explicitly define which fields are decision-relevant. When they change, re-evaluate or transition to pending; never take an old decision and update its fingerprint to match new data.

Do not extend expiration on retries. Retries of the same intent reuse the still-valid outcome; a new evaluation receives its own identity and evidence.

### 9.3. Connection loss must never become implicit allowance

When the fraud service times out, distinguish:

- No usable evaluation exists yet.
- Evaluation completed, but the response was lost.
- Querying an already existing decision.
- An old decision exists, but no longer fits the context.

Fallback responses may hold the request pending, require verification, or apply an approved bounded policy for that specific operation type. Every option must be pre-declared, scoped, and monitored.

For irreversible or high-impact actions, lacking a qualified decision generally requires blocking execution until resolved. For other actions, an organization may accept a capped fallback mode; that mode still preserves authorization, state machines, cumulative limits, and idempotency.

## 10. Backend flow preserving invariants

### 10.1. Separating evaluation from irreversible effects

An illustrative architecture:

```mermaid
flowchart TD
    A[Business request] --> B[Verify identity, authorization, and validity]
    B -->|Mandatory rule violated| D[Reject request]
    B -->|Eligible for evaluation| C[Freeze context and collect signals]
    C --> E[Evaluate risk and evidence quality]
    E --> F[Policy selects action]
    F -->|Insufficient basis or error| P[Hold or use approved fallback]
    F -->|STEP_UP| S[Additional verification bound to request]
    F -->|REVIEW| R[Manual check within privilege scope]
    F -->|DENY| D
    S --> N[Create linked evidence or new decision]
    R --> N
    N --> F
    F -->|ALLOW| G[Transaction re-checks and commits execution]
    G -->|Conditions changed| P
    G -->|Valid| O[Single execution and outbox]
```

A successful `STEP_UP` only adds relevant evidence. A valid OTP does not prove all actions are legitimate, verify another person's intent, or allow swapping the target object.

Review cannot override every rule either. A reviewer may clear the risk gate within granted authority; the refund workflow still verifies approvals, state, and limits.

Each new decision must link to the prior one, preserving history and rationale. Never overwrite a `REVIEW` row to `ALLOW` in the database while erasing the actor and evidence.

### 10.2. Java pseudocode for the allowed execution path

This example focuses on the step after the system obtains a usable allow decision. Transaction, repository, and policy functions are pseudocode illustrating control boundaries, not directly runnable code.

```java
ExecutionReceipt commitAllowedRefund(
        Actor actor,
        RequestId requestId,
        long expectedRevision,
        DecisionId decisionId) {

    return transactions.required(() -> {
        var request = requests.lockForTenant(
                actor.tenantId(), requestId);

        authorization.requireCanRefund(actor, request);
        request.requireRevision(expectedRevision);

        var executionKey = ExecutionKey.forRequest(
                request.tenantId(), request.id(), request.revision());

        var existing = executions.findByKey(executionKey);
        if (existing.isPresent()) {
            return ExecutionReceipt.from(existing.get());
        }

        request.requireReadyForExecution();

        // Decision is loaded and verified from a trusted server source.
        var decision = decisions.requireEffectiveFor(request, decisionId);
        decision.requireSameContext(request.riskRelevantSnapshot());
        decision.requireUsableAt(clock.instant());

        riskPolicy.requireAllowWithSufficientEvidence(
                decision, request);

        approvals.requireCurrentBusinessApprovals(request);

        var ledger = refundLedgers.lockForPayment(
                request.tenantId(), request.paymentId());

        ledger.requireValidDestination(request);
        ledger.requireRefundCapacity(request.amount());

        var execution = executions.createUnique(
                executionKey, decision.id(), request.snapshot());

        ledger.reserve(execution.id(), request.amount());
        outbox.addUnique(new RefundRequested(execution.id()));
        request.markExecutionCommitted(execution.id());
        audit.recordRiskAndExecution(actor, request, decision, execution);

        return ExecutionReceipt.from(execution);
    });
}
```

A low risk score never bypasses `requireCanRefund`, `requireCurrentBusinessApprovals`, or `requireRefundCapacity`. A decision also never creates a second execution for a request that already has one.

Locking the request protects the intent's state; locking or atomic updates on the ledger protect total amounts across different requests. A unique constraint on execution preserves business identity across alternative call paths or retries.

A transaction preserves atomicity only for data within its scope. Signals or permissions in external services require explicit freshness and versioning contracts; calling a check inside a transaction does not lock external data.

### 10.3. Outbox and idempotency protect external side effects

Within the same transaction, the system creates the execution, reserves funds, writes state, and appends to the outbox. After commit, the execution service uses the stable execution ID to call the provider.

The outbox may replay events. Therefore, deduplicate on the receiver side and use provider idempotency if available. A new HTTP key or a fresh scoring call must not create a second execution for the same intent.

If it is unclear whether the provider processed the request, keep an indeterminate outcome state and reconcile. Never release reservations or refund again merely because the fraud system returns `ALLOW` on a fresh evaluation.

Fraud assessment confidence and execution outcome certainty are two separate pieces of information:

```text
Fraud assessment:  How was the request evaluated?
Execution result:  Did the external side effect occur?
```

A high-confidence assessment never resolves the ambiguity of a lost payment response.

## 11. Manual review and decision explainability

Reviewers need sufficient data to evaluate, including:

- Operation type, tenant, account, amount, and related objects.
- Signals with provenance, freshness, and missing fields.
- Defined risk score; display probability only when supported.
- Model version, policy version, and relevant evaluation scope.
- Reason for review escalation, decision history, and verified results.
- Reviewer authority limits and permitted next steps.

If a model returns 0.92 yet calibration is unsupported for that cohort, the UI must surface that limitation. A bar reading "92% certain fraud" can mislead reviewers into false certainty.

Reason codes like `NEW_DEVICE` or `HIGH_REQUEST_VELOCITY` trace contributions to the decision. They are not independent proof of fraud and do not prove causality.

For high-impact decisions, policy may require dual control (a second reviewer). Override privileges must be bounded by action, amount, and scope; record the rationale and viewed data rather than granting a permanent bypass flag.

External notifications should inform users of status and how to submit info via verified channels. Avoid exposing detailed thresholds, models, or other users' data that could help probe bypasses. System protection must still rely on execution controls, not solely on keeping thresholds secret.

## 12. Monitoring confidence post-deployment

### 12.1. Monitoring each layer separately

| Monitoring layer | Metrics or evidence | Interpretation |
| --- | --- | --- |
| Input data | Missing rates, latency, duplicate events, mislinked objects | Shows how evidence quality is changing |
| Scoring output | Score distributions and cohort support levels | Shifts warrant investigation, do not prove rising fraud |
| Probability predictions | Calibration plots, sample counts, Brier/log loss | Requires mature labels and clear scope |
| Detection | Precision, recall, FPR, performance at live threshold | Never mix different thresholds or selection sets |
| Decisions | Rates of allow, step-up, review, deny, and overrides | Reflects system behavior, not ground truth |
| Business outcomes | Confirmed losses, impact on legitimate requests, wait times | Needs clear denominators and observation windows |
| Execution | Duplicate executions, stuck reservations, indeterminate outcomes | Reflects transaction correctness |

Loss rates require clear denominators, such as confirmed fraud amount divided by transaction volume in the same cohort and period. "Total blocked amount" does not equal prevented loss, as some blocked requests may be legitimate or would not have caused loss.

NIST AI RMF emphasizes measuring validity and reliability in context of use, along with ongoing system monitoring. This supports evaluating the entire operational process rather than a single test score. See [NIST AI RMF 1.0](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf).

### 12.2. Distinguishing types of change

- **Data drift:** input distributions shift, e.g., new devices or payment methods.
- **Base rate shift:** the proportion of fraud in traffic changes.
- **Concept drift:** the relationship between signals and outcomes changes.
- **Pipeline bug:** schema, timezone, deduplication, or object-joining bugs.
- **Policy change:** same scores trigger different actions due to updated thresholds or responses.

A spike in scores could reflect a real attack, a legitimate promo campaign, or a counting bug. Cross-check signals and outcomes before concluding.

Monitoring cohorts with distinct service conditions separately helps spot false-block harm or missing data concentrated in one segment. Collecting and using attributes for analysis must follow authorized data scopes and defined purposes.

### 12.3. Traceable change rollouts

New versions can run in observation mode before affecting decisions, then roll out within controlled scopes. Mandatory invariants remain enforced in every mode.

Attach model version, feature schema version, and policy version to decisions. When outcomes degrade, separate scoring bugs, signal bugs, and policy bugs before choosing a fix.

Rollbacks must never reopen completed executions or skip checks for pending requests. A re-evaluated request must still preserve business intent identity, history, and current execution preconditions.

## 13. Logic attack test matrix

These scenarios must be verified when implementing the system. For denied or held paths, verify no unauthorized financial impact occurs.

| Scenario | Test condition | Expected result |
| --- | --- | --- |
| Client self-declares low risk | Send `riskScore=0`, `trusted=true`, or forged decision ID | Backend does not treat it as an authoritative decision |
| Wrong authorization despite low score | User acts on another person's order | Rejected by object-level authorization |
| Limit exceeded despite allow | Refund proposal exceeds remaining refundable amount | No execution created even if risk decision allows |
| Missing data | Device source errors or returns empty | Recorded as missing state; never converted to good evidence |
| Malformed score schema | Out-of-range value, invalid type, or unsupported model version | Never used as probability; handled as error per policy |
| Retries inflate velocity | Multiple requests for the same intent replayed | Deduplicated per defined semantics; not counted as multiple intents |
| Late-arriving events | Event time in past received later | Applies correct window and lateness rules |
| Cross-tenant signals | Features from another customer attached | Rejected or isolated; excluded from evaluation |
| Decision reuse | Use request A's result for request B | Binding mismatch; does not execute |
| Amount or destination changed | Modify data after evaluation | Old evaluation no longer usable per binding scope |
| Expired decision | Use result at and after expiration | Consistent server-time check enforced |
| Model lacks new cohort support | New refund type not yet evaluated | Never flagged high confidence merely due to extreme score |
| Evaluator timeout | Response lost before or after decision saved | No implicit allow; controlled lookup or fallback |
| Review queue overloaded | SLA exceeded or capacity overwhelmed | Defined response applied; never auto-releases everything |
| Unauthorized override | Staff exceeds limit or acts outside tenant | Rejected; audit preserves actual actor |
| Re-evaluation after execution | Already executed intent gets re-scored | Returns existing outcome; no extra refund issued |
| Indeterminate payment outcome | Provider received request but response lost | Preserves limit protections and reconciles; new score does not issue new command |
| Fake or premature labels | Blocked status or lack of complaints treated as ground truth | Never automatically treated as confirmed labels |
| Replayed outcome callbacks | Same evidence received multiple times | Does not multiply label counts or loss totals |
| Model rollback | Model/policy switched while requests are pending | Preserves clear versions, history, and execution bindings |

Decision quality testing and execution safety testing serve different goals. Calibration tests do not prove transactions prevent double refunds; passing an idempotency test does not prove a model predicts well.

## 14. Mistakes to avoid when interpreting confidence

**Naming a score "probability" and assuming it is calibrated.** Field names do not create statistical proof or applicability scope.

**Using a cohort's confidence interval to conclude about an individual.** Both quantities answer different questions; keep the subject of each statement clear.

**Counting agreeing sources as independent evidence.** Signals can be correlated or share a single faulty upstream.

**Treating "no fraud detected" as "proven legitimate".** Labels may still be missing, immature, or unobserved.

**Using the decision itself as ground truth.** Being blocked or reviewed reflects policy choices, not inherent transaction nature.

**Letting scores override business rules.** Low scores never grant access, expand limits, or revive invalidated approvals.

**Assuming a new decision permits re-executing an old intent.** Assessments change over time; execution identity must remain unique.

**Over-trusting models and neglecting people and operations.** Corrupted data, novel signals, conflicting labels, and indeterminate outcomes require properly authorized human handlers.

A trustworthy fraud decision states what evidence is used, what limitations remain, which action policy permits, and which constraints the backend still enforces. Keeping these layers distinct enables the system to respond to risk while preserving business authorization, state machines, transactions, and idempotency.
