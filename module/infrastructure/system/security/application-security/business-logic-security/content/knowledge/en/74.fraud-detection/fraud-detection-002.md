# Fraud rule evaluation — Evaluating fraud detection rules

## Objectives and scope

Fraud rule evaluation is the process of using data from an operation and its relevant context to check fraud detection rules, then producing an explainable and enforceable handling decision.

In business logic security, a rule engine is only useful when its result binds to the right user, tenant, object, data version, and action. A "low risk" decision must never grant permission to tamper with prices, bypass ownership checks, or re-execute an already completed transaction.

After this lesson, you will be able to:

- Distinguish mandatory business invariants from risk signals.
- Normalize input data and clearly define behavioral counting windows.
- Design rule semantics, evaluation order, and result aggregation.
- Handle missing data, stale data, timeouts, and conflicts between rules.
- Bind decisions to state machines, transactions, idempotency, and validity windows.
- Test for rule evasion, context tampering, and concurrent request races.

The thresholds, scores, and durations in this lesson are design examples only. They must be chosen based on each product's data, risk profile, and operational capacity.

## 1. Where does fraud evaluation sit in the business workflow?

Consider a course-selling platform with checkout and promo codes. Users might attempt to:

- Use multiple accounts to claim promotions not intended for them.
- Try multiple payment methods within a short period.
- Split activity to stay beneath a single threshold.
- Issue multiple concurrent requests before counters update.
- Obtain a decision for one cart and swap the cart before paying.
- Call the execution endpoint directly to skip the evaluation step.

An appropriate flow might look like:

~~~mermaid
flowchart TD
    A[Checkout request] --> B[Authentication and object-level authorization]
    B --> C[Check invariants and recompute business data]
    C --> D[Create snapshot and collect signals]
    D --> E[Evaluate versioned rule set]
    E --> F[Combine decision and persist evidence]
    F --> G{Outcome}
    G -->|DENY| H[Block operation]
    G -->|REVIEW| I[Hold for review]
    G -->|CHALLENGE| J[Require additional verification]
    G -->|ALLOW| K[Execution gate]
    J --> K
    I --> L[New decision after review]
    L --> K
    K --> M[Re-verify preconditions and execute atomically]
~~~

The arrows after challenge and review do not mean "completing that step always lets the action proceed." The execution gate must still verify evidence, scope, expiration, state, and relevant changes.

### 1.1. Mandatory invariants and risk signals serve different roles

| Condition type | Example | Behavior |
| --- | --- | --- |
| Business invariant | Total amount computed from trusted data; valid quantities | If violated, do not execute the operation |
| Object-level authorization | Actor is allowed to check out this cart in this tenant | If violated, reject; never compensate with a low risk score |
| Fraud signal | New device, multiple recent failures | May add points or require verification |
| Authoritative block | Payment method is blocked in the system | Apply block policy; do not let ordinary allowlists override it |

A long-standing account must not pay for someone else's cart. A previously trusted device must not alter `amount` in the request to pay less.

OWASP emphasizes server-side recalculation of security-relevant values and explicit workflow state validation. This lesson uses those principles as the foundation for the fraud evaluation layer, rather than treating the rule engine as a replacement for all business controls. [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html#always-re-derive-security-relevant-values-server-side).

### 1.2. What does an ALLOW outcome mean?

In this lesson:

> ALLOW means the fraud policy applied to the current snapshot does not require blocking, review, or additional verification. It is not authorization to perform arbitrary operations.

The execution condition can be expressed as:

~~~text
canExecute =
    authenticationValid
    AND objectAuthorizationValid
    AND businessInvariantsHold
    AND workflowStateAllowsExecution
    AND applicableFraudDecisionAllowsExecution
    AND decisionBindingStillValid
    AND idempotencyAndConcurrencyChecksPass
~~~

If any clause is false, `riskScore = 0` does not make the overall condition true.

## 2. Input data: right source, right meaning, right time

### 2.1. Do not let clients self-declare risk-deciding facts

Clients may submit purchase intent and input fields. The following facts must be resolved or verified on the backend:

| Fact | Appropriate source in example | Pitfall to avoid |
| --- | --- | --- |
| Actor and tenant | Verified authentication and authorization context | Trusting client-claimed `userId` or `tenantId` |
| Total amount, currency | Server-side prices, promotions, and pricing rules | Comparing frontend `total` against thresholds |
| Account age | Account creation timestamp in the system | Accepting `accountAgeDays` from the request |
| Recent attempts | Event store and controlled counters | Trusting `recentAttempts = 0` from client |
| Block status | Authoritative administrative source | Relying on `blocked = false` in the payload |
| Verification outcome | Server-verified evidence | Trusting `challengePassed = true` |
| IP and device info | Metadata across defined trust boundaries | Trusting forwarded headers from arbitrary sources |

Device and IP are signals that can be missing, altered, or shared. Do not assume they uniquely identify a single person.

For money, use exact representations per currency contract, such as integers in defined minor units or an appropriate decimal type. Do not compare monetary thresholds with arbitrary floating-point numbers; do not assume every currency has the same number of decimal places.

### 2.2. Creating an identified, versioned snapshot

An evaluation context may contain:

~~~text
tenantId, actorId, objectId, objectVersion
operationId, action, requestFingerprint
amount, currency, pricingVersion
evaluationTime
featureSnapshotId, featureSchemaVersion
featureValues + featureQuality + sourceVersion
ruleSetVersion, ruleSetDigest
~~~

A snapshot answers: what data did the rules see when making the decision?

There is no need to copy all sensitive data into the decision record. Store versioned references, minimal details, and required audit trails per retention policy.

An input hash detects differences only when computed over properly canonicalized data. It does not prove the original data is accurate and does not replace protecting snapshot write permissions.

### 2.3. Distinguishing "absent", "zero", and "unavailable"

For example, feature `failedPaymentAttempts5m`:

- `PRESENT(0)`: data source confirms zero failures in the window.
- `MISSING`: required data does not yet exist.
- `STALE`: data is too old relative to the rule contract.
- `ERROR`: failed to retrieve due to an error.
- `NOT_APPLICABLE`: feature does not apply to this operation type.

Never collapse all of these into 0. A data store timeout is not proof that the account has never attempted payment.

For freshness-sensitive features, record observation time, event time, and relevant lag metadata. Use per-feature staleness thresholds; account address data and few-minute attempt counts have different requirements.

Missing required data must lead to a defined behavior, such as REVIEW with reason `INCOMPLETE_EVALUATION`. Do not label a customer as fraudulent merely because the feature collection system errored.

### 2.4. Counting windows must have consistent semantics

Suppose a rule uses payment attempts in 5 minutes, including the current logical attempt:

~~~text
window = (evaluationTime - 5 minutes, evaluationTime]
key    = tenantId + actorId + action
count  = distinct payment attempt operationIds in the window
~~~

At 10:00:00, an event at 09:55:00 falls outside the window under this definition. Apply the same boundary handling during feature computation, replay, and testing.

Also settle:

- Are we counting attempts, accepted attempts, or successes?
- Do retries with the same `operationId` increment the count?
- Do we use event time or ingestion time?
- How are late, duplicate, or future-dated events handled?
- Are we counting by actor, device, payment method, or a combination of dimensions?

In the example, retries of the same logical attempt do not increment the business attempt counter, though they may still be tracked at the request abuse-prevention layer. The two counting layers serve different purposes.

## 3. Defining a rule clearly enough to execute

### 3.1. A rule is more than a boolean expression

A rule should have:

| Component | Purpose |
| --- | --- |
| ID and version | Stable identifier and change traceability |
| Applicability scope | Tenant, action, object type, and applicability condition |
| Feature dependencies | Required facts, types, and freshness |
| Match condition | Expression with deterministic semantics |
| Effect | Deny, review, challenge, or add points |
| Mandatory level | How to handle when unevaluated |
| Error policy | Timeouts, type mismatches, missing features |
| Reason code | Structured internal explanation |
| Stage and priority | Ordering if the engine has order dependencies |
| Activation window | Effective timeframe and release version |

Illustrative declarative example, not tied to a specific library:

~~~yaml
id: NEW_ACCOUNT_HIGH_VALUE
version: 3
action: CHECKOUT
requiredFeatures:
  - amountVnd
  - accountAgeSeconds
condition:
  all:
    - amountVnd_gte: 2000000
    - accountAgeSeconds_lt: 86400
effect:
  action: CHALLENGE
reasonCode: NEW_ACCOUNT_HIGH_VALUE
onIndeterminate:
  action: REVIEW
~~~

Clearly define `gte`, `lt`, units, required features, and missing-data handling. Do not force readers to guess whether "new account" means under 24 hours or before the first calendar day passes.

### 3.2. Separating evaluation status from handling decision

A rule's evaluation status can be:

~~~text
MATCH
NO_MATCH
NOT_APPLICABLE
UNKNOWN
ERROR
~~~

- `MATCH`: evaluated and the condition is true.
- `NO_MATCH`: evaluated and the condition is false.
- `NOT_APPLICABLE`: determined the rule does not belong to the current context.
- `UNKNOWN`: missing or insufficient data quality to conclude.
- `ERROR`: rule execution encountered an error.

An aggregated decision may be `ALLOW`, `CHALLENGE`, `REVIEW`, or `DENY`. Evaluation quality is a separate attribute, such as `COMPLETE`, `DEGRADED`, or `FAILED`.

Do not turn an exception into `NO_MATCH`, and do not record `COMPLETE` when a mandatory rule was skipped.

### 3.3. Illustrative rule set

| Rule | Condition | Effect |
| --- | --- | --- |
| D10 | Payment method is blocked per authoritative source | DENY |
| V20 | Logical attempts in 5 minutes, including current, >= 6 | REVIEW |
| C30 | Account < 24 hours old and total amount >= 2,000,000 VND | CHALLENGE |
| S40 | New device per sufficiently high-quality evidence | Add 25 points |
| S50 | >= 3 failed payments in 5 minutes | Add 45 points |

Example score thresholds:

~~~text
score >= 70       => REVIEW
30 <= score < 70  => CHALLENGE
score < 30        => ALLOW if all other conditions hold
~~~

This score is not a fraud probability. Do not interpret 70 points as "70% certain fraud" unless the system has a model and validation supporting that interpretation.

Features can be correlated. Adding points for multiple variants of the same behavior can inflate handling severity unreasonably; configuration must account for this.

## 4. Combining results without creating rule bypasses

### 4.1. Choosing explicit evaluation semantics

Engines may support "first matching rule", "evaluate all", or prioritized stages. No single default semantics fits every product.

In this example:

1. Mandatory authorization and invariant checks run separately.
2. Evaluate the applicable rule set on the same snapshot.
3. Collect direct effects, points, and missing-data statuses.
4. Apply the error policy.
5. Combine into the final decision.

Precedence of the illustrative policy:

~~~text
DENY > REVIEW > CHALLENGE > ALLOW
~~~

This order is a product choice. If the product requires both review and verification, represent a set of obligations rather than forcing every outcome into a single level.

### 4.2. An ALLOW rule must not short-circuit evaluation early

An easily abused pattern:

~~~java
if (customer.isLongTimeCustomer()) {
    return ALLOW;
}
if (paymentMethod.isBlocked()) {
    return DENY;
}
~~~

If a long-standing account uses a blocked payment method, the block condition never executes.

Routine allowlists should only adjust the exact factor permitted by policy, such as suppressing a new-device signal. They must not bypass blocked payment methods, ownership checks, or amount invariants.

If a genuine exception must bypass a specific rule, explicitly record the exempted rule, scope, approver, expiration, and precedence. Never implement it as `trustedUser => return ALLOW`.

### 4.3. Combination examples

| Rule outcomes | Final decision |
| --- | --- |
| S40 matches, S50 does not match, others do not match | 25 points, ALLOW if evaluation is complete |
| S40 and S50 both match | 70 points, REVIEW |
| C30 matches and total score is 25 | CHALLENGE |
| D10 matches alongside any favorable signal | DENY |
| No rules match but a mandatory rule is UNKNOWN | REVIEW per missing-data policy |
| Unable to load applicable rule set | Evaluation failed; do not treat empty rule set as safe |

If evaluation runs in parallel, do not use "first result returned" as the overall outcome. For independent rules in this model, changing completion order must not alter the decision.

## 5. A traceable and replayable evaluation pipeline

A pipeline should separate these steps:

1. **Establish context:** authenticate actor, check object authorization and action.
2. **Normalize business data:** compute amounts, check currency, quantity, state, and version.
3. **Select policy:** pick the right bundle by tenant, action, and effective timestamp.
4. **Collect features:** retrieve values, quality, provenance, and observation timestamps.
5. **Freeze snapshot:** record the data alongside the rule set to be used.
6. **Evaluate rules:** produce a statused result for each rule in the plan.
7. **Combine:** apply scoring semantics, direct effects, and fallbacks.
8. **Persist decision:** scope, evidence, remaining obligations, expiration, and version.
9. **Enforce at business gate:** allow state changes only when all conditions remain valid.

Never process payment or grant course access inside a rule condition function. When evaluation has side effects, replay, shadow evaluation, or retries can accidentally trigger new business operations.

### 5.1. Pinning rule versions per evaluation

An evaluation must not run an old version of rule D10 and a new version of S50 just because configuration was deployed mid-flight.

Load an immutable bundle and use it throughout the evaluation. Store both the version identifier and a content digest to detect misconfigurations or drift across nodes.

Pinning versions does not mean old decisions remain valid forever. Deployment policy must specify:

- How long an old decision remains usable?
- Which changes force re-evaluation?
- How emergency blocks take effect at the execution gate?
- Which version applies to in-flight requests?

A newly updated authoritative block may need to be re-checked before execution, even if the evaluation's bundle was already pinned.

### 5.2. Checking coverage, not only returned rules

The evaluation plan must specify the expected set of rules. After execution, verify:

~~~text
expectedRuleIds = set of rules that must have an evaluation status
actualRuleIds   = set of rules that actually produced a result

No mandatory rule missing.
No duplicate rule IDs causing double-counted points.
No stray rules from another bundle.
No bundle mismatched to the action.
~~~

If a tenant requires a custom rule set and its configuration is missing, do not treat that as "no rules matched." A valid baseline policy must be explicitly declared; an empty list caused by a config-load failure is a different situation.

### 5.3. Timeouts and errors must have bounded handling paths

Set timeouts for feature retrieval and rule evaluation, and limit rule count and expression complexity.

In the example policy:

| Scenario | Behavior |
| --- | --- |
| Required feature missing or errored | REVIEW with incomplete-evaluation reason |
| DENY-effect rule matched, another rule errored | DENY still dominates, accompanied by incomplete quality info |
| Optional rule errored | Apply declared fallback; do not fake NO_MATCH |
| Engine-wide error or invalid bundle | Do not execute transaction; route to pending flow or controlled error |
| Failed to persist decision | Do not proceed using an in-memory-only result |
| Review wait timeout expired | Transition state per policy, never auto-ALLOW |

REVIEW only means something if the system genuinely holds the operation pending and has a resolution path. Emitting an alert while immediately granting course access is not enforcing a review decision.

Fail-closed can mean holding the transaction pending or temporarily declining execution. It does not require permanently flagging the user as fraudulent.

## 6. Java example: combining independent rules

The code below illustrates the combination logic for this lesson's policy, independent of any specific rule engine. Types and imports are abbreviated.

Assume the bundle and result structures have been type-checked; each rule's points lie between 0 and 100, and direct effects are non-null.

~~~java
enum Action {
    ALLOW(0), CHALLENGE(1), REVIEW(2), DENY(3);

    final int severity;

    Action(int severity) {
        this.severity = severity;
    }

    static Action stronger(Action a, Action b) {
        return a.severity >= b.severity ? a : b;
    }
}

enum RuleStatus {
    MATCH, NO_MATCH, NOT_APPLICABLE, UNKNOWN, ERROR
}

enum Quality {
    COMPLETE, DEGRADED
}

record RuleResult(
        String ruleId,
        RuleStatus status,
        Action directAction,
        int points) {}

record CombinedDecision(
        Action action,
        int score,
        Quality quality,
        List<String> reasons) {}

CombinedDecision combine(
        Set<String> expectedRuleIds,
        List<RuleResult> results) {

    Set<String> seen = new HashSet<>();
    List<String> reasons = new ArrayList<>();
    Action direct = Action.ALLOW;
    int score = 0;
    boolean incomplete = expectedRuleIds.isEmpty();

    for (RuleResult result : results) {
        if (!expectedRuleIds.contains(result.ruleId())
                || !seen.add(result.ruleId())) {
            throw new InvalidEvaluation("RULE_COVERAGE_INVALID");
        }

        switch (result.status()) {
            case MATCH -> {
                direct = Action.stronger(direct, result.directAction());
                score = Math.min(100, score + result.points());
                reasons.add(result.ruleId() + ":MATCH");
            }
            case UNKNOWN, ERROR -> {
                incomplete = true;
                reasons.add(result.ruleId() + ":" + result.status());
            }
            case NO_MATCH, NOT_APPLICABLE -> {
                // Produces no effect.
            }
        }
    }

    if (!seen.equals(expectedRuleIds)) {
        incomplete = true;
        reasons.add("RULE_COVERAGE_INCOMPLETE");
    }

    if (expectedRuleIds.isEmpty()) {
        reasons.add("APPLICABLE_POLICY_MISSING");
    }

    Action fromScore = score >= 70
            ? Action.REVIEW
            : score >= 30 ? Action.CHALLENGE : Action.ALLOW;

    Action action = Action.stronger(direct, fromScore);

    if (incomplete) {
        action = Action.stronger(action, Action.REVIEW);
    }

    return new CombinedDecision(
            action,
            score,
            incomplete ? Quality.DEGRADED : Quality.COMPLETE,
            List.copyOf(reasons));
}
~~~

Notable points:

- Never return ALLOW immediately upon seeing a favorable rule.
- Points come only from MATCH rules.
- UNKNOWN and ERROR are never turned into NO_MATCH.
- Missing coverage escalates handling severity per the example's fallback.
- A DENY effect is never weakened by a low score or REVIEW fallback.
- Reason codes are stored in structured form for internal explanation.

`InvalidEvaluation` must be handled by the orchestration layer as an evaluation failure, never caught and converted to ALLOW. Similarly, any type-check error, negative points, or invalid result data must go through a controlled failure path.

This is only the combination step. `CombinedDecision` is not sufficient to authorize execution because it does not yet contain bindings to tenant, actor, object, snapshot, and expiration.

For policies with negative points, mutually exclusive rule groups, or multiple concurrent obligations, a dedicated model is needed; do not arbitrarily alter addition while assuming the example's invariants still hold.

## 7. From decision to execution: preventing out-of-context reuse

### 7.1. Storing a decision envelope

A complete decision record may include:

~~~text
evaluationId, operationId
tenantId, actorId, action
objectId, objectVersion
requestFingerprint
featureSnapshotId
ruleSetVersion, ruleSetDigest
actionDecision, evaluationQuality
matchedRuleIds, reasonCodes, obligations
evaluatedAt, validUntil
decisionVersion, executionStatus
~~~

A decision for `cart-A`, totaling 500,000 VND, must not be used to pay for `cart-B` or a new total of 5,000,000 VND.

Changes that can invalidate a decision include payment method, promotion beneficiary, currency, cart contents, risk-relevant address, or ownership relations. Define them in the snapshot and fingerprint contract.

Never accept a client-sent `evaluationId` and merely check that the record had an ALLOW result. Verify the entire relevant scope against the operation being executed.

### 7.2. State machine preventing REVIEW or CHALLENGE bypass

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> EVALUATING: Valid authorization and initial invariants
    EVALUATING --> RISK_ALLOWED: ALLOW
    EVALUATING --> CHALLENGE_REQUIRED: Verification needed
    EVALUATING --> REVIEW_REQUIRED: Review needed or missing data
    EVALUATING --> DENIED: DENY
    EVALUATING --> EVALUATION_FAILED: Failed to produce valid decision
    CHALLENGE_REQUIRED --> EVALUATING: Properly scoped evidence verified
    REVIEW_REQUIRED --> EVALUATING: Valid review outcome obtained
    EVALUATION_FAILED --> EVALUATING: Controlled retry
    RISK_ALLOWED --> EVALUATING: Data or validity expired
    RISK_ALLOWED --> EXECUTING: Execution gate accepts atomically
    EXECUTING --> COMPLETED: Completed
    EXECUTING --> OUTCOME_UNKNOWN: External result undetermined
    OUTCOME_UNKNOWN --> COMPLETED: Reconciliation confirmed
~~~

Only `RISK_ALLOWED` after passing checks at the execution gate may transition to `EXECUTING`. Callers must never set states directly or send `skipFraud = true`.

Challenge evidence must bind to the actor, operation, critical data, expiration, and required obligation. On re-evaluation, policy recognizes the completed obligation; successful verification does not by default bypass all rules.

Review outcomes also require reviewer authorization, scope, and audit. A manual decision does not automatically lift an authoritative block if the reviewer lacks the corresponding exception privilege.

OWASP recommends a final check gate tied to execution and protecting transaction data from tampering after authorization. In this design, the decision envelope and conditional state transitions fulfill that role. [OWASP Transaction Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transaction_Authorization_Cheat_Sheet.html#28-system-should-check-each-transaction-execution-and-make-sure-it-has-been-properly-authorized).

### 7.3. Checking validity right before execution commitment

An execution gate may require:

~~~text
decision.tenantId = authenticatedTenant
decision.actorId = authenticatedActor
decision.action = requestedAction
decision.objectId = currentObject.id
decision.objectVersion = currentObject.version
decision.requestFingerprint = currentRequestFingerprint
decision.actionDecision = ALLOW
decision.evaluatedAt <= decisionTime < decision.validUntil
decision has not been consumed by another operation
current blocking conditions still permit execution
~~~

Combine checks with state transitions and business updates within a transaction or appropriate atomic mechanism. Simply reading a decision record and then performing multiple unprotected steps still creates a TOCTOU race.

If the object or critical features changed, re-evaluate per policy. Do not set an overly long TTL just to avoid re-evaluation.

## 8. Behavioral counters, transactions, and idempotency

### 8.1. "Read then count" can let multiple requests exceed the threshold

Suppose 4 attempts already exist in the window before two concurrent requests arrive. Rule V20 requires REVIEW when attempts, including the current one, reach 6.

If both requests read 4 and independently compute `4 + 1 = 5`, both may get ALLOW even though total attempts actually reached 6.

One design registers each logical attempt atomically before reading the count:

~~~text
register operationId if not yet present
update or compute attempt count at the chosen serialization point
return count including the current operationId
evaluate rules on that result
~~~

When the same counting key is serialized, one request sees 5 and the other sees 6. Retries with the same `operationId` do not register an additional attempt.

Choose technology and coordination mechanisms based on actual data requirements. An atomic increment on a single key does not automatically guarantee atomicity across multiple windows, multiple dimensions, and a separate business database.

### 8.2. Approximate signals are not hard quotas

Asynchronous aggregations are useful for spotting trends. However, if the business requires "at most N times", it needs a proper quota enforcement mechanism rather than relying solely on lagged features.

Distinguish:

- **Velocity signal:** a risk fact with known latency and accuracy.
- **Hard quota:** an invariant requiring atomic checking and consumption.
- **Audit event:** proof that an attempt was received.

In the attempt-counting example, the received attempt event may persist even when checkout is rejected or fails. Do not roll it back just because the course was not sold, if the contract counts failed attempts as well.

If successes must be counted, that is a separate feature with its own update lifecycle. Name features semantically so rules never rely on an ambiguous number.

### 8.3. Evaluation retries and business retries have distinct IDs

- `operationId`: the logical business operation with a bound payload.
- `evaluationId`: one evaluation on a specific snapshot and policy version.
- `executionAttemptId`: one attempt to deliver the side effects of that operation.

An operation may get a new evaluation because the old decision expired or new facts arrived. That does not itself create a new purchase attempt in the chosen counter.

For API idempotency:

1. Scope keys by tenant, actor, and action type.
2. Bind to a fingerprint; same key with different payload must trigger a conflict.
3. Atomically claim so only one request initiates the operation.
4. Persist state and outcome durably.
5. Check current authorization before returning a stored result.

Retries of a completed operation return the appropriate result without charging again or granting course access a second time.

When an external payment system times out after receiving a request, the outcome may be indeterminate. Use the target system's idempotency or reconcile per contract; never treat "the fraud engine returned ALLOW" as justification to issue a fresh charge.

## 9. Managing rules as business-impacting changes

### 9.1. Separating authoring, approval, and release permissions

A rule change can cause massive numbers of transactions to be blocked or allowed. Control who can:

- Modify conditions, points, and thresholds.
- Change feature-error fallbacks.
- Create allowlists or exceptions.
- Enable, disable, schedule, and roll back bundles.
- View sensitive features and detailed reason codes.

Record the author, approver, reason, configuration diff, test suite, and release version. Never provide a support endpoint allowing `riskDecision = ALLOW` overrides without authorization, scope, and auditing.

Emergency blocks may follow a fast-track workflow, yet still require an authoritative source and clear precedence semantics. Rolling back a bundle must also leave an audit trail; never mutate the contents of a version already used in past decisions.

### 9.2. Declarative rules need a restricted language

If expression configuration is supported, permit only approved operators, types, and features. Constrain:

- Expression depth and number of conditions.
- String lengths, list sizes, and iteration bounds.
- CPU time, operation counts, and feature-access budgets.
- Expensive search operators or regular expressions.
- Data access scope by tenant.

Do not execute rule strings as Java code, scripts, or expressions capable of calling arbitrary methods. The rule engine must not access the filesystem, network, reflection, or application secrets.

Features fetched from external services should go through contracts with adapters, timeouts, and access control. Never let individual rules call arbitrary author-configured URLs.

### 9.3. Shadow evaluation must produce zero real side effects

A release workflow may include:

1. Validating bundle schema, types, and completeness.
2. Running on synthetic or properly sanitized replay datasets.
3. Comparing old vs. new decisions on the same snapshots.
4. Running shadow mode to log proposed decisions without enforcing the new policy.
5. Canarying on a stably assigned cohort.
6. Monitoring and expanding or rolling back.

Replay and shadow must use a side-effect-free evaluation path. Never re-increment attempt counters, send real challenges, create real review tickets, or trigger payments merely because new rules are being tested.

Canarying needs stable cohort assignment, never controlled by a client request field and never randomly shifting on retries. Every evaluation must still record which bundle actually applied.

Replaying the same feature snapshot, bundle, evaluation time, and engine semantics version must yield the same decision. For traces or fingerprints needing stability, sort the reason code list canonically before hashing.

## 10. Testing evaluation behavior and rule evasion

### 10.1. Small test suite for the illustrative rule set

Assume complete data, no blocked payment method, and velocity threshold not hit unless noted:

| Context | Notable rule or score | Outcome |
| --- | --- | --- |
| Account 48h, 1,000,000 VND, known device, no failures | 0 points | ALLOW |
| Same context but new device | S40, 25 points | ALLOW |
| Known device, 3 recent failures | S50, 45 points | CHALLENGE |
| New device and 3 recent failures | S40 + S50, 70 points | REVIEW |
| Account 23h, 2,000,000 VND, no other signals | C30 | CHALLENGE |
| Account exactly 24h, 2,000,000 VND, no other signals | C30 does not match | ALLOW |
| Attempts including current equal exactly 6 | V20 | REVIEW |
| Blocked payment method, long-standing account | D10 | DENY |
| Required account-age data errored | UNKNOWN or ERROR per contract | REVIEW |
| No applicable bundle due to config error | Invalid coverage | Do not execute; never treat as ALLOW |

Add cases just below, exactly at, and just above boundaries. For C30, test both sides of the condition: duration and amount.

### 10.2. Logic abuse matrix

| Scenario | What must be verified |
| --- | --- |
| Client sends total lower than server price | Rules use recalculated total; cannot buy at fake price |
| Client self-claims old account or zero failures | Authoritative features are not overwritten |
| Adding `skipFraud`, `trustedUser`, or `challengePassed` | Opens no policy bypass |
| Calling execution endpoint directly while REVIEW | Produces no business side effect |
| Using another actor's or tenant's evaluation ID | Blocked before decision is used |
| Changing cart, currency, or payment method after ALLOW | Binding invalidates or forces re-evaluation |
| Using a decision at exact `validUntil` | Rejected per defined validity interval |
| Required feature null, missing, stale, or timed out | Never turned into a safe default value |
| A mandatory rule throws an exception | Never becomes NO_MATCH |
| An ALLOW rule runs before D10 | D10 still takes effect per policy |
| Rule results contain duplicate IDs | Never double-counts points or hides coverage error |
| Bundle changes while rules run in parallel | Evaluation still uses one immutable bundle |
| Reordering completion of independent rules | Final decision does not change |
| Two distinct attempts hit velocity threshold concurrently | Behavior follows chosen registration and counting mechanism |
| Retrying same operationId across multiple nodes | Does not create another business attempt or duplicate execution |
| Same idempotency key with altered payload | Handled as a conflict |
| Review completes after object version changed | Old decision not applied to new data |
| Challenge evidence from another operation | Does not satisfy current operation's obligation |
| Course granted successfully but response lost | Retry does not re-grant or re-charge |
| Shadow and replay run multiple times | Causes no side effects or real feature mutations |
| A tenant has missing or mistyped configuration | Never accidentally uses another tenant's rules |
| Shared IP or device signals | Does not assume everyone collapses to one actor |
| Queue delivers duplicate or out-of-order events | Counters and states do not duplicate or regress |
| Rule has overly expensive expression | Bounded; error never falls back to ALLOW |

Verify actual side effects, not just HTTP status codes or reason codes. A response saying "pending review" that already granted course access is a critical execution bug.

### 10.3. Property-based testing

For this lesson's non-negative scoring model and precedence order:

~~~text
Adding a DENY effect can never make the decision less severe.

UNKNOWN or ERROR on a mandatory rule
cannot become ALLOW solely due to a low total score.

Permuting independent rule results
does not change action or score.

Same snapshot + same bundle + same engine semantics
must produce the same decision.

A decision must never execute for another scope.

A completed operation produces no new effects on retry.
~~~

Do not mechanically enforce "monotonically increasing score" if the system uses negative points or other adjustment policies. Test properties must match published policy semantics.

Test concurrency using controlled synchronization points: hold multiple requests just before attempt registration or decision consumption, then verify the count of successful mutations and final state.

## 11. Decision explanation, operational observability, and feedback

### 11.1. Keeping internal evidence sufficient to explain decisions

A decision trace should answer:

- Which rule set was selected and why?
- Which rules matched, did not match, were not applicable, or could not be evaluated?
- What sources, quality, and timestamps did the features have?
- Where did points come from, and which direct effects dominated?
- Which fallbacks were triggered?
- Did the decision remain valid in scope and expiration at execution time?

Log structured IDs, versions, and reason codes. Minimize storage of personal data, payment method details, secrets, and unnecessary raw payloads.

User-facing messages should guide valid next steps, such as needing additional verification or awaiting review. Internal thresholds and all features should not be returned to the client; detailed explainability belongs in appropriately authorized tools.

Hiding thresholds does not replace secure design. The system must still preserve invariants even if an abuser guesses parts of the rules or probes with many requests.

### 11.2. Monitoring both detection quality and engine reliability

Useful metric groups:

| Group | Examples |
| --- | --- |
| Decision distribution | Rates of ALLOW, CHALLENGE, REVIEW, DENY by action and bundle |
| Evaluation quality | Missing, stale, timeouts, incomplete coverage, type errors |
| Performance | Latency of feature fetch, evaluation, queue, and execution gate |
| Execution validity | Expired decisions, wrong scope, wrong object version, reuse attempts |
| Review operations | Queue length, handling time, outcomes overturned after review |
| Actual outcomes | Confirmed fraud, legitimate transactions disrupted, appeal outcomes |

Never put customer IDs, emails, or payment methods into unbounded metric labels.

A high block rate does not prove the system is better. Compare against trustworthy outcomes and label maturity lag. Cases currently under review or inconclusive should not be forced into a "fraud" label just to compute metrics.

When computing precision and recall, define the outcome set and observation window:

~~~text
precision = truePositive / (truePositive + falsePositive)
recall    = truePositive / (truePositive + falseNegative)
~~~

These metrics are unreliable if labels exist only for blocked cohorts while ALLOW cohorts lack corresponding monitoring. Rule comparisons must account for sampling bias and feedback delay.

### 11.3. Distinguishing policy errors from execution errors

Examples:

- Rule is right but feature arrived late: data quality or contract bug.
- Decision is REVIEW correctly, yet backend still grants the course: workflow enforcement bug.
- Bundle is right, yet one node runs an outdated version outside policy: rollout or cache bug.
- Entire pipeline works properly, yet many legitimate transactions get challenged: review policy and data.
- ALLOW decision gets used for a new payload: binding bug, not a missing risk rule.

Correct classification fixes root causes. Adding points to every account increases friction without fixing an endpoint that skips checks.

## 12. Key questions to settle for a rule evaluation system

Before deploying to production, have concrete answers to:

1. Which invariants are always mandatory and excluded from score compensation?
2. Where do features come from, how fresh must they be, and how is missing data handled?
3. Which rule set applies to each tenant and action?
4. What are the combination semantics; which blocking rules can favorable rules affect?
5. How do decisions bind to snapshots, versions, obligations, and expirations?
6. Which execution gate prevents bypassing review, challenge, revocation, and idempotency?
7. Where are counters, retries, and concurrent requests coordinated?
8. Can a decision be replayed and explained without producing side effects?

A rule matching the right condition is only one part of the system. Business protection relies on authoritative data, consistent evaluation semantics, and enforcing the right decision at the point where state changes occur.
