# Monitoring Volume Drift and Missingness Drift

## Lesson Objectives

In the **DATA_QUALITY** module, data quality is not evaluated solely by whether a column matches a format or whether an ETL job finishes without error. To ensure data is **complete, valid, accurate, consistent, unique, and timely**, operations teams must also track how **actual received volume** and **missing-field rates** change across days, sources, partitions, and business groups.

This lesson belongs to the **Distribution and Drift** chapter, covering **Monitoring Volume Drift and Missingness Drift**. Two distinct situations must be separated:

- **Volume drift:** record counts drop or spike abnormally compared to manifests, schedules, or historical distributions.
- **Missingness drift:** the rate of missing values in a field or set of fields changes, even when record counts remain unchanged.

A pipeline may receive all 1,000 orders yet suddenly have 40 orders missing `customer_id` instead of ~20; another pipeline may show zero NULLs simply because **155 orders have not arrived yet**. Neither can be assessed merely from "the SQL query succeeded".

After this lesson, learners will be able to:

1. Distinguish **raw row count**, **unique event count**, **manifest expected count**, **valid row count**, and **quarantined record count**.
2. Compute missingness rates using the **right denominator**, context, observation timestamp, and NULL/blank-string policies.
3. Build baselines by source, partition, and business group; compare changes in **percentage points**, ratios, and absolute counts.
4. Avoid wrong conclusions when data arrives **late, duplicates on retry, lacks a manifest, shifts group composition, or is not yet finalized**.
5. Use **PostgreSQL** and **Java 17+** to practice on a reproducible dataset.
6. Set up alerts, quality gates, error handling, replay, and pipeline recovery tracking.

## 1. Two distinct types of drift

### 1.1. Volume drift

Suppose yesterday's report expects 1,000 WEB events per the manifest, but at 08:00 only **845 unique event IDs** exist. This indicates **155 missing events** at the observation time, which is not yet enough to conclude those events are permanently lost. The producer may not have finalized, there may be ingestion backlog, a partition error, or data arriving later.

Formulas at the same event grain and partition:

\[
\text{coverage}
=\frac{\text{received distinct eligible events}}
       {\text{expected distinct events}}.
\]

\[
\text{missing event count}
=\max(0,\ \text{expected}-\text{received distinct}).
\]

When expected is **0 and confirmed by the source**, classify it separately as **CONFIRMED_EMPTY** rather than dividing 0/0 and reporting 100%. When no manifest exists, do not assume `expected=0` or use yesterday's count as proof of today's expectation.

### 1.2. Missingness drift

Over the set of **actually observed unique records**:

\[
\text{missing\_rate}(f)
=\frac{\#\{\text{records where field }f\text{ is missing}\}}
       {\#\{\text{records eligible to be checked for }f\}}.
\]

For example:

- WEB baseline: **63/3,150 = 2.00%** of records missing `customer_id`.
- Current WEB at 08:00: **42/845 ≈ 4.97%**.
- Current WEB after full arrival at 09:30: **42/1,000 = 4.20%**.

Thus, **the count of missing-value records stayed constant (42)**, while **the rate dropped from 4.97% to 4.20%** because the denominator grew as late data arrived. An early rate does not necessarily represent the end-of-period distribution.

**Both issues must be tracked concurrently:** a source can reach 100% coverage while missing-rate drift still warrants an alert; conversely, a low missing rate does not prove the source sent all expected events.

### 1.3. Counts must have explicit grain

| Metric name | Grain and meaning | Risk if conflated |
| --- | --- | --- |
| `raw_rows` | Physical rows received in ingestion/staging. | Retries artificially inflate volume. |
| `distinct_events` | Unique event IDs after retry and version checks. | If IDs are NULL, grouping all NULLs breaks dedupe. |
| `distinct_business_objects` | Orders/customers/profiles by business key and current version. | One order can have multiple valid CDC events. |
| `expected_events` | Event count finalized by the source on a trusted manifest. | Missing manifest does not mean expected = 0. |
| `accepted_rows` | Records passing rules before publishing. | Counting only accepted rows hides quarantine. |
| `quarantined_rows` | Records held with reason codes. | Must not be treated as never sent. |
| `eligible_rows_for_field` | Records expected to have a value for the given field. | States where a field is inapplicable get falsely flagged as missing. |
| `observed_at / as_of` | Point in time defining what the system knows. | Retroactive runs can accidentally leak future arrivals. |

**Key detail:** `COUNT(*)`, `COUNT(event_id)`, and `COUNT(DISTINCT event_id)` are **not equivalent**. In SQL, `COUNT(column)` skips NULLs while `COUNT(*)` does not. Deduplicating raw CDC without understanding grain can erroneously collapse a valid update event into a prior version.

## 2. Define the measurement contract before drawing charts

At minimum, a **data-quality monitoring contract** should specify:

| Attribute | Example | What to clarify |
| --- | --- | --- |
| `dataset / feed` | WEB, STORE, PARTNER | Which groups are required sources? |
| `business_date` | 2026-12-09 | Event business date, not ingest date. |
| `tenant / country / channel` | A / VN / RETAIL | Do thresholds apply to the same segment? |
| `grain` | One unique `event_id` | How are retries deduplicated? |
| `expected_count_source` | Producer-confirmed manifest | Who issues it, when, and which ID/version? |
| `as_of` | 08:00 and 09:30 Vietnam time | At what checkpoint is the dataset observed? |
| `readiness_deadline` | 08:15 Vietnam time | By when must data be complete for consumers? |
| `missing_policy` | NULL and whitespace-only strings | Which placeholders truly count as missing? |
| `eligible_scope` | Records in states requiring `customer_id` | Do not divide by NOT_APPLICABLE states. |
| `baseline_window` | Three illustrative days before current | Does the baseline have enough data, matching grain, and policy? |
| `normalization/rule_version` | `customer-required-v1` | Did evaluation rules change during the period? |
| `severity / owner` | WARN/HOLD/BLOCK; producer or on-call | Who acts when drift breaches thresholds? |

In real systems, **three days** is usually too short to infer a stable distribution; the exercise uses three days so calculations can be verified by hand. Production should consider **multiple comparable cycles**, weekdays, weekends, holidays, campaigns, seasonality, and source changes.

### 2.1. "Missing" must be defined by contract

| Source value | Counts as missing? | Correct handling |
| --- | --- | --- |
| SQL `NULL` | Usually missing if field is required. | Count within the eligible set. |
| String `''` or `'   '` | Can be missing for text fields. | `NULLIF(BTRIM(value),'') IS NULL`. |
| `'N/A'`, `'UNKNOWN'`, `'-'` | Depends on source contract. | Map to NULL only when confirmed by the owner. |
| `0` | Can be a valid quantity or flag value. | Never convert 0 to NULL automatically. |
| `false` | Valid boolean value. | Never treat false as missing. |
| Absent source record | **Missing event**, not a NULL on a received record. | Reconcile against manifest/IDs. |
| Field inapplicable to business state | `NOT_APPLICABLE`. | Do not count as completeness failure; record reason. |
| Field masked by access policy | Not necessarily missing at source. | Separate masked/redacted from source NULL. |

A `null_rate=0%` can be misleading if a producer replaces NULLs with the string `UNKNOWN`. Therefore, monitoring should track **placeholder distributions** and schema/normalization metadata alongside NULL rates.

### 2.2. Denominators and conditional rates

For instance, a platform has 1,000 orders, of which 200 `GUEST` orders are permitted to omit an account:

- The 200 `GUEST` rows are not automatically `customer_id` errors.
- The denominator for checking mandatory `customer_id` is the **remaining 800 orders**.
- If 40 of those 800 eligible orders lack an ID, the missing rate is **40/800 = 5%**, **not 40/1,000 = 4%**.

The practice exercise in Section 5 **assumes all events require `customer_id` and `region_code`** to simplify cross-source comparison. In real workflows, encode optional cases precisely and do not apply identical obligations to every event type.

## 3. Types of volume/missingness drift to distinguish

| Symptom | Possible cause | Additional evidence |
| --- | --- | --- |
| `raw_rows` rises while `distinct_events` does not | Retries or duplicated events. | Event ID, payload fingerprint, producer offset. |
| `distinct_events < expected_events` | Missing partition, ingest backlog, unfinalized producer. | Manifest, watermark, source event IDs, lag. |
| `distinct_events > expected_events` | Stale manifest, out-of-scope data leaked in, un-deduped business events. | Manifest version, partition key, business key. |
| Counts complete but `customer_id` missing-rate rises | Producer schema change, mapping bug, more guest transactions. | Field presence, schema version, status shares. |
| Total missing-rate rises while each feed stays flat | **Source composition change (mix shift)**. | Record share per feed/segment. |
| Missing rate drops while volume drops sharply | Missing-field records may simply not have arrived. | Coverage, cohort breakdown, missing events. |
| Baseline shifts right after deploy | Extraction or NULL normalization rules changed. | Rule version, release timeline. |
| A feed lacks a manifest | Cannot prove expected count. | Contract/schedule and source-finalization. |
| Baseline diverges on weekends | Seasonality, different business calendar. | Compare same day of week/calendar or manifest. |
| Missing-rate breaches at 08:00 but clears by 09:30 | Record cohorts arrive unevenly. | As-of snapshots, ingestion waves. |

**Do not conclude "drift = bad data".** Drift is a **change requiring explanation**. A successful campaign, geographic expansion, or new mandatory field policy can validly alter distributions. Even when the cause is valid, consumers still need to know whether counts/rates reflect the **intended scope**.

## 4. Choosing baselines and alert thresholds

### 4.1. Against manifest vs. against history: two different questions

**Manifest coverage**:

\[
C_t=\frac{N_{\text{distinct},t}}{N_{\text{expected},t}}.
\]

This asks: **is the period complete according to the finalized source?**

**Historical volume deviation**:

\[
\Delta_{\mathrm{volume},t}
=\frac{N_{\text{distinct},t}-B_t}{B_t}\times100\%,
\]

where \(B_t\) is the baseline volume for the same scope, business calendar, and grain. This asks: **how much does volume differ from normal?**

Suppose WEB has an expected manifest of **1,000** on a day when historical average volume is **1,050**:

- At 08:00 with 845 unique events: coverage is **84.5%**; down **155/1,000 = 15.5%** vs. expected.
- Compared to baseline 1,050, volume deviation is \((845-1,050)/1,050 \approx -19.52\%\).
- At 09:30 with all 1,000 received: coverage is **100%**; historical deviation remains **−4.76%** vs. 1,050.

**Conclusion:** baseline comparison never replaces a manifest. Seeing 1,000 vs. an average of 1,050 does not mean 50 events were lost if the manifest confirms **only 1,000 occurred in this period**.

### 4.2. Pooled numerator/denominator baseline missing-rate

For each feed, suppose the baseline has three finalized days:

\[
p_{\mathrm{base}}
=\frac{\sum_{d\in B} M_d}{\sum_{d\in B} N_d},
\]

where \(M_d\) is the count of rows missing the field and \(N_d\) is the count of canonical eligible rows. Current rate is \(p_t=M_t/N_t\).

Two ways to express change:

\[
\Delta_{\mathrm{pp}}=100(p_t-p_{\mathrm{base}})
\quad \text{(percentage points)}
\]

\[
\text{rate ratio}=\frac{p_t}{p_{\mathrm{base}}}
\quad (p_{\mathrm{base}}>0).
\]

Example: WEB moving from 2.0% to 4.2%:

- **Up 2.2 percentage points (pp)**.
- **2.1 times** the baseline rate.
- Do not write "up 2.2%" when you mean up **2.2 percentage points**.

If baseline is 0, rate ratio is **undefined**. Use percentage-point difference alongside absolute counts, or a dedicated policy for newly emerging defects, instead of dividing by 0.

### 4.3. Quality thresholds must incorporate scale

An illustrative monitoring policy:

- Conclude drift only for groups with at least **200** canonical eligible records and enough baseline periods.
- Warn if current missing-rate is **more than 1 percentage point above baseline**.
- Simultaneously alert on counts if coverage is below **95%** near the deadline.
- Once past the deadline without all required sources, record a **timeliness breach**.
- Alert more strictly when mandatory identifier fields are missing, regardless of total record count.

These thresholds are **synthetic teaching examples**. In production, select thresholds based on consumer risk, volume, seasonality, natural variance, and false-alert cost. In low-volume groups, rates can jump due to 1–2 rows; use minimum sample sizes, confidence intervals, or appropriate models where justified.

### 4.4. Avoiding the composition shift (mix shift) trap

Suppose two groups have stable missing-rates:

| Group | Constant missing-rate | Old period share | New period share |
| --- | ---: | ---: | ---: |
| WEB | 2% | 90% | 50% |
| PARTNER | 10% | 10% | 50% |
| **Total** | | **2.8%** | **6.0%** |

The overall rate rises from **2.8% to 6%** even though the rate within **both groups did not increase**. This is an example of a **composition effect**, not evidence that any producer degraded field quality.

Therefore, monitor **by feed/tenant/channel/schema version** and track **denominator composition**, not just a single global dashboard. A global report remains useful, provided it separates changes driven by **within-group rates** from changes driven by **group shares**.

## 5. PostgreSQL practice: three sources, four days, two checkpoints

The synthetic dataset has **WEB**, **STORE**, and **PARTNER**; days `2026-12-06` through `2026-12-08` serve as baseline, and `2026-12-09` is the current period. Evaluated at:

- **08:00 on 2026-12-10, Vietnam time** = `2026-12-10 01:00 UTC`.
- **09:30 on 2026-12-10, Vietnam time** = `2026-12-10 02:30 UTC`.

Contractual count deadline is **08:15 Vietnam time** = `2026-12-10 01:15 UTC`. This is solely a synthetic deadline for the current period.

**Injected scenario:**

- Current WEB has **845 unique events** at 08:00 and **155 late events arriving at 09:05**; by 09:30 it has **1,000 unique events**.
- WEB has **5 retry rows** sharing event ID and payload; raw count can exceed unique count.
- WEB has **42 events missing customer_id**, all within the 845 early events; all 155 late events include customer_id.
- STORE has all **400 events**; missing-rate is relatively stable.
- PARTNER has **200 events** but **no current manifest**, so coverage cannot be concluded.
- All three baseline days have manifests and complete scope.

Data is generated via SQL for reproducibility and **does not reflect real operations**. Execute the following blocks sequentially in **PostgreSQL within the same session**.

### 5.1. Required feeds and fixture generation specs

~~~sql
CREATE TEMP TABLE required_feeds (
    feed text PRIMARY KEY
);

INSERT INTO required_feeds VALUES ('WEB'), ('STORE'), ('PARTNER');

-- Fixture generator table, NOT a production source manifest.
CREATE TEMP TABLE fixture_specs (
    business_date date NOT NULL,
    feed text NOT NULL REFERENCES required_feeds(feed),
    early_unique_events integer NOT NULL CHECK (early_unique_events >= 0),
    late_unique_events integer NOT NULL CHECK (late_unique_events >= 0),
    missing_customer integer NOT NULL CHECK (missing_customer >= 0),
    missing_region integer NOT NULL CHECK (missing_region >= 0),
    PRIMARY KEY (business_date, feed),
    CHECK (missing_customer <= early_unique_events),
    CHECK (missing_region <= early_unique_events)
);

INSERT INTO fixture_specs VALUES
    ('2026-12-06','WEB',     1000,  0,20,50),
    ('2026-12-06','STORE',    400,  0, 8, 4),
    ('2026-12-06','PARTNER',  200,  0,20,10),
    ('2026-12-07','WEB',     1050,  0,21,53),
    ('2026-12-07','STORE',    410,  0, 8, 4),
    ('2026-12-07','PARTNER',  210,  0,21,11),
    ('2026-12-08','WEB',     1100,  0,22,55),
    ('2026-12-08','STORE',    420,  0, 8, 4),
    ('2026-12-08','PARTNER',  220,  0,22,11),
    ('2026-12-09','WEB',      845,155,42,60),
    ('2026-12-09','STORE',    400,  0, 8, 4),
    ('2026-12-09','PARTNER',  200,  0,20,10);
~~~

**Note on synthetic benchmarks:** `fixture_specs` knows the generated event count upfront for **testing**. In production, the evaluator **must never use test-data config counts** or prior-day counts as a source manifest. A manifest must be independent producer-finalized evidence with lineage.

### 5.2. Expected manifests: PARTNER is missing one period

~~~sql
CREATE TEMP TABLE source_manifests (
    business_date date NOT NULL,
    feed text NOT NULL REFERENCES required_feeds(feed),
    expected_unique_events bigint NOT NULL
        CHECK (expected_unique_events >= 0),
    manifest_finalized_at timestamptz NOT NULL,
    manifest_version text NOT NULL,
    PRIMARY KEY (business_date, feed)
);

INSERT INTO source_manifests (
    business_date, feed, expected_unique_events,
    manifest_finalized_at, manifest_version
)
SELECT
    s.business_date,
    s.feed,
    s.early_unique_events + s.late_unique_events,
    (
        ((s.business_date + 1)::timestamp
            + INTERVAL '6 hours 30 minutes')
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) AS manifest_finalized_at,
    'demo-manifest-v1'
FROM fixture_specs s
WHERE NOT (
    s.business_date = DATE '2026-12-09'
    AND s.feed = 'PARTNER'
);

-- Only 11 manifests exist; PARTNER is absent for Dec 09.
SELECT COUNT(*) AS manifests FROM source_manifests;
~~~

On Dec 09, the **proven** expected total for **WEB + STORE** is **1,400**. Do not say the expected total across all **three feeds** is 1,400 or 1,600: PARTNER **has no manifest**.

A real source can emit `expected=0` for a **confirmed empty period**; that is completely different from **missing a manifest**.

### 5.3. Generating raw events and a retry batch

~~~sql
CREATE TEMP TABLE raw_order_events (
    raw_row_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    business_date date NOT NULL,
    feed text NOT NULL,
    event_id text NOT NULL,
    customer_id text,
    region_code text,
    ingested_at timestamptz NOT NULL
);

INSERT INTO raw_order_events (
    business_date, feed, event_id, customer_id,
    region_code, ingested_at
)
SELECT
    s.business_date,
    s.feed,
    s.feed || ':' || TO_CHAR(s.business_date, 'YYYYMMDD')
        || ':' || LPAD(n.seq::text, 5, '0'),
    CASE
        WHEN n.seq <= s.missing_customer THEN NULL
        ELSE 'C-' || LPAD(n.seq::text, 6, '0')
    END,
    CASE
        WHEN n.seq <= s.missing_region THEN NULL
        ELSE 'R-01'
    END,
    (
        ((s.business_date + 1)::timestamp +
            CASE
                WHEN s.business_date = DATE '2026-12-09'
                 AND s.feed = 'WEB'
                 AND n.seq > s.early_unique_events
                    THEN INTERVAL '9 hours 5 minutes'
                ELSE INTERVAL '6 hours 50 minutes'
            END)
        AT TIME ZONE 'Asia/Ho_Chi_Minh'
    ) AS ingested_at
FROM fixture_specs s
CROSS JOIN LATERAL GENERATE_SERIES(
    1, s.early_unique_events + s.late_unique_events
) AS n(seq);

-- Five WEB retries on Dec 09: identical ID and payload.
INSERT INTO raw_order_events (
    business_date, feed, event_id, customer_id,
    region_code, ingested_at
)
SELECT
    business_date, feed, event_id, customer_id, region_code,
    TIMESTAMPTZ '2026-12-10 07:20:00+07'
FROM raw_order_events
WHERE business_date = DATE '2026-12-09'
  AND feed = 'WEB'
  AND event_id IN (
      'WEB:20261209:00001', 'WEB:20261209:00002',
      'WEB:20261209:00003', 'WEB:20261209:00004',
      'WEB:20261209:00005'
  );

SELECT
    business_date, feed,
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT event_id) AS distinct_event_ids
FROM raw_order_events
WHERE business_date = DATE '2026-12-09'
GROUP BY business_date, feed
ORDER BY feed;
~~~

Looking at the **full final dataset**: WEB has **1,005 raw rows** but **1,000 event IDs**; STORE and PARTNER have 400 and 200 respectively. In the **as-of** query below, the 09:05 WEB events must be excluded when evaluating at 08:00.

**The fixture assumes complete event IDs without reuse and identical retry payloads.** In production, check for missing `event_id`s, duplicates with **conflicting payloads**, source versions, and CDC updates before deduplicating. Never use `ROW_NUMBER` to blindly pick one of two conflicting payloads and lose auditability.

### 5.4. Proper evaluation across two checkpoints

The query starts from **required feeds × defined dates**, not from the event table that might omit a source. It computes:

- Raw rows at the checkpoint.
- Unique events after dedupe at the checkpoint.
- Extra rows received due to retries.
- Events missing `customer_id`/`region_code` in the canonical set.
- Coverage against the manifest **published by the checkpoint**.
- Missing-rate over canonical events **actually observed**.

~~~sql
CREATE TEMP VIEW snapshot_quality AS
WITH checkpoints(as_of) AS (
    VALUES
        (TIMESTAMPTZ '2026-12-10 08:00:00+07'),
        (TIMESTAMPTZ '2026-12-10 09:30:00+07')
),
scope AS (
    SELECT
        p.as_of, d.business_date, f.feed
    FROM checkpoints p
    CROSS JOIN (
        VALUES
            (DATE '2026-12-06'),
            (DATE '2026-12-07'),
            (DATE '2026-12-08'),
            (DATE '2026-12-09')
    ) AS d(business_date)
    CROSS JOIN required_feeds f
),
ranked AS (
    SELECT
        p.as_of,
        e.business_date,
        e.feed,
        e.event_id,
        e.customer_id,
        e.region_code,
        ROW_NUMBER() OVER (
            PARTITION BY
                p.as_of, e.business_date, e.feed, e.event_id
            ORDER BY e.ingested_at, e.raw_row_id
        ) AS rn
    FROM checkpoints p
    JOIN raw_order_events e
      ON e.ingested_at <= p.as_of
),
profile AS (
    SELECT
        as_of, business_date, feed,
        COUNT(*) AS raw_rows,
        COUNT(*) FILTER (WHERE rn = 1) AS distinct_events,
        COUNT(*) FILTER (WHERE rn > 1) AS duplicate_rows,
        COUNT(*) FILTER (
            WHERE rn = 1
              AND NULLIF(BTRIM(customer_id), '') IS NULL
        ) AS missing_customer,
        COUNT(*) FILTER (
            WHERE rn = 1
              AND NULLIF(BTRIM(region_code), '') IS NULL
        ) AS missing_region
    FROM ranked
    GROUP BY as_of, business_date, feed
)
SELECT
    s.as_of,
    s.business_date,
    s.feed,
    m.expected_unique_events,
    m.manifest_version,
    COALESCE(p.raw_rows, 0) AS raw_rows,
    COALESCE(p.distinct_events, 0) AS distinct_events,
    COALESCE(p.duplicate_rows, 0) AS duplicate_rows,
    COALESCE(p.missing_customer, 0) AS missing_customer,
    COALESCE(p.missing_region, 0) AS missing_region,
    CASE
        WHEN m.expected_unique_events IS NULL
            THEN 'MISSING_MANIFEST'
        WHEN m.expected_unique_events = 0
          AND COALESCE(p.distinct_events, 0) = 0
            THEN 'CONFIRMED_EMPTY'
        WHEN COALESCE(p.distinct_events, 0)
             < m.expected_unique_events
            THEN 'UNDER_RECEIVED'
        WHEN COALESCE(p.distinct_events, 0)
             > m.expected_unique_events
            THEN 'OVER_RECEIVED'
        ELSE 'COMPLETE'
    END AS count_state,
    ROUND(
        100.0 * COALESCE(p.distinct_events, 0)
              / NULLIF(m.expected_unique_events, 0), 2
    ) AS manifest_coverage_pct,
    ROUND(
        100.0 * COALESCE(p.missing_customer, 0)
              / NULLIF(p.distinct_events, 0), 2
    ) AS customer_missing_pct,
    ROUND(
        100.0 * COALESCE(p.missing_region, 0)
              / NULLIF(p.distinct_events, 0), 2
    ) AS region_missing_pct
FROM scope s
LEFT JOIN source_manifests m
  ON m.business_date = s.business_date
 AND m.feed = s.feed
 AND m.manifest_finalized_at <= s.as_of
LEFT JOIN profile p
  ON p.as_of = s.as_of
 AND p.business_date = s.business_date
 AND p.feed = s.feed;
~~~

**Why `LEFT JOIN source_manifests`?** If a source lacks a manifest, it must appear as **MISSING_MANIFEST** rather than dropping out of the report. Likewise, a feed that sent **zero rows** must still have a row with `distinct_events=0` in scope.

**Why `NULLIF`?** Never report 0% missing when the denominator is 0. With zero canonical events, the field missing rate is **undefined**, not "no issues".

**Why `as_of` in the `ROW_NUMBER` partition?** To observe the exact set of events known at **each checkpoint**, preventing future events from leaking when re-running the query.

### 5.5. Per-source results for the current day

~~~sql
SELECT
    as_of,
    feed,
    expected_unique_events,
    raw_rows,
    distinct_events,
    duplicate_rows,
    missing_customer,
    customer_missing_pct,
    missing_region,
    region_missing_pct,
    manifest_coverage_pct,
    count_state
FROM snapshot_quality
WHERE business_date = DATE '2026-12-09'
ORDER BY as_of, feed;
~~~

| Feed | VN Time | Expected | Raw | Unique | Duplicate | Customer missing | Missing % | Coverage | Status |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| WEB | 08:00 | 1,000 | 850 | **845** | 5 | 42 | **4.97%** | **84.50%** | UNDER_RECEIVED |
| STORE | 08:00 | 400 | 400 | 400 | 0 | 8 | 2.00% | 100% | COMPLETE |
| PARTNER | 08:00 | **None** | 200 | 200 | 0 | 20 | 10.00% | **N/A** | MISSING_MANIFEST |
| WEB | 09:30 | 1,000 | 1,005 | **1,000** | 5 | 42 | **4.20%** | 100% | COMPLETE |
| STORE | 09:30 | 400 | 400 | 400 | 0 | 8 | 2.00% | 100% | COMPLETE |
| PARTNER | 09:30 | **None** | 200 | 200 | 0 | 20 | 10.00% | **N/A** | MISSING_MANIFEST |

**Key conclusions:**

- WEB recovered its **count** from 845 to 1,000, yet the final **customer_id missing rate remains elevated** vs. the 2% baseline.
- STORE is complete per its manifest and its missing-rate is near normal.
- PARTNER received 200 events but **lacks evidence of expected count**. Do not infer 100% coverage from "yesterday also had ~200".
- WEB's 5 raw duplicates **did not** inflate the canonical missing-rate denominator.
- At 08:00, WEB's 4.97% rate is only a **provisional snapshot** because data is still missing.

### 5.6. Computing baselines only from finalized periods

We use the 09:30 checkpoint to look back at the three prior days; in the fixture, all are complete and manifested.

~~~sql
CREATE TEMP VIEW customer_missing_baselines AS
SELECT
    feed,
    COUNT(*) AS baseline_days,
    SUM(distinct_events) AS baseline_distinct_events,
    SUM(missing_customer) AS baseline_missing_customer,
    ROUND(AVG(distinct_events)::numeric, 2)
        AS avg_daily_distinct_events,
    ROUND(
        100.0 * SUM(missing_customer)
              / NULLIF(SUM(distinct_events), 0), 4
    ) AS baseline_missing_pct
FROM snapshot_quality
WHERE business_date BETWEEN DATE '2026-12-06'
                        AND DATE '2026-12-08'
  AND as_of = TIMESTAMPTZ '2026-12-10 09:30:00+07'
  AND count_state = 'COMPLETE'
GROUP BY feed;

SELECT *
FROM customer_missing_baselines
ORDER BY feed;
~~~

| Feed | Baseline days | Distinct events | Missing customer_id | Baseline missing % | Mean daily count |
| --- | ---: | ---: | ---: | ---: | ---: |
| WEB | 3 | **3,150** | **63** | **2.0000%** | **1,050** |
| STORE | 3 | **1,230** | **24** | **1.9512%** | **410** |
| PARTNER | 3 | **630** | **63** | **10.0000%** | **210** |
| **All three groups** | | **5,010** | **150** | **150/5,010 ≈ 2.99%** | |

A trustworthy baseline must require **all expected periods** and verify they have **COMPLETE** status. The illustrative query uses `COUNT(*)`; in a real system, enforce **`baseline_days >= minimum_days`**, calendar equivalence, rule/schema version parity, and never include the current day in its own baseline to drift thresholds.

Do not take a simple average \((p_1+p_2+p_3)/3\) when days have different counts; **total missing / total eligible** preserves proper observation weights.

### 5.7. Measuring deltas in percentage points and counts

~~~sql
SELECT
    s.as_of,
    s.feed,
    s.distinct_events,
    s.missing_customer,
    s.customer_missing_pct,
    b.baseline_days,
    b.baseline_missing_pct,
    ROUND(
        100.0 * s.missing_customer
            / NULLIF(s.distinct_events, 0)
        - 100.0 * b.baseline_missing_customer
            / NULLIF(b.baseline_distinct_events, 0), 2
    ) AS missing_delta_pp,
    ROUND(
        100.0 * (s.distinct_events
            - b.avg_daily_distinct_events)
            / NULLIF(b.avg_daily_distinct_events, 0), 2
    ) AS count_delta_vs_mean_pct,
    CASE
        WHEN s.count_state = 'MISSING_MANIFEST'
            THEN 'HOLD_MANIFEST'
        WHEN s.distinct_events < 200 OR b.baseline_days < 3
            THEN 'INSUFFICIENT_SAMPLE'
        WHEN 100.0 * s.missing_customer
                 / NULLIF(s.distinct_events, 0)
             > 100.0 * b.baseline_missing_customer
                 / NULLIF(b.baseline_distinct_events, 0)
                 + 1.0
            THEN 'MISSING_RATE_DRIFT'
        ELSE 'MISSING_RATE_STABLE'
    END AS missingness_signal
FROM snapshot_quality s
JOIN customer_missing_baselines b USING (feed)
WHERE s.business_date = DATE '2026-12-09'
ORDER BY s.as_of, s.feed;
~~~

For WEB:

- 08:00: **4.97% − 2.00% ≈ +2.97 pp**, signaling **MISSING_RATE_DRIFT** provisionally because counts are incomplete.
- 09:30: **4.20% − 2.00% = +2.20 pp**, still **MISSING_RATE_DRIFT** even after counts are complete.
- Compared to baseline count 1,050: 845 is down ~**19.52%**; 1,000 is down only **4.76%**.

For STORE, current missing-rate is **2.00%** vs. baseline ~**1.95%**: a **+0.05 pp** delta, within the illustrative band. For PARTNER, the **10.00%** rate matches baseline, yet **still requires HOLD** because it lacks a manifest to verify coverage.

A missing-rate alert should always be presented alongside **`count_state`**; if source counts are incomplete, operators must see that this is **drift observed so far**, not the final end-of-period conclusion.

### 5.8. Aggregating totals within the proper manifest scope

~~~sql
SELECT
    as_of,
    SUM(distinct_events) AS all_observed_distinct_events,
    SUM(missing_customer) AS all_observed_missing_customer,
    ROUND(
        100.0 * SUM(missing_customer)
              / NULLIF(SUM(distinct_events), 0), 2
    ) AS observed_global_missing_pct,
    COUNT(*) FILTER (
        WHERE expected_unique_events IS NULL
    ) AS feeds_missing_manifest,
    SUM(expected_unique_events) FILTER (
        WHERE expected_unique_events IS NOT NULL
    ) AS known_manifest_expected,
    SUM(distinct_events) FILTER (
        WHERE expected_unique_events IS NOT NULL
    ) AS received_with_known_manifest,
    ROUND(
        100.0 * SUM(distinct_events) FILTER (
            WHERE expected_unique_events IS NOT NULL
        ) / NULLIF(
            SUM(expected_unique_events) FILTER (
                WHERE expected_unique_events IS NOT NULL
            ), 0
        ), 2
    ) AS coverage_on_manifested_feeds_pct
FROM snapshot_quality
WHERE business_date = DATE '2026-12-09'
GROUP BY as_of
ORDER BY as_of;
~~~

| At checkpoint | Total observed distinct | Total missing customer | Observed missing % | Feeds missing manifest | Known expected | Coverage on manifested feeds |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **08:00** | **1,445** | **70** | **4.84%** | **1** | **1,400** | **1,245/1,400 ≈ 88.93%** |
| **09:30** | **1,600** | **70** | **4.38%** | **1** | **1,400** | **1,400/1,400 = 100%** |

**Interpretation warning:** "100% on manifested feeds" at 09:30 is **not** coverage of the entire three-source data product. PARTNER still lacks a manifest. If a consumer requires all three sources, do not PASS the product simply because two feeds are complete.

The global rate dropped from 4.84% to 4.38% solely because **155 late WEB events arrived with populated customer_ids**. That does not erase the drift alert inside the WEB feed against its 2% baseline.

## 6. Tracking time: before deadline vs. past deadline

### 6.1. Why 08:00 and 09:30 must yield two different conclusions

Contractual count deadline is **08:15 Vietnam time**:

- **08:00:** WEB is incomplete, **15 minutes remaining**. Classify as **COUNT_AT_RISK / NOT_DUE**; send an early warning because 155 events are still missing.
- **08:15:** if count is still short, from this point onward it is **COUNT_MISSED_DEADLINE**.
- **09:05:** 155 events arrive; WEB count reaches 1,000 for the first time → **COUNT_RECOVERED_LATE**, **50 minutes** late.
- **09:30:** all WEB events are in the current snapshot, but **you must not erase the 08:15 breach history**.

Note: **count complete does not mean data product READY**. Data must still pass other rules (validity, accuracy, uniqueness, consistency, referential integrity) and be published to consumers. Therefore, name the state **COUNT_RECOVERED_LATE**, not `PRODUCT_READY`.

### 6.2. Computing the count-complete timestamp in the fixture

Assuming event IDs are not retracted, manifests are finalized, each event has a **first seen** timestamp, and no retroactive edits occur, the timestamp when **all unique events** became present is **MAX(first_seen)**.

~~~sql
WITH first_seen AS (
    SELECT
        business_date,
        feed,
        event_id,
        MIN(ingested_at) AS first_seen_at
    FROM raw_order_events
    GROUP BY business_date, feed, event_id
),
per_feed AS (
    SELECT
        business_date, feed,
        COUNT(*) AS final_unique_events,
        MAX(first_seen_at) AS last_first_seen_at
    FROM first_seen
    GROUP BY business_date, feed
)
SELECT
    p.feed,
    m.expected_unique_events,
    p.final_unique_events,
    p.last_first_seen_at,
    CASE
        WHEN m.expected_unique_events IS NULL
            THEN 'UNKNOWN_NO_MANIFEST'
        WHEN p.final_unique_events <> m.expected_unique_events
            THEN 'FINAL_COUNT_NOT_RECONCILED'
        WHEN p.last_first_seen_at
             <= TIMESTAMPTZ '2026-12-10 08:15:00+07'
            THEN 'ON_TIME_COUNT'
        ELSE 'COUNT_RECOVERED_LATE'
    END AS count_timeliness
FROM per_feed p
LEFT JOIN source_manifests m
  ON m.business_date = p.business_date
 AND m.feed = p.feed
WHERE p.business_date = DATE '2026-12-09'
ORDER BY p.feed;
~~~

WEB evaluates to **COUNT_RECOVERED_LATE** with `last_first_seen_at=2026-12-10 09:05:00+07`; STORE is **ON_TIME_COUNT**; PARTNER is **UNKNOWN_NO_MANIFEST**.

Limitations of this calculation: with versioned data, deletes/retractions, manifest revisions, or events lost/arriving after the check timestamp, a simple `MAX(ingested_at)` cannot prove readiness. Real systems require **watermarks, version/offsets, manifest finalization, and observed snapshot history**, never using final outcomes to rewrite past alert states.

### 6.3. Distinguishing timestamps

| Timestamp | Purpose |
| --- | --- |
| `event_at / business_date` | Assigns the event to the proper business date. |
| `source_committed_at` | When the source committed the change to emit CDC. |
| `ingested_at` | When the pipeline actually observed the event. |
| `manifest_finalized_at` | When the source confirmed expected count for the partition. |
| `as_of` | Fixed cutoff to evaluate what was known at that time. |
| `watermark / source_offset` | Event/source progress; does not prove completeness alone. |
| `readiness_deadline` | Deadline by which consumers need eligible data. |
| `published_at` | When the final snapshot actually became available to consumers. |

**Separate two axes:** volume/value drift is one type of signal; **timeliness outcome** reflects whether the deadline was met. A source can have full counts and no drift yet publish late; another source can arrive on time yet suffer a field missing-rate spike.

## 7. Java 17+: quality gate for volume and missing-rate

SQL handles batch profiling; Java 17 can evaluate aggregated metrics to drive operational decisions per contract. The example below uses the **standard library**, `BigDecimal` for **decimal precision** rate comparisons, and preserves count/timeliness status separately.

Illustrative policy:

- Minimum baseline of **3 days** and current sample of at least **200 events** before concluding drift.
- Missing-rate **more than 1 pp** above baseline → **WARN** once data is complete.
- Incomplete count before deadline → **HOLD**, after deadline → **BLOCK**.
- Missing manifest → **HOLD** because expected count is unknown, while timeliness must record if past deadline without proof of completeness.
- Raw duplicates present → **WARN** when canonical events are valid; never add duplicates to the denominator.
- Count complete but finished late → keep **COUNT_RECOVERED_LATE**.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;

public class VolumeMissingnessGate {
    enum Gate { PASS, WARN, HOLD, BLOCK }

    enum CountOutcome {
        ON_TIME_COUNT,
        COUNT_RECOVERED_LATE,
        NOT_DUE,
        COUNT_MISSED_DEADLINE,
        UNKNOWN_NO_MANIFEST,
        INVALID_EVIDENCE
    }

    record Profile(
        String feed,
        Long expectedEvents,
        long rawRows,
        long distinctEvents,
        long missingCustomer,
        int baselineDays,
        long baselineDistinctEvents,
        long baselineMissingCustomer,
        Instant firstCountCompleteAt,
        Instant asOf,
        Instant deadline
    ) {}

    record Result(
        Gate gate,
        CountOutcome countOutcome,
        BigDecimal missingRatePct,
        BigDecimal baselineMissingRatePct,
        String finding
    ) {}

    static final BigDecimal ONE_PP = new BigDecimal("0.01");

    static BigDecimal rate(long missing, long denominator) {
        if (denominator <= 0) return null;
        return BigDecimal.valueOf(missing).divide(
            BigDecimal.valueOf(denominator),
            8, RoundingMode.HALF_UP
        );
    }

    static BigDecimal pct(BigDecimal rate) {
        return rate == null ? null :
            rate.multiply(new BigDecimal("100"))
                .setScale(2, RoundingMode.HALF_UP);
    }

    static Result invalid() {
        return new Result(
            Gate.HOLD, CountOutcome.INVALID_EVIDENCE,
            null, null, "INCONSISTENT_PROFILE"
        );
    }

    static Result evaluate(Profile p) {
        if (p == null || p.feed() == null || p.feed().isBlank()
                || p.asOf() == null || p.deadline() == null
                || p.rawRows() < 0 || p.distinctEvents() < 0
                || p.missingCustomer() < 0
                || p.distinctEvents() > p.rawRows()
                || p.missingCustomer() > p.distinctEvents()
                || p.baselineDays() < 0
                || p.baselineDistinctEvents() < 0
                || p.baselineMissingCustomer() < 0
                || p.baselineMissingCustomer() > p.baselineDistinctEvents()
                || (p.expectedEvents() != null
                    && p.expectedEvents() < 0)
                || (p.firstCountCompleteAt() != null
                    && p.firstCountCompleteAt().isAfter(p.asOf()))) {
            return invalid();
        }

        BigDecimal currentRate = rate(
            p.missingCustomer(), p.distinctEvents()
        );
        BigDecimal baselineRate = rate(
            p.baselineMissingCustomer(), p.baselineDistinctEvents()
        );

        if (p.expectedEvents() == null) {
            return new Result(
                Gate.HOLD, CountOutcome.UNKNOWN_NO_MANIFEST,
                pct(currentRate), pct(baselineRate),
                "EXPECTED_COUNT_NOT_VERIFIED"
            );
        }
        if (p.distinctEvents() > p.expectedEvents()) {
            return new Result(
                Gate.BLOCK, CountOutcome.INVALID_EVIDENCE,
                pct(currentRate), pct(baselineRate),
                "MORE_UNIQUE_EVENTS_THAN_MANIFEST"
            );
        }

        if (p.expectedEvents() == 0 && p.distinctEvents() == 0) {
            return new Result(
                Gate.PASS,
                p.asOf().isBefore(p.deadline())
                    ? CountOutcome.NOT_DUE : CountOutcome.ON_TIME_COUNT,
                null, pct(baselineRate), "CONFIRMED_EMPTY_PARTITION"
            );
        }

        if (p.distinctEvents() < p.expectedEvents()) {
            boolean overdue = !p.asOf().isBefore(p.deadline());
            return new Result(
                overdue ? Gate.BLOCK : Gate.HOLD,
                overdue ? CountOutcome.COUNT_MISSED_DEADLINE
                        : CountOutcome.NOT_DUE,
                pct(currentRate), pct(baselineRate),
                "SOURCE_COUNT_INCOMPLETE"
            );
        }

        // Count equals expected, but timestamp proof of completion is required.
        if (p.firstCountCompleteAt() == null) {
            return invalid();
        }
        CountOutcome timing =
            p.firstCountCompleteAt().isAfter(p.deadline())
                ? CountOutcome.COUNT_RECOVERED_LATE
                : CountOutcome.ON_TIME_COUNT;

        if (p.baselineDays() < 3
                || p.baselineDistinctEvents() == 0
                || p.distinctEvents() < 200) {
            return new Result(
                Gate.HOLD, timing,
                pct(currentRate), pct(baselineRate),
                "INSUFFICIENT_BASELINE_OR_SAMPLE"
            );
        }

        boolean missingRateDrift = currentRate.compareTo(
            baselineRate.add(ONE_PP)
        ) > 0;
        boolean duplicates = p.rawRows() > p.distinctEvents();

        if (missingRateDrift) {
            return new Result(
                Gate.WARN, timing,
                pct(currentRate), pct(baselineRate),
                "MISSING_RATE_DRIFT_OVER_ONE_PP"
            );
        }
        if (duplicates) {
            return new Result(
                Gate.WARN, timing,
                pct(currentRate), pct(baselineRate),
                "RETRY_DUPLICATES_OBSERVED"
            );
        }
        return new Result(
            Gate.PASS, timing,
            pct(currentRate), pct(baselineRate),
            "COUNT_AND_MISSING_RATE_WITHIN_MONITORING_POLICY"
        );
    }

    public static void main(String[] args) {
        Instant deadline = Instant.parse("2026-12-10T01:15:00Z");
        Instant atEight = Instant.parse("2026-12-10T01:00:00Z");
        Instant atNineThirty = Instant.parse("2026-12-10T02:30:00Z");
        Instant webComplete = Instant.parse("2026-12-10T02:05:00Z");

        Profile webAtEight = new Profile(
            "WEB", 1000L, 850, 845, 42,
            3, 3150, 63, null, atEight, deadline
        );
        Profile webAtNineThirty = new Profile(
            "WEB", 1000L, 1005, 1000, 42,
            3, 3150, 63, webComplete, atNineThirty, deadline
        );
        Profile partner = new Profile(
            "PARTNER", null, 200, 200, 20,
            3, 630, 63, null, atNineThirty, deadline
        );

        System.out.println(evaluate(webAtEight));
        // HOLD + NOT_DUE; observed missing ~4.97%.
        System.out.println(evaluate(webAtNineThirty));
        // WARN + COUNT_RECOVERED_LATE; missing 4.20%.
        System.out.println(evaluate(partner));
        // HOLD + UNKNOWN_NO_MANIFEST; cannot assert source coverage.
    }
}
~~~

**Code limitations:** Java receives aggregated counts from a verified profiling stage; it does not check whether the manifest matches the snapshot/version, whether event IDs have conflicting payloads, or whether mandatory rules ran. `PASS` applies only to the **illustrative count/missingness policy**, **not overall data product READY**. For mandatory identifiers, consumers may choose **BLOCK when missing-rate exceeds a hard limit**, instead of WARN; severity must be governed by the business contract.

In the `CONFIRMED_EMPTY_PARTITION` branch, Java assumes `expected=0` comes from a trusted manifest and computes period completion per contract. Real systems also need `manifest_finalized_at` to confirm that an empty period was not confirmed late.

## 8. Multi-layer monitoring: volume, fields, and partitions

### 8.1. Metrics to store

| Metric | Grain / formula | Purpose |
| --- | --- | --- |
| `expected_unique_events` | Feed × business_date × manifest version | Source-confirmed expectation. |
| `raw_rows` | Feed × partition × as_of | Tracks intake load and retries. |
| `distinct_events` | Event ID by grain/version | Avoids counting retries as new business events. |
| `duplicate_rows` | `raw_rows - distinct_events` when dedupe is valid | Detects retries and fanout. |
| `missing_event_count` | `max(expected - distinct,0)` when expected is proven | Measures missing/unreceived source events. |
| `manifest_coverage_pct` | Distinct / expected when expected > 0 | Checks count completeness. |
| `customer_missing_count` | Canonical eligible records missing customer ID | Measures field missingness, distinct from missing events. |
| `customer_missing_pct` | Missing / canonical eligible | Compares distributions across periods. |
| `missing_delta_pp` | Current missing % − baseline % | Absolute shift in percentage points. |
| `missing_rate_ratio` | Current / baseline when baseline > 0 | Relative jump; sensitive to very low baselines. |
| `required_feed_manifest_missing` | Required feeds lacking a manifest | Prevents feeds from vanishing silently from scope. |
| `policy/schema_version` | Version per run, feed, field | Explains changes in measurement logic. |
| `late_event_count` | Events ingested after deadline/close window | Separates timeliness from missingness. |
| `baseline_eligible_days` | Periods with completeness evidence | Prevents baselines built on incomplete data. |
| `drift_alert_age` | Time from alert creation to resolution | Measures operational responsiveness. |

Metrics must carry **`as_of`** and **`business_date`**; otherwise, the same business date can hold two different numbers with no explanation.

### 8.2. Three alerting layers

**Layer 1 – Source/ingestion health:** missing manifest, late/duplicate events, ingestion lag, missing partitions, watermark skew. These are **completeness and timeliness** signals.

**Layer 2 – Field-level quality:** NULL/blank rates, placeholder distribution, schema changes, enum violations, out-of-domain values, missingness by source/channel. These are **completeness/validity** signals.

**Layer 3 – Consumer impact:** which reports need the data, which fields are mandatory, tolerance thresholds, and which deadlines are impacted. This turns raw alerts into **actionable HOLD/BLOCK/WARN** decisions.

Do not spam thousands of individual alerts per field and partition. Group by **shared root cause**, link affected groups, and maintain deduplication/escalation rules—while avoiding over-grouping that hides a high-risk tenant or source.

### 8.3. Illustrative alert

~~~text
DATA_QUALITY / DISTRIBUTION_AND_DRIFT
dataset=ORDERS
business_date=2026-12-09
as_of=2026-12-10T09:30:00+07:00
feed=WEB
manifest_expected_events=1000
raw_rows=1005
distinct_events=1000
duplicate_rows=5
manifest_coverage_pct=100.00
missing_customer_rows=42
missing_customer_pct=4.20
baseline_missing_customer_pct=2.00
missing_delta_pp=2.20
count_first_complete_at=2026-12-10T09:05:00+07:00
count_deadline=2026-12-10T08:15:00+07:00
count_timeliness=COUNT_RECOVERED_LATE
missingness_signal=MISSING_RATE_DRIFT
owner=data-quality-oncall
next_action=investigate_web_customer_id_mapping_and_late_partition
~~~

This is a **fixture**, not live production output. For PARTNER in the same period, emit a different alert: **MISSING_MANIFEST**, as coverage cannot be inferred from raw/unique counts.

## 9. Frequently overlooked root causes

### 9.1. Group mix changes distort global rates

If PARTNER's share (baseline 10% missing customer) rises, the global missing-rate can rise even when no feed degraded. Before opening a global incident:

1. Compute missing-rate **per feed/tenant/channel**.
2. Compare canonical event shares across groups.
3. Separate data distribution shifts from NULL-policy changes.
4. Check new/retired sources, holidays, and campaigns.
5. Estimate a standardized missing-rate using a fixed group mix for fair comparison.

For example, use a **mix-adjusted rate**:

\[
p_{\mathrm{adjusted},t}
=\sum_g w_{g,\mathrm{reference}}\,p_{g,t},
\]

where \(w_{g,\mathrm{reference}}\) is the fixed share of each group from a trusted baseline. This helps separate **within-group missingness** from **group-share shifts**, though it does not replace the actual missingness experienced by consumers.

### 9.2. Counting before close generates false alarms

At 08:00, WEB had only 845 events, so the 4.97% missing-rate served as a **leading indicator**. By 09:30 it fell to 4.20% when 155 complete records arrived late. If operations publishes a final end-of-period missing-rate at 08:00 without `as_of` and incomplete status, drift reports become unreproducible.

Remediation:

- Tag metrics **PROVISIONAL** until manifests/watermarks/deadlines are satisfied.
- Use early warnings for count incompleteness.
- Store point-in-time metric snapshots; never overwrite history.
- Finalize missing-rate only after all sources arrive and quality checks pass.
- For arrivals after finalization, issue a versioned **corrected snapshot** while retaining late events.

### 9.3. Schema or NULL-policy changes

An app renames `customerId` to `customer_id`; an un-updated downstream parser sees a 100% missing-rate because it reads the wrong field. A producer switches NULL to `'unknown'`, causing SQL NULL rates to drop artificially. Inspect:

- Field presence and schema version.
- Data types, lengths, and placeholder distributions.
- Missing rates on both raw and normalized fields.
- Mapping changes and recent releases.
- Fields masked/redacted for privacy, distinct from source missingness.

**Do not automatically treat `UNKNOWN` as NULL across all sources.** Normalization rule changes require an owner, a version, and before/after backtesting.

### 9.4. Retry duplicates do not mean higher business volume

WEB received 5 extra raw rows without increasing distinct events. In real systems, retries can carry:

- Same event ID, same payload → technical duplicate.
- Same event ID, **different payload** → conflict requiring investigation.
- New event ID, same business order → possible business duplicate or valid new event.
- Same order ID, new CDC version → update, **must not be dropped blindly**.

Before deduplicating, establish contracts for **event ID, business ID, source version, idempotency key, and effective timestamps**. Arbitrary `SELECT DISTINCT` can destroy change history and mask count drift.

### 9.5. "Dirty" baselines cause drifting thresholds

If baseline days were missing data or unfinalized, baseline missing rates were wrong from the start. A later "abnormally low" alert may simply reflect data returning to normal.

Design reliable baselines:

- Use only **finalized periods** on the same rule/manifest/source schema version.
- Separate workdays from holidays, and high-volume vs. low-volume cohorts.
- Exclude or tag periods with confirmed incidents per policy; **never delete evidence arbitrarily**.
- Enforce minimum sample sizes and baseline period counts.
- Track median/quantiles alongside averages when volumes fluctuate widely.
- Lock **`baseline_version`**; when recomputing thresholds, issue a new version for fair comparisons.

## 10. Row-level, source-level, and product-level quality gates

### 10.1. Source-level gate

| Condition | Signal | Illustrative decision |
| --- | --- | --- |
| Feed lacks manifest | Expected count unknown. | **HOLD**, escalate if past deadline. |
| Under-received before deadline | Coverage below contract, time remaining. | **HOLD / ALERT EARLY**. |
| Under-received after deadline | Count deadline breached. | **BLOCK** dependent products, open incident. |
| Count complete but finished late | Volume recovered after deadline. | Record **COUNT_RECOVERED_LATE**, keep breach history. |
| Retries with identical payload | Raw > canonical, dedupe verified. | **WARN** and monitor retry volume. |
| Retries with conflicting payload | Conflicting event keys. | **BLOCK/HOLD**, never pick one arbitrarily. |
| Missing-rate above soft monitoring band | Clear drift on sufficient samples. | **WARN/REVIEW**; if critical field, can BLOCK. |
| Missing-rate above hard business rule | Missingness exceeds consumer tolerance. | **BLOCK** or approved partial publish. |
| Empty period with manifest expected=0 | Source confirmed zero events. | **CONFIRMED_EMPTY**; field missing-rate is N/A. |

**Do not collapse all signals into one `is_good` flag.** A feed can simultaneously be **COUNT_RECOVERED_LATE** and **MISSING_RATE_DRIFT**; retain both findings since one concerns timeliness and the other concerns completeness.

### 10.2. Product-level gate

Suppose a consumer requires WEB, STORE, and PARTNER:

- At 09:30 WEB has full **count**, yet customer_id missingness exceeds baseline and count arrived late.
- STORE has full count and stable missing-rate.
- PARTNER **has no manifest**.

The product **cannot PASS completeness for all three sources**, because PARTNER lacks expected count evidence. Even if a global dashboard reads "100% coverage on manifested feeds", it **has not proven** all required sources are complete.

If the consumer permits **partial publish**, disclose:

1. `business_date`, `as_of`, finalized sources, and unverified sources.
2. `expected`/`received distinct`, raw duplicates, and per-field missing counts.
3. `missingness_signal` and quality gate outcome per source.
4. `policy_version`, `baseline_version`, manifest, and source snapshot ID.
5. `approved_exception_id`, approver, and expiration.
6. Updates/replays when late manifests or events arrive afterward.

Never hide quarantined data or act as if PARTNER was never a required feed simply because queries start from tables containing arrived events.

### 10.3. Processing flow

~~~mermaid
flowchart TD
    A["Required feeds / manifest schedule"] --> B["Receive raw + source offsets"]
    B --> C["Check event ID / versioned dedupe"]
    C --> D["Profile volume + field missingness as-of"]
    A --> D
    D --> E["Compare expected and baseline in same scope"]
    E --> F{"Quality / deadline gate"}
    F -->|PASS| G["Publish trusted snapshot"]
    F -->|WARN| H["Review / monitor drift"]
    F -->|HOLD| I["Wait for manifest / late events / evidence"]
    F -->|BLOCK| J["Quarantine / incident"]
    I --> K["Controlled retry/replay"]
    J --> K
    K --> D
    D --> L["Metrics + lineage + audit"]
~~~

## 11. Investigation, remediation, and replay

When encountering count drift or missingness drift:

1. **Confirm scope:** feed, tenant, channel, business_date, snapshot, observation time, event grain, and schema version.
2. **Check manifest:** does it exist, when was it finalized, is expected count reliable, is there a newer manifest version?
3. **Break down count gaps:** raw, unique, duplicate, quarantined, expected, missing sources/partitions.
4. **Inspect timestamps:** event time, source commit, ingest, watermark, grace period, deadline, and source backlog.
5. **Compare against proper baseline:** matching business calendar, rule version, comparable volume/seasonality; check mix changes.
6. **Check field semantics:** NULL/blank/placeholders, NOT_APPLICABLE, masking, and schema changes.
7. **Verify root cause:** producer bug, wrong mapping, late events, valid source downtime, or campaign shifting demand.
8. **Fix at the source:** fix producer/mapping, backfill manifest, or replay missing events with evidence; never set expected equal to received.
9. **Reprocess idempotently:** preserve event IDs and source versions; never let retries multiply counts.
10. **Measure post-fix:** count coverage, missing-rate, accepted/quarantined counts, SLAs, other rules, and consumer impact.
11. **Preserve history:** initial snapshot, supplemental snapshots, changes/versions, owner, findings, and recovery times.
12. **Prevent recurrence:** tune alerts, contracts, schema tests, and ingestion capacity based on verified data.

**Never fill missing `customer_id` with a synthetic ID just to improve rates.** If business policy allows an unknown member, preserve the unverified status, affected count, and backfill plan instead of labeling it as a real value.

### 11.1. Common operational mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Counting only `COUNT(*)` | Retries falsely inflate volume. | Measure both raw and distinct at canonical grain. |
| Counting only the accepted table | Invalid/missing rows are excluded, making rates look artificially good. | Reconcile raw → canonical → accepted + quarantine. |
| Setting expected=0 when manifest is missing | Feeds losing data vanish silently. | Explicit `MISSING_MANIFEST`/HOLD. |
| Using unfinalized data for baselines | Baselines skew and cause false alarms. | Use only periods proven complete. |
| Treating low NULL rate as complete data | Missing records or new placeholders go unseen. | Measure counts, missingness, and schema together. |
| Averaging missing rates instead of summing numerators/denominators | Misweights large vs. small groups. | Total missing / total eligible. |
| Using expected count as field missing-rate denominator | Unreceived events are treated as having complete fields. | Use received canonical eligible; track event gaps separately. |
| Omitting `as_of` | Provisional rates cannot be reproduced later. | Store checkpoints/snapshots and deadlines. |
| Pooling tenants/channels blindly | Mix shifts hide group-level issues. | Monitor segments and composition. |
| Letting count recovery erase SLA breaches | Untimely reporting looks healthy. | Retain COUNT_RECOVERED_LATE and incident history. |
| Treating `'UNKNOWN'` as NULL across all sources | Destroys valid values or hides schema changes. | Versioned missing-value contracts. |
| Deduplicating CDC purely by business ID | Drops valid updates. | Deduplicate by event ID/version and keep history. |

## 12. Practice exercises

Using `fixture_specs`, `source_manifests`, `raw_order_events`, and views `snapshot_quality`, `customer_missing_baselines`:

1. **Concepts:** explain the difference between volume drift and missingness drift. Why does a 0% missing-rate not prove the pipeline received all data?
2. **Grain:** distinguish raw rows, distinct events, distinct business orders, and expected events. Why must WEB's 5 retries not be added to unique events?
3. **WEB baseline:** verify 3,150 total events, 63 missing customer IDs, and 2% rate. When can taking a simple average of three days produce the wrong result?
4. **Two checkpoints:** compute WEB coverage at 08:00 and 09:30. Why do 84.5% and 100% not produce the same timeliness conclusion?
5. **WEB missing-rate:** compute 42/845, 42/1,000, and delta pp vs. the 2% baseline; explain why the rate changed with no additional missing IDs.
6. **Deadline:** the last 155 events arrive at 09:05, deadline 08:15. By how many minutes did count recover late? Should the breach be erased from history?
7. **Missing manifest:** PARTNER has 200 events, and recent baseline days were also ~200. Why must `MISSING_MANIFEST` still HOLD?
8. **Aggregate:** compute observed distinct totals at 08:00/09:30 and global customer-ID missing rates. Why can 100% coverage across the two manifested feeds not be called a product-wide PASS?
9. **STORE/PARTNER baselines:** compute per-feed rates and compare with Dec 09. Why shouldn't a single 3% threshold block all feeds?
10. **Mix shift:** using the WEB/PARTNER 90/10 → 50/50 example, prove that global missing-rate rises from 2.8% to 6% even when neither feed drifts.
11. **NULL semantics:** write SQL counting NULL, blank, and `'UNKNOWN'` placeholders under three different rules; which rule needs source-owner approval?
12. **Self-test:** modify current WEB to create a duplicate event ID with a **different payload**. What must be blocked/preserved as evidence before dedupe?
13. **Snapshot leakage:** run the 08:00 as-of SQL and explain why the 155 events at 09:05 must not appear in the 08:00 result.
14. **Volume baseline:** compare WEB distinct counts 845/1,000 against mean 1,050. Explain why manifest comparison takes precedence over baseline when proving count completeness.
15. **Java:** run `VolumeMissingnessGate` on WEB 08:00/09:30 and PARTNER. Add a case with expected=0, valid manifest, and unique=0; explain `CONFIRMED_EMPTY`.
16. **Quality gate:** if the consumer requires all three feeds complete and customer ID missing-rate ≤ 3%, does the product pass at 09:30? Distinguish WEB's issue from PARTNER's issue.
17. **Monitoring:** propose metrics and thresholds for a dashboard by tenant/source/partition covering late events, manifest gaps, missing-rates, and review backlog.
18. **Incident:** design an investigation workflow when missing-rate spikes suddenly while raw counts stay flat; which deployments/schema mappings should be checked?
19. **Production baseline:** replace the three synthetic days with a 28-day day-of-week-aware baseline; explain how to exclude unfinalized periods and guard confidence.
20. **Valid drift:** give one example of volume rising due to a campaign and one example of volume dropping due to a holiday; when do contracts or thresholds still need updating?

### Quick verification answers

- WEB baseline: **63/3,150 = 2.00%** missing `customer_id`; STORE: **24/1,230 ≈ 1.95%**; PARTNER: **63/630 = 10.00%**.
- WEB at **08:00**: **850 raw, 845 distinct, 5 retries, expected=1,000, coverage=84.50%, missing 42/845 ≈ 4.97%**.
- WEB at **09:30**: **1,005 raw, 1,000 distinct, 5 retries, coverage=100%, missing 42/1,000 = 4.20%**.
- WEB missing-rate delta vs. baseline: **+2.97 pp** at 08:00, **+2.20 pp** at 09:30; both exceed the illustrative **+1 pp** alert threshold.
- WEB reached full count at **09:05**, **50 minutes** after the **08:15** deadline; result is **COUNT_RECOVERED_LATE**, not ON_TIME_COUNT.
- STORE current day: **400/400 = 100%** count coverage, missing **8/400 = 2.00%**; close to STORE's ~**1.95%** baseline.
- PARTNER has **200 events** and **20 missing customer IDs**, observed rate **10%**, but **no manifest**, so coverage is **N/A/HOLD**.
- Across all three feeds on current day: **1,445 distinct and 70 missing** at 08:00 → **4.84%**; **1,600 distinct and 70 missing** at 09:30 → **4.38%**.
- Only WEB+STORE have manifests: expected **1,400**, observed distinct **1,245/1,400 ≈ 88.93%** at 08:00 and **1,400/1,400 = 100%** at 09:30. **Do not apply that ratio to PARTNER.**
- Illustrative mix shift: \(0.9 \times 2\% + 0.1 \times 10\% = 2.8\%\); \(0.5 \times 2\% + 0.5 \times 10\% = 6.0\%\).
- If the consumer requires **all three feeds complete** and `customer_id` missingness ≤ **3%**, at 09:30 it still **does NOT PASS**: WEB is **4.20%**, PARTNER **lacks a manifest**; continue remediation and report honest status.

## Key Takeaways

**Monitoring volume drift and missingness drift must properly measure both "missing records" and "missing values inside received records".** Always separate **raw, canonical/distinct, expected, and accepted** counts; use **manifests** to govern counts, **context-matched baselines** to detect drift, and **eligible denominators** for missing-rates. Attach **business_date, as_of, source/tenant, rule version, and completion state** to every metric; avoid mistaking late data, retries, group mix shifts, or missing manifests for quality improvements. Combine PostgreSQL/Java 17 profiling, alerts, quality gates, and auditable replay to catch incidents early while keeping conclusions trustworthy.
