# Pinpointing When Quality Degradation Began

## Learning Objectives

After this lesson, learners can:

1. Distinguish between **when degradation began**, **evaluation time**, **system alert emission time**, and **human acknowledgment time**.
2. Identify the **time grain, source population, numerator, denominator, rule version, snapshot cutoff, and watermark** of a measurement.
3. Locate **last-known-good / first-known-bad** and report an onset interval at the appropriate resolution, rather than claiming an unsubstantiated exact starting second.
4. Compare before/after against a **baseline matching seasonality, cohort, source, partition, and control data**, detecting change-points.
5. Distinguish true data degradation from **monitor outages, rule changes, missing references, backfills, late records, traffic mix shifts, or overly small samples**.
6. Write **PostgreSQL** queries to compute rates, isolate the first violating hour, detect consecutive breach streaks, reconcile sources, and bound impacted scope.
7. Write **Java 17** implementing the same logic over the golden dataset.
8. Explain divergent timelines between validity and timeliness within a single incident and avoid inferring causation from correlation alone.
9. Build an investigation timeline, hypotheses, raw evidence, corrective action, recovery verification, and postmortem report.
10. Apply DATA_QUALITY thinking to keep the six dimensions **completeness, validity, accuracy, consistency, uniqueness, and timeliness** separate.

## 1. "When Did Quality Start Degrading?" Is an Evidence Question

In the **Root Cause Analysis** chapter of the **DATA_QUALITY** service, a dashboard showing validity dropping to 84% still does not answer: *when did the errors begin, in which source, on which rule, why, and how confident is the conclusion?*

Suppose the system notifies at **17:10 UTC** that in NORTH region order data, `amount_vnd` has more type errors than usual. A producer deployment occurred at **13:50 UTC**. On-call should not assert the incident started at 17:10 or automatically blame the deploy solely from these timestamps.

A responsible answer must state:

- **Observable onset:** earliest window confirmed to be degraded.
- **Last confirmed good:** immediately preceding healthy window, under the same metric contract.
- **Detection time:** when the monitor raised the alarm, distinct from onset.
- **Affected cohort:** dataset, source, region, partition, producer/rule version.
- **Evidence:** raw/manifest/reference/run IDs, counts, cutoff, FINAL state.
- **Uncertainty:** resolution limits and unproven causes.
- **Next action:** test hypotheses, remediate source, verify recovery, version results.

### 1.1. Distinguishing First Erroneous Record from Quality Degradation

A stable source may have a **1%** type error rate. Therefore:

| Milestone | Meaning |
|---|---|
| **First erroneous record** | Earliest bad record in observable history |
| **First threshold breach** | First window where error rate exceeds policy threshold |
| **Statistical change-point** | Signal indicating a shift in the data-generating process |
| **First monitoring alert** | Time when alert-trigger conditions are satisfied |
| **Root cause onset** | When the defect-inducing condition arose, possibly before first observed breach |
| **First successful remediation** | When evidence shows risk declined after a fix |
| **Incident closure** | When the owner verifies/approves closing, usually later than remediation |

In this lesson, prior to hour 14 NORTH **already had one type-invalid record per 100 records/hour**. Hence the conclusion is **abnormal degradation began in hour 14**, not "there were absolutely zero errors before 14".

### 1.2. Three Levels of Causal Statements

1. **Observation:** NORTH invalid rate rose from 1% to 12% in window [14:00,15:00).
2. **Temporal association:** NORTH producer switched v2.3→v2.4 at 13:50; SOUTH did not increase.
3. **Causal basis:** v2.4 serializer code and raw records prove `amount_vnd` changed number→string, canary test reproduces it, rollback/forward fix removes the error, and alternative explanations were examined.

The rate table + deployment log support (1) and suggest (2), **insufficient by themselves to assert (3)**.

## 2. Five Kinds of Time That Must Not Be Equated

| Timestamp | Interpretation | Investigation Note |
|---|---|---|
| `event_at` | When business recorded the event | Subject to clock skew, timezone, out-of-order arrival |
| `source_committed_at` | When producer wrote/confirmed event | Transaction, queue, batch source |
| `ingested_at` | When pipeline received event | Network lag, retry, queue |
| `evaluated_at` | When rule measured the data | Scheduler, watermark, reference readiness |
| `alert_created_at` | When detector emitted alert | Consecutive windows and delay |
| `incident_ack_at` | When owner acknowledged | Human SLA, not data onset |

A **source serializer** incident should primarily be compared along event/source commit timestamps. A **consumer parser** incident requires checking ingestion/processing and job runs. Keep multiple clocks to distinguish them rather than picking one convenient axis and ignoring the rest.

### 2.1. Half-Open Windows and Timezones

The example dataset splits UTC into:

\[
W_h=[h{:}00,(h+1){:}00).
\]

An event at exactly 15:00 belongs to W15, not W14. This convention prevents an event from being counted in two hours.

With only hourly counters, a faulty record inside W14 might have occurred at 14:00:01 or 14:59:59. **Do not infer second-level precision** from an aggregate row.

### 2.2. Watermark / FINAL vs. "Seen Some Data"

The lesson assumes:

\[
finalized\_at = window\_start + 70\ \mathrm{minutes}.
\]

Thus W14 [14,15) becomes FINAL only at 15:10, W15 at 16:10, and W16 at 17:10. This is a simulated policy: in real systems, a window is FINAL only when the source manifest, lateness/watermark conditions, and required references are satisfied.

- `PARTIAL`: denominator not finalized, cannot confirm first breach.
- `FINAL`: semantically complete for same-window comparison.
- `ERROR_EVALUATING`: monitor error, treat data as neither healthy nor invalid.
- `UNKNOWN_REFERENCE`: missing accuracy evidence, do not default to 100%.

### 2.3. Detection Lag and Onset Interval

The example alert policy is **three consecutive FINAL windows** breaching the validity threshold in the same region. Since W14, W15, and W16 breach, W16 becomes FINAL at 17:10 → alert fires at **17:10**.

Onset from hourly evidence lies in:

\[
T_{\mathrm{onset}}\in[14{:}00,15{:}00).
\]

Lag from the **start of the onset window** to the alarm is 190 minutes. Relative to the true unknown onset inside W14, latency ranges from **over 130 minutes to 190 minutes**. This is a bound derived from hourly resolution, not the first faulty record timestamp.

### 2.4. When Event-Time Differs from Processing-Time

A backfill at 17:00 may load many events that occurred at 14:00. Plotting errors by ingestion time suggests onset at 17:00; plotting by event time puts the first bad window at 14:00. Inspect both series and source commit times. Do not automatically classify late data as invalid data; **timeliness** has its own deadline rules.

## 3. Isolating by Quality Dimension

| DATA_QUALITY Dimension | Regression Signal | First Axis/Scope to Check |
|---|---|---|
| **Completeness** | Missing keys vs. expected manifest | Expected universe, source partitions, cutoff |
| **Validity** | JSON type changed number→string, invalid enum | Producer/schema/rule version, field path |
| **Accuracy** | Money/quantity deviates from authoritative ledger | Independent reference snapshot, as-of |
| **Consistency** | Status and amount contradict | Cross-field/business rules, transformations |
| **Uniqueness** | Abnormal duplicate retries/keys | Source event ledger, idempotency |
| **Timeliness** | Queue lag increases, events past deadline | Event/ingest clock, watermark, run ID |

**Each dimension can have a different onset.** In the fixture:
- NORTH validity breaches starting in **W14**.
- NORTH timeliness breaches starting in **W16**.
- Completeness does not degrade in the fixture.
- Accuracy has no source-of-truth reference in the fixture, so it is **NOT_ASSESSED**—do not fabricate a rate.

Every metric needs **numerator/denominator + sample count + scope + rule version**. For validity:

\[
validity=\frac{physical\_rows-invalid\_rows}{physical\_rows}.
\]

For timeliness:

\[
timeliness=\frac{physical\_rows-late\_rows}{physical\_rows}.
\]

For completeness, given an independent manifest:

\[
completeness=\frac{matched\_expected\_keys}{expected\_keys}.
\]

Do not use physical/expected to report completeness > 100% when duplicates inflate physical row counts. Accuracy must be paired with **reference coverage**, otherwise the evaluated numerator/denominator hides unverified portions.

### 3.1. A Global Metric Can Mask Degradation

Suppose NORTH has rising invalid rates while SOUTH stays steady. The stream-wide invalid rate rises from 1% to 6.5% in W14, yet aggregating globally across many other large regions can make this shift look tiny. Therefore, onset queries must preserve key cohorts, especially source, region, producer, event type, partition, and schema version.

### 3.2. Avoiding Simpson's Paradox and Population Shifts

If the producer is unbroken yet traffic mix shifts from easy-to-validate records to harder types, overall validity can drop even if every group's rate stays constant. Compare:
- Per-cohort and overall rates.
- Numerators/denominators over time.
- Rule applicability and null/evidence coverage.
- Source/product mix and new producer cohorts.
- Same-version replay/re-evaluation before declaring a regression.

## 4. Preserve Evidence Before Timeline Analysis

When the first alert appears, capture:

| Evidence | Why Is It Needed? |
|---|---|
| Alert ID, rule ID, trigger condition, severity | Know exactly what the monitor measured |
| Source/dataset ID, region, partition, event type | Preserve cohorts, avoid losing faulty segments |
| Raw source pointer, immutable hash, source event IDs | Reconcile at record level and detect retries |
| Event/source commit/ingest/evaluate/alert timestamps | Separate onset from detection |
| Manifest ID and population cutoff | Define expected universe and denominator |
| Reference snapshot and available/final state | Avoid turning UNKNOWN accuracy into PASS |
| Rule/schema/policy version | Detect rule changes creating false trends |
| Deployment/feature flag/config timeline | Supply candidate source hypotheses to test |
| Monitor job/run, worker build, query version | Investigate the measurement system itself |
| Watermark, late grace, snapshot revision | Distinguish partial, FINAL, and restatement |
| Owner/on-call, incident ID, first action | Trace accountability and SLAs |

**Do not modify raw data** or alter thresholds mid-investigation without storing before/after and rule versions. If backfill changes yesterday's numbers, maintain **snapshot revisions + as-was-known/restated views** rather than deleting results that triggered alerts.

### 4.1. Screening Alternative Causes

| Signal | Could Be | Verification |
|---|---|---|
| Invalid count spikes yet raw unchanged | Rule/version changed | Shadow re-evaluate on identical raw |
| Bad rate in just one partial hour | Denominator not yet FINAL | Wait/verify manifest and watermark |
| Many "errors" appear in same processing minute | Backfill/queue burst | Check event/source commit time |
| Accuracy suddenly 0% | Reference error or expired | Check API status and reference snapshot |
| Source partition traffic looks completely different | Composition/eligibility shift | Group by cohort/producer |
| Very small record count | Random volatility | Confidence interval, minimum sample |
| Both NORTH and SOUTH degrade simultaneously | Shared transformation/monitor | Negative control and shared dependencies |
| Errors only in new producer version | Possible producer regression | Raw diff, code diff, canary/rollback |

For **critical data elements**, you may need to BLOCK publication immediately when evidence is missing, yet do not confuse that conservative action with "proving the data producer is faulty".

## 5. Last-Known-Good and First-Known-Bad

Suppose NORTH validity shows:

- W13 (13:00–14:00): **1/100 invalid**, FINAL, same rule version.
- W14 (14:00–15:00): **12/100 invalid**, FINAL, exceeding 5% threshold.

Then **last confirmed good = W13**, **first confirmed bad = W14**. Conclusion from hourly snapshots:

\[
T_{\mathrm{regression\ onset}}\in[14{:}00,15{:}00).
\]

Do not write onset as **14:00:00 exact** because aggregates do not capture the first bad event inside W14. To narrow down to minutes, read W14 source records, verify clock trustworthiness, and re-evaluate in 5-minute buckets (never divide an hour's counts uniformly to fabricate points).

### 5.1. What If the Immediately Preceding Window Is Missing?

If W13 is missing/ERROR, last good may be W12. A regression could then have started in W13 or W14; the **uncertainty interval widens**. Never fill W13=0 or carry W12 forward to keep a chart continuously green.

If there are three healthy windows, then two UNKNOWN, then one breach, report:

~~~text
last_good_window=W12
unknown_windows=W13,W14
first_bad_window=W15
onset_interval_wide=[13:00,16:00)
confidence=LOWER_DUE_TO_MISSING_EVIDENCE
~~~

Such a conclusion cannot pinpoint exact onset; that is a measurement limitation, not a failure to hide.

### 5.2. Conditions for Valid Binary Search

Narrowing from 24 hours to hours to minutes can use partition pruning and binary search **if** the post-change-point failure state is relatively stable and denominators are complete. If errors arrive in bursts, have multiple change-points, or self-recover, never let a "left half looks good" check permanently discard bursts inside it.

For non-monotonic data, you should:
- Inspect the entire timeline including states and gaps.
- Identify **all** breach segments.
- Use fine bucketing and record-level inspection.
- Preserve rule/policy validity over time.
- Segment cohorts until defects isolate clearly.

## 6. Baseline, Seasonality, Volume, and Change-Points

### 6.1. Baselines Must Match Context

In this lesson, the six hours **08–13 of the same day** serve as an illustrative baseline. They show 1/100 invalid per hour for both NORTH and SOUTH, giving a **1%** baseline rate.

In production, baselines require:
- Same hour of day, day of week/weekly cycle, and business calendar.
- Same region/source, record type, and traffic mix.
- Same policy/rule/schema interpretation.
- Known outages/backfills excluded or labeled.
- Recorded sample size and variability/interval uncertainty.
- Accounting for eligibility changes and reference coverage.

Do not infer a "normal Monday" baseline from six arbitrary hours of one day. The learning dataset here **does not provide multi-week history**.

### 6.2. Threshold Rules vs. Change-Points

Example operational threshold:

\[
\widehat p_{invalid}=\frac{invalid}{observed}
>0.05 \Rightarrow breach.
\]

For timeliness:

\[
\widehat p_{on\ time}=\frac{observed-late}{observed}
<0.95 \Rightarrow breach.
\]

Both conditions are equivalent in proportion when sharing the same denominator, yet they **measure two distinct error sets**; never use validity errors to compute lateness.

Change-point detectors can use CUSUM, EWMA, Bayesian posteriors, segmented models, or two-proportion tests. They help catch gradual drift, yet:
- False alerts grow when scanning many cohorts and candidate onset times.
- Windows can be autocorrelated due to replays or session/user clusters.
- Sensitivity depends on volume/sampling and baseline.
- Seasonality/rule changes can create false signals.
- A p-value does not prove a deploy caused the defect.

### 6.3. CUSUM Example (Methodological Illustration Only)

An illustrative CUSUM form:

\[
S_t=\max\{0,S_{t-1}+(\widehat p_t-p_0)-k\}
\]

where \(p_0\) is baseline invalid rate and \(k\) is allowable slack; alarm when \(S_t>h\). Threshold \(h\) must be calibrated against historical windows and a false-alert budget.

**CUSUM is not the primary detector of the fixture**: the SQL/Java examples use an easily auditable rule of **three consecutive FINAL windows with invalid rate >5%**.

### 6.4. Both Error Counts and Denominators Matter

NORTH baseline is 1/100=1%. From W14 to W18 invalid counts are 12, 15, 18, 18, 20:

\[
12+15+18+18+20=83\quad\text{out of}\quad5\times100=500.
\]

Hence the incident invalid rate = **16.6%**, compared to baseline **6/600=1%**. Over the same five hours SOUTH has 5/500=1%.

A change-point near the 13:50 NORTH deployment is a **strong hypothesis**, yet still requires raw samples and controls to confirm causality.

## 7. Practice Data Contract

### 7.1. Synthetic, Not Operational Data

- Dataset: `orders_events` of service DATA_QUALITY.
- UTC Date: **2026-12-09**.
- Grain: **region × event-time hour**.
- Regions: **NORTH, SOUTH**.
- Hours: 08:00–23:59 (16 windows per region → **32 rows**).
- Each window expects 100 records and observes 100 records; all denominators have full evidence, FINAL.
- Validity error: `amount_vnd` does not have JSON number type per `dq-orders-v7`.
- Timeliness error: record exceeds the event-to-ingestion contract deadline.
- Stable rule version: **dq-orders-v7** across all 32 rows.
- Validity breach: `invalid/observed >5%`.
- Timeliness breach: `on-time/observed <95%`.
- Monitoring finalization: end + 10 minutes = window start + 70 minutes.
- Validity alert requires **3 consecutive FINAL windows** in the same region.
- NORTH producer v2.3 before 14; **v2.4 during W14–W18**; rolled back to v2.3 from W19.
- SOUTH producer v2.3 stable throughout.
- Deployment logs: NORTH v2.4 at 13:50, rollback completed at **19:00 UTC**.

The two deployment logs are synthetic temporal evidence. The `producer_version` column represents the **dominant producer version of the hourly cohort** in the demo; production must store version **per record** if rollouts happen mid-window.

### 7.2. Golden Summary Table

| Hour UTC | NORTH invalid | SOUTH invalid | NORTH late | SOUTH late | NORTH producer |
|---|---:|---:|---:|---:|---|
| 08 | 1 | 1 | 2 | 2 | v2.3 |
| 09 | 1 | 1 | 2 | 2 | v2.3 |
| 10 | 1 | 1 | 2 | 2 | v2.3 |
| 11 | 1 | 1 | 2 | 2 | v2.3 |
| 12 | 1 | 1 | 2 | 2 | v2.3 |
| 13 | 1 | 1 | 2 | 2 | v2.3 |
| **14** | **12** | 1 | 3 | 2 | **v2.4** |
| **15** | **15** | 1 | 5 | 2 | v2.4 |
| **16** | **18** | 1 | **9** | 2 | v2.4 |
| **17** | **18** | 1 | **12** | 2 | v2.4 |
| **18** | **20** | 1 | **15** | 2 | v2.4 |
| 19 | 2 | 1 | 6 | 2 | v2.3 |
| 20 | 1 | 1 | 2 | 2 | v2.3 |
| 21 | 1 | 1 | 2 | 2 | v2.3 |
| 22 | 1 | 1 | 2 | 2 | v2.3 |
| 23 | 1 | 1 | 2 | 2 | v2.3 |

All invalid/late counts in the table are **out of 100 deliveries per region-hour**. A single record can be both invalid and late; never add both numbers to infer distinct faulty records.

### 7.3. Golden Results

| Question | Expected Result |
|---|---|
| Raw regional-hour aggregates | **32**, total observed **3,200** |
| Last confirmed good NORTH validity | **W13** |
| First breached NORTH validity | **W14 = [14:00,15:00)** |
| First breached NORTH timeliness | **W16 = [16:00,17:00)** |
| Timeliness W15 | **95%** exactly at threshold, PASS |
| Validity SOUTH breaches | **0 windows** |
| Timeliness SOUTH breaches | **0 windows** |
| First 3-window validity streak NORTH | **W14, W15, W16** |
| Alert after W16 finalized | **17:10 UTC** |
| Pre NORTH W08–W13 invalid | **6/600=1%** |
| Incident NORTH W14–W18 invalid | **83/500=16.6%** |
| Control SOUTH W14–W18 invalid | **5/500=1%** |
| Excess invalid NORTH vs. baseline | **78 records** (estimate, not a key list) |
| Descriptive difference-in-differences | **+15.6 percentage points** |
| NORTH validity back below breach threshold | **W19** (invalid 2%) |
| NORTH validity back to baseline rate | **W20** (invalid 1%) |
| NORTH timeliness meets SLO again | **W20** (98% on time) |

### 7.4. Known Timeline and What Remains Unknown

| Time UTC | Evidence | Interpretation |
|---|---|---|
| 13:50 | NORTH producer starts v2.4 | Candidate causal change |
| W14 | NORTH 12/100 invalid | First confirmed validity breach |
| 15:10 | W14 FINAL | Earliest moment W14 result is confirmable |
| W16 | NORTH 9/100 late | First confirmed timeliness breach |
| 17:10 | W16 FINAL, 3-hour validity alert | Detection, **not onset** |
| 19:00 | Producer rolled back to v2.3 | Candidate remediation |
| W19 | NORTH invalid 2%, on-time 94% | Validity below threshold, timeliness still breaching |
| W20 | NORTH invalid 1%, on-time 98% | Returned to baseline / meets SLO |

**Do not assert timeliness degraded from the same deployment** solely from this table. Queue lag, source commit/ingestion timestamps, and retry behavior are needed; one root cause can create multiple delayed signals, or two independent incidents may coexist.

## 8. Investigation Workflow Before Fixing the Source

~~~mermaid
flowchart TD
    A["DQ alert / anomaly"] --> B["Freeze source, rules, cutoff, alert evidence"]
    B --> C{"Measurements FINAL and comparable?"}
    C -->|No| X["UNKNOWN/ERROR: restore evidence"]
    C -->|Yes| D["Choose one metric and denominator"]
    D --> E["Last good / first bad window"]
    E --> F["Baseline & preceding/following windows"]
    F --> G["Segment by region, producer, partition"]
    G --> H["Negative control + deployment timeline"]
    H --> I{"Record-level proof exists?"}
    I -->|No| J["Hypothesis; test serializer, canary, replay"]
    I -->|Yes| K["Document root cause and scope"]
    J --> K
    K --> L["Remediate with versions, keep raw"]
    L --> M["Validate recovery, downstream impact"]
    M --> N["Approval / restatement / close incident"]
~~~

Principle of **starting from the measured defect**:

1. Identify the specific rule: JSON type of `amount_vnd`.
2. Confirm W13 healthy, W14 bad, both FINAL/same rule version.
3. Segment by region: NORTH degraded, SOUTH steady.
4. Segment by producer version: v2.4 matches the NORTH W14–W18 cohort.
5. Inspect raw bad/healthy samples, serializer, code diff, schema change.
6. Note W16 timeliness is a **later-emerging** symptom.
7. Track W19 and W20 separately for validity and timeliness.
8. Verify completeness/uniqueness/accuracy evidence to detect other impacts.

## 9. Conditions to Declare a Confirmed Onset

- [ ] Metric/rule, scope, and denominator are clear.
- [ ] Last good and first bad were measured under the **same version**.
- [ ] Both windows are FINAL; manifests/references are ready when required by the rule.
- [ ] Windows are not distorted by gaps or low volume.
- [ ] Threshold comparisons use unrounded exact rates.
- [ ] Event-time and ingestion-time are separated with consistent timezone.
- [ ] Data population, filters, and eligibility are consistent.
- [ ] Onset interval and resolution are reported without fabricating an exact second.
- [ ] Negative controls or common-dependency checks were performed.
- [ ] Traceability exists from metrics down to source records/deployments.
- [ ] Any causal claim has evidence **beyond timestamp correlation**.

When critical conditions are missing, use `SUSPECTED_ONSET / INSUFFICIENT_EVIDENCE`; for critical data elements (CDEs), you may **HOLD publication** while continuing the investigation.

## 10. PostgreSQL: Building a Reproducible Time-Series Dataset

The commands below use **PostgreSQL 14+**, run sequentially in the **same session**. All tables/views are `TEMP`, operating solely on the lesson's synthetic fixture. Never run on production tables.

### 10.1. Region-Hour Table and Data Constraints

~~~sql
CREATE TEMP TABLE dq_rca_hourly (
    window_start TIMESTAMPTZ NOT NULL,
    region TEXT NOT NULL
      CHECK (region IN ('NORTH','SOUTH')),
    expected_events INTEGER NOT NULL
      CHECK (expected_events>0),
    observed_events INTEGER NOT NULL
      CHECK (observed_events>=0),
    invalid_amount_type INTEGER NOT NULL
      CHECK (invalid_amount_type>=0),
    late_events INTEGER NOT NULL
      CHECK (late_events>=0),
    producer_version TEXT NOT NULL,
    rule_version TEXT NOT NULL,
    evaluation_state TEXT NOT NULL
      CHECK (evaluation_state IN (
          'FINAL','PARTIAL','ERROR_EVALUATING'
      )),
    PRIMARY KEY (region,window_start),
    CHECK (invalid_amount_type<=observed_events),
    CHECK (late_events<=observed_events)
);

INSERT INTO dq_rca_hourly (
    window_start,region,
    expected_events,observed_events,
    invalid_amount_type,late_events,
    producer_version,rule_version,evaluation_state
)
VALUES
  (TIMESTAMPTZ '2026-12-09 08:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 08:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 09:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 09:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 10:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 10:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 11:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 11:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 12:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 12:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 13:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 13:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 14:00:00+00','NORTH',100,100,12,3,'v2.4','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 14:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 15:00:00+00','NORTH',100,100,15,5,'v2.4','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 15:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 16:00:00+00','NORTH',100,100,18,9,'v2.4','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 16:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 17:00:00+00','NORTH',100,100,18,12,'v2.4','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 17:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 18:00:00+00','NORTH',100,100,20,15,'v2.4','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 18:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 19:00:00+00','NORTH',100,100,2,6,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 19:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 20:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 20:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 21:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 21:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 22:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 22:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 23:00:00+00','NORTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL'),
  (TIMESTAMPTZ '2026-12-09 23:00:00+00','SOUTH',100,100,1,2,'v2.3','dq-orders-v7','FINAL');
~~~

Definitions of the two independent defect columns:
- `invalid_amount_type` counts physical records whose JSON type violates the `$.amount_vnd` contract.
- `late_events` counts records arriving past the deadline under the source event-time policy.
- A single record can simultaneously be invalid and late.
- `expected_events=observed_events=100` in **this fixture**; production must obtain expected counts from an independent manifest and verify duplicates/unique matching at the right grain.

### 10.2. Row Conservation and Synthetic Data Check

~~~sql
SELECT
    COUNT(*) AS region_hour_rows,
    COUNT(DISTINCT window_start) AS hourly_windows,
    COUNT(DISTINCT region) AS regions,
    SUM(expected_events) AS expected_events,
    SUM(observed_events) AS observed_events,
    SUM(invalid_amount_type) AS invalid_records,
    SUM(late_events) AS late_records,
    COUNT(DISTINCT rule_version) AS rule_versions,
    COUNT(*) FILTER (
        WHERE evaluation_state<>'FINAL'
    ) AS unfinished_windows
FROM dq_rca_hourly;
~~~

Expected:

~~~text
region_hour_rows=32
hourly_windows=16
regions=2
expected_events=3200
observed_events=3200
invalid_records=111
late_records=102
rule_versions=1
unfinished_windows=0
~~~

**Note:** 111 invalid records is the sum across regional-hour rows; in real data you need stable event identities and a deduplication policy if an event can appear in multiple windows or replays.

### 10.3. View Evaluating FINAL Windows

~~~sql
CREATE TEMP VIEW dq_rca_measures AS
SELECT
    h.*,
    h.window_start+INTERVAL '1 hour' AS window_end,
    h.window_start+INTERVAL '70 minutes'
        AS finalized_at,
    h.invalid_amount_type::NUMERIC
      / NULLIF(h.observed_events,0)
        AS invalid_ratio,
    (h.observed_events-h.invalid_amount_type)::NUMERIC
      / NULLIF(h.observed_events,0)
        AS validity_ratio,
    (h.observed_events-h.late_events)::NUMERIC
      / NULLIF(h.observed_events,0)
        AS timeliness_ratio,
    CASE
      WHEN h.evaluation_state<>'FINAL'
        OR h.observed_events=0 THEN NULL
      ELSE
        h.invalid_amount_type::NUMERIC
          /h.observed_events > 0.05
    END AS validity_breach,
    CASE
      WHEN h.evaluation_state<>'FINAL'
        OR h.observed_events=0 THEN NULL
      ELSE
        (h.observed_events-h.late_events)::NUMERIC
          /h.observed_events < 0.95
    END AS timeliness_breach
FROM dq_rca_hourly AS h;
~~~

An SQL `NULL` for boolean breach here means **not yet evaluable**, not `FALSE/healthy`. That case does not occur in the fixture; negative tests below distinguish it.

**Use NUMERIC and compare before ROUNDing**: in W15, NORTH has 5 late out of 100 so on-time is 95%, **no breach**; W16 has 9 late so on-time is 91%, breach.

### 10.4. Profiling by Cohort and Window

~~~sql
SELECT
    region,
    window_start,
    producer_version,
    invalid_amount_type,
    observed_events,
    ROUND(100*invalid_ratio,2) AS invalid_pct,
    ROUND(100*validity_ratio,2) AS validity_pct,
    ROUND(100*timeliness_ratio,2) AS timeliness_pct,
    validity_breach,
    timeliness_breach,
    finalized_at
FROM dq_rca_measures
ORDER BY window_start,region;
~~~

Viewing by region clarifies that NORTH changed from W14 while SOUTH stayed unchanged. Do not take `AVG(invalid_ratio)` across sources of unequal volume without stating purpose: to compute the overall **physical-row** rate, use `SUM(invalid)::NUMERIC/SUM(observed)`.

## 11. PostgreSQL: First Bad, Last Good, and Onset Interval

### 11.1. First Validity Breach by Region

~~~sql
WITH regions AS (
    SELECT DISTINCT region
    FROM dq_rca_measures
), first_bad AS (
    SELECT
        region,
        MIN(window_start) FILTER (
            WHERE validity_breach IS TRUE
        ) AS first_bad_window
    FROM dq_rca_measures
    GROUP BY region
)
SELECT
    r.region,
    f.first_bad_window,
    CASE WHEN f.first_bad_window IS NOT NULL
      THEN f.first_bad_window+INTERVAL '1 hour'
    END AS onset_interval_upper_exclusive
FROM regions AS r
JOIN first_bad AS f ON f.region=r.region
ORDER BY r.region;
~~~

Expected NORTH `2026-12-09 14:00+00`, SOUTH **NULL** (no breach seen in the 16 evaluated windows). **NULL for SOUTH does not prove all prior/subsequent periods are healthy.**

### 11.2. Last Confirmed Good Immediately Before First Bad

~~~sql
WITH first_bad AS (
  SELECT
    region,
    MIN(window_start) FILTER (
      WHERE validity_breach IS TRUE
    ) AS first_bad
  FROM dq_rca_measures
  GROUP BY region
)
SELECT
    f.region,
    f.first_bad,
    g.window_start AS immediately_prior_window,
    g.validity_breach AS prior_window_breach,
    CASE
      WHEN f.first_bad IS NULL
        THEN 'NO_BREACH_OBSERVED'
      WHEN g.window_start IS NULL
        THEN 'GAP_OR_UNOBSERVED_PREDECESSOR'
      WHEN g.validity_breach IS FALSE
        THEN 'BRACKET_CONFIRMED'
      ELSE 'PREDECESSOR_NOT_CONFIRMED_GOOD'
    END AS onset_bracket_status
FROM first_bad AS f
LEFT JOIN dq_rca_measures AS g
  ON g.region=f.region
 AND g.window_start=f.first_bad-INTERVAL '1 hour'
ORDER BY f.region;
~~~

Expected NORTH: first_bad W14, prior W13, prior breach FALSE, **BRACKET_CONFIRMED**. For SOUTH: NO_BREACH_OBSERVED.

If W13 is missing or still PARTIAL/ERROR, **do not assume W13 was good**. Find an earlier last-known-good and widen the uncertainty interval over the unverified gap.

### 11.3. Comparing Validity and Timeliness Onsets Separately

~~~sql
SELECT
    region,
    MIN(window_start) FILTER (
        WHERE validity_breach IS TRUE
    ) AS first_validity_breach,
    MIN(window_start) FILTER (
        WHERE timeliness_breach IS TRUE
    ) AS first_timeliness_breach
FROM dq_rca_measures
GROUP BY region
ORDER BY region;
~~~

Expected:

~~~text
NORTH first_validity_breach=2026-12-09 14:00 UTC
NORTH first_timeliness_breach=2026-12-09 16:00 UTC
SOUTH first_validity_breach=NULL
SOUTH first_timeliness_breach=NULL
~~~

Do not collapse two milestones into one ill-defined "shared onset". If a consumer has an aggregate hard gate, you can take the earliest timestamp **among critical rules**, while still retaining per-rule onsets.

### 11.4. First Recovery Window

To measure **recovery onset** after a degradation streak, inspect the first non-breached window **after the last confirmed breach**, while verifying contiguous windows:

~~~sql
WITH last_bad AS (
    SELECT
        region,
        MAX(window_start) FILTER (
           WHERE validity_breach IS TRUE
        ) AS last_validity_bad,
        MAX(window_start) FILTER (
           WHERE timeliness_breach IS TRUE
        ) AS last_timeliness_bad
    FROM dq_rca_measures
    GROUP BY region
)
SELECT
    b.region,
    b.last_validity_bad+INTERVAL '1 hour'
      AS first_expected_validity_recovery_window,
    b.last_timeliness_bad+INTERVAL '1 hour'
      AS first_expected_timeliness_recovery_window
FROM last_bad AS b
WHERE b.region='NORTH';
~~~

Expected validity recovery window **W19**, timeliness recovery **W20**. This query computes the **expected window right after the last breach**, so production must verify it actually exists, is FINAL, and is non-breached. Relying only on `MAX(bad)` when the following window is missing does not prove recovery.

### 11.5. Verifying Actual Recovery and Return-to-Baseline

~~~sql
SELECT
    region,
    window_start,
    invalid_amount_type,
    late_events,
    ROUND(100*invalid_ratio,2) AS invalid_pct,
    ROUND(100*timeliness_ratio,2) AS timeliness_pct,
    validity_breach,
    timeliness_breach
FROM dq_rca_measures
WHERE region='NORTH'
  AND window_start>=
      TIMESTAMPTZ '2026-12-09 18:00:00+00'
ORDER BY window_start;
~~~

- W18: invalid 20%, on-time 85% → both still BREACH.
- W19: invalid 2%, on-time 94% → validity **below threshold**, timeliness **still BREACH**.
- W20: invalid 1% matching baseline; on-time 98% → both pass.
- W21–W23: rates remain at baseline.

Distinguish **dropping below the breach threshold** from **returning to baseline**; W19's 2% invalid rate no longer breaches, yet remains double the 1% baseline.

## 12. PostgreSQL: Three Consecutive Hours, Alarm Time, and Detection Lag

### 12.1. Why Check **Consecutive** Windows?

A detector checking `COUNT(*) FILTER (WHERE breached)>=3` over 24 hours does not mean **three consecutive hours**, because W14, W16, and W20 could all be bad, separated by healthy or UNKNOWN windows.

Even `LAG(breached)` risks error if an hour is **missing**: two adjacent rows in a table are not necessarily adjacent in event time. Therefore verify:

1. Current, lag1, and lag2 are all **TRUE** and FINAL.
2. Time differences between current/lag1/lag2 are exactly 1 and 2 hours.
3. Rule version/policy and cohort remain unchanged.
4. Alert time is no earlier than `finalized_at` of the third window.
5. Select the **earliest** qualifying three-window streak.

### 12.2. Detector Query

~~~sql
WITH ordered AS (
    SELECT
        m.*,
        LAG(validity_breach,1) OVER w AS prev1_bad,
        LAG(validity_breach,2) OVER w AS prev2_bad,
        LAG(window_start,1) OVER w AS prev1_start,
        LAG(window_start,2) OVER w AS prev2_start,
        LAG(rule_version,1) OVER w AS prev1_rule,
        LAG(rule_version,2) OVER w AS prev2_rule
    FROM dq_rca_measures AS m
    WINDOW w AS (
        PARTITION BY region ORDER BY window_start
    )
), candidates AS (
    SELECT
        region,
        window_start-INTERVAL '2 hours'
          AS first_streak_window,
        window_start AS third_streak_window,
        finalized_at AS alert_at
    FROM ordered
    WHERE validity_breach IS TRUE
      AND prev1_bad IS TRUE
      AND prev2_bad IS TRUE
      AND prev1_start=window_start-INTERVAL '1 hour'
      AND prev2_start=window_start-INTERVAL '2 hours'
      AND rule_version=prev1_rule
      AND rule_version=prev2_rule
)
SELECT DISTINCT ON (region)
    region,
    first_streak_window,
    third_streak_window,
    alert_at,
    alert_at-first_streak_window
      AS alarm_lag_from_first_window_start
FROM candidates
ORDER BY region,alert_at;
~~~

Expected **one row**:

~~~text
region=NORTH
first_streak_window=2026-12-09 14:00 UTC
third_streak_window=2026-12-09 16:00 UTC
alert_at=2026-12-09 17:10 UTC
alarm_lag_from_first_window_start=03:10:00
~~~

**03:10:00** is measured from the *start of W14* to the alert, not the delay from the first bad record's timestamp. For any true onset inside W14, lag from onset may differ.

### 12.3. A Delayed Alert Does Not Mean W14 Was Not Faulty

The detector only completes when W16 becomes FINAL. **Last known good and first bad** is a different question from **when alert criteria are met**. Once an alarm fires, trace backwards across all FINAL windows rather than looking only at the current window.

If policy shrinks from three windows to one, the alert could arrive at W14 FINAL (15:10) **without onset changing**. That is a monitor policy change, not a source data change.

## 13. PostgreSQL: Baseline, Incident, Negative Control, and Impact

### 13.1. Partitioning into Non-Overlapping Phases

- **BASELINE**: W08–W13, six windows per region.
- **REGRESSION**: W14–W18, five windows per region.
- **RECOVERY**: W19–W23, five windows per region.

All use half-open intervals; 14:00 belongs to REGRESSION, 19:00 belongs to RECOVERY.

~~~sql
CREATE TEMP VIEW dq_rca_periods AS
SELECT
    m.*,
    CASE
      WHEN window_start<
        TIMESTAMPTZ '2026-12-09 14:00:00+00'
        THEN 'BASELINE'
      WHEN window_start<
        TIMESTAMPTZ '2026-12-09 19:00:00+00'
        THEN 'REGRESSION'
      ELSE 'RECOVERY'
    END AS phase
FROM dq_rca_measures AS m;
~~~

### 13.2. Sum Numerators and Denominators Before Dividing

~~~sql
SELECT
    region,
    phase,
    COUNT(*) AS hour_windows,
    SUM(observed_events) AS physical_rows,
    SUM(invalid_amount_type) AS invalid_rows,
    SUM(late_events) AS late_rows,
    ROUND(
      100*SUM(invalid_amount_type)::NUMERIC
      /NULLIF(SUM(observed_events),0),2
    ) AS invalid_pct,
    ROUND(
      100*(SUM(observed_events)-SUM(late_events))::NUMERIC
      /NULLIF(SUM(observed_events),0),2
    ) AS on_time_pct
FROM dq_rca_periods
GROUP BY region,phase
ORDER BY region,phase;
~~~

Expected:

| Region | Phase | Hours | Observed | Invalid | Late | Invalid % | On-time % |
|---|---|---:|---:|---:|---:|---:|---:|
| NORTH | BASELINE | 6 | 600 | 6 | 12 | 1.00% | 98.00% |
| NORTH | REGRESSION | 5 | 500 | **83** | **44** | **16.60%** | 91.20% |
| NORTH | RECOVERY | 5 | 500 | 6 | 14 | 1.20% | 97.20% |
| SOUTH | BASELINE | 6 | 600 | 6 | 12 | 1.00% | 98.00% |
| SOUTH | REGRESSION | 5 | 500 | 5 | 10 | 1.00% | 98.00% |
| SOUTH | RECOVERY | 5 | 500 | 5 | 10 | 1.00% | 98.00% |

**Do not** call recovery's 1.20% identical to baseline's 1.00%: in W19 NORTH still had 2 invalid records, even though the overall recovery rate dropped sharply.

### 13.3. Excess Invalid Count, Meaning, and Limits

If NORTH's baseline rate is 1% and there are 500 records in W14–W18:

\[
E[\mathrm{invalid\ at\ baseline}]=500\times0.01=5.
\]

Actual invalid count is 83, difference:

\[
83-5=\mathbf{78\ excess\ invalid\ records}.
\]

This is a **baseline-relative excess estimate**, not a verified list of 78 record IDs. If traffic mix changed, exposure shifted, or the 1% baseline was unstable, report the 78 excess figure with those assumptions.

### 13.4. Difference-in-Differences as a Descriptive Contrast

Compute invalid rate changes:

\[
\Delta_N=16.6\%-1.0\%=\mathbf{+15.6\ pp}.
\]

\[
\Delta_S=1.0\%-1.0\%=0\ \mathrm{pp}.
\]

\[
\mathrm{DiD}=\Delta_N-\Delta_S=\mathbf{15.6\ pp}.
\]

SQL:

~~~sql
WITH rate_by_phase AS (
    SELECT
        region,phase,
        SUM(invalid_amount_type)::NUMERIC
          /NULLIF(SUM(observed_events),0)
          AS invalid_rate
    FROM dq_rca_periods
    WHERE phase IN ('BASELINE','REGRESSION')
    GROUP BY region,phase
), changes AS (
    SELECT
        region,
        MAX(invalid_rate) FILTER (
          WHERE phase='REGRESSION'
        ) -
        MAX(invalid_rate) FILTER (
          WHERE phase='BASELINE'
        ) AS rate_change
    FROM rate_by_phase
    GROUP BY region
)
SELECT
    ROUND(
      100*(
        MAX(rate_change) FILTER (
          WHERE region='NORTH'
        ) -
        MAX(rate_change) FILTER (
          WHERE region='SOUTH'
        )
      ),2
    ) AS difference_in_differences_pp
FROM changes;
~~~

Expected **15.60** percentage points.

**Limitation:** this is a **descriptive DiD**, not a full causal study. Causal DiD requires parallel trends, no cross-group spillovers, measurement stability, and group comparability. Just six baseline hours in one day do not prove those assumptions.

### 13.5. Negative Control SOUTH

SOUTH shares rule v7 and the same hourly physical record counts, yet stayed on producer v2.3 with zero validity/timeliness breaches. This is a **useful negative control** against the hypothesis "every dataset broke from a shared rule change".

However, SOUTH might differ in upstream sources, payload mix, or routing, so SOUTH's stability **does not completely rule out** shared upstreams or monitor bugs. Check deployment scope and record-level metadata.

## 14. PostgreSQL: Checking the Version Change Hypothesis

### 14.1. Correlation Between Producer Version and Defects

~~~sql
SELECT
    region,
    producer_version,
    MIN(window_start) AS first_window,
    MAX(window_start) AS last_window,
    SUM(observed_events) AS physical_rows,
    SUM(invalid_amount_type) AS invalid_rows,
    ROUND(
      100*SUM(invalid_amount_type)::NUMERIC
      /NULLIF(SUM(observed_events),0),2
    ) AS invalid_pct
FROM dq_rca_hourly
GROUP BY region,producer_version
ORDER BY region,producer_version;
~~~

Expected:
- NORTH v2.4 spans only W14–W18, invalid 83/500=16.6%.
- NORTH v2.3 covers W08–W13 and W19–W23, invalid 12/1100≈1.09%.
- SOUTH v2.3 across all 16 hours, invalid 16/1600=1%.

**Inference warning:** in the fixture, producer version and time window overlap almost completely. If another upstream change occurred simultaneously, grouping by version **cannot separate the two effects**.

### 14.2. Checking JSON Type Differences on Raw Samples

Once authorized to inspect raw source identities, you can run a simulated SQL check:

~~~sql
WITH raw_samples AS (
  SELECT
      'BEFORE'::TEXT AS cohort,
      '{"amount_vnd":100,"order_id":"O001"}'::JSONB
          AS payload
  UNION ALL
  SELECT
      'AFTER',
      '{"amount_vnd":"100","order_id":"O002"}'::JSONB
)
SELECT
    cohort,
    jsonb_typeof(payload->'amount_vnd')
      AS amount_json_type,
    payload->>'amount_vnd' AS amount_as_text
FROM raw_samples
ORDER BY cohort;
~~~

Expected:
- BEFORE: JSON type `number`, text representation `"100"`.
- AFTER: JSON type `string`, text representation `"100"`.

**Both can yield the same text value** via `->>`, so regex checks like `payload->>'amount_vnd' ~ '^[0-9]+$'` do not prove valid JSON type. The rule needs `jsonb_typeof` or schema validation before casting.

These two sample rows prove *a defect mechanism is possible*, not that v2.4 is the true culprit until linked to event IDs, producer builds, and verified deployment logs.

### 14.3. Evidence That Raises Hypothesis Confidence

1. Post-deployment source commits show string-valued amounts rising in before/after comparisons of the same record type.
2. Code/serializer diff points to a change in `amount_vnd` representation.
3. The defect appears at the source **before** consumer parsing and matches producer v2.4 metadata.
4. Canary replay of identical inputs on v2.3/v2.4 produces the predicted difference.
5. Rollback/forward fix reduces defects under unchanged rule version, after accounting for lag/backlog.
6. SOUTH stays stable under identical monitoring, provided cohorts are genuinely comparable.
7. Rule updates, reference outages, upstream mappings, traffic mix, and schema negotiation are ruled out.
8. Incident evidence is reproducible via versioned record-level tests.

A "high confidence" hypothesis must explain why, not just slap a CONFIRMED label because numbers appear to line up.

## 15. SQL Negative Tests: Gaps, Partial Windows, Rule Changes, and Miscomputed Rates

### 15.1. A Missing Hour Must Not Be Treated as Healthy

Suppose NORTH's W13 snapshot is lost from the observation table:

~~~sql
WITH seen AS (
    SELECT *
    FROM dq_rca_measures
    WHERE NOT (
       region='NORTH'
       AND window_start=
         TIMESTAMPTZ '2026-12-09 13:00:00+00'
    )
), first_bad AS (
    SELECT
        MIN(window_start) AS first_bad
    FROM seen
    WHERE region='NORTH'
      AND validity_breach IS TRUE
)
SELECT
    f.first_bad,
    g.window_start AS immediate_prior_window
FROM first_bad AS f
LEFT JOIN seen AS g
  ON g.region='NORTH'
 AND g.window_start=f.first_bad-INTERVAL '1 hour';
~~~

Expected `first_bad` remains W14 while `immediate_prior_window` = **NULL**. Do not report a precise W14 onset interval without W13 evidence; last confirmed good could be W12, widening the uncertainty interval.

### 15.2. Never Trigger a 3-Window Alert Across a Gap

Suppose W15 is missing. Then W14, W16, W17 are **three rows with validity breaches**, yet **not** three consecutive hourly windows. The detector in Section 12 uses `prev1_start/prev2_start` to reject this streak.

Test query:

~~~sql
WITH seen AS (
  SELECT region,window_start,validity_breach
  FROM dq_rca_measures
  WHERE NOT (
     region='NORTH'
     AND window_start=
       TIMESTAMPTZ '2026-12-09 15:00:00+00'
  )
), x AS (
  SELECT *,
      LAG(window_start,1) OVER w AS prev1_start,
      LAG(window_start,2) OVER w AS prev2_start,
      LAG(validity_breach,1) OVER w AS prev1_bad,
      LAG(validity_breach,2) OVER w AS prev2_bad
  FROM seen
  WINDOW w AS (
    PARTITION BY region ORDER BY window_start
  )
)
SELECT
    window_start,
    validity_breach,
    prev1_bad,
    prev2_bad,
    (
      validity_breach IS TRUE
      AND prev1_bad IS TRUE
      AND prev2_bad IS TRUE
      AND prev1_start=window_start-INTERVAL '1 hour'
      AND prev2_start=window_start-INTERVAL '2 hours'
    ) AS is_verified_three_consecutive
FROM x
WHERE region='NORTH'
ORDER BY window_start;
~~~

If W16 and W17 are bad, only W16/W17/W18 form three truly consecutive windows → the alert would fire later. This is an **isolated test scenario**, leaving the 32 golden rows unchanged.

### 15.3. Partial/Error Must Not Turn into FALSE

~~~sql
SELECT
    region,
    window_start,
    CASE
      WHEN window_start=
        TIMESTAMPTZ '2026-12-09 14:00:00+00'
       AND region='NORTH'
        THEN 'PARTIAL'
      ELSE evaluation_state
    END AS simulated_evaluation_state,
    CASE
      WHEN window_start=
        TIMESTAMPTZ '2026-12-09 14:00:00+00'
       AND region='NORTH'
        THEN NULL::BOOLEAN
      ELSE validity_breach
    END AS simulated_validity_breach
FROM dq_rca_measures
WHERE region='NORTH'
  AND window_start BETWEEN
      TIMESTAMPTZ '2026-12-09 13:00:00+00'
      AND
      TIMESTAMPTZ '2026-12-09 15:00:00+00'
ORDER BY window_start;
~~~

In this negative test, W14 is no longer **CONFIRMED**, even with 12 raw invalid records. Do not alter source counts to reflect evaluator faults; record the monitoring state and investigate window finality.

### 15.4. Avoid Dividing or Mapping Wrong Populations

Incorrect when a window has duplicates or is not yet FINAL:

~~~sql
-- Do not use when expected differs from observed, replayed, or partial:
-- observed_events::numeric / expected_events AS completeness
~~~

The right metric is **matched expected unique keys / expected manifest keys**, against an independent source manifest. In this lesson, `expected=observed=100` is a fixture property, not proof of production metric definition.

For an overall validity rate across multiple cohorts:

~~~sql
SELECT
    window_start,
    SUM(invalid_amount_type)::NUMERIC
      /NULLIF(SUM(observed_events),0)
      AS weighted_invalid_ratio_on_physical_rows
FROM dq_rca_hourly
GROUP BY window_start
ORDER BY window_start;
~~~

This is the **pooled physical-row invalid rate**, distinct from `AVG(invalid_ratio)` when cohorts have different sample sizes. Never rely on a pooled average to pinpoint onset for a low-volume yet critical cohort.

## 16. Java 17: Simulating Onset Isolation on the Same 32 Fixtures

### 16.1. Purpose and Test Significance

Java services in a pipeline often evaluate rules by record/window, while SQL supports ad-hoc investigations. Both must apply identical populations, cutoffs, rules, and math. This example uses **standard Java 17** (`record`, `BigDecimal`, `Instant`), avoiding `double` for threshold comparisons.

The program below:
- Holds **the exact 32 counters from the SQL INSERT** in Section 10.
- Distinguishes `FINAL` from `PARTIAL/ERROR`; `null` breach state means UNKNOWN.
- Compares exact ratios before formatting percentages.
- Locates last-good, first-bad, and first 3 **consecutive finalized** validity breaches.
- Verifies UTC timestamps, onset interval, and the 17:10 alert.
- Validates baseline/regression/control/DiD totals and detects gaps.
- Tests the negative case where PARTIAL cannot be treated as healthy merely because it is unevaluated.

Save as `RcaOnsetExample.java` in a Java 17 project.

### 16.2. Standalone Java Code

~~~java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDateTime;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

public final class RcaOnsetExample {
    private static final MathContext MC=MathContext.DECIMAL128;
    private static final BigDecimal MAX_INVALID=
        new BigDecimal("0.05");
    private static final BigDecimal MIN_TIMELY=
        new BigDecimal("0.95");

    record Hour(
        int h, String region, int expected, int observed,
        int bad, int late, String producer,
        String rule, String state
    ) {
        Instant start() {
            return LocalDateTime.of(2026,12,9,h,0)
                .toInstant(ZoneOffset.UTC);
        }
        Instant finalizedAt() {
            return start().plus(Duration.ofMinutes(70));
        }
    }

    record Checked(
        Hour source,
        BigDecimal invalidRatio,
        BigDecimal timelyRatio,
        Boolean invalidBreach,
        Boolean timelyBreach
    ) {}

    record Alarm(
        String region,
        int firstHour,
        int thirdHour,
        Instant emittedAt
    ) {}

    record Sum(
        int windows,
        long observed,
        long invalid,
        long late
    ) {
        BigDecimal invalidRate() {
            return divide(invalid,observed);
        }
    }

    static void require(boolean pass,String message) {
        if (!pass) {
            throw new IllegalStateException(message);
        }
    }

    static BigDecimal divide(long a,long b) {
        return b==0?null:
            BigDecimal.valueOf(a)
                .divide(BigDecimal.valueOf(b),MC);
    }

    static Checked evaluate(Hour x) {
        require(
            x.h()>=0 && x.h()<24,
            "Invalid hour "+x.h()
        );
        require(
            x.expected()>0 && x.observed()>=0
            && x.bad()>=0 && x.bad()<=x.observed()
            && x.late()>=0 && x.late()<=x.observed(),
            "Impossible numerator/denominator"
        );
        if (!"FINAL".equals(x.state())
            || x.observed()==0) {
            return new Checked(x,null,null,null,null);
        }
        BigDecimal invalid=divide(x.bad(),x.observed());
        BigDecimal timely=divide(
            x.observed()-x.late(),x.observed());
        return new Checked(
            x,invalid,timely,
            invalid.compareTo(MAX_INVALID)>0,
            timely.compareTo(MIN_TIMELY)<0
        );
    }

    static List<Hour> fixture() {
        return List.of(
            new Hour(8,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(8,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(9,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(9,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(10,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(10,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(11,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(11,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(12,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(12,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(13,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(13,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(14,"NORTH",100,100,12,3,"v2.4","dq-orders-v7","FINAL"),
            new Hour(14,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(15,"NORTH",100,100,15,5,"v2.4","dq-orders-v7","FINAL"),
            new Hour(15,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(16,"NORTH",100,100,18,9,"v2.4","dq-orders-v7","FINAL"),
            new Hour(16,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(17,"NORTH",100,100,18,12,"v2.4","dq-orders-v7","FINAL"),
            new Hour(17,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(18,"NORTH",100,100,20,15,"v2.4","dq-orders-v7","FINAL"),
            new Hour(18,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(19,"NORTH",100,100,2,6,"v2.3","dq-orders-v7","FINAL"),
            new Hour(19,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(20,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(20,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(21,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(21,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(22,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(22,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(23,"NORTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL"),
            new Hour(23,"SOUTH",100,100,1,2,"v2.3","dq-orders-v7","FINAL")
        );
    }

    static List<Checked> group(
        List<Hour> rows,String region
    ) {
        return rows.stream()
            .filter(x -> x.region().equals(region))
            .map(RcaOnsetExample::evaluate)
            .sorted(Comparator.comparingInt(x -> x.source().h()))
            .toList();
    }

    static Checked at(List<Checked> list,int h) {
        for (Checked x:list) {
            if (x.source().h()==h) return x;
        }
        return null;
    }

    static boolean breached(Checked x,boolean validity) {
        return x!=null && Boolean.TRUE.equals(
            validity?x.invalidBreach():x.timelyBreach());
    }

    static Checked firstBad(
        List<Checked> list,boolean validity
    ) {
        for (Checked x:list) {
            if (breached(x,validity)) return x;
        }
        return null;
    }

    static Checked immediateLastGood(
        List<Checked> list,
        Checked firstBad,
        boolean validity
    ) {
        if (firstBad==null) return null;
        Checked prior=at(list,firstBad.source().h()-1);
        if (prior==null) return null;
        Boolean state=validity
            ?prior.invalidBreach():prior.timelyBreach();
        return Boolean.FALSE.equals(state)?prior:null;
    }

    static Alarm firstThree(
        List<Checked> regionRows
    ) {
        for (int i=2;i<regionRows.size();i++) {
            Checked a=regionRows.get(i-2);
            Checked b=regionRows.get(i-1);
            Checked c=regionRows.get(i);
            if (!breached(a,true)
                || !breached(b,true)
                || !breached(c,true)) {
                continue;
            }

            if (b.source().h()!=a.source().h()+1
                || c.source().h()!=b.source().h()+1) {
                continue;
            }

            if (!a.source().rule().equals(
                    b.source().rule())
                || !b.source().rule().equals(
                    c.source().rule())) {
                continue;
            }

            return new Alarm(
                c.source().region(),
                a.source().h(),c.source().h(),
                c.source().finalizedAt()
            );
        }
        return null;
    }

    static Sum sum(
        List<Hour> rows,String region,
        int fromInclusive,int toExclusive
    ) {
        int windows=0;
        long observed=0,invalid=0,late=0;
        for (Hour x:rows) {
            if (!x.region().equals(region)
                || x.h()<fromInclusive
                || x.h()>=toExclusive) continue;
            windows++;
            observed+=x.observed();
            invalid+=x.bad();
            late+=x.late();
        }
        return new Sum(windows,observed,invalid,late);
    }

    static void equalRate(
        BigDecimal actual,String expected,String label
    ) {
        require(actual!=null && actual.compareTo(
            new BigDecimal(expected))==0,
            "Ratio mismatch "+label+": "+actual);
    }

    static void golden(List<Hour> rows) {
        require(rows.size()==32,"Expected 32 rows");
        Set<String> keys=new HashSet<>();
        long raw=0,bad=0,late=0;
        for (Hour x:rows) {
            require(keys.add(x.region()+"@"+x.h()),
                "Duplicate region-hour");
            require(x.expected()==100 && x.observed()==100,
                "Fixture population changed");
            require(x.rule().equals("dq-orders-v7")
                && x.state().equals("FINAL"),
                "Fixture rule/finality changed");
            raw+=x.observed();
            bad+=x.bad();
            late+=x.late();
        }
        require(raw==3200 && bad==111 && late==102,
            "Global fixture totals");

        List<Checked> north=group(rows,"NORTH");
        List<Checked> south=group(rows,"SOUTH");
        require(north.size()==16 && south.size()==16,
            "Region sample count");

        Checked firstV=firstBad(north,true);
        Checked firstT=firstBad(north,false);
        require(firstV!=null && firstV.source().h()==14,
            "First validity regression must be W14");
        require(firstT!=null && firstT.source().h()==16,
            "First timeliness regression must be W16");
        require(firstBad(south,true)==null
            && firstBad(south,false)==null,
            "SOUTH is a negative control");

        Checked lastGood=immediateLastGood(
            north,firstV,true);
        require(lastGood!=null && lastGood.source().h()==13,
            "Last-good/first-bad interval mismatch");
        equalRate(at(north,15).timelyRatio(),
            "0.95","W15 deadline boundary");
        require(!breached(at(north,15),false),
            "Equality at SLO must not breach");

        Alarm alarm=firstThree(north);
        require(alarm!=null
            && alarm.firstHour()==14
            && alarm.thirdHour()==16
            && alarm.emittedAt().equals(
                Instant.parse("2026-12-09T17:10:00Z")),
            "Alert timing mismatch");
        require(Duration.between(
            firstV.source().start(),
            alarm.emittedAt()).toMinutes()==190,
            "Detection lag from W14 start");

        require(breached(at(north,18),true)
            && breached(at(north,18),false),
            "Both metrics breach at W18");
        require(!breached(at(north,19),true)
            && breached(at(north,19),false),
            "Validity recovers earlier than timeliness");
        require(!breached(at(north,20),true)
            && !breached(at(north,20),false),
            "Both metrics recover at W20");
        equalRate(at(north,19).invalidRatio(),
            "0.02","W19 validity partial recovery");
        equalRate(at(north,20).invalidRatio(),
            "0.01","W20 baseline");

        Sum nPre=sum(rows,"NORTH",8,14);
        Sum nReg=sum(rows,"NORTH",14,19);
        Sum nRec=sum(rows,"NORTH",19,24);
        Sum sPre=sum(rows,"SOUTH",8,14);
        Sum sReg=sum(rows,"SOUTH",14,19);
        require(nPre.windows()==6 && nPre.observed()==600
            && nPre.invalid()==6,
            "NORTH baseline");
        require(nReg.windows()==5 && nReg.observed()==500
            && nReg.invalid()==83 && nReg.late()==44,
            "NORTH regression");
        require(nRec.windows()==5 && nRec.observed()==500
            && nRec.invalid()==6 && nRec.late()==14,
            "NORTH recovery");
        require(sPre.invalid()==6 && sPre.observed()==600
            && sReg.invalid()==5 && sReg.observed()==500,
            "SOUTH control");
        equalRate(nPre.invalidRate(),"0.01","baseline");
        equalRate(nReg.invalidRate(),"0.166","regression");
        equalRate(sReg.invalidRate(),"0.01","control");
        require(nReg.invalid()-5==78,
            "Excess count under 1 percent baseline");

        BigDecimal did=nReg.invalidRate()
            .subtract(nPre.invalidRate())
            .subtract(
                sReg.invalidRate()
                    .subtract(sPre.invalidRate())
            );
        equalRate(did,"0.156","difference-in-differences");

        // Missing W15 must not bridge W14 and W16.
        List<Hour> gap=new ArrayList<>();
        for (Hour x:rows) {
            if (!(x.region().equals("NORTH")
                && x.h()==15)) gap.add(x);
        }
        Alarm shifted=firstThree(group(gap,"NORTH"));
        require(shifted!=null
            && shifted.firstHour()==16
            && shifted.thirdHour()==18
            && shifted.emittedAt().equals(
                Instant.parse("2026-12-09T19:10:00Z")),
            "Gap incorrectly counted as consecutive");

        // PARTIAL is UNKNOWN rather than a false breach.
        Hour old=at(north,14).source();
        Hour partial=new Hour(
            old.h(),old.region(),old.expected(),old.observed(),
            old.bad(),old.late(),old.producer(),old.rule(),
            "PARTIAL"
        );
        Checked unknown=evaluate(partial);
        require(unknown.invalidBreach()==null
            && unknown.timelyBreach()==null,
            "PARTIAL incorrectly marked healthy");
    }

    public static void main(String[] args) {
        List<Hour> rows=fixture();
        golden(rows);
        for (String region:List.of("NORTH","SOUTH")) {
            List<Checked> states=group(rows,region);
            Checked v=firstBad(states,true);
            Checked t=firstBad(states,false);
            Alarm a=firstThree(states);
            System.out.printf(
                Locale.ROOT,
                "%s validity=%s timeliness=%s alert=%s%n",
                region,
                v==null?"NONE":v.source().start(),
                t==null?"NONE":t.source().start(),
                a==null?"NONE":a.emittedAt()
            );
        }
        Sum baseline=sum(rows,"NORTH",8,14);
        Sum incident=sum(rows,"NORTH",14,19);
        Sum control=sum(rows,"SOUTH",14,19);
        System.out.printf(Locale.ROOT,
            "NORTH baseline=%s/%s incident=%s/%s"
            +" SOUTH incident=%s/%s%n",
            baseline.invalid(),baseline.observed(),
            incident.invalid(),incident.observed(),
            control.invalid(),control.observed()
        );
        System.out.println("Golden tests PASS");
    }
}
~~~

### 16.3. Expected Output

~~~text
NORTH validity=2026-12-09T14:00:00Z
      timeliness=2026-12-09T16:00:00Z
      alert=2026-12-09T17:10:00Z
SOUTH validity=NONE timeliness=NONE alert=NONE
NORTH baseline=6/600 incident=83/500 SOUTH incident=5/500
Golden tests PASS
~~~

The output above is wrapped for readability; the program prints one line per region.

### 16.4. Limitations

- Java computes solely from aggregated counters, without reading source events, manifests, references, or deployment logs.
- Checks region-hour coverage and negative gaps, yet does not verify source completeness per expected key.
- Uses fixed UTC, without handling skewed source clocks, DST, event-time corrections, or dynamic watermarks.
- Does not implement CUSUM/seasonality baselines; the fixture detector is three consecutive FINAL windows.
- Does not prove the v2.4 deployment caused the defect; raw diffs, serializer code, canaries, and confounder checks are needed.
- Code is an example for learners to run in a Java 17 environment, not an execution result from Markdown authoring.

## 17. Narrowing From Hourly Windows Down to Raw Event Timestamps

### 17.1. One Event Can Belong to Two Different Windows

Suppose a record has:
- `event_at = 2026-12-09 14:58 UTC`.
- `source_committed_at = 14:58:01 UTC`.
- `ingested_at = 15:07 UTC`.

The record belongs to **W14 by event time**, yet to **W15 by ingestion time**. A chart grouped by ingestion time could suggest "onset 15:00" while the defect was **produced by the source in W14**. The two conclusions measure different things and are not contradictory when axes are clearly labeled.

Inspect `event_at,source_committed_at,ingested_at,evaluated_at` and producer build attestation together. When sources exhibit clock drift, client-reported timestamps are not reliable enough for causal claims.

### 17.2. Tracing Example with SQL

The four events below are **trace examples** illustrating the mechanism, **not to be added** into the 32 regional-hour aggregate rows in Section 10.

~~~sql
CREATE TEMP TABLE dq_rca_trace_example (
    event_id TEXT PRIMARY KEY,
    region TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    source_committed_at TIMESTAMPTZ NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    evaluated_at TIMESTAMPTZ NOT NULL,
    producer_version TEXT NOT NULL,
    payload JSONB NOT NULL,
    CHECK (ingested_at>=event_at),
    CHECK (evaluated_at>=ingested_at)
);

INSERT INTO dq_rca_trace_example VALUES
 ('N-1402','NORTH',
  '2026-12-09 14:02:00+00',
  '2026-12-09 14:02:01+00',
  '2026-12-09 14:03:00+00',
  '2026-12-09 15:10:00+00',
  'v2.4','{"amount_vnd":"100"}'::jsonb),
 ('N-1458','NORTH',
  '2026-12-09 14:58:00+00',
  '2026-12-09 14:58:01+00',
  '2026-12-09 15:07:00+00',
  '2026-12-09 15:10:00+00',
  'v2.4','{"amount_vnd":"120"}'::jsonb),
 ('S-1411','SOUTH',
  '2026-12-09 14:11:00+00',
  '2026-12-09 14:11:01+00',
  '2026-12-09 14:12:00+00',
  '2026-12-09 15:10:00+00',
  'v2.3','{"amount_vnd":100}'::jsonb),
 ('N-1610','NORTH',
  '2026-12-09 16:10:00+00',
  '2026-12-09 16:10:01+00',
  '2026-12-09 16:30:00+00',
  '2026-12-09 17:10:00+00',
  'v2.4','{"amount_vnd":"150"}'::jsonb);
~~~

An example record-level SLA is **event-to-ingest at most 5 minutes**:

~~~sql
SELECT
    event_id,
    region,
    date_trunc('hour',event_at) AS event_hour,
    date_trunc('hour',ingested_at) AS ingest_hour,
    ingested_at-event_at AS ingestion_lag,
    ingested_at>event_at+INTERVAL '5 minutes'
       AS late_by_example_sla,
    jsonb_typeof(payload->'amount_vnd')
       AS amount_json_type
FROM dq_rca_trace_example
ORDER BY event_at,event_id;
~~~

| Event | Event hour | Ingest hour | Lag | Late? | amount JSON type |
|---|---|---|---|---|---|
| N-1402 | 14 | 14 | 1 minute | No | string |
| N-1458 | **14** | **15** | 9 minutes | Yes | string |
| S-1411 | 14 | 14 | 1 minute | No | number |
| N-1610 | 16 | 16 | 20 minutes | Yes | string |

This model illustrates both type regression and lag simultaneously, **without** claiming a four-event sample represents 3,200 physical rows.

### 17.3. First Observed Invalid Trace Event Does Not Prove First Across Source

~~~sql
SELECT
    MIN(event_at) AS first_invalid_in_trace_sample,
    COUNT(*) AS invalid_trace_rows
FROM dq_rca_trace_example
WHERE region='NORTH'
  AND event_at>=
      TIMESTAMPTZ '2026-12-09 14:00:00+00'
  AND event_at<
      TIMESTAMPTZ '2026-12-09 15:00:00+00'
  AND jsonb_typeof(payload->'amount_vnd')
      IS DISTINCT FROM 'number';
~~~

Result on the **trace sample**: 14:02, two rows. **Do not** promote this to "first invalid event of all W14" because 98+ records have not been inspected. Pinpointing onset to the minute requires the full eligible record population, source identities, reliable clocks, and small windows with denominators.

### 17.4. Narrowing Windows Verifiably

To narrow from hours down to 5 minutes:

1. Read full W14 raw data with authorization; never distribute 12 invalids evenly across 12 buckets.
2. Create half-open event-time buckets with explicit UTC clock source.
3. Count expected/observed/invalid, verifying uniqueness and finality per bucket.
4. Separate producer version at the record level since rollouts can happen mid-bucket.
5. Compare multi-day baselines for the same bucket/region.
6. Do not omit low-volume buckets from reporting without noting UNKNOWN.
7. Report the **new onset interval** and evidence pointer, keeping the prior hourly conclusion for audit.

## 18. Confidence, Confounders, and Avoiding Premature Causal Attribution

### 18.1. Identical Rates Do Not Have Identical Certainty

1/10 invalid and 100/1000 invalid are both 10%, yet **sample sizes differ**. Never pick onset solely by "partition with highest rate" while ignoring denominators, variance, sampling rate, and number of cohorts scanned.

A reference tool for binomial data is the Wilson confidence interval. With \(x\) failures, \(n\) trials, and \(p=x/n\), \(z\approx1.96\):

\[
CI_{\mathrm{Wilson}}=
\frac{
p+\frac{z^2}{2n}
\ \pm\
z\sqrt{\frac{p(1-p)}{n}+\frac{z^2}{4n^2}}
}{
1+\frac{z^2}{n}
}.
\]

Do not apply this mechanically when records correlate within users/sessions, retries, or overdispersed sources; use clustered/bootstrap/appropriate models instead. Confidence intervals measure **statistical uncertainty**, not causal proof of a deployment.

### 18.2. Multiple Cohorts and Multiple Comparisons

Scanning 1,000 sources × 20 rules × 24 hours easily yields a few "alarming" buckets by chance. Reduce noise by:
- Minimum sample sizes matched to risk.
- Baselines accounting for seasonality and source mix.
- Consecutive-window/hysteresis policies.
- Including effect size and incident severity, not just p-values.
- Tracking false-positive alerts and validation delays.
- Independent verification with negative controls and raw sample evidence.

Not every dataset needs the same sensitivity: a monetary CDE may enforce a **zero-mismatch hard gate**, while a diagnostic latency metric uses SLOs/hysteresis.

### 18.3. Rule/Version Changes Create False "Degradation" Points

If the producer sent string amounts all day, yet at 14:00 a new validator started rejecting strings as invalid, the dashboard turns red in W14 even though **producer data never changed**.

Compare:
- Raw source bytes before/after.
- Rule config and implementation build digest, not just version labels.
- Source producer version, rollout scope, feature flags.
- Raw sample re-evaluated under the same rule version (shadow re-evaluation).
- Manifest/source partition mix.
- Reference accuracy availability and error states.

Identical `rule_version` text in a table does not strictly prove code/binary didn't change; check artifact hashes, deployment audits, and owner authorizations.

### 18.4. Difference-in-Differences Does Not Replace Causal Testing

The fixture shows NORTH rising **+15.6 percentage points** invalid while SOUTH remains unchanged. That is a **useful descriptive contrast**.

To call DiD a causal estimate, you must defend assumptions: parallel trends, cohort comparability, no spillovers, no simultaneous interventions, measurement stability, and handling of time-varying confounders. A six-hour same-day baseline **does not by itself prove** these assumptions.

## 19. Hypothesis Matrix: Investigate to Falsify, Not Only to Confirm

| Hypothesis | Supporting Signal | Further Evidence Needed / Falsification Criteria |
|---|---|---|
| **H1 — NORTH producer v2.4 changed amount number to string** | Rollout 13:50, first breach W14, SOUTH stable | Source raw, serializer diff, build attestation, canary replay; if v2.4 still outputs number on same cohort, revise |
| **H2 — Consumer validation changed silently** | Rule error rate spiked after monitor release | Rule artifact/config hash and same-raw re-evaluation; if source bytes changed pre-parser, H2 weakens |
| **H3 — NORTH traffic mix shifted** | Share of harder-to-validate event type increased | Per-type rates, denominators, eligibility; if per-type rates rose, mix alone doesn't explain |
| **H4 — Shared transform broke** | Multiple consumers see issues | Source-vs-transform payload, lineage; if defects already existed at producer, transform isn't origin |
| **H5 — Queue lag/retries caused W16 timeliness** | Late spike 2 hours after validity | Lag by source/partition, retry/topic depth, clocks; if lag steady, check deadline policy |
| **H6 — Window not FINAL or monitor fault** | Changing denominators/backfills | Watermark, source manifest, evaluator logs; FINAL with same version refutes this |
| **H7 — Reference outage** | Accuracy UNKNOWN or coverage drop | API status and reference snapshot; do not treat timeout as mismatch |
| **H8 — Duplicates/replays** | Physical rows rise while keys unchanged | Source event ledger/hash/revision; do not blindly apply DISTINCT |

The summary table **does not prove** H1, even though H1 best fits the simulation. H5 could be an independent cause or a downstream consequence of H1 if retries surged. Root-cause analysis may involve distinct **triggers, root causes, contributing factors, and detection delays**.

### 19.1. Workflow for Verifying Producer Hypotheses

1. Retrieve full source event IDs and raw records for NORTH W13–W15 of the same event type, not just dashboard-sampled errors.
2. Verify `producer_version` from trusted metadata, source build digest, and rollout cohort.
3. Compare JSON tokens/types at source before any transformation; `->>` returning `"100"` does not prove identical types.
4. Inspect v2.3/v2.4 serializer code/config diffs and schema mappings.
5. Replay identical inputs in an isolated environment across both build versions.
6. Compare negative control SOUTH and NORTH cohorts excluded from the rollout.
7. Check rule implementation hash, data eligibility, watermark, and source mix.
8. Verify rollback and recovery while watching for residuals, queues, and closure lag.
9. Record falsified hypotheses and confidence limits rather than cherry-picking fitting evidence.
10. Declare **CONFIRMED_CAUSE** only after meeting organizational evidence/approval criteria.

### 19.2. Do Not Conflate Correlation with Causation

NORTH v2.4 and the incident window in the fixture overlap almost identically, causing **time/version confounding**. To raise confidence, use canaries, randomized/controlled rollouts when feasible, source diffs, genuinely comparable negative controls, and checks for simultaneous changes.

A DiD across six baseline hours and five incident hours is solely a **descriptive contrast**; it proves neither parallel trends nor randomization of the change.

## 20. Runbook: Investigate, Fix, and Verify Recovery

### 20.1. Assigning Investigation Ownership by Cause Category

| Situation | Primary Owner | Collaborating Teams |
|---|---|---|
| Serializer/source JSON type | Producer/source owner | Steward, consumer owner |
| Validator/rule implementation bug | DQ platform/on-call | Governance, producer |
| Queue/stream lag | Pipeline custodian/SRE | Producer, streaming team |
| Missing/non-FINAL manifest | Source manifest owner | Data platform |
| Reference timeout | Reference/ledger service owner | Finance, SRE |
| Verified CDE amount mismatch | Business data owner | Finance, steward/audit |
| Duplicate/revision conflict | Source/pipeline owners | Steward, business approver |
| Rule policy semantic change | Steward/governance | Business approver |

### 20.2. Steps from Alert to Incident Closure

1. **ACK:** record alert/incident ID, time, cohort, severity, and assignee.
2. **Freeze:** preserve snapshot/rule/source manifest/reference IDs, raw pointers, deployment timeline.
3. **Sensor health:** verify monitor/evaluator FINAL status; do not treat ERROR as bad source.
4. **Single-metric scope:** select validity or timeliness rule with clear numerator/denominator.
5. **Find first bad:** trace backwards along event-time FINAL windows under the same version.
6. **Find last good:** confirm immediately preceding first bad without false gaps.
7. **Bound onset:** report W14=[14,15) validity and W16=[16,17) timeliness.
8. **Compare baseline:** 08–13 vs. 14–18, noting seasonality/sample limits.
9. **Segment:** NORTH/SOUTH, producer, partition, event type, source checkpoint.
10. **Hypothesize:** source deploy, rule changes, mix, shared transformation, queue lag.
11. **Falsify:** raw diff, build digests, negative controls, canary/replay.
12. **Estimate impact:** affected keys, volumes, consumer materializations, CDE gates.
13. **Mitigate:** rollback/forward fix/quarantine with authorization and approval.
14. **Re-evaluate:** under same policy or approved new version without altering old raw data.
15. **Verify recovery:** W19 validity back below threshold yet timeliness still breaching; W20 both passing.
16. **Reconcile:** source manifest, reference ledger if needed, idempotent replays.
17. **Approval:** business/CDE owner decides on publication and historical restatement.
18. **Postmortem:** record causal chain, onset interval, detection lag, contributors, regression tests.
19. **Close:** only upon completion evidence, never solely because a dashboard widget turned green.

### 20.3. One Rollback Can Have Two Recovery Milestones

The sample shows:
- W19 invalid 2% (<5%), **validity breach ends**.
- W19 on-time 94% (<95%), **timeliness still breaching**.
- W20 invalid 1% at baseline and on-time 98%, **both pass**.

Schema may recover before backlog drains. Do not equate "root cause partially fixed" with "data product is ready to publish".

### 20.4. Audited Correction and Restatement

When the source issues corrections for W14–W18 records:
- Preserve raw immutability, source event ID, original checksum, and version.
- Never fill default money/values without evidence.
- Accept corrections from the authoritative source owner with revision identity.
- Revalidate, reconcile independently if financial, and retain old dispositions.
- Publish new revisions idempotently, avoiding double-counting upon replay.
- Notify consumers of affected report periods and restatements.
- Record approvals, evidence, and closure timestamp.

## 21. Sample Onset RCA Record

~~~yaml
incident_id: RCA-ORDERS-NORTH-20261209
dataset_id: orders_events
rule_id: validity_amount_json_type
rule_version: dq-orders-v7
region: NORTH
window_grain: event_time_one_hour_utc
population: eligible_physical_order_events
baseline_period: "[08:00,14:00) UTC on 2026-12-09"
last_confirmed_good: "[13:00,14:00) UTC"
first_confirmed_breach: "[14:00,15:00) UTC"
onset_resolution: one_hour
validity_breach_threshold: "invalid_rate > 0.05"
first_bad_finalized_at: "2026-12-09T15:10:00Z"
alert_created_at: "2026-12-09T17:10:00Z"
alert_rule: three_consecutive_final_breached_windows
baseline_invalid: "6/600"
regression_invalid: "83/500"
control_south_invalid: "5/500"
descriptive_difference_in_differences_pp: 15.6
source_deployment_candidate:
  version: v2.4
  deployed_at: "2026-12-09T13:50:00Z"
  causal_status: CORRELATED_NOT_PROVEN
first_validity_below_threshold: "[19:00,20:00) UTC"
first_validity_at_baseline: "[20:00,21:00) UTC"
first_timeliness_below_slo: "[16:00,17:00) UTC"
first_timeliness_recovered: "[20:00,21:00) UTC"
evaluation_evidence: FINAL_SYNTHETIC
source_raw_verification: NOT_PROVIDED_BY_AGGREGATES
publication_decision: REQUIRES_BUSINESS_EVIDENCE_AND_APPROVAL
~~~

This record is **synthetic data**. Do not change `causal_status` to CONFIRMED when only rollout timestamps and aggregate rates exist. If record-level evidence later narrows onset further, issue a revision of the report with source pointers explaining the update basis.

### 21.1. Investigation KPIs Must Specify Clock Definitions

| KPI | Suggested Definition | Misinterpretation to Avoid |
|---|---|---|
| Time to detect | Alert − first confirmed breach window start/interval | Do not treat as lag from exact first bad record |
| Time to acknowledge | ACK − alert created | Do not confuse with onset |
| Time to isolate | Cohort/hypothesis identified − alert | Does not equate to root cause confirmed |
| Time to mitigate | Effective mitigation − incident start per SLA | Must document action and evidence |
| Time to verified recovery | Finalized healthy window − first bad | May differ by dimension |
| Time to publication clearance | Approval − affected reporting cutoff | Do not infer from one passing rule |
| False negative detection count | Critical defects unalerted before impact | Needs independent audit/consumer evidence |
| Window evidence coverage | FINAL comparable windows / expected windows | Never fill gaps with zeros |

A three-consecutive-window trigger reduces alert noise yet can **increase detection lag**. For critical financial CDEs, consider immediate hard gates with separate confirmation.

## 22. Anti-Patterns When Pinpointing Degradation Onset

| Mistake | Consequence | Right Approach |
|---|---|---|
| Using alert time as onset | Wrong defect start time | Report onset interval and detection separately |
| Using bucket start as exact timestamp | False precision | Use half-open windows and confidence |
| Inspecting only the latest snapshot | Cannot find first bad | Build timeline from last good |
| Looking only for first invalid record | Confuses baseline noise with regression | Baseline and change-points |
| Mixing event time and ingestion time | Backfill creates fake onset | Label both clock axes |
| Omitting timezone | Errors across DST/offset shifts | UTC or official timezone |
| Using closed intervals on both ends | Boundary events double-counted | `[start,end)` |
| Treating PARTIAL as FINAL | Incomplete denominator | State FINAL/PENDING/ERROR |
| Filling missing hour with 0 errors | Erases uncertainty interval | Gap-aware bracket |
| Treating ERROR_EVALUATING as data FAIL | Misplaced blame | Classify measurement errors separately |
| Reference timeout turned into mismatch | False accuracy decline | UNKNOWN/ERROR, track coverage |
| Omitting numerator/denominator | Low-volume false positives | Report actual counts and sample size |
| Comparing only ROUNDed rates | Misses borderline breaches | Compare exact NUMERIC |
| Unweighted AVG across cohorts | Masks faulty regions | Stratify and weight explicitly |
| Completeness = physical / expected | Duplicates yield >100% | Matched expected unique keys |
| Adding invalid + late as distinct bad IDs | Double-counting | Event ID union |
| Skipping negative controls | Misses shared monitor issues | Source/control comparisons |
| Calling descriptive DiD a causal estimate | Claim exceeds evidence | Parallel trends / reproduction |
| Calling deploy root cause just for preceding alert | Post hoc fallacy | Raw/serializer diff, canary |
| Trusting rule_version text without code hash | Silent rule change | Artifact/config checksums |
| Treating green chart after rollback as sole proof | Simultaneous changes possible | Evaluate alternative causes |
| Closing whole incident when one dimension recovers | Timeliness/reference still broken | Recover per critical rule |
| Counting three bad rows without checking adjacency | Trigger across gaps | Compare timestamps ±1h |
| Mixing windows across rule versions | Non-comparable measurements | Re-evaluate under same contract |
| Using one hour as seasonal baseline | Noise/seasonality distortion | Historical comparable cohorts |
| Relying solely on p-values | Missing impact/effect size | Counts, confidence, severity |
| Scanning thousands of groups ignoring multiple testing | False positives | Backtesting/FDR/min-volume |
| Using a four-row trace to infer full first record | Wrong granularity | Full source population |
| Loosening thresholds to reduce alerts | Hides incidents | Versioned policy/approval |
| Backfill overwriting old counts | Loses onset history | As-was-known / restated |
| No owner/action | Defect known, never fixed | Incident ledger, RACI |
| Offsetting financial error with high overall score | Bypassed critical gate | Fail-closed evidence |
| Closing incident before verifying source correction | Risk of recurrence | Reconciliation and approval |
| Applying one alert policy to all data products | Slow detection for CDEs | Severity-specific gates |

Each row is a test class convertible into a golden vector. In particular, when one root cause affects both validity and timeliness, dashboards **must still preserve both distinct onset milestones**.

## 23. Practice Exercises with Solutions

### Exercise A — Onset vs. Alert

Monitor alerts at 17:10 UTC, yet W14 is the first window with degraded validity. Write an accurate conclusion.

**Solution:** The first confirmed validity-breached window is **[14:00,15:00) UTC**; 17:10 is merely the detection time after three consecutive FINAL windows. Never use 17:10 as source onset.

### Exercise B — Can You Know the Exact Second?

There are 12/100 type-invalid records in W14. Can you write "degradation started at exactly 14:00:00"?

**Solution:** **No.** An hourly aggregate bounds only a one-hour interval. Full raw timestamps and trustworthy source/event clocks are required to narrow further.

### Exercise C — Detection Latency

Start of W14 is 14:00, alert is 17:10. Compute the latency.

**Solution:** **190 minutes** from window start. From the unknown actual onset inside W14 to the alert, latency lies between over 130 and 190 minutes, with no single exact value.

### Exercise D — W15 Timeliness Threshold

NORTH W15 has 5 late out of 100, on-time SLO at least 95%.

**Solution:** `(100−5)/100=95%`, exactly on threshold; no breach. Changing comparison to `<=0.95` is an off-by-one bug.

### Exercise E — W16 Timeliness Threshold

NORTH W16 has 9 late out of 100.

**Solution:** On-time=91%, below 95%, **first timeliness breach W16**, whereas validity already breached starting in W14.

### Exercise F — Baseline Invalid Rate

NORTH W08–W13 has 1 invalid/100 each hour.

**Solution:** **6/600=1%**. Do not assert this is a durable seasonal baseline from just six hours on a single day.

### Exercise G — Incident Invalid Rate

NORTH W14–W18 has 12+15+18+18+20 invalid, 100 records per hour.

**Solution:** **83/500=16.6%**.

### Exercise H — Excess Count

Holding a 1% baseline, there are 500 NORTH records during degradation with 83 invalid.

**Solution:** Baseline expected invalid = `500×1%=5`. Excess ≈ **78 records**; this is a synthetic count difference, not 78 verified event IDs.

### Exercise I — Negative Control

SOUTH W14–W18 has 1 invalid/100 each hour. What is its rate?

**Solution:** **5/500=1%**, zero validity breaches. It helps isolate NORTH, though it is not a randomized control by itself.

### Exercise J — Difference-in-Differences

NORTH rises from 1% to 16.6%; SOUTH stays 1% to 1%. Compute descriptive DiD.

**Solution:** `(16.6−1)−(1−1)=+15.6 percentage points`. Do not equate DiD with complete causal proof.

### Exercise K — Overall W14

NORTH has 12 invalid/100, SOUTH 1 invalid/100. What is the stream-wide rate?

**Solution:** **13/200=6.5%**, lower than NORTH's 12%. Looking only at the pooled rate understates one region's risk.

### Exercise L — Global Invalid Count

NORTH totals 95 invalid, SOUTH 16 across two regions and 16 hours.

**Solution:** **111 invalid / 3,200 physical rows ≈ 3.47%**. A full-day rate does not identify specific onset.

### Exercise M — Global Late Count

NORTH late is 12 baseline, 44 regression, 14 recovery; SOUTH is 2×16=32.

**Solution:** NORTH 70, SOUTH 32, total **102 late rows**. Do not add 111 invalid + 102 late to claim 213 distinct erroneous events, since both sets can overlap.

### Exercise N — Missing W13

W13 NORTH is missing, W12 FINAL/healthy, W14 FINAL/bad. Is onset guaranteed to lie in W14?

**Solution:** **No.** The interval widens to **[13:00,15:00)** due to lacking W13 evidence. Record `GAP/INSUFFICIENT_EVIDENCE`; do not fill zero.

### Exercise O — Missing W15 in Detector

W14, W16, W17 are invalid-breached, yet W15 has no data. Does that satisfy three consecutive hours?

**Solution:** **No**. In the fixture, W16–W18 are consecutive so the first triple is W16, W17, W18, alerting at **19:10** after W18 FINAL.

### Exercise P — W14 PARTIAL

W14 has invalid count 12 yet evaluator state is PARTIAL.

**Solution:** Not eligible for **CONFIRMED_BREACH_WINDOW**. Validity evaluation is UNKNOWN/PENDING; await or restore manifest/watermark per policy without letting PARTIAL become healthy or definitively bad.

### Exercise Q — Event Time vs. Ingestion Time

Event N-1458 has `event_at` 14:58 yet `ingested_at` 15:07. Which hour does it belong to?

**Solution:** **W14 by event time**, **W15 by ingestion time**. When locating the source producing bad data, prioritize source event/commit evidence; when measuring pipeline lag, use both timestamps.

### Exercise R — JSON Number vs. JSON String

Producer v2.3 sends `{"amount_vnd":100}`, v2.4 sends `{"amount_vnd":"100"}`. Why can `->>` mask the defect?

**Solution:** Both yield text `"100"` under `->>`, yet `jsonb_typeof` returns **number** and **string** respectively. Contract v7 requires a JSON number, so the latter FAILS validity.

### Exercise S — Do Not Add Errors Across Dimensions

In W14 there are 12 invalid and 3 late out of 100 physical records. Can you assert 15 distinct records are affected?

**Solution:** **No**, because the sets may overlap. Unique affected records lie in **[12, 15]** if both share the same eligible population; only event IDs compute the exact union.

### Exercise T — Is Pre-Error Deploy the Root Cause?

NORTH producer v2.4 deployed at 13:50, first bad W14. Can you conclude `CAUSE_CONFIRMED`?

**Solution:** **Not yet**. That is temporal correlation; raw source diffs, serializer code/build evidence, canary replays, and simultaneous-change checks are required.

### Exercise U — Unchanged Rule Version Text

All rows say `dq-orders-v7`. What else must be verified?

**Solution:** Verify **implementation build digest, rule config hash, and deployment history**; identical version strings do not rule out silent binary/config changes.

### Exercise V — First Recovery Milestone

NORTH W19 has 2 invalid and 6 late out of 100.

**Solution:** Invalid 2% **no longer breaches validity** (>5% breaches), yet on-time 94% **still breaches timeliness** (<95%).

### Exercise W — Second Recovery Milestone

NORTH W20 has 1 invalid and 2 late out of 100.

**Solution:** Invalid 1% returns to baseline; on-time 98% meets SLO. This is the first hourly window in the fixture where both dimensions recovered.

### Exercise X — Monitor Outage

W14 monitor timed out; raw data was not fully evaluated. Should W14 report a 0% invalid rate?

**Solution:** **No**. Record `ERROR_EVALUATING/UNKNOWN` and preserve denominator/evidence state; you may HOLD publication based on criticality, without automatically concluding the source is clean or faulty.

### Exercise Y — Sample Size

Partition A has 1/10 invalid, partition B has 100/1000 invalid. Should both carry identical certainty because both are 10%?

**Solution:** **No.** B has a larger sample size and usually yields a tighter estimate assuming independent trials; apply confidence intervals and adjust for clustering, volume, and seasonality.

### Exercise Z — Composition Drift

Overall invalid rises after traffic shifts toward a harder-to-validate event type, while within each type invalid rates remain unchanged.

**Solution:** This may be a **composition effect**, not a serializer regression within cohorts. Inspect both stratified and weighted pooled rates.

### Exercise AA — Reference Service 503

Batch accuracy cannot be measured due to reference unavailability. What is the quality status?

**Solution:** Mark **ERROR_EVALUATING/INSUFFICIENT_EVIDENCE**, asserting neither 0% nor 100% accuracy. Trigger technical retry and financial hard gates if relevant.

### Exercise AB — Backfill Alters History

Source backfills events into W14, which was previously FINAL. Should all old counts be overwritten?

**Solution:** **No**. Create a new snapshot revision, retaining **as-was-known** and **restated** views alongside source checkpoint, manifest, rule version, and approval; communicate impact downstream.

### Exercise AC — Narrowing to 5-Minute Onset

W14 has 12 invalid records. Can you assume one invalid per 5-minute bucket and record first bad at 14:00?

**Solution:** **No**. You must inspect full source events, true event/source-commit timestamps, and per-bucket denominators/finality. Distributing an aggregate evenly is unsupported speculation.

### Exercise AD — Closing Incident When Validity Turns Green

W19 validity dropped below the breach threshold; can the whole incident be closed immediately?

**Solution:** **Not by default.** W19 timeliness is still breaching, consumer backlogs or pending source manifests/references may remain, and business publication approval is needed. In the fixture, both dimensions PASS simultaneously only from W20.

## 24. Golden Tests and Acceptance Criteria

### 24.1. Test Matrix by Hypothesis, Window, Timestamp, and Data

| ID | Condition | Expected Result |
|---|---|---|
| G01 | Number of regional-hour aggregates | **32 = 16 hours × 2 regions** |
| G02 | Total observed | **3,200 physical records** |
| G03 | Total expected in fixture | **3,200** |
| G04 | Total invalid JSON type | **111** |
| G05 | Total late | **102** |
| G06 | Fixture finality | **32 FINAL** |
| G07 | Rule versions | **1: dq-orders-v7** |
| G08 | NORTH baseline W08–W13 | **6/600=1%** |
| G09 | NORTH incident W14–W18 | **83/500=16.6%** |
| G10 | NORTH recovery W19–W23 | **6/500=1.2%** |
| G11 | SOUTH baseline | **6/600=1%** |
| G12 | SOUTH incident | **5/500=1%** |
| G13 | NORTH incident late count | **44** |
| G14 | SOUTH incident late count | **10** |
| G15 | NORTH last good validity | **W13** |
| G16 | NORTH first bad validity | **W14 [14:00,15:00)** |
| G17 | NORTH W14 invalid | **12/100** |
| G18 | NORTH W15 invalid | **15/100** |
| G19 | NORTH W16 invalid | **18/100** |
| G20 | NORTH W17 invalid | **18/100** |
| G21 | NORTH W18 invalid | **20/100** |
| G22 | NORTH first timeliness breach | **W16** |
| G23 | NORTH W15 on-time | **95%**, no breach |
| G24 | NORTH W16 on-time | **91%**, breach |
| G25 | NORTH W19 on-time | **94%**, breach |
| G26 | NORTH W20 on-time | **98%**, pass |
| G27 | NORTH W19 invalid | **2%**, no validity breach |
| G28 | NORTH W20 invalid | **1%**, baseline |
| G29 | SOUTH validity breach count | **0** |
| G30 | SOUTH timeliness breach count | **0** |
| G31 | First 3 consecutive validity breaches | **NORTH W14–W16** |
| G32 | Alert trigger | **17:10 UTC** |
| G33 | Alert − start W14 | **190 minutes** |
| G34 | Drop W15 NORTH | Does not bridge W14 to W16 |
| G35 | Drop W13 NORTH | No confirmed immediate last good |
| G36 | W14 PARTIAL | **UNKNOWN**, not FINAL |
| G37 | W14 ERROR_EVALUATING | Not converted to healthy |
| G38 | N-1458 event/ingest buckets | **W14/W15** |
| G39 | JSON number vs. string amount | Two distinct types despite identical text |
| G40 | Producer v2.4 NORTH | **W14–W18** |
| G41 | Producer SOUTH | **v2.3** across entire sample |
| G42 | Descriptive DiD | **+15.6 percentage points** |
| G43 | Excess invalid vs. baseline | **78** estimate |
| G44 | Pooled invalid W14 | **13/200=6.5%** |
| G45 | NORTH recovery pooled invalid | **6/500=1.2%** |
| G46 | First bad window vs. exact record | **Do not equate** |
| G47 | Independent accuracy in fixture | **NOT_ASSESSED** |
| G48 | Completeness when duplicates exist | Matched expected distinct keys |
| G49 | Same rule label yet code changed | Must compare build/config hash |
| G50 | Same fixture/rule/cutoff rerun | Identical onset/alert/counts |

Negative tests like PARTIAL, missing W13/W15, and reference outage are **additional test cases**, not added into the original 32 golden rows. Golden assertions must verify window identity, state, numerator/denominator, timestamp, and confidence—not merely a boolean PASS.

### 24.2. SQL Assertion Detecting Deviation from Expected Onset

~~~sql
WITH expected (
    region,first_validity,first_timeliness
) AS (
  VALUES
   ('NORTH'::TEXT,
    TIMESTAMPTZ '2026-12-09 14:00:00+00',
    TIMESTAMPTZ '2026-12-09 16:00:00+00'),
   ('SOUTH'::TEXT,
    NULL::TIMESTAMPTZ,NULL::TIMESTAMPTZ)
), actual AS (
  SELECT
      region,
      MIN(window_start) FILTER (
        WHERE validity_breach IS TRUE
      ) AS first_validity,
      MIN(window_start) FILTER (
        WHERE timeliness_breach IS TRUE
      ) AS first_timeliness
  FROM dq_rca_measures
  GROUP BY region
)
SELECT
    e.region,
    e.first_validity AS expected_validity,
    a.first_validity AS actual_validity,
    e.first_timeliness AS expected_timeliness,
    a.first_timeliness AS actual_timeliness
FROM expected AS e
LEFT JOIN actual AS a
  ON a.region=e.region
WHERE a.region IS NULL
   OR e.first_validity IS DISTINCT FROM a.first_validity
   OR e.first_timeliness IS DISTINCT FROM a.first_timeliness;
~~~

Expected **0 rows**. On mismatch, check finality, hour timezone, threshold equality, rule/producer version, and fixture. Never take faulty output and alter golden labels to make tests green.

### 24.3. Golden SQL Totals Do Not Replace Hourly Tests

~~~sql
WITH totals AS (
    SELECT
        COUNT(*) AS regional_hours,
        SUM(observed_events) AS observed,
        SUM(invalid_amount_type) AS invalid,
        SUM(late_events) AS late
    FROM dq_rca_hourly
)
SELECT
    *,
    regional_hours=32 AND observed=3200
      AND invalid=111 AND late=102 AS golden_pass
FROM totals;
~~~

Expected `golden_pass=TRUE`. Matching totals can still mask invalid records **misattributed from W14 to W15**; combine with assertions on first breach milestone, contiguity, and source cohorts.

### 24.4. Acceptance Criteria

- **32/32 regional-hour fixtures** exist, 16 hours per region, no duplicate keys.
- SQL and Java evaluate **the same 32 payload counters, same policy, and UTC time semantics**.
- Totals: expected/observed=3,200, invalid=111, late=102.
- NORTH validity first bad W14 and last good W13.
- NORTH timeliness first bad W16; W15 equality at 95% still PASSES.
- SOUTH has zero breaches in the sample.
- Three-window validity alert computed at **17:10**, with contiguity/time checks.
- W19 validity drops below threshold while timeliness still breaches; W20 both pass.
- Baseline/incident/control rates and DiD=15.6pp match expected.
- When W13/W15 are missing or W14 is PARTIAL, detector does not "auto-repair" absences.
- Alert time is not substituted for onset; raw samples are not substituted for full populations.
- Without independent accuracy/reference in the fixture, report **NOT_ASSESSED**.
- Producer v2.4 cause remains a **hypothesis** until raw diff/canary confirmation.

## 25. Practical Implementation Checklist

- [ ] Dataset, source owner, business context, and severity confirmed.
- [ ] Event time, source commit, ingestion, evaluation, alert, and ACK times kept unmixed.
- [ ] Windows are half-open and timezone/cutoff are versioned.
- [ ] Numerator/denominator are meaningful and share the same population.
- [ ] Source manifest/reference are complete and FINAL when required by the rule.
- [ ] PARTIAL/ERROR/missing windows display UNKNOWN or distinct governance states.
- [ ] Last good and first bad share the same rule/implementation version.
- [ ] Do not compare ROUNDed rates against thresholds.
- [ ] Alert policy specifies N consecutive hours, adjacency, and finality.
- [ ] Report onset intervals without fabricating an exact first-bad second.
- [ ] Low-volume, seasonality, composition, and sampling checked.
- [ ] Negative controls and source/producer/partition drill-downs performed.
- [ ] Source deployment/config/feature flag timeline backed by independent evidence.
- [ ] Rule binary/config hash stored to detect policy confounders.
- [ ] Raw event records, source identity, and source version available for verification.
- [ ] CUSUM/EWMA/other detectors backtested and confidence-tagged if used.
- [ ] Effect size, counts, false-alert budget, and multiple testing explained.
- [ ] Never assert causal root cause from correlation/DiD alone.
- [ ] Falsification criteria and reproducible tests defined for hypotheses.
- [ ] Timeliness onset and recovery tracked separately from other dimensions.
- [ ] Validity improvement does not automatically clear accuracy/evidence/consumer impact.
- [ ] Critical CDE hard gates block when vital evidence is missing.
- [ ] Raw, manifest, reference, snapshot, and incident records are versioned/immutable.
- [ ] Corrections/replays are idempotent, with approvals and restatement when needed.
- [ ] Golden suite includes gaps, partial windows, zero denominators, and source version changes.
- [ ] SQL and Java implement compatible nullable/unknown policies.
- [ ] Dashboards display last-good, first-bad, alert, owner, and evidence links.
- [ ] Postmortem RCA records confidence, uncertainty, alternative hypotheses, and owners.
- [ ] Reconciled 32 fixture rows, 30 exercises, and 50 golden test IDs.
- [ ] Full coverage of all six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

## 26. Key Takeaways

1. **Onset does not equal alert time.** NORTH validity degraded in **W14=[14:00,15:00)**, whereas the three-FINAL-window alert fired at **17:10 UTC**.
2. **Last-known-good/first-known-bad require evidence.** W13 FINAL is last good; if W13 is missing, the onset interval widens or remains unconfirmed.
3. **Dimensions can degrade and recover independently.** NORTH timeliness only breached starting in W16; in W19 validity stopped breaching, yet timeliness met SLO only at W20.
4. **Preserve numerators/denominators and controls.** NORTH rose from 1% to 16.6% invalid while SOUTH held at 1%, yielding a +15.6pp descriptive contrast—which does not by itself prove causality.
5. **Event time, ingestion time, and evaluation time are distinct clocks.** A W14 event can be ingested in W15; backfill does not alter source event time.
6. **Reliable RCA requires falsifiable hypotheses.** Deployment timestamps must be paired with raw payload diffs, producer/validator versions, canaries, and checks for simultaneous changes.
7. **Corrections must preserve history and check downstream.** Do not erase old evidence just to turn a dashboard green; require versioned re-evaluation, owners, approvals, and restatement.
8. Pinpointing when degradation began unifies **profiling, SQL/Java, the six DATA_QUALITY dimensions, monitoring, and defect-handling processes** into a reproducible, accountable workflow.
