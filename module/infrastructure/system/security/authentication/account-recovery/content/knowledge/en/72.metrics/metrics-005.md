# Recovery abuse rate — Account recovery abuse rate

## 1. What question does measuring abuse answer?

An account recovery system can report a high completion rate while still letting an attacker register a new MFA factor on someone else’s account. Conversely, a surge in blocked requests does not automatically prove the system is safer: there may be more attacks, a rule may have become overly sensitive, or a provider may be causing legitimate users to be misflagged.

In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, **recovery abuse rate** is the family of metrics describing misuse of password, MFA, passkey, or authenticator-device recovery flows. It must support risk assessment, single-use token anti-abuse, identity verification, and post-recovery session controls.

You should not have a single panel labeled “abuse rate” without stating what is being counted. Before using a rate to change policy, you must know:

- Is the numerator suspected, reported, or confirmed?
- Is the denominator HTTP requests, recovery cases, accounts, or completed recoveries?
- Do both datasets share the same time basis and scope?
- Have investigation outcomes had enough time to emerge?
- Is the system measuring attack attempts, blocking decisions, or realized harm?

This lesson constructs a metric suite with clear definitions, collection methods, calculation examples, SQL, and illustrative PromQL. Metric names, thresholds, and time windows are design choices for learning, not a mandatory metrics standard.

## 2. Define “abuse” before writing formulas

### 2.1. Forms of recovery-related abuse

| Category | Example | Possible observable evidence |
|---|---|---|
| Account enumeration | Sending many requests to infer account existence | Query patterns, response differences, target sets |
| Harassment | Repeatedly sending recovery emails or SMS to others | Request frequency, account-owner complaints |
| Token guessing or replay | Brute-forcing tokens, reusing consumed links | Verification codes, challenge IDs, consumption state |
| Account-owner impersonation | Supplying info to pass verification | Investigation records, evidence-source linkage |
| Support abuse | Pressuring support to remove MFA or change recovery channel | Support cases, approvals, and actual actions |
| Takeover via recovery | Unauthorized actor registers authenticator or regains session | Investigation findings linked to recovery attempt |
| Resource abuse | Generating load, exhausting notification or provider quotas | Traffic, cost, and correlated repetitive behavior |

Not every OTP typo, expired token, or VPN user is abuse. Technical signals must be interpreted in context.

One campaign may span multiple categories. If a metric counts **cases with at least one form of abuse**, each case counts only once in the numerator. The sum of per-category counts can exceed unique cases; dashboards must state when categories overlap.

### 2.2. Distinguish signals from conclusions

Separate the following tiers:

| Tier | Meaning | Must not be auto-inferred |
|---|---|---|
| `SIGNAL` | Observation such as rising requests or repeated bad tokens | Requester is definitely an attacker |
| `SUSPECTED` | Rule or reviewer flags for attention | Abuse is confirmed |
| `REPORTED` | Report received of unauthorized recovery | Every report is accurate or fully investigated |
| `CONFIRMED_ABUSE` | Conclusion reached under defined criteria and authority | All abuse in the population has been detected |
| `CONFIRMED_LEGITIMATE` | Concluded as valid request per labeling process | Every unreported request is also legitimate |
| `INCONCLUSIVE` | Reviewed but insufficient evidence to conclude | Can be arbitrarily counted in the clean group |
| `PENDING` | No final conclusion yet | Definitely no abuse |

“Successful recovery” is a technical workflow outcome. It is not automatically a `CONFIRMED_LEGITIMATE` label; an account takeover is precisely a technically successful yet unauthorized recovery.

NIST SP 800-63-4 distinguishes metrics for recovery attempts, suspected, reported, and confirmed unauthorized access or fraud in continuous evaluation programs. This lesson applies that distinction specifically to recovery; the formulas below have custom-defined denominators rather than copying one generic ratio across all transactions. [NIST SP 800-63-4 — Performance Metrics](https://pages.nist.gov/800-63-4/sp800-63/dirm/#performance-metrics)

## 3. Choose the counting unit and keep it consistent across numerator and denominator

### 3.1. Request, case, and account are three different populations

Suppose a user opens one recovery case, resends a notification twice, and enters an OTP three times. Another campaign sends 5,000 HTTP requests but only creates 50 cases due to entry-gate limits.

You can count:

- **Request**: an endpoint call observed at a defined boundary.
- **Case**: an initiation and continuation of a recovery workflow with a server-managed ID.
- **Account**: an internally resolved target account.
- **Challenge**: a challenge or code issued within a case.
- **Completion**: a flow confirmed complete per business definition.
- **Campaign**: a cluster of behavior investigated as related.

Do not divide blocked requests by created cases and call it the abusive case rate. That ratio can exceed 100% because the two units differ.

For “case abuse rate,” a case is the base unit. One case with 20 token guesses does not become 20 cases. If an attacker deliberately opens 20 new cases, that is 20 cases by definition, while a separate per-account or per-campaign metric may also be needed.

### 3.2. Intake boundary affects the denominator

If cases are created only after passing a bot filter, requests blocked beforehand do not exist in the case population. Therefore, keep separate metrics for:

```text
Edge traffic
    -> requests admitted to recovery
    -> cases created
    -> challenges and decisions
    -> recovery completions
    -> post-event investigation outcomes
```

Do not look at a low case rate and conclude there is no attack at the edge. Likewise, do not treat every request blocked by a bot filter as confirmed abuse.

The system can track intakes where no account was resolved using an appropriate internal reference. Never introduce public differences in IDs or responses that inadvertently reveal whether an account exists.

### 3.3. Minimal measurement contract

A metric definition should include:

```yaml
name: observed_confirmed_recovery_case_abuse_ratio
unit: recovery_case
cohort_time_field: initiated_at
numerator: distinct_cases_with_confirmed_abuse_as_of_snapshot
denominator: distinct_cases_in_cohort
observation_horizon: explicitly_recorded
scope: explicitly_recorded
label_policy_version: explicitly_recorded
exclusions: explicitly_recorded
zero_denominator: no_data
```

The contract also requires data sources, owner, deduplication rules, acceptable latency, and how reports are restated when labels change.

## 4. A suite of ratios to use instead of one vague number

Let:

- `C(W)`: set of cases initiated in window W.
- `N`: number of unique cases in that set.
- `S`: number of cases flagged suspected under the chosen definition.
- `A`: number of cases confirmed as abuse as of the snapshot.
- `L`: number of cases confirmed as legitimate as of the snapshot.
- `R`: number of cases with an abuse report, per report-intake rules.
- `K`: number of cases in the cohort that completed recovery as of the snapshot.
- `U`: number of cases in K confirmed as unauthorized completions.

All numerators are subsets of their corresponding populations. The “snapshot” timestamp is when data is frozen for computation, not necessarily the current moment.

### 4.1. Suspected ratio

```text
Suspected case ratio = S / N
```

You must specify whether `S` means suspected at initial assessment or flagged at any step during the observation window. These two definitions cannot be mixed.

This ratio reflects detector signaling. It can rise when attacks increase, when rules become more sensitive, or when user behavior shifts.

### 4.2. Cohort-wide observed confirmed abuse ratio

```text
Observed confirmed abuse ratio = A / N
```

This is the **known** abuse share in the cohort under the current investigation process. If uninvestigated, missed, or unreported cases remain, do not call it the true abuse rate of the entire system.

To compare weeks, maintain identical definitions, scopes, observation times, and label quality.

### 4.3. Abuse ratio among adjudicated cases

```text
Adjudicated abuse ratio = A / (A + L)
Determinate-label coverage = (A + L) / N
```

The first ratio answers a different question: among cases with a determinate abuse or legitimate conclusion, how many were abuse? It does not automatically represent all cases if investigations focus on high-risk groups.

Always display coverage alongside it. `INCONCLUSIVE` and `PENDING` must never be silently placed into `L`.

### 4.4. Reported case ratio

```text
Reported case ratio = R / N
```

One case generating multiple complaint calls is still one reported case in this calculation. Total call volume is a separate workload metric.

Retracted or amended reports require history and snapshot rules. Never overwrite old data without preserving the ability to reproduce published reports.

### 4.5. Unauthorized completion ratio

```text
Confirmed unauthorized completion ratio = U / K
Unauthorized completions per 10,000 completions = 10,000 * U / K
```

This metric focuses on severe impact: recovery that completed without authorization. It differs from both attempted abuse rates and block rates.

If you want a window based on `completed_at` rather than `initiated_at`, define a new completion-based cohort and draw both numerator and denominator from it. Do not divide `U` from older cases discovered today by `K` from newly completed cases today.

### 4.6. Block ratio is an action metric

```text
Blocked case ratio = distinct_cases_with_block / N
```

A challenged case is not necessarily blocked; a case may pass the challenge and continue. If defining “block” as the initial decision, use the same evaluation timing for the denominator.

A high block rate is not automatically a success. Also watch leaked abuse, hindered legitimate users, recovery times, and support workload.

## 5. Calculation example on the same cohort

Suppose a cohort has 10,000 recovery cases. At an explicitly recorded snapshot, current labels are distributed as follows:

| Conclusion label | Cases |
|---|---:|
| `CONFIRMED_ABUSE` | 100 |
| `CONFIRMED_LEGITIMATE` | 7,900 |
| `INCONCLUSIVE` | 500 |
| `PENDING` | 1,500 |
| Total | 10,000 |

Additionally:

- 800 cases were flagged suspected under “flagged during the observation period.”
- 7,000 cases completed recovery as of the snapshot.
- Among those 7,000 completed cases, 12 were confirmed as unauthorized completions.
- All counts are deduplicated by the same case key.

### 5.1. Ratios do not substitute for one another

```text
Suspected case ratio:
800 / 10,000 = 8%

Observed confirmed abuse ratio:
100 / 10,000 = 1%

Adjudicated abuse ratio:
100 / (100 + 7,900) = 1.25%

Determinate-label coverage:
(100 + 7,900) / 10,000 = 80%

Confirmed unauthorized completion ratio:
12 / 7,000 ≈ 0.1714%

Unauthorized completions per 10,000 completions:
10,000 * 12 / 7,000 ≈ 17.14
```

The 12 unauthorized completions are a subset of the 100 confirmed abuse cases in this example. The remaining 88 cases cannot automatically be called “successfully blocked attacks”: some may be incomplete, abandoned, or harassment.

Similarly, 800 suspected cases are not 800 confirmed abuse cases.

### 5.2. What remains unknown?

There are 2,000 cases in `INCONCLUSIVE` or `PENDING`. Assuming provisionally that determinate labels are accurate and unchanged, abuse counts could range from 100 to 2,100 depending on the undetermined cases, corresponding to 1% to 21%.

This is merely a bound from undetermined cases, **not a statistical confidence interval**, and not a forecast that the true rate sits near either end. If labels can be wrong or missed, even the assumptions of this bound no longer hold.

A dashboard that prints only “abuse = 1%” while hiding 20% undetermined cases makes readers overconfident.

### 5.3. Checking the quality of suspicion flags

Suppose the 800 flagged cases are distributed as follows:

| Suspicion flag | Confirmed abuse | Confirmed legitimate | Inconclusive | Pending | Total |
|---|---:|---:|---:|---:|---:|
| Yes | 80 | 100 | 200 | 420 | 800 |
| No | 20 | 7,800 | 300 | 1,080 | 9,200 |
| Total | 100 | 7,900 | 500 | 1,500 | 10,000 |

Within the determinately labeled set:

```text
Flag precision among labeled cases:
80 / (80 + 100) ≈ 44.44%

Detection rate among confirmed abuse cases:
80 / (80 + 20) = 80%

Flagged rate among confirmed legitimate cases:
100 / 7,900 ≈ 1.27%

Determinate-label coverage within flagged group:
(80 + 100) / 800 = 22.5%
```

Do not call `80 / 800 = 10%` precision when 620 flagged cases remain undetermined. That is only the share of flagged cases confirmed as abuse at the snapshot.

Label-based ratios can be skewed if investigations prioritize flagged cases. To estimate quality across the full population, you need a sampling plan that evaluates unflagged cases too, with proper access controls and data protections.

## 6. Time windows, cohorts, and late-arriving labels

### 6.1. Two important clocks

A case may occur on day 01, be reported by the account owner on day 05, and be confirmed by investigators on day 10.

Distinguish:

- `occurred_at`: when the behavior or outcome occurred.
- `recorded_at`: when the system learned and recorded the information.

For investigation labels, you can also store `decided_at` and version. Do not use batch processing time to replace all timestamps.

If you want to answer “what did we know on day 06?”, do not use a label only recorded on day 10. If you want to re-evaluate day 01’s cohort with current knowledge, you may use new labels, provided you call it a restated report.

### 6.2. Three valid but distinct reporting views

| View | Question | Must document |
|---|---|---|
| By detection time | How many incidents were detected today? | May relate to cases initiated before today |
| Cohort as of current snapshot | What labels do cases initiated in W have as of T? | W, T, cohort age, and coverage |
| Cohort at fixed age | What outcome did each case have at H days of age? | H and rules for labels known by that point |

Choosing H = 14 days is merely hypothetical. To compute “known when the case is 14 days old,” each case uses only information recorded up to `initiated_at + 14 days`. A label arriving on day 15 must not be pulled backward into the day-14 snapshot.

If instead you want “outcomes occurring within 14 days and investigated later,” set two separate limits: the outcome occurrence window and the label cutoff time. Do not give both definitions the same name.

### 6.3. Immature cohorts are not clean data

A rollout live for two days may have zero complaints yet. That does not prove abuse dropped compared to a rollout observed for one month.

Dashboards should mark immature cohorts `PROVISIONAL` per definition, display reporting and investigation lag distributions, and keep a matured report for comparison.

Never force all pending labels to legitimate on publication day. Publish known counts, coverage, and result limitations instead.

## 7. Data pipeline and label quality

### 7.1. Data sources to join

A general architecture:

```mermaid
flowchart LR
    E[Edge and intake] --> F[Event ledger]
    R[Recovery service] --> F
    C[Challenge and token service] --> F
    S[Session and authenticator service] --> F
    H[Support and investigations] --> L[Label history]
    F --> D[Case deduplication and normalization]
    L --> D
    D --> W[Cohort analysis]
    W --> B[Dashboard with coverage and snapshot]
```

Operational metrics can flow directly from services to monitoring. Cohort analysis requires a ledger and versioned labels to reconstruct data.

### 7.2. Minimal event schema

Example using synthetic data:

```json
{
  "eventId": "evt_demo_417",
  "tenantRef": "tenant_demo",
  "recoveryCaseId": "rc_demo_85",
  "eventType": "RECOVERY_INITIAL_ASSESSMENT",
  "recoveryMethod": "MFA_RECOVERY",
  "assessment": "SUSPECTED",
  "decision": "REVIEW",
  "policyVersion": "recovery-policy-v6",
  "occurredAt": "2026-11-24T02:00:00Z",
  "recordedAt": "2026-11-24T02:00:01Z",
  "schemaVersion": 1
}
```

The ledger may need other fields depending on architecture, but must not contain OTPs, reset tokens, cookies, recovery codes, or secret keys. Correlation IDs without authentication privileges are usually preferable to storing token values.

Data such as IPs or devices must be collected, used, and retained strictly per defined purposes; do not turn metrics into an unbounded tracking store.

### 7.3. One case, many events, many label versions

Business keys should include tenant and case. Delivery deduplication uses `eventId`, while case-count deduplication uses the case key; these are two separate tasks.

An event redelivered by an outbox retry must not increment case counts. A label updated from suspected to confirmed likewise does not create a new case.

Label history should record:

```text
tenant_ref
recovery_case_id
label_version
adjudication_status
abuse_outcome
label_policy_version
evidence_ref
recorded_at
reviewer_ref
```

`abuse_outcome` helps separate attempts, harassment, and unauthorized completed recoveries. Labels about requester intent or authority should not be equated with risk engine decisions.

### 7.4. Labeling and calibration rules

Specify which sources are trustworthy enough to conclude, evidence thresholds, dispute resolution, who may edit, and when cases are re-evaluated.

A signal like “IP is on a risk list” should not both auto-create a confirmed label and be used to prove an IP-based rule has high precision. That is circular validation.

To reduce bias, evaluate samples across different groups, conduct independent procedural reviews, and document sampling methods. Under uneven sampling, raw sample rates are not automatically population rates; apply appropriate weighting/estimation methods.

### 7.5. Companion data quality metrics

Monitor at least:

- Rate of missing case IDs, methods, or policy versions.
- Count of duplicate event deliveries and suspected mis-split cases.
- Event latency and label latency.
- Label coverage by recovery method, tenant group, and support channel.
- Rate of labels revised or disagreed upon after review.
- Case count discrepancy between operational source and analytics store.
- Rate of completions failing to join with related decisions or labels.

If the investigation pipeline stops receiving data, confirmed abuse can drop artificially. Data-quality alerts must help viewers spot that situation.

## 8. Illustrative SQL: cohort calculation by snapshot

Suppose the analytics warehouse has three tables:

- `recovery_cases`: one row per `(tenant_ref, recovery_case_id)`, with `initiated_at`, `recorded_at`, and `recovery_method`.
- `recovery_completion_events`: delivery-deduplicated completion events, with occurrence and recording timestamps.
- `recovery_case_adjudications`: append-only versioned label history, with `adjudication_status`, `abuse_outcome`, and `recorded_at`.

The example uses PostgreSQL syntax. Parameters `:tenant_ref`, `:start_at`, `:end_at`, and `:as_of` are named parameters bound by the data access layer, not strings concatenated directly from input.

Input invariant: `start_at < end_at <= as_of`. All timestamps are normalized consistently, such as using timezone-aware timestamps.

```sql
WITH cohort AS (
    SELECT
        tenant_ref,
        recovery_case_id,
        recovery_method
    FROM recovery_cases
    WHERE tenant_ref = :tenant_ref
      AND initiated_at >= :start_at
      AND initiated_at < :end_at
      AND recorded_at <= :as_of
),
ranked_labels AS (
    SELECT
        a.tenant_ref,
        a.recovery_case_id,
        a.adjudication_status,
        a.abuse_outcome,
        ROW_NUMBER() OVER (
            PARTITION BY a.tenant_ref, a.recovery_case_id
            ORDER BY a.recorded_at DESC, a.label_version DESC
        ) AS rn
    FROM recovery_case_adjudications a
    JOIN cohort c
      ON c.tenant_ref = a.tenant_ref
     AND c.recovery_case_id = a.recovery_case_id
    WHERE a.recorded_at <= :as_of
),
completed_cases AS (
    SELECT DISTINCT
        e.tenant_ref,
        e.recovery_case_id
    FROM recovery_completion_events e
    JOIN cohort c
      ON c.tenant_ref = e.tenant_ref
     AND c.recovery_case_id = e.recovery_case_id
    WHERE e.completed_at <= :as_of
      AND e.recorded_at <= :as_of
),
per_case AS (
    SELECT
        c.tenant_ref,
        c.recovery_case_id,
        c.recovery_method,
        COALESCE(a.adjudication_status, 'PENDING') AS label,
        a.abuse_outcome,
        (k.recovery_case_id IS NOT NULL) AS completed
    FROM cohort c
    LEFT JOIN ranked_labels a
      ON a.tenant_ref = c.tenant_ref
     AND a.recovery_case_id = c.recovery_case_id
     AND a.rn = 1
    LEFT JOIN completed_cases k
      ON k.tenant_ref = c.tenant_ref
     AND k.recovery_case_id = c.recovery_case_id
),
counts AS (
    SELECT
        COUNT(*) AS total_cases,
        COUNT(*) FILTER (
            WHERE label = 'CONFIRMED_ABUSE'
        ) AS abuse_cases,
        COUNT(*) FILTER (
            WHERE label = 'CONFIRMED_LEGITIMATE'
        ) AS legitimate_cases,
        COUNT(*) FILTER (
            WHERE label = 'INCONCLUSIVE'
        ) AS inconclusive_cases,
        COUNT(*) FILTER (
            WHERE label = 'PENDING'
        ) AS pending_cases,
        COUNT(*) FILTER (
            WHERE completed
        ) AS completed_cases,
        COUNT(*) FILTER (
            WHERE completed
              AND label = 'CONFIRMED_ABUSE'
              AND abuse_outcome = 'UNAUTHORIZED_COMPLETION'
        ) AS unauthorized_completed_cases
    FROM per_case
)
SELECT
    *,
    1.0 * abuse_cases
        / NULLIF(total_cases, 0) AS observed_confirmed_abuse_ratio,
    1.0 * abuse_cases
        / NULLIF(abuse_cases + legitimate_cases, 0)
        AS adjudicated_abuse_ratio,
    1.0 * (abuse_cases + legitimate_cases)
        / NULLIF(total_cases, 0) AS determinate_label_coverage,
    1.0 * unauthorized_completed_cases
        / NULLIF(completed_cases, 0)
        AS unauthorized_completion_ratio
FROM counts;
```

### 8.1. Why are the intermediate CTEs needed?

`ranked_labels` selects exactly the latest known label at the snapshot. Joining the entire label history directly onto cases would count the same case multiple times.

`completed_cases` also collapses data to one row per case. Multiple retries or post-completion notifications must not multiply the denominator.

`recorded_at <= as_of` prevents using information only known after the snapshot. `completed_at <= as_of` simultaneously blocks outcomes occurring after the reported point.

`NULLIF` returns an undefined ratio when the denominator is 0. Dashboards should show `NO_DATA`, not turn it into 0% and paint it green.

Window functions and aggregate `FILTER` syntax are documented in PostgreSQL. [PostgreSQL — Window Functions](https://www.postgresql.org/docs/current/tutorial-window.html), [PostgreSQL — Aggregate Expressions](https://www.postgresql.org/docs/current/sql-expressions.html#SYNTAX-AGGREGATES)

### 8.2. Limitations to keep explicit

The query above captures a cohort initiated in W with knowledge as of T. It does not automatically produce a snapshot at fixed age H per case. To measure at age H, include `initiated_at` in `cohort` and apply a per-case cutoff for both labels and completions.

The query also assumes case facts are not silently mutated and label enums are controlled. If the system allows editing foundational fields, keep data history or snapshots sufficient to reconstruct state.

An `UNAUTHORIZED_COMPLETION` label that fails to join with a completion event is a data-quality error to investigate, not something to ignore so a low ratio looks good.

Tenant must be bound from an authorized scope. Having `tenant_ref = :tenant_ref` does not protect anything if clients can pick arbitrary tenants without service-level authorization checks.

## 9. Operational metrics with Prometheus

### 9.1. Separate rapid monitoring from cohort conclusions

Monitoring needs to spot changes in minutes. Confirmed abuse reporting typically requires late-arriving labels and revision capabilities. Do not force both into a single counter.

An illustrative counter:

```text
recovery_initial_assessments_total{
  method="MFA_RECOVERY",
  assessment="SUSPECTED",
  decision="REVIEW"
}
```

The counter increments when a case records its **initial assessment decision**. Each case has only one initial assessment per business definition; re-assessments use a different metric.

The ratio from this counter is “suspected at initial assessment.” It differs from “flagged at any step” in the cohort example. Never compare the two directly without documenting the difference.

### 9.2. Compute ratios over the same population

Illustrative PromQL:

```promql
sum by (method) (
  rate(recovery_initial_assessments_total{
    assessment="SUSPECTED"
  }[15m])
)
/
sum by (method) (
  rate(recovery_initial_assessments_total[15m])
)
```

The result is a ratio from 0 to 1 when data and definitions are consistent; the UI can multiply by 100 to display percentages.

Applying `rate()` per time series before `sum` handles counter resets accurately per source. Prometheus docs also note that `rate()` is an average per-second rate of increase with extrapolation over the window; it is not an exact case ledger. [Prometheus — rate()](https://prometheus.io/docs/prometheus/latest/querying/functions/#rate)

To view estimated observations in the window:

```promql
sum by (method) (
  increase(recovery_initial_assessments_total[15m])
)
```

Do not use `clamp_min(denominator, 1)` just so a dashboard always shows a tidy number. Zero denominators, absent series, and insufficient data must be handled as no-data states alongside telemetry health checks.

### 9.3. Counters do not replace the ledger

A committed case might not be scraped before a process stops. An event redelivered to a consumer can double-increment a metric if not handled properly.

Therefore:

- The business source must define and prevent duplicate event generation.
- Monitoring is a near-real-time signal with known measurement limits.
- Cohort reports use the ledger and deduplicate by the appropriate key.
- Reconcile discrepancies between monitoring observations and business records.

If exporting a confirmed abuse snapshot, use a gauge for the snapshot’s counts or ratios together with the timestamp of the last successful update. Revised investigation labels can shrink snapshot counts; do not try to represent that current state with a monotonic counter.

### 9.4. Labels must have a controlled value set

Labels to consider:

- `method`: defined recovery type.
- `assessment`: a small enum.
- `decision`: `allow`, `challenge`, `review`, or `block`.
- `rollout_group`: `control` or a small set of managed rollout groups.

Do not use email, account ID, case ID, token, IP, or device fingerprint as labels. Hashing them still leaves high cardinality and linkability; hashing solves neither problem.

Prometheus warns that every label combination creates a time series and advises against unbounded dimensions like user IDs or emails. In this design, detailed investigation goes through a separate access-controlled data store. [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/)

With 5 methods, 2 assessments, and 4 decisions, those three dimensions alone create up to 40 combinations per infrastructure label set. Adding unbounded tenants or rule IDs can cause series counts to explode rapidly.

## 10. Actionable dashboards and alerts

### 10.1. A minimal dashboard

Display side by side:

| Area | Contents |
|---|---|
| Traffic | Edge requests, intake, cases, and completions |
| Rapid signals | Initial suspicion, `challenge`/`review`/`block` decisions |
| Cohort conclusions | Confirmed abuse, reported, unauthorized completions |
| Data reliability | Coverage, cohort age, label lag, provisional status |
| User impact | Completions, abandonment, wait times, complaints, and support |
| Pipeline quality | Missing events, dedup, snapshot updates, and source reconciliation |

Every ratio panel needs numerator count, denominator count, window, and last updated timestamp. “1% with 100/10,000 cases” means something very different from “1% with 1/100 cases.”

### 10.2. Rapid-signal alerts

Illustrative example for one method:

```text
15-minute initial suspicion rate > 15%
AND observations in window >= 100
AND condition persists for 10 minutes
```

These numbers are examples only. Choose thresholds based on each flow’s baseline, volume, impact severity, and alert-handling cost.

Beyond ratios, watch absolute counts and growth rates. A campaign can keep a ratio looking normal by inflating the denominator sharply.

For unauthorized completed recovery on a privileged account or a high-impact incident, immediate severity-based investigation may be required. Never use a “minimum 100 cases” condition to automatically ignore a single critical event.

### 10.3. Post-alert runbook

A runbook may include:

1. Check data sources, scrapes, event lag, and schema changes.
2. Identify whether the increase is at requests, cases, challenges, or completions.
3. Segment by method, channel, rollout, and appropriate risk tiers.
4. Check recent rule or policy changes.
5. Cross-check support, user reports, and authoritative investigative evidence.
6. Determine whether unauthorized completions occurred or only signals/provider errors.
7. Apply mitigations per approved playbook.
8. Monitor impact on both abuse and legitimate users.

Never automatically disable MFA, weaken verification, or remove waiting periods just to pull alert rates down. Control changes must be evaluated against system risk and scope.

## 11. Segmentation and policy comparisons

### 11.1. Aggregate rates can hide flow mix

Segments to consider include:

- Password, MFA, passkey, and lost-device recovery.
- Self-service vs. manual support.
- Standard accounts vs. privileged accounts.
- Managed rollout groups or policy versions.
- Tenant groups or operating regions aligned with analysis purposes.

Do not overload monitoring with too many dimensions. Granular analysis can happen in the data warehouse under matching access controls and retention limits.

Hypothetical example:

| Method | Cases before | Abuse before | Rate before | Cases after | Abuse after | Rate after |
|---|---:|---:|---:|---:|---:|---:|
| Password recovery | 10,000 | 100 | 1% | 1,000 | 5 | 0.5% |
| Assisted recovery | 1,000 | 200 | 20% | 10,000 | 1,000 | 10% |
| Total | 11,000 | 300 | 2.73% | 11,000 | 1,005 | 9.14% |

Rates fell in every method, yet the aggregate rate jumped because volume shifted heavily toward the method with a higher abuse rate. This is a population-mix effect; you cannot conclude from the total panel alone.

These numbers are not real benchmarks. Comparisons also require equivalent coverage and label age; the table only illustrates aggregation arithmetic.

### 11.2. Do not take a simple average of ratios

For two groups with `A1/N1` and `A2/N2`, the overall case-level rate is:

```text
(A1 + A2) / (N1 + N2)
```

Not:

```text
(A1/N1 + A2/N2) / 2
```

The second formula weights both groups equally despite vastly different case counts. It is only appropriate if the goal is genuinely an unweighted group average and it is named and explained as such.

### 11.3. Evaluating a policy change

Before comparing, verify:

- Did the abuse definition, unit, or denominator change?
- Are observation windows and label latencies comparable?
- Did traffic change sources or shift from self-service to support?
- Did investigation capacity expand or shrink?
- Did a provider suffer an outage causing retries or dropped signals?
- Did the policy change how cases are created, altering the denominator?

A rollout can raise confirmed abuse because detection improved. Another rollout can lower it because reports stopped being captured or processed. Rely on supplementary evidence and evaluation design rather than interpreting every rate change as causality.

### 11.4. There is no universal “good abuse rate”

A low-volume, high-privilege, high-impact flow requires different evaluation from a consumer password-reset email flow.

Rates must sit alongside incident counts, damage severity, detection capability, and user friction. A goal of solely “reducing abuse rate” can be gamed by inflating the denominator, changing definitions, or avoiding investigations.

## 12. Sampling, uncertainty, and limits of conclusions

### 12.1. Small samples and rare events

One case out of 5 is 20%; one case out of 50,000 is 0.002%. Do not react solely to a ratio’s color while ignoring counts, severity, and confidence.

When extrapolating from a sample, state the methodology and assumptions. Cases in the same campaign may be correlated, so do not assume every case is an independent observation. Sampling uncertainty intervals also do not fix mislabeling or investigation bias.

### 12.2. No reports does not mean no victims

A user may miss notifications, fail to notice changes, or not know how to complain. Support may handle an incident without linking it back to the right recovery case.

Measure report intake and linkage coverage rather than treating silence as a legitimate label. User feedback is part of observation, not the whole truth.

### 12.3. Balancing anti-abuse with recoverability

If every case is blocked, some completed-abuse metrics may look near zero while real users cannot recover their accounts.

Read the recovery abuse rate alongside:

- Completion rate of the confirmed-legitimate group, with label limitations stated.
- Escalation-to-support rate and handling time.
- Rate of users wrongly blocked or challenged within evaluated groups.
- Complaints, accessibility, and retry counts.
- Post-recovery impact, including unrevoked sessions or unauthorized authenticators.

Do not call the challenge rate the false-positive rate. False positives require defining positives and having a reliable reference label for legitimate cases; many challenged cases still complete normally.

## 13. Data protection and preventing metrics from becoming an abuse channel

Recovery dashboards can reveal which accounts are under attack, how rules operate, and which groups are easiest to impersonate. Enforce appropriate permissions for both aggregate and drill-down data.

A sound design should:

- Use explicit allowlisted schemas for fields and enums; never copy raw request bodies.
- Keep tokens, OTPs, recovery codes, and cookies out of metrics, logs, and traces.
- Separate identifiable investigation data from aggregate monitoring.
- Define purpose, retention limits, and access controls for case/account mappings.
- Avoid exposing tiny buckets that could identify an individual.
- Audit exports and access to detailed evidence.
- Establish data disposal procedures once purpose or retention ends.

Never alter public recovery messages based on abuse labels in ways that reveal account existence or MFA enrollment. Internal metrics serve detection; they must never become an oracle for endpoint callers.

## 14. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Counting wrong tokens as confirmed abuse | Equating user mistakes with attacks | Separate signal, suspicion, and adjudication |
| Requests as numerator, cases as denominator | Meaningless ratio or >100% | Keep the same unit |
| Joining full label history | Multiplies case counts | Pick one version per snapshot |
| Mixing detection date with recovery date | Numerator and denominator from different cohorts | Specify timing and base cohort |
| Treating `PENDING` as legitimate | Artificially lowers the rate | Show coverage and undetermined group |
| Investigating only flagged cases | Blind to misses in unflagged group | Maintain sampling/evaluation across groups |
| Using the rule itself as ground truth | Self-validates rule quality | Use labeling criteria with independent evidence |
| Unweighted average of group ratios | Wrong overall rate | Sum counts first, then divide |
| Turning zero denominator into 0% | Missing data looks healthy | Display no data |
| Metric drops when investigation pipeline breaks | Appears safer | Alert on lag, coverage, and source reconciliation |
| Making higher block rate the sole goal | Harms legitimate users | Read alongside outcomes and user impact |
| Using case ID or email as labels | High cardinality and data leakage | Keep dimensions small; investigate in separate store |

## 15. Design verification scenarios

The scenarios below are requirements for a future implementation, not a report that tests have been run on a specific system.

| Scenario | Expected result |
|---|---|
| One event delivered twice | Ledger deduplicates delivery; case count unchanged |
| One case has multiple challenges | Only one case in case denominator |
| Case moves from pending to confirmed abuse | New snapshot updates; old snapshot remains reproducible |
| Label arrives after `as_of` | Does not leak into the older snapshot report |
| Cohort younger than age H | Marked `PROVISIONAL` per definition |
| Zero cases | Ratio is no data, not a safe 0% |
| Zero abuse and legitimate labels | Adjudicated ratio is no data; coverage shows lack of conclusions |
| One case has two abuse types | Case rate counts once; category table clearly notes overlap |
| Completion has multiple duplicate events | Completion denominator is not multiplied |
| Tenants A and B share a case ID sequence | No mixing because key includes tenant |
| Confirmed unauthorized label missing completion fact | Raises a reconciliation error to handle |
| Policy changes case creation rules | Report flags definition/population break |
| Counter process resets | Operational queries handle resets per series |
| Scrape or investigation feed stops | Raises data alert; not green from low counts |
| Denominator jumps 10x, abuse count unchanged | Dashboard still displays absolute counts |
| Recovery method mix shifts | Segmented before concluding policy is good or bad |

## 16. Applied exercise

A platform has 20,000 recovery cases in a cohort. At the snapshot:

- 120 cases are confirmed abuse.
- 15,880 cases are confirmed legitimate.
- 1,000 cases are inconclusive.
- 3,000 cases are pending.
- 1,600 cases carry a suspicion flag.
- 14,000 cases completed, of which 14 are confirmed unauthorized completions.

Tasks:

1. Compute suspected ratio, observed confirmed abuse ratio, adjudicated abuse ratio, and coverage.
2. Compute unauthorized completion ratio and incidents per 10,000 completions.
3. Explain why all undetermined cases cannot be labeled legitimate.
4. Design reporting by snapshot T and reporting at age H.
5. Choose segmentation dimensions needed when evaluating a new policy.
6. Specify additional data required to evaluate false positives of the suspicion flag.

Numeric results to verify calculations:

```text
Suspected ratio = 1,600 / 20,000 = 8%
Observed confirmed abuse ratio = 120 / 20,000 = 0.6%
Adjudicated abuse ratio = 120 / 16,000 = 0.75%
Determinate-label coverage = 16,000 / 20,000 = 80%
Unauthorized completion ratio = 14 / 14,000 = 0.1%
Unauthorized completions per 10,000 completions = 10
```

Correct arithmetic is the first step. A usable report must also accurately explain the population, labels, timing, coverage, and observation limits.

## 17. References

- [NIST SP 800-63-4 — Digital Identity Risk Management](https://pages.nist.gov/800-63-4/sp800-63/dirm/): reference for Performance Metrics and continuous evaluation programs.
- [Prometheus — Metric and Label Naming](https://prometheus.io/docs/practices/naming/): reference for units, naming, and cardinality.
- [Prometheus — Instrumentation](https://prometheus.io/docs/practices/instrumentation/): reference for choosing counters/gauges and label design.
- [Prometheus — Query Functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): reference for `rate` and `increase`.
- [PostgreSQL — Window Functions](https://www.postgresql.org/docs/current/tutorial-window.html): reference for selecting rows per partition.
- [PostgreSQL — Value Expressions](https://www.postgresql.org/docs/current/sql-expressions.html): reference for aggregate `FILTER`.

The cohort formulas, schemas, synthetic data, and queries in this lesson are design examples for account recovery. During implementation, finalize the measurement contract and validate against your service’s actual data, policies, and architecture.
