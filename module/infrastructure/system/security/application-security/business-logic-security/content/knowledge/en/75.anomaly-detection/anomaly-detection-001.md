# Normal behavior baseline — Building a baseline for normal behavior

## Objectives and scope

A normal behavior baseline is a reference model describing typical behavior within a defined context. The system compares observed behavior against this baseline to detect changes that warrant attention.

In business logic security, a baseline can help detect a support agent suddenly modifying many orders, an account redeeming promotions at an unusual pace, or a group of accounts coordinating to generate unexpected value.

However, "frequently occurring" does not mean "permitted." An unauthorized action must still be blocked even if it resembles historical patterns. An action that differs from history can also be completely valid, such as clearing a backlog after an incident.

After this lesson, you will be able to:

- Select the appropriate behavior, unit of observation, and reference group.
- Distinguish zero data from missing observations or lack of opportunity to act.
- Build baselines by actor, cohort, tenant, and time context.
- Use simple statistics and understand the limitations of anomaly scores.
- Handle cold start, seasonality, drift, and data poisoning behavior.
- Connect anomaly signals with object-level authorization, state machines, transactions, and idempotency.
- Test the correctness of data, baselines, and business responses.

The time intervals and thresholds in this lesson are design illustrations only, not standard levels applicable to every system.

## 1. A baseline describes behavior, not business authorization

Suppose a platform has support agents who are permitted to modify delivery addresses before an order is handed over. The system wants to know when the number of address changes by an agent spikes compared to their usual work pace.

There are three different questions:

| Question | Appropriate mechanism |
| --- | --- |
| Does the agent have permission to modify this order? | Authorization by tenant, object, and action |
| Can an already handed-over order still be modified? | Business invariants and state machine |
| Is the agent modifying orders more often or in an unusual way? | Baseline and anomaly detection |

Do not use the answer to the third question to replace the first two.

For example:

- An agent normally modifies 20 orders per shift, yet modifies an order belonging to another tenant: this must be blocked due to missing authorization.
- An agent normally modifies 2 orders per half-hour, yet today modifies 8 orders after a batch of erroneous address imports: additional context is needed.
- An agent carries out abusive behavior steadily for several weeks: the behavior may have become "familiar" in the data, yet it remains a business violation.

OWASP recommends enforcing workflow, authorization, and sensitive action controls directly at the business layer. In this design, anomaly detection adds observability signals; mandatory invariants are still enforced independently. [OWASP Business Logic Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Business_Logic_Security_Cheat_Sheet.html).

### 1.1. Distinguishing baselines, thresholds, and limits

| Concept | Meaning | Example |
| --- | --- | --- |
| Baseline | Reference distribution of behavior | Median and dispersion of the number of edits per 30 minutes |
| Detection threshold | Condition for flagging deviation from the reference | Calibrated score exceeding the threshold |
| Business limit | Mandatory limit independent of history | An order cannot be modified after handover |
| Response policy | Action taken when a signal occurs | Log, verify, review, or block based on authorization and evidence |

A baseline can change when the product or workflow changes. That does not automatically relax business limits.

### 1.2. Explicitly choosing post-event detection vs. pre-action prevention

This lesson uses the following main example:

~~~text
Number of committed address changes,
per actor in each closed 30-minute window.
~~~

This is a post-window detection signal. It cannot retroactively prevent changes that already occurred within that window.

If a decision is required before an action executes, a separate online feature must be defined—such as the number of logical attempts in a sliding window including the current attempt. The baseline and counting mechanism for the online feature must be built accordingly.

Do not take a distribution built from closed fixed windows and apply it directly by default to a sliding window, an in-progress window, or a post-action projected value.

## 2. Defining the behavior before computing statistics

### 2.1. A metric requires a complete contract

For the address modification example:

~~~text
metricName: address_changes_committed_per_30m
metricVersion: 1
entity: tenantId + actorId
action: CHANGE_DELIVERY_ADDRESS
unit: number of distinct successful operationIds
window: fixed 30 minutes, boundary [start, end)
eligibility: actor belongs to an eligible support group with a defined shift
outcome: committed change
source: backend-generated business event
~~~

Timestamp 10:00:00 belongs to the 10:00–10:30 window, not the 09:30–10:00 window under the definition above.

It is also necessary to specify:

- Is modifying multiple fields in the same order one operation or multiple operations?
- Are retries of the same operation counted again?
- Does modifying the same order twice count as two changes?
- Is it attributed to the direct human actor or the service account executing on their behalf?
- If an actor switches roles or tenants, which context is the behavior attributed to?

In the example, each committed business change has its own `operationId`. Retries of the same operation do not increment the count. Two separate intentional modifications are counted separately even on the same order.

### 2.2. Separating identity, data source, and scope

Actor and tenant must come from the authenticated context and authoritative business records. Do not allow the client to self-assert:

~~~json
{
  "tenantId": "tenant-other",
  "actorRole": "senior-support",
  "historicalAverage": 1000,
  "currentCount": 0,
  "baselineId": "more-permissive-baseline"
}
~~~

The client must not be able to choose a less strict cohort or self-report historical data to make current behavior appear normal.

If an action runs through a service account, both the delegated principal and the executing principal should be recorded according to the contract. Aggregating all activity under a single service account can obscure individual agent behavior.

### 2.3. Zero is not the same as missing data

| Status | Meaning |
| --- | --- |
| `OBSERVED(0)` | The system fully observed an eligible window and zero actions occurred |
| `MISSING` | Unknown how many actions occurred |
| `PARTIAL` | Only part of the window or part of the sources was observed |
| `NOT_ELIGIBLE` | The window is outside the defined set of opportunities to act |
| `STALE` | Data has not been updated up to the required time |

If the pipeline loses data for 3 hours, do not generate six zero-valued windows and feed them into the baseline. Doing so can artificially depress the baseline and trigger a flood of alerts when data resumes.

Conversely, storing only windows with events while discarding every fully observed zero window can inflate the baseline. Generate the set of eligible windows first, then attach values and data quality statuses.

### 2.4. Opportunity to act is part of the context

An agent assigned 200 orders and an agent assigned 5 orders do not have the same exposure to address modification behavior.

In addition to absolute counts, you can consider:

~~~text
modification rate = number of modified orders / number of eligible assigned orders
~~~

Numerator, denominator, window, and eligibility criteria must all be defined. When the denominator is 0, the rate is undefined or not applicable, never defaulting to 0.

Small denominators cause rates to fluctuate sharply. One modification out of one order cannot be interpreted the same way as 100 modifications out of 100 orders merely because both equal 100%. When using rates, store the numerator, denominator, and data support level.

## 3. Selecting the right reference group

### 3.1. Individual baselines and group baselines

| Baseline type | Where it is useful | Limitations |
| --- | --- | --- |
| Per actor | Detects changes relative to that specific person | Lacks history, role changes, may learn abusive behavior |
| Per cohort | Compares against peers with the same role and context | Heterogeneous groups can produce invalid comparisons |
| Per tenant | Reflects tenant-specific scale and operations | New tenants have sparse data, easily dominated by one actor |
| System-wide | Easy to obtain many samples | Can obscure scale and contextual differences |
| Hierarchical combination | Provides fallback when entity-specific data is insufficient | Must explicitly record which baseline was actually used |

A cohort can be based on tenant, role, support channel, order type, and work shift. Do not add so many dimensions that each group only retains a handful of samples.

Grouping attributes must have an explicit source and effective timestamp. A person who switches roles should not have all their prior history assigned to the new cohort as if they had always performed the same job.

### 3.2. Fallbacks must be explicit in results

An illustrative fallback chain:

~~~text
individual baseline with sufficient data
    -> if insufficient: cohort within same tenant and job function
    -> if insufficient: approved broader baseline
    -> if still insufficient: INSUFFICIENT_BASELINE
~~~

A broader baseline must not automatically mix data from other tenants. If the product uses cross-tenant aggregate statistics, data partitioning, access control, and relevance must be explicitly designed; it is not an implicit fallback.

Results must record `baselineScope`, the fallback reason, and the amount of supporting data. Do not return the same score while hiding that one person was compared against themselves and another against the entire system.

### 3.3. Seasonality and workload shifts

Morning shifts, night shifts, days of the week, and product launches can all have different rhythms. Options include:

- Separating cohorts by shift or business time slot.
- Comparing the same day type or campaign phase.
- Normalizing by the number of eligible orders processed.
- Tagging known operational events, such as backlog clearance.

NIST describes seasonality as periodic fluctuations and emphasizes incorporating it into time-series models when present. For business behavior, this suggests comparing intervals with matching contexts rather than using a single overall average. [NIST, Seasonality](https://www.itl.nist.gov/div898/handbook/pmc/section4/pmc443.htm).

When a cohort depends on a local schedule, store the business timezone and grouping rules. Event timestamps should still represent absolute instants; changing a display timezone must not arbitrarily alter a baseline.

## 4. Building baselines from sufficiently high-quality historical data

### 4.1. Defining the training set

A baseline build configuration may specify:

~~~text
trainingRange: a closed historical period
windowSpec: fixed 30-minute window
cohortDefinitionVersion: grouping version
featureSchemaVersion: metric version
eligibilityPolicy: which windows qualify
qualityPolicy: required completeness and allowable lag
minimumSupport: required number of windows, days, and diversity
exclusionPolicy: handling incidents, corrupted data, and confirmed abuse
~~~

Do not equate many records with many independent pieces of evidence. Thousands of overlapping sliding windows can contain the same cluster of events; they do not provide the same level of support as thousands of independent observations.

A long history may also be unsuitable if the product recently changed its workflow or event logging.

### 4.2. Duplicates and late-arriving events must be handled

A business event should include at minimum:

~~~text
eventId, operationId
tenantId, actorId
objectId, action, outcome
occurredAt, ingestedAt
sourceVersion, schemaVersion
~~~

- Deduplicate by appropriate identifiers, not just by timestamp.
- Define how events arriving after a window closes are handled.
- Distinguish occurrence time from ingestion time.
- Do not trust arbitrary client-supplied timestamps.
- Record revisions or versions when window results change.

If historical data is corrected, produce a new baseline artifact or a new version. Do not silently alter the denominator or statistics of a serving baseline while keeping the same ID.

### 4.3. Avoiding learning from the present and peeking into the future

To score a window ending at `t`, the reference baseline must not have learned from that window itself or any future windows.

An illustrative rule:

~~~text
trainingEnd <= observationStart

all data, labels, and mappings used during replay
must be available as of the time the evaluation assumes
~~~

A safety buffer can be added to wait for data stabilization or inspection labels. That buffer must be documented in the contract.

During backtesting, do not use investigation conclusions obtained a week later as though the system knew them at the time of the event. Later labels can be used to evaluate prediction quality, but must not be fed into features or baseline selection for past scoring runs.

### 4.4. Accepted data is not necessarily benign data

A committed operation only proves that the system accepted it under the controls in place at that time. It does not prove the actor was not being abusive.

Data handling rules are needed:

- Confirmed abusive behavior is excluded or flagged under an audited policy.
- Technically corrupted data is repaired or excluded with a specific reason.
- Incident periods and unusual campaigns are classified by context.
- Unresolved data is handled under an explicit policy, rather than automatically labeled "trusted."

Do not exclude every high data point simply because the current model flags it as anomalous. That approach can create a self-reinforcing feedback loop and erase legitimate shifts that need to be learned.

## 5. Choosing simple models while understanding their limits

### 5.1. Common options

| Method | Suitable when | Watch out for |
| --- | --- | --- |
| Mean and standard deviation | Data is relatively stable with a suitable distribution | Heavily influenced by extreme values |
| Median and MAD | Need a reference less sensitive to distribution tails | MAD can be 0, especially for sparse count data |
| Empirical quantiles | Want to compare against historical percentiles | High percentiles require sufficient supporting data |
| Contextual count models | Event count depends on exposure and time | Must validate assumptions and estimation quality |
| Adaptive averages | Behavior shifts gradually and needs tracking | Prone to learning abuse if updated without controls |

You do not need to start with a complex model. A metric with a clear contract and controlled baseline is usually easier to verify than a powerful model fed ambiguous data.

Do not assume a "99th percentile" can be reliably estimated from just a few dozen samples. Store sample size, quantile computation method, and evaluate stability per cohort.

### 5.2. Median and MAD

For historical values `x_i`:

~~~text
m   = median(x_i)
MAD = median(|x_i - m|)
~~~

MAD measures dispersion around the median. It is generally less dominated by extreme values than standard deviation, though it does not turn contaminated data into trustworthy data. [NIST, Measures of Scale](https://www.itl.nist.gov/div898/handbook/eda/section3/eda356.htm).

A modified Z-score is expressed as:

~~~text
M = 0.6745 × (x - m) / MAD
~~~

NIST presents flagging points with `|M| > 3.5` as potential outliers in its outlier detection guidance. This is not a universal fraud-blocking threshold; the distribution must be checked and calibrated against business data. [NIST, Detection of Outliers](https://www.itl.nist.gov/div898/handbook/eda/section3/eda35h.htm).

For a problem concerned only with spikes in modification counts, the illustrative policy uses the upper tail:

~~~text
M > threshold => anomalous high signal
~~~

If drops also need to be detected, a two-sided policy or a separate detector is required. Do not automatically treat an agent on leave as a fraud incident because their edit count drops to 0.

### 5.3. Manual calculation example

Using a small set to illustrate the calculation:

~~~text
0, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 4

median = 2
MAD    = 1
~~~

If a corresponding window has 8 changes:

~~~text
M = 0.6745 × (8 - 2) / 1
  = 4.047
~~~

With an illustrative threshold of 3.5, the window is flagged for further handling. It does not prove the agent is abusing the system.

The 12-value set above is for arithmetic verification. It does not by itself satisfy the minimum support requirement of a production baseline.

### 5.4. A MAD of 0 does not mean everything is normal

Example:

~~~text
0, 0, 0, 0, 0, 0, 1, 1
~~~

Both median and MAD are 0. The modified Z-score cannot be computed by ordinary division.

Incorrect approaches:

- Catching the division error and returning a score of 0.
- Labeling every `MAD == 0` case as "not anomalous."
- Adding an arbitrarily tiny epsilon without calibration, causing a small change to produce a huge score.
- Automatically falling back to the system-wide mean without recording the fallback.

Acceptable options depending on policy:

- Fall back to a cohort baseline with sufficient support.
- Use a method suited to count data or calibrated absolute thresholds.
- Return `UNSCORABLE_BASELINE` and apply the missing-baseline policy.
- Combine counts with exposure to distinguish rare but legitimate activity.

In the code example later in this lesson, `MAD == 0` produces an unscorable result rather than a fake normal score.

## 6. Cold start, drift, and baseline poisoning

### 6.1. Cold start is missing information, not zero risk

A new actor, new tenant, or newly launched action may lack suitable history.

The result should be able to express:

~~~text
status: INSUFFICIENT_BASELINE
reason: INSUFFICIENT_HISTORY
fallbackScope: APPROVED_COHORT or NONE
support: actual number of windows and days
~~~

A policy may apply initial limits, additional verification, or review for sensitive actions. Avoid both treating every newcomer as fraudulent and letting every newcomer bypass controls due to lack of data.

When transitioning from a cohort baseline to an individual baseline, record the version and evaluate the impact. Do not continuously switch scoring methods per request without leaving an audit trail.

### 6.2. Concept drift requires contextual confirmation

Behavioral rhythms can change because:

- An agent is transferred to another team or takes on new duties.
- A new workflow reduces or increases the required number of steps.
- A business campaign increases volume.
- Another system fails and creates a backlog.
- An abuser gradually increases activity to pull the baseline upward.

Monitoring distribution shifts and data quality helps detect drift. However, drift alone does not indicate whether the cause is legitimate or malicious.

When a business change is confirmed, a new cohort, new metric version, or new baseline can be created. Do not simply disable the detector indefinitely for everyone.

### 6.3. Score first, learn later, and with controls

A dangerous workflow:

~~~text
receive current x
update baseline with x
compare x against the newly updated baseline
~~~

An anomalous value can pull the reference level toward itself.

The workflow should be separated:

~~~text
score using the selected immutable baseline
record decision and observation data
classify quality, context, and inspection results
include only eligible data in the next build cycle
~~~

If an adaptive model is used, limit update velocity, the influence of any single actor, and sample admission criteria. Quarantined data must not silently re-enter merely because it is older than a certain number of days.

Median/MAD does not resist every poisoning technique. If the majority of data is dominated by an abusive source or the cohort was poorly chosen, even robust statistics can produce an invalid reference.

### 6.4. Guarding against multi-identity creation and action splitting

Relying solely on individual baselines can miss distributed behavior:

- Each account performs a small number of actions.
- Multiple accounts target the same group of objects.
- An agent splits activity across multiple accounts.
- One actor increases activity gradually while keeping each window below threshold.

References can be added by tenant, object, resource type, or system-verified links. Linkage signals must have defined quality and context; do not treat a shared IP as conclusive proof that multiple accounts belong to the same person.

Absolute limits and invariants must remain independent. An adaptive baseline must never automatically raise promotion grant limits or approval authorities.

## 7. Baseline lifecycle and versioning

### 7.1. A baseline is an artifact with a contract

A record may include:

~~~text
baselineId, baselineVersion, status
tenantId, baselineScope, cohortDefinitionVersion
metricName, metricVersion, windowSpecVersion
timeContext, timezone
trainingStart, trainingEnd
builtAt, validatedAt, validFrom, validUntil
sampleCount, distinctDays, contributingActors
coverageSummary, exclusionPolicyVersion
estimatorType, estimatorParameters
center, scale, quantiles if present
trainingDataReference, artifactDigest
~~~

Separate parameters describing data from response policies. For example, the baseline stores median and MAD; the policy version decides which score level triggers a review in that context.

Do not mutate the contents of an in-use baseline while keeping the same ID and version. Reproducing a past decision requires knowing the exact artifact used.

### 7.2. State machine for release

~~~mermaid
stateDiagram-v2
    [*] --> CANDIDATE
    CANDIDATE --> VALIDATED: Data and support criteria verified
    VALIDATED --> SHADOW: Shadow scoring without business impact
    SHADOW --> ACTIVE: Approved for release
    CANDIDATE --> REJECTED: Criteria not met
    VALIDATED --> REJECTED: Error or mismatch detected
    SHADOW --> REJECTED: Unsatisfactory results
    ACTIVE --> SUSPENDED: Data or artifact issue
    ACTIVE --> RETIRED: Superseded or end of lifecycle
    SUSPENDED --> RETIRED: Old version decommissioned
~~~

Once `validUntil` expires, the baseline must stop being used for new scoring per the contract, even if a status-update job has not run yet.

When swapping baselines, update the serving reference atomically. A single scoring evaluation pins one version; never take the median from an old version and the MAD from a new version.

Replaying past decisions uses a separate controlled path and historical artifacts. It does not justify using a retired artifact for new decisions.

### 7.3. Shadow mode and pre-release checks

Evaluate at minimum:

- Support levels per cohort, not just total sample count.
- Unscorable rate and fallback rate.
- Alert rate by role, shift, tenant, and exposure level.
- Legitimate operational scenarios that previously caused spikes.
- Known or simulated abuse scenarios.
- Score reproducibility and explainability.
- Sensitivity to data loss, duplicates, and late-arriving events.

Shadow mode must not alter permissions, issue real challenges, trigger compensating actions, or increment live counters. It only evaluates and records under granted access permissions.

## 8. Java example: refusing to score when reference conditions are insufficient

The following code illustrates scoring a closed window using the modified Z-score above. It is not a complete anomaly detection system.

Assume the selector has already verified the correct tenant, actor or cohort, metric, window version, and an artifact eligible for serving. Types and imports are abbreviated.

~~~java
enum DataQuality {
    COMPLETE, PARTIAL, MISSING
}

enum ScoreStatus {
    WITHIN_BASELINE,
    ANOMALOUS_HIGH,
    INSUFFICIENT_BASELINE,
    INVALID_OBSERVATION,
    INCOMPATIBLE_BASELINE,
    UNSCORABLE_BASELINE
}

record Observation(
        long value,
        Instant windowStart,
        Instant windowEnd,
        DataQuality quality) {}

record Baseline(
        String id,
        Instant trainingEnd,
        Instant validFrom,
        Instant validUntil,
        long sampleCount,
        int distinctDays,
        double median,
        double mad) {}

record ScorePolicy(
        long minimumWindows,
        int minimumDays,
        double upperThreshold) {}

record ScoreResult(
        ScoreStatus status,
        Double score,
        String baselineId,
        String reasonCode) {}

ScoreResult score(
        Observation observation,
        Baseline baseline,
        ScorePolicy policy,
        Instant evaluatedAt) {

    if (observation.quality() != DataQuality.COMPLETE
            || observation.value() < 0
            || !observation.windowStart().isBefore(observation.windowEnd())
            || evaluatedAt.isBefore(observation.windowEnd())) {
        return new ScoreResult(
                ScoreStatus.INVALID_OBSERVATION,
                null, null, "OBSERVATION_NOT_READY");
    }

    if (baseline == null
            || baseline.sampleCount() < policy.minimumWindows()
            || baseline.distinctDays() < policy.minimumDays()) {
        return new ScoreResult(
                ScoreStatus.INSUFFICIENT_BASELINE,
                null,
                baseline == null ? null : baseline.id(),
                "INSUFFICIENT_SUPPORT");
    }

    if (baseline.trainingEnd().isAfter(observation.windowStart())
            || evaluatedAt.isBefore(baseline.validFrom())
            || !evaluatedAt.isBefore(baseline.validUntil())) {
        return new ScoreResult(
                ScoreStatus.INCOMPATIBLE_BASELINE,
                null, baseline.id(), "BASELINE_TIME_CONTRACT_MISMATCH");
    }

    if (!Double.isFinite(baseline.median())
            || baseline.median() < 0
            || !Double.isFinite(baseline.mad())
            || baseline.mad() <= 0) {
        return new ScoreResult(
                ScoreStatus.UNSCORABLE_BASELINE,
                null, baseline.id(), "INVALID_OR_ZERO_SCALE");
    }

    double modifiedZ =
            0.6745 * (observation.value() - baseline.median())
            / baseline.mad();

    if (!Double.isFinite(modifiedZ)) {
        return new ScoreResult(
                ScoreStatus.UNSCORABLE_BASELINE,
                null, baseline.id(), "NON_FINITE_SCORE");
    }

    return new ScoreResult(
            modifiedZ > policy.upperThreshold()
                    ? ScoreStatus.ANOMALOUS_HIGH
                    : ScoreStatus.WITHIN_BASELINE,
            modifiedZ,
            baseline.id(),
            "UPPER_TAIL_COMPARISON");
}
~~~

Points to maintain during implementation:

- `score = null` represents the absence of a score, distinct from a score of 0.
- `WITHIN_BASELINE` only means the chosen upper threshold was not exceeded.
- Policy values must be validated upfront: positive minimum support, finite and appropriate threshold.
- Metadata, timestamps, and schema must be thoroughly validated when loading the artifact.
- Exact 30-minute window duration, alignment rules, and scope must be verified by the selector; the function above only illustrates part of the checks.
- Use a trusted backend clock and pin the artifact for the entire scoring evaluation.
- Never catch errors and return `WITHIN_BASELINE`.

`double` here is used for count statistics. If monetary features are added, do not use `double` in place of exact monetary representations in price, balance, or transaction checks.

## 9. Integrating baseline signals into business decisions

### 9.1. Separating observations, scores, and actions

An analysis result may include:

~~~text
observationId, observationVersion
tenantId, entityId, action
metricName, metricVersion
windowStart, windowEnd
dataQuality
baselineId, baselineVersion, baselineScope
supportSummary
scoreStatus, score, direction
policyVersion, evaluatedAt
reasonCodes
~~~

This result describes a past observation. If used to adjust how a new request is handled, a separate business decision bound to that new request must be created.

For example, a policy may specify that after a confirmed high-quality anomalous spike window, subsequent address change requests from that actor must undergo verification or review for a bounded period.

A decision for a new request must be bound to:

~~~text
tenantId + actorId + objectId + action
operationId + requestFingerprint
objectVersion
observationReference + baselineVersion
requiredObligations
validUntil
~~~

Do not treat the score of a just-closed window as proof that all details of a new request have been properly evaluated.

### 9.2. An illustrative response table

| Situation | Possible response |
| --- | --- |
| Within baseline, authorization and invariants valid | Continue normal business flow |
| Anomalous spike, complete data, no other evidence | Log, enrich context, or route to review based on sensitivity |
| Anomaly accompanied by authorization or mandatory state violation | Block because mandatory conditions are violated |
| Insufficient individual baseline, suitable cohort available | Score via fallback, explicitly recording scope and support |
| No baseline or incomplete data | Apply missing-data policy; do not fabricate a safe score |
| Approved legitimate operational event | Use context or a bounded policy session while preserving invariants |

An in-threshold score must not reset a `REVIEW_REQUIRED` status created by another source. Rules for merging decisions and obligations must be defined.

Similarly, an anomaly signal does not automatically grant an investigator permission to read all tenant data. Observation permissions and response permissions must also be scoped.

### 9.3. State machine enforcing review and verification steps

A new request processing flow may look like:

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> CONTEXT_CHECKED: Check authorization and invariants
    CONTEXT_CHECKED --> READY: Policy requires no extra steps
    CONTEXT_CHECKED --> REVIEW_REQUIRED: Review obligation required
    CONTEXT_CHECKED --> VERIFICATION_REQUIRED: Verification obligation required
    CONTEXT_CHECKED --> DATA_UNAVAILABLE: Required data insufficient
    REVIEW_REQUIRED --> READY: Valid review outcome
    VERIFICATION_REQUIRED --> READY: Properly scoped evidence
    DATA_UNAVAILABLE --> CONTEXT_CHECKED: Controlled re-evaluation
    READY --> CONTEXT_CHECKED: Related data changed or decision expired
    READY --> EXECUTING: Atomic operation acceptance
    EXECUTING --> COMPLETED: Succeeded
~~~

Transitions to `READY` only satisfy the corresponding obligations. The execution gate still checks scope, expiration, current permissions, and object state.

Do not allow the client to send `baselineNormal = true` or `reviewDone = true` to transition states. Review and verification outcomes must be server-verifiable evidence.

A request waiting for review needs a deadline and a terminal handling path. Do not let a pending state persist indefinitely or automatically transition to `READY` simply because no one reviewed it in time.

### 9.4. Transactions and idempotency still protect real effects

For an address change:

1. Authenticate and check authorization on the order.
2. Handle the idempotency key scoped by tenant, actor, and action.
3. Read or lock the order and decision to be used under the chosen concurrency model.
4. Verify the order has not been handed over, the version is still current, and obligations are fulfilled.
5. Update the address and operation state.
6. Write the business event and outbox record in the same transaction.
7. Commit.

The event consumer builds observation windows from committed events with appropriate deduplication. Repeated outbox deliveries must not turn one change into multiple changes in the baseline.

A deduplication key can be based on `tenantId + operationId + action + effectType` per contract. Relying solely on event ID is insufficient if a source can emit multiple event IDs for the same effect.

A "within baseline" result does not resolve two concurrent requests modifying the same order or consuming a one-time permission. Locks, conditional versioning, unique constraints, or appropriate atomic mechanisms are still needed.

If an effect is handed off to an external system, a local transaction does not make it atomic with the target system. Use idempotency or reconciliation according to that channel's contract.

### 9.5. Late detection does not automatically revert actions

With a closed-window detector, by the time a window is flagged, the changes inside it may already have completed.

Responses may include auditing related operations, revoking permission for future operations within authority, requiring review, or initiating remediation workflows. Do not assume flagging an anomaly will roll back a committed transaction.

Reverting, if permitted by business rules, is a new action subject to current permissions and checks. For example, an order already dispatched for shipping may no longer allow reverting to the previous address via the same API.

## 10. Testing baselines with business scenarios

### 10.1. Testing calculations and sufficiency conditions

Given an illustrative baseline with median 2, MAD 1, and upper threshold 3.5:

| Observation or condition | Expected result |
| --- | --- |
| x = 2, complete data and support | Score 0, does not exceed upper threshold |
| x = 8, same context | Score 4.047, anomalous high signal |
| Score equals threshold | Does not exceed if contract specifies `>` |
| MAD = 0 | Unscorable by this formula; apply fallback |
| Missing baseline or insufficient days of support | INSUFFICIENT_BASELINE |
| Window not yet closed | Must not be treated as a complete observation |
| Data is PARTIAL or MISSING | Do not score as 0 |
| `evaluatedAt = validUntil` | Baseline is no longer valid for new scoring |
| Training includes the window being scored | Rejected due to data leakage |
| Baseline has a different metric version or scope | Must not be selected as reference |

For the scoring function, use fixed timestamps or an injected clock. Do not wait a real 30 minutes to test a window.

### 10.2. Abuse and data skew test matrix

| Scenario | What to verify |
| --- | --- |
| Retry of a committed operation | Only one effect and one business count |
| Consumer receives the same event multiple times | Does not increment duplicate counts |
| Two different event IDs pointing to the same effect | Handled according to the defined business key |
| Event arrives after window closes | Versioning or correction rule applies; baseline not silently altered |
| Client self-asserts timestamp, role, or tenant | Does not alter trusted context |
| Agent selects another group's baseline | Selector rejects |
| Pipeline drops data for an interval | Does not create fake zero windows |
| No events while pipeline is fully operational | Creates 0 if window is eligible |
| Agent off-shift or unassigned | Not confused with low activity during shift |
| Rate denominator is 0 or very small | Does not generate fake safe rate; preserves support info |
| In-progress window compared against full-window baseline | Detected as incompatible |
| Serving baseline swapped mid-scoring | Single scoring evaluation uses one consistent version |
| Actor generates high volume to inflate baseline | Not automatically admitted wholesale into active reference |
| Multiple actors split activity across same resources | Reference dimensions and supplementary limits tested |
| Role or workflow changes | Cohorts and schemas do not misinterpret history |
| Backtest uses labels obtained after scoring time | Future labels not leaked into features or baseline selection |
| Baseline relaxed while object authorization fails | Authorization still blocks |
| Two concurrent requests both score low | Invariants and idempotency still hold |
| Old review decision reused for new payload | Binding or object version invalidates it |
| Shadow mode re-run multiple times | Produces no side effects and does not mutate live source data |

### 10.3. Time-based testing instead of random sample shuffling

An evaluation split can be structured as:

~~~text
Phase A: build baseline
Phase B: select or calibrate policy
Phase C: evaluate on subsequent chronological data
~~~

Advancing chronologically, each scoring run uses only data available at that point in time. Do not put identical or heavily overlapping windows into both baseline training and evaluation sets and treat them as independent evidence.

Keep periods with product changes, incidents, and campaigns separate to see how the detector behaves in each context. A system-wide average can hide a small cohort being alerted continuously.

### 10.4. Properties to preserve

~~~text
A business effect is not counted multiple times due to retries.

Missing data does not produce a false WITHIN_BASELINE result.

One scoring run uses one artifact and one metric contract.

Future data does not influence past scoring runs
when simulating conditions as of that time.

An anomaly signal does not expand authorization.

A normal signal does not bypass mandatory invariants.

Replaying the same snapshot, baseline, and policy
produces the same result under the published semantics.
~~~

These properties test the business value of the detector, not merely a median calculation function.

## 11. Operational observability and protecting baseline data

### 11.1. Monitor data quality before trusting scores

Useful metric groups:

| Group | Examples |
| --- | --- |
| Coverage | Rates of complete, missing, late, and ineligible windows |
| Baseline support | Number of windows, days, actors, fallback rate |
| Artifact validity | Expired, suspended, schema mismatch, active versions |
| Signal distribution | By cohort, shift, exposure level, and policy version |
| Drift | Shifts in center, dispersion, and incompatibility rate |
| Business impact | Number of reviews, handling time, disruption to valid actions |
| Inspection outcomes | Legitimate anomalies, data bugs, confirmed abuse |

A sudden drop in alerts from a baseline might mean stable behavior, or it might mean data loss, a cohort change, or an erroneously raised threshold. Observe both input data and outputs.

Do not treat every alert as a true positive, nor every executed transaction as benign data. A feedback process with labels and conclusion timestamps is required.

### 11.2. Baselines can reveal sensitive information

Behavioral statistics can reveal work schedules, processing volume, and relationships to business objects.

Apply:

- Role- and tenant-based read authorization.
- Personal data minimization in artifacts, traces, and logs.
- Appropriate retention periods for events, windows, and aggregated statistics.
- Separation of permissions between baseline building and response policy changes.
- Auditing edits to training data, exclusions, and cohort mappings.
- Protecting data references so score viewers do not automatically gain access to all raw events.

Do not put personal IDs or high-cardinality object IDs into public metric labels. Simply hashing an identifier does not make data automatically anonymous.

### 11.3. Handling an untrustworthy baseline

When a faulty data source or suspected poisoning is detected:

1. Stop admitting the affected data into the next baseline build cycle.
2. Flag affected artifacts and stop serving them per policy.
3. Switch to an approved fallback or insufficient-baseline state.
4. Keep mandatory authorization, state, and limit controls intact.
5. Investigate affected observations and decisions.
6. Build a new artifact, run shadow evaluation, and verify before release.

Do not delete traces and rebuild an artifact under the same ID. Nor should all actions be allowed through simply because the detector is paused.

Communicate clearly internally which part was a data error, which was behavioral detection, and what impacted business decisions. This prevents treating an employee as a policy violator merely due to a pipeline bug.

## 12. Decisions to finalize before using a baseline

A verifiable design must be able to answer:

1. Which behavior, unit of count, and window are being described?
2. What data proves a window was fully observed?
3. Is the actor compared against themselves or which cohort, and under which definition version?
4. Is historical data sufficient for support, and is future data excluded?
5. What is the output when MAD is 0, during cold start, or when drift occurs?
6. How is current data scored before entering the next learning cycle?
7. Is the signal used post-event or at a decision gate for new actions?
8. Where do transactions, idempotency, and object-level authorization protect real effects?
9. Can results be explained and replayed using the exact artifact that was served?

A good baseline describes behavior in the proper context and truthfully expresses the level of information the system holds. It supports abuse detection when combined with enforceable business rules, rather than turning observed history into a source of authorization.
