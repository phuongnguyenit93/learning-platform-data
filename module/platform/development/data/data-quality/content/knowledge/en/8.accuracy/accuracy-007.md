# Identifying Data-Entry, Measurement, and Transformation Errors

## Learning Objectives

In the **Accuracy** chapter of the **DATA_QUALITY** module, the central question is not merely "is the value properly formatted?" but **"does the value reflect the actual business fact or real-world quantity it represents?"**

A weight column can be non-NULL, of type NUMERIC, within allowed bounds, and still be wrong because an operator mistyped a digit, a sensor drifted, or a pipeline converted units incorrectly. These three defects look identical in the target table, yet their **root causes, supporting evidence, and fixes differ**.

This lesson connects accuracy evaluation with the other quality dimensions of DATA_QUALITY: **completeness, validity, consistency, uniqueness, and timeliness**. Learners practice data profiling, rule and metric design, anomaly detection, error-record handling, and pipeline controls using **SQL/PostgreSQL** and **Java 17**.

After this lesson, you can:

1. Identify and distinguish **data-entry errors**, **measurement errors**, and **transformation errors**.
2. Distinguish **accuracy**, **validity**, **completeness**, and **precision/repeatability**, avoiding using type checks as proof of real-world truth.
3. Build an evidence chain **reference value → raw input → measured reading → transformed result**, tracing discrepancies to the exact stage.
4. Measure pass rates under **approved tolerances**, violation counts, and **unverifiable** counts with explicit numerators and denominators.
5. Write SQL and Java to compare values, detect systematic shifts, unit errors, missing data, and source mismatches.
6. Propose verification, quarantine, source remediation, replay, and monitoring actions to prevent recurrence.

> **Principle:** A discrepancy in the target table does not automatically reveal who or which step caused it. Classifying root cause requires **independent evidence**, **before/after data at each stage**, and an **explicit measurement contract**.

## 1. What Is Accuracy and How Does It Differ from Other Dimensions?

**Accuracy** is the degree to which a data value agrees with reality or a **trustworthy reference value**, within a defined usage context and tolerance.

Example: the system records a parcel weight of **1,250 g**, while a calibrated check scale and inspection procedure at the same time confirm **1,000 g**. The recorded weight is a valid number yet inaccurate.

| Quality Dimension | Check Question | Example |
|---|---|---|
| **Completeness** | Has the required value or record arrived? | Weight is not NULL |
| **Validity** | Does the value obey type, domain, and stated rules? | Weight is a non-negative number |
| **Accuracy** | Does the value match reality / verifying source within tolerance? | Value matches true weight within ±5 g |
| **Consistency** | Do representations of the same concept satisfy relational rules? | Weight in g = weight in kg × 1,000 |
| **Uniqueness** | Is there exactly one record per required unique business key? | No two weighing events share the same `event_id` |
| **Timeliness** | Do ingestion, measurement, and updates meet timing requirements? | Weighing result is processed within SLA |

A value can be **validly formatted yet inaccurate**, or accurate when measured yet **stale** when consumed. Likewise, two systems can appear consistent because both copied **the same wrong value**: consistency alone never proves accuracy.

### 1.1. Accuracy, Precision, and Resolution

In measurement science, distinguish:

- **Accuracy:** closeness to the reference value.
- **Precision / repeatability:** how close repeated measurements are to one another under specified conditions.
- **Resolution:** the smallest increment a device or system can display.
- **Bias:** directional error, usually estimated over multiple samples against a standard.
- **Measurement uncertainty:** the degree of doubt in a measurement result, depending on method and standard.

A scale that consistently reads **1,010 g** for a **1,000 g** standard weight is highly repeatable yet has a **+10 g bias**. A scale reading 992, 1,009, 1,002, and 997 g has wide scatter even though its mean is near 1,000 g. Never substitute "the readings look stable" for accuracy evaluation.

### 1.2. Need for a Suitable Source of Truth

A reference value can come from:

- Business documents reconciled with the source owner.
- A calibrated reference scale/device within its validity period.
- A master table with clear ownership and change control.
- Independent verification measurements taken on the exact same subject and timestamp.
- Document reconciliation rules, such as transaction amounts confirmed by a payment gateway.

**Never treat the same table or a copy of it as the source of truth by default.** If two columns both derive from the same faulty raw input, they will match 100% and still be wrong. Explicitly record **reference source, timestamp, version, unit, trust level, and applicability scope**.

## 2. Three Error Categories to Distinguish

### 2.1. Data-Entry Errors

Data-entry errors occur when the value recorded in the system **does not match the information the user or source document intended to enter**.

| Symptom | Example | How to Verify |
|---|---|---|
| Missing/extra digits | 2,500 g typed as 250 g | Compare entry against weighing slip / source document |
| Transposed characters | Order code AB123 typed as AB132 | Compare identifier against authoritative source |
| Wrong entity selected | Order A's weight entered under Order B | Match business keys, timestamps, and documents |
| Decimal mark / locale mismatch | `1,250` interpreted as 1250 instead of 1.25 | Confirm source locale/format |
| Copy–paste or default value | Multiple rows share identical address, amount, or date | Inspect edit history and source records |
| Valid type in wrong field | Item price typed into shipping fee field | Check field labels, units, and business rules |

**Prevention:** design forms with clear labels/units, suggestions from trusted source systems, cross-checks, confirmation gates for critical transactions, and an **audit trail** of before/after values. Never replace an anomalous number with an average without evidence.

### 2.2. Measurement Errors

Measurement errors occur when a device or measurement procedure produces a number different from the reference value, even though the system faithfully stores whatever the sensor outputs.

Common sources:

- **Calibration offset:** zero-point offset or gain error causing readings to run consistently high or low.
- **Drift:** bias increasing gradually over time, device age, or temperature.
- **Noise / random error:** fluctuations from environment, object placement, or vibration.
- **Device resolution / rounding:** a scale displaying 10 g steps cannot be assumed accurate to 1 g.
- **Improper measurement conditions:** object not stabilized, wrong handling, wrong unit mode, or measuring the wrong item.
- **Timestamp mismatch:** accurate reading at one time compared against a reference value from another time.
- **Sensor saturation / out-of-range:** device outputs a ceiling value or error code disguised as a normal number.

Diagnose via check measurements, repeatability tests, error distributions by device/shift, time since last calibration, and operating-condition inspections. One sample off by **30 g** signals an incident to investigate, **not enough** to conclude conclusively that the scale is broken.

### 2.3. Transformation Errors

Transformation errors occur when **input values are sound**, yet parsing, standardization, mapping, or calculation **fails to preserve contract semantics**.

| Transformation Type | Faulty Example | Consequence |
|---|---|---|
| Unit of measure | Input 1,201 g multiplied by 1,000 while keeping label `g` | Value inflated 1,000× |
| Locale and decimal | String `1.250,50` parsed with wrong decimal separator | Amounts or measurements shift drastically |
| Numeric type | Casting DECIMAL to INTEGER without rounding rules | Fractional part truncated |
| Timezone | Converting a local timestamp to UTC without knowing source timezone | Events shifted by hours/days |
| Field mapping | Assigning `gross_weight` into `net_weight` | Value looks plausible yet means the wrong thing |
| JOIN | Incomplete join key pulling another order's reading | Wrong value per entity, possible row multiplication |
| Dedup | Keeping old version, dropping newer correction | Target fails to reflect corrected value |
| Aggregation | Summing `order_total` after a one-to-many JOIN | Values multiplied |
| Default rules | Converting NULL to 0 and marking it measured | Completeness errors masked |

**Key clue:** if sensor/raw values match the standard while transformed values are wrong, inspect **pipeline mapping, unit conversion, versions, locale, and join handling** before blaming the device or operator.

## 3. Decision Tree for Pinpointing Where the Error Happened

A helpful data lineage path to inspect:

~~~mermaid
flowchart TD
    A["Subject, timestamp, reference standard"] --> B["Raw from human entry"]
    A --> C["Reading from device"]
    B --> D["Landing / staging preserving raw data"]
    C --> D
    D --> E["Parse and transform per contract"]
    E --> F["Serving / reporting / decision table"]
    A -. "Independent reconciliation" .-> G["Differs from standard?"]
    B -. "Typo or wrong document?" .-> G
    C -. "Bias / calibration?" .-> G
    E -. "Mapping / units?" .-> G
    F --> G
    G --> H["Classify + impact + owner"]
    H --> I["Quarantine / fix source / controlled replay"]
~~~

### 3.1. Questions in Sequence

1. **Are we measuring the right entity?** Do product, event, customer, order keys, and granularity align?
2. **Is there an independent standard?** Is it trustworthy, in the same unit and at the same timestamp, or merely a copy of raw?
3. **Are original values preserved?** If the system retains only the transformed target, tracing root cause may no longer be certain.
4. **Does human-entered raw match the document?** If not, data-entry error is likely.
5. **Does the device reading match the check measurement within tolerance?** If not, inspect the measurement process.
6. **Does the target equal the approved transformation of raw?** If not, inspect transformation logic.
7. **Are multiple errors occurring together?** One record can be mis-entered at source and mis-transformed downstream.
8. **Did the error reach downstream decisions?** Was the value already used for billing, shipping routing, or SLA scoring?

**Do not use this sequence to assign blame automatically.** For instance, a bad sensor reading may be technically transformed without pipeline bugs; source accountability still differs from processing accountability.

### 3.2. Evidence Record to Retain

Each finding should store: `sample_id`, business key, entity version, **raw value**, **parsed value**, **target value**, **reference value**, unit, measurement and ingestion timestamps, **device/operator/source**, transformation version, error code, deviation magnitude, reviewer, and remediation status.

Sensitive data should reside only in access-controlled systems; monitoring logs should record counts, error codes, and appropriate references instead of copying full personal details.

## 4. Practice Dataset: Detecting Errors Across Stages

Assume a parcel-weighing system with **reference weights in grams (g)** confirmed by an independent check-weighing process at the appropriate timestamp. Staff can type weights manually, a sensor sends readings automatically, and a pipeline uses the **sensor reading** to populate the target value.

In this lesson, the illustrative contract assumes:

- **Reference weight:** confirmed standard; a learning assumption, as not every real system has perfect truth.
- **Allowed tolerance for sensor and final target:** absolute difference **≤ 5 g**.
- **Manual entry comparison:** exact gram match to the sample document, with no rounding allowance.
- **Transformation step under test:** sensor value is already in `g`, so the pipeline must **preserve the number** without multiplying or dividing.
- **Grain:** one row per `sample_id` in a finalized batch.
- **Missing data:** NULL means no value available to verify, never automatically treated as 0 g or PASS.

### 4.1. Illustrative Data Table

| Sample | Standard g | Manual Entry g | Sensor g | Target g | Initial Symptom |
|---|---:|---:|---:|---:|---|
| T101 | 1000 | 1000 | 1002 | 1002 | Measured and transformed within tolerance |
| T102 | 2500 | **250** | 2501 | 2501 | Typed missing a digit |
| T103 | 800 | 800 | **830** | 830 | Reading 30 g off standard |
| T104 | 1200 | 1200 | 1201 | **1201000** | Target wrongly multiplied by 1,000 |
| T105 | 500 | **NULL** | 501 | 501 | Missing manual entry; sensor still present |
| T106 | 1500 | 1500 | 1498 | **NULL** | Target value lost |
| T107 | 3000 | 3000 | 3002 | 3002 | Within tolerance |
| T108 | 600 | 600 | 605 | 605 | Exactly on **5 g boundary** |

This set intentionally includes **proven errors**, **missing values**, and **valid within-tolerance deviations** to prevent concluding "every number differing from the standard is wrong."

### 4.2. Preliminary Classification

- **T102:** manual entry 250 g instead of 2500 g; check input slip and edit log to establish cause. Target remains close to standard because the pipeline reads from the sensor. **An error in one branch does not necessarily propagate to the output.**
- **T103:** sensor off by +30 g; exceeds tolerance. Check weighing conditions, device, check measurements, and calibration before concluding a mechanical fault.
- **T104:** raw sensor 1201 g is within tolerance, yet target is 1201000 g. Under a gram-preserving contract, this is an **established transformation violation**.
- **T105:** missing manual weight (completeness), yet target remains within tolerance from the sensor. Do not count a missing manual field as a **mistyped number**.
- **T106:** pipeline produced no target number. This is a target completeness/availability failure; there is no final number to declare accurate or inaccurate against the standard.
- **T108:** error equals exactly 5 g so it **passes** under "≤ 5 g"; under "< 5 g" it would fail. Contracts must state the exact comparison operator.

### 4.3. Computing Required Metrics by Hand

Out of **8 expected samples**:

| Rule | PASS | FAIL | UNKNOWN / Missing Evidence | Strict PASS Rate |
|---|---:|---:|---:|---:|
| Manual entry matches standard exactly | 6 | 1 | 1 (T105) | **6/8 = 75.00%** |
| Sensor within 5 g of standard | 7 | 1 | 0 | **7/8 = 87.50%** |
| Target preserves sensor value | 6 | 1 | 1 (T106) | **6/8 = 75.00%** |
| Target within 5 g of standard | 5 | 2 | 1 (T106) | **5/8 = 62.50%** |

For target preserving sensor, if considering only pairs **having both values**, the rate is **6/7 = 85.71%**. For target matching standard within tolerance, the **verifiable** rate is **5/7 = 71.43%**. These use **different denominators** than the strict 6/8 and 5/8 rates; publish UNKNOWN counts as well so dropping missing records never inflates metrics.

**Partition:** for every rule across all 8 samples, **D = PASS + FAIL + UNKNOWN**. When no eligible records exist (**D=0**), the rate must be **N/A**, never defaulting to 100%.

## 5. SQL Practice: Building Three Data Layers and Reconciling

Examples run on **PostgreSQL** with temporary tables. Data is synthetic for learning; no live system access is needed.

### 5.1. Creating Reference, Raw, and Target Data

~~~sql
CREATE TEMP TABLE reference_weights (
    sample_id             text PRIMARY KEY,
    reference_weight_g    numeric(14, 2) NOT NULL,
    reference_version     text NOT NULL
);

CREATE TEMP TABLE raw_weight_events (
    sample_id             text PRIMARY KEY,
    entered_weight_g      numeric(14, 2),
    sensor_weight_g       numeric(14, 2),
    device_id             text NOT NULL,
    event_at              timestamptz NOT NULL
);

CREATE TEMP TABLE curated_weights (
    sample_id             text PRIMARY KEY,
    target_weight_g       numeric(14, 2),
    pipeline_version      text NOT NULL
);

INSERT INTO reference_weights VALUES
('T101', 1000, 'REF-V1'),
('T102', 2500, 'REF-V1'),
('T103',  800, 'REF-V1'),
('T104', 1200, 'REF-V1'),
('T105',  500, 'REF-V1'),
('T106', 1500, 'REF-V1'),
('T107', 3000, 'REF-V1'),
('T108',  600, 'REF-V1');

INSERT INTO raw_weight_events VALUES
('T101', 1000, 1002, 'S01', TIMESTAMPTZ '2026-11-05 08:01:00+07'),
('T102',  250, 2501, 'S01', TIMESTAMPTZ '2026-11-05 08:02:00+07'),
('T103',  800,  830, 'S02', TIMESTAMPTZ '2026-11-05 08:03:00+07'),
('T104', 1200, 1201, 'S01', TIMESTAMPTZ '2026-11-05 08:04:00+07'),
('T105', NULL,  501, 'S01', TIMESTAMPTZ '2026-11-05 08:05:00+07'),
('T106', 1500, 1498, 'S01', TIMESTAMPTZ '2026-11-05 08:06:00+07'),
('T107', 3000, 3002, 'S01', TIMESTAMPTZ '2026-11-05 08:07:00+07'),
('T108',  600,  605, 'S01', TIMESTAMPTZ '2026-11-05 08:08:00+07');

INSERT INTO curated_weights VALUES
('T101', 1002,    'PIPE-1'),
('T102', 2501,    'PIPE-1'),
('T103',  830,    'PIPE-1'),
('T104', 1201000, 'PIPE-1'),
('T105',  501,    'PIPE-1'),
('T106', NULL,    'PIPE-1'),
('T107', 3002,    'PIPE-1'),
('T108',  605,    'PIPE-1');
~~~

Although the sample tables use primary keys to simplify reconciliation, real raw sources can contain **duplicate events, edits, and late-arriving events**. Raw landing must preserve full evidence prior to deduplication while selecting exactly one valid version for the defined measurement.

### 5.2. Creating a Record-Level Report with Four Checks

**Use the reference table as the base of `LEFT JOIN`** so samples dropped from raw or target do not vanish from the denominator:

~~~sql
CREATE TEMP VIEW accuracy_audit AS
SELECT
    ref.sample_id,
    ref.reference_weight_g,
    raw.entered_weight_g,
    raw.sensor_weight_g,
    dest.target_weight_g,
    raw.device_id,
    raw.event_at,
    CASE
        WHEN raw.entered_weight_g IS NULL THEN 'UNKNOWN'
        WHEN raw.entered_weight_g = ref.reference_weight_g
            THEN 'PASS'
        ELSE 'FAIL'
    END AS entry_verdict,
    CASE
        WHEN raw.sensor_weight_g IS NULL THEN 'UNKNOWN'
        WHEN abs(raw.sensor_weight_g - ref.reference_weight_g) <= 5
            THEN 'PASS'
        ELSE 'FAIL'
    END AS sensor_verdict,
    CASE
        WHEN raw.sensor_weight_g IS NULL
          OR dest.target_weight_g IS NULL THEN 'UNKNOWN'
        WHEN dest.target_weight_g = raw.sensor_weight_g
            THEN 'PASS'
        ELSE 'FAIL'
    END AS transform_verdict,
    CASE
        WHEN dest.target_weight_g IS NULL THEN 'UNKNOWN'
        WHEN abs(dest.target_weight_g - ref.reference_weight_g) <= 5
            THEN 'PASS'
        ELSE 'FAIL'
    END AS final_verdict
FROM reference_weights AS ref
LEFT JOIN raw_weight_events AS raw USING (sample_id)
LEFT JOIN curated_weights AS dest USING (sample_id);
~~~

Inspect failing or unverified rows:

~~~sql
SELECT
    sample_id, reference_weight_g,
    entered_weight_g, sensor_weight_g, target_weight_g,
    entry_verdict, sensor_verdict, transform_verdict, final_verdict
FROM accuracy_audit
WHERE entry_verdict <> 'PASS'
   OR sensor_verdict <> 'PASS'
   OR transform_verdict <> 'PASS'
   OR final_verdict <> 'PASS'
ORDER BY sample_id;
~~~

The output contains **T102, T103, T104, T105, T106**. T108 is not flagged because an exact 5 g difference passes; T107 and T101 also pass all four rules.

Note: **UNKNOWN** on T105/T106 reflects insufficient data for comparison; simultaneously, a separate completeness rule can score a NULL field as **FAIL** if mandatory. Never conflate **unproven accuracy** with **a proven wrong value**.

### 5.3. Aggregating Numerators, Denominators, and Rates

~~~sql
SELECT
    count(*) AS expected_samples,

    count(*) FILTER (WHERE entry_verdict = 'PASS') AS entry_pass,
    count(*) FILTER (WHERE entry_verdict = 'FAIL') AS entry_fail,
    count(*) FILTER (WHERE entry_verdict = 'UNKNOWN') AS entry_unknown,

    count(*) FILTER (WHERE sensor_verdict = 'PASS') AS sensor_pass,
    count(*) FILTER (WHERE sensor_verdict = 'FAIL') AS sensor_fail,
    count(*) FILTER (WHERE sensor_verdict = 'UNKNOWN') AS sensor_unknown,

    count(*) FILTER (WHERE transform_verdict = 'PASS') AS transform_pass,
    count(*) FILTER (WHERE transform_verdict = 'FAIL') AS transform_fail,
    count(*) FILTER (WHERE transform_verdict = 'UNKNOWN') AS transform_unknown,

    count(*) FILTER (WHERE final_verdict = 'PASS') AS final_pass,
    count(*) FILTER (WHERE final_verdict = 'FAIL') AS final_fail,
    count(*) FILTER (WHERE final_verdict = 'UNKNOWN') AS final_unknown,

    round(
        100.0 * count(*) FILTER (WHERE final_verdict = 'PASS')
        / nullif(count(*), 0), 2
    ) AS strict_final_accuracy_pct,

    round(
        100.0 * count(*) FILTER (WHERE final_verdict = 'PASS')
        / nullif(count(*) FILTER (
            WHERE final_verdict IN ('PASS', 'FAIL')
        ), 0), 2
    ) AS verified_only_final_accuracy_pct
FROM accuracy_audit;
~~~

Expected: **8 samples**; entry P/F/Q = **6/1/1**, sensor **7/1/0**, transform **6/1/1**, final **5/2/1**; strict final accuracy **62.50%**, verified-only final accuracy **71.43%**.

The counts must satisfy:

~~~text
8 = 6 + 1 + 1   (manual entry)
8 = 7 + 1 + 0   (sensor)
8 = 6 + 1 + 1   (transformation)
8 = 5 + 2 + 1   (target vs. standard)
~~~

If D=0, division yields **NULL** thanks to `NULLIF`; present this as **no eligible samples to evaluate**. Also, a target table may omit a `sample_id` entirely; in that case, `LEFT JOIN` from the expected list preserves the sample in the report and surfaces the missing record.

### 5.4. Measuring Absolute Error, Signed Error, and Per-Device Distribution

Compute signed difference **sensor − reference**, absolute error, and per-device statistics:

~~~sql
SELECT
    device_id,
    count(*) AS paired_count,
    round(avg(sensor_weight_g - reference_weight_g), 2)
        AS mean_signed_error_g,
    round(avg(abs(sensor_weight_g - reference_weight_g)), 2)
        AS mean_absolute_error_g,
    max(abs(sensor_weight_g - reference_weight_g))
        AS max_absolute_error_g,
    count(*) FILTER (
        WHERE abs(sensor_weight_g - reference_weight_g) > 5
    ) AS outside_tolerance_count
FROM accuracy_audit
WHERE sensor_weight_g IS NOT NULL
  AND reference_weight_g IS NOT NULL
  AND device_id IS NOT NULL
GROUP BY device_id
ORDER BY device_id;
~~~

In the sample set, **S02 has only one measurement** with +30 g error, so you cannot conclude sensor S02 has a stable bias from a single point. For S01, all errors lie within tolerance; you still need multiple check weights, multiple weight ranges, and time coverage to evaluate calibration or drift.

Across **all 8 samples**, the sensor's total signed error is **+40 g**, mean **+5 g**; total absolute error is **44 g**, MAE **5.50 g**. Both averages are heavily skewed by T103 and **do not replace out-of-tolerance rates**.

Be careful not to measure target error by summing signed errors and concluding "near 0 is good": positive and negative errors can **cancel out**. MAE, error percentiles, signed bias, and out-of-tolerance rates each offer distinct insights.

### 5.5. Detecting Faulty Transformations and Estimating Impact

~~~sql
SELECT
    sample_id,
    sensor_weight_g AS raw_value_g,
    target_weight_g AS processed_value_g,
    target_weight_g - sensor_weight_g AS transform_delta_g,
    CASE
        WHEN sensor_weight_g IS NULL THEN 'SOURCE_VALUE_MISSING'
        WHEN target_weight_g IS NULL THEN 'TARGET_VALUE_MISSING'
        WHEN target_weight_g = sensor_weight_g THEN 'PRESERVED'
        ELSE 'TRANSFORM_MISMATCH'
    END AS transfer_status
FROM accuracy_audit
ORDER BY sample_id;
~~~

Output:

- T104: sensor **1201 g**, target **1201000 g** ⇒ delta **+1,199,799 g** between raw and target. Under the value-preservation rule, this is a transformation error.
- T106: raw **1498 g**, target NULL ⇒ missing value in target; never substitute 0.
- Remaining samples: target equals sensor value exactly.

A target/raw ratio of **1,000** on T104 strongly signals a unit error, yet determine the root cause only after inspecting **code, mapping version, unit metadata, test cases**, and execution history. Never auto-fix by dividing every large value by 1,000; doing so could corrupt genuinely heavy parcels.

### 5.6. Traps in GROUP BY, JOIN, and Reference Sources

Do not simply query the target table and count "plausible-looking" rows. Avoid queries like:

~~~sql
-- WRONG for accuracy: only checks range validity,
-- does not prove agreement with actual physical weight.
SELECT count(*)
FROM curated_weights
WHERE target_weight_g BETWEEN 0 AND 100000;

-- WRONG for accuracy: drops samples with NULL target.
SELECT count(*)
FROM curated_weights
WHERE target_weight_g IS NOT NULL;
~~~

If target records are completely lost or carry wrong `sample_id`s, neither query catches **expected yet absent subjects**. Compare key sets against an independent source and check uniqueness before computing rates.

When JOINing a sample to multiple raw events (retries, re-weighings), define **which version is the accepted reading** and preserve grain. `DISTINCT` or `MAX` alone does not guarantee right semantics: the latest reading might be an unverified re-measurement.

## 6. Detecting Errors in Java 17 Without Hiding Missing Data

A Java program can ingest numeric values from sources, classify accuracy, and store reason codes. To avoid binary rounding errors when comparing decimals, the example uses **`BigDecimal`**. The tolerance rule in Java must **match SQL**: absolute error **≤ 5 g**.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;
import java.util.function.Function;

public final class AccuracyInspector {
    enum Verdict {
        PASS, FAIL, UNKNOWN
    }

    record Sample(
        String sampleId,
        BigDecimal referenceG,
        BigDecimal entryG,
        BigDecimal sensorG,
        BigDecimal targetG
    ) {}

    record Inspection(
        Verdict entry,
        Verdict sensor,
        Verdict transform,
        Verdict finalTarget
    ) {}

    record Counts(long pass, long fail, long unknown) {
        public long denominator() {
            return pass + fail + unknown;
        }

        public String strictPassPercent() {
            long d = denominator();
            if (d == 0) return "N/A";
            return BigDecimal.valueOf(pass)
                .multiply(BigDecimal.valueOf(100))
                .divide(BigDecimal.valueOf(d), 2, RoundingMode.HALF_UP)
                + "%";
        }
    }

    private static final BigDecimal TOLERANCE_G =
        new BigDecimal("5.00");

    private static BigDecimal decimal(String text) {
        return text == null ? null : new BigDecimal(text);
    }

    private static Verdict exact(
        BigDecimal actual, BigDecimal expected) {
        if (actual == null || expected == null) return Verdict.UNKNOWN;
        return actual.compareTo(expected) == 0
            ? Verdict.PASS : Verdict.FAIL;
    }

    private static Verdict withinTolerance(
        BigDecimal actual, BigDecimal expected) {
        if (actual == null || expected == null) return Verdict.UNKNOWN;
        return actual.subtract(expected).abs()
            .compareTo(TOLERANCE_G) <= 0
                ? Verdict.PASS : Verdict.FAIL;
    }

    public static Inspection inspect(Sample row) {
        return new Inspection(
            exact(row.entryG(), row.referenceG()),
            withinTolerance(row.sensorG(), row.referenceG()),
            exact(row.targetG(), row.sensorG()),
            withinTolerance(row.targetG(), row.referenceG())
        );
    }

    private static Counts count(
        List<Sample> rows, Function<Inspection, Verdict> metric) {
        long pass = 0, fail = 0, unknown = 0;
        for (Sample row : rows) {
            Verdict result = metric.apply(inspect(row));
            switch (result) {
                case PASS -> pass++;
                case FAIL -> fail++;
                case UNKNOWN -> unknown++;
            }
        }
        return new Counts(pass, fail, unknown);
    }

    public static void main(String[] args) {
        List<Sample> rows = List.of(
            new Sample("T101", decimal("1000"), decimal("1000"),
                       decimal("1002"), decimal("1002")),
            new Sample("T102", decimal("2500"), decimal("250"),
                       decimal("2501"), decimal("2501")),
            new Sample("T103", decimal("800"), decimal("800"),
                       decimal("830"), decimal("830")),
            new Sample("T104", decimal("1200"), decimal("1200"),
                       decimal("1201"), decimal("1201000")),
            new Sample("T105", decimal("500"), null,
                       decimal("501"), decimal("501")),
            new Sample("T106", decimal("1500"), decimal("1500"),
                       decimal("1498"), null),
            new Sample("T107", decimal("3000"), decimal("3000"),
                       decimal("3002"), decimal("3002")),
            new Sample("T108", decimal("600"), decimal("600"),
                       decimal("605"), decimal("605"))
        );

        System.out.println(
            "Entry: " + count(rows, Inspection::entry));
        System.out.println(
            "Sensor: " + count(rows, Inspection::sensor));
        System.out.println(
            "Transform: " + count(rows, Inspection::transform));
        Counts finalResult = count(rows, Inspection::finalTarget);
        System.out.println("Final: " + finalResult);
        System.out.println(
            "Strict final pass = " + finalResult.strictPassPercent());
    }
}
~~~

Running against the eight illustrative samples produces:

~~~text
Entry:     pass=6, fail=1, unknown=1
Sensor:    pass=7, fail=1, unknown=0
Transform: pass=6, fail=1, unknown=1
Final:     pass=5, fail=2, unknown=1
Strict final pass = 62.50%
~~~

**Code limitations:** this evaluates records already matched by `sample_id`, not an automated reference-fetching system. In production, enforce controls on **reference source, version, unit, measurement timestamp, dedup, and authorization** before calling the evaluator. Never rely on a `referenceG` self-reported by an untrusted source to certify accuracy.

Java maps NULL to UNKNOWN **for accuracy**; run a separate completeness check if entry or target is required. For unparseable string errors, preserve raw data and emit `PARSE_ERROR`; never catch exceptions and silently drop rows.

## 7. Distinguishing Random Error, Systematic Bias, and Anomalies

### 7.1. Multi-Sample Error Analysis

Given reference value **rᵢ** and measurement **xᵢ** in the same unit:

~~~text
Signed error eᵢ    = xᵢ - rᵢ
Absolute error aᵢ  = |xᵢ - rᵢ|

Mean signed error  = SUM(eᵢ) / n
MAE                = SUM(|eᵢ|) / n
RMSE               = SQRT(SUM(eᵢ²) / n)

Pass within tolerance =
  COUNT(|eᵢ| <= approved_tolerance) / n_eligible
~~~

Different metrics reveal different insights:

- **Mean signed error** uncovers whether readings tend to run systematically high or low; positive/negative errors can cancel out.
- **MAE** shows average error magnitude without direction.
- **RMSE** reacts strongly to large errors, useful when extreme defects carry heavy impact.
- **Within-tolerance rate** directly answers the business question "how many samples are acceptable?"
- **Error by device, shift, and weight tier** surfaces systematic causes masked by overall averages.

For instance, weighing the same **1,000 g** check weight four times yields **1,010, 1,011, 1,009, 1,010 g**. The data has high precision yet roughly **+10 g** bias; under a **±5 g** tolerance, all four fail. Another device with widely scattered readings averaging near 1,000 g may have a repeatability problem.

### 7.2. Anomalies Do Not Automatically Prove Root Cause

If a scale suddenly reports **1201000 g** instead of ~1200 g, that is an **anomaly signal**. It could be a sensor failure, unit bug, parsing bug, or a genuinely heavy shipment. To determine which, you must:

1. Inspect **unit and raw sensor** value for the same sample.
2. Compare the reading against an **independent reference value**.
3. Check **pipeline mapping and deployment version**.
4. Analyze neighboring records from the same source/device/shift.
5. Verify with the data owner and record an **evidence-backed conclusion**.

An outlier algorithm, z-score, or threshold is solely an **investigation prioritization tool**, not a ground-truth label for every record.

### 7.3. Absolute and Relative Tolerance

A **±5 g** tolerance fits the example, yet may not suit all objects:

- On a **50 g** sample, 5 g equals 10%.
- On a **5,000 g** sample, 5 g equals 0.1%.

You may need weight-tiered rules, e.g., **max(minimum absolute tolerance, percentage of reference value)** or an approved device policy. When `r=0`, `|x-r|/|r|` cannot be used; specify dedicated handling instead of dividing by zero.

Important: apply a threshold only after locking down **quantity, unit, reference source, risk level, and measurement limits**; never pick 5 g arbitrarily for convenience.

## 8. Assessing Business Impact

A technical defect can lead to varying consequences:

| Discrepancy | Potential Consequence | Recommended Action |
|---|---|---|
| Typed 250 instead of 2500 g | Wrong shipping fee, routing, or label if manual field is used | Verify documents and fix input with audit |
| Sensor off by 30 g | Misclassification of parcels near tier boundaries | Check-weigh, scope samples affected by that device |
| Transformed 1201 g to 1201000 g | Extreme shipping fee, weight alert, or rejected shipment | Block output, rollback/fix mapping, and replay |
| Target NULL | Cannot bill or route by weight | Hold records needing values; trace drop point in pipeline |
| Plausible-looking wrong reading | Dashboard shows zero type/format errors | Add checks against independent reference source |
| JOIN matched wrong `sample_id` | Value may belong to a different entity | Reconcile keys and grain; check uniqueness |

To quantify impact, determine **affected subjects, time range, discrepancy values, dependent decisions, and replayability**. In example T104, the raw-to-target gap is huge, yet financial loss cannot be inferred automatically without knowing **the shipping fee formula** and whether downstream actually consumed that target.

Never fix anomalous numbers by dividing by 1,000 or substituting averages. Data correction requires **source evidence**, approved transformation logic, idempotency, and before/after audit history.

## 9. Controls Across Pipeline Layers

~~~mermaid
flowchart LR
    A["Forms / devices"] --> B["Raw landing<br/>preserve bytes and metadata"]
    B --> C["Profiling + parse"]
    C --> D["Transform per contract"]
    D --> E["Reconcile against authoritative source"]
    E --> F{"PASS / FAIL / UNKNOWN"}
    F -->|PASS| G["Serving table / publish"]
    F -->|FAIL| H["Quarantine + ticket"]
    F -->|UNKNOWN| I["Await verification / add source"]
    H --> J["Fix source or rule"]
    I --> J
    J --> K["Controlled replay"]
    K --> E
~~~

### 9.1. Rules at Each Step

| Layer | Helpful Controls | Purpose |
|---|---|---|
| **Forms** | Explicit units, input limits, document cross-checks | Reduce data-entry errors |
| **Devices** | Inspection/calibration, drift and fault monitoring | Reduce measurement errors |
| **Raw landing** | Preserve raw, timestamp, `event_id`, version, ingested count | Preserve evidence |
| **Parse / staging** | Strict regex/parsing, domain, NULL, separator checks | Separate malformed data from inaccurate facts |
| **Transform** | Unit tests, before/after comparisons, mapping versions, invariants | Prevent unit and formula bugs |
| **Reconciliation** | Compare against independent standard on same key/time | Measure true accuracy |
| **Publish** | Quality thresholds, source status, severity-based gating | Avoid publishing untrustworthy data |
| **Monitoring** | Metrics by device, channel, time, UNKNOWN rate | Detect drift and blind spots |

**Checks do not replace one another.** A record passing format checks without a reference for reconciliation should only be declared "valid format," never self-labeled "accurate."

### 9.2. Quarantine and Controlled Error Handling

When a check returns **FAIL** or **UNKNOWN**, never simply delete the row from the dataset and report pass rates on the remaining rows.

Retain:

- **Raw record** or pointer to raw data, with proper access controls.
- **Error codes:** `ENTRY_MISMATCH`, `SENSOR_OUT_OF_TOLERANCE`, `TRANSFORM_MISMATCH`, `TARGET_MISSING`, `REFERENCE_UNAVAILABLE`, `UNIT_AMBIGUOUS`.
- **Source, `device_id`, `pipeline_version`, measurement/ingestion time, `batch_id`**.
- **Reference value and verification version/source**, where permitted.
- **Actions:** block transaction, fix source value, re-measure, fix mapping, replay, or approve exception.
- **Recomputed results** linked to prior evaluations.

Whether to block an entire batch or quarantine single rows depends on **business risk**. A 1,000× weight bug used for billing may require immediately holding affected records even when overall batch pass rate remains high.

### 9.3. Monitoring Time Series, Not Just Single Records

To catch recurring defects or post-deploy shifts, persist history:

| Metric | Numerator / Denominator or Unit | Detects |
|---|---|---|
| Entry mismatch rate | Verified wrong entries / entries with standard | Entry errors by operator/form/shift |
| Sensor tolerance pass rate | Readings within tolerance / readings requiring check | Measurement drift, faulty devices |
| Transform preservation rate | Target matching raw per rule / pairs with full evidence | Mapping/unit bugs |
| End-to-end accuracy | Target passing standard / verifiable population | Impact on consumed data |
| Reference coverage | Subjects with confirmed standard / subjects needing standard | Risk of reporting only on easy-to-check subsets |
| Missing target rate | Subjects missing target / expected subjects | Completeness issues |
| Volume / freshness | Received count, expected count, last batch time | Stalled pipeline with fake high pass rate |
| Quarantine / replay count | Held count, fixed count, successful replays | Remediation effectiveness |

A source with only 30% reference coverage must not advertise 99% accuracy without stating **70% remains unverified**. Store P/F/UNKNOWN, D, source, window, rule version, sample counts, and **`PROVISIONAL/FINAL` status** for apples-to-apples comparisons over time.

## 10. Practice Exercises

### Exercise 1 — Classify Error Types

Classify each scenario and note extra evidence needed to verify:

1. Standard weighing slip shows 2,500 g; clerk entered 250 g.
2. Weighing a 1,000 g check weight three times gives 1,010, 1,011, and 1,009 g.
3. Raw records 1,201 g, yet reporting table shows 1,201,000 g, both columns labeled `g`.
4. Target value is NULL even though raw has a weight reading.
5. Both raw and target record 830 g, yet the check scale confirms 800 g.

### Exercise 2 — Metrics on Eight Samples

From the table in Section 4, compute **P/F/UNKNOWN** separately for manual entry, sensor, transform preservation, and target vs. standard within 5 g tolerance. Compute **strict pass rate** and **verified-only pass rate** for target.

### Exercise 3 — Reading Precision Correctly

A device reports 1,010, 1,011, 1,009, and 1,010 g for the same 1,000 g standard weight. Are the readings precise? Do they meet ±5 g tolerance? Why can't closeness of readings guarantee all measurements are accurate?

### Exercise 4 — Evaluating Auto-Correction

An engineer proposes "divide every target greater than 100,000 g by 1,000." State at least three risks and an auditable alternative.

### Exercise 5 — Pipeline Lineage Tracing

At landing there are 1,000 expected `sample_id`s; staging keeps 970; target has 950. Of those 950, 20 targets are NULL and 10 exceed tolerance. Do you have enough basis to conclude "accuracy = 940/950"? What must be determined first?

### Exercise 6 — Designing a DQ Rule

Draft a metric "target weight accurate against standard" specifying: grain, scope, reference standard, tolerance, PASS/FAIL/UNKNOWN, numerator/denominator, timestamp, threshold, owner, failure action, and result history.

### Suggested Answers

1. (1) **Data-entry error**; (2) **systematic measurement bias requiring calibration check**; (3) **transformation/unit violation**; (4) **missing target value**, trace pipeline; (5) **measurement mismatch against standard**, investigate device/conditions. Never blame operator or device before gathering sufficient evidence.
2. Entry **6/1/1**, sensor **7/1/0**, transform **6/1/1**, final **5/2/1**. Strict final **5/8 = 62.50%**; verified-only final **5/7 ≈ 71.43%**. Even though entry T102 was wrong, target T102 stayed within tolerance by using sensor data.
3. The readings are **precise** yet shifted by roughly +10 g, thus **failing** ±5 g; tight repeatability does not guarantee accuracy.
4. That rule could corrupt genuinely heavy parcels; mix units; erase evidence; hide mapping bugs and alter published outputs. Instead reconcile raw, unit metadata, transform version, and reference source; fix the rule with tests, replay by key, and retain audit trail.
5. **No.** 30 samples were lost before staging, 20 more before target, plus 20 NULL values. Confirm grain, the **1,000 expected subjects** denominator, reference coverage, whether the 10 violations were verified against a standard or merely breached a format bound, and PASS/FAIL/UNKNOWN counts. Never assign accuracy labels without evidence.
6. Example: **`metric_id=TARGET_WEIGHT_ACCURACY, version=1`**, scope parcels in batch with valid check reference, grain `sample_id`, PASS when `|target_g−reference_g|≤5 g`, FAIL when exceeding tolerance, UNKNOWN when target or reference is missing. Store D=P+F+Q, source/ref version, timestamp, device, segment, threshold, and owner; UNKNOWN rows must never be auto-treated as PASS.

## 11. Checklist Before Concluding Data Is "Accurate"

- [ ] Identified **consumers, decisions, entities, grain, and measurement objective**.
- [ ] Have an **independent, valid reference source** matching the exact entity and timestamp.
- [ ] Agreed on **unit, precision/scale, tolerance, and boundary operator**.
- [ ] Distinguished **data-entry, measurement, and transformation errors**, never inferring root cause solely from target.
- [ ] Retained **raw, staging, target values, pipeline version, and source/device metadata** for traceability.
- [ ] Checked **validity and completeness** separately, never equating valid format with accuracy.
- [ ] Computed **numerator, denominator, PASS, FAIL, UNKNOWN**, and scope lacking reference coverage.
- [ ] Reviewed **bias, MAE, extreme errors, drift, and segments** alongside pass rate.
- [ ] Checked **JOINs, dedup, units, locale, timezone, rounding, and dropped records** in the pipeline.
- [ ] Established **quarantine, error codes, owner, actions, and controlled idempotent replay**.
- [ ] Stored **metric history, references, versions, and business impact**.
- [ ] Avoided auto-fixing via **zero-filling, interpolation, dividing by 1,000, or deleting outliers** without evidence.

**Conclusion:** Identifying data-entry, measurement, and transformation errors requires tracing **reference truth**, **recorded values**, **device readings**, and **transformation steps**. Once causes are isolated and discrepancies measured properly, the DATA_QUALITY team can fix defects at the source, enforce pipeline controls via SQL/Java, and deliver numbers **trustworthy for business decisions**, rather than merely validly formatted values.
