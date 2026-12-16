# Tracking Deadline Adherence Over Operational History

## Learning Objectives

In the **Timeliness** chapter of the **DATA_QUALITY** module, a record may have been processed on time while monitoring receives its completion proof late. Conversely, a dashboard reporting “100% on time” over arrived records can still overlook hundreds of unprocessed obligations. Therefore, timeliness monitoring requires **a history of due periods/obligations**, **completion proofs**, **proof-recording timestamps**, and **history of evaluation runs**.

This lesson connects SLA monitoring with DATA_QUALITY’s core goals: assessing data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, practicing data profiling, rules and metrics, anomaly detection, error record handling, and pipeline monitoring with **SQL/PostgreSQL** and **Java 17**.

After this lesson, learners will be able to:

1. Distinguish **deadlines**, actual completion timestamps, proof-recording timestamps, and evaluation timestamps.
2. Design **cohort-based deadline adherence metrics** with clear numerators, denominators, and PASS/FAIL/UNKNOWN rules.
3. Distinguish **confirmed late completion** from **overdue without proof**, avoiding misattributing root causes.
4. Persist and reproduce **as-of** historical views when proofs arrive late or data is backfilled.
5. Query trends across periods, overdue rates, backlogs, and segment impact using **PostgreSQL**.
6. Build a classifier and count reconciler in **Java 17**.
7. Design alerts, thresholds, PROVISIONAL/FINAL states, and auditable remediation workflows.

> **Core idea:** Timeliness history is not just a series of percentages. It is a series of **obligations due by specific deadlines**, paired with the evidence the system actually knew **at each point of evaluation**.

## 1. Deadlines Must Be Defined from Business Contracts

An “on-time” metric is meaningful only if it answers: **who must deliver what, by when, and what proves completion?**

Examples in data and operations:

| Obligation | Start Mark or Period | Completion Deadline | Proof |
|---|---|---|---|
| Land transactions in raw | Transaction `event_at` | No later than 5 minutes after `event_at` | `first_durable_received_at` |
| Process messages | `received_at` at broker | No later than 3 minutes after receipt | `first_successful_processed_at` |
| Close daily report | Business date and close schedule | 08:00 next business day | Published report, full scope |
| Complete data batch | Source batch logged in manifest | 10:00 local time on due date | Batch completion confirmation event |
| Deliver processing proof | Work completed | Within 5 minutes after `completed_at` | `recorded_at` in monitoring store |

A job can **pass its completion SLA** while **failing its proof-delivery SLA**. Never use one generic metric name to stand in for both.

### 1.1. Timestamps to Retain

| Suggested Field | Definition | Role |
|---|---|---|
| **event_at / created_at** | When event occurred or obligation began | Buckets business windows and wait times |
| **received_at** | When platform durably recorded ingestion | Measures ingestion latency |
| **processing_started_at** | When worker began processing | Separates queue wait from execution |
| **completed_at** | Time of **successful completion** | Evaluated against completion SLA |
| **due_at** | Confirmed deadline of the obligation | Baseline mark for comparison |
| **recorded_at** | When completion proof became readable in monitoring store | Reconstructs what was known at `as_of` |
| **as_of / evaluated_at** | When evaluation snapshot was computed | Classifies pending/overdue at that moment |
| **published_at** | When report output was published | Tracks publication SLA |
| **source_watermark_at** | Event-time progress mark under policy | Helps assess period completeness |

**`completed_at` is not `recorded_at`.** If work finishes at 09:58, proof reaches the monitoring store at 10:20, and the deadline is 10:00, the work completed on time yet monitoring learned about it 22 minutes late.

~~~mermaid
flowchart LR
    A["Source creates obligation"] --> B["Must finish by<br/>due_at"]
    A --> C["Work executes"]
    C --> D["Actual completion<br/>completed_at"]
    D --> E["Proof in store<br/>recorded_at"]
    E --> F["Evaluation snapshot<br/>as_of"]
    B -. "Completion SLA" .-> D
    B -. "Overdue check" .-> F
~~~

### 1.2. Deadlines Can Follow Elapsed Time or Business Calendars

- **Elapsed-time SLA:** complete within 5 minutes of `event_at`, independent of local clock hours.
- **Calendar-based SLA:** complete before 08:00 next business day, depending on holidays and timezones.
- **Pausable SLA:** clock pauses while waiting on source documents, requiring approved pause reasons and intervals.
- **Segmented SLA:** priority partners have tighter deadlines; certain products need near-real-time processing.

For calendar-based deadlines, store **business calendar, timezone, rule version**, and locked deadlines. Never retroactively change deadlines of past periods when new rules take effect. In DST regions, “next business day” does not always equal adding exactly 24 hours.

### 1.3. Separating Timeliness from Other DQ Dimensions

- **Completeness:** did every mandatory task finish and produce expected records?
- **Validity:** are deadlines, timestamps, and processing statuses valid?
- **Accuracy:** does `completed_at` reflect true completion rather than worker start time?
- **Consistency:** do source ledgers and monitoring stores hold identical results/versions?
- **Uniqueness:** is one `delivery_id` counted multiple times due to retries?
- **Timeliness:** did completion and data delivery meet deadlines?

A fast pipeline that drops one data channel **cannot be considered overall high quality** just because timeliness looks good on the remaining data.

## 2. Obligation State Model by Evaluation Time

Suppose each obligation has `due_at`, and if completed, a verified `completed_at`; that proof becomes visible only at `recorded_at`. Every evaluation uses a fixed `as_of`.

| Label | Evidence Known at `as_of` | Metric Bucket |
|---|---|---|
| **PASS_ON_TIME** | `completed_at` known, and `completed_at <= due_at` | PASS |
| **FAIL_COMPLETED_LATE** | `completed_at` known, and `completed_at > due_at` | FAIL |
| **OVERDUE_NO_PROOF** | Past `due_at`, yet no usable completion proof yet | UNKNOWN on completion; **operational alert** |
| **PENDING_BEFORE_DUE** | Before deadline, no proof yet | Ineligible for matured due cohort |
| **UNKNOWN_TIME_OR_EVIDENCE** | Missing deadline, conflicting timestamps, or untrusted proof | UNKNOWN needing investigation |
| **NOT_APPLICABLE** | Task approved out of SLA scope | Excluded from denominator; reported separately |

**`OVERDUE_NO_PROOF` does not prove late completion.** For instance, the task may have finished before deadline while the confirmation event got lost or delayed in CDC. Still, it must trigger an alert because **consumers lacked proof on time**. If the contract requires *proof visible before cutoff*, that can be a FAIL on a **separate metric** for proof publication timeliness.

### 2.1. Chronological Classification Rules

~~~text
If proof appeared at or before as_of:
    completed_at <= due_at  -> PASS_ON_TIME
    completed_at >  due_at  -> FAIL_COMPLETED_LATE

If no proof is known at as_of:
    as_of > due_at         -> OVERDUE_NO_PROOF
    as_of <= due_at        -> PENDING_BEFORE_DUE

If timestamps are missing/conflicting or source unclear:
    -> UNKNOWN_TIME_OR_EVIDENCE
~~~

At the exact deadline, **lacking proof** is insufficient to call the task overdue; overdue checks use **strictly greater than (>)**. A task completing **at exactly `due_at`** passes because PASS uses **≤**.

Never fill a missing `completed_at` with `recorded_at` or `current_timestamp`: that turns a missing-value error into an unsupported timeliness verdict.

### 2.2. Numerator, Denominator, and UNKNOWN States

For a matured due cohort evaluated past cutoff:

~~~text
D = obligations in scope required to complete before deadline
P = obligations proven completed on time
F = obligations confirmed completed late
Q = obligations whose completion time cannot yet be verified
    (including overdue without proof and untrusted timestamps)

D = P + F + Q

Strict verified on-time rate = 100 × P / D
Confirmed late rate         = 100 × F / D
Unknown rate                = 100 × Q / D

Verified-only pass rate     = 100 × P / (P + F)
~~~

**Strict rate** counts PASS only with proof. **Verified-only rate** helps analyze verified cases, yet must never replace the full-obligation metric when `Q` is substantial. When **D = 0**, return **N/A**, never default to 100%.

Pre-deadline evaluations must exclude **PENDING_BEFORE_DUE** from the due-cohort denominator. Right at the cutoff boundary, contracts must state whether `due_at <= as_of` enters the due set or closes immediately after deadline. The exercises below use snapshots **after 10:00**, avoiding boundary ambiguity.

### 2.3. Business Keys and Expected Sets

An on-time metric must originate from the **expected obligations ledger**, not solely completed rows. If a batch **never appeared** in results, it remains an obligation requiring investigation.

Minimum specifications:

- **Grain:** one `delivery_id` (not one attempt or retry message).
- **Scope:** source, channel, batch type, period date, SLA version, exemption rules.
- **Expected list:** manifest/outbox, orchestration schedule, or verified independent registry.
- **Obligation creation time:** avoid using future info to count tasks that did not exist at `as_of`.
- **Completion proof:** success confirmation event carrying `event_id` and version.
- **Proof visibility mark:** when proof became queryable for monitoring.

Handle **deduplication, missing sources, late arrivals, replays, and corrections** before finalizing numerators/denominators.

## 3. Two Histories That Must Never Be Merged

### 3.1. Trends by Due Cohort

Comparing work due **05/11** against work due **06/11** compares **two distinct cohorts**. Each obligation belongs to the period of its deadline, even if completed the following day.

If you `GROUP BY` **completion date**, tasks due 05/11 that finished late on 06/11 disappear from 05/11’s denominator, making 05/11 look better than reality. For **obligation adherence** metrics, group by **`due_date`**, not `completed_at`.

### 3.2. Multiple Evaluations of the Same Period

The 06/11 cohort may be inspected at **10:10**, **10:30**, and the next day after reconciliation. The obligation count stays constant, while **the set of known proofs** can change:

- **10:10:** one task lacks proof; alert raised for overdue without proof.
- **10:20:** source delivers proof showing completion at 09:58.
- **10:30:** new run proves that task finished on time.

Changes across runs for the **same due date** reflect **revision/availability effects**, not real operational improvement over those 20 minutes.

### 3.3. Look-Ahead Bias

Re-running the 10:10 report after the full day’s data has arrived without filtering **`recorded_at <= 10:10`** exposes events that only arrived at 10:20. That is **look-ahead leakage**.

To reconstruct what the dashboard **actually knew** at a past time, use:
1. Obligations active and known at that time.
2. Proofs with **`recorded_at` no later than `as_of`**.
3. The deadline/SLA version active at evaluation time.
4. Published results and corrections known **at or before `as_of`**.

**`completed_at` alone** is insufficient to reconstruct what the system knew historically.

## 4. Example: 12 Data Batches and Four Evaluations

Suppose a platform must complete 12 batches across three channels: WEB, APP, and STORE. Each batch has deadline **10:00 Vietnam time** on its business date. Rules follow **SLA-1**, with no pauses or holidays in this example.

**Completion proof has two timestamps:** `completed_at` is actual success time, while `recorded_at` is when the monitoring store received that proof. All times below fall on the **due date** in column two.

| Batch | Due Date | Channel | Deadline | Completed | Proof Recorded | Situation |
|---|---|---|---|---|---|---|
| A01 | 05/11/2026 | WEB | 10:00 | 09:57 | 09:58 | On time |
| A02 | 05/11/2026 | APP | 10:00 | 10:00 | 10:01 | Exact boundary |
| A03 | 05/11/2026 | APP | 10:00 | 10:04 | 10:05 | Late |
| A04 | 05/11/2026 | STORE | 10:00 | 10:07 | 10:08 | Late |
| B01 | 06/11/2026 | WEB | 10:00 | 09:55 | 09:56 | On time |
| B02 | 06/11/2026 | APP | 10:00 | 09:59 | 10:00 | On time |
| B03 | 06/11/2026 | STORE | 10:00 | **09:58** | **10:20** | Finished on time, proof arrived late |
| B04 | 06/11/2026 | STORE | 10:00 | 10:05 | 10:06 | Late |
| C01 | 07/11/2026 | WEB | 10:00 | 09:56 | 09:57 | On time |
| C02 | 07/11/2026 | APP | 10:00 | 09:59 | 10:00 | On time |
| C03 | 07/11/2026 | STORE | 10:00 | 10:03 | 10:04 | Late |
| C04 | 07/11/2026 | STORE | 10:00 | — | — | No proof yet |

**C04** remains in the expected obligation list; never delete it from the denominator just because the proof store has no row.

### 4.1. Four Result Snapshots

| Run | Due Cohort | `as_of` | State | PASS | Known Late | Overdue No Proof | Strict % |
|---|---|---|---|---:|---:|---:|---:|
| **R05-F** | 05/11 | 10:30 | FINAL | **2** | **2** | **0** | **50.00%** |
| **R06-E** | 06/11 | **10:10** | PROVISIONAL | **2** | **1** | **1** (B03) | **50.00%** |
| **R06-F** | 06/11 | **10:30** | FINAL | **3** | **1** | **0** | **75.00%** |
| **R07-P** | 07/11 | 10:30 | PROVISIONAL | **2** | **1** | **1** (C04) | **50.00%** |

All runs are past deadline, each denominator **4 obligations**.

**Regarding B03:** at 10:10, the store lacked proof because `recorded_at` is 10:20, giving `OVERDUE_NO_PROOF`. By the 10:30 run, the store knows `completed_at = 09:58`, making B03 `PASS_ON_TIME`. Numerator rises from 2 to 3, UNKNOWN drops from 1 to 0. Obligations remain four, **not eight**.

### 4.2. Questions to Separate

- **Did operations run better on 06/11 than 05/11?** Both FINAL results are 75% vs. 50%, a **+25 percentage-point** difference across two independent cohorts.
- **Did R06-E to R06-F jump +25 points?** Yes, yet that is a **change in proven results of the same cohort due to late-arriving proof**, not proof that B03 ran faster between 10:10 and 10:30.
- **Can R07-P be labeled final?** No. C04 still lacks proof, so keep **PROVISIONAL** and investigate.
- **How many tasks truly finished late in R07-P?** Only **one** confirmed late task (C03); C04 is **overdue without proof**, with actual completion unknown.

## 5. PostgreSQL Practice: Building Reproducible History

Examples use **PostgreSQL temporary tables**, leaving production tables untouched. They focus on **one valid completion per `delivery_id`**. In production, store attempt logs, raw events, corrections, and check idempotency before forming canonical proofs.

### 5.1. Expected Obligations Data

~~~sql
CREATE TEMP TABLE expected_deliveries (
    delivery_id  text PRIMARY KEY,
    channel      text NOT NULL,
    due_date     date NOT NULL,
    due_at       timestamptz,
    rule_version text NOT NULL
);

INSERT INTO expected_deliveries VALUES
('A01', 'WEB',   DATE '2026-11-05',
 TIMESTAMPTZ '2026-11-05 10:00:00+07', 'SLA-1'),
('A02', 'APP',   DATE '2026-11-05',
 TIMESTAMPTZ '2026-11-05 10:00:00+07', 'SLA-1'),
('A03', 'APP',   DATE '2026-11-05',
 TIMESTAMPTZ '2026-11-05 10:00:00+07', 'SLA-1'),
('A04', 'STORE', DATE '2026-11-05',
 TIMESTAMPTZ '2026-11-05 10:00:00+07', 'SLA-1'),

('B01', 'WEB',   DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:00:00+07', 'SLA-1'),
('B02', 'APP',   DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:00:00+07', 'SLA-1'),
('B03', 'STORE', DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:00:00+07', 'SLA-1'),
('B04', 'STORE', DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:00:00+07', 'SLA-1'),

('C01', 'WEB',   DATE '2026-11-07',
 TIMESTAMPTZ '2026-11-07 10:00:00+07', 'SLA-1'),
('C02', 'APP',   DATE '2026-11-07',
 TIMESTAMPTZ '2026-11-07 10:00:00+07', 'SLA-1'),
('C03', 'STORE', DATE '2026-11-07',
 TIMESTAMPTZ '2026-11-07 10:00:00+07', 'SLA-1'),
('C04', 'STORE', DATE '2026-11-07',
 TIMESTAMPTZ '2026-11-07 10:00:00+07', 'SLA-1');
~~~

Storing **`due_date`** separately keeps the cohort intact even if **`due_at` is missing**. Null deadlines must map to `UNKNOWN_DEADLINE` and enter quality governance reports instead of silently dropping out of denominators. In this sample, all deadlines exist.

### 5.2. Completion Proof Data

~~~sql
CREATE TEMP TABLE completion_evidence (
    delivery_id  text PRIMARY KEY
                 REFERENCES expected_deliveries(delivery_id),
    completed_at timestamptz NOT NULL,
    recorded_at  timestamptz NOT NULL,
    evidence_id  text NOT NULL UNIQUE
);

INSERT INTO completion_evidence VALUES
('A01',
 TIMESTAMPTZ '2026-11-05 09:57:00+07',
 TIMESTAMPTZ '2026-11-05 09:58:00+07', 'EV-A01'),
('A02',
 TIMESTAMPTZ '2026-11-05 10:00:00+07',
 TIMESTAMPTZ '2026-11-05 10:01:00+07', 'EV-A02'),
('A03',
 TIMESTAMPTZ '2026-11-05 10:04:00+07',
 TIMESTAMPTZ '2026-11-05 10:05:00+07', 'EV-A03'),
('A04',
 TIMESTAMPTZ '2026-11-05 10:07:00+07',
 TIMESTAMPTZ '2026-11-05 10:08:00+07', 'EV-A04'),

('B01',
 TIMESTAMPTZ '2026-11-06 09:55:00+07',
 TIMESTAMPTZ '2026-11-06 09:56:00+07', 'EV-B01'),
('B02',
 TIMESTAMPTZ '2026-11-06 09:59:00+07',
 TIMESTAMPTZ '2026-11-06 10:00:00+07', 'EV-B02'),
('B03',
 TIMESTAMPTZ '2026-11-06 09:58:00+07',
 TIMESTAMPTZ '2026-11-06 10:20:00+07', 'EV-B03'),
('B04',
 TIMESTAMPTZ '2026-11-06 10:05:00+07',
 TIMESTAMPTZ '2026-11-06 10:06:00+07', 'EV-B04'),

('C01',
 TIMESTAMPTZ '2026-11-07 09:56:00+07',
 TIMESTAMPTZ '2026-11-07 09:57:00+07', 'EV-C01'),
('C02',
 TIMESTAMPTZ '2026-11-07 09:59:00+07',
 TIMESTAMPTZ '2026-11-07 10:00:00+07', 'EV-C02'),
('C03',
 TIMESTAMPTZ '2026-11-07 10:03:00+07',
 TIMESTAMPTZ '2026-11-07 10:04:00+07', 'EV-C03');
~~~

**No proof exists for C04.** C04 still lives in `expected_deliveries` and therefore appears in reconciliation via **`LEFT JOIN` from the expected set**.

This evidence table is **curated proof**, not a replacement for raw logs. Production must store individual attempts, first qualifying success per rules, duplicates, source/version, edit actions, and effective proof timestamps. Never use unverified events or “processing started” logs as `completed_at`.

### 5.3. Four As-Of Evaluation Runs

~~~sql
CREATE TEMP TABLE dq_sla_runs (
    run_id            text PRIMARY KEY,
    due_date          date NOT NULL,
    as_of             timestamptz NOT NULL,
    publication_state text NOT NULL CHECK (
        publication_state IN ('PROVISIONAL', 'FINAL')
    ),
    rule_version      text NOT NULL
);

INSERT INTO dq_sla_runs VALUES
('R05-F', DATE '2026-11-05',
 TIMESTAMPTZ '2026-11-05 10:30:00+07', 'FINAL', 'SLA-1'),
('R06-E', DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:10:00+07', 'PROVISIONAL', 'SLA-1'),
('R06-F', DATE '2026-11-06',
 TIMESTAMPTZ '2026-11-06 10:30:00+07', 'FINAL', 'SLA-1'),
('R07-P', DATE '2026-11-07',
 TIMESTAMPTZ '2026-11-07 10:30:00+07', 'PROVISIONAL', 'SLA-1');
~~~

Each run evaluates its **corresponding due cohort**, not tasks whose proofs happened to be recorded on the evaluation date. R06-E and R06-F both cover **four obligations**.

### 5.4. Classifying Each Obligation Using Information Known at `as_of`

~~~sql
CREATE TEMP VIEW sla_assessed AS
SELECT
    r.run_id,
    r.due_date,
    r.as_of,
    r.publication_state,
    r.rule_version,
    e.delivery_id,
    e.channel,
    e.due_at,
    c.completed_at,
    c.recorded_at,
    CASE
        WHEN e.due_at IS NULL
            THEN 'UNKNOWN_DEADLINE'
        WHEN c.delivery_id IS NOT NULL
         AND c.completed_at > c.recorded_at
            THEN 'UNKNOWN_TIME_ORDER'
        WHEN c.delivery_id IS NOT NULL
         AND c.completed_at <= e.due_at
            THEN 'PASS_ON_TIME'
        WHEN c.delivery_id IS NOT NULL
            THEN 'FAIL_COMPLETED_LATE'
        WHEN r.as_of > e.due_at
            THEN 'OVERDUE_NO_PROOF'
        ELSE 'PENDING_BEFORE_DUE'
    END AS verdict
FROM dq_sla_runs AS r
JOIN expected_deliveries AS e
  ON e.due_date = r.due_date
 AND e.rule_version = r.rule_version
LEFT JOIN completion_evidence AS c
  ON c.delivery_id = e.delivery_id
 AND c.recorded_at <= r.as_of;
~~~

**The critical predicate is `c.recorded_at <= r.as_of`.** Without it, run R06-E at 10:10 sees B03’s proof that only arrived at 10:20, breaking historical reproducibility.

In real systems, also check **business keys, non-future timestamps relative to recording time, versions, authoritative sources, success status, write permissions, and correction consistency**. Anomalies must yield UNKNOWN or explicit error states rather than passing silently.

### 5.5. Comparing Two Evaluations of the Same Cohort

~~~sql
SELECT
    run_id,
    delivery_id,
    completed_at,
    recorded_at,
    verdict
FROM sla_assessed
WHERE run_id IN ('R06-E', 'R06-F')
ORDER BY run_id, delivery_id;
~~~

Results:

| Run | B01 | B02 | B03 | B04 |
|---|---|---|---|---|
| R06-E at 10:10 | PASS_ON_TIME | PASS_ON_TIME | **OVERDUE_NO_PROOF** | FAIL_COMPLETED_LATE |
| R06-F at 10:30 | PASS_ON_TIME | PASS_ON_TIME | **PASS_ON_TIME** | FAIL_COMPLETED_LATE |

B03 is a **revision caused by late-arriving proof**, not a new task. Deleting run R06-E would leave operators unable to explain the alert triggered at 10:10.

### 5.6. Aggregating P/F/UNKNOWN per Run

~~~sql
CREATE TEMP VIEW sla_run_results AS
SELECT
    run_id,
    due_date,
    as_of,
    publication_state,
    rule_version,
    count(*) AS expected_count,
    count(*) FILTER (
        WHERE verdict = 'PASS_ON_TIME'
    ) AS pass_count,
    count(*) FILTER (
        WHERE verdict = 'FAIL_COMPLETED_LATE'
    ) AS confirmed_late_count,
    count(*) FILTER (
        WHERE verdict = 'OVERDUE_NO_PROOF'
    ) AS overdue_no_proof_count,
    count(*) FILTER (
        WHERE verdict = 'PENDING_BEFORE_DUE'
    ) AS pending_count,
    count(*) FILTER (
        WHERE verdict LIKE 'UNKNOWN_%'
    ) AS unknown_timestamp_count,
    round(
        100.0 * count(*) FILTER (
            WHERE verdict = 'PASS_ON_TIME'
        ) / nullif(count(*), 0), 2
    ) AS strict_pass_pct
FROM sla_assessed
GROUP BY run_id, due_date, as_of,
         publication_state, rule_version;
~~~

~~~sql
SELECT
    run_id, due_date, publication_state,
    expected_count, pass_count, confirmed_late_count,
    overdue_no_proof_count, pending_count,
    unknown_timestamp_count, strict_pass_pct
FROM sla_run_results
ORDER BY as_of;
~~~

Expected output:

| Run | Expected | PASS | Late | Overdue No Proof | Pending | Unknown Timestamp | Strict % |
|---|---:|---:|---:|---:|---:|---:|---:|
| R05-F | 4 | 2 | 2 | 0 | 0 | 0 | **50.00** |
| R06-E | 4 | 2 | 1 | 1 | 0 | 0 | **50.00** |
| R06-F | 4 | 3 | 1 | 0 | 0 | 0 | **75.00** |
| R07-P | 4 | 2 | 1 | 1 | 0 | 0 | **50.00** |

Because all sample runs occur **past deadline**, we have:

~~~text
expected_count =
  pass_count + confirmed_late_count
  + overdue_no_proof_count + unknown_timestamp_count

R06-E: 4 = 2 + 1 + 1 + 0
R06-F: 4 = 3 + 1 + 0 + 0
~~~

In production, if running a snapshot **before deadline**, do not use `expected_count` containing `PENDING_BEFORE_DUE` as the denominator for “rate among due tasks.” Build `due_eligible_count` per cutoff and report pending rates separately.

### 5.7. Selecting Effective Results When Comparing Days

Never double-count the same cohort. In this dataset, each day has at most **one FINAL run**:

~~~sql
SELECT
    due_date, run_id,
    pass_count, expected_count, strict_pass_pct
FROM sla_run_results
WHERE publication_state = 'FINAL'
ORDER BY due_date;
~~~

Output:

~~~text
2026-11-05  R05-F  2/4  50.00%
2026-11-06  R06-F  3/4  75.00%
~~~

Day 07/11 remains PROVISIONAL and must appear in a dedicated monitoring section rather than being silently omitted from dashboards.

Computing period-over-period delta between two FINAL runs:

~~~sql
WITH series AS (
    SELECT
        due_date,
        run_id,
        strict_pass_pct,
        lag(strict_pass_pct) OVER (
            PARTITION BY rule_version
            ORDER BY due_date
        ) AS previous_pct
    FROM sla_run_results
    WHERE publication_state = 'FINAL'
)
SELECT
    due_date,
    run_id,
    strict_pass_pct,
    strict_pass_pct - previous_pct
      AS change_percentage_points
FROM series
ORDER BY due_date;
~~~

Day 06/11 gained **+25 percentage points** over 05/11. If multiple FINAL editions exist for a single date, store `revision/supersedes_run_id`, select the active FINAL result, and keep earlier editions for audit. The query above assumes **one selected FINAL per period**.

### 5.8. Measuring Proof Visibility Lag

~~~sql
SELECT
    delivery_id,
    completed_at,
    recorded_at,
    round(
        extract(epoch FROM (
            recorded_at - completed_at
        ))::numeric / 60, 2
    ) AS visibility_lag_minutes
FROM completion_evidence
ORDER BY visibility_lag_minutes DESC, delivery_id;
~~~

B03 has **22 minutes** between 09:58 completion and 10:20 recording. If proof delivery requires **≤5 minutes after `completed_at`**, B03 **fails the proof-timeliness metric** while passing the pre-`due_at` completion metric.

### 5.9. Segment Breakdown to Prevent Overall Rates From Masking Failures

~~~sql
SELECT
    due_date,
    channel,
    count(*) AS expected_count,
    count(*) FILTER (
        WHERE verdict = 'PASS_ON_TIME'
    ) AS pass_count,
    count(*) FILTER (
        WHERE verdict = 'FAIL_COMPLETED_LATE'
    ) AS late_count,
    count(*) FILTER (
        WHERE verdict = 'OVERDUE_NO_PROOF'
    ) AS overdue_no_proof_count
FROM sla_assessed
WHERE run_id IN ('R05-F', 'R06-F', 'R07-P')
GROUP BY due_date, channel
ORDER BY due_date, channel;
~~~

In R07-P, both STORE tasks struggled: one completed late (C03) and one lacks proof (C04). WEB and APP passed. The overall rate is 50%, yet remediation belongs specifically to **channel**.

If a channel disappears completely from target data, `GROUP BY` on target tables alone **produces no row for that channel**. An independent channel registry or source manifest is required to guarantee scope coverage.

## 6. Java 17 Practice: Reconstructing Evaluation History

Java can build snapshots matching proofs **known at `as_of`**. The program below uses **`Instant`** for absolute points in time and **`LocalDate`** for due dates.

This measures reconciled obligations; generating expected sets, deduplicating events, and guaranteeing `recorded_at` immutability belong to upstream pipeline stages.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.util.List;
import java.util.Optional;

public final class TimelinessHistoryInspector {
    enum Verdict {
        PASS_ON_TIME,
        FAIL_COMPLETED_LATE,
        OVERDUE_NO_PROOF,
        PENDING_BEFORE_DUE,
        UNKNOWN_TIME_OR_EVIDENCE
    }

    record Delivery(
        String id,
        LocalDate dueDate,
        Instant dueAt,
        Instant completedAt,
        Instant recordedAt
    ) {}

    record Snapshot(
        int pass, int completedLate, int overdueNoProof,
        int pendingBeforeDue, int unknown
    ) {
        int dueCount() {
            return pass + completedLate + overdueNoProof + unknown;
        }

        Optional<BigDecimal> strictPassPercent() {
            int d = dueCount();
            if (d == 0) return Optional.empty();
            return Optional.of(
                BigDecimal.valueOf(pass)
                    .multiply(BigDecimal.valueOf(100))
                    .divide(BigDecimal.valueOf(d),
                            2, RoundingMode.HALF_UP)
            );
        }
    }

    static Verdict evaluate(Delivery d, Instant asOf) {
        if (d.dueAt() == null) {
            return Verdict.UNKNOWN_TIME_OR_EVIDENCE;
        }

        boolean hasCompletion = d.completedAt() != null;
        boolean hasRecorded = d.recordedAt() != null;
        if (hasCompletion != hasRecorded) {
            return Verdict.UNKNOWN_TIME_OR_EVIDENCE;
        }

        // Do not use proof whose recordedAt lies after asOf.
        if (hasRecorded && !d.recordedAt().isAfter(asOf)) {
            if (d.completedAt().isAfter(d.recordedAt())) {
                return Verdict.UNKNOWN_TIME_OR_EVIDENCE;
            }
            return d.completedAt().isAfter(d.dueAt())
                ? Verdict.FAIL_COMPLETED_LATE
                : Verdict.PASS_ON_TIME;
        }

        return asOf.isAfter(d.dueAt())
            ? Verdict.OVERDUE_NO_PROOF
            : Verdict.PENDING_BEFORE_DUE;
    }

    static Snapshot snapshot(
            List<Delivery> deliveries,
            LocalDate cohortDate,
            Instant asOf) {
        int pass = 0, late = 0, overdue = 0;
        int pending = 0, unknown = 0;

        for (Delivery d : deliveries) {
            if (!d.dueDate().equals(cohortDate)) continue;
            switch (evaluate(d, asOf)) {
                case PASS_ON_TIME -> pass++;
                case FAIL_COMPLETED_LATE -> late++;
                case OVERDUE_NO_PROOF -> overdue++;
                case PENDING_BEFORE_DUE -> pending++;
                case UNKNOWN_TIME_OR_EVIDENCE -> unknown++;
            }
        }
        return new Snapshot(pass, late, overdue, pending, unknown);
    }

    static Instant t(String iso) {
        return iso == null ? null
            : OffsetDateTime.parse(iso).toInstant();
    }

    static Delivery d(
            String id, String date,
            String due, String completed, String recorded) {
        return new Delivery(
            id, LocalDate.parse(date),
            t(due), t(completed), t(recorded)
        );
    }

    public static void main(String[] args) {
        List<Delivery> all = List.of(
            d("A01", "2026-11-05", "2026-11-05T10:00:00+07:00",
              "2026-11-05T09:57:00+07:00", "2026-11-05T09:58:00+07:00"),
            d("A02", "2026-11-05", "2026-11-05T10:00:00+07:00",
              "2026-11-05T10:00:00+07:00", "2026-11-05T10:01:00+07:00"),
            d("A03", "2026-11-05", "2026-11-05T10:00:00+07:00",
              "2026-11-05T10:04:00+07:00", "2026-11-05T10:05:00+07:00"),
            d("A04", "2026-11-05", "2026-11-05T10:00:00+07:00",
              "2026-11-05T10:07:00+07:00", "2026-11-05T10:08:00+07:00"),

            d("B01", "2026-11-06", "2026-11-06T10:00:00+07:00",
              "2026-11-06T09:55:00+07:00", "2026-11-06T09:56:00+07:00"),
            d("B02", "2026-11-06", "2026-11-06T10:00:00+07:00",
              "2026-11-06T09:59:00+07:00", "2026-11-06T10:00:00+07:00"),
            d("B03", "2026-11-06", "2026-11-06T10:00:00+07:00",
              "2026-11-06T09:58:00+07:00", "2026-11-06T10:20:00+07:00"),
            d("B04", "2026-11-06", "2026-11-06T10:00:00+07:00",
              "2026-11-06T10:05:00+07:00", "2026-11-06T10:06:00+07:00"),

            d("C01", "2026-11-07", "2026-11-07T10:00:00+07:00",
              "2026-11-07T09:56:00+07:00", "2026-11-07T09:57:00+07:00"),
            d("C02", "2026-11-07", "2026-11-07T10:00:00+07:00",
              "2026-11-07T09:59:00+07:00", "2026-11-07T10:00:00+07:00"),
            d("C03", "2026-11-07", "2026-11-07T10:00:00+07:00",
              "2026-11-07T10:03:00+07:00", "2026-11-07T10:04:00+07:00"),
            d("C04", "2026-11-07", "2026-11-07T10:00:00+07:00",
              null, null)
        );

        Snapshot r05 = snapshot(all, LocalDate.parse("2026-11-05"),
            t("2026-11-05T10:30:00+07:00"));
        Snapshot r06Early = snapshot(all, LocalDate.parse("2026-11-06"),
            t("2026-11-06T10:10:00+07:00"));
        Snapshot r06Final = snapshot(all, LocalDate.parse("2026-11-06"),
            t("2026-11-06T10:30:00+07:00"));
        Snapshot r07 = snapshot(all, LocalDate.parse("2026-11-07"),
            t("2026-11-07T10:30:00+07:00"));

        if (!r05.equals(new Snapshot(2, 2, 0, 0, 0))
                || !r06Early.equals(new Snapshot(2, 1, 1, 0, 0))
                || !r06Final.equals(new Snapshot(3, 1, 0, 0, 0))
                || !r07.equals(new Snapshot(2, 1, 1, 0, 0))) {
            throw new AssertionError("Mismatched snapshot results");
        }

        System.out.println("R05-F=" + r05.strictPassPercent());
        System.out.println("R06-E=" + r06Early.strictPassPercent());
        System.out.println("R06-F=" + r06Final.strictPassPercent());
        System.out.println("R07-P=" + r07.strictPassPercent());
    }
}
~~~

Expected output:

~~~text
R05-F=Optional[50.00]
R06-E=Optional[50.00]
R06-F=Optional[75.00]
R07-P=Optional[50.00]
~~~

**Code limitations:** the program assumes one verified proof version per `delivery_id` and a complete expected-source list. In production, add **append-only corrections, source versions, success states, attempts, duplicates/retries, clock skew, and proof histories**. Never treat an unverified “success” flag self-reported by an untrusted source as completion proof.

Note: if a run runs before deadline, `snapshot()` can already record early PASS items while **`dueCount()` excludes `PENDING_BEFORE_DUE`**. To aggregate strictly over due obligations, combine deadline catalogs with cutoff points rather than grabbing all expected rows for a date.

## 7. Tracking Trends Without Creating False Improvements

### 7.1. Use the Proper Due Period

If a batch due on 05/11 finishes past midnight on 06/11, it still belongs to the **05/11 due cohort** for SLA scoring. `GROUP BY completion_date` answers “how much volume completed on which day?”, not “did that day’s obligations meet their deadlines?”.

### 7.2. Distinguish Trends from Revisions

Runs R06-E (50%) and R06-F (75%) measure **the exact same four tasks**. They are two views of the same period caused by B03’s proof arriving late. When computing daily trends, select only **the effective result** per publication rules and keep prior runs for audit.

Never sum R06-E and R06-F into **5 PASS/8**. Nor interpret the 50% → 75% shift between 10:10 and 10:30 as “business SLA improved over those 20 minutes.”

### 7.3. Averaging Rates Requires Proper Weighting

~~~text
Day X: 9/10 on time = 90%
Day Y: 1/2 on time  = 50%

Unweighted average of the two days = 70%
Rate across all 12 obligations = (9+1)/(10+2)
                               = 10/12 ≈ 83.33%
~~~

**70%** can measure **average daily rate** if that is the analytical goal. If the goal is the on-time rate across **all 12 obligations**, the right answer is **83.33%**.

### 7.4. A Data Point May Still Be Incomplete

Day 07/11 has R07-P = 50% with **one overdue task lacking proof**. On dashboards, label **PROVISIONAL, expected_count, confirmed_late, and overdue_no_proof** explicitly. Never present it as FINAL alongside 05/11 and 06/11.

When late arrivals or audit findings shift metrics, publish a **revision** rather than deleting history.

## 8. Companion Metrics to Monitor in Parallel

| Metric | Numerator, Denominator, or Unit | Purpose |
|---|---|---|
| **Verified on-time rate** | PASS / due obligations | Trend of proven SLA adherence |
| **Confirmed late rate** | Confirmed late tasks / due obligations | Separates actual slow processing from missing proof |
| **Overdue without proof rate** | Overdue tasks lacking proof / due obligations | Measures backlogs or proof-sync delays |
| **Evidence visibility lag** | `recorded_at − completed_at` | Isolates result transport and ingestion lag |
| **Current overdue age** | `as_of − due_at` for unverified overdue tasks | Prioritizes oldest stuck obligations |
| **Confirmed lateness** | `completed_at − due_at` when late | Measures true minutes/hours late |
| **P50/P95 completion lateness** | Lateness percentiles over chosen cohort | Surfaces long tails; prevents averages masking failures |
| **Time to detect / recover** | Breach time to alert / to resolution | Measures incident response effectiveness |
| **Missing run / stale metric store** | Periods lacking snapshots or updates | Catches silent monitoring failures |
| **Revision frequency** | Periods amended, reasons, delta size | Tracks proof stability and close maturity |

**P95 percentiles require explicit samples.** Counting only finished tasks excludes pending/stuck items, yielding overly optimistic percentiles. Track **age of overdue backlog** separately, and for advanced analysis consider handling unfinished durations (*right-censoring*).

### 8.1. Track Volume and Coverage Simultaneously

A system expecting 100 tasks that receives only 60 on-time proofs could show **60/60 = 100%** over received items. That is no proof that all 100 obligations passed. Dashboards should display **expected, completed, on-time, confirmed-late, overdue-no-proof, unknown, and quarantined**.

If a source or channel stops sending altogether, rates over arrived rows remain spotless. Use an **independent source registry/manifest**, not just target tables.

### 8.2. Seasonality and Period Comparability

To compare periods fairly, keep **grain, scope, rule version, cutoff time, timezone, and SLA** constant. When definitions shift, mark a **series break** or recompute consistently if data permits and governance approves.

Slice further by channel/source, weekday, book-close periods, backlog volume, compute capacity, and retry errors. A drop from 90% to 80% may stem from higher volume, adding a harder new source, or tighter deadlines—rarely one single factor.

## 9. Alerting Rules and Operational Response

| Signal | Possible Cause | Action |
|---|---|---|
| **FAIL_COMPLETED_LATE** rises | Overloaded workers, slow dependencies, queue backlog | Decompose stage durations, tune and scale capacity |
| **OVERDUE_NO_PROOF** rises | Job didn’t run, connector failed to send, ledger sync lag | Reconcile manifest and source of truth; inspect pipeline |
| Sudden spike after backfill | Historical proofs backfilled | Label as revision; do not interpret as sudden speed boost |
| Channel disappears from report | Missing scope, connector, or partition | Check channel registry and expected inputs |
| Completion timestamps cluster on batch time | Stamping `completed_at` from write time instead of real finish | Inspect original events; fix timestamp rule |
| Multiple batches share `event_id` | Non-idempotent retries/replays | Separate attempts from tasks; avoid inflating denominator |
| No new runs while dashboard shows old data | Monitoring stalled or metric store stale | Alert on missing runs and metric freshness |
| SLA rules edited without versions | History re-evaluated under new thresholds | Lock definitions, version rules, keep audit trails |

### 9.1. Quarantine Does Not Mean Deleting From Metrics

Records with bad timestamps or unverified proofs may be kept out of business-serving tables, yet must leave a footprint in **`expected_count`** and error reports. Dropping bad rows before computing metrics shrinks the denominator and inflates compliance rates.

Retain:

- Obligation key and `event_id`; source, channel, due period.
- Applied deadline and `rule_version`.
- Raw evidence, `completed_at`, `recorded_at`, receipt timestamp, pipeline version.
- Error code, root cause, and investigation status.
- Assignee, fix timestamp, and approved proof.
- Before/after correction run results and revision links.

### 9.2. From Alert to Controlled Recovery

~~~mermaid
flowchart TD
    A["Obligation ledger / deadlines"] --> B["Compare expected against completion proof"]
    B --> C["Evaluate as-of snapshot"]
    C --> D{"PASS / FAIL / UNKNOWN?"}
    D -->|PASS| E["Publish if criteria met"]
    D -->|FAIL| F["Alert on slow stage"]
    D -->|UNKNOWN| G["Investigate missing proof"]
    F --> H["Recover / fix / replay"]
    G --> H
    H --> I["Create new run for same cohort"]
    I --> J["Preserve revision history"]
    J --> C
~~~

Distinguish **finished on time with delayed proof**, **genuinely unfinished**, **lost events**, **clock skew**, **time-unit bugs**, and **wrong deadline rules**. Never overwrite `completed_at` with `recorded_at` just to quiet alerts.

### 9.3. Retry Handling and Watermarks

A batch may emit multiple events, yet the metric grain is **`delivery_id`**. Identify the **first approved successful completion**, not the last attempt or replay timestamp. Retries with identical `event_id` must be idempotent. Differing payloads under the same `event_id` signal a **conflict** whose evidence must be preserved.

Watermarks indicate event-time progress and when windows may close, yet **watermarks do not prove the expected source list is complete**. Independent manifests or business ledgers are needed to catch batches that never entered the pipeline.

## 10. Persisting History to Reproduce Dashboards and Amendments

A minimal historical store needs three layers:

**(1) Obligation ledger:** `delivery_id`, `due_date`, `due_at`, scope, SLA version, business calendar, expected source, obligation creation time, and approved exceptions.

**(2) Evidence log:** `completed_at`, `recorded_at`, `evidence_id`, event status, `attempt_id`, source version, pipeline version, correction/supersedes, and audit trail. Never delete old proof when receiving amendments.

**(3) Run results:** `run_id`, cohort, `as_of`, `publication_state`, P/F/UNKNOWN, pending, `expected_count`, source snapshot, rule version, rates, amendment reason, and publication time.

Minimum rules:

1. **Never overwrite counts of a published run** when recomputing the same period.
2. **Create a new run**, linking supersedes/revision and change reason.
3. **Never use proofs recorded after `as_of`** when reproducing an older run.
4. **Never substitute a PROVISIONAL run for FINAL** when consumers demand official numbers.
5. **Never sum duplicate runs of the same cohort** into period totals.
6. **Never drop expected source counts**, even for groups emitting zero records.
7. **Never assume success** when the metric store lacks new runs; monitor the monitoring system itself.

FINAL results should only publish when closing criteria pass: full expected sources, trusted timestamps, right rule version, policy-handled exceptions, and full provenance. Post-FINAL proof corrections must emit a **revision** rather than silently patching historical screens.

## 11. Case-Study Exercises

### Exercise 1 — Separating Two SLAs

A batch is due at 10:00, actually finished at 09:58, yet its proof became queryable only at 10:20. Evaluate the completion SLA before 10:00 and the proof-delivery SLA before 10:05. Must both verdicts agree?

### Exercise 2 — Comparing Two Evaluations on the Same Day

Using Section 4’s dataset, what statuses does B03 hold in R06-E at 10:10 and R06-F at 10:30? Does the difference prove operations processed tasks faster during those 20 minutes?

### Exercise 3 — Cohort-Based Rates

Using all 12 tasks from the example:

1. Compute P/F/`OVERDUE_NO_PROOF` for all four runs.
2. Compute strict pass rate and verified-only rate for R06-E and R07-P.
3. Compare R05-F against R06-F; compute the percentage-point change.
4. Explain why R06-E and R06-F cannot be combined into 8 obligations.

### Exercise 4 — Metrics with Incomplete Proof

A day has 100 due obligations; 80 have proof of on-time completion, 10 are confirmed late, and 10 are overdue without proof. Compute strict pass rate, confirmed late rate, overdue-no-proof rate, and verified-only pass rate.

### Exercise 5 — Weighted Aggregation

Day X has 9/10 on time; Day Y has 1/2 on time. Compute the combined rate across all 12 obligations and compare against the unweighted average of the two daily rates.

### Exercise 6 — Late Proof After FINAL Publication

An initial FINAL run reported 80% on time. After backfill, 5 obligations that previously lacked proof are proven to have finished before deadline. How will you store the amendment, notify consumers, and reconcile against the source? Should the old run be deleted?

### Exercise 7 — Designing Metrics for a Real Pipeline

Propose three metrics: **COMPLETED_BY_DEADLINE**, **EVIDENCE_VISIBLE_WITHIN_5_MIN**, and **OVERDUE_NO_PROOF**. For each, state grain, expected source, deadline, P/F/UNKNOWN, pending handling, rule version, threshold, and owner.

### Exercise 8 — Completions Crossing Into the Next Day

A batch due 23:59 on 05/11 finishes at 00:10 on 06/11. Which day should it belong to for due-cohort SLA tracking? If a dashboard tracks processed volume instead, which date applies? Why are explicit timezones and business calendars required?

### Suggested Answers

1. **PASS** for completion SLA (09:58 before 10:00); **FAIL** for proof SLA before 10:05 (recorded 10:20). The two metrics protect two distinct requirements.
2. R06-E: **OVERDUE_NO_PROOF**; R06-F: **PASS_ON_TIME**. Actual completion time never changed; proof simply became visible late.
3. R05-F **2/2/0**; R06-E **2/1/1**; R06-F **3/1/0**; R07-P **2/1/1** (P/F/overdue without proof). Strict rate for R06-E/R07-P is **2/4 = 50%**; verified-only is **2/3 ≈ 66.67%**. R06-F vs. R05-F improved **+25 percentage points**. Both R06 runs are **two observations of the exact same four tasks**, not eight distinct tasks.
4. Strict **80%**, late **10%**, overdue-no-proof **10%**, verified-only **80/90 ≈ 88.89%**. You cannot claim 20% finished late because 10% lack proof.
5. Overall task rate **10/12 ≈ 83.33%**, two-day average **(90%+50%)/2 = 70%**. They answer two different questions.
6. Create a **new revision run**, retain the old run, link root cause, `completed_at`/`recorded_at`, source, rule version, before/after P/F/Q, publish time, and approver. Never claim operational speed improved if it is merely backfilled proof for an old period.
7. Derive obligations from source outbox/manifest, true completion times from completion ledger, and proof availability from reporting ledger. Metrics and SLAs for each layer must remain **distinct**, versioned, with indeterminate states and revision history.
8. Measure SLA under the **05/11 due cohort**, recording late completion; measure processing volume by **06/11 completion date**. Timezone/DST and business-calendar rules must be defined upfront.

## 12. Checklist Before Publishing Timeliness History Series

- [ ] Defined **consumer, decision, grain, expected source, and scope**.
- [ ] Approved **`due_at`, `due_date`, SLA version, timezone, business calendar, and exceptions**.
- [ ] Separated **`event_at`, `completed_at`, `recorded_at`, `evaluated_at`/`as_of`, and `published_at`**.
- [ ] Avoided mixing **completion SLA** with **proof-delivery SLA**.
- [ ] Classified **PASS, completed late, overdue without proof, pending before due, and UNKNOWN** separately.
- [ ] Retained **numerator, denominator, P/F/Q, expected volume, pending volume, and source coverage**.
- [ ] Selected **cohorts by deadline**, not merely by completion date.
- [ ] Preserved ability to reconstruct **what the dashboard knew at `as_of`**, without future leakage.
- [ ] Retained multiple evaluations of the same period and **revision/supersedes** links across late proof/backfills.
- [ ] Prevented double-counting the same obligation from **retries, replays, or multiple runs of the same cohort**.
- [ ] Tracked **trends by version, period maturity, and segment**, not just system-wide percentages.
- [ ] Set up **alerts for missing runs, stale watermarks, overdue backlogs, and proof visibility lag**.
- [ ] Assigned **owner, severity, recovery schedules, quarantine rules, and audit trails**.
- [ ] Confirmed timeliness does not prove data is **complete, valid, accurate, consistent, or unique**.

**Conclusion:** Tracking deadline adherence over operational history requires persisting **obligations due, deadlines, true completion times, proof-recording times, and versioned evaluation runs**. By separating business delays from monitoring-data delays—while preserving exact cohorts, denominators, and as-of histories—DATA_QUALITY teams can analyze SLA trends fairly, alert on true root causes, and support trustworthy business decisions.
