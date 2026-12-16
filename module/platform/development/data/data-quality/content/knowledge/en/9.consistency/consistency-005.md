# Consistency of Units of Measurement, Currencies, and Time Zones

An order has weight `2.5`, amount `12.50`, and timestamp `2026-12-10 00:30`. All values are non-null, properly typed, and appear valid. Yet does that order weigh **2.5 kg or 2.5 lb**? Is the price **12.50 USD or 12.50 VND**? Was the order created at **00:30 in Vietnam or 00:30 UTC**? If two systems interpret them differently, final reports will be inconsistent even if every system ran without error.

Within the **Consistency** chapter of the **DATA_QUALITY** module, this lesson focuses on **normalizing, validating, and reconciling data with units of measurement, currencies, and time zones** as data flows across multiple sources and pipeline layers. The material connects to the other five quality dimensions: **completeness, validity, accuracy, uniqueness, and timeliness**. Learners will apply data profiling, versioned rules, SQL/PostgreSQL, Java, anomaly detection, erroneous record handling, and end-to-end quality monitoring.

> **Core message:** Consistency does not mean every system must store the same representation. What matters is that systems use **shared definitions and verified conversions** to represent the same physical quantity or point in time.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **value**, **unit**, **currency**, **exchange rate**, **true instant**, and **business date**.
2. Build a normalization contract specifying target units, conversion formulas, versions, precision, and rounding rules.
3. Detect mixed-unit data, missing currency codes, wrong FX rate versions, and timestamps lacking time zones.
4. Convert quantities, currencies, and timestamps in PostgreSQL without losing source evidence.
5. Reconcile raw → staging → fact layers to pinpoint where errors enter, rather than merely comparing row totals.
6. Use Java 17+ with `BigDecimal`, `Instant`, `OffsetDateTime`, and `ZoneId` for controlled conversions.
7. Build metrics, thresholds, `PASS/WARN/BLOCK` gates, quarantine, and monitoring to detect drift.

## 2. Consistency Is Semantic Consistency

Comparing two numbers `100` and `100` is insufficient to conclude business equality. Before comparing, you must know **what quantity is measured**, **in what unit**, **at what time**, and **through what transformations**.

| Domain | Two Seemingly Different Values | When Truly Consistent? |
|---|---|---|
| Weight | `2500 g` and `2.5 kg` | Same mass after accurate `g → kg` conversion. |
| Length | `100 cm` and `1 m` | Same quantity and reference point, accurate conversion. |
| Currency | `12.50 USD` and `312500 VND` | Supported by rate **25,000 VND/USD** matching period, source, direction, and rounding policy. |
| Time | `2026-12-10T00:30:00+07:00` and `2026-12-09T17:30:00Z` | Same absolute **instant**; calendar dates may differ by time zone. |
| Business status | `PAID` and `SETTLED` | Consistent only if the contract defines equivalence in context; never equate arbitrarily. |

**Consistency differs from accuracy:** two tables can be mutually consistent yet both rely on a wrong FX rate; matching across tables **does not prove accuracy against an authoritative source**. **Consistency differs from validity:** unit code `kg` is valid yet a record may have mistakenly recorded `kg` instead of `g`. **Consistency differs from timeliness:** a timestamp may be properly normalized yet data can still arrive too late.

### 2.1. Levels of Consistency Checks

- **Within a row:** `weight_value` pairs with `weight_unit`; `amount_value` pairs with `currency_code`; `event_at` carries enough timezone info to determine the instant.
- **Across rows:** the same event type does not mix units contrary to contract; amounts within a group are compared in the same currency; business dates are computed in a confirmed time zone.
- **Across tables/layers:** `weight_kg` in staging and fact equals the converted raw value; `amount_vnd` matches the locked rate/formula; `event_at_utc` accurately represents the source instant.
- **Across systems:** FX rates, unit tables, business calendars, and rounding policies are **properly versioned**; individual services do not choose interpretations independently.

## 3. Data Contract: What Must Be Stored Alongside Values?

A **data contract** for unit-bearing data should include:

| Attribute | Example | Why Mandatory? |
|---|---|---|
| `metric_name` and `meaning` | Package weight of order, not volumetric weight | Quantities with different meanings must not be converted and treated as the same measurement. |
| `source_value` and `source_unit` | `2500`, `g` | Preserves raw evidence and conversion factor. |
| `canonical_unit` | `kg` | Specifies the unified unit for target layers. |
| `conversion_rule_version` | `mass-conversion-v1` | Identifies factor, formula, and rounding rule used. |
| `source_currency`, `reporting_currency` | `USD`, `VND` | Prevents summing different currencies directly. |
| `fx_rate_id` and `effective_at` | FX rate table and effective timestamp | Enables reconciling the right period and rate direction. |
| `event_instant` | `2026-12-09T17:30:00Z` | Unique representation of when the event occurred. |
| `source_zone` or source offset | `Asia/Ho_Chi_Minh`, `+07:00` | Interprets local clocks; supports DST when needed. |
| `business_zone`, `business_date` | `Asia/Ho_Chi_Minh`, `2026-12-10` | Keeps period cutoffs consistent. |
| `precision`, `scale`, `rounding_mode` | 6 decimals for kg, 0 decimals for VND, `HALF_UP` | Prevents systems from rounding at different stages. |
| `batch_id`, `event_id`, `pipeline_version` | `B-001`, `E-001`, `etl-v3` | Traces the same event across layers. |

A contract must also specify how **`NULL`, unknown units, unfamiliar currencies, missing FX rates, invalid time zones, and backfills** are handled. Never replace those states with default values and let the pipeline `PASS`.

Normalization model:

```text
Raw source                     Validation + conversion                   Canonical layer
───────────────────────────────────────────────────────────────────────────────────────────
2 500 | g            ── unit dictionary + rule version ───────────────► 2.500000 | kg
12.50 | USD          ── approved USD→VND rate + rounding ─────────────► 312500 | VND
00:30 | +07:00       ── parse offset, preserve instant ───────────────► 17:30Z (previous day)
                      └─ source/canonical values + evidence ─────────► audit/lineage
                                      │
                        invalid/missing/ambiguous
                                      ▼
                         quarantine / UNKNOWN / gate
```

## 4. Units of Measurement: Same Physical Dimension, Right Conversion

### 4.1. Every Measurement Must Carry a Unit and Dimension

For mass, we can choose `kg` as the canonical unit:

| Source Unit | Factor to kg | Example |
|---|---:|---|
| `kg` | `1` | `2.5 kg = 2.5 kg` |
| `g` | `0.001` | `2500 g = 2.5 kg` |
| `lb` (international pound) | `0.45359237` | `2 lb = 0.90718474 kg` |

These are **illustrative factors fixed in the lesson contract**; if a source unit uses a different definition, confirm before applying. Never directly sum `5 kg + 250 g` via `5 + 250`. The result must be **`5.25 kg`** after normalization.

**Physical dimension** also matters: `kg` measures mass, `m` measures length, `L` measures volume. You cannot convert a volume unit into a mass unit without substance, density, and measurement conditions. Some conversions **are not simple multiplicative factors**: temperature `°C ↔ °F` has different zero points, requiring an affine formula; never model all conversions with a single multiplier.

### 4.2. Do Not Round Too Early

Suppose the source records `2 lb`. With the factor above:

```text
2 × 0.45359237 = 0.90718474 kg
```

If the target layer contract stores **6 decimal places**, the result after `HALF_UP` rounding is **`0.907185 kg`**. Do not round `0.45359237` to `0.45` before multiplying, which would produce **`0.9 kg`**, a significant error.

Good rules are:
1. Convert from **raw values at sufficient precision**.
2. Perform intermediate calculations at the needed precision.
3. **Round only at the specified step**, recording formula version and scale.
4. Reconcile differences against **target resolution** or tolerances approved by the business owner.

The examples use PostgreSQL `NUMERIC` and Java `BigDecimal` to avoid binary floating-point drift during exact decimal checks. For physical measurements, sensor error and measurement uncertainty may still exist; unit normalization **does not turn a faulty sensor into accurate data**.

### 4.3. Detecting Confused Units

Mixed-unit symptoms can be spotted via data profiling:

- `weight_unit` contains codes outside `kg/g/lb` or is `NULL`.
- A single source suddenly switches from `g` to `kg` without a new contract version.
- Median weight jumps **1,000×** after a release, suggesting gram values were labeled as kg.
- Unusual distributions by source/region/app version.

These are **signals for investigation**, not conclusive proof a record has the wrong unit. Verify against raw payloads, weighing documents, or authoritative source contracts.

## 5. Currencies: Codes, Exchange Rates, Timing, and Rounding

### 5.1. Do Not Sum Different Currencies

`100 USD + 100 VND` is not `200` of any meaningful currency. Before summing:

1. Confirm `currency_code` uses a unified representation, e.g., `USD` or `VND`, never ambiguous symbols like `$`.
2. Choose a **reporting currency**, e.g., `VND`, per consumer contract.
3. Retrieve the **correct-direction FX rate** from an authoritative rate source at the effective time.
4. Convert using `NUMERIC/BigDecimal` and **the contract's rounding rules**.
5. Preserve **original amount and currency** for reconciliation, without overwriting them with converted figures.

Example using an **illustrative rate in this lesson**, not a live market rate:

```text
12.50 USD × 25 000 VND/USD = 312 500 VND
```

The same number `12.50` in VND represents a drastically different value. Currency codes must be validated alongside numeric fields; never validate money merely with `amount > 0`.

### 5.2. Exchange Rates Require Versioning and Effective Windows

A quote typically contains:

- `from_currency`, `to_currency`, and `rate_to_target`; rate unit is **VND per 1 USD** in the example.
- `valid_from`, `valid_to` under the **[valid_from, valid_to)** convention.
- `rate_id` or `rate_version`, publishing source, calculation method, and approval status.
- Policy for using **transaction-time rate**, end-of-day rate, accounting rate, or settlement rate; this choice is a **business rule**, not inferred from technical timestamps.

Do not assume an inverse rate is `1/rate` if the source includes **bid/ask spreads**, fees, or buy/sell rate policies. Do not arbitrarily pick the "nearest rate" when an effective quote is missing unless explicitly governed; fallback rules need separate approval and flagging.

If **two overlapping quotes** exist for the same currency pair, the result is **AMBIGUOUS_RATE**; picking `MAX(rate)` or `LIMIT 1` masks reference data defects. If no quote exists, that is **MISSING_RATE**, not a rate of 1.

### 5.3. Scale and Monetary Rounding Timing

In the example, `VND` is published as whole currency units (scale `0`), `USD` is kept accurate at least to cents, and converted VND amounts are rounded **`HALF_UP` at the end of multiplication**. This is an **illustrative policy**; allowed decimal places per currency and accounting cutoffs must be confirmed and versioned by the business.

For example, line-by-line rounding can differ from rounding after order aggregation:

```text
Line 1 before rounding: 10.50 VND
Line 2 before rounding: 10.50 VND

Round per line then sum: 11 + 11 = 22 VND
Sum first then round:     ROUND(21.00, 0) = 21 VND
```

This is not merely a technical discrepancy: if one report uses formula A and the settlement ledger uses B, the two figures will not match. **A contract must explicitly define the rounding point**, rather than casually permitting a 1-dong tolerance to avoid addressing the root cause.

## 6. Time Zones: Instants, Local Clocks, and Business Dates

### 6.1. Three Concepts to Separate

- **Instant:** an absolute point in time, independent of display format. E.g., `2026-12-09T17:30:00Z`.
- **Local date-time:** a local wall-clock value, e.g., `2026-12-10 00:30`, **insufficient to determine an instant** without a valid offset or zone.
- **Business date:** the reporting date defined by the business, e.g., Vietnam date under `Asia/Ho_Chi_Minh`, not necessarily equal to the UTC date.

For example:

```text
2026-12-10T00:30:00+07:00
  = 2026-12-09T17:30:00Z

UTC Date:      2026-12-09
Vietnam Date:  2026-12-10
```

If reporting groups by `event_at::date` in UTC while the business requires Vietnam dates, orders near midnight will fall into the **wrong day**. The underlying instant remains consistent; how **business dates** are derived requires a separate rule.

### 6.2. `TIMESTAMPTZ` Differs from `TIMESTAMP` in PostgreSQL

In PostgreSQL:

- `TIMESTAMPTZ` represents an instant; when displayed, PostgreSQL uses the session timezone. It **does not store the original timezone name** as a separate column attribute.
- `TIMESTAMP WITHOUT TIME ZONE` is strictly a local date-time **lacking offset/zone**; insufficient to pinpoint an instant without context.
- `AT TIME ZONE` behaves differently depending on input type: applies a timezone to `TIMESTAMP` to produce `TIMESTAMPTZ`, or formats a `TIMESTAMPTZ` as a local `TIMESTAMP` in the requested zone.

```sql
-- An ISO string with offset identifies an instant:
SELECT
    '2026-12-10T00:30:00+07:00'::TIMESTAMPTZ
        AT TIME ZONE 'UTC' AS time_utc,
    ('2026-12-10T00:30:00+07:00'::TIMESTAMPTZ
        AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS business_date_vn;

-- Interpreting a local timestamp when the zone is explicitly specified:
SELECT
    ('2026-12-10 00:30:00'::TIMESTAMP
        AT TIME ZONE 'Asia/Ho_Chi_Minh')
        AT TIME ZONE 'UTC' AS time_utc;
```

Expected result: `time_utc` corresponds to **17:30 on 2026-12-09**, `business_date_vn = 2026-12-10`. Use literals with offsets at ingestion whenever possible; retain both source strings and zone metadata for auditing.

**Never convert timestamps by adding/subtracting a fixed number of hours across all regions.** Many places observe daylight saving time (DST) changing by date; some regions change time-zone laws over history. Use **IANA zones** such as `Asia/Ho_Chi_Minh`, `America/New_York` instead of assuming immutable historical offsets.

### 6.3. Non-Existent and Ambiguous Times Under DST

In regions observing daylight saving transitions, `local datetime + zone name` may not uniquely identify an instant:

- **Non-existent time (gap):** in `America/New_York`, `2026-03-08 02:30` falls in the skipped hour when springing forward to DST.
- **Repeated time (fold):** in `America/New_York`, `2026-11-01 01:30` occurs twice with two different UTC offsets.

If a source sends only `2026-11-01 01:30` with `America/New_York`, do not guess the offset. Require **an explicit offset, UTC instant, or approved fold/gap resolution policy**; flag ambiguous data. A library or database may silently pick one offset, yet that default behavior **never replaces a business contract**.

### 6.4. Latency Requires the Right Time Anchors

`ingested_at - event_at` can measure ingestion latency when `event_at` is the instant of a newly occurred event and both timestamps are reliable. Yet for a **historical snapshot** or backfill, that difference measures *event age*, not current delivery lag. Measure from `source_updated_at`, `source_published_at`, or the appropriate watermark per contract.

Signals worth investigating: numerous negative latencies from treating local time as UTC; latencies uniformly shifted by exactly 7 hours; or events jumping one hour right at DST transitions. Do not silently clamp negative latency to 0 as that masks timezone bugs.

## 7. Illustrative Data and End-to-End Normalization Rules

Suppose a pipeline receives new orders from `WEB` and `PARTNER`. Minimal schema:

```text
raw_order_events(
    batch_id TEXT,
    event_id TEXT,
    source_system TEXT,
    weight_value NUMERIC(20,8),
    weight_unit TEXT,        -- kg, g, lb
    amount_value NUMERIC(20,4),
    currency_code TEXT,      -- VND, USD
    event_at TIMESTAMPTZ,   -- parsed from source timestamp with offset
    event_at_original TEXT,
    source_zone TEXT,        -- source IANA zone, stored for verification
    ingested_at TIMESTAMPTZ
)

fx_rates(
    rate_id TEXT,
    from_currency TEXT,
    to_currency TEXT,
    rate_to_target NUMERIC(20,8),
    valid_from TIMESTAMPTZ,
    valid_to TIMESTAMPTZ,
    rate_version TEXT
)

normalized_order_events(
    batch_id TEXT,
    event_id TEXT,
    weight_kg NUMERIC(20,6),
    amount_vnd NUMERIC(20,0),
    event_at_utc TIMESTAMPTZ,
    business_date_vn DATE,
    conversion_version TEXT,
    fx_rate_id TEXT
)
```

Illustrative contract:

1. Key `(batch_id, event_id)` is unique in each table; a source event is published **once** per batch. Check keys before JOINing to prevent row multiplication.
2. Weight must be **>0**, unit in `kg/g/lb`, converted to kg and **rounded to 6 decimal places `HALF_UP`** when writing to target.
3. `amount_value` is a monetary amount **>0** for `SALE` orders; source currency `VND` or `USD`, reporting currency `VND`. Refunds/free orders require separate rules.
4. VND converts to VND with factor 1; USD uses **exactly one** approved `USD→VND` quote effective at the business-specified time; in this example `event_at`. If missing or multiple overlapping quotes exist, **do not publish**.
5. `amount_vnd` is rounded to whole dong via `HALF_UP` **after multiplying by the exchange rate**. Source values and rates are always saved for audit.
6. Source timestamps must include an offset determining the instant; `event_at` is stored as `TIMESTAMPTZ`. Reporting date is the date in `Asia/Ho_Chi_Minh`. Note checking that source offset matches `source_zone` when provided.
7. Exchange rates, weight formulas, rounding policies, and business-date rules are all versioned. When rules change, run in parallel on the same snapshot before releasing.

These specific assumptions give the code clear meaning; **do not treat USD/VND 25,000 in the example as a live market exchange rate**.

### 7.1. An Order Passing Through the Layers

| Field | Source Value | Canonical |
|---|---|---|
| `weight_value`, `weight_unit` | `2500 g` | `2.500000 kg` |
| `amount_value`, `currency_code` | `12.50 USD` | `312500 VND` at illustrative **25,000 VND/USD** quote |
| `event_at_original` | `2026-12-10T00:30:00+07:00` | `2026-12-09T17:30:00Z` |
| `business_date_vn` | Not yet present in raw | `2026-12-10` |
| Metadata | `source_zone=Asia/Ho_Chi_Minh` | Store conversion version, `rate_id`, and event key |

If the target table records `2500 kg`, amount `12.50 VND`, or business date `2026-12-09`, that indicates **contract inconsistency**. Trace back to the layer and version that introduced the defect.

## 8. SQL: Profiling and Controlled Conversion

Queries use **PostgreSQL 15+**. `$1` is the `batch_id` parameter supplied by the application. For large datasets, measure by locked batch or partition rather than scanning unbounded production tables.

### 8.1. Profiling Unit, Currency, and Timezone Groups

```sql
SELECT
    source_system,
    weight_unit,
    currency_code,
    source_zone,
    COUNT(*) AS rows_in_group,
    COUNT(*) FILTER (
        WHERE weight_value IS NULL OR weight_value <= 0
    ) AS invalid_weight_rows,
    COUNT(*) FILTER (
        WHERE amount_value IS NULL OR amount_value <= 0
    ) AS invalid_amount_rows,
    COUNT(*) FILTER (
        WHERE event_at IS NULL
    ) AS missing_event_time_rows
FROM raw_order_events
WHERE batch_id = $1
GROUP BY source_system, weight_unit, currency_code, source_zone
ORDER BY rows_in_group DESC;
```

Results return groups with `weight_unit` or `source_zone IS NULL` as well. Do not filter those groups out while investigating quality. After profiling, check:

- Did the `g/kg/lb` mix per source shift sharply compared to comparable batches?
- Are there `weight_unit` values outside the contract catalog?
- Is `currency_code` outside `USD/VND`?
- Does `source_zone` belong to the allowed zone list and match the source event's offset?
- Do normalized values show abnormal distribution shifts (e.g., `kg` mistakenly tagged instead of `g`)?

### 8.2. Computing Baseline Error Metrics Before Conversion

```sql
WITH flags AS (
    SELECT
        batch_id,
        event_id,
        (event_id IS NULL OR BTRIM(event_id) = '')
            AS missing_event_id,
        (weight_unit IS NULL
          OR weight_unit NOT IN ('kg', 'g', 'lb'))
            AS invalid_unit,
        (weight_value IS NULL OR weight_value <= 0)
            AS invalid_weight,
        (currency_code IS NULL
          OR currency_code NOT IN ('VND', 'USD'))
            AS invalid_currency,
        (amount_value IS NULL OR amount_value <= 0)
            AS invalid_amount,
        (event_at IS NULL) AS missing_instant
    FROM raw_order_events
    WHERE batch_id = $1
)
SELECT
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (WHERE invalid_unit) AS invalid_unit_rows,
    COUNT(*) FILTER (WHERE invalid_weight) AS invalid_weight_rows,
    COUNT(*) FILTER (WHERE invalid_currency) AS invalid_currency_rows,
    COUNT(*) FILTER (WHERE invalid_amount) AS invalid_amount_rows,
    COUNT(*) FILTER (WHERE missing_instant) AS missing_instant_rows,
    COUNT(*) FILTER (
        WHERE missing_event_id OR invalid_unit OR invalid_weight
           OR invalid_currency OR invalid_amount OR missing_instant
    ) AS distinct_invalid_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE missing_event_id OR invalid_unit OR invalid_weight
               OR invalid_currency OR invalid_amount OR missing_instant
        ) / NULLIF(COUNT(*), 0), 4
    ) AS invalid_row_pct
FROM flags;
```

A row can fail both unit **and** currency: `distinct_invalid_rows` counts only **one row**, while total rule violations may be higher. When `checked_rows = 0`, the percentage is `NULL`: report `UNKNOWN/NO_DATA` and check the manifest rather than marking `PASS`.

### 8.3. Converting Units and Money Using Effective Quotes

The query below **does not arbitrarily pick a rate** if the source has multiple valid quotes at the same time. `LATERAL` aggregates matching quotes per record to surface `quote_matches`. When the quote count is not 1, the target amount is not calculated.

```sql
WITH scoped AS (
    SELECT *
    FROM raw_order_events
    WHERE batch_id = $1
),
prepared AS (
    SELECT
        r.*,
        CASE r.weight_unit
            WHEN 'kg' THEN r.weight_value
            WHEN 'g'  THEN r.weight_value / 1000::NUMERIC
            WHEN 'lb' THEN r.weight_value * 0.45359237::NUMERIC
            ELSE NULL
        END AS weight_kg_unrounded,
        COALESCE(q.quote_matches, 0) AS quote_matches,
        q.rate_to_target,
        q.rate_id,
        q.rate_version
    FROM scoped AS r
    LEFT JOIN LATERAL (
        SELECT
            COUNT(*) AS quote_matches,
            MAX(f.rate_to_target) AS rate_to_target,
            MAX(f.rate_id) AS rate_id,
            MAX(f.rate_version) AS rate_version
        FROM fx_rates AS f
        WHERE f.from_currency = r.currency_code
          AND f.to_currency = 'VND'
          AND r.event_at >= f.valid_from
          AND r.event_at < f.valid_to
    ) AS q ON r.currency_code <> 'VND'
)
SELECT
    batch_id,
    event_id,
    CASE
        WHEN weight_value > 0 AND
             weight_unit IN ('kg', 'g', 'lb')
        THEN ROUND(weight_kg_unrounded, 6)
        ELSE NULL
    END AS weight_kg,
    CASE
        WHEN amount_value <= 0 THEN NULL
        WHEN currency_code = 'VND'
            THEN ROUND(amount_value, 0)
        WHEN currency_code = 'USD'
          AND quote_matches = 1
          AND rate_to_target > 0
            THEN ROUND(amount_value * rate_to_target, 0)
        ELSE NULL
    END AS amount_vnd,
    event_at AS event_at_utc,
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS business_date_vn,
    CASE WHEN currency_code = 'VND'
         THEN 'IDENTITY'
         WHEN quote_matches = 1 THEN rate_id
         ELSE NULL END AS applied_rate_id,
    quote_matches
FROM prepared
ORDER BY event_id;
```

**Important limitations of the illustrative query:**

- `MAX(rate_to_target)` is solely a way to carry the value through aggregation **when `quote_matches = 1`**. If 2 quotes match, never use `MAX` as the chosen quote.
- If currency is `VND`, the identity conversion requires no quote; if `USD`, `quote_matches = 0` is **missing FX rate**, and `>1` is **ambiguous FX rate**. Both must enter metrics and be handled separately.
- `event_at IS NULL` cannot produce a business date or select a time-based rate; the row must be flagged. This query does not verify whether **the source offset matches the IANA zone**; perform that check at ingestion before trusting `event_at`.
- `weight_kg/amount_vnd IS NULL` in the output **does not mean the row may be published**. A quality gate/quarantine step must block under-normalized rows, and also verify rounded amounts do not drop to 0 if the contract requires positive money.
- To guard against changes in the FX rate source, store `rate_id`, `rate_version`, conversion version, and snapshot alongside results; querying today's active rates may produce different historical results on reruns.

For production systems, enforce **non-overlapping effective windows** per currency pair and rate type, validate approval status, and exclude drafts. Those constraints complement the runtime `quote_matches` check rather than replacing it.

### 8.4. Focusing on FX Rate Defects

```sql
SELECT
    currency_code,
    COUNT(*) AS rows_in_currency,
    COUNT(*) FILTER (
        WHERE amount_value IS NULL OR amount_value <= 0
    ) AS invalid_amount_rows
FROM raw_order_events
WHERE batch_id = $1
GROUP BY currency_code;
```

The query above shows currency breakdown yet **does not measure missing/ambiguous FX quotes**; persist `quote_matches` from Section 8.3 into dedicated metrics:

- `missing_fx_rows`: `USD` with `quote_matches = 0`.
- `ambiguous_fx_rows`: `USD` with `quote_matches > 1`.
- `invalid_fx_rate_rows`: exactly one quote yet rate is non-positive or unapproved.
- `conversion_mismatch_rows`: target value differs from standard formula for the saved quote ID.

Do not group all these situations under a single "wrong money" label. A row may suffer from a source bug, reference table bug, or conversion implementation bug; remediation actions differ.

## 9. SQL: Checking Time Zones and Reconciling Across Layers

### 9.1. Verifying Business Date in Target Data

Assume `normalized_order_events` is keyed by `(batch_id, event_id)` and each record has exactly one row on both sides:

```sql
SELECT
    n.event_id,
    n.business_date_vn AS published_business_date,
    (r.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS expected_business_date
FROM normalized_order_events AS n
JOIN raw_order_events AS r
  ON r.batch_id = n.batch_id
 AND r.event_id = n.event_id
WHERE n.batch_id = $1
  AND r.event_at IS NOT NULL
  AND n.business_date_vn IS DISTINCT FROM
      (r.event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE;
```

`IS DISTINCT FROM` detects cases where target is `NULL` while expected has a value. Before this query, check **key uniqueness and key coverage across both tables**: `INNER JOIN` hides orders missing completely from one side, and one-to-many joins distort reconciled row counts.

If the business uses a period cutoff other than 00:00, such as a business day running from **06:00 today until before 06:00 tomorrow**, `::DATE` is insufficient. Convert to local datetime and apply the approved, versioned window rule.

### 9.2. Reconciling Weight Conversion

```sql
WITH expected AS (
    SELECT
        batch_id,
        event_id,
        CASE weight_unit
            WHEN 'kg' THEN weight_value
            WHEN 'g'  THEN weight_value / 1000::NUMERIC
            WHEN 'lb' THEN weight_value * 0.45359237::NUMERIC
            ELSE NULL
        END AS converted_kg
    FROM raw_order_events
    WHERE batch_id = $1
      AND weight_value > 0
      AND weight_unit IN ('kg', 'g', 'lb')
)
SELECT
    e.event_id,
    ROUND(e.converted_kg, 6) AS expected_weight_kg,
    n.weight_kg AS published_weight_kg
FROM expected AS e
LEFT JOIN normalized_order_events AS n
  ON n.batch_id = e.batch_id
 AND n.event_id = e.event_id
WHERE n.event_id IS NULL
   OR n.weight_kg IS DISTINCT FROM ROUND(e.converted_kg, 6);
```

This query checks **expected values on valid source rows** as well as missing targets for those rows. Complement it with checks for **target rows lacking source**, duplicate keys, batch status, and source error quarantine. For money, the same principle applies, using **approved rate ID/version** rather than using a newer FX table to invalidate historical results.

### 9.3. Detecting Clock/Timezone Skew via Profiling

One approach is summarizing latency and hour distributions by source:

```sql
SELECT
    source_system,
    COUNT(*) AS rows_seen,
    COUNT(*) FILTER (
        WHERE event_at IS NULL OR ingested_at IS NULL
    ) AS missing_timestamps,
    COUNT(*) FILTER (
        WHERE event_at IS NOT NULL
          AND ingested_at IS NOT NULL
          AND ingested_at < event_at
    ) AS negative_latency_rows,
    PERCENTILE_CONT(0.95) WITHIN GROUP (
        ORDER BY EXTRACT(
            EPOCH FROM (ingested_at - event_at)
        ) / 60.0
    ) FILTER (
        WHERE event_at IS NOT NULL
          AND ingested_at IS NOT NULL
          AND ingested_at >= event_at
    ) AS p95_latency_minutes
FROM raw_order_events
WHERE batch_id = $1
GROUP BY source_system;
```

This is an investigative signal. If `p95` becomes `NULL` due to having no valid timestamp pairs, report **unmeasurable**. Negative latencies and offsets clustering near 60/420 minutes help pinpoint timezone errors, yet **are insufficient to auto-fix timestamps**. You need documents, source timezone/offset, and parser versions.

## 10. Java 17+: Consistent Normalization with BigDecimal and java.time

Below is a self-contained Java example. This class **accepts only ISO timestamps with explicit offsets**, validates that the offset is legal for `sourceZone` at that local datetime, and applies a specifically selected quote rather than searching for the nearest quote. For data hitting a DST gap/fold, the source offset determines the exact instant.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Instant;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.util.List;

public final class ConsistentOrderNormalization {
    private static final ZoneId BUSINESS_ZONE =
        ZoneId.of("Asia/Ho_Chi_Minh");
    private static final BigDecimal LB_TO_KG =
        new BigDecimal("0.45359237");
    private static final BigDecimal THOUSAND =
        new BigDecimal("1000");

    public record Raw(
        String eventId,
        BigDecimal weightValue,
        String weightUnit,
        BigDecimal amountValue,
        String currencyCode,
        String isoTimestampWithOffset,
        String sourceZone
    ) {}

    public record FxQuote(
        String id,
        String fromCurrency,
        String toCurrency,
        BigDecimal vndPerSourceUnit,
        Instant validFrom,
        Instant validTo
    ) {}

    public record Canonical(
        String eventId,
        BigDecimal weightKg,
        BigDecimal amountVnd,
        Instant eventInstant,
        LocalDate businessDateVn,
        String fxRateId
    ) {}

    public static Canonical normalize(Raw r, FxQuote quote) {
        if (r == null || r.eventId() == null
                || r.eventId().isBlank()) {
            throw new IllegalArgumentException("MISSING_EVENT_ID");
        }
        if (r.weightValue() == null
                || r.weightValue().signum() <= 0) {
            throw new IllegalArgumentException("INVALID_WEIGHT");
        }
        if (r.amountValue() == null
                || r.amountValue().signum() <= 0) {
            throw new IllegalArgumentException("INVALID_AMOUNT");
        }

        BigDecimal kg;
        if ("kg".equals(r.weightUnit())) {
            kg = r.weightValue();
        } else if ("g".equals(r.weightUnit())) {
            kg = r.weightValue().divide(THOUSAND);
        } else if ("lb".equals(r.weightUnit())) {
            kg = r.weightValue().multiply(LB_TO_KG);
        } else {
            throw new IllegalArgumentException("UNKNOWN_WEIGHT_UNIT");
        }

        // Timestamp must include UTC offset. Accompanying zone is metadata
        // to verify whether the offset is valid at this local datetime.
        OffsetDateTime source =
            OffsetDateTime.parse(r.isoTimestampWithOffset());
        ZoneId zone = ZoneId.of(r.sourceZone());

        List<java.time.ZoneOffset> allowedOffsets =
            zone.getRules().getValidOffsets(source.toLocalDateTime());
        if (!allowedOffsets.contains(source.getOffset())) {
            throw new IllegalArgumentException(
                "SOURCE_OFFSET_ZONE_MISMATCH_OR_DST_GAP"
            );
        }

        Instant instant = source.toInstant();
        BigDecimal convertedVnd;
        String rateId;

        if ("VND".equals(r.currencyCode())) {
            convertedVnd = r.amountValue();
            rateId = "IDENTITY";
        } else if ("USD".equals(r.currencyCode())) {
            if (quote == null
                    || !"USD".equals(quote.fromCurrency())
                    || !"VND".equals(quote.toCurrency())
                    || quote.vndPerSourceUnit() == null
                    || quote.vndPerSourceUnit().signum() <= 0
                    || quote.validFrom() == null
                    || quote.validTo() == null
                    || instant.isBefore(quote.validFrom())
                    || !instant.isBefore(quote.validTo())) {
                throw new IllegalArgumentException(
                    "MISSING_OR_INVALID_FX_QUOTE"
                );
            }
            convertedVnd = r.amountValue()
                .multiply(quote.vndPerSourceUnit());
            rateId = quote.id();
        } else {
            throw new IllegalArgumentException("UNKNOWN_CURRENCY");
        }

        BigDecimal publishedVnd =
            convertedVnd.setScale(0, RoundingMode.HALF_UP);
        if (publishedVnd.signum() <= 0)
            throw new IllegalArgumentException(
                "NON_POSITIVE_PUBLISHED_AMOUNT"
            );

        return new Canonical(
            r.eventId(),
            kg.setScale(6, RoundingMode.HALF_UP),
            publishedVnd,
            instant,
            instant.atZone(BUSINESS_ZONE).toLocalDate(),
            rateId
        );
    }

    public static void main(String[] args) {
        Raw example = new Raw(
            "E-001",
            new BigDecimal("2500"),
            "g",
            new BigDecimal("12.50"),
            "USD",
            "2026-12-10T00:30:00+07:00",
            "Asia/Ho_Chi_Minh"
        );

        FxQuote fx = new FxQuote(
            "USD-VND-DEMO-001",
            "USD", "VND",
            new BigDecimal("25000"),
            Instant.parse("2026-12-01T00:00:00Z"),
            Instant.parse("2026-12-31T00:00:00Z")
        );
        System.out.println(normalize(example, fx));
        // 2.500000 kg, 312500 VND,
        // event instant 2026-12-09T17:30:00Z,
        // business date 2026-12-10.
    }
}
```

**Production deployment conditions:**

- `FxQuote` must be **selected from approved quotes and verified to be the sole matching quote** before passing into the method. The method does not detect overlapping database quotes on its own.
- Never use `new BigDecimal(double)` for FX rates or money; store decimal values from trustworthy sources, specifying scale and rounding policy.
- `OffsetDateTime.parse` requires strings with an offset. If a source sends only local time and IANA zone, add a dedicated validation and **gap/fold** arbitration step rather than guessing silently.
- The example does not persist quarantine records or mark the batch `PASS`. The application must catch and attach `reason_code`, `event_id`, and `batch_id` to failed records, and also verify **completeness, uniqueness, quote validity, SLA, and reconciliation**.
- VND identity conversion and USD/VND quotes are only part of a monetary system; multi-currency, fees, bid/ask spreads, and refunds may require extended contracts.

## 11. Measurement, Thresholds, and Change Governance

### 11.1. Recommended Metric Set

| Metric | Calculation / Scope | Issue Detected |
|---|---|---|
| `unknown_unit_rows` | Count of out-of-catalog or `NULL` units | Source sending unfamiliar/missing measurement codes |
| `invalid_magnitude_rows` | Count of out-of-domain measurements, e.g., ≤0 | Business-invalid values |
| `unit_conversion_mismatch_rows` | Count of canonical rows differing from locked formula | Mapping, factor, or rounding bug |
| `invalid_currency_rows` | Count of blank/disallowed currency codes | Mixed or missing currencies |
| `missing_fx_rows` / `ambiguous_fx_rows` | Count of 0 or >1 effective quotes | Missing/overlapping FX reference data |
| `amount_reconciliation_difference_vnd` | Total gap against approved source | Monetary discrepancy after conversion/reconciliation |
| `invalid_timezone_rows` | Unparseable timestamp, offset-zone mismatch, DST gap | Loss of event instant meaning |
| `business_date_mismatch_rows` | Target date differs from business-zone date | Mis-bucketed reporting period |
| `negative_latency_rows`, `p95_latency_minutes` | Event instant relative to ingestion time | Clock skew or slow pipeline signal |
| `conversion_unknown_rows` | Rows unable to normalize due to missing required factors | Data requiring remediation/quarantine |
| `source_to_target_key_mismatch` | Valid source keys missing at target or vice versa | Dropped, extra, or multiplied rows |

Every rate should be stored with **numerator, denominator, source segment, and rule version**:

```text
invalid_unit_pct
    = 100 × unknown_unit_rows / checked_rows
```

If `checked_rows=0`, the rate is undefined; a batch expected to contain data that returns 0 rows needs **NO_DATA**, never treated as passing quality. For critical defects, store both **row count** and **monetary or weight impact**; one mis-scaled unit record can outweigh thousands of normal records.

### 11.2. Applying Risk-Based Quality Gates

| Check | Illustrative Condition | Action |
|---|---|---|
| Weight unit required, known, and convertible | `unknown_unit_rows = 0` | **BLOCK** affected rows/sets if used for freight billing |
| Currency code and unique effective quote | `invalid_currency = missing_fx = ambiguous_fx = 0` | **BLOCK** published amounts when VND cannot be determined |
| Monetary reconciliation per contract | Discrepancy = 0 VND or approved tolerance | **BLOCK** settlement reports on mismatch |
| Source timezone resolves an instant | `invalid_timezone_rows = 0` | **BLOCK** SLA/daily reports if timestamps are ambiguous |
| Business date | `business_date_mismatch_rows = 0` | **BLOCK** period-partitioned data on violation |
| Value distribution shift vs baseline | E.g., abnormal spike in median weight | **WARN and investigate**; escalate only on confirmed risk |

The conditions above are **illustrative**. `PASS/WARN/BLOCK` must be governed by policy, versioning, and approval from data owners/consumers. Never let good average metrics "offset" a critical currency or timezone defect.

### 11.3. Incident Handling Workflow

1. **Detect:** profiling and quality gates identify source, `event_id`, batch, metric, threshold, and version.
2. **Isolate:** compare unit/currency/zone codes by source, region, app version, hour, and batch; check for recent deploys, schema changes, or FX feed changes.
3. **Verify:** inspect payloads, weighing slips, financial ledgers, approved FX tables, and event time logs. Do not guess from unusual values alone.
4. **Quarantine:** preserve raw records and `reason_code`; avoid defaulting missing values to `kg`, `VND`, or `UTC`.
5. **Fix at the right place:** identify whether the root cause is input, mapping, FX rate, timezone parser, or JOIN logic; release a new rule/contract version if definitions changed.
6. **Idempotent replay:** reload the right batch, verify keys, reconcile conversions, manifests, money, business dates, and SLAs.
7. **Post-fix monitoring:** compare before/after metrics, monitor for recurrence, and verify consumer impact; record approver, timestamp, and evidence.

When reporting "fixed," be transparent that **proper normalization does not by itself prove the source is accurate**. For instance, if the source mistakenly labels `g` values as `kg`, the system converts faithfully to the wrong label while results still diverge from reality; verify against physical weighing/source evidence.

## 12. Practice Exercises with Answers

Suppose the contract uses canonical unit `kg` (6 decimal places), reporting currency `VND` (0 decimal places, `HALF_UP`), and business date in `Asia/Ho_Chi_Minh`. The illustrative and approved `USD→VND` quote for the event timestamps is **25,200 VND/USD**.

Events:

| Event | Source Weight | Source Money | Source Timestamp |
|---|---|---|---|
| A | `2500 g` | `12.50 USD` | `2026-12-10T00:30:00+07:00` |
| B | `2 lb` | `5.25 USD` | `2026-12-10T08:00:00+07:00` |
| C | `1.5 kg` | `100000 VND` | `2026-12-10T23:30:00+07:00` |
| D | `2000`, missing unit | `8 USD` | `2026-12-10T09:00:00+07:00` |
| E | `1 kg` | `6 USD` | `2026-11-01 01:30` in `America/New_York`, no offset |

**Tasks:**

1. Convert weights A, B, and C to kg. For B, round to 6 decimal places.
2. Convert amounts A, B, and C to VND using the stated quote and policy. Compute the total amount **for rows A/B/C only**.
3. Determine the UTC instant and Vietnam business date for A and C. Why does A's UTC date differ from its business date?
4. Should D and E be auto-published? What information is each row missing to normalize properly?
5. If two `USD→VND` FX quotes overlap in effective window for A, can you pick the higher quote and mark PASS?
6. List checks required before concluding normalized data is consistent with raw and accurate for end-of-day reporting.

### Reference Answers

1. A: `2500 g / 1000 = 2.500000 kg`. B: `2 × 0.45359237 = 0.90718474 kg`, rounded to **`0.907185 kg`**. C: **`1.500000 kg`**.
2. A: `12.50 × 25200 = 315000 VND`. B: `5.25 × 25200 = 132300 VND`. C: **100000 VND**. Sum A+B+C is **`315000 + 132300 + 100000 = 547300 VND`**. This uses the illustrative quote, not a real market rate.
3. A: `2026-12-09T17:30:00Z`, Vietnam date **2026-12-10**. C: `2026-12-10T16:30:00Z`, Vietnam date **2026-12-10**. A occurs just after midnight in Vietnam while still on the previous calendar day in UTC.
4. D lacks **`weight_unit`**, making it impossible to know if `2000` is grams, kg, or another unit; quarantine/require evidence. E gives only local time `2026-11-01 01:30` in `America/New_York`, which is a **DST repeated hour (fold)**; source offset or instant is required to identify a single instant. Never publish by default.
5. **No.** Two valid quotes at the same time constitute an **AMBIGUOUS_RATE** error. You need an approved quote-selection rule and rate ID, or fix the reference table before rerunning.
6. Verify raw/normalized share **the same snapshot and unique keys**, no dropped/extra rows, valid unit/currency/zone codes, correct quote direction/effective window/version, proper scale and rounding, `event_at_utc` equivalent to source instant, `business_date_vn` per business zone, and reconcile money/weight against reference evidence as needed. Inspect quarantined records as well, not only published rows.

## 13. Key Takeaways

To guarantee consistency when multiple sources use **different units of measurement, currencies, and time zones**, preserve **raw values and metadata**, define **canonical units/currencies/zones**, apply **versioned formulas and FX rates**, round at the right step, distinguish **instants from business dates**, and reconcile on the same data keys across the pipeline. Records missing units, FX rates, or offsets must never pass via defaults. Consistency is proven through **contracts, measurement outputs, conversion evidence, and traceability** — not because final numbers happen to look plausible.
