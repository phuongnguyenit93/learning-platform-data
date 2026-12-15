# Recovery completion rate — Measuring account recovery completion rate

## 1. What question should this metric answer?

Users start recovery because of a lost password, MFA factor, passkey, or authenticator device. The system issues challenges, checks evidence, may wait for manual review, and only then allows credential replacement and applies session controls.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, the recovery completion rate helps answer: **among recovery attempts belonging to a defined starting group, how many completed according to the system’s criteria within the observation window?**

This is not the HTTP 200 rate, the provider email acceptance rate, or the correct OTP entry rate. Those milestones can occur before the account is actually recovered.

A high rate also does not prove the process is safe. If the system skips identity verification or removes MFA merely because the requester knows an email address, the rate may rise while account takeover risk increases alongside it.

This lesson belongs to the Metrics chapter and focuses on defining and using the metric. The time windows, table names, and status codes below are illustrative designs; they are not mandatory benchmarks for every service.

## 2. Lock down the counting unit before writing formulas

### 2.1. Request, attempt, case, and account are not the same

| Unit | Example | Risk when used as denominator |
| --- | --- | --- |
| HTTP request | A call to resend a code | Retries inflate the count without a new journey |
| Recovery attempt | An attempt with a backend ID and its own lifecycle | One user can create multiple attempts |
| Recovery case | A case grouping attempts by business rules | Grouping rules can alter the rate |
| Account or user | An account needing recovery | Not every requester is verified as the account owner |

In this lesson, the primary unit is the **canonical recovery attempt**: an attempt durably created by the backend, with a distinct `attempt_id` and a consistent start criterion.

Resending a code within the same attempt does not add to the denominator. When an attempt expires and the user actively opens a new attempt per policy, the new attempt may be counted additionally; this rule must be recorded in the metric contract.

Do not arbitrarily merge attempts just because they share an IP. A corporate network may have many users, while an attacker may rotate IPs continuously.

### 2.2. You must know where “start” is

One illustrative choice is to emit `ATTEMPT_STARTED` when the backend has accepted the request and successfully persisted the attempt.

Under this definition:

- Opening the recovery page without submitting a request is a page view, not an attempt.
- A request rejected before the acceptance point belongs to a separate admission metric.
- Retrying with the same idempotency key returns the same attempt.
- Resending a challenge within an existing attempt does not emit a new start.

If the metric starts at the moment an OTP check succeeds, most earlier obstacles are excluded from the denominator. That may be a post-verification completion rate, but it does not represent the full journey from the beginning.

### 2.3. Define the scope once and version it

A minimal metric contract must specify:

```text
metric_definition_id = recovery_completion_v3
unit = canonical_attempt
start_boundary = durable_attempt_accepted
completion_boundary = policy_completion_committed
cohort_assignment = attempt_started_at
observation_horizon = 72 hours
environment = production
inclusion_policy = accepted_attempts_v2
```

The 72-hour mark is merely hypothetical to explain the measurement method. Different services may need different windows because waiting periods or verification workflows differ.

If you change the start boundary, traffic exclusion rules, or completion criteria, manage the definition change. Do not stitch together two series with different meanings and present them as a continuous series.

## 3. Define completion by committed business outcomes

### 3.1. Do not equate intermediate milestones in the funnel

A journey may include these milestones:

```mermaid
flowchart TD
    A[Attempt accepted] --> B[Challenge issued]
    B --> C[Evidence checked]
    C --> D{Policy decision}
    D -->|Needs review| E[Waiting for review]
    E --> D
    D -->|Eligible| F[Commit authenticator change]
    F --> G[Apply mandatory controls]
    G --> H[Record completion]
    D -->|Denied| I[Ended as denied]
    B --> J[Expired or cancelled]
    C --> J
```

Branches may vary by method. Do not force every attempt through the same OTP or the same document step.

For example, `EVIDENCE_VERIFIED` only states that evidence passed the corresponding check. If the subsequent MFA replacement operation fails, the attempt has not completed under this lesson’s definition.

### 3.2. Completion criteria must be tied to policy

A policy may require:

1. Meeting the method’s verification requirements.
2. Successfully persisting the authenticator change.
3. Invalidating the single-use execution grant.
4. Bringing mandatory session controls into effect.
5. Fulfilling notification requirements under the policy contract.

Only when the required conditions are satisfied does the backend record `RECOVERY_COMPLETED`.

In a distributed system, not all operations fit inside one database transaction. In that case, you need an intermediate state and completion evidence for each condition. Do not emit success merely because a session revocation job was enqueued while old access remains usable.

Notification conditions must also be specific: creating a durable send request, provider acceptance, or actual delivery success are different milestones. Do not claim “read by the user” solely from a successful send callback.

### 3.3. Distinguish recovery from post-recovery sign-in

Within NIST guidance, account recovery concerns losing control of an authenticator needed for the desired authentication level. Changing a password while still able to authenticate with another authenticator is classified as binding a new authenticator. Systems must align on taxonomy before aggregating data. [Source: NIST SP 800-63B-4, Section 4.2](https://pages.nist.gov/800-63-4/sp800-63b.html).

For forgotten password flows, OWASP recommends having users sign in through the normal mechanism after setting a new password, rather than automatically logging them in. Therefore, subsequent login events should be measured separately; do not use auto-issued sessions to inflate the completion rate. [Source: OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

A service may additionally track “post-recovery account usability,” but must clearly state the milestone and denominator for that metric.

## 4. Cohort formulas and observation windows

### 4.1. A cohort is the set of attempts starting in the same interval

Choose a start interval `[a, b)`: inclusive of `a`, exclusive of `b`.

Let `C` be the set of attempts satisfying the metric scope and having:

```text
a <= started_at < b
```

Each attempt appears only once in `C`.

Choose an observation horizon `H`. In the example:

```text
H = 72 hours
deadline(i) = started_at(i) + H
```

An attempt succeeds within the window if:

```text
completed_at is not null
started_at <= completed_at <= deadline
```

This lesson chooses to include the exact deadline boundary. This convention must be consistent across SQL, code, and reports.

### 4.2. Only evaluate completely when data is sufficiently mature

Let:

- `A`: the report snapshot time.
- `W`: the event timestamp through which the pipeline judges data collection complete for the report.
- `W <= A`: complete data does not precede the snapshot time.

The set of attempts that have completed the observation horizon is:

```text
M = { i in C | started_at(i) + H <= W }
```

Then:

```text
S = number of attempts in M completed within H
N = number of attempts in M

RCR(H) = S / N          when N > 0
RCR(H) = no data        when N = 0
```

If displaying as a percentage, multiply the result by 100.

**Numerator and denominator must both come from `M`.** Do not put recent successful attempts in the numerator while excluding recent pending attempts from the denominator.

### 4.3. Track cohort maturity as well

If `|M| < |C|`, the rate above represents only the portion of the cohort that has completed the observation period, not the full cohort result.

Also display:

```text
maturity_coverage = |M| / |C|
```

To publish a cohort day as complete, you can apply the conservative condition:

```text
cohort_end + H <= W
```

When this condition is not yet met, the dashboard must label it “insufficient observation time” or “mature subset,” rather than silently treating young attempts as failures.

If `C` is empty, coverage is also no data; do not automatically turn it into 100%.

### 4.4. Do not divide today’s completions by today’s starts

Suppose today there are:

```text
100 newly started attempts
810 completed attempts
```

Among the 810 completions are many attempts started on earlier days. Dividing `810 / 100 = 810%` is not a cohort completion rate.

It is a ratio between two event streams over a calendar interval. It may help understand backlog processing speed, but it is not the probability that an attempt started today will complete.

Similarly, capping the numerator with `min(completed, started)` only hides the definition error rather than fixing it.

## 5. Full calculation example with 1,000 attempts

Suppose a cohort has matured under a 72-hour window and is classified by status at each attempt’s deadline:

| Outcome at deadline | Attempts |
| --- | ---: |
| Completed within 72 hours | 680 |
| Expired | 120 |
| User cancelled | 40 |
| Denied by policy | 100 |
| Technical failure that ended the attempt | 20 |
| Still pending at deadline | 40 |
| Total | 1,000 |

Result:

```text
RCR(72h) = 680 / 1,000 = 68%
```

The categories in the table are designed to be mutually exclusive. “Technical failure” here refers to a terminal outcome, not every transient retryable error.

If 15 of the 40 pending attempts complete at hour 90, 72-hour completion remains 68%. An eventual completion metric over a longer observation horizon may increase; that is a different metric.

Conversely, if an event actually completed at hour 60 but arrived late in the data warehouse, the 72-hour result may need restatement. You must distinguish **late business completion** from **late pipeline ingestion**.

Do not change an attempt’s business state from `WAITING_REVIEW` to `FAILED` just to close a 72-hour report. “Not completed within H” is a measurement outcome, not necessarily a terminal workflow state.

## 6. Which denominator is being used?

### 6.1. Keep a full-journey metric

Under the illustrative definition, the primary denominator includes accepted attempts within the published scope, including those later denied or incomplete.

This makes the metric reflect friction, abusive behavior, and traffic mix within the accepted set. It does not by itself represent the success rate of legitimate users.

Traffic blocked before attempt creation must be measured with separate admission metrics. If entry blocking policies change, both metric groups must be read together because the traffic entering the primary denominator has changed.

### 6.2. Conditional rates are allowed, but must be named differently

Examples:

```text
RCR_from_accepted_attempt
RCR_after_evidence_verified
RCR_for_predefined_eligible_segment
```

A post-verification rate can be useful for catching bugs in the commit or session control step. However, it does not tell you how many users got stuck before verification.

An “eligible” segment needs clear identification rules, classification timing, and versioning. Do not create a circular definition where “eligible means those who eventually succeeded.”

If an attribute is only known after the outcome, the report must explain the selection bias. Do not call it a segmentation at start time.

### 6.3. Do not identify “real users” with weak signals

Do not treat every attempt not blocked by a bot detector as a legitimate user. Likewise, do not treat every failed attempt as an attacker.

Confirmed fraud labels often arrive late and do not cover all cases. If using labels to re-analyze a cohort, preserve when the label became known and the report restatement rules.

Clearly distinguish:

```text
accepted attempt
attempt that passed verification
attempt inferred as low risk
attempt confirmed as abuse
```

These four groups are not different names for the same set.

## 7. Designing events to count once

### 7.1. Minimal event schema

A completion event might look like:

```json
{
  "event_id": "evt_942",
  "event_type": "RECOVERY_COMPLETED",
  "event_schema_version": 2,
  "metric_definition_id": "recovery_completion_v3",
  "attempt_id": "att_312",
  "tenant_ref": "tenant_example",
  "occurred_at": "2026-11-20T09:30:00Z",
  "ingested_at": "2026-11-20T09:30:04Z",
  "entry_method": "SAVED_RECOVERY_CODE",
  "final_method": "MANUAL_REVIEW",
  "policy_version": "recovery-policy-v8",
  "completion_contract": "policy-completion-v2",
  "state_version": 11,
  "environment": "production"
}
```

This is an illustrative schema only. `entry_method` and `final_method` may differ due to fallback.

`occurred_at` comes from a trusted business system. `ingested_at` indicates when the analytics system received the data. Browser clocks must not decide whether an attempt completed within the window.

Do not put OTPs, passwords, recovery codes, or full reset URLs in the event. Those data are unnecessary for computing the rate.

### 7.2. Count attempts, not event emissions

The pipeline may receive the same event multiple times due to retries. Two layers of deduplication usually need to be separated:

- `event_id` prevents reprocessing the exact same event.
- `attempt_id` plus business constraints ensure an attempt does not have multiple valid completions under the same contract.

If a consumer merely counts `RECOVERY_COMPLETED` rows, one redelivery can create two successes.

The aggregation store should have one canonical row per attempt. That row holds the start timestamp, the backend-confirmed completion timestamp, and the attributes needed for grouping.

If conflicting completions exist for the same attempt, record a data error and reconcile against the business source. Do not arbitrarily take the earliest timestamp in every case just to turn the outcome into a success.

### 7.3. Emit events from durable outcomes

One design pattern is writing the completion outcome and an outbox entry in the same transaction after mandatory conditions are met.

Then a publisher forwards the event to the analytics pipeline. Events may be redelivered; consumers must still be idempotent.

Do not emit completion from a UI button and treat it as the primary source. A page can display success before a backend transaction rolls back, or be forged by a client.

If the backend and analytics store diverge, you need reconciliation metrics and data-repair procedures. Do not use a clean-looking dashboard as proof that the pipeline loses no events.

## 8. Event time, late-arriving data, and report reproducibility

### 8.1. Watermark is not the same as wall-clock time

A report running at 12:00 does not mean every event before 12:00 has arrived. One shard or provider may be lagging.

`data_complete_through` should reflect actual source and ingestion status. If required sources progress at different speeds, you need rules to determine overall completeness.

A latency-distribution-based watermark is still an operational assumption, not an absolute guarantee that no later event can arrive. Therefore, the system needs a restatement policy and data quality labels.

### 8.2. Store the parameters of each computation

A result record can store:

```text
cohort_start
cohort_end
observation_horizon
report_as_of
data_complete_through
metric_definition_id
inclusion_policy_version
source_snapshot_id
computed_at
mature_starts
completed_within_horizon
data_quality_state
```

If only the figure 68% is stored, operators cannot tell which data or window it was computed from.

To reproduce an old report, you need the corresponding snapshot or data history. Querying a mutable table today with last week’s timestamp does not automatically recreate the state the pipeline knew last week.

### 8.3. Do not use ingest time instead of completion time

An attempt that completed at hour 71 but was ingested at hour 73 still belongs to 72-hour successes under this lesson’s event-time definition.

An attempt that completed at hour 73 but was ingested immediately does not belong to 72-hour successes.

Swapping these two timestamps causes pipeline latency to be misinterpreted as user experience.

## 9. SQL example for cohort computation

Suppose there is a snapshot table `recovery_attempt_snapshot`, one row per `attempt_id`. The input data has been reconciled, includes `included_in_primary_metric` per policy, and has `timestamptz` time columns.

The following PostgreSQL query computes the portion of the cohort that has completed the observation horizon. Timestamps and windows are illustrative only:

```sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-20 00:00:00+00' AS cohort_start,
        TIMESTAMPTZ '2026-11-21 00:00:00+00' AS cohort_end,
        TIMESTAMPTZ '2026-11-24 00:00:00+00' AS report_as_of,
        TIMESTAMPTZ '2026-11-23 23:00:00+00' AS complete_through,
        INTERVAL '72 hours' AS horizon
),
cohort AS (
    SELECT
        a.attempt_id,
        a.started_at,
        a.completed_at,
        a.started_at + p.horizon AS deadline,
        a.started_at + p.horizon <= p.complete_through AS mature
    FROM recovery_attempt_snapshot a
    CROSS JOIN params p
    WHERE a.started_at >= p.cohort_start
      AND a.started_at < p.cohort_end
      AND a.environment = 'production'
      AND a.included_in_primary_metric
      AND a.metric_definition_id = 'recovery_completion_v3'
      AND p.complete_through <= p.report_as_of
),
counts AS (
    SELECT
        COUNT(*) AS cohort_starts,
        COUNT(*) FILTER (WHERE mature) AS mature_starts,
        COUNT(*) FILTER (
            WHERE mature
              AND completed_at >= started_at
              AND completed_at <= deadline
        ) AS completed_within_horizon
    FROM cohort
)
SELECT
    cohort_starts,
    mature_starts,
    completed_within_horizon,
    100.0 * completed_within_horizon
        / NULLIF(mature_starts, 0) AS completion_percent,
    100.0 * mature_starts
        / NULLIF(cohort_starts, 0) AS maturity_coverage_percent
FROM counts;
```

`FILTER` restricts input rows for each aggregate; `COUNT(*)` counts rows, while `COUNT(column)` ignores NULL values. These differences matter when `completed_at` can be null. [Syntax source: PostgreSQL — Aggregate Expressions](https://www.postgresql.org/docs/current/sql-expressions.html#SYNTAX-AGGREGATES).

In the example, the full cohort day is not yet mature because the watermark is still one hour short of `cohort_end + horizon`. Do not call the result the complete rate for the whole day if coverage is not yet 100%.

Several limitations must be handled in a real job:

- Invalid parameters must be rejected before querying; conditions inside SQL do not substitute for that validation.
- The snapshot must actually correspond to `report_as_of`, not just be a current table named snapshot.
- Attempt uniqueness must be enforced or verified before `COUNT(*)`.
- `completed_at < started_at` is a data error that must be reported separately, not silently dropped from the numerator.
- Per-tenant analysis requires appropriate filters and access permissions.

Do not replace the denominator with `COUNT(completed_at)`. Doing so excludes unfinished attempts and can produce a false 100%.

## 10. Java example handling windows and empty denominators

The following Java example illustrates the computation over a canonical list already filtered to the right scope. It does not implement ingestion, eligibility classification, or anti-fraud pipelines.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.OptionalDouble;
import java.util.Set;

record RecoveryAttempt(
        String attemptId,
        Instant startedAt,
        Instant completedAt) {
}

record CompletionMeasurement(
        long cohortStarts,
        long matureStarts,
        long completedWithinHorizon) {

    OptionalDouble completionRate() {
        if (matureStarts == 0) {
            return OptionalDouble.empty();
        }
        return OptionalDouble.of(
                (double) completedWithinHorizon / matureStarts);
    }

    OptionalDouble maturityCoverage() {
        if (cohortStarts == 0) {
            return OptionalDouble.empty();
        }
        return OptionalDouble.of(
                (double) matureStarts / cohortStarts);
    }
}

final class RecoveryCompletionCalculator {

    CompletionMeasurement measure(
            List<RecoveryAttempt> canonicalAttempts,
            Instant cohortStart,
            Instant cohortEnd,
            Duration horizon,
            Instant reportAsOf,
            Instant completeThrough) {

        if (!cohortStart.isBefore(cohortEnd)
                || horizon.isZero()
                || horizon.isNegative()
                || completeThrough.isAfter(reportAsOf)) {
            throw new IllegalArgumentException("Invalid metric window");
        }

        Set<String> seenAttempts = new HashSet<>();
        long cohortStarts = 0;
        long matureStarts = 0;
        long completedWithinHorizon = 0;

        for (RecoveryAttempt attempt : canonicalAttempts) {
            Instant start = attempt.startedAt();

            if (start.isBefore(cohortStart)
                    || !start.isBefore(cohortEnd)) {
                continue;
            }

            if (!seenAttempts.add(attempt.attemptId())) {
                throw new IllegalStateException(
                        "Duplicate canonical attempt");
            }

            Instant completion = attempt.completedAt();
            if (completion != null && completion.isBefore(start)) {
                throw new IllegalStateException(
                        "Completion precedes attempt start");
            }

            cohortStarts++;
            Instant deadline = start.plus(horizon);

            if (deadline.isAfter(completeThrough)) {
                continue;
            }

            matureStarts++;
            if (completion != null && !completion.isAfter(deadline)) {
                completedWithinHorizon++;
            }
        }

        return new CompletionMeasurement(
                cohortStarts,
                matureStarts,
                completedWithinHorizon);
    }
}
```

Key points to recognize:

- Cast to `double` before division to avoid integer division.
- Do not use 0% for an empty denominator; `OptionalDouble.empty()` indicates no data.
- Immature attempts do not enter the mature numerator or denominator.
- Completion right at the deadline is counted per the chosen convention.
- Duplicate canonical data throws an error instead of inflating the count.
- A completion after the deadline is not counted in the within-H rate.

Production inputs also require null checks, valid identifiers, timestamp bounds, and dataset size limits. For large datasets, run aggregations in the analytics warehouse rather than loading every attempt into application memory.

This is illustrative lesson code, not a statement that a system has been built or tested.

## 11. Segment to understand causes, not to change the question

### 11.1. Useful analysis dimensions

You can examine completion by:

| Dimension | Question it helps answer |
| --- | --- |
| Method at start time | Does the group entering via recovery code differ from other flows? |
| Risk level determined at entry | Are attempts requiring extra checks getting stuck? |
| Policy version | Did the rate change coincide with a policy change? |
| Challenge delivery channel | Is a particular delivery channel experiencing obstacles? |
| Client platform | Does an app version have a UI bug? |
| Wait-time bucket | Is a backlog pushing more attempts past H? |

Not every dimension is available at entry. If the method is only chosen after the attempt starts, record the classification timestamp or use an appropriate `UNKNOWN_AT_ENTRY` value.

With fallbacks, count each attempt once in the total. “Entry method” and “final method” answer two different questions; do not sum attempts touching each channel and treat that as total unique attempts.

### 11.2. Be careful when mixing different windows

A 30-minute email rate and a 7-day manual review rate cannot be combined and called a single RCR under the same H.

You can display multiple windows per method to understand the completion curve. When comparing totals, state explicitly whether the same window is used or a method-specific set of criteria.

Do not pick a short H for the old version and a long H for the new version and then conclude the new UX is better.

### 11.3. Example where a mix shift lowers the total rate

Suppose two periods use the same definition and window:

| Method | Period A: starts | A: completions | A: rate | Period B: starts | B: completions | B: rate |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Email | 900 | 810 | 90% | 100 | 92 | 92% |
| Manual review | 100 | 50 | 50% | 900 | 495 | 55% |
| Total | 1,000 | 860 | 86% | 1,000 | 587 | 58.7% |

Both methods increased in rate, yet the total dropped because most attempts in Period B shifted to the group with the lower rate.

To analyze the mix effect, you can also compute a standardized result using A’s reference weights:

```text
standardized_B = 0.9 × 92% + 0.1 × 55% = 88.3%
```

The standardized result answers a hypothetical question under the same mix; it does not replace B’s actual rate of 58.7%. Dashboards should display both clearly labeled if this analysis is used.

When combining multiple groups under the same definition, the actual rate is total completions divided by total mature starts. Do not take the simple arithmetic mean of percentages with different sample sizes.

## 12. Keep security metrics alongside the completion rate

### 12.1. High completion can be a bad sign

A change that removes waiting periods or reduces evidence checks can raise RCR. If evaluated on this metric alone, product teams could be incentivized to open a recovery path weaker than normal sign-in.

This must be viewed alongside indicators such as:

- Confirmed takeover incidents linked to recovery.
- Count of “I did not request this change” reports.
- Whether compromised sessions or authenticators remain active.
- Mandatory control execution failures.
- Composition of attempts denied or routed to additional checks.

Each indicator needs its own definition. A suspicious report is not automatically a confirmed incident; do not merge the two labels.

### 12.2. Watch out for incident detection lag

Suppose you want to measure the rate of completions with a confirmed incident within the following 14 days. The denominator must be completions that have had the full 14 days of follow-up, and the numerator must come from that exact set.

Do not divide incidents detected today by completions today. An incident may relate to an older cohort.

Even when measured with the right window, the result remains the **rate of known incidents labeled per process**, not the actual rate of all unauthorized recoveries. Detecting zero incidents does not prove zero incidents occurred.

In this lesson, 14 days is also just an example of a security observation window.

### 12.3. Do not call every completion a “safe recovery”

If business criteria were enforced, you can say the attempt completed per the policy contract. You should not infer that all those attempts belong to the legitimate account owner without independent evidence.

Conversely, an incident confirmed later does not necessarily erase the event that “the workflow completed.” You can keep the historical event and attach the incident label to analyze decision quality.

If you want an incident-adjusted metric, give it a distinct name, window, and version, and explain why historical results may change over time.

## 13. Separate cohort dashboards from near-real-time monitoring

### 13.1. Two tiers serving two purposes

**The operational tier** needs to quickly detect challenge delivery failures, API errors, growing backlogs, or pipeline event loss.

**The cohort tier** needs to answer the completion rate over a consistent observation horizon after data has matured.

Waiting 72 hours to report a provider outage is too late. Yet dividing 5-minute completions by 5-minute starts cannot replace a 72-hour cohort report.

### 13.2. Event counters are useful but do not attach to cohorts automatically

Example operational counters:

```text
recovery_events_total{event="started", method="saved_code"}
recovery_events_total{event="completed", method="saved_code"}
recovery_events_total{event="technical_failure", method="saved_code"}
```

Prometheus describes a counter as a cumulative count that increases and can reset when a process restarts, while warning that each label combination creates an additional time series. [Source: Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/).

A ratio like:

```promql
sum(increase(recovery_events_total{event="completed"}[1h]))
/
sum(increase(recovery_events_total{event="started"}[1h]))
```

only compares two event streams over one hour. It does not match each completion back to its starting cohort, so it must not be labeled `RCR(72h)`.

If the denominator is 0, do not arbitrarily convert it to 100% or use clamping to hide anomalous results.

### 13.3. Do not put attempt identifiers into metric labels

In this design, `attempt_id`, email, phone number, recovery token, and raw IP are not counter labels.

Per-attempt investigation data lives in an event store with appropriate access controls. Time-series metrics only use bounded dimensions chosen for monitoring needs.

Even tenant and policy version require controlling value counts and combinations. Do not put every analysis dimension into the same metric.

Do not arbitrarily sample start or completion events used for the canonical rate. If a source is sampled by another design, estimate and document the methodology; do not present sampled counts as full totals.

## 14. How to read the dashboard and investigate a rate drop

### 14.1. Display enough context

A useful dashboard panel might show:

```text
72-hour Recovery Completion
Cohort start: 2026-11-20, in published reporting timezone
Definition: recovery_completion_v3
Completions: 680
Mature denominator: 1,000
Rate: 68%
Maturity coverage: 100%
Data quality: eligible for publication
Snapshot time and watermark: displayed separately
```

The dates in the example are illustrative only. Event data may be stored in UTC, while local-day cohorts must be converted to the exact UTC interval for the chosen timezone.

Counts must accompany percentages. A 100% rate from two attempts is very different from a 100% rate from tens of thousands of attempts; small data is insufficient for strong conclusions.

There is no natural 90% or 99% target that fits every recovery. Targets must account for method, traffic mix, assurance requirements, and service risk.

### 14.2. Investigate in order of testable hypotheses

When RCR drops, first check whether the definition, horizon, or inclusion policy changed. Next inspect coverage, watermark, and event reconciliation.

If the data is valid, analyze the breakdown by method and policy version. Continue inspecting funnel milestones to pinpoint where users stop or where the system rejects them.

Examples:

| Observation | Hypothesis to check | Next evidence |
| --- | --- | --- |
| Starts surge, completions stay flat | Abusive traffic rose or admission changed | Source distribution and block outcomes |
| Delivery drops before completion | Challenge channel has an outage | Provider responses and latency |
| Evidence passes, completion drops | Commit bug or post-verification control error | Backend events and intermediate states |
| Manual review exceeds H | Backlog or operational schedule shifted | Age of pending cases |
| Only the dashboard drops | Pipeline lost or delayed data | Source reconciliation and watermark |

The table lists hypotheses, not automatic conclusions. A completion drop after a fraud crackdown may come alongside improved safety; examine decision quality and impact on legitimate users.

### 14.3. Evaluate product changes under the same measurement contract

If testing a new UI or method, assign test groups using rules determined before the outcome and keep group assignment stable within an attempt.

Wait until comparison cohorts complete the observation horizon. Do not compare an old group observed for 72 hours with a new group that only has 6 hours.

If retries or fallbacks create different flows, know whether they remain under the original attempt or open a new attempt per the contract. Do not let a UI change inadvertently alter counting logic.

Any evaluation of completion improvement must still watch security metrics and late-arriving data. A rate increase is not a reason to skip verification or auto-change policy.

## 15. Conditions to verify before trusting the result

An RCR computation pipeline should have data checks corresponding to the contract:

| Condition | Skew it can introduce |
| --- | --- |
| One canonical row per attempt | Retries inflate denominator or numerator |
| Completion never precedes start | Clock skew or broken event linking |
| Numerator is a subset of mature denominator | Rates over 100% or cherry-picking fresh successes |
| Empty denominator shows no data | False 0% mistaken for an outage |
| Cohort boundary attempts belong to only one interval | Double-counting across two days |
| Exact-deadline completions follow one convention | SQL and application give different results |
| Event time separated from ingest time | Pipeline errors mistaken for recovery errors |
| Grouping metadata has a defined timestamp | Fallbacks or reclassification alter cohorts |
| Snapshots and definition versions are stored | Old figures cannot be reproduced |
| Corrupted data is surfaced separately | Dropping bad data makes the rate look better |

These items are verification requirements for an implementation, not a report that tests have been run on an existing system.

When reading a completion rate figure, you must be able to trace four components: **counting unit, start boundary, completion criteria, and observation horizon**. Only then can you assess whether a change in the figure comes from user experience, traffic mix, security decisions, or data quality.
