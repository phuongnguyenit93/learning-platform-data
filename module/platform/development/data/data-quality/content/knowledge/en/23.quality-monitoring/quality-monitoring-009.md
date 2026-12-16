# Adjusting Alerts for Seasonality and Update Schedules

A data source sends snapshots at **09:00** and **17:00** on business days. At 16:30, the latest snapshot is the 09:00 delivery: measured by `NOW()−MAX(event_at)`, its age is over seven hours, yet **the source is still on schedule**. Conversely, at 17:25, the source has not sent the 17:00 delivery even though the receipt deadline is 17:20: the system must alert on **a missed update cycle**, even if a heartbeat is still running and the latest event timestamp is from the morning. An approved holiday should not trigger false alarms either; however, an unapproved holiday notice cannot automatically erase the obligation to deliver data.

The lesson **“Adjusting Alerts for Seasonality and Update Schedules”** belongs to the **Quality Monitoring** chapter of the **DATA_QUALITY** module. The module’s focus is evaluating **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, practicing profiling, defining rules/metrics, anomaly detection, quarantining error records, and pipeline monitoring with **SQL/Java**. This lesson addresses a very practical question: **when is an anomaly signal genuinely worth alerting on, and when does it merely reflect a normal business cycle?**

We will design **versioned expected schedules**, **seasonal baselines**, **missing-cycle detection policies**, **completion deadlines**, **approved overrides**, **stateful alerts**, and **regression testing against missed hard failures**. The holidays, thresholds, and figures in the examples are **hypothetical fixtures**, not official holiday announcements or SLAs of any real system.

> **Principle:** Adjusting alerts for seasonality **is not about relaxing thresholds to keep charts green**. Only reduce false positives when there is **evidence of the source schedule, an appropriate comparison cohort, applicability conditions, and approval authority**. A cycle that is past due without completion evidence remains **MISSING/UNKNOWN/BLOCK** per policy, even if the previous day or the same hour last week had low volume.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **event freshness**, **arrival freshness**, **last successful update**, **cycle deadline**, **pipeline lag**, and **consumer SLA**.
2. Configure update schedules by **IANA time zone, day of week, cutoff time, grace period, holidays, and approved exceptions**.
3. Generate the list of **expected cycles** independently of whether data arrives; detect **missing updates** instead of only counting jobs that are present.
4. Build baselines by **hour, day of week, month, peak season, business event, and source group**, avoiding comparisons across mismatched cohorts.
5. Compute examples of **median/MAD**, quantiles, and seasonal volume bands; recognize when a baseline lacks sufficient samples, is incident-contaminated, or is non-comparable.
6. Distinguish **valid scheduled pauses**, **awaiting deadline**, **late delivery**, **received but incomplete data**, **unmeasured monitor intervals**, and **source outages**.
7. Write PostgreSQL 15+ SQL to generate expected schedules, reconcile observations, and evaluate receipt deadlines and volume bands.
8. Write Java 17+ code to compute schedules with `ZoneId`, perform as-of checks, and evaluate missing sources, volume/errors, and alert states.
9. Design severity levels, alert-storm prevention, hysteresis, ownership, approvals, auditing, and consumer-specific hard gates.
10. Solve concrete numerical exercises and plan the rollout/rollback of an alert policy change.

## 2. Why Does a Static Threshold Fail Easily?

A simple rule:

```text
alert if now - max(event_at) > 30 minutes
```

may be reasonable for a continuous streaming source, but causes false alarms for a source that sends data **twice per day**. In the opposite direction, a streaming source with a fresh heartbeat every minute where business events have stopped appearing can pass a `last_ingest_at` check.

| Situation | Static threshold’s naive conclusion | Conclusion per source contract |
|---|---|---|
| 16:30, source scheduled at 17:00 | “Older than 7 hours, source broken” | **NOT_DUE**; afternoon delivery deadline has not arrived yet |
| 17:15, 17:00 delivery not yet arrived | “No events for 15 minutes” | **WAITING_IN_GRACE** if deadline is 17:20 |
| 17:25, 17:00 delivery still missing | May look like “job alive” due to heartbeat | **BLOCK_MISSED_CYCLE** |
| Holiday approved by owner | “No records, source failed” | **SKIPPED_APPROVED** within exact scope |
| Today delivered 100 rows, overall baseline 200 | “Dropped 50%” | Morning normally has ~100, potentially normal |
| Today delivered 300 rows, overall baseline 200 | “Increased 50%” | Afternoon normally has ~300, potentially normal |
| One new record but 99% of partitions missing | “Freshness passed” | Needs **volume/partition coverage gate** |
| Monitor did not run | “No errors recorded” | **MISSING_MEASUREMENT**, not PASS |

**Update schedule** and **data volume seasonality** are two distinct policy layers. They should be combined, but mandatory schedules must never be replaced by a high-uncertainty volume forecasting model.

## 3. Four Types of “Time” and Two Types of Expectations

For a scheduled snapshot source, separate the following:

- `scheduled_at`: the time the source is scheduled to produce/send a new cycle.
- `due_at`: the deadline by which the source must complete, e.g., `scheduled_at+20 minutes`.
- `completed_at`: the time the snapshot/manifest has been verified as completely written.
- `as_of`: the observation time seen by the monitor; do not use information produced **after** `as_of`.
- `event_at` or `business_cutoff_at`: the business timestamp of the records inside the snapshot.
- `published_at`: the time consumers can read the output after validation and release.

A snapshot may have `completed_at=17:08` yet `published_at=17:35` due to 27 minutes of validation; **on-time source delivery** does not prove **on-time consumer availability**. Conversely, a fresh connector heartbeat at 17:25 does not prove the 17:00 snapshot has been finalized.

### 3.1. Schedule Expectations Differ from Volume Expectations

| Expectation | Where does it come from? | If missing |
|---|---|---|
| **Expected scheduled cycle** | Source contract, calendar + approval | At deadline, alert **missing update** |
| **Authoritative expected unique count** | Verified manifest/key inventory for that cycle | Computes exact **receipt coverage** |
| **Expected volume band** | Seasonal baseline and risk policy | Detects **estimated** spikes/drops, does not prove exact loss of N records |
| **Expected partition set** | Approved inventory/contract | Detects a partition failing to send |
| **Expected metric measurement** | Collector/monitor schedule | Detects when the monitor failed to run |

If the 17:00 delivery **has not appeared yet**, a baseline predicting around 300 events **does not prove exactly 300 events were lost**. The grounded conclusion is **an expected cycle has no observation**, while the expected record count remains only an **estimate** until a verified manifest/key list exists.

## 4. Running Fixture: Two Updates Per Day

Suppose source `ORDER_SNAPSHOT` for tenant `T1` operates in **Asia/Ho_Chi_Minh (ICT, UTC+07)**. Policy `schedule-v1` specifies business days **Monday through Friday**, two slots:

| Slot | Local time | Completion deadline | Reference unique-event band |
|---|---|---|---|
| **AM** | 09:00 | 09:20 | 80–120 |
| **PM** | 17:00 | 17:20 | 240–360 |

The bands 80–120 and 240–360 are **hypothetical approved baseline policies**, not values inferred automatically from one week of data. They are used for **volume anomaly warnings**, whereas **missing cycle at deadline** is a separate hard gate.

The policy also records an experimental exception: **Friday 2026-12-11 pauses both slots** per maintenance request, pre-approved by the owner before the cycle. This **does not assert that 2026-12-11 is a Vietnamese public holiday**. **Saturday 2026-12-12** has no scheduled runs under the weekday rule; there is no need to generate a “no data alert” on that day.

### 4.1. Seven Completed Cycles

Data collected from Monday Dec 07 through Thursday morning Dec 10, 2026:

| ICT Date | Slot | Completed | Raw unique | Manifest expected | Quarantined |
|---|---|---|---:|---:|---:|
| 12/07 (Mon) | AM | 09:08 | 105 | 105 | 1 |
| 12/07 (Mon) | PM | 17:10 | 310 | 310 | 2 |
| 12/08 (Tue) | AM | 09:06 | 98 | 98 | 0 |
| 12/08 (Tue) | PM | 17:17 | 300 | 300 | 3 |
| 12/09 (Wed) | AM | 09:09 | 110 | 110 | 2 |
| 12/09 (Wed) | PM | 17:13 | 325 | 325 | 4 |
| 12/10 (Thu) | AM | 09:07 | 95 | 95 | 1 |

**Total completed:** `1,343 raw unique`, `13 quarantined`, `1,330 accepted`; all manifests of the **seven** present cycles are marked closed/verified, and observed unique equals each manifest’s expected count. Observed error rate across the assessed set:

\[
\frac{13}{1343}\approx0.00968=0.968\%.
\]

**Do not use `1,343` as proof that the source delivered all eight due cycles**, because the Dec 10 PM delivery may not be present in the data.

### 4.2. One Cycle Without an Observation

**Thursday Dec 10 at 17:00** has a scheduled PM slot, but in the fixture there is **no completion record**. Consider three timestamps:

| As-of ICT | PM Deadline | Situation | Expected |
|---|---|---|---|
| **16:30** | 17:20 | Before scheduled time | `NOT_DUE` |
| **17:15** | 17:20 | Within grace period, not yet received | `WAITING_IN_GRACE` |
| **17:25** | 17:20 | Past deadline, no completed delivery | **`BLOCK_MISSED_CYCLE`** |

At as-of 17:25 on Dec 10:

```text
Scheduled cycles in scope through 17:25 = 8
Completed and verified cycles          = 7
Missing due cycles                     = 1 (Thu PM)
Approved skipped future cycles         = 2 (Fri AM, Fri PM)
No scheduled cycles on Saturday        = 0

Completed unique events                = 1343
Completed accepted                     = 1330
Completed quarantined                  = 13
Expected unique events for Thu PM      = UNKNOWN authoritative
Seasonal volume expectation Thu PM     ≈ 300, estimated only
Overall critical calendar gate         = BLOCK_MISSED_CYCLE
```

A dashboard that only plots runs that occurred will show **seven green dots and no data point for Dec 10 PM**. Therefore, it cannot detect missed cycles. You must **generate expected cycles independently from the approved schedule** and then `LEFT JOIN` observations.

## 5. Expected Plan: A Data Source Independent of Observations

A quality schedule model needs:

```text
schedule_policy:
  source_system: ORDER_SNAPSHOT
  tenant: T1
  time_zone: Asia/Ho_Chi_Minh
  active_weekdays: [MON,TUE,WED,THU,FRI]
  slots:
    - {name: AM, local_time: '09:00', grace_minutes: 20}
    - {name: PM, local_time: '17:00', grace_minutes: 20}
  effective_from: 2026-12-01
  effective_to: null
  version: schedule-v1
  approved_by: source-data-owner

calendar_override:
  local_date: 2026-12-11
  slots: [AM, PM]
  action: SKIP
  reason: simulated-planned-maintenance
  approval_ref: approval-demo-001
  approved_at: 2026-12-01T00:00:00+07:00
  version: calendar-v1

volume_policy:
  AM: {lower: 80, upper: 120}
  PM: {lower: 240, upper: 360}
  seasonality_version: volume-slot-v1
  severity: WARN
```

You need **version/owner/effective range** for each policy because a source can change its schedule from 17:00 to 17:30, add a month-end slot, or change business days. Never **retroactively edit an old schedule** just to make past alerts disappear; if edits are necessary, record a revision and explain its impact on incidents.

### 5.1. Is the Contract “Cycle Present” or “Data Must Be Non-Empty”?

Some sources validly produce **empty snapshots**. For a scheduled slot:

- Snapshot arrives and verified manifest reports `expected_unique=0,observed=0`: can be **EMPTY_VALID** if policy allows.
- Snapshot does not arrive, only `COUNT(raw)=0` is seen: **MISSING_CYCLE** once past deadline.
- Snapshot arrives but manifest is not yet closed/verified: **UNKNOWN_MANIFEST**.
- Snapshot has 0 events while baseline expects 300: still requires **volume anomaly**/business review; do not conclude the source failed to send 300 based on factual evidence.

**Completion evidence can be a signed manifest, commit marker, final batch ID, or transaction/outbox ACK** per the source contract; do not rely solely on temporary files or heartbeats.

## 6. Time Zones, Holidays, and Time Boundaries

Business schedules are written in **local time**, but deadline comparisons should use **Instant/UTC**. Rule:

```text
local scheduled datetime
+ IANA time zone
→ unambiguous scheduled_at Instant
+ approved grace duration
→ due_at Instant
```

With `Asia/Ho_Chi_Minh`, on 2026-12-10:

```text
Thu PM scheduled 17:00 ICT = 10:00 UTC
Thu PM due       17:20 ICT = 10:20 UTC
Monitor as_of    17:25 ICT = 10:25 UTC
```

Use **IANA zone names** like `Asia/Ho_Chi_Minh`, not just a `+07` string if the system spans multiple countries. In time zones with **DST**, a local timestamp may **not exist** or **occur twice**: you need a versioned policy to choose offset/skip/shift along with regression tests. Do not let conversion functions silently adjust times and alter business deadlines.

### 6.1. Holidays Are Different from “Muting Alerts”

There are at least four cases:

1. **Schedule excludes holidays**: no expected cycle is generated in the first place.
2. **SKIP exception approved before deadline**: generates a cycle with status `SKIPPED_APPROVED` to preserve the audit trail.
3. **Maintenance delays the deadline**: use `SHIFT` with a new slot/due_at and owner; do not delete the cycle.
4. **Someone manually mutes an alert**: only causes **notification delivery muting**, and does not automatically turn the quality state into PASS.

**Silencing notifications is not a data-quality gate waiver.** Even when an on-call engineer mutes alerts during maintenance, official consumers must still check whether data is complete and permitted for use.

### 6.2. Evidence-Conditioned Holidays

The date `2026-12-11` in the fixture is a **hypothetical pre-approved exception**, not a national calendar event. If approval is revoked or cannot be proven:

- Do not automatically apply `SKIPPED_APPROVED`.
- The status should be `UNKNOWN_CALENDAR_APPROVAL`/`BLOCK_UNAUTHORIZED_OVERRIDE`.
- Retain the prior schedule for reconciliation and route to the owner.

The calendar table must support **source/tenant/slot scope, version, approved_by, approved_at, effective interval, and expiry**. An override without an expiration can mask missing updates for months.

## 7. Seasonality Is a Set of Comparable Cohorts

Instead of taking a single average across all snapshots, a baseline can be conditioned by:

| Factor | Why it is needed |
|---|---|
| **Slot 09:00 vs 17:00** | Afternoon order volume is roughly three times morning volume |
| **Day of week** | Mondays may carry weekend backlog, Fridays may cut off early |
| **Business calendar** | Holidays, payment-cycle boundaries, month-end, launch days |
| **Source/tenant/region** | Sources differ in scale and schedules |
| **Schema/reference version** | Normalization changes can alter counts/categories |
| **Producer release/campaign** | Real volume changes, not necessarily pipeline errors |
| **Finality status** | Finalized periods differ from periods still open to late arrivals |
| **DST/time zone** | Same local hour does not always mean the same elapsed UTC duration |
| **Allowed zero-volume** | Some slots validly have zero events |
| **Consumer SLA** | Finance has a different cutoff from preliminary operational dashboards |

A single rule “average baseline 200, alert outside ±20%” will **fail on both slots**:

- AM normally around 100 → falsely flagged as **50% drop**.
- PM normally around 300 → falsely flagged as **50% spike**.

Separating baselines by slot yields AM `[80,120]` and PM `[240,360]`: both become reasonable. However, **if Thu PM has no observation after 17:20**, you must not infer “volume=0 due to holiday” unless an approved calendar confirms a skip; **MISSING_CYCLE still BLOCKs**.

### 7.1. Comparison Periods Must Share the Same Meaning

Wrong: comparing Monday 09:00 of a large tenant with Sunday 17:00 of a small tenant. Wrong: comparing today’s raw unique count against **accepted events** of the baseline. Wrong: changing the unit of `amount` from VND minor to USD major and treating the resulting distribution drift as real business activity.

Right: attach `metric_definition_version,cohort_key,sample_size,time_range,calendar_version,source_snapshot,rule_version,approval` to the baseline; verify compatibility before flagging an anomaly.

## 8. Methods for Building Seasonal Alert Bands

### 8.1. Fixed Slot Bands Approved by the Domain Owner

The fixture uses:

```text
AM  normal unique count:  80..120
PM  normal unique count: 240..360
```

Pros: simple to explain, minimal model dependency, suitable when historical data is insufficient. Cons: requires owner review when a source grows or runs campaigns; does not automatically represent long-term distributions.

### 8.2. Median and Median Absolute Deviation

For **AM updates in the same cohort**, illustrative history:

```text
AM: 92, 94, 96, 98, 102, 104, 106, 108
```

Median `m=(98+102)/2=100`. Absolute deviations from 100, sorted:

```text
2, 2, 4, 4, 6, 6, 8, 8
```

so `MAD=(4+6)/2=5`. Using `scaled_MAD=1.4826×MAD` as a dispersion estimator under appropriate distributional assumptions:

\[
\widehat{\sigma}=1.4826\times5\approx7.413.
\]

Illustrative band `median±3×scaled_MAD`:

\[
100\pm22.239 \Rightarrow [77.761,\ 122.239].
\]

For **PM**:

```text
PM: 270, 280, 290, 295, 305, 310, 320, 330
```

Median `300`, MAD `15`, band `300±66.717≈[233.283,366.717]`.

The fixture’s approved bands `[80,120]` and `[240,360]` **are not the exact same numbers** as the MAD bands; they are **separately agreed business bounds**. Implementations must record the method choice and version so thresholds are not accidentally swapped mid-stream.

### 8.3. Cohort-Based Quantiles/Percentiles

You can use `P05..P95` or `P01..P99` over finalized historical volumes. Note:

- Sufficient **n** is required; one or two days do not prove distribution tails.
- Too few samples make quantile bounds unstable.
- Confirmed **historical incidents** must be excluded/flagged when approved by the owner, not silently scrubbed to make charts look pretty.
- Multi-dimensional seasonality splits samples into too few records → must have **cohort fallback** and confidence statuses.
- Do not pick overly wide thresholds that allow a missing source to stay “within normal range”.

### 8.4. Forecasting with Uncertainty

For long volume series, forecasts can incorporate calendar, trend, and special occasions. A forecast model is not a source guarantee; output should include:

```text
predicted_count, lower_bound, upper_bound,
cohort_features, forecast_model_version,
training_window, holdout_error,
minimum_sample_size, confidence_status,
calendar_version, data_quality_exclusions
```

Even if predicted count ≈300 and actual=0, if the **source manifest has not arrived**, the hard failure is **MISSING_CYCLE**, not merely a forecast anomaly. Never “train” on outage periods with missing data and teach the model to view missing sources as normal seasonality.

### 8.5. When MAD Equals Zero or Samples Are Insufficient

If the last 8 runs were all exactly 100, MAD=0 does not mean every deviation of 1 is an incident. You need policies for:

- minimum absolute tolerance;
- minimum relative tolerance;
- small-sample fallback;
- cadence/source-specific business bounds;
- explicit uncertainty/`BASELINE_NOT_READY`;
- approval for edits, preventing the model from widening bounds indefinitely.

`k=3`, `1.4826`, and minimum sample sizes are not universal “data-quality standards”; they must be calibrated to false-positive/false-negative costs and the use case.

## 9. Deadline Decisions: NOT_DUE Is Not PASS

A sound state machine:

```text
SCHEDULED
    │
    ├── approved SKIP ───────────────► SKIPPED_APPROVED
    ├── no observation, before due ──► NOT_DUE / WAITING_IN_GRACE
    ├── no observation, at/after due ► BLOCK_MISSED_CYCLE
    │
    └── observation received
          ├── manifest absent/unverified ─► UNKNOWN_MANIFEST
          ├── observed != verified manifest ► BLOCK_SOURCE_COVERAGE
          ├── decisions incomplete ───────► UNKNOWN_EVALUATION
          ├── completed_at > due ─────────► LATE_DELIVERY
          ├── critical DQ rule violation ─► BLOCK_DATA_QUALITY
          ├── volume outside seasonal band ► WARN_VOLUME_ANOMALY
          └── enough evidence/constraints ► PASS
```

**NOT_DUE** means it is not yet time to confirm compliance for the cycle; it **must not** be added to the `cycles_passed` numerator. **SKIPPED_APPROVED** is also not a successful delivery; cycles exempted under the calendar contract must be counted separately.

### 9.1. When Delivery Arrives Late, History Must Not Be Rewritten Arbitrarily

Suppose Thu PM completes at **17:27**, after the 17:20 deadline:

- At `as_of=17:25`: **BLOCK_MISSED_CYCLE** because no observation exists yet.
- At `as_of=17:30`: the observation has arrived; it may be **RECOVERED_LATE** or **BLOCK_LATE_DELIVERY** depending on policy.
- Do not delete incident history and rewrite that the source was always on time.
- If a consumer already missed its deadline, evaluate **republication/restatement** and a new as-of.
- The incident may transition to `RECOVERED` with recovery evidence while preserving the **SLA breach**.

### 9.2. Reason Precedence Without Erasing Known Errors

A slot that arrives late, misses 10% of its manifest, and has monetary errors cannot report only a single `WARN_VOLUME` label. Store a **list of reasons**:

```text
BLOCK_LATE_DELIVERY
BLOCK_SOURCE_COVERAGE
BLOCK_CRITICAL_AMOUNT_RULE
WARN_SEASONAL_VOLUME_DROP
```

The overall status may be `BLOCK`, but keeping all reasons enables routing to the right owners. **Hard failures outrank warnings**, and **UNKNOWN evidence** must be retained even when another BLOCK is already present.

## 10. Source Windows and Schedules: Avoiding “Future Data Leakage”

Monitoring is an observation **at a point in time `as_of`**. If a query run at 17:25 uses an observation recorded at 17:27, it produces an inaccurate historical conclusion that “the delivery had arrived”. Therefore:

```text
observations eligible at as_of
    = rows whose commit/completed evidence time <= as_of
      and whose source snapshot/version is visible at as_of
```

If a database snapshot gets overwritten, filtering solely by `completed_at<=as_of` is **insufficient** to replay history; production needs **append-only observation versions, transaction commit times, or snapshot IDs**.

Do not use uncontrolled `NOW()` in tests. Use a fixed `as_of` to verify boundaries:

- `as_of=17:19:59.999`: not past due yet.
- `as_of=17:20:00.000`: deadline reached, **MISSING** if still no observation.
- `as_of=17:20:00.001`: continues missing.
- `completed_at=17:20:00.000`: on time under the `completed_at≤due_at` rule.

**Do not confuse report generation time 17:25 with the 17:20 deadline or the data’s 09:00 event time.**

## 11. PostgreSQL 15+: Versioned Test Tables

The following SQL snippets are for an **isolated test database/schema**; do not run seed scripts on production. They describe a PostgreSQL 15+-compatible model and checks; production requires raw fingerprints, outbox/ingest identities, authoritative source inventory, RBAC, row-level tenant isolation, and transaction snapshots.

### 11.1. Schedule Rules in Local Time

```sql
CREATE TABLE dq_sched_rule (
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    slot_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    time_zone TEXT NOT NULL,
    slot_local_time TIME NOT NULL,
    active_isodow INT[] NOT NULL,
    grace_minutes INT NOT NULL,
    seasonal_low BIGINT NOT NULL,
    seasonal_high BIGINT NOT NULL,
    effective_from DATE NOT NULL,
    effective_to DATE,
    approved_by TEXT NOT NULL,
    PRIMARY KEY (
        source_system,tenant_id,slot_id,policy_version
    ),
    CHECK (grace_minutes >= 0),
    CHECK (
        seasonal_low >= 0
        AND seasonal_high >= seasonal_low
    ),
    CHECK (
        effective_to IS NULL
        OR effective_to > effective_from
    )
);
```

`active_isodow` uses ISO codes: Monday=1, …, Sunday=7. In production, verify elements are within 1–7, non-empty, and that rule versions have no overlapping effective ranges; this table is minimal DDL.

### 11.2. Approved Calendar Exceptions

```sql
CREATE TABLE dq_sched_override (
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    local_date DATE NOT NULL,
    slot_id TEXT NOT NULL,
    action TEXT NOT NULL,
    approval_status TEXT NOT NULL,
    approved_by TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    approval_ref TEXT NOT NULL,
    calendar_version TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    PRIMARY KEY (
        source_system,tenant_id,local_date,
        slot_id,calendar_version
    ),
    CHECK (action IN ('SKIP')),
    CHECK (approval_status IN (
        'APPROVED','REVOKED','PENDING'
    ))
);
```

With `slot_id='ALL'`, the override applies to both AM and PM on that date. The example only implements **SKIP** and does not treat `SHIFT` as SKIP; real rescheduling cases require **replacement date/time and deadline** with their own rule/approval.

### 11.3. Per-Cycle Observations

```sql
CREATE TABLE dq_sched_observation (
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    local_date DATE NOT NULL,
    slot_id TEXT NOT NULL,
    completed_at TIMESTAMPTZ NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    observed_unique BIGINT NOT NULL,
    manifest_expected_unique BIGINT,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    assessed_unique BIGINT NOT NULL,
    accepted_unique BIGINT NOT NULL,
    quarantined_unique BIGINT NOT NULL,
    rule_version TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    PRIMARY KEY (
        source_system,tenant_id,local_date,slot_id
    ),
    CHECK (
      observed_unique >= 0
      AND assessed_unique >= 0
      AND accepted_unique >= 0
      AND quarantined_unique >= 0
    ),
    CHECK (
      manifest_expected_unique IS NULL
      OR manifest_expected_unique >= 0
    ),
    CHECK (assessed_unique <= observed_unique),
    CHECK (
      accepted_unique+quarantined_unique
      = assessed_unique
    )
);
```

**Note:** a completed observation row **does not prove** it has been published to consumers; a separate publication table and accepted→fact/outbox parity check are needed. This minimal table stores the **current observation**; production should maintain an **append-only observation history** for as-of replay and to prevent retroactive overwrites.

### 11.4. Metric/Incident Evidence

```sql
CREATE TABLE dq_sched_incident (
    incident_id TEXT PRIMARY KEY,
    source_system TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    local_date DATE NOT NULL,
    slot_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    reason_code TEXT NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    state TEXT NOT NULL,
    owner TEXT NOT NULL,
    evidence_ref TEXT NOT NULL,
    UNIQUE (
      source_system,tenant_id,local_date,
      slot_id,policy_version,reason_code
    ),
    CHECK (state IN (
      'OPEN','ACKNOWLEDGED','RECOVERING','RECOVERED'
    ))
);
```

The **incident key** deduplicates repeated collector runs. Do not delete an old incident if a new schedule policy changes its status; in real implementations, store state-transition history, approvals, and `supersedes`.

## 12. SQL: Seeding the Schedule and Exactly Seven Observations

### 12.1. AM/PM Rules

```sql
INSERT INTO dq_sched_rule (
    source_system,tenant_id,slot_id,policy_version,
    time_zone,slot_local_time,active_isodow,
    grace_minutes,seasonal_low,seasonal_high,
    effective_from,effective_to,approved_by
)
VALUES
(
  'ORDER_SNAPSHOT','T1','AM','schedule-v1',
  'Asia/Ho_Chi_Minh','09:00:00',ARRAY[1,2,3,4,5],
  20,80,120,'2026-12-01',NULL,'data-owner'
),
(
  'ORDER_SNAPSHOT','T1','PM','schedule-v1',
  'Asia/Ho_Chi_Minh','17:00:00',ARRAY[1,2,3,4,5],
  20,240,360,'2026-12-01',NULL,'data-owner'
);
```

### 12.2. Hypothetical Approved Pause Day

```sql
INSERT INTO dq_sched_override VALUES (
    'ORDER_SNAPSHOT','T1','2026-12-11','ALL',
    'SKIP','APPROVED','data-owner',
    '2026-12-01T09:00:00+07:00',
    'approval-demo-001','calendar-v1',
    'PLANNED_TEST_MAINTENANCE'
);
```

This is **learning-scenario fixture data**. Do not interpret it as a national holiday calendar or authority to arbitrarily skip a real source.

### 12.3. Seven Observations with Closed/Verified Manifests

```sql
INSERT INTO dq_sched_observation (
    source_system,tenant_id,local_date,slot_id,
    completed_at,source_snapshot_id,
    observed_unique,manifest_expected_unique,
    manifest_closed,manifest_verified,
    assessed_unique,accepted_unique,quarantined_unique,
    rule_version,evidence_ref
)
VALUES
('ORDER_SNAPSHOT','T1','2026-12-07','AM',
 '2026-12-07T09:08:00+07:00','snap-1207-AM',
 105,105,TRUE,TRUE,105,104,1,'dq-order-v4','ref-01'),
('ORDER_SNAPSHOT','T1','2026-12-07','PM',
 '2026-12-07T17:10:00+07:00','snap-1207-PM',
 310,310,TRUE,TRUE,310,308,2,'dq-order-v4','ref-02'),
('ORDER_SNAPSHOT','T1','2026-12-08','AM',
 '2026-12-08T09:06:00+07:00','snap-1208-AM',
 98,98,TRUE,TRUE,98,98,0,'dq-order-v4','ref-03'),
('ORDER_SNAPSHOT','T1','2026-12-08','PM',
 '2026-12-08T17:17:00+07:00','snap-1208-PM',
 300,300,TRUE,TRUE,300,297,3,'dq-order-v4','ref-04'),
('ORDER_SNAPSHOT','T1','2026-12-09','AM',
 '2026-12-09T09:09:00+07:00','snap-1209-AM',
 110,110,TRUE,TRUE,110,108,2,'dq-order-v4','ref-05'),
('ORDER_SNAPSHOT','T1','2026-12-09','PM',
 '2026-12-09T17:13:00+07:00','snap-1209-PM',
 325,325,TRUE,TRUE,325,321,4,'dq-order-v4','ref-06'),
('ORDER_SNAPSHOT','T1','2026-12-10','AM',
 '2026-12-10T09:07:00+07:00','snap-1210-AM',
 95,95,TRUE,TRUE,95,94,1,'dq-order-v4','ref-07');
```

**There is no 12/10 PM observation.** This is intentional to test **missing cycle** detection; do not insert a dummy `observed_unique=0` row just to force SQL to see a cycle present.

## 13. SQL: Generating Expected Cycles from Rules and Calendar

This is the core check. Generate the date list **2026-12-07 through 2026-12-12**, apply the Monday–Friday schedule, compute deadlines using local time + IANA zone, and `LEFT JOIN` observations **only available on or before as-of**.

```sql
WITH params AS (
    SELECT
      TIMESTAMPTZ '2026-12-10T17:25:00+07:00'
          AS as_of,
      'schedule-v1'::TEXT AS policy_version
),
days AS (
    SELECT
      DATE '2026-12-07' + g.n AS local_date
    FROM GENERATE_SERIES(0,5) AS g(n)
),
planned AS (
    SELECT
      r.source_system,r.tenant_id,r.slot_id,
      r.policy_version,r.seasonal_low,r.seasonal_high,
      d.local_date,
      ((d.local_date + r.slot_local_time)
        AT TIME ZONE r.time_zone) AS scheduled_at,
      r.grace_minutes
    FROM days d
    JOIN dq_sched_rule r
      ON EXTRACT(ISODOW FROM d.local_date)::INT
         = ANY(r.active_isodow)
     AND d.local_date>=r.effective_from
     AND (
        r.effective_to IS NULL
        OR d.local_date<r.effective_to
     )
    WHERE r.source_system='ORDER_SNAPSHOT'
      AND r.tenant_id='T1'
      AND r.policy_version='schedule-v1'
),
assessed AS (
    SELECT
      p.*,
      p.scheduled_at
        + p.grace_minutes*INTERVAL '1 minute'
          AS due_at,
      x.action AS override_action,
      o.completed_at,
      o.observed_unique,
      o.manifest_expected_unique,
      o.manifest_closed,
      o.manifest_verified,
      o.assessed_unique,
      o.accepted_unique,
      o.quarantined_unique,
      a.as_of
    FROM planned p
    CROSS JOIN params a
    LEFT JOIN dq_sched_override x
      ON x.source_system=p.source_system
     AND x.tenant_id=p.tenant_id
     AND x.local_date=p.local_date
     AND x.slot_id='ALL'
     AND x.calendar_version='calendar-v1'
     AND x.action='SKIP'
     AND x.approval_status='APPROVED'
     AND x.approved_at<=a.as_of
    LEFT JOIN dq_sched_observation o
      ON o.source_system=p.source_system
     AND o.tenant_id=p.tenant_id
     AND o.local_date=p.local_date
     AND o.slot_id=p.slot_id
     AND o.completed_at<=a.as_of
)
SELECT
    local_date,slot_id,scheduled_at,due_at,
    completed_at,observed_unique,
    CASE
      WHEN override_action='SKIP'
        THEN 'SKIPPED_APPROVED'
      WHEN completed_at IS NULL
       AND as_of<scheduled_at
        THEN 'NOT_DUE'
      WHEN completed_at IS NULL
       AND as_of<
         scheduled_at+grace_minutes*INTERVAL '1 minute'
        THEN 'WAITING_IN_GRACE'
      WHEN completed_at IS NULL
        THEN 'BLOCK_MISSED_CYCLE'
      WHEN manifest_closed IS DISTINCT FROM TRUE
        OR manifest_verified IS DISTINCT FROM TRUE
        OR manifest_expected_unique IS NULL
        THEN 'UNKNOWN_MANIFEST'
      WHEN observed_unique IS DISTINCT FROM
           manifest_expected_unique
        THEN 'BLOCK_SOURCE_COVERAGE'
      WHEN assessed_unique IS DISTINCT FROM
           observed_unique
        THEN 'UNKNOWN_EVALUATION'
      WHEN assessed_unique>0
       AND quarantined_unique::NUMERIC
         / assessed_unique > 0.02
        THEN 'BLOCK_ERROR_RATE'
      WHEN completed_at>scheduled_at
           +grace_minutes*INTERVAL '1 minute'
        THEN 'BLOCK_LATE_DELIVERY'
      WHEN observed_unique<seasonal_low
        OR observed_unique>seasonal_high
        THEN 'WARN_VOLUME_ANOMALY'
      ELSE 'PASS'
    END AS schedule_quality_status
FROM assessed
ORDER BY local_date,slot_id;
```

### 13.1. Expected Output When as-of=17:25 on Dec 10

```text
2026-12-07 AM  PASS
2026-12-07 PM  PASS
2026-12-08 AM  PASS
2026-12-08 PM  PASS
2026-12-09 AM  PASS
2026-12-09 PM  PASS
2026-12-10 AM  PASS
2026-12-10 PM  BLOCK_MISSED_CYCLE
2026-12-11 AM  SKIPPED_APPROVED
2026-12-11 PM  SKIPPED_APPROVED
[2026-12-12: no scheduled cycle]
```

At as-of `16:30`, Thu PM is `NOT_DUE`; at `17:15`, it is `WAITING_IN_GRACE`; at exactly `17:20`, it transitions to `BLOCK_MISSED_CYCLE` if still missing an observation. Friday is only skipped because of an **explicit approved override**.

### 13.2. Limitations to Address in Production

- The SQL illustration **only applies the fixture’s `ALL` override**; if slot-level/tenant-level overrides exist, precedence rules and conflict checks preventing two conflicting overrides on the same day are required.
- The query only checks `APPROVED` and `approved_at≤as_of`; production must verify **that approval has not been revoked, validity/expiry bounds, and immutable calendar versions**.
- PostgreSQL converts local times using `AT TIME ZONE`; in DST zones, **nonexistent/ambiguous local times** must be checked beforehand or governed by an explicit policy rather than assuming the output equals the business contract.
- If an observation completes in the future relative to as-of, `LEFT JOIN` does not see it, which is right for **as-of** reporting; production needs append-only historical observations for reproducible reruns.
- The current table alone cannot protect against concurrent events, conflicting source hashes, and retroactively altered source snapshots; dedicated identity/raw/lineage records are required.
- `CASE` returns a single highest-priority status and **does not preserve all reasons** for a cycle; production should compute a **reason array** and then apply precedence so `WARN` never hides `BLOCK`.
- There is no accepted→fact reconciliation table; consumer publication quality must be checked separately.
- `seasonal_low/high` bands are warnings, whereas **manifest completeness and deadlines** are hard gates. Never downgrade a hard gate because a forecast model gives a favorable result.

## 14. SQL: Reconciling Observations and Protecting the Denominator

### 14.1. Total Unique and Error Counts Across the Seven Present Cycles

```sql
SELECT
    COUNT(*) AS completed_cycles,
    SUM(observed_unique) AS observed_unique,
    SUM(assessed_unique) AS assessed_unique,
    SUM(accepted_unique) AS accepted_unique,
    SUM(quarantined_unique) AS quarantined_unique,
    ROUND(
      SUM(quarantined_unique)::NUMERIC
      / NULLIF(SUM(assessed_unique),0),6
    ) AS observed_error_rate
FROM dq_sched_observation
WHERE source_system='ORDER_SNAPSHOT'
  AND tenant_id='T1'
  AND completed_at<=TIMESTAMPTZ
    '2026-12-10T17:25:00+07:00';
```

Output:

```text
completed_cycles    = 7
observed_unique     = 1343
assessed_unique     = 1343
accepted_unique     = 1330
quarantined_unique  = 13
observed_error_rate ≈ 0.00968 (0.968%)
```

**Do not conclude all eight cycles are present** from that query alone. It aggregates only observations that are **present** and cannot expose that Thu PM is missing. It must be combined with the expected-cycle planner output in Section 13.

### 14.2. Error Rate: Check Both Per-Slot and Global

```sql
SELECT
    local_date,slot_id,
    assessed_unique,quarantined_unique,
    ROUND(
      quarantined_unique::NUMERIC
      / NULLIF(assessed_unique,0),4
    ) AS quarantined_rate
FROM dq_sched_observation
WHERE source_system='ORDER_SNAPSHOT'
  AND tenant_id='T1'
ORDER BY local_date,slot_id;
```

The highest in the fixture is **2/110≈1.818%** on Wed AM; with an illustrative critical threshold of `>2%` per slot, none of the seven slots violate it, yet an **independent hard gate for the missing Thu PM** is still required. If a slot receives only 2 records and 1 has an error, a 50% rate has high variance; even so, a **critical access/monetary violation** must BLOCK by its own severity regardless of minimum sample size.

### 14.3. Baseline Warnings Do Not Measure Source Completeness

```sql
SELECT
    local_date,slot_id,
    observed_unique,manifest_expected_unique,
    CASE
      WHEN NOT manifest_closed OR NOT manifest_verified
        OR manifest_expected_unique IS NULL
        THEN 'UNKNOWN_MANIFEST'
      WHEN observed_unique<>manifest_expected_unique
        THEN 'BLOCK_SOURCE_COVERAGE'
      ELSE 'PASS_SOURCE_COVERAGE'
    END AS source_completeness
FROM dq_sched_observation
WHERE source_system='ORDER_SNAPSHOT'
  AND tenant_id='T1'
ORDER BY local_date,slot_id;
```

The seven fixture cycles return `PASS_SOURCE_COVERAGE`. **Thu PM has no row at all** — that is a missed schedule, which the planner must surface. A source lacking a manifest yet observing fewer rows than baseline does not justify saying “exactly 50 events are missing”; report an **estimated volume drop** and **unknown authoritative source count**.

## 15. SQL: Learning Median/MAD on Cohorts with Sufficient Evidence

The simulated table below uses **8 independent historical points** per slot to illustrate the calculation. It **does not use seven observations from a single week to infer a trustworthy baseline**.

```sql
WITH history(slot_id,n) AS (
    VALUES
     ('AM', 92),('AM', 94),('AM', 96),('AM', 98),
     ('AM',102),('AM',104),('AM',106),('AM',108),
     ('PM',270),('PM',280),('PM',290),('PM',295),
     ('PM',305),('PM',310),('PM',320),('PM',330)
),
medians AS (
    SELECT
      slot_id,COUNT(*) AS sample_size,
      PERCENTILE_CONT(0.5)
        WITHIN GROUP(ORDER BY n) AS median_n
    FROM history
    GROUP BY slot_id
),
deviations AS (
    SELECT
      h.slot_id,
      ABS(h.n-m.median_n) AS abs_deviation
    FROM history h
    JOIN medians m ON m.slot_id=h.slot_id
),
mads AS (
    SELECT
      slot_id,
      PERCENTILE_CONT(0.5)
        WITHIN GROUP(ORDER BY abs_deviation) AS mad
    FROM deviations
    GROUP BY slot_id
)
SELECT
    m.slot_id,m.sample_size,
    m.median_n,d.mad,
    1.4826*d.mad AS scaled_mad,
    m.median_n-3*1.4826*d.mad AS low_raw,
    m.median_n+3*1.4826*d.mad AS high_raw
FROM medians m
JOIN mads d USING (slot_id)
ORDER BY m.slot_id;
```

Expected output:

| Slot | Sample | Median | MAD | Raw band `median±3×1.4826×MAD` |
|---|---:|---:|---:|---|
| AM | 8 | 100 | 5 | ~[77.761; 122.239] |
| PM | 8 | 300 | 15 | ~[233.283; 366.717] |

In production, `sample_size=8` may be **insufficient** to approve tail estimates; appropriate cohorts, confidence, and fallback rules are needed. These raw bands **do not automatically replace** the active `80..120` / `240..360` policy. Changing thresholds must go through review/canary and be saved with a version.

## 16. Another Metric: Expected Update Coverage

Definition:

\[
update\_coverage=
\frac{\text{scheduled cycles completed per contract}}
     {\text{due scheduled cycles, excluding exemptions}}.
\]

At 17:25, there are 8 **due** cycles, 7 completed on time, 1 missing:

\[
update\_coverage = 7/8 = 87.5\%.
\]

**Do not** include the 2 SKIP-approved Friday cycles in the numerator of successful deliveries; they must be counted separately and are not yet due at as-of 17:25 on Thursday. If the system allows a late slot and decides to use it, distinguish:

- `on_time_cycle_rate`: completed_at≤due_at / due cycles.
- `eventually_delivered_rate`: verified completed / due cycles at a later as-of.
- `missing_at_deadline_count`: number of cycles with no observation just past the deadline.
- `late_recovery_count`: number of cycles completed after the deadline.
- `approved_skipped_count`: number of approved exempted cycles.
- `unknown_measurement_count`: collector/source evidence unknown.

A source with a 100% `eventually_delivered_rate` by end of day **may still have violated the 17:20 SLA**. Do not overwrite historical on-time status to PASS after a rerun.

### 16.1. Zero Expected Cycles Still Requires Evidence

If a day has no slots due to the weekday policy or an approved skip, **expected_due=0**. Do not automatically record `0/0=100%`; display `NOT_APPLICABLE / NO_SCHEDULED_CYCLE` along with calendar/version. If the calendar is missing or time-zone conversion fails, that is **UNKNOWN_SCHEDULE**, not “nothing to run”.

## 17. Multi-Gate Alerts and Precedence

| Condition | Suggested level | Why |
|---|---|---|
| Missing scheduled slot past due, no override | **BLOCK** for dependent consumers | No evidence the source updated |
| Manifest not final/verified | **UNKNOWN / BLOCK publish** | Cannot confirm completeness yet |
| Observed unique differs from manifest expected | **BLOCK** | Source receipt incomplete/mismatched |
| Critical rule failure on amount/PII/tenant | **BLOCK** | Rate thresholds must not mask critical errors |
| Event freshness overdue in delivered slot | Per freshness SLA | Snapshot may be new while payload is stale |
| Volume outside seasonal band with full manifest | **WARN** before investigation | Volume may reflect real demand |
| PSI/distribution drift on compatible baseline | **WARN/REVIEW** | Drift alone does not prove an error |
| Maintenance skip cycle approved on time | **SKIPPED_APPROVED** | Does not mean a delivery succeeded |
| Schedule has not reached deadline yet | **NOT_DUE** | Exclude from pass rate |
| Monitor failed to produce measurement on schedule | **UNKNOWN / MONITOR_FAILURE** | Do not turn silence into green |
| Baseline has too few samples or is incompatible | **NOT_COMPARABLE** | Cannot reliably assess seasonal anomaly |

**Suggested priority:** known critical BLOCK → UNKNOWN required evidence → WARN → PASS; **but always preserve full reason codes**. A quality engine should separate `measurement_status`, `test_execution_status`, and `consumer_readiness`; do not slap a single `PASS` metric across an entire dataset.

### 17.1. Finance and Dashboards Do Not Need the Same Decision

If Finance requires the 17:00 delivery by 17:20 for settlement, **Thu PM missing at 17:25** must be **NOT_READY/BLOCK**, regardless of whether earlier slots passed and volume baselines look normal. An Ops dashboard might use the **morning snapshot** in `READY_WITH_LIMITATIONS` mode if the owner approves and **displays as-of, missing afternoon snapshot, expiry, and not for settlement use**. This is a **use-case-specific policy**, not a blanket “SLA waiver” across the data.

## 18. Alerting Does Not Mean Re-Sending on Every Query

A monitor running every minute may observe `BLOCK_MISSED_CYCLE` 15 times in a row after 17:20. If every run pages on-call, the system creates an **alert storm** without adding new evidence.

Use an **incident identity** keyed by:

```text
(source, tenant, local_date, slot_id,
 schedule_policy_version, reason_code)
```

and fields:

```text
first_seen_at, last_seen_at,
current_state, last_evidence_ref,
acknowledged_by, ticket_id,
escalation_level, recovery_confirmed_at
```

### 18.1. Dedup, Cooldown, Hysteresis

- **Dedup:** repeated queries matching the same incident update `last_seen` without opening new tickets.
- **Cooldown:** throttles re-notification frequency, but **never delays the critical first alert**.
- **Hysteresis:** uses different open/close thresholds for oscillating metrics like volume/lag; never hides a hard missing condition.
- **Sustained breach:** applies to noisy warnings, e.g., 3 consecutive checks; **do not apply** to privacy or hard-deadline failures if policy requires immediate alerting.
- **Escalation:** if the owner does not ACK before a deadline, escalate to on-call/incident commander.
- **Recovery:** requires matching manifest/source version, accepted→published reconciliation, and acknowledgment if consumers used stale data.
- **Silence/mute:** changes notification routing, **does not** alter data status.

When the 17:00 delivery arrives at 17:27, the incident can enter **RECOVERING** once observed, but only reaches **RECOVERED** after validation/publication and consumer checks pass. The original SLA breach remains in the audit log.

### 18.2. Missing “Measurements” Is Also an Alert

If a monitor only alerts when a query returns a row, a source **sending nothing** produces no row and often triggers no alert. Drive monitoring from the **expected schedule** (scheduler or calendar materialization), not from ingestion callbacks. Also track `expected metric observations per hour/day` to detect **a stalled monitor**.

## 19. Java 17+: Schedule and State Evaluator

The Java 17 example below uses `java.time`, `ZoneId`, and validates time-zone ambiguity before converting local datetimes to `Instant`. This is **in-memory evaluation/test logic**; production must fetch rules/approvals/observations from approved stores and persist results transactionally with auditing.

The example covers:

- Mon–Fri AM/PM schedule, 20-minute grace per slot.
- Dec 11 skipped **because of an approved exception in the fixture**.
- The seven observations from the table above.
- As-of 16:30, 17:15, 17:25.
- Blocking source count/decision mismatches, error rates exceeding 2%, late slots, and volume warnings.
- Preserving reasons of other hard errors when multiple signals occur.
- Verifying `7 PASS, 1 missing` at 17:25; accepted=1,330, errors=13.

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.time.*;
import java.time.zone.ZoneRules;
import java.util.*;

public final class SeasonalScheduleAlertGate {
    private static final ZoneId ICT =
        ZoneId.of("Asia/Ho_Chi_Minh");
    private static final BigDecimal MAX_ERROR_RATE =
        new BigDecimal("0.02");

    record SlotRule(
        String id, LocalTime localTime,
        Set<DayOfWeek> activeDays,
        Duration grace,
        long volumeLow, long volumeHigh,
        String policyVersion
    ) {}

    record CycleKey(LocalDate date, String slot) {}

    record Observation(
        Instant completedAt, long rawUnique,
        Long verifiedManifestExpected,
        boolean manifestClosed, boolean manifestVerified,
        long assessed, long accepted, long quarantined
    ) {}

    record Result(
        CycleKey key, String status,
        Instant scheduledAt, Instant dueAt,
        List<String> reasons
    ) {}

    private static Instant strictInstant(
        LocalDate date, LocalTime time, ZoneId zone
    ) {
        LocalDateTime local = LocalDateTime.of(date,time);
        ZoneRules rules=zone.getRules();
        List<ZoneOffset> offsets=rules.getValidOffsets(local);
        if (offsets.size()!=1) {
            throw new IllegalStateException(
                "DST ambiguous/nonexistent local schedule: "
                + date + " " + time + " " + zone
            );
        }
        return OffsetDateTime.of(
            local,offsets.get(0)
        ).toInstant();
    }

    static Result evaluate(
        CycleKey key,
        SlotRule rule,
        Set<LocalDate> approvedSkipDays,
        Observation candidate,
        Instant asOf
    ) {
        Instant scheduled=strictInstant(
            key.date(),rule.localTime(),ICT
        );
        Instant due=scheduled.plus(rule.grace());
        List<String> reasons=new ArrayList<>();

        if (!rule.activeDays().contains(
                key.date().getDayOfWeek())) {
            return new Result(
                key,"NOT_SCHEDULED",scheduled,due,
                List.of("OUTSIDE_APPROVED_WEEKDAYS")
            );
        }

        if (approvedSkipDays.contains(key.date())) {
            // Fixture simplifies a real approved/versioned calendar.
            return new Result(
                key,"SKIPPED_APPROVED",scheduled,due,
                List.of("APPROVED_CALENDAR_SKIP")
            );
        }

        // The as-of view cannot see an observation completed later.
        Observation o=(candidate!=null
                && !candidate.completedAt().isAfter(asOf))
                ? candidate : null;

        if (o==null) {
            if (asOf.isBefore(scheduled))
                return new Result(
                    key,"NOT_DUE",scheduled,due,
                    List.of("FUTURE_SCHEDULED_SLOT")
                );
            if (asOf.isBefore(due))
                return new Result(
                    key,"WAITING_IN_GRACE",scheduled,due,
                    List.of("DEADLINE_NOT_REACHED")
                );
            return new Result(
                key,"BLOCK_MISSED_CYCLE",scheduled,due,
                List.of("NO_COMPLETED_OBSERVATION")
            );
        }

        boolean blocked=false,unknown=false,warning=false;

        if (!o.manifestClosed()
                || !o.manifestVerified()
                || o.verifiedManifestExpected()==null) {
            unknown=true;
            reasons.add("UNKNOWN_MANIFEST");
        } else if (o.rawUnique()!=
                o.verifiedManifestExpected()) {
            blocked=true;
            reasons.add("BLOCK_SOURCE_COVERAGE");
        }

        if (o.rawUnique()<0 || o.assessed()<0
                || o.accepted()<0 || o.quarantined()<0
                || o.assessed()>o.rawUnique()
                || o.accepted()+o.quarantined()
                   !=o.assessed()) {
            unknown=true;
            reasons.add("INVALID_DECISION_COUNTS");
        } else if (o.assessed()!=o.rawUnique()) {
            unknown=true;
            reasons.add("UNKNOWN_EVALUATION_COVERAGE");
        }

        if (o.completedAt().isAfter(due)) {
            blocked=true;
            reasons.add("BLOCK_LATE_DELIVERY");
        }

        if (o.rawUnique()<rule.volumeLow()
                || o.rawUnique()>rule.volumeHigh()) {
            warning=true;
            reasons.add("WARN_SEASONAL_VOLUME");
        }

        if (o.assessed()>0 && o.quarantined()>=0) {
            BigDecimal errorRate=
                BigDecimal.valueOf(o.quarantined())
                .divide(
                    BigDecimal.valueOf(o.assessed()),
                    MathContext.DECIMAL64
                );
            if (errorRate.compareTo(MAX_ERROR_RATE)>0) {
                blocked=true;
                reasons.add("BLOCK_ERROR_RATE");
            }
        } else if (o.assessed()==0) {
            unknown=true;
            reasons.add("UNMEASURABLE_EMPTY_DECISION_RATE");
        }

        String state=blocked ? "BLOCK"
            : unknown ? "UNKNOWN"
            : warning ? "WARN"
            : "PASS";
        return new Result(
            key,state,scheduled,due,List.copyOf(reasons)
        );
    }

    private static void put(
        Map<CycleKey,Observation> observations,
        String localDate,String slot,
        String localCompletedTime,
        long observed,long errors
    ) {
        LocalDate date=LocalDate.parse(localDate);
        Instant completed=OffsetDateTime.parse(
            localDate+"T"+localCompletedTime+"+07:00"
        ).toInstant();
        observations.put(
            new CycleKey(date,slot),
            new Observation(
                completed,observed,observed,true,true,
                observed,observed-errors,errors
            )
        );
    }

    private static Instant asOf(
        String localDateTime
    ) {
        return OffsetDateTime.parse(
            localDateTime+"+07:00"
        ).toInstant();
    }

    static Map<CycleKey,Result> evaluateWeek(
        Map<String,SlotRule> rules,
        Set<LocalDate> approvedSkips,
        Map<CycleKey,Observation> observations,
        Instant asOf
    ) {
        Map<CycleKey,Result> results=new LinkedHashMap<>();
        LocalDate date=LocalDate.of(2026,12,7);
        LocalDate through=LocalDate.of(2026,12,12);

        while (!date.isAfter(through)) {
            for (SlotRule rule : rules.values()) {
                if (!rule.activeDays().contains(
                        date.getDayOfWeek()))
                    continue;
                CycleKey key=new CycleKey(date,rule.id());
                results.put(
                    key,evaluate(
                        key,rule,approvedSkips,
                        observations.get(key),asOf
                    )
                );
            }
            date=date.plusDays(1);
        }
        return results;
    }

    private static long count(
        Map<CycleKey,Result> results,String status
    ) {
        return results.values().stream()
            .filter(r -> r.status().equals(status))
            .count();
    }

    static void check(boolean value,String message) {
        if (!value) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Set<DayOfWeek> weekdays=EnumSet.range(
            DayOfWeek.MONDAY,DayOfWeek.FRIDAY
        );
        Map<String,SlotRule> rules=new LinkedHashMap<>();
        rules.put("AM",new SlotRule(
            "AM",LocalTime.of(9,0),weekdays,
            Duration.ofMinutes(20),80,120,"schedule-v1"
        ));
        rules.put("PM",new SlotRule(
            "PM",LocalTime.of(17,0),weekdays,
            Duration.ofMinutes(20),240,360,"schedule-v1"
        ));

        Set<LocalDate> approvedSkips=Set.of(
            LocalDate.of(2026,12,11)
        );
        Map<CycleKey,Observation> observations=
            new HashMap<>();

        put(observations,"2026-12-07","AM","09:08:00",105,1);
        put(observations,"2026-12-07","PM","17:10:00",310,2);
        put(observations,"2026-12-08","AM","09:06:00", 98,0);
        put(observations,"2026-12-08","PM","17:17:00",300,3);
        put(observations,"2026-12-09","AM","09:09:00",110,2);
        put(observations,"2026-12-09","PM","17:13:00",325,4);
        put(observations,"2026-12-10","AM","09:07:00", 95,1);

        CycleKey thuPm=new CycleKey(
            LocalDate.of(2026,12,10),"PM"
        );
        Map<CycleKey,Result> before=evaluateWeek(
            rules,approvedSkips,observations,
            asOf("2026-12-10T16:30:00")
        );
        check(before.get(thuPm).status().equals(
                "NOT_DUE"),"16:30 is not due");

        Map<CycleKey,Result> inGrace=evaluateWeek(
            rules,approvedSkips,observations,
            asOf("2026-12-10T17:15:00")
        );
        check(inGrace.get(thuPm).status().equals(
                "WAITING_IN_GRACE"),"17:15 is within grace");

        Map<CycleKey,Result> late=evaluateWeek(
            rules,approvedSkips,observations,
            asOf("2026-12-10T17:25:00")
        );
        check(late.get(thuPm).status().equals(
                "BLOCK_MISSED_CYCLE"),"17:25 is missing");
        check(count(late,"PASS")==7,
              "Seven cycles should PASS");
        check(count(late,"BLOCK_MISSED_CYCLE")==1,
              "One missing due cycle");
        check(count(late,"SKIPPED_APPROVED")==2,
              "Two approved skipped slots");
        check(late.size()==10,
              "Ten weekday slots in 7..11 Dec");

        long total=0, errors=0;
        for (Observation o : observations.values()) {
            total+=o.rawUnique();
            errors+=o.quarantined();
        }
        check(total==1343,"Observed total");
        check(errors==13,"Quarantined total");
        check(total-errors==1330,"Accepted total");

        for (Result result : late.values())
            System.out.println(
                result.key()+" "+result.status()+
                " "+result.reasons()
            );
        System.out.println(
            "PASS fixture: 7 delivered, 1 missing, "
            + "2 approved skips, raw 1343, errors 13"
        );
    }
}
```

### 19.1. Limitations of the Java Example

1. The `approvedSkipDays` set assumes valid approval. In production, you must verify **scope, approver, effective time, revocation, expiry, version, and evidence**, rather than putting dates into a `Set` to silence a source.
2. The evaluator uses an in-memory map and lacks **immutable observation history**, source manifest/key checksums, durable incident idempotency, or a publisher.
3. `ZoneRules.getValidOffsets` detects nonexistent/ambiguous local times; when 0 or 2 offsets are returned, the code fails to require an explicit DST policy rather than **choosing one silently**.
4. `MathContext.DECIMAL64` suffices for demo error rates, but production ratios must validate domain, numeric precision, overflow, and minimum sample sizes.
5. `approvedSkips` currently applies to the whole day; production requires day+slot granularity, override precedence, and conflict detection.
6. The program does not generate schedules from a source inventory or inspect all tenants; it evaluates a known fixture schedule.
7. An observation with `completed_at≤as_of` does not by itself prove the snapshot was published/consumed; separate gates are needed.
8. If raw=0 and verified manifest expected=0, the code assigns `UNKNOWN` because it lacks an `EMPTY_VALID` policy; an approved branch can be added.
9. The 2%, 20-minute, and volume band thresholds are illustrative, not universal data-quality standards.
10. The code reports multiple reason codes and prioritizes BLOCK over UNKNOWN/WARN, but production must also check critical business-rule errors and per-consumer hard gates.

## 20. Monitoring the Monitor and Testing the Alert Plan

Even with an expected schedule, if the **collector does not run** at 17:25, no missing-status row is written; users may see an old chart showing 100% PASS. Therefore, two heartbeats are required:

- **Source/cycle monitor:** checks each expected update and source evidence.
- **Monitor-of-monitor:** verifies that **every expected evaluation tick** ran and recorded an observation, even when the source sent nothing.

For example, a metric collector running every 5 minutes over 1 hour has `12 expected evaluations`. If only 9 evaluations are recorded, measurement coverage is:

\[
9/12=75\%.
\]

Do not report “9/9 evaluations PASS so the system is 100% healthy” when **3 intervals went unmeasured**. The correct status is `UNKNOWN_MEASUREMENT_GAP`, accompanied by the expected tick list, collector owner, and a warning that data quality is unverified.

### 20.1. Metrics to Display

| Metric | Numerator/denominator or unit | Purpose |
|---|---|---|
| `scheduled_due_cycles` | Count expected deadline≤as-of, minus approved SKIP | Correct denominator for schedule |
| `on_time_completed_cycles` | Completed≤due | Actual timeliness |
| `missing_at_deadline_cycles` | Due with no completed evidence | Detect absent snapshots |
| `late_recovered_cycles` | Completed after due | Distinguish SLA breach vs recovery |
| `approved_skipped_cycles` | Approved calendar SKIP | Exemption audit |
| `unapproved_override_attempts` | Overrides lacking authority/version | Block policy abuse |
| `source_receipt_coverage` | Observed unique / verified manifest expected | Per-slot completeness |
| `seasonal_volume_deviation` | Actual vs approved cohort band | Seasonal spike/drop |
| `decision_coverage` | Classified unique / raw unique | Detect silent drops |
| `observed_error_rate` | Quarantined unique / assessed unique | Error tracking |
| `accepted_published_key_diff` | Symmetric key diff and value mismatches | Publication integrity |
| `monitoring_tick_coverage` | Recorded measurements / expected evaluations | Monitor the monitor |
| `alert_detection_latency` | Alert first_seen−due | Detection latency |
| `incident_ack_latency` | Ack−first_seen | Response workflow |
| `baseline_sample_size` | Per cohort | Confidence in seasonal bands |
| `baseline_age` | As-of−last review/effective snapshot | Baseline staleness |
| `alert_false_positive_rate` | Investigated false alarms / reviewed alarms | Policy tuning |
| `missed_incident_rate` | Incidents discovered independently / relevant periods | Measure false negatives |
| `waiver_coverage/age` | Skipped/shifted cycles by owner/expiry | Detect long-running exemptions |

**Required labels:** `source,tenant,slot,calendar_version,policy_version,time_zone,window,as_of,manifest_status,owner`. When aggregating across multiple sources, group before averaging to avoid Simpson’s paradox when source mix shifts.

## 21. Testing and Releasing New Thresholds/Calendars

Adjusting alert policies can reduce false alerts but can also introduce **dangerous false negatives**. Recommended workflow:

1. **Freeze the problem definition:** source, consumer, SLA deadline, last known incidents, missed cycles, and baseline cohorts.
2. **Define Type I/II errors:** false positives (false alarms) and false negatives (missed broken sources); prioritize hard failures.
3. **Select historical data:** covering sufficient seasonality/slots/weekdays/campaigns, with incident labels and approvals.
4. **Exclude/flag baseline contamination:** past incidents must not silently become the “new normal”.
5. **Design candidate policy version** with effective time, owner, and rollback plan.
6. **Dry-run/backtest:** run old/new policies on **the same source snapshots and as-of points**.
7. **Compare alert parity:** which incidents are still caught, missed, detected earlier/later, and how many pages are saved.
8. **Run canary/shadow:** compute candidate alerts without replacing production gating yet.
9. **Test holidays/DST hours/deadline boundaries:** old/new schedules and approval scopes.
10. **Risk approval:** source owner, consumer owner, security/Finance when needed.
11. **Versioned rollout:** across schedules, calendar overrides, baselines, and alert routing.
12. **Post-release monitoring:** alert detection latency, false positives, false negatives, missing source events, and consumer complaints.
13. **Rollback/restore:** restore the prior policy with an audit trail; do not delete already created incidents.
14. **Update runbook:** who may edit schedules, who may mute notifications, and who may authorize consumers to use incomplete data.

### 21.1. Shadow Comparison Is Not Just Counting “Fewer Alerts”

Suppose a candidate increases the grace period from 20 to 40 minutes:

- Before: 17:00 delivery arriving at 17:27 → flagged late at 17:20.
- After: considered on time under a 17:40 deadline.

Alert count drops, yet **Finance needing the snapshot by 17:20** loses 20 minutes of data availability. Compare **the cost of missed SLAs and consumer impact**, not just pages saved. If the source officially changes its contract deadline to 17:40, consumer approval and an effective date are mandatory; never change it silently.

## 22. Test Matrix for Schedules and Seasonality

| Test | Input condition | Expected result |
|---|---|---|
| S01 | 16:30 Thu, PM not yet arrived | `NOT_DUE` |
| S02 | 17:15 Thu, PM not yet arrived | `WAITING_IN_GRACE` |
| S03 | 17:20 Thu, PM not yet arrived | `BLOCK_MISSED_CYCLE` |
| S04 | 17:25 Thu, PM not yet arrived | `BLOCK_MISSED_CYCLE` |
| S05 | PM arrives at exactly 17:20 | No deadline violation |
| S06 | PM arrives at 17:27 | `BLOCK_LATE_DELIVERY`/RECOVERED_LATE |
| S07 | Fri 12/11 approved skip for both slots | 2 `SKIPPED_APPROVED` |
| S08 | Fri skip without approval | Do not apply SKIP; alert when due |
| S09 | Saturday outside schedule | No expected cycle generated |
| S10 | Policy changes hour 17→17:30 | Audited version/effective transition |
| S11 | Expired or revoked override | Do not silently use stale override |
| S12 | Ambiguous/nonexistent DST local hour | Explicit DST resolution/UNKNOWN |
| S13 | Snapshot arrives but manifest not finalized | `UNKNOWN_MANIFEST` |
| S14 | Manifest expected 320, observed 300 | `BLOCK_SOURCE_COVERAGE` despite seasonal band PASS |
| S15 | Manifest expected=observed=0, empty allowed | `EMPTY_VALID` per policy, not 0/0 |
| S16 | Collector writes no measurement row | `MISSING_MEASUREMENT` |
| S17 | AM count 100, PM count 300 | Both within seasonal bands, no false alarm |
| S18 | AM count 200 with full manifest | `WARN_VOLUME_ANOMALY`, do not falsely claim source loss |
| S19 | PM missing, baseline forecast 300 | Missing cycle hard BLOCK; do not fill volume=0 into baseline |
| S20 | Baseline MAD=0 | Fallback tolerance/UNKNOWN, no division by zero |
| S21 | Cohort baseline has n=2 | `BASELINE_NOT_READY`, not overconfident |
| S22 | Approved holiday/campaign | Proper comparable cohort/version |
| S23 | Critical PII error rate 0.01% | BLOCK by severity despite low rate |
| S24 | Fresh source heartbeat but stale snapshot | Source schedule still BLOCKs |
| S25 | Accepted→fact missing keys, counts equal | FULL OUTER key diff catches it |
| S26 | Second collector run evaluates same as-of | No duplicate incident/ticket |
| S27 | Alert muted, source still missing | Data gate still BLOCKs |
| S28 | Recovery at 17:27 | Incident recovers with evidence, SLA breach retained |
| S29 | Future timestamp from clock skew | INVALID_CLOCK, no negative-freshness PASS |
| S30 | Asia/Ho_Chi_Minh schedule using UTC as local time | Test catches 7-hour deadline shift |
| S31 | Same slot name across different tenants | No cross-tenant counts/schedules |
| S32 | Baseline self-updates across data-loss outage | Backtest flags suppression risk |
| S33 | New snapshot arrives after historical as-of | Historical result has no lookahead leak |
| S34 | Same date has conflicting ALL and slot overrides | BLOCK_CALENDAR_CONFLICT |
| S35 | Source fails due to outage, operator sets retroactive SKIP | Does not erase SLA breach; requires audit/approval |

**You do not need to run all 35 cases on every pull request**, but place boundary cases in unit CI, PostgreSQL schedule/manifest assertions in integration CI, policy backtests in release pipelines, and alert-to-on-call smoke tests in staging/canary.

## 23. Runbook for a Seasonality/Schedule Alert

For Thu PM missing at 17:25, the on-call engineer should:

1. **Identify exact scope:** source `ORDER_SNAPSHOT`, tenant T1, local date 12/10, slot PM, policy `schedule-v1`, timezone ICT, as-of 17:25.
2. **Verify schedule:** does the slot exist in the contract? correct effective date/weekday? Is 17:20 due accurate?
3. **Check calendar/waiver:** is there a valid SKIP/SHIFT approved before due, unrevoked, matching slot/tenant?
4. **Check monitor health:** did the collector evaluate the tick? Is there a stale cached observation?
5. **Check source and manifest:** snapshot ID, closed/verified flags, source offset/file list, partition inventory, heartbeat vs business data.
6. **Check transaction/publication:** did the source create a snapshot whose storage commit failed? Pending publication outbox? Which version are consumers reading?
7. **Assess seasonal baseline:** what is the actual volume if a snapshot exists; forecasts are only estimates, never replacements for manifests.
8. **Check DQ hard gates:** critical errors, source receipt, accepted→fact keys/values, access permissions, and latency.
9. **Determine impact:** Finance deadline, Ops preview, affected partitions, monetary/key/PII errors, downstream SLAs.
10. **Coordinate owners:** source on-call, platform, domain/business owner, and security if applicable.
11. **Controlled recovery:** retry source, process manifest, repair references, backfill/replay with run/version and idempotency.
12. **If delivered late:** record first breach, `recovered_at`, on-time SLA failure, and publish a revision if needed.
13. **Post-fix verification:** complete source evidence, fact parity, no duplicate publication, calendar state, owner approval.
14. **Close incident:** root cause, regression test, policy/baseline review, without erasing missed-deadline history.

**Never alter raw event times, local dates, or fabricate manifests** to turn an alert into PASS. If the contract genuinely needs to change, follow an **approved policy change with an effective date**, not tampering with data evidence.

## 24. Practice Exercises with Answers

### 24.1. Exercise A — Before Scheduled Time Is Not an Incident

A source runs on business days at 09:00 and 17:00 ICT, with 20 minutes grace per slot. Today is Thursday, as-of 16:30, latest snapshot 09:07.

**Prompt:** Classify the 17:00 slot and evaluate a static 30-minute freshness threshold.

**Answer A:** The afternoon slot is **NOT_DUE** because the 17:00 scheduled time is still in the future. An age >7 hours for the morning snapshot is not evidence of a missed update for a twice-daily batch source. Consumer publication freshness should still be checked if consumer SLAs require earlier data.

### 24.2. Exercise B — Exact Deadline and Past Deadline

PM slot at 17:00, 20-minute grace, no observation. Evaluate as-of `17:19:59`, `17:20:00`, `17:25:00`.

**Answer B:** Respectively **WAITING_IN_GRACE**, **BLOCK_MISSED_CYCLE**, **BLOCK_MISSED_CYCLE**. The lesson’s rule uses `as_of≥due_at` to alert on missing cycles; a snapshot completing at **exactly 17:20:00** is still on time if evidence exists at as-of.

### 24.3. Exercise C — No Alert Because the Source Sent Nothing

A monitor only queries the observations table; the dashboard returns all PASS rows: Mon AM/PM, Tue AM/PM, Wed AM/PM, and Thu AM. Thu PM has no row so the dashboard hides it.

**Answer C:** The monitor **missed an expected cycle** and cannot conclude everything passed. You must **generate expected schedule → LEFT JOIN observations** to surface Thu PM `BLOCK_MISSED_CYCLE` after 17:20.

### 24.4. Exercise D — Counting Update Coverage

Through Thu 17:25, there are 8 scheduled slots that have reached their due time: 7 completed on time and 1 has not arrived. Two additional Friday slots have approved SKIPs.

**Answer D:** `on_time_update_coverage=7/8=87.5%`. The two SKIPs do not count as completed successes and do not belong in the current **due** denominator; report `approved_skips=2` separately for the planned schedule scope.

### 24.5. Exercise E — Approved Holiday

Friday 2026-12-11 in the fixture has an approved maintenance SKIP for AM/PM; Saturday has no schedule. Another engineer manually muted alerts Thursday evening without creating an approval.

**Answer E:** Friday: **2 SKIPPED_APPROVED** per the fixture calendar version; Saturday: **no scheduled cycles**. Muting alerts Thursday evening **does not** remove the Thu PM obligation or turn missing data into PASS. Dec 11 is a **simulated exception**, not an official holiday calendar.

### 24.6. Exercise F — Seasonality Breaks a Single Threshold

AM typically has 100 events; PM typically has 300 events. A single overall threshold of 200±20% yields the band [160,240].

**Answer F:** AM=100 gets flagged as **low volume** even though normal; PM=300 gets flagged as **high volume** even though normal. Use cohorts AM `80..120` and PM `240..360` with evidence and owner approval. Do not use volume bands to mask a hard missing cycle.

### 24.7. Exercise G — Median and MAD

AM history `92,94,96,98,102,104,106,108`. Compute median, MAD, and the band `median±3×1.4826×MAD`.

**Answer G:** Median `100`, sorted absolute deviations `2,2,4,4,6,6,8,8`, MAD `5`, scaled MAD `7.413`. Band **[77.761,122.239]**. This is an illustrative statistical band and does not replace the `80..120` policy without approval. With n=8, review confidence and cohort stability.

### 24.8. Exercise H — Forecast Volume Is Not a Manifest

Thu PM has no snapshot yet. The PM baseline average is 300 and the normal band is 240..360.

**Prompt:** Can we definitively state “300 events are missing”?

**Answer H:** **No**. We can state **one scheduled cycle is missing** and **baseline expected volume is around 300**. The missing unique event count is **unknown per authoritative manifest** until a source manifest/key inventory exists.

### 24.9. Exercise I — Error Rate Does Not Hide a Missing Schedule

Seven completed cycles have raw unique counts `105,310,98,300,110,325,95` and quarantined counts `1,2,0,3,2,4,1`.

**Answer I:** Raw `1343`, quarantined `13`, accepted `1330`; observed error rate `13/1343≈0.968%`. Although below the illustrative 2% hard threshold, **Thu PM is still missing** and the overall schedule gate BLOCKs. Do not use a low error rate to claim all sources arrived.

### 24.10. Exercise J — Late Delivery That Eventually Completes

Thu PM completes at 17:27; deadline was 17:20. The monitor created an incident at 17:21.

**Answer J:** At 17:25 **BLOCK_MISSED_CYCLE**; by 17:30 it can record **RECOVERED_LATE/BLOCK_LATE_DELIVERY** with snapshot/manifest evidence, and consumers may use it only once other quality gates PASS. **The historical SLA breach remains**; never rewrite the incident as “never breached”.

### 24.11. Exercise K — Observation Without Sufficient Evidence

The 17:00 slot arrives at 17:11 with observed unique=300 inside the PM band, but the manifest is neither closed nor verified.

**Answer K:** **UNKNOWN_MANIFEST**, not PASS merely because it is on time with normal volume. It is unknown whether source partitions or records are missing. Wait for the manifest, verify source identity/receipt, rule validations, and accepted→published parity.

### 24.12. Exercise L — Critical Error Despite Normal Seasonal Band

PM observes 300 events within `240..360`, but 1 event is confirmed as cross-tenant data leakage. Observed error rate is `1/300≈0.333%`.

**Answer L:** **BLOCK critical security incident** despite being below 2%. An aggregate percentage does not override privacy/cross-tenant rules. Quarantine data, trace consumer exposure, and escalate appropriately.

### 24.13. Exercise M — Incident-Contaminated Baseline

The PM source loses nearly half its data every day for a week due to a partition bug. The model auto-updates its baseline daily; after a week, a volume of 150 is treated as “normal”.

**Answer M:** This is **baseline contamination** and a false-negative risk. Pin the approved baseline, exclude/flag incident windows from training, evaluate source completeness from independent manifests, and review changes with the owner. Do not auto-adjust alert bands using failing data.

### 24.14. Exercise N — Detecting a Silent Collector

A collector should run 12 times in an hour, yet only 9 observations were recorded, all 9 passing.

**Answer N:** Measurement coverage is **9/12=75%**. Do not proclaim “100% system healthy”; the **3 missed monitoring ticks** require `MISSING_MEASUREMENT/UNKNOWN_MONITOR_HEALTH`, an owner, and investigation.

### 24.15. Exercise O — Time-Zone-Aware Deadlines

Thu 2026-12-10 PM slot scheduled 17:00 ICT, 20-minute grace, monitor as-of 17:25 ICT.

**Answer O:** `scheduled_at=10:00 UTC`, `due_at=10:20 UTC`, `as_of=10:25 UTC`. Must BLOCK if no observation exists. Mistaking 17:00 local for 17:00 UTC delays the alert by **7 hours**, risking SLA failure.

### 24.16. Exercise P — Choosing Policies for Two Consumers

Finance needs the PM snapshot by 17:20 for settlement; the Ops dashboard is permitted to display the AM delivery in temporary mode. At Thu 17:25 PM is still missing, though all seven prior cycles completed.

**Answer P:** **Finance is NOT_READY/BLOCK** due to a missing required source update. Ops **may be READY_WITH_LIMITATIONS** if owner-approved, displaying `as-of=09:07`, stating PM is missing, setting expiry, and prohibiting use for settlement. A green dashboard for the seven prior cycles **does not** prove the current cycle is fit for use.

## 25. Common Implementation Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Using `NOW()−MAX(event_at)>30m` for all sources | False alarms between batches | Schedule-aware expected cycles |
| Monitoring only present observations | Misses absent cycles | Generate expected schedule + LEFT JOIN |
| Treating `NOT_DUE` as PASS | Inflates success rate | Separate state and proper denominator |
| Treating `SKIPPED_APPROVED` as delivered | Distorts SLA counts | Track skipped separately with approval |
| No policy version/effective date | Decisions not reproducible | Immutable/versioned calendar |
| Adding ad-hoc holidays to silence alerts | Masks source outages | Owner approval and expiry |
| Muting alerts and treating data as PASS | Consumers read incomplete data | Alert routing is separate from quality gates |
| Confusing local time with UTC | Wrong deadline evaluation | IANA zone + boundary tests |
| Silently resolving ambiguous/gap DST times | Schedule drift | Explicit DST policy |
| Using only global last event | One fresh source/partition hides stale ones | Per-source/slot/partition evidence |
| Using shared baseline across AM/PM | False spikes/drops | Comparable seasonal cohorts |
| Treating baseline count as verified manifest | Wrong missing-event conclusions | Forecast anomaly vs authoritative coverage |
| Training baselines on incident windows | Outages treated as seasonality | Freeze/review baselines |
| Assuming threshold 0 when MAD=0 | Alerts on tiny fluctuations | Floor/fallback/small-sample policy |
| Ignoring sample size | Unreliable bounds | Confidence/`BASELINE_NOT_READY` |
| Filtering out zero-volume slots | Hides silent source failures | Expected cycle + `EMPTY_VALID` policy |
| Source sends 0 without a manifest | False “no activity” pass | `UNKNOWN_MANIFEST` |
| Erasing breach after late delivery | Corrupts historical SLO | `RECOVERED_LATE` + retained incident |
| Letting a fresh heartbeat mark update PASS | May lack business snapshot | Verify complete snapshot/manifest |
| Skipping monetary checks because volume is in band | Hard failures slip through | Independent quality gates |
| Storing only a single reason | Loses concurrent root causes | Reason arrays + severity |
| Applying cooldown to first critical alert | Late incident detection | Priority exceptions |
| Not monitoring the collector | Green dashboard while monitor is dead | Expected measurement ticks |
| Updating policy and overwriting history | Cannot audit or backtest | Revisions/`supersedes` |
| Counting only fewer alerts after tuning | False negatives rise | Incident recall + consumer impact |
| Letting as-of queries see future observations | Inaccurate historical replay | Append-only as-of evidence |

## 26. Takeaways

**Adjusting alerts for seasonality and update schedules** must start from a **cycle contract specifying source, tenant, IANA timezone, slot, effective dates, deadline, and calendar approvals**, not from a single global `MAX(event_at)` threshold. Generate **expected cycles independently of observations**, keep `NOT_DUE / WAITING_IN_GRACE / SKIPPED_APPROVED / BLOCK_MISSED_CYCLE` distinct, and then verify **manifest/source completeness, decision coverage, quality, and publication**. Use **versioned slot/weekday/seasonal-cohort baselines** to reduce false volume alerts, but **never treat a forecast as an authoritative manifest** or arbitrarily relax hard deadlines. In the fixture, **7 completed cycles (1,343 unique; 13 quarantined), 1 missed Thu PM after 17:20, and 2 approved Fri SKIPs**: at 17:25, **overall BLOCK** applies regardless of the ~0.968% error rate and all volumes falling within bands. A sound alert policy must **preserve evidence, consumer criteria, breach history, approval authority, and replay/reconciliation capability**, rather than merely reducing how often the pager rings.
