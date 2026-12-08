# Business rule incident detection

## 1. Objectives and scope

An order can transition to a paid state even without evidence of payment capture. A refund request can exceed the limit after two workers process it concurrently. A user can submit properly formatted data that affects an unauthorized object. These operations may receive a successful HTTP response, throw no exceptions, and cause no system slowdown.

**Business rule incident detection** is the process of observing evidence to recognize that behavior or state has deviated from the business and security contract. The units to protect are monetary amounts, permissions, states, limits, or the obligations of an operation—not merely process liveness or API response codes.

This lesson belongs to the Incident Response chapter of the `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY` module. It connects business invariants, state machines, object-level authorization, transactions, and idempotency to generating detection signals, verifying incidents, and handing them off. Examples include approval bypass, price tampering, unauthorized operations, and duplicate requests.

After this lesson, you will be able to:

- Translate business rules into detection conditions with clear scope and evidence.
- Distinguish between blocked attempts, anomalous behavior, and unauthorized effects that have already occurred.
- Select sufficiently reliable data sources and handle duplicate deliveries and event stream latency.
- Design actionable alerts that can be investigated without exposing unnecessary data.
- Test detectors using invariant-breaking scenarios and legitimate control cases.

## 2. How detection differs from prevention

Preventive controls decide whether an operation is permitted to produce an effect. For example, a service checks object-level permissions on an order, verifies the approval version, and reserves the refund limit within a transaction before writing changes.

A detector inspects what was requested, what was decided, or what actually occurred. It helps uncover missed code paths, misconfigurations, race conditions, privilege abuse, or consequences not covered by preventive controls.

| Observation layer | Question | Example |
| --- | --- | --- |
| Request | What did the caller attempt to do? | Submitting a price lower than the confirmed quote |
| Decision | Based on what did the system allow or deny? | Allowing a refund under policy version V7 |
| Committed effect | What changed durably? | Creating two refund effects for the same logical operation |
| Reconciliation | Does data across boundaries match? | The provider confirmed a refund, but the internal ledger has not recorded it |

A rejected request is evidence of an attempt, not evidence that damage has occurred. Seeing no suspicious requests does not prove safety either: erroneous effects can originate from workers, integrations, admin tools, or direct data modifications.

Do not use post-incident alerts to replace authorization checks and transactions on the primary processing path. A detector with a few minutes of latency cannot automatically recall shipped goods or already-viewed data.

## 3. Turning invariants into detection conditions

An invariant must specify the target object, scope, applicability conditions, and evaluation timing. The statement "do not allow over-refunding" is insufficient because it does not address currency, holds/reservations, operations with unknown outcomes, or partial/multi-installment payments.

For example, for a single payment and a single currency:

```text
R = total succeeded refunds
H = total limit currently reserved for active refund operations
C = captured amount eligible for refund under policy

R + H <= C
```

Each operation contributes only once according to its current state. When transitioning from reserved to succeeded, the same amount must not appear simultaneously in both R and H. An external operation with an unknown outcome must retain appropriate exposure under policy; a timeout does not by itself prove the funds were not refunded.

| Code | Invariant | Signals to check | Minimum evidence |
| --- | --- | --- | --- |
| BR-01 | Fulfill an order only after payment conditions are met | Order fulfillment occurs without valid capture | Order, collection period, capture evidence, and applicable policy |
| BR-02 | Protected operations must have valid approval | State transition lacking approval for the right version | Transition history, content revision, and approval |
| BR-03 | Accepted price must be backed by server-side authority | Finalized price deviates from quote or allowed discount | Quote, pricing version, amount breakdown, and discount decision |
| BR-04 | A principal only acts on objects within its permissions | Effect on a resource outside granted scope | Authenticated identity and authorization basis at operation time |
| BR-05 | One operation identity produces only the allowed number of effects | Multiple effects for the same logical operation | Operation ID, bound content, and committed effects |
| BR-06 | Total refund obligation does not exceed refundable capacity | R + H exceeds C | State of each operation, amount, currency, and capture data |

The codes are illustrative conventions, not a standard specification. Real-world rules require versioning and an owner responsible for interpreting the policy.

Do not assume every order has a single capture, every refund requires dual approval, or every cross-tenant action is unauthorized. Multi-installment payments, valid delegations, and shared operational accounts must be modeled in the contract rather than left as implicit exceptions.

A detection specification should fully answer:

1. Which invariant is being checked, and at what scope?
2. Which event or scan schedule triggers evaluation?
3. Which sources confirm the facts being used?
4. When is the data complete enough to draw a conclusion?
5. Which outcomes represent a violation, legitimate behavior, or insufficient evidence?
6. Who receives, verifies, and decides on protective actions?

## 4. Evidence sources and trust boundaries

### 4.1. Do not treat caller-supplied claims as truth

Fields such as `tenantId`, `actorRole`, `approvedBy`, `price`, or `paymentStatus` in a request body are merely untrusted inputs unless bound to a trusted source.

Detection sources should be able to link:

- Authenticated principal to a session or service account.
- Actual target resource to its owning organization and data version.
- Authorization decision to a policy, delegation, or specifically granted exception.
- Price to a server-side quote and discount rules.
- Payment to a transaction identifier from a verified source.
- State changes to a committed transaction or version.

A webhook named `PaymentSucceeded` does not by itself prove payment was captured. You must verify the sender, the verification boundary, and whether the payment reference actually maps to the target object.

### 4.2. Collect from committed effects

A log entry stating "starting refund" does not prove the refund succeeded. An "approved" log written before a transaction may still exist even if the transaction rolls back.

When business data and the outbox reside in the same database, change events can be recorded in the same transaction and published after commit. The detector must still tolerate duplicate deliveries, delays, and replays; a single outbox row does not guarantee end-to-end exactly-once delivery.

If reconciliation with an external system is needed, there must be a confirmation source at that boundary. An internal database commit does not prove the provider produced an effect, nor does it undo an external effect when an internal transaction rolls back.

### 4.3. Preserve state transitions

Current state can mask an invalid transition that was later reverted. For example, an order moves from `PENDING_APPROVAL` to `FULFILLING`, triggers a shipment instruction, and is later set back to its previous state.

Transition history or durable events help uncover this path. Snapshots remain useful for aggregate invariants, but they must be combined with transition evidence and related effects.

Write and modification permissions on evidence must also be restricted. If an account can alter data and delete all corresponding trails, finding zero alerts carries very low evidentiary value.

## 5. Event contracts for detection

Illustrative event for a committed change:

```json
{
  "eventId": "evt-refund-42",
  "eventType": "RefundOperationStateCommitted",
  "schemaVersion": 1,
  "source": "refund-service",
  "occurredAt": "2026-01-15T09:00:00Z",
  "tenantId": "tenant-A",
  "aggregateType": "Payment",
  "aggregateId": "pay-17",
  "aggregateVersion": 108,
  "operationId": "refund-op-42",
  "actorId": "service-refund-worker",
  "authorizationDecisionId": "decision-93",
  "policyVersion": "refund-policy-v7",
  "beforeState": "RESERVED",
  "afterState": "SUCCEEDED",
  "amountMinor": 400000,
  "currency": "VND",
  "correlationId": "flow-61"
}
```

This is an illustrative model, not a mandatory protocol. The `source` field is only trustworthy when bound to the emitter's identity via an integration mechanism; carrying a service's name does not authenticate it.

Key points to align on:

- Event ID identifies the event within the scope of an authenticated source; keep it stable when redelivering the same event.
- Operation ID identifies the business operation, distinct from an HTTP call or broker delivery attempt.
- Aggregate version represents ordering only within the target object per the contract, not a global system clock.
- `OccurredAt` represents the business timestamp according to the source; the detector records reception time separately to measure latency.
- Policy version and decision ID allow tracing back the authorization basis, not replacing verification that the basis is appropriate.
- `AmountMinor` uses an integer in the smallest currency unit defined for each currency. VND in the example uses whole dong; do not assume every currency has two decimal places.

If authorization history or approval data is missing, report the corresponding missing evidence. Never infer "authorized" from a successful request, or "unauthorized" simply because the actor no longer holds the permission today.

Do not include tokens, passwords, signing keys, or full customer payloads in alert events. Use references to access-controlled evidence when deep investigation is needed.

## 6. Three complementary detection approaches

### 6.1. Checks at the point of change

The service records violations or blocked attempts when evaluating commands. This approach has rich context about the principal, target object, and authorization decision, but it can miss processing paths that bypass the same checkpoint.

Events must distinguish between `REJECTED`, `ALLOWED`, and `COMMITTED`. Do not lump rejected requests and effects that actually occurred into the same incident category.

### 6.2. Event stream analysis

The detector tracks committed events to verify state transitions, effect counts, and behavioral patterns over time. It can link an approval to a subsequent operation or detect a single operation ID producing multiple effects.

It must maintain sufficient state for the inspection window, tolerate duplicate deliveries, and detect dropped connections, late-arriving events, or missing versions.

### 6.3. Periodic reconciliation

Querying committed data or comparing against external sources can uncover discrepancies missed by the event stream. This approach fits monetary totals, stuck/lingering states, and external effect confirmation.

Reconciliation requires a defined scope, a cutoff mark, and recovery from incomplete runs. A long-running scan that compares objects at different points in time can introduce observation skew unless designed for consistency requirements.

Event streams reduce latency, reconciliation verifies completeness, and trails at the point of change explain the initial decision. Coverage should account for APIs, workers, integrations, and admin paths that can produce the same type of effect.

## 7. Example: refunding beyond the captured amount

### 7.1. Scenario and invariant

Payment `P-17` captured 1000000 VND, with the full amount eligible for refund under the example policy. Prior to this processing batch, a succeeded refund `R-1` of 700000 VND already existed.

Two workers read stale data and each permits a refund of 200000 VND. Without atomic limit reservation, both may be accepted concurrently. When both succeed:

```text
C = 1000000 VND
R = 700000 + 200000 + 200000 = 1100000 VND
H = 0 VND
R + H - C = 100000 VND
```

This is an invariant violation according to the fixture, requiring no threshold such as "more than 10 transactions in one minute." To confirm external funds were over-refunded, confirmation from an authoritative source at the payment boundary is required, not merely an internal event name.

### 7.2. Evaluation pseudocode

```text
onCommittedRefundEvent(event):
    verifyTrustedSourceAndSchema(event)
    paymentKey = resolveVerifiedPaymentScope(event)

    snapshot = readConsistentCommittedPaymentSnapshot(paymentKey)
    require snapshot is sufficiently complete for this rule

    capacity = calculateCapacityFromTrustedFacts(snapshot)
    succeeded = sumDistinctSuccessfulRefundOperations(snapshot)
    reserved = sumDistinctActiveRefundReservations(snapshot)

    if succeeded + reserved > capacity:
        upsertViolationCandidate(
            ruleId = BR_06,
            ruleVersion = detectorRuleVersion,
            scope = paymentKey,
            evaluatedVersion = snapshot.version,
            evidence = snapshot.references,
            excess = succeeded + reserved - capacity
        )
    else:
        recordEvaluationWithoutViolation(snapshot.version)
```

These functions are pseudocode, not ready-made APIs. They must use the same currency, deduplicate transport copies, and determine each operation's state according to the system model. If external operations with unknown outcomes remain, do not silently count them as zero.

Do not use the production limit-decision function itself as the sole oracle. If that function is buggy, the detector may replicate the bug. The detection contract should be specified independently using raw facts and fixtures with known outcomes.

### 7.3. Query to detect duplicate effects

The following query assumes the `refund_business_effect` table contains one canonical row per succeeded refund effect, rather than debit and credit rows of a double-entry ledger:

```sql
SELECT tenant_id,
       provider_account_id,
       external_refund_id,
       COUNT(*) AS effect_count
FROM refund_business_effect
WHERE effect_state = 'SUCCEEDED'
  AND external_refund_id IS NOT NULL
GROUP BY tenant_id, provider_account_id, external_refund_id
HAVING COUNT(*) > 1;
```

The provider's identifier uniqueness scope must be accurately reflected in the key. The result shows that internal records have multiple rows for the same external effect under the example contract; it does not by itself prove the provider refunded twice.

The query also does not detect two refunds with different IDs whose sum exceeds the limit. Aggregate rule BR-06 and external reconciliation are required to answer those questions. A missing external refund ID on an operation that should have an identifier requires a separate data-quality signal and must not be treated as compliant.

## 8. Approvals, state machines, and pricing

### 8.1. Approvals must bind to the approved content

A 100000 VND refund request approved at revision 12 does not implicitly authorize a 900000 VND refund at revision 13. The detector must link the effect to the content version and its corresponding approval basis.

A detection condition can be:

```text
protected transition committed
AND no valid approval exists for:
    target object + relevant revision + operation type + allowed scope
```

"No approval found" must be evaluated against a sufficiently complete source and an appropriate cutoff. If the approval stream is lagging, create a candidate requiring verification or source lookup; that latency does not prove the user bypassed approval.

If policy requires separation of requester and approver, compare identities according to organizational rules, not just display names. Valid emergency approvals require an exception basis, scope, expiration, and granted evidence.

### 8.2. Tracking state transition edges

For example, the system specifies:

```text
DRAFT -> PENDING_APPROVAL -> APPROVED -> EXECUTING -> COMPLETED
```

The edge `PENDING_APPROVAL -> EXECUTING` is a violation candidate if a valid exception is absent. Receiving an `EXECUTING` event before `APPROVED` over two channels does not prove that edge occurred. You must use committed history, object versions, or an authoritative state source.

Beyond edge names, inspect edge guard conditions. `APPROVED -> EXECUTING` may match valid state names yet still be invalid if the approval was revoked before execution or the content changed outside the approved scope.

### 8.3. Verifying pricing authority

Comparing the finalized price against the current catalog price easily produces false positives due to still-valid older quotes, promo codes, taxes, shipping fees, or rounding rules.

The detector should trace back the accepted quote, rule version, amount breakdown, and exceptions granted at checkout time. A valid discount code differs from a client-supplied `discount` field accepted outside policy.

Do not use binary floating-point numbers or arbitrary tolerance thresholds to mask calculation bugs. Currency units, rounding methods, and allowed tolerances must be defined by business rules.

## 9. Object-level permissions and abuse signals

Permission to call an endpoint does not imply permission over every object passed to that endpoint. The detector must know on whose behalf the principal is acting, which scope the resource belongs to, and the specific authorization basis.

A committed effect for which no valid authorization decision can be found for the exact principal, action, object, and context is a signal requiring verification. A missing decision record can also be a collection failure; separate missing evidence from evidence of an erroneous allow decision.

Do not use `actor.tenantId != object.tenantId` alone to conclude privilege escalation. Support staff, cross-organization services, or delegations may be legitimate. Nor should you assume a privileged account is allowed to do everything: privilege scope and duration still require verification.

Patterns useful for prioritizing investigation:

- Repeated unauthorized object access attempts followed by one successful effect creation.
- A principal changing order, organization, or beneficiary references across closely spaced requests.
- One account creating and approving multiple requests where policy requires separation of duties.
- A service account beginning to execute operation types outside its integration contract.

These are signals, not proof of malicious intent. Consider product changes, authorized operational actions, and new integrations; still prioritize protecting affected objects once violation evidence exists.

Permissions must be evaluated at the time of the action. Revoking a permission today does not make yesterday's permitted operation unauthorized; granting permission after an incident does not retroactively legitimize the prior action.

## 10. Duplicate deliveries, ordering, and latency

### 10.1. Detectors need idempotency too

An event may be redelivered after the detector saved a candidate but lost the ACK. If every delivery creates a new alert, the system triggers an alert storm and skews incident metrics.

An ingestion key can include the detector scope, authenticated source, and event ID. Writing processed evidence and updating evaluation state require a consistent boundary by design; never ACK work that has not been durably persisted.

The alert grouping key differs from the ingestion key. Multiple events may jointly prove a single violation on `P-17`; they should be linked into an investigation case and have their impact updated.

Illustrative grouping key:

```text
(ruleId, detectorRuleVersion, verifiedTenantScope,
 aggregateId, violationEpisodeId)
```

`Violation episode` distinguishes an open incident episode from a new episode after recovery. Do not deduplicate permanently by payment ID and miss recurrences. When changing detector versions, link or migrate open cases to avoid duplicating alerts solely due to a deployment.

### 10.2. Late-arriving events do not imply invalid state

Occurrence time differs from detector reception time. A delayed capture event can cause the detector to temporarily observe an order fulfillment command without seeing payment evidence yet.

You can use a justified waiting window, object versions, or direct verification queries. The window must be grounded in stream characteristics, detection requirements, and operational limits; do not pick an arbitrary number of seconds and apply it to every system.

A latency-handling window adjusts how evidence is interpreted, not extending permission to perform an unauthorized operation. A rule meant to detect at commit time must not silently degrade into an end-of-day check.

If versions are missing or events arrive past the lateness bound, mark the scope as having insufficient data, trigger supplementary reconciliation, and re-evaluate. Never declare safety simply because the detector has not received enough events.

### 10.3. Snapshots must be consistent with the question

Reading total captures at T1 and total refunds at T2 can produce a combination that never existed as a committed state. For invariants within the same database, use a snapshot or read transaction suited to the database and update model.

Across multiple systems that do not share a transaction, define cutoff marks, unknown states, and reconciliation procedures. Do not call independent reads a consistent snapshot merely because they share a correlation ID.

## 11. From signals to actionable alerts

An illustrative lifecycle:

```text
OBSERVED -> NEEDS_VERIFICATION -> CONFIRMED_VIOLATION
                              -> EXPECTED_BEHAVIOR
                              -> INSUFFICIENT_EVIDENCE
```

Rules with complete evidence can confirm directly; behavioral signals usually require further verification. Even a confirmed business violation does not automatically determine whether the root cause is an attack or a software bug.

| Group | Alert content |
| --- | --- |
| Identification | Rule ID, rule version, investigation case ID |
| Scope | Tenant, object type, object ID, and operation ID |
| Current conclusion | Blocked attempt, candidate needing verification, or evidenced violation |
| Invariant | Expected condition and observed value |
| Timing | Effect time, detection time, cutoff mark, and latency |
| Evidence | References to committed records, authorization decisions, approvals, or external sources |
| Impact | Amount, currency, affected object count, and affected obligations |
| Routing | Receiving team, priority, verification steps, and update timestamp |

Useful description: "BR-06, P-17, snapshot version 108: succeeded refunds 1100000 VND exceed refundable capacity 1000000 VND; three related operations; provider state verification required." Saying "abnormal refund" tells the responder nothing about what needs to be protected.

Do not place personal data or secrets in alert titles, metric labels, or broad notification channels. Permissions to view alerts and open evidence should match object scope.

Candidates lacking sufficient evidence need a deadline and follow-up steps. If supplementary data shows legitimate behavior, record the reason for the transition; do not delete history and deprive detector quality evaluation of its baseline.

## 12. Priorities, thresholds, and exceptions

Priority reflects impact, evidence reliability, and the likelihood of continued erroneous effects. A single successful unauthorized read may require urgent handling even with zero financial loss. An over-limit refund with an unknown external outcome requires tracking exposure and clear verification steps.

Distinguish two types of rules:

- **Hard invariants:** within the applicable scope and time, a single violation is already significant. Do not wait for multiple occurrences before recording a confirmed privilege escalation.
- **Behavioral signals:** unusual frequency, velocity, failure sequences, or value distributions. Require baselines, peer-group thresholds, and legitimate explanatory cases.

Alert rate limiting can reduce repetitive notifications while preserving data, counters, and the ability to escalate when impact grows. Do not go silent after the first alert and mask all subsequent damage.

Exceptions require justification, an approver, a scope, an expiration, and an audit trail. Disabling a rule tenant-wide for one special operation easily creates blind spots. Once an exception expires, the detector must revert to normal policy and enable inspection of operations during that interval.

Metrics can be aggregated by rule and priority. High-cardinality fields like customer ID or order ID belong in the evidence system or access-controlled logs rather than unbounded metric labels.

## 13. Detector availability and coverage

Having no alerts may mean no violations were observed, or the detector is no longer observing. Monitor separately:

- Input streams are progressing; heartbeats or known test signals arrive as expected.
- Latency from effect to detection and backlog of unevaluated data.
- Events failing schema validation, untrusted sources, missing versions, or requiring quarantine.
- Where the last reconciliation completed and which scopes remain unscanned.
- Number of candidates awaiting evidence and age of unknown states.
- Reachability of authorization, approval, ledger, and provider data sources.

When a detector loses data, record a separate observability incident. Do not turn an evidence-store access error into "no approval exists," nor turn it into "every operation is valid."

Policies are needed for high-risk work during degraded observability. Holding, pausing, or continuing with limits must be defined by design and operational procedures; the detector does not unilaterally bypass controls or lock down the entire system.

After recovery, replay from checkpoints or reconcile the missed gap with deduplication and load throttling. Mark full recovery only after confirming the backlog has been processed, not merely when the process restarts.

## 14. Initial verification and incident handoff

The on-call responder or automated workflow must answer:

1. Do the rule and version match the product, tenant, and time of the operation?
2. Is the evidence a request, a decision, or a committed effect? Are there external effects requiring confirmation?
3. Have the principal, object, amount, currency, and operation ID been bound to the right sources?
4. Could duplicate delivery, replica lag, missing events, or an incomplete scan skew the observation?
5. Is there a valid exception or delegation for that exact operation?
6. Can additional operations still produce effects through the same faulty path, and what scope is affected?

Preserve necessary evidence, control access, and record the source, collection timestamp, and scope. Do not arbitrarily edit source records to make numbers match.

The detector may propose scoped protections, such as holding new refund requests on the faulty path or blocking the next order fulfillment step. Execution must follow approved permissions and playbooks. Do not automatically reverse every transaction in an alert while external state remains unknown.

Handoff requires the violated invariant, confidence level, timeline, target objects, evidence, actions taken, and open questions. Do not conclude "we are under attack" from a single metric spike.

Finishing detection does not mean finishing resolution. Data recovery, obligation settlement, root cause investigation, and incident closure require separate criteria in the response workflow.

## 15. Testing detectors with intentional scenarios

Test suites must generate violation evidence, prove the detection pipeline works, and preserve legitimate cases to avoid optimizing toward alerting on everything.

| Code | Scenario | Expected outcome |
| --- | --- | --- |
| DET-01 | Effect lacking approval for the right revision | Detects missing basis; confirms once sources are complete |
| DET-02 | Approved, then content modified before execution | Recognizes old approval does not cover new content |
| DET-03 | Accepts client-modified price outside valid quote | Detects pricing basis mismatch from server data |
| DET-04 | Two workers create refund obligations exceeding capacity | Opens BR-06 case with amounts and related operations |
| DET-05 | Redeliver an event already processed by the detector | Does not duplicate evaluation effects or notifications beyond policy |
| DET-06 | Two effects for the same operation ID | Preserves evidence of both; detects idempotency violation |
| DET-07 | Valid payment arrives late within tolerance bounds | Does not falsely confirm solely due to arrival order |
| DET-08 | Missing event segment or unreachable authorization source | Reports coverage gap; draws no unsupported conclusions |
| DET-09 | Permission revoked after a valid operation | Evaluates permission as of action time |
| DET-10 | Invalid state transition followed by reverting current state | Still detects the invalid transition and related effects |
| DET-11 | Detector crashes after saving candidate, before ACK | Recovers without losing the candidate or causing an alert storm |
| DET-12 | Exception expires or impact increases | Resumes detection, updates, or escalates per policy |

Control cases include valid discounts, properly modeled multi-installment payments, active cross-organization delegations, completely blocked requests, and rolled-back operations that produced no effect. Expected results rely on explicit fixtures rather than using potentially buggy production logic as the oracle.

Illustrative specification for DET-04:

```text
fixture:
    capturedCapacity = 1000000 VND
    committedSuccessfulRefunds = [700000, 200000, 200000] VND
    activeReservations = []
    providerEvidence = confirms three distinct successful operations

run:
    publish committed events, including one duplicate delivery
    wait until fixture scope is evaluated and alert delivery completes

assert:
    one active violation episode for BR_06 and payment P17
    succeededAmount = 1100000 VND
    excessAmount = 100000 VND
    evidence references all three operations
    evidence distinguishes provider confirmation from internal state
    duplicate delivery creates no extra notification beyond policy
```

This is intentionally violating data inside a controlled test environment. If preventive controls work properly and prevent creating invalid states via normal APIs, fixtures or test events can be injected through a dedicated integration harness. Never relax permissions or disable controls in production to test a detector.

Wait points require explicit timeouts and termination conditions. An empty queue is insufficient if tasks have already pulled messages, reconciliation is running, or notifications have not finished delivering. Timing out without sufficient evidence must report inconclusive or fail per the test contract.

When replaying historical data to test a new rule, isolate alert delivery and any side-effecting actions. Compare against expected results before enabling operational handoff, while preserving detection of newly occurring real violations.

## 16. Measuring effectiveness and improving rules

Useful metrics include time from effect to detection, verification latency, confirmed violations, candidates found to be legitimate behavior, age of insufficient-evidence cases, and unevaluated data scope.

Only compare timings when milestones and clocks have compatible semantics. Break down latency across emitter, transport, evaluation, and handoff to identify which stage needs improvement.

Do not infer miss rate from the number of alerts seen. Assessing detection capability requires known incidents, test scenarios, independent reconciliation, and coverage evaluation. Fewer alerts can mean either improvement or lost telemetry.

Each rule should have an owner, rationale, evidence sources, version, accompanying legitimate cases, and handling when sources are unavailable. Whenever the product changes state machines, pricing, or permissions, review the detection contract in the same change set.

Lessons from incidents should become regression fixtures and evidence improvements. If investigations routinely cannot tell which approval an operation relied on, simply raising threshold sensitivity will not fix the gap.

## 17. Common mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Monitoring only HTTP 5xx or exceptions | Misses successful operations that violate business rules | Monitor effects and invariants |
| Treating blocked requests as realized damage | Increases noise and misstates impact | Separate attempts, decisions, and effects |
| Reading only current state | Misses invalid transitions later reverted | Preserve transition history and related effects |
| Evaluating old operations with current permissions or prices | Wrong conclusions due to policy changes | Trace back the basis as of action time |
| Summing different currencies or double-counting operations | Totals become meaningless | Group by proper scope and clear states |
| Trusting self-declared source or tenant | Spoofing or bypassing rules | Bind to trusted data |
| Counting deliveries as effect count | Duplicate alerts on redelivery | Separate event ID, operation ID, and effect |
| Deleting candidates at window end despite missing data | Converts lost visibility into false safety | Retain insufficient-evidence state; run supplementary reconciliation |
| Silencing alerts long-term to reduce noise | Misses recurring violations | Use scoped, time-bound exceptions |
| Mutating data directly from weak signals | Adds erroneous effects or destroys evidence | Verify first; execute per permissions and playbooks |

## 18. Pre-production checklist

- Rules clearly state the invariant, target object, scope, timing, and policy source.
- Evidence distinguishes requests, decisions, commits, and external effect confirmations.
- Principal, tenant, resource, price, and approval do not rely solely on caller claims.
- State transition history and action-time authorization basis are preserved.
- Detector tolerates duplicate deliveries, out-of-order arrival, missing data, and restarts.
- Alert grouping preserves new evidence, increasing impact, and recurring episodes.
- Waiting windows, cutoffs, unknown states, and termination conditions are explicit.
- Alerts clearly state expected vs. observed values and next verification steps.
- Detector health, latency, coverage, and reconciliation backlogs are monitored.
- Tested against intentional violations, legitimate behavior, collection failures, and crash recovery.
- Exceptions have an approver, scope, expiration, and auditability.
- Protective and recovery actions follow operational permissions and dedicated criteria.

Business rule incident detection is valuable when it links the violated condition to the target object, effect, and verifiable evidence. The goal is to recognize harm or risk in time, clearly enough to respond, while knowing when the data does not yet support a conclusion.
