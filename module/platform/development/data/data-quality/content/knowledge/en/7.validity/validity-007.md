# Validating Measurement Units, Currencies, and Representation Scales

## Lesson Objectives

In the **DATA_QUALITY** module, a value that is numerically valid by data type is not necessarily **valid in meaning**. A value of `500` can mean 500 g or 500 kg; `0.15` can mean 15%, 0.15%, or 15 basis points depending on representation. Likewise, `100000` can be interpreted accurately only when currency code, decimal precision policy, and business context are known.

This lesson in the **Validity** chapter focuses on rules for **units of measure, currencies, and representation scales**. It is an essential part of data quality across the six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—aimed at catching errors from **wrong units, scales, and semantic representations** before they propagate into reports and pipelines.

Upon completing this lesson, learners can:

1. Define **canonical units** and verify whether a measurement belongs to the right **physical dimension**.
2. Validate currency codes, decimal precision, and foreign-exchange conversion rules with explicit rate sources.
3. Distinguish `FRACTION`, `PERCENT`, and `BPS`, normalizing ratios without guessing scales.
4. Use **data profiling**, PostgreSQL, and Java to detect violations and measure validity rates.
5. Distinguish **validity** from **accuracy** and **consistency** when reconciling normalized values.
6. Make auditable block/warn, quarantine, remediation, and replay decisions for defective records.

## 1. How Are Representation Errors Data Defects?

Suppose an order system emits three fields: `weight`, `amount`, and `discount_rate`. Each value has meaning only alongside its metadata.

| Field | Source Value | Metadata | True Meaning | Risk Without Metadata |
| --- | ---: | --- | --- | --- |
| Weight | `500` | `unit = G` | 0.5 kg | May be misread as 500 kg. |
| Weight | `2` | `unit = LB` | 0.90718474 kg | May be misread as 2 kg. |
| Amount | `125.50` | `currency = USD` | 125.50 USD | May be summed directly with VND. |
| Discount rate | `0.15` | `scale = FRACTION` | 15% | May be misread as 0.15%. |
| Discount rate | `15` | `scale = PERCENT` | 15% | Multiplying by 100 again yields 1500%. |
| Discount rate | `1500` | `scale = BPS` | 15% | Treating 1500 as % violates range rules. |

In a well-designed system, **values** and **units/scales** are declared together in the data contract. Being parseable as a number never proves the data has valid meaning.

For example, a growth rate of `150%` can be valid, whereas a **150% discount** typically violates discount rules bounded between 0 and 100%. Domain bounds must therefore reflect **metric type and business semantics**, not simply a column name containing `rate`.

### 1.1. Three Questions Before Validating

- **Which physical/business quantity does the value belong to?** Mass, volume, distance, duration, currency, or dimensionless ratio?
- **Which unit/scale represents the data?** `KG`, `G`, `LB`, `VND`, `USD`, `FRACTION`, `PERCENT`, or `BPS`?
- **When and under what rules can it convert?** Mass factors may be constant; FX rates depend on timestamp, provider, and transaction type; rounding follows accounting policy.

Without answers, "guessing" from numbers corrupts data and hides root causes.

## 2. Validating Units of Measure and Physical Dimensions

### 2.1. Canonical Units and Dimensions

A **dimension** is the category of quantity being measured, for example:

| Dimension | Accepted Units in Example | Canonical Unit |
| --- | --- | --- |
| `MASS` | `KG`, `G`, `LB` | `KG` |
| `VOLUME` | `L`, `ML` | `L` |
| `LENGTH` | `M`, `CM` | `M` |
| `TIME` | `S`, `MIN` | `S` |

When business field `shipment_weight` has dimension `MASS`, `1000 ML` must be rejected even though `1000` is positive and `ML` exists in the unit dictionary. Converting volume to mass requires **density**, physical conditions, and an authoritative source; `ML` cannot simply be converted into `G`.

Illustrative conversion factors to kilograms:

\[
\text{kg} =
\begin{cases}
v & \text{if unit = KG},\\
v / 1000 & \text{if unit = G},\\
v \times 0.45359237 & \text{if unit = LB}.
\end{cases}
\]

`2 LB` yields `0.90718474 KG`. These fixed factors apply strictly to declared mass units; never reuse them across arbitrary fields named `quantity`.

### 2.2. Validating in the Right Order

1. **Completeness:** Both quantity and unit are present when required.
2. **Data type:** Can the quantity parse to an exact number? Duration columns must hold time, not mass measurements.
3. **Unit catalog:** Is the unit code in the approved catalog?
4. **Dimension:** Does the unit match the field's expected dimension?
5. **Value domain:** Must shipment weight be `> 0`, or is `0` permitted for cancelled/empty events?
6. **Conversion:** Convert to canonical units only after all checks above pass.
7. **Reconciliation:** After conversion, compare against physical measurements or authoritative sources if checking accuracy.

**Never silently coerce unfamiliar units into familiar ones.** `"lbs"` may be an approved alias for pounds only when the catalog/contract explicitly defines that canonicalization. `"LB"` differs from `"ML"` in both meaning and conversion formula.

### 2.3. Unit-of-Measure Quality Metrics

- `missing_unit_rows`: rows missing a required unit.
- `unsupported_unit_rows`: rows carrying a unit absent from the catalog.
- `wrong_dimension_rows`: rows carrying a generally valid unit of the wrong expected dimension.
- `invalid_quantity_rows`: rows whose quantity violates business range rules.
- `normalized_quantity_kg`: converted values over **records passing** relevant rules.

Separating error types clarifies whether to fix the **source**, **unit mapping**, or **business rule**; lumping everything into "invalid format" discards diagnostic insight.

## 3. Validating Currencies and Decimal Precision

### 3.1. Currency Codes Require Consistent Semantics

Transactions must carry permitted currency codes per the data contract, usually aligned with ISO 4217 or a controlled internal catalog. In this example, the system supports `VND` and `USD`. While `VNĐ` is recognizable to Vietnamese users, it must **not automatically become `VND`** without an approved alias policy.

Typical rules include:

- **Code completeness:** Records with an amount but missing currency must be flagged.
- **Supported domain:** Currency must exist in the effective catalog.
- **Product/market eligibility:** A VND-only flow must reject USD even though USD is a valid ISO code.
- **Amount precision:** Fractional digits must conform to the policy for that currency and transaction flow.
- **Effective dates:** Currency catalogs and rounding rules must be versioned if policies evolve.

In this training example, the transaction table enforces:

| Currency | Decimal Digits for Amount | Valid Value | Policy-Violating Value |
| --- | ---: | --- | --- |
| `VND` | 0 | `150000` | `9900.50` |
| `USD` | 2 | `125.50` | `125.507` |

Precision policies must derive from **system data definitions and accounting rules**. Never assume every API sends amounts identically: one API sends **major currency units**, while another sends **minor units**. `amount = 12345` in cents equals 123.45 USD; treating it as dollars introduces a 100× error.

### 3.2. Never Use Float for Monetary Measurements

For financial calculations, prefer exact decimal types like PostgreSQL `numeric` or Java `BigDecimal`. Binary types like `float`/`double` cannot represent all decimal fractions exactly, introducing drift during summation and comparisons.

**Never round an invalid-precision value just to make it "pass."** For instance, `9900.50 VND` may indicate the source sent the wrong unit or uses a different decimal convention. Verify before correcting. Rounding requires an explicit **rule, stage, and purpose** shared across reconciling parties.

### 3.3. Foreign Exchange Is Not a Fixed Unit Conversion

Unlike `g → kg`, converting `USD → VND` requires an **exchange rate from an approved source**, with matching effective timestamp and rate type. Illustrative training example:

\[
125.50\ \text{USD}
\times 25000\ \frac{\text{VND}}{\text{USD}}
= 3{,}137{,}500\ \text{VND}.
\]

**25,000 VND/USD is strictly an illustrative training rate, not a market rate.**

A reliable FX conversion records: `fx_rate_id`, `base_currency`, `quote_currency`, `rate`, `effective_from`, `effective_to`, `provider`, `rate_type`, `conversion_policy_version`, and `rounding_mode`. Converted values reconcile accurately only for the matching accounting period, snapshot, and FX policy.

A missing or expired FX quote is a **processing/reconciliation precondition failure**, never a reason to substitute an arbitrary default rate.

## 4. Validating Ratio Representations: Fraction, Percent, and Basis Points

A ratio can be expressed on multiple scales:

| Representation | 15% Expressed As | Formula to Fraction | Formula to Percent |
| --- | ---: | --- | --- |
| `FRACTION` | `0.15` | `v` | `100 × v` |
| `PERCENT` | `15` | `v / 100` | `v` |
| `BPS` (basis points) | `1500` | `v / 10000` | `v / 100` |

`1 BPS = 0.01% = 0.0001` as a fraction. Thus:

- `500 BPS = 5% = 0.05`.
- `25 BPS = 0.25% = 0.0025`.
- `0.2 PERCENT = 0.2% = 0.002`, **not 20%**.
- `0.2 FRACTION = 20%`.

The illustrative discount rate has valid domain \([0,1]\) as a fraction, equivalent to \([0,100]\) for `PERCENT` and \([0,10000]\) for `BPS`. However, **growth rates** can exceed 100%, **profit/loss margins** can be negative, and **percentage points** express arithmetic differences between two rates rather than relative percent change. Domains must match each metric's semantics.

### 4.1. Common Mistakes

**100× error:** Source sends `0.15 FRACTION`, yet the target treats it as `0.15 PERCENT`, turning a 15% discount into 0.15%.

**10,000× error:** `1500 BPS` is treated as fraction 1500, wildly exceeding valid bounds.

**Guessing from magnitude:** A system assumes numbers under 1 are fractions and numbers over 1 are percentages. That fails because `0.2 PERCENT` (0.2%) is completely valid, and values of `0` or `1` remain ambiguous across scales.

**Missing scale:** `discount_value` is populated while `discount_scale` is empty. Never auto-fill `PERCENT`, since the record may come from a fraction-based source.

**Percent vs. percentage points:** Dropping from 20% to 15% is a **5 percentage-point decrease**, whereas the relative change is `(15 - 20)/20 = -25%`; the two figures are not interchangeable.

### 4.2. Paired Value + Scale Rules

For the **optional** discount field in this example:

- Both `discount_value` and `discount_scale` are `NULL`: **no discount**, once the contract confirms this state is valid.
- Value present, scale missing: **validity error**, uninterpretable.
- Scale present, value missing: **intra-record consistency error**.
- Both value and valid scale present: compute `discount_fraction` and verify it lies in \([0,1]\).
- Scale outside `FRACTION`, `PERCENT`, `BPS`: **domain error**.

In another system, both fields being null might violate a required-field rule. That belongs to the **data contract**, not a universal rule across all tables.

## 5. PostgreSQL Practice: Profiling and Flagging Defects

All SQL below uses **PostgreSQL** syntax and runs sequentially within **one session** because it uses temporary tables. The dataset simulates 12 transaction rows; amounts are in **major currency units**, quantities are item masses, and ratios are order **discounts**.

### 5.1. Initializing Source Data

~~~sql
CREATE TEMP TABLE raw_sales (
    ingest_row_id   bigint PRIMARY KEY,
    batch_id        text NOT NULL,
    event_id        text,
    amount          numeric(18, 4),
    currency        text,
    quantity        numeric(18, 6),
    quantity_unit   text,
    discount_value  numeric(18, 6),
    discount_scale  text,
    event_at        timestamptz,
    ingested_at     timestamptz
);

INSERT INTO raw_sales (
    ingest_row_id, batch_id, event_id, amount, currency,
    quantity, quantity_unit, discount_value, discount_scale,
    event_at, ingested_at
) VALUES
    (1, 'b001', 'S001', 150000, 'VND', 2,    'KG', 0.05,  'FRACTION',
     '2026-12-09 08:00+00', '2026-12-09 08:03+00'),
    (2, 'b001', 'S002', 125.50, 'USD', 500,  'G',  500,   'BPS',
     '2026-12-09 08:05+00', '2026-12-09 08:07+00'),
    (3, 'b001', 'S003', 80000, 'VNĐ', 3,     'KG', 10,    'PERCENT',
     '2026-12-09 08:10+00', '2026-12-09 08:11+00'),
    (4, 'b001', 'S004', 9900.50, 'VND', 0.5, 'KG', 15,    'PERCENT',
     '2026-12-09 08:15+00', '2026-12-09 08:17+00'),
    (5, 'b001', 'S005', 19.99, 'USD', 2000,  'ML', 0.1,   'FRACTION',
     '2026-12-09 08:20+00', '2026-12-09 08:21+00'),
    (6, 'b001', 'S006', 50000, 'VND', -3,    'G',  0,     'FRACTION',
     '2026-12-09 08:25+00', '2026-12-09 08:27+00'),
    (7, 'b001', 'S007', 67000, 'VND', 750,   'G',  130,   'PERCENT',
     '2026-12-09 08:30+00', '2026-12-09 08:33+00'),
    (8, 'b001', 'S008', 89.00, 'USD', 2,     'LB', 25,    'BPS',
     '2026-12-09 08:35+00', '2026-12-09 08:40+00'),
    (9, 'b001', 'S009', 60000, 'VND', 1000,  'G',  0.2,   'PERCENT',
     '2026-12-09 08:45+00', '2026-12-09 08:47+00'),
    (10,'b001', 'S010', 15.70, 'USD', 2,     'KG', 0.1,   NULL,
     '2026-12-09 08:50+00', '2026-12-09 08:55+00'),
    (11,'b001', 'S011', 7.25,  'USD', 400,   'G',  NULL,  NULL,
     '2026-12-09 09:00+00', '2026-12-09 09:45+00'),
    (12,'b001', 'S012', 100000,'VND', NULL,  NULL, 20,   'PERCENT',
     '2026-12-09 09:05+00', '2026-12-09 09:07+00');
~~~

The dataset includes seven intentional defect rows: `S003` out-of-catalog currency code; `S004` fractional VND; `S005` ML used for a mass field; `S006` negative quantity; `S007` 130% discount; `S010` missing ratio scale; `S012` missing both quantity and unit. `S009` has a scale-valid **0.2%** discount that may still warrant investigation if the promotion expected 20%. `S011` arrived 45 minutes late and has both discount fields null as permitted by the illustrative policy.

### 5.2. Unit and Currency Catalogs

In production, catalogs must include versions, effective dates, owners, and approved aliases. Temporary tables make this exercise reproducible:

~~~sql
CREATE TEMP TABLE currency_rules (
    currency_code text PRIMARY KEY,
    minor_digits integer NOT NULL CHECK (minor_digits BETWEEN 0 AND 6)
);

INSERT INTO currency_rules VALUES
    ('VND', 0),
    ('USD', 2);

CREATE TEMP TABLE unit_rules (
    unit_code text PRIMARY KEY,
    dimension text NOT NULL,
    factor_to_kg numeric(18, 9)
);

INSERT INTO unit_rules VALUES
    ('KG', 'MASS', 1.000000000),
    ('G',  'MASS', 0.001000000),
    ('LB', 'MASS', 0.453592370),
    ('ML', 'VOLUME', NULL);
~~~

We intentionally include `ML` with `dimension='VOLUME'` to distinguish an **existing unit** from a **unit appropriate for a mass field**.

### 5.3. Normalizing Symbols While Preserving Raw Values

~~~sql
CREATE TEMP VIEW normalized_sales AS
SELECT
    r.*,
    NULLIF(UPPER(BTRIM(currency)), '') AS currency_code,
    NULLIF(UPPER(BTRIM(quantity_unit)), '') AS unit_code,
    NULLIF(UPPER(BTRIM(discount_scale)), '') AS scale_code
FROM raw_sales r;
~~~

Here only casing and outer spaces are normalized. **Never replace `VNĐ` with `VND`**, convert `ML` to `G`, or invent a scale on rows where it is missing. Raw values remain in the raw table for investigation.

### 5.4. Computing Per-Rule Violation Flags

~~~sql
CREATE TEMP VIEW sales_flags AS
SELECT
    n.*,
    c.minor_digits,
    u.dimension AS unit_dimension,
    u.factor_to_kg,

    (n.currency_code IS NULL OR c.currency_code IS NULL)
        AS invalid_currency,

    (n.amount IS NULL OR n.amount <= 0)
        AS invalid_amount,

    (
        c.minor_digits IS NOT NULL
        AND n.amount IS NOT NULL
        AND n.amount <> ROUND(n.amount, c.minor_digits)
    ) AS invalid_amount_precision,

    (n.quantity IS NULL OR n.quantity <= 0)
        AS invalid_quantity,

    (n.unit_code IS NULL OR u.unit_code IS NULL)
        AS missing_or_unknown_unit,

    (
        u.unit_code IS NOT NULL
        AND u.dimension <> 'MASS'
    ) AS wrong_dimension,

    (
        (n.discount_value IS NULL AND n.scale_code IS NOT NULL)
        OR (
            n.discount_value IS NOT NULL
            AND (
                n.scale_code IS NULL
                OR n.scale_code NOT IN ('FRACTION', 'PERCENT', 'BPS')
            )
        )
    ) AS invalid_discount_scale,

    CASE
        WHEN n.discount_value IS NULL OR n.scale_code IS NULL
            THEN FALSE
        WHEN n.scale_code = 'FRACTION'
            THEN n.discount_value < 0 OR n.discount_value > 1
        WHEN n.scale_code = 'PERCENT'
            THEN n.discount_value < 0 OR n.discount_value > 100
        WHEN n.scale_code = 'BPS'
            THEN n.discount_value < 0 OR n.discount_value > 10000
        ELSE FALSE
    END AS invalid_discount_range,

    CASE
        WHEN n.quantity > 0
         AND u.dimension = 'MASS'
         AND u.factor_to_kg IS NOT NULL
            THEN n.quantity * u.factor_to_kg
        ELSE NULL
    END AS quantity_kg,

    CASE
        WHEN n.discount_value IS NULL AND n.scale_code IS NULL
            THEN 0::numeric
        WHEN n.scale_code = 'FRACTION'
            THEN n.discount_value
        WHEN n.scale_code = 'PERCENT'
            THEN n.discount_value / 100
        WHEN n.scale_code = 'BPS'
            THEN n.discount_value / 10000
        ELSE NULL
    END AS discount_fraction
FROM normalized_sales n
LEFT JOIN currency_rules c
  ON c.currency_code = n.currency_code
LEFT JOIN unit_rules u
  ON u.unit_code = n.unit_code;
~~~

The query produces two kinds of outputs:

- **Violation flags**: each check returns true/false. A single record can violate multiple rules.
- **Tentative normalized values**: `quantity_kg` and `discount_fraction`. Publish these only when **all related mandatory rules pass**. For example, a 130% discount may still compute fraction 1.3 for diagnostics, yet **is not an accepted ratio**.

Using `ROUND(amount, minor_digits)`, SQL tests whether an amount has excess fractional digits; **never use the rounded value to silently overwrite raw data**. Source amount 9900.50 VND is flagged rather than turned into 9901.

### 5.5. Expanding Flags into a Violations Table and Measuring Impact

~~~sql
CREATE TEMP VIEW evaluated_sales AS
SELECT
    f.*,
    (
        f.invalid_currency
        OR f.invalid_amount
        OR f.invalid_amount_precision
        OR f.invalid_quantity
        OR f.missing_or_unknown_unit
        OR f.wrong_dimension
        OR f.invalid_discount_scale
        OR f.invalid_discount_range
    ) AS hard_failed,
    (
        f.event_at IS NOT NULL
        AND f.ingested_at IS NOT NULL
        AND f.ingested_at - f.event_at > INTERVAL '30 minutes'
    ) AS late_warning
FROM sales_flags f;

CREATE TEMP VIEW sales_violations AS
SELECT
    s.ingest_row_id,
    s.batch_id,
    s.event_id,
    v.rule_code
FROM evaluated_sales s
CROSS JOIN LATERAL (
    VALUES
        ('CURRENCY_UNKNOWN', s.invalid_currency),
        ('AMOUNT_INVALID', s.invalid_amount),
        ('AMOUNT_PRECISION', s.invalid_amount_precision),
        ('QUANTITY_INVALID', s.invalid_quantity),
        ('UNIT_REQUIRED_OR_UNKNOWN', s.missing_or_unknown_unit),
        ('WRONG_DIMENSION', s.wrong_dimension),
        ('DISCOUNT_SCALE_INVALID', s.invalid_discount_scale),
        ('DISCOUNT_RANGE_INVALID', s.invalid_discount_range)
) AS v(rule_code, violated)
WHERE v.violated IS TRUE;

SELECT rule_code, COUNT(*) AS violation_occurrences
FROM sales_violations
GROUP BY rule_code
ORDER BY rule_code;

SELECT
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE hard_failed) AS invalid_rows,
    COUNT(*) FILTER (WHERE NOT hard_failed) AS valid_rows,
    COUNT(*) FILTER (WHERE late_warning) AS late_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE NOT hard_failed)
              / NULLIF(COUNT(*), 0), 2
    ) AS valid_row_pct
FROM evaluated_sales;
~~~

Reference output:

| Rule | Records | Occurrences |
| --- | --- | ---: |
| `CURRENCY_UNKNOWN` | S003 | 1 |
| `AMOUNT_PRECISION` | S004 | 1 |
| `WRONG_DIMENSION` | S005 | 1 |
| `QUANTITY_INVALID` | S006, S012 | 2 |
| `DISCOUNT_RANGE_INVALID` | S007 | 1 |
| `DISCOUNT_SCALE_INVALID` | S010 | 1 |
| `UNIT_REQUIRED_OR_UNKNOWN` | S012 | 1 |
| **Total** | | **8 occurrences** |

There are **12 rows**, **7 rows violating at least one hard rule**, **5 rows valid** under these example rules, and **1 late row** (S011). The valid-row rate is **5/12 = 41.67%**. Total **8 violation occurrences** differs from **7 failing rows** because S012 is missing both quantity and unit. This is why affected-row counts must use `COUNT(DISTINCT ingest_row_id)` or the composite `hard_failed` flag rather than summing rule violations.

In this set, `S009` has `discount_fraction = 0.002`; if the promotional campaign expected 20%, that issue is caught by an **accuracy reconciliation against campaign terms**, not by the 0–100 range rule.

### 5.6. Cohort Profiling to Isolate Concentrated Error Sources

~~~sql
SELECT
    batch_id,
    COALESCE(currency_code, '<MISSING>') AS currency_group,
    COALESCE(scale_code, '<MISSING>') AS scale_group,
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE hard_failed) AS invalid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE hard_failed)
              / NULLIF(COUNT(*), 0), 2
    ) AS invalid_row_pct
FROM evaluated_sales
GROUP BY
    batch_id,
    COALESCE(currency_code, '<MISSING>'),
    COALESCE(scale_code, '<MISSING>')
ORDER BY batch_id, currency_group, scale_group;
~~~

Segmenting by currency and ratio scale reveals whether errors concentrate in a source sending `BPS` or a market with bad currency codes. In production, also group by `source_system`, `schema_version`, `partition`, and owner. **Never average percentages across unequally sized groups**; aggregate by summing numerators and denominators before dividing.

## 6. Safe Conversion After Validation

### 6.1. Units of Measure

For rows passing hard rules, record quantities converted to kilograms:

~~~sql
SELECT
    event_id,
    quantity,
    unit_code,
    quantity_kg
FROM evaluated_sales
WHERE NOT hard_failed
ORDER BY ingest_row_id;
~~~

Easily verifiable results:

| Event | Source Value | Canonical Value |
| --- | --- | --- |
| S001 | 2 KG | 2.000000000 kg |
| S002 | 500 G | 0.500000000 kg |
| S008 | 2 LB | 0.907184740 kg |
| S009 | 1000 G | 1.000000000 kg |

When aggregating weights, sum **values normalized within the same dimension** rather than summing `2 + 500 + 2 + 1000` and calling it kilograms.

### 6.2. Representation Ratios

~~~sql
SELECT
    event_id,
    discount_value,
    scale_code,
    discount_fraction,
    discount_fraction * 100 AS discount_percent
FROM evaluated_sales
WHERE NOT hard_failed
ORDER BY ingest_row_id;
~~~

Sample results:

| Event | Source | Fraction | Percent |
| --- | --- | ---: | ---: |
| S001 | 0.05 FRACTION | 0.05 | 5% |
| S002 | 500 BPS | 0.05 | 5% |
| S008 | 25 BPS | 0.0025 | 0.25% |
| S009 | 0.2 PERCENT | 0.002 | 0.2% |
| S011 | No discount declared | 0 (per contract) | 0% |

A sound check retains **both the original value and scale code**, since normalized `0.05` does not reveal whether it came from 5% or 500 BPS. Source values enable debugging when mappings change.

### 6.3. Foreign Currency and Exchange-Rate Timing

The example uses an **illustrative** FX rate table. Production systems must use business-approved rate feeds and specify rate type (spot, accounting, buy/sell, etc.).

~~~sql
CREATE TEMP TABLE fx_quotes (
    fx_rate_id       text PRIMARY KEY,
    base_currency    text NOT NULL,
    quote_currency   text NOT NULL,
    quote_per_base   numeric(20, 8) NOT NULL
                     CHECK (quote_per_base > 0),
    effective_from   timestamptz NOT NULL,
    effective_to     timestamptz NOT NULL,
    CHECK (effective_from < effective_to)
);

INSERT INTO fx_quotes VALUES
    ('EDU-FX-001', 'USD', 'VND', 25000.00000000,
     '2026-12-09 00:00+00', '2026-12-10 00:00+00');

SELECT
    s.event_id,
    s.amount AS original_amount_usd,
    q.fx_rate_id,
    q.quote_per_base,
    s.amount * q.quote_per_base AS amount_vnd_unrounded
FROM evaluated_sales s
JOIN fx_quotes q
  ON q.base_currency = s.currency_code
 AND q.quote_currency = 'VND'
 AND s.event_at >= q.effective_from
 AND s.event_at < q.effective_to
WHERE s.currency_code = 'USD'
  AND NOT s.hard_failed
ORDER BY s.ingest_row_id;
~~~

Example S002: `125.50 USD × 25,000 = 3,137,500 VND`. The query intentionally returns the **unrounded** value; financial publishing must apply the approved rounding and business policy. In production, also verify that **every transaction matches exactly one quote** and **no rows vanish when a quote is absent**. An `INNER JOIN` drops rows lacking a quote, masking missing FX rates. Use `LEFT JOIN` and count `missing_fx_quote_rows` prior to the quality gate.

**Having an FX rate does not prove accuracy:** the converted VND amount may still differ from accounting ledgers due to different cutoff periods, fees, refunds, or rounding rules.

## 7. Validating in Java 17+ with BigDecimal

At the application or streaming layer, Java can validate fields early. The example uses **Java 17+** with the standard library only. Its handling of units and ratio scales mirrors the SQL above, emitting stable error codes for quality reports.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;

public class MeasurementValidity {
    record Sale(
        String eventId,
        BigDecimal amount,
        String currency,
        BigDecimal quantity,
        String quantityUnit,
        BigDecimal discountValue,
        String discountScale,
        Instant eventAt,
        Instant ingestedAt
    ) {}

    record Result(
        List<String> errors,
        List<String> warnings,
        BigDecimal quantityKg,
        BigDecimal discountFraction
    ) {
        boolean hardPassed() { return errors.isEmpty(); }
    }

    private static final Map<String, Integer> MINOR_DIGITS =
        Map.of("VND", 0, "USD", 2);

    private static final Map<String, BigDecimal> TO_KG =
        Map.of(
            "KG", BigDecimal.ONE,
            "G", new BigDecimal("0.001"),
            "LB", new BigDecimal("0.45359237")
        );

    private static final Set<String> DISCOUNT_SCALES =
        Set.of("FRACTION", "PERCENT", "BPS");

    private static String normalize(String value) {
        if (value == null || value.isBlank()) return null;
        return value.strip().toUpperCase(Locale.ROOT);
    }

    static Result validate(Sale sale) {
        List<String> errors = new ArrayList<>();
        List<String> warnings = new ArrayList<>();
        String currency = normalize(sale.currency());
        String unit = normalize(sale.quantityUnit());
        String scale = normalize(sale.discountScale());

        Integer minorDigits = currency == null ? null : MINOR_DIGITS.get(currency);
        if (minorDigits == null) {
            errors.add("CURRENCY_UNKNOWN");
        }

        if (sale.amount() == null || sale.amount().signum() <= 0) {
            errors.add("AMOUNT_INVALID");
        } else if (minorDigits != null
                && sale.amount().stripTrailingZeros().scale() > minorDigits) {
            errors.add("AMOUNT_PRECISION");
        }

        if (sale.quantity() == null || sale.quantity().signum() <= 0) {
            errors.add("QUANTITY_INVALID");
        }

        BigDecimal factor = unit == null ? null : TO_KG.get(unit);
        if (factor == null) {
            errors.add("UNIT_REQUIRED_OR_WRONG_DIMENSION");
        }

        BigDecimal quantityKg =
            sale.quantity() != null && sale.quantity().signum() > 0
                && factor != null ? sale.quantity().multiply(factor) : null;

        BigDecimal discountFraction = null;
        if (sale.discountValue() == null && scale == null) {
            discountFraction = BigDecimal.ZERO;
        } else if (sale.discountValue() == null
                || scale == null || !DISCOUNT_SCALES.contains(scale)) {
            errors.add("DISCOUNT_SCALE_INVALID");
        } else {
            discountFraction = switch (scale) {
                case "FRACTION" -> sale.discountValue();
                case "PERCENT" -> sale.discountValue()
                    .divide(new BigDecimal("100"));
                case "BPS" -> sale.discountValue()
                    .divide(new BigDecimal("10000"));
                default -> throw new IllegalStateException("Unknown scale");
            };
            if (discountFraction.compareTo(BigDecimal.ZERO) < 0
                    || discountFraction.compareTo(BigDecimal.ONE) > 0) {
                errors.add("DISCOUNT_RANGE_INVALID");
            }
        }

        if (sale.eventAt() == null || sale.ingestedAt() == null) {
            errors.add("EVENT_TIME_REQUIRED");
        } else if (Duration.between(sale.eventAt(), sale.ingestedAt())
                .compareTo(Duration.ofMinutes(30)) > 0) {
            warnings.add("LATE_ARRIVAL");
        }

        return new Result(List.copyOf(errors), List.copyOf(warnings),
            quantityKg, discountFraction);
    }

    public static void main(String[] args) {
        Sale sample = new Sale(
            "S002", new BigDecimal("125.50"), "USD",
            new BigDecimal("500"), "G",
            new BigDecimal("500"), "BPS",
            Instant.parse("2026-12-09T08:05:00Z"),
            Instant.parse("2026-12-09T08:07:00Z")
        );

        Result result = validate(sample);
        System.out.println(result.hardPassed());      // true
        System.out.println(result.quantityKg());      // 0.500
        System.out.println(result.discountFraction()); // 0.05
    }
}
~~~

Note: The Java example merges **unsupported unit code** and **wrong dimension** into one error `UNIT_REQUIRED_OR_WRONG_DIMENSION` because this demo allows mass units only; SQL separates them. To guarantee equivalence across execution points, production systems must align **rule IDs**, scope, precision, catalog version, rounding, and a shared test suite.

Java `BigDecimal` prevents binary floating-point drift in money arithmetic, yet **does not pick FX rates or rounding rules**. Those decisions belong to the business contract.

## 8. Data Profiling, Anomalies, and Root-Cause Analysis

Row checks expose individual errors. **Data profiling by batch/source/partition** reveals where errors cluster:

- Rate of currency codes outside the catalog rises after an SDK update.
- A source switches from `PERCENT` to `FRACTION` without a schema notice, shifting value distributions by ~100×.
- Median weight jumps from a few kilograms to thousands of kilograms due to a `G`/`KG` mapping bug.
- Rate of VND amounts with fractional decimals spikes abnormally.
- Records rejected for `ML` in a `MASS` field climb after onboarding a new product source.
- Discount rates cluster at 0.2% when the promotional campaign expects 20%.

These signals are **investigation starting points**. Never automatically assume large shifts are errors: promotions, new product lines, or market changes can legitimately alter distributions.

### 8.1. Distinguishing Valid from Accurate

Suppose S009 records `discount_value = 0.2`, `discount_scale = PERCENT`. That is a **valid 0.2%**, not 20%. If the approved promotional campaign specifies 20%, run an **accuracy/consistency check between order data and campaign data**, such as:

~~~sql
WITH campaign_terms(event_id, approved_discount_fraction) AS (
    VALUES
        ('S009', 0.20::numeric)
)
SELECT
    s.event_id,
    s.discount_value,
    s.scale_code,
    s.discount_fraction,
    c.approved_discount_fraction
FROM evaluated_sales s
JOIN campaign_terms c
  ON c.event_id = s.event_id
WHERE NOT s.hard_failed
  AND s.discount_fraction
      IS DISTINCT FROM c.approved_discount_fraction;
~~~

The query highlights that S009 has `0.002` against the expected `0.20`. Determining which source is wrong relies on **campaign effective dates, rule version, and authoritative source**. If campaign terms lack a matching record, record `UNMATCHED` separately rather than assuming the row is accurate.

### 8.2. Dataset and Pipeline Reconciliation

After normalization, verify these invariants:

- **No unintended row loss:** raw rows = accepted + quarantined when every row must land in exactly one branch.
- **Never sum across currencies:** revenue totals require policy-backed FX conversion while retaining original values/currencies.
- **Match dimensions:** sum `quantity_kg` only across groups sharing the same physical meaning.
- **Unify ratio scales:** normalize all discounts to `FRACTION` with source metadata; never sum raw percent and BPS values.
- **Verify timing:** measure per-event latency and curated freshness rather than conflating timeliness with valid record counts.
- **Verify source volume:** 0 unit errors does not prove all events/partitions arrived; check manifests and key anti-joins for completeness.

## 9. Setting Quality Gates and Error Handling

Illustrative policy:

| Rule | Level | Severity | Action |
| --- | --- | --- | --- |
| Missing currency or currency outside catalog | Field | BLOCK | Quarantine; verify currency code at source. |
| Negative amount or wrong precision for transaction type | Field + business | BLOCK | Never auto-round or flip signs. |
| Unit outside catalog or wrong dimension | Field + data contract | BLOCK | Fix mapping or update contract under governance. |
| Discount has value without scale; rate out of range | Record | BLOCK | Require source to replay complete information. |
| Missing FX quote for reconciliation period | Relation / reconciliation | HOLD, overdue → BLOCK | Wait for valid quote feed; never guess FX rates. |
| Sharp shift in discount/weight distribution | Dataset | WARN / INVESTIGATE | Compare against baseline, campaigns, and source versions. |
| Event arrives > 30 minutes late | Process | WARN or BLOCK per SLA | Alert on backlog; recompute windows if needed. |

With **7/12 rows violating hard rules** in this example, a quality gate disallowing mandatory errors should **BLOCK** publishing the whole batch into trusted tables. If consumers allow partial publishing, clearly disclose accepted/quarantined counts, missing causes, watermarks, and replay plans. **Never publish as complete data** without evidence.

### 9.1. Handling a Unit/Scale Defect Record

1. **Detect:** log `rule_code`, `run_id`, `batch_id`, `event_id`, raw value, raw unit/scale, and snapshot.
2. **Quarantine:** keep raw values immutable or link to original payloads; never mutate directly to "improve metrics."
3. **Verify source:** inspect data contract, API version, mapping config, and business context.
4. **Fix root cause:** e.g., if a source sent `G` instead of `KG`, fix at the producer or versioned mapping; never fix by guessing from number magnitude.
5. **Idempotent replay:** reprocess by event key to avoid duplicates or stale versions.
6. **Re-measure and reconcile:** re-run all rules and reconcile weight/money/ratio sources, row counts, keys, and business totals.
7. **Release gate:** only when policy permits; waivers require an owner, expiration, and consumer impact notes.

If bad data already reached reports, identify affected dashboards, models, invoices, or APIs to recompute and remediate per organizational procedure.

## 10. Hands-on Exercise

Run the queries and Java code in this lesson, then answer:

1. **Units:** Convert `500 G`, `2 LB`, and `2 KG` to kg. Why must `2000 ML` never be auto-converted to kg?
2. **Currency:** Why is `9900.50 VND` flagged in the example? When a source sends minor units instead of major units, what metadata is required?
3. **Ratios:** Compute fraction and percent for `0.2 PERCENT`, `0.2 FRACTION`, `500 BPS`, and `25 BPS`. Explain why scales cannot be inferred from numeric values alone.
4. **Profiling:** Run `sales_violations` to confirm 8 error occurrences, 7 affected rows, and 5 rows passing hard rules; explain why S012 produces two occurrences.
5. **Contract evolution:** If products may now be sold by volume, propose updates to `expected_dimension`, catalog, and conversions rather than mapping `ML` to `G`.
6. **Accuracy reconciliation:** S009 is valid on discount scale yet differs from the assumed promotional campaign. Which quality dimension does that check belong to, and what source confirms it?
7. **Java:** Change S002 currency to `"VNĐ"` and `discountScale` to `null`; what error codes do you expect?
8. **FX conversion:** Suppose the source supplies USD/VND quotes only for the first half of the day. How should afternoon transactions lacking an effective quote be handled?
9. **Multi-currency aggregation:** Design a report combining USD and VND without summing raw amounts directly, keeping FX rates and rounding auditable.
10. **Quality gate:** Design at least three hard checks and two warnings for a pipeline handling orders with multiple units/scales; describe post-replay recomputation.

### Reference Answers

- `500 G = 0.5 KG`; `2 LB = 0.90718474 KG`; `2 KG = 2 KG`. `ML` is a volume unit, a different dimension from mass.
- `0.2 PERCENT = 0.002 FRACTION = 0.2%`; `0.2 FRACTION = 20%`; `500 BPS = 5%`; `25 BPS = 0.25%`.
- `S004` fails VND decimal precision under the example policy; `S012` is missing both quantity and unit.
- The table has **12 rows**, **8 violation occurrences**, **7 invalid rows**, **5 rows passing hard rules**, and **1 late row**.
- `S009` has a domain- and scale-valid discount, yet determining correctness against the live promotion requires reconciliation with the approved campaign at that timestamp.
- Changing S002 to `VNĐ` and clearing `discountScale` (while value remains) triggers `CURRENCY_UNKNOWN` and `DISCOUNT_SCALE_INVALID`.
- An FX rate not effective at transaction time must be treated as **missing reconciliation evidence**; never substitute the nearest quote unless explicitly permitted by contract.

## Key Takeaways

**Validity of units, currencies, and representation scales depends on both values and semantic metadata.** A properly parsed number can still carry the wrong dimension, wrong currency, wrong precision, or wrong scale. Preserve raw source data, validate against versioned catalogs/contracts, normalize via approved conversions, measure violation rates with explicit denominators, and reconcile against authoritative sources. Trustworthy data quality demands all six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
