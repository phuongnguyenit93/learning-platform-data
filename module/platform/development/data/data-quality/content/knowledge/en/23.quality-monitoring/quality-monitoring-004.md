# Monitoring Freshness, Volume, Distribution, and Error Rate

A dashboard displays `last_event_time=10:09:40` at **10:15 UTC**, so it reports “data is fresh”. However, partition `P1` only received events up to `10:07:20`, the source currently has only **980/1,000 expected events**, and **30/980 records** failed quality rules. A system can show a green “overall source freshness” indicator while one partition is losing data and error rates climb. Conversely, a large distribution shift might reflect a genuine promotional campaign rather than a broken pipeline.

This lesson, **“Monitoring Freshness, Volume, Distribution, and Error Rate”**, belongs to the **Quality Monitoring** chapter of the **DATA_QUALITY** module. Following the module's focus, we measure **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than just checking formats. Learners practice profiling, metric/rule contracts, anomaly detection, handling failing records, pipeline monitoring, and controls in **PostgreSQL/Java**.

The lesson builds **a data quality observability system**: defining populations and denominators, measuring every layer ingest→decision→publication, comparing against source schedules and comparable baselines, classifying `PASS/WARN/BLOCK/UNKNOWN`, and emitting alerts with owners and drill-down capability. All thresholds, sources, and numbers in the examples are **learning assumptions**, not universal SLA standards.

> **Principle:** “No alerts” does not mean “good data”. Every chart must know **which sources must appear, up to what timestamp data arrived, which set the metric covers, whether it is finalized, and which measurement errors exist**. **Freshness, volume, distribution, and error rate must be viewed together**, without taking a combined average to mask hard failures in individual partitions or consumers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **event freshness, arrival freshness, processing delay, publication lag, watermark progress**, and **source completeness**.
2. Define volume metrics from **expected unique events/partitions** and recognize when `COUNT(*)` is inflated by retries or deflated by pipeline failures.
3. Calculate **error rates over the right denominator**, separating missing, invalid, reference-error, quarantined, duplicate delivery, and unknown items.
4. Monitor distributions across categories, numeric buckets, NULLs, unseen/missing categories, and comparable cohorts.
5. Compute and interpret a simple shift statistic such as **Population Stability Index (PSI)** alongside preconditions and limitations.
6. Build a **metric contract** carrying source snapshot, window, as-of, scope, numerator/denominator, baseline, policy version, and measurement status.
7. Use PostgreSQL 15+ to construct fixtures, measure freshness/volume/error/distribution, reconcile raw→decision, and build a quality gate.
8. Use Java 17+ to compute a monitoring report with stable arithmetic and transparent hard gates.
9. Design dashboards, tiered alerts, cooldown/hysteresis, ownership, evidence, and incident response workflows.
10. Solve quantitative exercises and distinguish **monitoring PASS** from **consumer READY**.

## 2. Four Non-Interchangeable Metric Groups

| Group | Answers | Measurement Example | Blind Spot If Viewed Alone |
|---|---|---|---|
| **Freshness** | How far behind evaluation time is the latest observed data? | `as_of−MAX(event_at)` per partition | One recent event masks largely missing source data |
| **Volume** | Did the expected number of events/keys/partitions arrive? | `observed_unique/expected_unique` | Matching count yet wrong event IDs or duplicated replacements |
| **Distribution** | How is the shape of data shifting? | Region shares, histograms, PSI | Drift may be legitimate; identical distributions can still hold bad data |
| **Error rate** | How many records failed rules? | `quarantined_unique/assessed_unique` | Measuring only processed rows can miss unarrived data |

Quality monitoring also requires **measurement latency, job health, pipeline backlog, source partition inventory, and consumer versions**. The four title groups form the **core of the dashboard**, yet alone cannot prove every DQ dimension or release decision.

### 2.1. Four Measurements, Four Business Questions

- `Freshness 320s`: maximum raw event time across all partitions is 320 seconds behind `as_of`.
- `Volume coverage 98%`: raw unique count is only 980/1,000 expected.
- `Region PSI≈0.044`: accepted region share shifted from 70/30 to 60/40.
- `Observed error rate≈3.06%`: 30/980 evaluated unique raw records were quarantined.

**Overall freshness may PASS** and **distribution PSI may sit below threshold** even while **volume and error hard gates FAIL**. Never compute an `average_score=...` to decide READY by offsetting failures.

## 3. Running Fixture: One Window with Two Partitions

Source `ORDER_API`, tenant `T1`, event window `W0=[2026-12-10T10:00:00Z,10:10:00Z)`, evaluated at `as_of=2026-12-10T10:15:00Z`. The closed, verified manifest records **500 unique events in each partition P0 and P1**, totaling **1,000**.

| Attribute | P0 | P1 | Overall Source |
|---|---:|---:|---:|
| Expected unique per manifest | 500 | 500 | 1,000 |
| Observed raw unique | 500 | 480 | 980 |
| Coverage | 100% | 96% | 98% |
| Latest raw `event_at` | 10:09:40 | 10:07:20 | 10:09:40 |
| Event freshness at 10:15 | 320 seconds | 460 seconds | 320 seconds |
| Accepted | 500 | 450 | 950 |
| Quarantined | 0 | 30 | 30 |

Additional fixture details:

- There are **1,005 delivery attempts**, including **25 redeliveries with identical event ID/hash**; after deduplication, **980 unique** remain.
- **950 ACCEPTED**, **30 QUARANTINED**, and **0 PENDING/UNKNOWN decisions** among the 980 received.
- Breakdown of the 30 failing records: **10 `INVALID_AMOUNT`**, **12 `MISSING_MERCHANT`**, **8 `REF_MERCHANT_UNKNOWN`**.
- `region_code` distribution across **950 accepted**: `NORTH=570`, `SOUTH=380`.
- Authorized comparable baseline with matching semantics/cohort containing **10,000 accepted events**: `NORTH=7,000`, `SOUTH=3,000`.
- Illustrative thresholds: **max freshness 360s per partition**, **minimum receipt coverage 99%**, and **max observed error rate 1%**.
- Illustrative distribution PSI warning threshold is **0.1**, **not a universal standard**.

### 3.1. Expected Conclusions Before Writing SQL

```text
Raw manifest:                1000 expected
Raw unique:                   980 observed
Delivery attempts:           1005
Identical extra attempts:      25
Decision population:          980
Accepted:                      950
Quarantined:                    30
Decision coverage:         980/980 = 100%

Global latest event:       10:09:40 -> age 320s, PASS
P0 latest event:           10:09:40 -> age 320s, PASS
P1 latest event:           10:07:20 -> age 460s, BLOCK freshness

Source coverage:           980/1000 = 98%, BLOCK
Observed error rate:        30/980 ≈ 3.0612%, BLOCK
Accepted region:           570/950=60% NORTH,
                           380/950=40% SOUTH
Region PSI:                ≈ 0.04418, no PSI alert at 0.1

Overall critical data gate: BLOCK
```

**Note:** `decision coverage=100%` over 980 received events **does not convert** the 20 missing events into evaluated data. The 3.06% error rate describes only the **980 observed events**, not the error rate of all 1,000 expected events.

## 4. Metric Contracts: One Number Is Not Enough

A usable metric needs at least:

```yaml
metric_id: dq.source_event_freshness
metric_version: v2
source_system: ORDER_API
tenant_id: T1
dataset_id: order_events
event_time_field: event_at
event_time_timezone: UTC
window_start: 2026-12-10T10:00:00Z
window_end: 2026-12-10T10:10:00Z
as_of: 2026-12-10T10:15:00Z
source_snapshot_id: source-W0-v1
manifest_id: manifest-W0-v1
partition_id: P1
grain: tenant+source+event_id
population: deduplicated_raw_unique
metric_unit: seconds
aggregation: as_of_minus_max_event_at
rule_version: dq-order-v4
reference_version: merchant-ref-v1
policy_version: mon-policy-v1
threshold_max: 360
measurement_status: MEASURED
owner: orders-data-owner
evidence_ref: restricted://monitor/W0/P1
```

**This metadata is an example model**, not a mandate to use this exact YAML syntax. In particular, **population, as-of, and scope** are essential: a rate over received events must never be compared against a rate over accepted events as though they were the same metric.

### 4.1. Numerator, Denominator, and Measurement Status

Example of a broken metric contract:

```text
error_rate = 30 / ?
```

There are at least three distinct denominators:

- **30/980**: quarantined / **assessed** raw unique events.
- **30/950**: quarantined / accepted — *not* an observed error rate, because 950 excludes the failing records.
- **30/1000**: quarantined / manifest expected — pulls 20 **unobserved** events into the denominator, making defects look artificially smaller.

State `30/980` explicitly and display `20 missing from source` alongside it. If quality evaluation only processed 970/980 events, do not treat the 10 unevaluated events as PASS; emit `PENDING/UNKNOWN` and report evaluation coverage.

## 5. Freshness: Which Clock Should You Use?

Given evaluation time `t` and the latest event timestamp among checked events in population `P`:

\[
freshness_{\text{event}}(P,t)
=t-\max_{e\in P}(event\_at(e)).
\]

If `t=10:15:00` and the newest event timestamp is `10:09:40`:

\[
freshness_{\text{event}}=5\text{ min }20\text{ sec}
=320\text{ seconds}.
\]

Yet multiple clocks must be monitored separately:

| Name | Formula / Definition | When Used |
|---|---|---|
| **Event freshness** | `as_of−max(event_at)` | Freshness of business events |
| **Arrival freshness** | `as_of−max(received_at)` | Are new messages still arriving? |
| **Arrival lag** | `received_at−event_at` per event | How delayed is source delivery? |
| **Processing delay** | `processed_at−received_at` | Internal processing backlog |
| **Publication freshness** | `as_of−last_published_business_event_at` | How fresh is consumer-visible data? |
| **Publication latency** | `published_at−event_at` or finalized time | Meeting publication SLAs |
| **Watermark lag** | `as_of−effective_watermark` when sharing clock semantics | Stream progress vs. wall-clock time |
| **Heartbeat age** | `as_of−last_heartbeat_at` | Detecting silent sources/operators |

**Do not substitute these clocks for one another.** A system emitting a heartbeat every second without sending any business events can still be missing data; a stream ingesting rapidly whose projection fails has **arrival freshness PASS, publication freshness FAIL**.

### 5.1. Compute Per Partition Instead of Global MAX Only

| Scope | Latest raw event | Age at 10:15 | Threshold 360s |
|---|---|---:|---|
| Global | 10:09:40 | 320s | PASS |
| P0 | 10:09:40 | 320s | PASS |
| P1 | 10:07:20 | 460s | **BLOCK** |

A fresh P0 record **masks P1's staleness** when looking only at global `MAX`. Dashboards need at least **per-partition freshness**, stale partition count, and **max age** across active expected partitions.

### 5.2. Scheduled Sources Are Not Streaming Sources

For a source shipping snapshots every 6 hours, `as_of−max(event_at)` naturally grows to hours. A 360s threshold would trigger false alarms. Contracts need:

- source schedule (business hours/days, timezone, holidays, expected arrival windows);
- publication deadlines and grace periods for late events;
- mandatory partitions/tenants and idle policies;
- consumer criticality;
- how to confirm a valid **zero-transaction day**.

**No new data** can be normal if the manifest verifies `expected=0`; however, **no data plus missing manifest** is `UNKNOWN_SOURCE_ACTIVITY`, not `PASS_EMPTY`.

### 5.3. Clock Skew and Future Timestamps

If `max(event_at)>as_of`, freshness is negative; never wrap it in `GREATEST(0,freshness)` and call it “ultra-fresh”. Emit `CLOCK_SKEW_OR_FUTURE_EVENT` backed by clock-sync, timezone, and semantic-time checks. Allowed skew thresholds also require policy versions.

If `event_at` goes unchecked and one event arrives stamped year 2099, global max can keep dashboards permanently “green”. Validate **timestamp validity, max future skew, and min plausible event time** before measuring freshness.

### 5.4. Raw Freshness Differs from Accepted Freshness

In the fixture, the newest accepted record in P1 can be **older** than raw P1 if the latest events in that partition were quarantined. Therefore display **both raw event freshness and accepted/publication freshness**. If raw keeps arriving while accepted stalls, it may indicate a **rule/reference incident** rather than a stopped source.

Never use raw freshness as proof that consumers received updates.

## 6. Volume: Verify “Expected” Before Dividing

A source completeness ratio:

\[
receipt\_coverage
=\frac{observed\_unique\_source\_events}
       {verified\_expected\_unique\_events}.
\]

Fixture:

\[
\frac{980}{1000}=98\%.
\]

P0 `500/500=100%`; P1 `480/500=96%`. **Do not compute 1,005 delivery attempts / 1,000 expected = 100.5%**; retries are physical deliveries, not distinct new business events.

### 6.1. Four Distinct Volume Types

1. **Delivery attempts:** includes retries/duplicates.
2. **Raw unique identities:** verified event ID/hash and namespace.
3. **Accepted unique events:** passed business quality gates.
4. **Published unique fact keys:** available for consumers by version.

Reconcile end-to-end:

```text
manifest expected = 1000
        │
        ├── observed raw unique = 980
        │     ├── ACCEPTED = 950
        │     └── QUARANTINED = 30
        │
        └── missing from source = 20 (P1)
                 ↓
        accepted -> published fact keys (reconcile separately)
```

`950/980` is acceptance share, **not receipt coverage**; `950/1000` can serve as an **end-to-end usable coverage** when source/consumer contracts permit, under a distinct metric name.

### 6.2. Zero Counts Do Not Share One Meaning

| Case | Conclusion |
|---|---|
| Manifest closed/verified, expected=0, raw=0 | `EMPTY_VALID` if permitted by source schedule |
| Manifest expected>0, raw=0 | `BLOCK_SOURCE_MISSING` |
| Manifest missing or unclosed, raw=0 | `UNKNOWN_MANIFEST` |
| Raw=500, accepted=0, all quarantined | Receipts arrived, **quality incident** |
| Metric job did not run, zero result rows | `UNKNOWN_MEASUREMENT_MISSING` |
| Partition undiscovered | Cannot assume zero expected (`UNKNOWN_PARTITION_INVENTORY`) |

When the denominator is 0, a conventional ratio is undefined. Use **explicit states + evidence**, never forcing `0/0=100%`.

### 6.3. Sources Without Manifests

You can track **volume anomalies** against hourly/daily/partition baselines, yet that is an **expected estimate**, not proof the source delivered 100%. A 20% drop vs. history may reflect holidays or business seasonality; keep status `EXPECTED_ESTIMATED` along with confidence bounds.

## 7. Error Rate: Which Metric and Over Which Set?

The fixture contains 980 evaluated raw unique events:

| Decision | Reason | Event Count |
|---|---|---:|
| ACCEPTED | — | 950 |
| QUARANTINED | `INVALID_AMOUNT` | 10 |
| QUARANTINED | `MISSING_MERCHANT` | 12 |
| QUARANTINED | `REF_MERCHANT_UNKNOWN` | 8 |
| PENDING/UNKNOWN | — | 0 |
| **Total** | | **980** |

Observed error rate:

\[
error\_rate
=\frac{10+12+8}{980}
=\frac{30}{980}\approx3.0612\%.
\]

With threshold `≤1%`, **BLOCK**. Even though 950 were accepted, a tiny reference discrepancy in a settlement source can be a hard failure despite a low rate; **thresholds never replace critical-rule gates**.

### 7.1. Counting Unique Events vs. Violations

One event may fail both amount and merchant rules, so track separately:

- `error_affected_events`: count of **unique events** with at least one error, without double-counting.
- `violation_occurrences`: total rule violation instances.
- `reason_affected_events`: distinct events per reason code.
- `critical_event_count`: distinct events violating at least one hard rule.

If one event triggers three violations, it remains **one failing event** in the event error-rate numerator. Never compute `SUM(violation_occurrences)/raw_unique` and call it “failing record rate”, as the value could even exceed 100%.

### 7.2. Explicit Measurement Status When PENDING Exists

Suppose only 970/980 events have been evaluated, yielding 30 failures:

- Observed assessed-error rate: `30/970≈3.09%`.
- Evaluation coverage: `970/980≈98.98%`.
- There are **10 unknown decisions**, not yet counted as final accepted or failed.

**Do not report 30/980 as a final error rate** while 10 events remain unevaluated. If consumers require full decisions, emit **UNKNOWN/NOT_READY** regardless of how low the observed rate appears.

### 7.3. Separating Errors by Cause and Severity

- **Syntax/type/validity:** missing required fields, bad enums, invalid negative numbers.
- **Reference/consistency:** unknown merchant, currency code not effective.
- **Accuracy:** amount differs from ledger or verified truth sample.
- **Uniqueness:** duplicate recording of the same business event.
- **Timeliness:** late beyond policy, overdue consumer publication.
- **Access/privacy:** cross-tenant leakage or unauthorized usage.

A single **PII/cross-tenant breach** can require BLOCK even when total event error rate is under 1%. Every reason needs its own `owner, severity, version, field path, evidence`, and policy.

## 8. Distribution: Counting All Groups and Preserving Population

Distribution measures **category proportions or value-bucket shares** within a defined population. In the fixture, we examine only the **950 accepted events** with valid `region_code`:

| Region | Baseline accepted (n=10,000) | Current accepted (n=950) |
|---|---:|---:|
| NORTH | 7,000 = 70% | 570 = 60% |
| SOUTH | 3,000 = 30% | 380 = 40% |
| **Total** | **10,000** | **950** |

Distinguish:

- **Distribution shift**: share changes 70/30 → 60/40.
- **Volume change**: 10,000 baseline vs. 950 current may simply reflect **unequal period sizes**; PSI operates on proportions, not raw counts.
- **New category**: a new region value appearing only in current (e.g., `CENTRAL`).
- **Missing category**: NULL, empty string, unknown label, or unseen reference category.
- **Mapping drift**: source changes normalization from `N` to `NORTH`, creating a fake “new group” in histograms.

Never drop `NULL/UNKNOWN` from the denominator silently; if the metric targets accepted rows with valid regions, **track the excluded share separately** and do not claim the full raw population matches that distribution.

### 8.1. Numeric Distributions Need Stable Buckets

For amounts, bins could be:

```text
[-∞,0)       negative amounts
[0,1)        zero minor units
[1,100000)
[100000,1000000)
[1000000,+∞)
NULL/INVALID
```

Bins must share exact boundaries and units **across baseline and current**. If one side uses VND minor units and the other USD major units, histograms **cannot be compared**. Where valid refunds exist, negative values are not invalid by default—consult business contracts.

**Never compute separate min/max quantiles per period and compare resulting 20%/20%/… buckets**: self-adjusting bin edges make shifting data look identical. Pin bin edges via baselines/policies.

### 8.2. Cohort-Based Analysis

Compare matching:

- tenant, source, product line/merchant;
- event-time window, hour of day / day of week;
- schema/semantic version;
- currency/unit/reference version;
- validity/acceptance policy;
- partitions, producer release/canary cohorts.

If source v3 adds a new region, baseline v2 may **no longer be compatible**; confirm mapping/semantic migration before firing drift alerts instead of labeling every schema evolution bad data.

## 9. Population Stability Index (PSI) in the Example

Given baseline proportions `p_i` and current proportions `q_i` over identical buckets:

\[
PSI=\sum_i(q_i-p_i)\ln\left(\frac{q_i}{p_i}\right).
\]

Two buckets in the fixture:

\[
p=(0.70,0.30),\qquad q=(0.60,0.40).
\]

\[
PSI
=(0.60-0.70)\ln(0.60/0.70)
+(0.40-0.30)\ln(0.40/0.30)
\approx0.04418.
\]

PSI equals 0 when two observed distributions match identically across non-degenerate bins. PSI does not state **root cause**, is not an error probability, and **never proves data accuracy**. A shift from 70% to 60% is **10 percentage points**; even though PSI 0.044 sits below the illustrative 0.1 threshold, owners may still investigate if business impact is large.

### 9.1. Preconditions to Check Before Computing PSI

1. **Identical category/bucket definitions**, no mapping/unit changes.
2. **Identical population semantics** (e.g., accepted under compatible rules).
3. **Adequate sample size**, avoiding drift claims on a few dozen sparse rows.
4. **Approved baseline**, free of unresolved incidents.
5. **All categories present** in both sets; zero bins require an explicit policy.
6. **No silent filtering:** monitor events excluded from the distribution.
7. **Matched as-of/finality**; avoid comparing provisional windows to finalized baselines unless allowed.
8. **Cohort comparability**: seasonality, calendars, and producer versions.

### 9.2. The Zero-Probability Problem

If `p_i=0` and `q_i>0`, `ln(q_i/p_i)` is undefined; the same holds if `q_i=0` and `p_i>0`. Two options:

- **Emit `NEW_CATEGORY` / `VANISHED_CATEGORY`** and return `PSI_NOT_MEASURABLE`, triggering taxonomy review.
- Apply versioned smoothing (e.g., 0.5 pseudo-count per bin) **uniformly to both distributions**; record bin count, sample sizes, and method without shifting thresholds silently.

Never use `COALESCE(PSI,0)` to turn unmeasurable data into PASS. When categories are numerous or samples small, supplement with **total variation distance, Jensen–Shannon divergence, quantiles, and baseline confidence** as appropriate; no single “drift score” catches every anomaly.

## 10. Baselines: Which History Is Valid to Compare?

A baseline needs explicit **identity and selection rationale**:

```text
baseline_id = order-region-weekday-v1
source      = ORDER_API
tenant      = T1
population  = accepted unique order events
time_scope  = matched business weekday/hour cohort
rule_version / semantic_version = compatible
approved_by = data-product-owner
valid_from  = 2026-12-01
valid_to    = until next review
sample_size = 10000
categories  = NORTH,SOUTH
quality     = no unresolved blocking incident
```

**Do not blindly pick yesterday** if yesterday was a holiday, suffered a source incident, shipped a release, or had calendar shifts. For periodic data:

- Match **hour of day** and **day of week**.
- Separate **holidays/campaigns/paydays** when they alter legitimate behavior.
- Record **confidence/sample size** and historical variance.
- Monitor baseline drift over time under owner review.
- Prevent baselines from auto-updating from defective data (**baseline contamination**).

### 10.1. Rate Alerts Differ from Count Alerts

At high volume, a low error rate still yields **many failing records in absolute terms**. Conversely, low volume causes noisy percentage swings. A solid alert combines:

```text
error_rate > 1%
AND assessed_unique >= 200
OR critical_error_event_count > 0
OR data_missing_from_manifest > 0 at required deadline
```

This is purely illustrative. For hard privacy or monetary failures, **never wait for 200 records** before alerting. Tune denominators and minimum samples per metric rather than “ignoring errors” during low volume.

## 11. Metric Status Matters Just as Much as Metric Value

When checks have not run or sources are incomplete, **no number** does not equal **0**.

| Status | Meaning | Application |
|---|---|---|
| **MEASURED_FINAL** | Sufficient evidence for sealed window/cohort | Policy thresholds may apply |
| **MEASURED_PROVISIONAL** | Window/partition still updating | Provisional view, not final |
| **NOT_MEASURABLE** | Missing valid denominator/buckets/clock | Never force rate to 0 |
| **UNKNOWN_MANIFEST** | Cannot verify expected source scope | Completeness cannot PASS |
| **UNKNOWN_DEPENDENCY** | Lookup/reference/monitoring store failed | Never substitute “no errors” |
| **MISSING_MEASUREMENT** | Observation failed to arrive on time | Heartbeat/monitor incident |
| **NOT_APPLICABLE** | Metric does not apply per versioned contract | Exclude from pass-rate denominator |
| **INVALID_OBSERVATION** | Negative count, future skew, version mismatch | BLOCK/UNKNOWN by severity |
| **EMPTY_VALID** | Proven expected=0 and raw=0 | Do not divide `0/0` into a ratio |
| **FAILED_POLICY** | Trustworthy metric breaches threshold | WARN/BLOCK per policy |

**Reporting `error_rate=0` when `raw_unique=0` and the manifest is unverified is methodologically wrong.** Emit `UNKNOWN/MISSING` rather than showing green on the dashboard.

### 11.1. Distinguishing Monitor Failure from Data Failure

- **Data failure:** pipeline measured cleanly and quarantined 30 records.
- **Monitor failure:** metric job skipped, query timed out, or profiler lacked permissions.
- **Both:** source is broken while monitoring also failed; never lose either reason.

Monitoring SLOs should track **metric coverage, metric latency, collector correctness, and metric backfill processes**—not data alone.

## 12. PostgreSQL 15+: Monitoring Data Model

The examples below run on **PostgreSQL 15+ inside an isolated sandbox schema/database**. Never execute seed scripts against production. The goal is illustrating **versioned, denominator-aware monitoring**; production adds RBAC, retention, partitioning, lineage, real raw hashes, and concurrency controls.

### 12.1. Source Manifest per Partition

```sql
CREATE TABLE dq_mon_manifest (
    run_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    expected_unique BIGINT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    PRIMARY KEY (run_id, partition_id),
    CHECK (window_end > window_start),
    CHECK (expected_unique >= 0)
);
```

**The manifest table is source-verified evidence**, never populated by running `COUNT(*)` over raw tables. Without a manifest, emit `EXPECTED_ESTIMATED` from a baseline or `UNKNOWN_MANIFEST`—never assume observed equals expected.

### 12.2. Raw Unique Events, Delivery Attempts, and Decisions

```sql
CREATE TABLE dq_mon_raw (
    run_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    region_code TEXT,
    merchant_id TEXT,
    amount_minor NUMERIC(24,0),
    currency_code TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    PRIMARY KEY (run_id, event_id)
);

CREATE TABLE dq_mon_delivery (
    run_id TEXT NOT NULL,
    attempt_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    partition_id TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, attempt_id),
    FOREIGN KEY (run_id,event_id)
      REFERENCES dq_mon_raw(run_id,event_id)
);

CREATE TABLE dq_mon_decision (
    run_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    disposition TEXT NOT NULL,
    reason_code TEXT,
    rule_version TEXT NOT NULL,
    reference_version TEXT NOT NULL,
    assessed_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id,event_id),
    FOREIGN KEY (run_id,event_id)
      REFERENCES dq_mon_raw(run_id,event_id),
    CHECK (disposition IN ('ACCEPTED','QUARANTINED')),
    CHECK (
      (disposition='ACCEPTED' AND reason_code IS NULL)
      OR
      (disposition='QUARANTINED' AND reason_code IS NOT NULL)
    )
);
```

`dq_mon_raw` holds **properly identity-deduplicated raw events**. Before inserting, the source adapter must distinguish **same ID + same hash = retry** from **same ID + different payload = conflict**, never overwriting old raw identities blindly. The fixture assumes this step already ran; `dq_mon_delivery` preserves attempt history for retry metrics.

### 12.3. Baselines and Versioned Metric Observations

```sql
CREATE TABLE dq_mon_baseline_dist (
    baseline_id TEXT NOT NULL,
    metric_name TEXT NOT NULL,
    category TEXT NOT NULL,
    sample_count BIGINT NOT NULL,
    PRIMARY KEY (baseline_id,metric_name,category),
    CHECK (sample_count >= 0)
);

CREATE TABLE dq_mon_observation (
    run_id TEXT NOT NULL,
    metric_id TEXT NOT NULL,
    metric_version TEXT NOT NULL,
    scope_key TEXT NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    as_of TIMESTAMPTZ NOT NULL,
    numerator NUMERIC(24,6),
    denominator NUMERIC(24,6),
    observed_value NUMERIC(24,10),
    value_unit TEXT NOT NULL,
    measurement_status TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    baseline_id TEXT,
    evidence_ref TEXT NOT NULL,
    PRIMARY KEY (
        run_id,metric_id,metric_version,
        scope_key,window_start,as_of
    ),
    CHECK (
        measurement_status IN (
            'MEASURED_FINAL','MEASURED_PROVISIONAL',
            'NOT_MEASURABLE','UNKNOWN_MANIFEST',
            'UNKNOWN_DEPENDENCY','MISSING_MEASUREMENT',
            'NOT_APPLICABLE','INVALID_OBSERVATION',
            'EMPTY_VALID','FAILED_POLICY'
        )
    ),
    CHECK (window_end > window_start)
);
```

This observation table is a **minimal model**, omitting policy/owner approvals, partition inventories, status transition histories, and incident alerts. Never persist a zero-denominator rate marked `MEASURED_FINAL`. Measurements must operate over **transactional or versioned snapshots** so collectors never read mid-mutation manifests.

## 13. PostgreSQL: Reproducible Fixture Setup

### 13.1. Manifests for Two Partitions

```sql
INSERT INTO dq_mon_manifest (
    run_id,tenant_id,source_system,source_snapshot_id,
    partition_id,window_start,window_end,
    expected_unique,manifest_closed,manifest_verified
)
VALUES
(
    'monitor-W0-r1','T1','ORDER_API','source-W0-v1',
    'P0','2026-12-10T10:00:00Z','2026-12-10T10:10:00Z',
    500,TRUE,TRUE
),
(
    'monitor-W0-r1','T1','ORDER_API','source-W0-v1',
    'P1','2026-12-10T10:00:00Z','2026-12-10T10:10:00Z',
    500,TRUE,TRUE
);
```

### 13.2. Generating 980 Unique Events with Fixed Event Times

Instead of hand-listing 980 rows, use `generate_series`. In P0, the last event has `event_at=10:09:40`; in P1, `10:07:20`. Timestamps use integer second offsets rather than `NOW()`, ensuring reproducible tests.

```sql
WITH numbered AS (
    SELECT GENERATE_SERIES(1,980) AS i
),
with_event_time AS (
    SELECT
        i,
        CASE
          WHEN i <= 500 THEN 'P0'
          ELSE 'P1'
        END AS partition_id,
        TIMESTAMPTZ '2026-12-10T10:00:00Z'
        + (
            CASE
              WHEN i <= 500
                THEN FLOOR(((i-1)::NUMERIC*580)/499)
              ELSE
                FLOOR(((i-501)::NUMERIC*440)/479)
            END
          ) * INTERVAL '1 second' AS event_at
    FROM numbered
)
INSERT INTO dq_mon_raw (
    run_id,event_id,partition_id,event_at,
    received_at,region_code,merchant_id,
    amount_minor,currency_code,payload_fingerprint
)
SELECT
    'monitor-W0-r1',
    'E' || LPAD(i::TEXT,4,'0'),
    partition_id,
    event_at,
    event_at + INTERVAL '20 seconds',
    CASE WHEN i <= 570 THEN 'NORTH'
         ELSE 'SOUTH' END,
    CASE
      WHEN i BETWEEN 961 AND 972 THEN NULL
      WHEN i BETWEEN 973 AND 980 THEN 'M999'
      ELSE 'M01'
    END,
    CASE WHEN i BETWEEN 951 AND 960 THEN -100
         ELSE 10000 END,
    'VND',
    'fixture-h-' || i::TEXT
FROM with_event_time;
```

**Time calculation:**

- P0: at `i=500`, `FLOOR(499×580/499)=580s` → `10:09:40`.
- P1: at `i=980`, `FLOOR(479×440/479)=440s` → `10:07:20`.
- All events lie in `[10:00,10:10)`.
- `amount_minor=-100` is **intentional invalid data** on E0951–E0960; the raw store retains defect proof instead of dropping rows while measuring raw volume.

### 13.3. Adding 980 Initial Deliveries and 25 Identical-Payload Retries

```sql
INSERT INTO dq_mon_delivery (
    run_id,attempt_id,event_id,partition_id,
    payload_fingerprint,received_at
)
SELECT
    run_id,'D-' || event_id,
    event_id,partition_id,payload_fingerprint,received_at
FROM dq_mon_raw
WHERE run_id='monitor-W0-r1';

INSERT INTO dq_mon_delivery (
    run_id,attempt_id,event_id,partition_id,
    payload_fingerprint,received_at
)
SELECT
    run_id,'R-' || event_id,
    event_id,partition_id,payload_fingerprint,
    received_at + INTERVAL '4 minutes'
FROM dq_mon_raw
WHERE run_id='monitor-W0-r1'
  AND SUBSTRING(event_id FROM 2)::INT BETWEEN 1 AND 25;
```

Expect `980+25=1005 attempts`. Later retry timestamps **do not** make event time newer and do not inflate `raw_unique`. In production, attempts may harbor payload conflicts; never apply `DISTINCT ON` carelessly to mask them.

### 13.4. Seeding Fixture Decisions and Baseline

```sql
INSERT INTO dq_mon_decision (
    run_id,event_id,disposition,reason_code,
    rule_version,reference_version,assessed_at
)
SELECT
    run_id,event_id,
    CASE
      WHEN SUBSTRING(event_id FROM 2)::INT <= 950
        THEN 'ACCEPTED'
      ELSE 'QUARANTINED'
    END,
    CASE
      WHEN SUBSTRING(event_id FROM 2)::INT BETWEEN 951 AND 960
        THEN 'INVALID_AMOUNT'
      WHEN SUBSTRING(event_id FROM 2)::INT BETWEEN 961 AND 972
        THEN 'MISSING_MERCHANT'
      WHEN SUBSTRING(event_id FROM 2)::INT BETWEEN 973 AND 980
        THEN 'REF_MERCHANT_UNKNOWN'
      ELSE NULL
    END,
    'dq-order-v4','merchant-ref-v1',
    '2026-12-10T10:14:30Z'::TIMESTAMPTZ
FROM dq_mon_raw
WHERE run_id='monitor-W0-r1';

INSERT INTO dq_mon_baseline_dist
VALUES
('base-orders-weekday-v1','accepted_region','NORTH',7000),
('base-orders-weekday-v1','accepted_region','SOUTH',3000);
```

Here we seed decisions **to illustrate monitoring queries**; these are **simulated fixture rows**, not how you run an integration test of a real quality evaluator. When testing a real pipeline, let **the pipeline generate actual decisions** while keeping expected oracles in an independent fixture.

## 14. SQL: Checking Volume Against Manifest Instead of Deliveries

### 14.1. Counting per Partition Without Dropping Empty Partitions

```sql
WITH observed AS (
    SELECT
        run_id,partition_id,
        COUNT(*) AS raw_unique,
        MAX(event_at) AS latest_event_at,
        MAX(received_at) AS latest_received_at
    FROM dq_mon_raw
    WHERE run_id='monitor-W0-r1'
    GROUP BY run_id,partition_id
)
SELECT
    m.partition_id,
    m.expected_unique,
    COALESCE(o.raw_unique,0) AS raw_unique,
    m.manifest_closed,m.manifest_verified,
    CASE
      WHEN NOT m.manifest_closed
        OR NOT m.manifest_verified
          THEN 'UNKNOWN_MANIFEST'
      WHEN m.expected_unique=0 AND
           COALESCE(o.raw_unique,0)=0
          THEN 'EMPTY_VALID'
      WHEN m.expected_unique=0
          THEN 'BLOCK_UNEXPECTED_EVENTS'
      WHEN COALESCE(o.raw_unique,0)::NUMERIC
           / NULLIF(m.expected_unique,0) < 0.99
          THEN 'BLOCK_VOLUME'
      ELSE 'PASS_VOLUME'
    END AS volume_gate,
    CASE WHEN m.expected_unique>0
      THEN ROUND(
        COALESCE(o.raw_unique,0)::NUMERIC
        / m.expected_unique,4
      )
      ELSE NULL END AS receipt_coverage
FROM dq_mon_manifest AS m
LEFT JOIN observed AS o
  ON o.run_id=m.run_id
 AND o.partition_id=m.partition_id
WHERE m.run_id='monitor-W0-r1'
ORDER BY m.partition_id;
```

Expected:

```text
P0  expected 500 observed 500 coverage 1.0000 PASS_VOLUME
P1  expected 500 observed 480 coverage 0.9600 BLOCK_VOLUME
```

**Trap:** if partition P2 ought to exist yet **does not appear in the manifest**, `LEFT JOIN` still misses it. You need an **owner-approved expected source partition inventory**, then reconcile `inventory↔manifest↔raw`. Marking manifests verified in this fixture is a lesson assumption.

### 14.2. Overall Source Coverage

```sql
WITH raw_counts AS (
    SELECT run_id,partition_id,COUNT(*) AS n
    FROM dq_mon_raw
    WHERE run_id='monitor-W0-r1'
    GROUP BY run_id,partition_id
)
SELECT
    SUM(m.expected_unique) AS expected_unique,
    SUM(COALESCE(r.n,0)) AS observed_unique,
    ROUND(
      SUM(COALESCE(r.n,0))::NUMERIC
        / NULLIF(SUM(m.expected_unique),0),4
    ) AS source_receipt_coverage
FROM dq_mon_manifest AS m
LEFT JOIN raw_counts AS r
  ON r.run_id=m.run_id
 AND r.partition_id=m.partition_id
WHERE m.run_id='monitor-W0-r1'
  AND m.manifest_closed
  AND m.manifest_verified;
```

Returns `expected=1000`, `observed=980`, `coverage=0.9800`. **This query is valid only after verifying every mandatory partition has a verified manifest.** Filtering out unverified manifests in the WHERE clause **shrinks the denominator**, so never run this alone as an independent gate if any manifests are missing/unsealed. A production gate must compare **verified manifest count = expected partition count** and block `UNKNOWN_MANIFEST` first.

## 15. SQL: Freshness and Clock Sanity Checks per Partition

### 15.1. Event Freshness at a Fixed As-Of Cutoff

```sql
WITH params AS (
    SELECT TIMESTAMPTZ
      '2026-12-10T10:15:00Z' AS as_of,
      360::NUMERIC AS max_age_seconds
),
latest AS (
    SELECT
        run_id,partition_id,
        MAX(event_at) AS latest_event_at,
        MAX(received_at) AS latest_received_at
    FROM dq_mon_raw
    WHERE run_id='monitor-W0-r1'
    GROUP BY run_id,partition_id
)
SELECT
    m.partition_id,
    l.latest_event_at,
    l.latest_received_at,
    ROUND(EXTRACT(
      EPOCH FROM (p.as_of-l.latest_event_at)
    )) AS event_age_seconds,
    ROUND(EXTRACT(
      EPOCH FROM (p.as_of-l.latest_received_at)
    )) AS arrival_age_seconds,
    CASE
      WHEN NOT m.manifest_verified
        OR NOT m.manifest_closed
          THEN 'UNKNOWN_MANIFEST'
      WHEN l.latest_event_at IS NULL
          THEN 'NOT_MEASURABLE_NO_EVENTS'
      WHEN l.latest_event_at > p.as_of
          + INTERVAL '30 seconds'
          THEN 'BLOCK_CLOCK_SKEW'
      WHEN l.latest_event_at > p.as_of
          THEN 'INVALID_NEGATIVE_AGE'
      WHEN EXTRACT(
        EPOCH FROM (p.as_of-l.latest_event_at)
      ) > p.max_age_seconds
          THEN 'BLOCK_STALE_PARTITION'
      ELSE 'PASS_FRESHNESS'
    END AS freshness_gate
FROM dq_mon_manifest AS m
CROSS JOIN params AS p
LEFT JOIN latest AS l
  ON l.run_id=m.run_id
 AND l.partition_id=m.partition_id
WHERE m.run_id='monitor-W0-r1'
ORDER BY m.partition_id;
```

Expected: P0 `event_age=320s PASS`, P1 `event_age=460s BLOCK`. Arrival ages are **300s** and **440s** respectively, since the fixture assumes arrival 20s after event time. These are two distinct clocks; never equate `arrival_age=event_age`.

**Note:** a future-dated event inside an “allowed skew” window still yields a negative age; this example returns `INVALID_NEGATIVE_AGE` to demand explicit handling. Production may emit WARN per policy, never clamping silently to 0.

### 15.2. Why Global MAX Masks Issues

```sql
SELECT
    MAX(event_at) AS global_latest_event,
    EXTRACT(EPOCH FROM (
        TIMESTAMPTZ '2026-12-10T10:15:00Z'
        - MAX(event_at)
    )) AS global_freshness_seconds
FROM dq_mon_raw
WHERE run_id='monitor-W0-r1';
```

Returns `global_freshness_seconds=320`, **PASS** against 360s. **Yet P1 is 460s stale.** Report `max_partition_age`, `stale_partition_count`, and `critical_partition_list`; never decide consumer READY from global max alone.

### 15.3. Checking Out-of-Window or Future Events

```sql
SELECT
    r.event_id,r.partition_id,r.event_at,r.received_at,
    m.window_start,m.window_end
FROM dq_mon_raw AS r
JOIN dq_mon_manifest AS m
  ON m.run_id=r.run_id
 AND m.partition_id=r.partition_id
WHERE r.run_id='monitor-W0-r1'
  AND (
    r.event_at < m.window_start
    OR r.event_at >= m.window_end
    OR r.event_at >
       TIMESTAMPTZ '2026-12-10T10:15:00Z'
       + INTERVAL '30 seconds'
  );
```

Fixture expects **0 rows**. Any out-of-window or far-future event requires an **invalid time/source scope reason**, never boosting freshness. This check does not replace watermark/source-lateness policies, which require dedicated progress metrics.

## 16. SQL: Retries, Raw→Decisions, and Error Rates

### 16.1. Counting Identical Retries and Conflicting Fingerprints

```sql
WITH per_event AS (
    SELECT
      run_id,event_id,
      COUNT(*) AS attempts,
      COUNT(DISTINCT payload_fingerprint) AS hash_variants
    FROM dq_mon_delivery
    WHERE run_id='monitor-W0-r1'
    GROUP BY run_id,event_id
)
SELECT
    SUM(attempts) AS delivery_attempts,
    COUNT(*) AS unique_event_ids,
    SUM(attempts-1) AS extra_attempts,
    COUNT(*) FILTER (
      WHERE hash_variants>1
    ) AS conflicting_event_ids,
    ROUND(
      SUM(attempts-1)::NUMERIC
       / NULLIF(SUM(attempts),0),4
    ) AS duplicate_attempt_share
FROM per_event;
```

Expect `1005 attempts, 980 unique, 25 retries, 0 conflicts`, `25/1005≈0.02488=2.488%`. This is **not a business duplicate rate**. Delivery logs sharing ID/hash yet differing in typed metadata must be checked under the raw identity contract rather than relying on one hash tag.

### 16.2. Reconciling Full Decision Coverage Over Raw Keys

```sql
WITH raw AS (
    SELECT run_id,event_id
    FROM dq_mon_raw
    WHERE run_id='monitor-W0-r1'
),
decisions AS (
    SELECT run_id,event_id,disposition,reason_code
    FROM dq_mon_decision
    WHERE run_id='monitor-W0-r1'
),
paired AS (
    SELECT
        COALESCE(r.event_id,d.event_id) AS event_id,
        CASE
          WHEN r.event_id IS NULL
            THEN 'DECISION_WITHOUT_RAW'
          WHEN d.event_id IS NULL
            THEN 'RAW_WITHOUT_DECISION'
          WHEN d.disposition='QUARANTINED'
            THEN 'QUARANTINED'
          WHEN d.disposition='ACCEPTED'
            THEN 'ACCEPTED'
          ELSE 'UNKNOWN_DECISION'
        END AS quality_state
    FROM raw r FULL OUTER JOIN decisions d
      ON d.run_id=r.run_id AND d.event_id=r.event_id
)
SELECT quality_state,COUNT(*) AS unique_events
FROM paired
GROUP BY quality_state
ORDER BY quality_state;
```

Expect `ACCEPTED=950`, `QUARANTINED=30`, with zero missing/extra/unknown rows. **Never compare only row totals**: raw E0960 missing a decision and extra decision E9999 cancel out in raw counts.

### 16.3. Error Rate and Reasons

```sql
WITH observed AS (
    SELECT
        COUNT(*) AS raw_unique
    FROM dq_mon_raw
    WHERE run_id='monitor-W0-r1'
),
decisions AS (
    SELECT
        COUNT(*) AS assessed_unique,
        COUNT(*) FILTER (
          WHERE disposition='ACCEPTED'
        ) AS accepted_unique,
        COUNT(*) FILTER (
          WHERE disposition='QUARANTINED'
        ) AS quarantined_unique
    FROM dq_mon_decision
    WHERE run_id='monitor-W0-r1'
)
SELECT
    o.raw_unique,d.assessed_unique,
    d.accepted_unique,d.quarantined_unique,
    ROUND(
      d.quarantined_unique::NUMERIC
      / NULLIF(d.assessed_unique,0),6
    ) AS observed_error_rate,
    ROUND(
      d.assessed_unique::NUMERIC
      / NULLIF(o.raw_unique,0),6
    ) AS decision_coverage,
    CASE
      WHEN d.assessed_unique<>o.raw_unique
        THEN 'UNKNOWN_INCOMPLETE_EVALUATION'
      WHEN d.assessed_unique=0
        THEN 'NOT_MEASURABLE_EMPTY'
      WHEN d.quarantined_unique::NUMERIC
           / d.assessed_unique > 0.01
        THEN 'BLOCK_ERROR_RATE'
      ELSE 'PASS_ERROR_RATE'
    END AS error_gate
FROM observed o CROSS JOIN decisions d;
```

Result: `30/980≈0.030612` (3.0612%), `decision coverage=1`, `BLOCK_ERROR_RATE`.

**Warning:** `COUNT(*)` in decisions suffices only with uniqueness constraints and zero orphan keys; **pair this with the FULL OUTER JOIN check in Section 16.2** so matching counts cannot hide mismatched populations. Remember the observed-event rate still says nothing about the 20 unarrived expected events.

### 16.4. Partition/Reason Drill-Down Without Data Exposure

```sql
SELECT
    r.partition_id,
    d.reason_code,
    COUNT(*) AS error_unique_events
FROM dq_mon_decision d
JOIN dq_mon_raw r
  ON r.run_id=d.run_id AND r.event_id=d.event_id
WHERE d.run_id='monitor-W0-r1'
  AND d.disposition='QUARANTINED'
GROUP BY r.partition_id,d.reason_code
ORDER BY r.partition_id,d.reason_code;
```

Expect all 30 errors in **P1**:

```text
P1 INVALID_AMOUNT       10
P1 MISSING_MERCHANT     12
P1 REF_MERCHANT_UNKNOWN  8
```

Dashboards can show counts/reasons and **restricted event-key drill-downs**, never printing PII, raw payloads, or tokens into logs/alert bodies.

## 17. SQL: Accepted Distribution and Baseline PSI

### 17.1. Counting Accepted Events by Region

```sql
SELECT
    r.region_code,
    COUNT(*) AS accepted_unique
FROM dq_mon_raw r
JOIN dq_mon_decision d
  ON d.run_id=r.run_id AND d.event_id=r.event_id
WHERE r.run_id='monitor-W0-r1'
  AND d.disposition='ACCEPTED'
GROUP BY r.region_code
ORDER BY r.region_code;
```

Expected `NORTH=570, SOUTH=380`. `region_code` here is assumed **normalized**; if real sources send `north/NORTH/N`, verify data mapping by semantic version before declaring drift.

### 17.2. PSI Over Positive-Probability Category Pairs

```sql
WITH baseline AS (
    SELECT
      category,
      sample_count::NUMERIC AS n
    FROM dq_mon_baseline_dist
    WHERE baseline_id='base-orders-weekday-v1'
      AND metric_name='accepted_region'
),
current_dist AS (
    SELECT
      r.region_code AS category,
      COUNT(*)::NUMERIC AS n
    FROM dq_mon_raw r
    JOIN dq_mon_decision d
      ON d.run_id=r.run_id AND d.event_id=r.event_id
    WHERE r.run_id='monitor-W0-r1'
      AND d.disposition='ACCEPTED'
    GROUP BY r.region_code
),
bins AS (
    SELECT
      COALESCE(b.category,c.category) AS category,
      COALESCE(b.n,0) AS baseline_count,
      COALESCE(c.n,0) AS current_count
    FROM baseline b FULL OUTER JOIN current_dist c
      ON c.category=b.category
),
proportions AS (
    SELECT
      category,
      baseline_count / NULLIF(
        SUM(baseline_count) OVER (),0
      ) AS p,
      current_count / NULLIF(
        SUM(current_count) OVER (),0
      ) AS q
    FROM bins
)
SELECT
    category,p AS baseline_share,
    q AS current_share,
    CASE
      WHEN p>0 AND q>0
        THEN (q-p)*LN(q/p)
      ELSE NULL
    END AS psi_component
FROM proportions
ORDER BY category;
```

Result:

| Category | `p` | `q` | `PSI component` |
|---|---:|---:|---:|
| NORTH | 0.70 | 0.60 | ≈ 0.015415 |
| SOUTH | 0.30 | 0.40 | ≈ 0.028768 |
| **Total PSI** | | | **≈ 0.044183** |

To sum components, **SUM only when every component is measurable**, samples are sufficient, and categories are valid. If any row returns `NULL` from a zero bin, missing baseline, or empty total sample, return `NOT_MEASURABLE_ZERO_BIN`; never let `SUM` skip NULL and publish a partial-category PSI.

### 17.3. Handling New Categories

If `CENTRAL` appears in current while absent from baseline, the full outer join yields `p=0, q>0`. This is `NEW_CATEGORY`, requiring taxonomy/reference and policy review. If approved as a new valid category, update the baseline/version or apply consistent smoothing—never delete `CENTRAL` to force a PASS.

### 17.4. Even Low PSI Warrants Inspecting Subgroup Shifts

In the fixture, NORTH fell **10 percentage points** and SOUTH rose **10 percentage points**, while PSI 0.044 stays below the illustrative 0.1 threshold. A large merchant migrating regions or a broken mapping can carry major business impact. Report:

- Absolute share changes (percentage points).
- Current counts and baseline sample sizes.
- PSI when measurable.
- New/vanished categories.
- Groups/partitions/sources exhibiting sharp swings.
- Key-level/source-reference check results.

**PSI is just one signal**, never an automated go/no-go decision for every consumer.

## 18. SQL: Summarizing Gates Without Averaging

Core evidence checks can be computed individually and combined in a policy engine. The query below demonstrates the **three hard gates** in the fixture: source coverage, partition freshness, and error rate. It **assumes manifests are verified** and FULL OUTER key consistency passed; production checks both preconditions first.

```sql
WITH coverage AS (
    SELECT
      SUM(m.expected_unique)::NUMERIC AS expected_n,
      SUM(COALESCE(r.n,0))::NUMERIC AS observed_n
    FROM dq_mon_manifest m
    LEFT JOIN (
      SELECT run_id,partition_id,COUNT(*) AS n
      FROM dq_mon_raw
      WHERE run_id='monitor-W0-r1'
      GROUP BY run_id,partition_id
    ) r
      ON r.run_id=m.run_id
     AND r.partition_id=m.partition_id
    WHERE m.run_id='monitor-W0-r1'
),
ages AS (
    SELECT
      m.partition_id,
      EXTRACT(EPOCH FROM (
        TIMESTAMPTZ '2026-12-10T10:15:00Z'
        - MAX(r.event_at)
      )) AS age_seconds
    FROM dq_mon_manifest m
    LEFT JOIN dq_mon_raw r
      ON r.run_id=m.run_id
     AND r.partition_id=m.partition_id
    WHERE m.run_id='monitor-W0-r1'
    GROUP BY m.partition_id
),
errors AS (
    SELECT
      COUNT(*)::NUMERIC AS n,
      COUNT(*) FILTER (
        WHERE disposition='QUARANTINED'
      )::NUMERIC AS bad_n
    FROM dq_mon_decision
    WHERE run_id='monitor-W0-r1'
)
SELECT
    ROUND(
      c.observed_n/NULLIF(c.expected_n,0),4
    ) AS receipt_coverage,
    (SELECT MAX(age_seconds) FROM ages)
      AS worst_partition_freshness_seconds,
    ROUND(
      e.bad_n/NULLIF(e.n,0),6
    ) AS observed_error_rate,
    CASE
      WHEN c.expected_n IS NULL
        OR c.expected_n=0
        OR e.n=0
        OR (SELECT COUNT(*) FROM ages
            WHERE age_seconds IS NULL)>0
        THEN 'UNKNOWN'
      WHEN c.observed_n/c.expected_n < 0.99
        OR (SELECT MAX(age_seconds) FROM ages)>360
        OR e.bad_n/e.n>0.01
        THEN 'BLOCK'
      ELSE 'PASS_CRITICAL_METRICS'
    END AS metric_gate
FROM coverage c CROSS JOIN errors e;
```

Expect: `receipt_coverage=0.98`, `worst_partition_age=460`, `observed_error_rate≈0.030612`, `metric_gate=BLOCK`.

**Never use this query alone as an entire production release gate.** It does not verify manifest/partition inventory finality, source schema, identity hashes, reference health, consumer publication/authorization, or absence of extra decision keys. Those preflight conditions run as **parallel hard gates**. Missing measurements rather than zero counts must return UNKNOWN/BLOCK per policy.

## 19. Java 17+: Stateful Monitoring Gate Aggregator

The Java code below operates over **already verified metric inputs** supplied by a collector. It does not query PostgreSQL, self-verify source manifests, or perform publication. Its aim is illustrating **accurate denominator arithmetic**, **bin-based PSI**, and **refusal to offset hard failures with a benign drift score**.

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class DataQualityMonitoringGate {
    private static final MathContext MC = MathContext.DECIMAL64;

    record PartitionEvidence(
        String partitionId,
        long expectedUnique,
        long observedUnique,
        Instant latestEventAt,
        boolean manifestClosed,
        boolean manifestVerified
    ) {}

    record Decisions(
        long accepted,
        long quarantined,
        long pending,
        long observedRawUnique
    ) {}

    record CategoryBin(
        String category,
        long baselineCount,
        long currentCount
    ) {}

    record Finding(
        String code,
        String scope,
        String detail
    ) {}

    record Result(
        String status,
        BigDecimal receiptCoverage,
        BigDecimal observedErrorRate,
        Double distributionPsi,
        long worstPartitionAgeSeconds,
        List<Finding> findings
    ) {}

    private static BigDecimal ratio(long n,long d) {
        if (n < 0 || d <= 0)
            throw new IllegalArgumentException(
                "Invalid numerator/denominator"
            );
        return BigDecimal.valueOf(n)
                .divide(BigDecimal.valueOf(d), MC);
    }

    private static double psi(List<CategoryBin> bins) {
        long baseTotal=0, currentTotal=0;
        for (CategoryBin b : bins) {
            if (b.baselineCount()<0 || b.currentCount()<0)
                throw new IllegalArgumentException(
                    "Negative distribution counts"
                );
            baseTotal=Math.addExact(baseTotal,b.baselineCount());
            currentTotal=Math.addExact(
                currentTotal,b.currentCount()
            );
        }
        if (baseTotal==0 || currentTotal==0)
            throw new IllegalArgumentException(
                "Empty distribution sample"
            );

        double sum=0.0;
        for (CategoryBin b : bins) {
            if (b.baselineCount()==0
                    || b.currentCount()==0)
                throw new IllegalArgumentException(
                    "Zero bin requires explicit policy"
                );
            double p=(double)b.baselineCount()/baseTotal;
            double q=(double)b.currentCount()/currentTotal;
            sum += (q-p)*Math.log(q/p);
        }
        return sum;
    }

    public static Result assess(
            Instant asOf,
            List<PartitionEvidence> partitions,
            Decisions decisions,
            List<CategoryBin> distribution
    ) {
        List<Finding> findings=new ArrayList<>();
        boolean critical=false;
        boolean unknown=false;
        long expected=0, observed=0;
        long worstAge=Long.MIN_VALUE;

        if (partitions.isEmpty()) {
            return new Result(
                "UNKNOWN",null,null,null,-1L,
                List.of(new Finding(
                    "MISSING_PARTITION_INVENTORY","SOURCE",
                    "Expected partition set not provided"
                ))
            );
        }

        for (PartitionEvidence p : partitions) {
            if (p.expectedUnique()<0 || p.observedUnique()<0) {
                unknown=true;
                findings.add(new Finding(
                    "INVALID_VOLUME_OBSERVATION",
                    p.partitionId(),"Negative count"
                ));
                continue;
            }
            expected=Math.addExact(expected,p.expectedUnique());
            observed=Math.addExact(observed,p.observedUnique());

            if (!p.manifestClosed() || !p.manifestVerified()) {
                unknown=true;
                findings.add(new Finding(
                    "UNKNOWN_MANIFEST",p.partitionId(),
                    "Source manifest not verified"
                ));
            }

            if (p.latestEventAt()==null) {
                unknown=true;
                findings.add(new Finding(
                    "NO_FRESHNESS_MEASUREMENT",
                    p.partitionId(),"No latest event time"
                ));
                continue;
            }
            long age=Duration.between(
                p.latestEventAt(),asOf
            ).getSeconds();

            if (age < 0) {
                critical=true;
                findings.add(new Finding(
                    "INVALID_FUTURE_EVENT_TIME",
                    p.partitionId(),"Negative event age"
                ));
            } else {
                worstAge=Math.max(worstAge,age);
                if (age > 360) {
                    critical=true;
                    findings.add(new Finding(
                        "STALE_PARTITION",p.partitionId(),
                        "Event age seconds="+age
                    ));
                }
            }

            if (p.expectedUnique()>0
                    && ratio(p.observedUnique(),
                             p.expectedUnique())
                    .compareTo(new BigDecimal("0.99"))<0) {
                critical=true;
                findings.add(new Finding(
                    "PARTITION_VOLUME_DEFICIT",
                    p.partitionId(),"Observed below 99%"
                ));
            }
        }

        BigDecimal coverage=null;
        if (expected>0) {
            coverage=ratio(observed,expected);
            if (coverage.compareTo(
                    new BigDecimal("0.99"))<0) {
                critical=true;
                findings.add(new Finding(
                    "SOURCE_VOLUME_DEFICIT","SOURCE",
                    "Observed below 99% overall"
                ));
            }
        } else {
            unknown=true;
            findings.add(new Finding(
                "NO_EXPECTED_SOURCE_POPULATION","SOURCE",
                "Zero/unknown denominator needs policy"
            ));
        }

        BigDecimal errors=null;
        long classified;
        try {
            classified=Math.addExact(
                Math.addExact(
                    decisions.accepted(),decisions.quarantined()
                ),decisions.pending()
            );
        } catch (ArithmeticException ex) {
            throw new IllegalArgumentException(
                "Overflow in decision counts",ex
            );
        }
        if (classified!=decisions.observedRawUnique()
                || decisions.observedRawUnique()!=observed
                || decisions.pending()>0
                || decisions.accepted()<0
                || decisions.quarantined()<0
                || decisions.pending()<0) {
            unknown=true;
            findings.add(new Finding(
                "DECISION_COVERAGE_UNKNOWN","SOURCE",
                "Raw and terminal decision counts differ"
            ));
        } else if (classified>0) {
            errors=ratio(decisions.quarantined(),classified);
            if (errors.compareTo(
                    new BigDecimal("0.01"))>0) {
                critical=true;
                findings.add(new Finding(
                    "ERROR_RATE_EXCEEDED","SOURCE",
                    "More than 1% quarantined"
                ));
            }
        } else {
            unknown=true;
        }

        Double drift=null;
        try {
            drift=psi(distribution);
            if (drift>0.10) {
                findings.add(new Finding(
                    "DISTRIBUTION_DRIFT_WARN","REGION",
                    "PSI exceeds example warning policy"
                ));
            }
        } catch (IllegalArgumentException ex) {
            unknown=true;
            findings.add(new Finding(
                "PSI_NOT_MEASURABLE","REGION",
                "Baseline/bins require review"
            ));
        }

        // Critical failure dominates unknown; retain all reasons.
        String status=critical ? "BLOCK"
            : unknown ? "UNKNOWN" : "PASS";
        return new Result(
            status,coverage,errors,drift,
            worstAge==Long.MIN_VALUE ? -1L : worstAge,
            List.copyOf(findings)
        );
    }

    public static void main(String[] args) {
        Instant asOf=Instant.parse(
            "2026-12-10T10:15:00Z"
        );
        List<PartitionEvidence> partitions=List.of(
            new PartitionEvidence(
                "P0",500,500,
                Instant.parse("2026-12-10T10:09:40Z"),
                true,true
            ),
            new PartitionEvidence(
                "P1",500,480,
                Instant.parse("2026-12-10T10:07:20Z"),
                true,true
            )
        );
        Decisions decisions=new Decisions(950,30,0,980);
        List<CategoryBin> region=List.of(
            new CategoryBin("NORTH",7000,570),
            new CategoryBin("SOUTH",3000,380)
        );

        Result result=assess(
            asOf,partitions,decisions,region
        );

        System.out.println(result.status());
        // BLOCK
        System.out.println(result.receiptCoverage());
        // 0.98
        System.out.println(result.observedErrorRate());
        // approximately 0.0306122449
        System.out.println(result.worstPartitionAgeSeconds());
        // 460
        System.out.println(result.distributionPsi());
        // approximately 0.04418
        for (Finding finding : result.findings())
            System.out.println(finding);

        if (!"BLOCK".equals(result.status()))
            throw new AssertionError(
                "Fixture must block overall readiness"
            );
        if (result.worstPartitionAgeSeconds()!=460)
            throw new AssertionError(
                "Worst partition age mismatch"
            );
        if (result.receiptCoverage().compareTo(
                new BigDecimal("0.98"))!=0)
            throw new AssertionError(
                "Source coverage mismatch"
            );
        if (result.observedErrorRate().compareTo(
                new BigDecimal("0.01"))<=0)
            throw new AssertionError(
                "Error threshold must be exceeded"
            );
        if (Math.abs(
                result.distributionPsi()-0.04418)>0.001)
            throw new AssertionError(
                "Distribution drift calculation mismatch"
            );
    }
}
```

### 19.1. Strengths and Limitations of the Java Illustration

- `BigDecimal` handles **ratios**, while PSI uses `double` for logarithms; when reporting PSI, specify precision and smoothing method. **Never use `double` for money.**
- Inputs `observedUnique`, `expectedUnique`, and decision counts are **upstream-supplied evidence** whose validity is not proven by this snippet alone. Production needs key-level reconciliation, manifest verification, and conflict detection.
- The code assumes passed partitions form the full inventory; production must reconcile **expected partitions** from an authoritative registry.
- `expected=0` resolves to UNKNOWN here; it may become `EMPTY_VALID` when supported by verified expected=0 proof and valid schedule cadence.
- `worstAge` uses integer seconds and must not truncate a 360.5s violation down to 360s in sub-second gates. Production should compare `Duration` or timestamps directly.
- Persistence, caching, alert deduplication, auth, RBAC, and incident workflows sit outside pure calculation logic.
- When both hard failures and missing evidence occur, final status is BLOCK while keeping UNKNOWN findings; never let a single summary erase missing evidence.
- PSI throws on zero bins because no smoothing policy is configured, **never forcing PSI=0**.
- Versions and thresholds are hardcoded examples; production requires a **policy registry** with owners and effective dates rather than uncontrolled literals.

## 20. Dashboard: Drilling from Overview Down to Evidence

An effective dashboard has **three layers** rather than a single score.

### 20.1. Consumer Overview Layer

Displays:

```text
Dataset: order_events
Source: ORDER_API, Tenant: T1
Window: 10:00-10:10 UTC
As-of: 10:15 UTC
Policy: mon-policy-v1
Manifest: VERIFIED, CLOSED
Overall gate: BLOCK

Source receipt: 980 / 1000 = 98%         BLOCK
Critical freshness: P1 460s > 360s     BLOCK
Observed errors: 30 / 980 = 3.06%       BLOCK
Accepted region PSI: 0.04418           no PSI alert
Decision coverage: 980 / 980 = 100%     PASS
```

Expose **exact scope, denominators, status, as-of, and evidence sources** directly on cards/tooltips. Never replace explanations with green paint.

### 20.2. Partition and Cohort Layer

A drill-down table:

| Partition | Expected | Raw unique | Latest event | Freshness | Errors | Owner |
|---|---:|---:|---|---:|---:|---|
| P0 | 500 | 500 | 10:09:40 | 320s | 0 | Source P0 owner |
| P1 | 500 | 480 | 10:07:20 | 460s | 30 | Source P1 owner |

Distribution views should support **region/source/producer version** breakdowns showing baseline vs. current alongside sample sizes. Viewing only global 98% hides that **P1 is short 4% and contains every failing record**.

### 20.3. Investigative Evidence Layer

One click reaches:

- manifest/source partition inventory reference;
- list of **missing source keys** when the manifest lists keys, or expected count gap when key inventories are unavailable;
- raw-to-decision key diff and quarantine reasons;
- event-time/received-time/processed-time histograms;
- reference/semantic rule versions;
- baseline cohort ID, bucket counts, sample sizes;
- run IDs, rule/policy changes, owner/incident tickets.

**Never fabricate 20 missing event IDs merely from seeing 500 and 480.** State only that **20 events are missing by expected count**, unless the manifest carries an **expected key list or hash proof**.

## 21. Alerting: Turning Signals into the Right Action

An alert needs:

```text
alert_id = dq-order-W0-P1-volume-freshness
dataset,tenant,source,partition,window,as_of
metric_ids and versions
observed values, thresholds, numerator,denominator
source_manifest_status and evidence references
policy_version, severity, affected consumers
first_seen,last_seen,incident_id,owner
suggested checks, acknowledgment/deadline
```

### 21.1. Conditional Severity Tiering

| Level | Example | Action |
|---|---|---|
| **Critical / BLOCK** | Incorrect monetary facts, cross-tenant data, P1 source deficit at deadline, critical freshness, 30 errors above hard limit | Block sensitive publication; page owner/on-call |
| **Warning** | PSI above policy with adequate sample and no critical business errors | Investigate cohort/baseline; increase scrutiny |
| **Info** | Increased delivery retries without duplicating business effects | Watch broker/backpressure |
| **UNKNOWN / monitoring outage** | Missing manifest or silent metric collector | Alert observability outage; disallow auto-PASS |
| **Recovery** | Gate returns to PASS after snapshot/approval with solid evidence | Confirm sustained recovery; update incident |

**Do not treat every spike as a system bug.** `campaign=true` may shift region distributions legitimately; validate with business owners and update policies/versions under approval rather than silencing alerts ad hoc.

### 21.2. Avoiding Alert Storms Without Dropping Hard Failures

Key techniques:

- **Dedup keys** on `metric+scope+window+policy+reason` to collapse retries.
- **Cooldowns** for flapping warnings, never applied to first-time privacy/hard failures.
- **Hysteresis**: separate trigger and clear thresholds to prevent flapping.
- **Sustained violations**: require N consecutive intervals for noisy metrics; **never delay criticals**.
- **Owner routing** by partition/source/domain; escalate on missed ACK.
- **Maintenance windows** with explicit approvals, expirations, and consumer disclosure.
- **Recovery evidence**: require fresh verified manifests/metrics and key-level checks, not a single green blip.

If a source stops sending data, **fewer alerts** does not mean recovery. Use monitor heartbeats and expected windows to catch **missing observations**.

## 22. Monitoring Must Monitor Itself

If 12 metric windows/day are expected yet the collector only ran 8 times, PASS rate over 8 may be 100% while **4 windows went completely unmeasured**.

\[
measurement\_coverage
=\frac{observed\_scheduled\_measurements}
       {expected\_scheduled\_measurements}.
\]

Maintain:

- expected measurement schedule by source/calendar;
- collector heartbeats and last-successful-run timestamps;
- metric write latency, retry/failure counts;
- late corrections/backfills and revision semantics;
- query/schema/version failures;
- missing-result detection before computing pass rates;
- `UNKNOWN/MISSING_MEASUREMENT` records for unexecuted windows.

**Never treat `COUNT(failed_metrics)=0` as PASS when `COUNT(observed_metrics)=0`.** This classic monitoring flaw paints dashboards green precisely when visibility fails.

### 22.1. Metric Versioning and Replay

Changing error rate from `quarantined/raw_unique` to `violation_occurrences/raw_unique` changes **metric semantics**. Bump the metric version rather than plotting both on one unlabeled curve. When restating historical metrics:

1. Pin source snapshots and raw evidence.
2. Recompute metrics under fixed policy/version rules.
3. Diff old vs. new observations while preserving provenance.
4. Write `supersedes`/revision pointers without overwriting audit trails.
5. Re-evaluate alerts and notify consumers if historical dashboards changed.

Monitoring requires **idempotency** so collector replays never inflate event counts.

## 23. Runbook When a Source Shows Anomalies

For fixture W0, a sound runbook proceeds:

1. **Validate scope:** dataset, tenant, source, time window, partitions, as-of, source snapshot.
2. **Check measurement health:** did the collector finish completely, are metric rows present, are policies/versions current?
3. **Check manifests and inventory:** are P0/P1 in the expected set, and are manifests closed/verified?
4. **Measure receipts:** P0 500/500, P1 480/500; isolate the 20-event gap to P1.
5. **Compare per-partition freshness:** P1 at 460s breaches 360s while global 320s hides it.
6. **Inspect retries/conflicts:** 1,005 deliveries / 980 unique / 25 benign retries; avoid misreading volume growth.
7. **Reconcile decisions:** raw 980, accepted 950, quarantined 30, zero unclassified.
8. **Break down errors:** 10 amount, 12 missing merchant, 8 unknown reference; route to proper owners.
9. **Evaluate distribution:** NORTH 60%, SOUTH 40%, PSI 0.044; check mappings/seasonality/campaigns.
10. **Estimate blast radius:** missing source keys, accepted facts/publications, affected tenants/merchants/currencies, and sensitive consumers.
11. **Block impacted consumers:** Finance must not use incomplete/failing outputs; Ops may preview per policy.
12. **Gather root causes:** partition offsets/heartbeats, source manifests, reference health, schema/producer releases, event-time lag.
13. **Execute controlled remediation:** recover source / repair reference / backfill / replay quarantine; never fabricate missing event IDs.
14. **Recompute and reconcile:** new source snapshot / metric revision, accepted→fact keys/amounts, deadlines, approvals.
15. **Close incident:** sustained recovery, owner ACK, regression tests, and baseline/alert tuning.

### 23.1. Causes May Correlate Without Being Identical

P1 is missing 20 events and has 30 quarantines. Both might stem from one producer deploy or be totally independent. **Never assert “the 20 missing events are 20 amount errors”** from aggregate counts alone. Missing source keys have not been observed; their content, types, and validity remain unknown.

### 23.2. Never “Fix” a Dashboard by Hiding Errors

- Never let P0 offset P1 inside per-partition SLAs.
- Never substitute delivery attempts for source unique volume.
- Never stuff unknown raw events into denominators to deflate error rates artificially.
- Never strip quarantined events out of the source volume denominator.
- Never use `MAX(event_at)` from invalid future events.
- Never update baselines with defective periods to drive PSI down.
- Never coerce `NULL/MISSING_MEASUREMENT` to 0 or 100%.
- Never raise thresholds merely to silence alerts without approval and risk analysis.

## 24. Testing the Monitoring System

Good monitors need test suites of their own:

| ID | Fault Fixture / Condition | Expected Result |
|---|---|---|
| M01 | P0 fresh, P1 stale | Global freshness PASS, per-partition P1 BLOCK |
| M02 | Manifest expected 1,000, observed 980 | Receipt coverage 98%, BLOCK |
| M03 | 25 retries same ID/hash | Attempts 1,005, unique 980 |
| M04 | One event ID appears with two hashes | Conflict alerted; deduplication never hides error |
| M05 | Collector writes no observation | `MISSING_MEASUREMENT`, not PASS |
| M06 | Manifest unclosed | `UNKNOWN_MANIFEST` |
| M07 | Verified `expected=0/raw=0` | `EMPTY_VALID`, not `0/0` |
| M08 | Event timestamp year 2099 | `INVALID_CLOCK`, negative freshness never PASS |
| M09 | P1 30 errors, P0 0 errors | Global 3.06%, accurate partition drill-down |
| M10 | 30 violations across 10 events | Error-affected events=10, occurrences=30 |
| M11 | 10 decisions missing, 970 assessed | Unknown coverage, no final error rate |
| M12 | Accepted region 70/30 → 60/40 | PSI≈0.04418, report share shifts |
| M13 | New region CENTRAL | `NEW_CATEGORY`/`PSI_NOT_MEASURABLE` or versioned smoothing |
| M14 | Baseline/current mismatched currency/unit | `NOT_COMPARABLE` |
| M15 | Rule change alters quarantine rate | Metric/rule versions displayed |
| M16 | Accepted count matches yet fact keys differ | FULL OUTER fact check FAIL |
| M17 | Monitoring DB timeout | `UNKNOWN_DEPENDENCY`; no PASS |
| M18 | Oscillating warn threshold | Hysteresis works; hard gates never delayed |
| M19 | Valid empty source window | No data-loss alarm when manifest verifies `expected=0` |
| M20 | New partition missing from manifest | `UNKNOWN_PARTITION_INVENTORY` |
| M21 | Identical metric recomputed twice | Denominator/incidents never duplicated |
| M22 | Approved source holiday | Compatible baseline/cadence version |
| M23 | Small clock skew within policy | Status follows approved skew policy with evidence |
| M24 | Monetary amount wrong despite low error rate | Hard accuracy gate still BLOCKs |
| M25 | Consumer deadline missed even though data PASSed | Separate timeliness/release gate |

Each test should assert **input contracts, source snapshots, expected numerators/denominators, output status, reason codes, evidence, and owner**—not merely “query ran without SQL errors”.

### 24.1. Test Categories

- **Unit:** time math, ratios, PSI, missing/NULL/empty/boundary cases.
- **Integration:** reading manifests/partition inventories, raw→decisions, PostgreSQL transactional/versioned snapshots.
- **Contract:** producer schemas, cadences, metric versions, reference mappings.
- **End-to-end:** collector→alert→on-call→consumer gate with proper permissions.
- **Replay:** identical snapshot/policy yields identical observations; new versions never corrupt old audits.
- **Canary:** watch source cohorts/producer builds when rolling out monitors or rules.

Never test using sensitive production data without authorization. Synthetic fixtures must preserve **realistic diversity and fault modes** to validate every gate class.

## 25. Practice Exercises with Answers

### 25.1. Exercise A — Computing Freshness at the Right Scope

At 10:15, P0's latest event is 10:09:40 and P1's is 10:07:20. Threshold is 360 seconds.

**Prompt:** Compute global, P0, and P1 freshness plus status.

**Answer A:** Global/P0 `5m20s=320s PASS`; P1 `7m40s=460s BLOCK`. **Overall BLOCK**, because both partitions must pass; global max hides P1.

### 25.2. Exercise B — Counting the Right Population

Source expected unique 1,000, raw unique 980, delivery attempts 1,005 including 25 identical retries.

**Prompt:** Receipt coverage, duplicate delivery share, and missing raw count per expected manifest.

**Answer B:** `980/1000=98%`; `25/1005≈2.488%`; **20 unique events missing per manifest**. Do not guess specific missing event IDs unless the manifest provides an expected key list.

### 25.3. Exercise C — Error Rate with the Right Denominator

Raw 980 unique, 950 accepted, 30 quarantined, 0 pending.

**Prompt:** Error rate, acceptance share, and decision coverage.

**Answer C:** `error=30/980≈3.0612%`; `acceptance=950/980≈96.9388%`; `decision coverage=(950+30)/980=100%`. Source coverage stays **98%**—do not claim the entire expected source was evaluated.

### 25.4. Exercise D — One Record with Multiple Violations

Out of 100 raw events, 10 events fail, each emitting 3 violation reasons.

**Prompt:** Event error rate and violation occurrences?

**Answer D:** Event error rate **10/100=10%**; violation occurrences=**30**. Never report `30/100=30%` as the “failing record rate”; that represents violations per 100 records.

### 25.5. Exercise E — Step-by-Step PSI

Baseline `p=(0.70,0.30)`, current `q=(0.60,0.40)`.

**Prompt:** Compute PSI and interpret it.

**Answer E:**

\[
(0.6-0.7)\ln(0.6/0.7)\approx0.015415
\]

\[
(0.4-0.3)\ln(0.4/0.3)\approx0.028768
\]

\[
PSI\approx0.044183.
\]

This sits **below the illustrative 0.1 threshold**, yet NORTH shifted by 10 percentage points and may still justify investigation depending on use case. PSI proves neither accuracy nor volume completeness.

### 25.6. Exercise F — New Category

Baseline has only NORTH/SOUTH. Current shows CENTRAL with 20 accepted events absent from baseline taxonomy.

**Prompt:** May you drop CENTRAL from both counts and PSI to report “no drift”?

**Answer F:** **No.** Record **`NEW_CATEGORY`**, inspect canonical mappings and reference/semantic versions. If computing PSI, apply explicit versioned smoothing and sample-size policies; otherwise return `PSI_NOT_MEASURABLE`. Never quietly exclude 20 events from the denominator.

### 25.7. Exercise G — Source with Zero Data

One day expected=0, raw=0 with closed verified manifest. Another day raw=0 with missing manifest.

**Prompt:** Statuses?

**Answer G:** The first day may be **`EMPTY_VALID`** (if permitted by business calendar). The second is **`UNKNOWN_MANIFEST`**, not “100% complete”. `0/0` is not an arithmetic coverage ratio.

### 25.8. Exercise H — Negative Freshness

`as_of=10:15`, yet a source event carries `event_at=10:45` without system clock shifts.

**Prompt:** Freshness value by formula and decision?

**Answer H:** `10:15−10:45=−30 minutes`. Flag **`FUTURE_EVENT/CLOCK_SKEW`** per policy rather than clamping to 0s and PASSing. Check timezones, clock sync, timestamp schemas, and event truth.

### 25.9. Exercise I — Error Rate While PENDING Remains

There are 980 raw unique events, only 970 evaluated, with 30 quarantined and 10 still PENDING.

**Prompt:** Observed assessed-error rate and decision coverage? May it get final PASS?

**Answer I:** `30/970≈3.0928%`; coverage `970/980≈98.98%`. This is the **observed rate over 970 assessed**, with **10 unknown**. Never grant final PASS or dilute the rate via `30/980`.

### 25.10. Exercise J — Missing Source and Errors Simultaneously

P1 expected 500, observed 480, with 30 quarantined.

**Prompt:** Can you conclude the 20 missing records are also invalid amounts? Compute P1 observed error rate.

**Answer J:** **No.** We cannot see what unarrived records contain. P1 observed error rate is `30/480=6.25%`, receipt coverage `480/500=96%`. These are **two independent pieces of evidence** requiring separate investigation.

### 25.11. Exercise K — Thresholds vs. Alerting Rules

A source generates 10,000 events/day; 1 confirmed privacy breach occurs (overall error rate 0.01%), while general policy warns only above 1%.

**Prompt:** Should the release PASS?

**Answer K:** **Never auto-PASS.** Privacy/cross-tenant exposure is a **critical hard gate** regardless of low percentage. Block impacted use cases, isolate evidence, notify owners/security, and remediate per protocol; aggregate thresholds never override severity.

### 25.12. Exercise L — Monitor Did Not Run

Schedule expects 12 windows/day; collector logged only 8, all 8 PASS.

**Prompt:** Measurement coverage, and can you report 100% quality PASS?

**Answer L:** Measurement coverage `8/12≈66.67%`. Never claim “100% of windows passed” while 4 windows are **`MISSING_MEASUREMENT`**. Open a monitoring incident, backfill evidence, and never assume zero defects.

### 25.13. Exercise M — Denominator Shifts Due to Rule Changes

Rule v1 permitted NULL merchants under old policy; rule v2 requires non-null merchants. Quarantine rate rises post-rollout.

**Prompt:** Can you plot all measurements on one continuous error-rate line without versions?

**Answer M:** **No.** Rule changes alter accepted/quarantined populations and metric meaning. Display rule/metric versions, effective intervals, matched cohorts, or versioned historical recomputations before concluding source quality degraded.

### 25.14. Exercise N — Consumer-Specific Readiness

W0 has global freshness PASS yet P1 stale, source receipt 98%, observed error 3.06%, and distribution PSI 0.044. Finance requires full completeness and zero critical errors; an Ops dashboard may preview with disclosures.

**Answer N:** Finance **BLOCK/NOT_READY**. Ops **may be `READY_WITH_LIMITATIONS`** only if policy permits source gaps/errors on that projection, includes owner/expiry, discloses the 20 missing source events and 30 quarantines, and never feeds settlement or presents bad data. Clean PSI and global freshness PASS **do not neutralize hard gates**.

## 26. Common Implementation Mistakes

| Mistake | What Gets Hidden | Right Practice |
|---|---|---|
| Viewing only global `MAX(event_at)` | Stale partition P1 | Per-partition freshness and worst age |
| Using `MAX(received_at)` as event freshness | Retries/heartbeats make data look fresh | Separate arrival vs. event time |
| Allowing unchecked future event times | Negative age / fake “ultra-fresh” | Clock-skew validity gate |
| Treating delivery attempts as volume | Retries inflate source count | Authoritative identity deduplication |
| Setting expected = observed | Completeness auto-PASSes | Independent manifest/partition inventory |
| Setting `0/0=100%` | Missing sources/metrics | Evidenced `EMPTY_VALID` or `UNKNOWN` |
| Using `accepted/raw` as receipt coverage | Confuses quality with delivery | Track source→raw→decisions→facts |
| Dropping PENDING from all reports | Unmeasured observability gaps | Report decision coverage and UNKNOWN |
| Summing violations as events | Broken error-rate denominator | `COUNT(DISTINCT)` affected event IDs |
| Viewing only source-wide error rate | Cohort/partition hotspots | Drill down by partition, reason, source |
| Replacing missing metrics with 0 | Green dashboard when collector dies | `MISSING_MEASUREMENT` alerts |
| Using yesterday's baseline regardless of calendar | False drift alarms | Approved comparable cohorts |
| Auto-updating baselines during outages | Drift gets absorbed into baseline | Freeze/review baseline versions |
| Changing numeric buckets across periods | Artificially low PSI | Fixed edges and units |
| Deleting unseen/null categories | Loses drift/taxonomy proof | Track `NEW_CATEGORY`/NULL share |
| Applying `COALESCE(PSI,0)` on zero bins | Unmeasurable PSI looks like PASS | Explicit not-measurable / smoothing |
| Treating PSI as an accuracy metric | Stability never proves truth | Independent source truth and rules |
| Averaging hard gates into a high score | Drops critical defects | Consumer-specific hard gates |
| Omitting source/reference/metric versions | Decisions unreproducible | Pinned metric contracts |
| Alerting on every retry | Alert storms | Policy-governed dedup keys / cooldowns |
| Applying cooldowns to privacy defects | Delays critical response | Separate priority/escalation |
| Not tracking expected windows | Silent job goes unnoticed | Monitor the monitor |
| Editing dashboards when sources break | Data stays wrong | Root cause + replay/restatement/audit |
| Mutating historical observations in place | Destroys explainability | Versioned recomputation |
| Publishing while sources are incomplete | Consumers receive partial figures | Purpose-specific readiness |
| Writing raw payloads/PII in alerts | Monitoring data leak | Evidence refs and access controls |

## 27. Takeaways

**Monitoring freshness, volume, distribution, and error rate** is the evaluation of **multiple pieces of evidence with explicit scope and denominators**, not four isolated dashboard numbers. Distinguish **event freshness from arrival/publication freshness**, measure **per partition rather than global max**, compare **observed unique events against verified manifests** instead of delivery attempts, compute **error-affected unique events over evaluated records** instead of violation sums, and compare **distributions against semantically equivalent baselines** with explicit policies for new categories and zero bins. In fixture W0, **global freshness 320s PASSes**, yet **P1 460s BLOCKs**, **volume 980/1,000=98% BLOCKs**, and **errors 30/980≈3.06% BLOCK**, even though PSI≈0.044 stays below the illustrative threshold. Every metric requires `source snapshot, as-of, population, policy/baseline versions, measurement status, owner, evidence`, plus monitoring-collection health. **Deliver data to consumers only when purpose-specific hard gates pass, decisions are explainable, and remediation/replays are auditable.**
