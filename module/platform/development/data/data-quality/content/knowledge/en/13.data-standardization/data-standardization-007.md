# Standardizing Measurement Units, Currencies, and Conversion Rules

> **Chapter:** Data Standardization  
> **Module:** DATA_QUALITY  
> **Goal:** Design measurement-unit and currency standardization and conversion with **accurate semantics, versioned policies, effective dates, arithmetic precision, and traceability**. Learners practice data profiling, rule specification, completeness/validity/accuracy/consistency checks, handling unconvertible records, building PostgreSQL SQL and Java 17 implementations, and pipeline monitoring.

## 1. Why "Converting to One Common Unit" Is Not Enough

A sales and shipping platform receives data from multiple sources:

| Source | Original Fields | Values | Reporting Requirement |
| --- | --- | --- | --- |
| Warehouse A | `weight_value`, `weight_unit` | `1250`, `G` | Weight in kilograms (kg). |
| Warehouse B | `weight_value`, `weight_unit` | `1.25`, `KG` | Weight in kilograms (kg). |
| Carrier | `length_value`, `length_unit` | `120`, `CM` | Length in meters (m). |
| Sensor | `temperature_value`, `temperature_unit` | `98.6`, `DEG_F` | Temperature in Celsius (°C). |
| International Store | `amount`, `currency` | `49.99`, `USD` | Reporting value in VND. |

Merely renaming columns to `standard_value` can make data look uniform while actually being wrong:

- `1250 G` and `1.25 KG` represent the **exact same mass**, not two different quantities.
- `120 CM` converts to **1.2 m**, not 120 m. Yet `120 CM2` (area) **cannot** use the same factor as `cm` (length).
- `98.6 DEG_F` equals **37 DEG_C**, requiring an **affine offset** in the formula; multiplying by a ratio alone is wrong.
- `49.99 USD` can convert to VND at an **illustrative exchange rate**, yet the output is meaningful only with the **rate source, effective date, rate type, and rounding policy**.
- Monetary amounts sharing the VND code can still differ semantically: **pre-tax price, post-tax price, amount receivable, and amount collected** are not always directly comparable.

**Standardization is not mere formatting cleanup.** Its goal is bringing multi-source data into a comparable representation **without losing the meaning of quantities, events, and evidence**.

## 2. Distinguishing Normalization, Conversion, Validation, and Reconciliation

| Concept | Question | Example |
| --- | --- | --- |
| **Representation normalization** | How should the same concept have a unified code/data type? | Convention mapping `"kg"`, `"KG"` → `KG` via an approved alias table. |
| **Unit conversion** | By which formula do we convert from source unit to target unit? | `1250 G → 1.250 KG`. |
| **FX conversion** | What is a currency's value in another currency at a specific rate? | `49.99 USD × 25,000 VND/USD = 1,249,750 VND` **using an assumed rate**. |
| **Validity** | Are the value, unit code, or currency code permitted? | `WEIGHT_UNIT = FURLONG` is absent from the system's weight code set. |
| **Accuracy** | Does the converted value accurately reflect the original/receipt? | Converting `1250 G` into `12.5 KG` is a calculation defect. |
| **Consistency** | Do systems apply the same representations/rules and reconcile? | Report A uses transaction-date FX while B uses close-date FX without disclosing the difference. |
| **Timeliness** | Are FX rates, code tables, and standardized outputs ready on schedule? | Day D rate fixing is unpublished yet the reporting job already completed. |

Standardization **must never auto-"fix into validity"** an unidentified value. If a source sends `unit = "LB?"` and it is unclear whether it means pounds of mass or an internal label, consult the contract or owner rather than guessing a multiplier.

### 2.1. Preserving Original Values to Explain Outputs

A standardized record should retain at least:

- **Original value and code:** `raw_value`, `raw_unit` or `raw_amount`, `raw_currency`.
- **Quantity semantics:** mass, length, area, volume, absolute temperature, temperature difference, pre/post-tax money...
- **Target value and unit:** `normalized_value`, `canonical_unit` or `converted_amount`, `target_currency`.
- **Applied rules:** `rule_id`, `policy_version`, `unit_catalog_version` or `rate_set_version`.
- **Rule selection timestamp:** `event_at`, `fx_fixing_date`, `effective_at`.
- **Calculation details:** factor, offset, exchange rate, conversion direction, precision, scale, rounding mode.
- **Evidence:** code/rate table source, reference record, readiness/watermark, `run_id`.
- **Outcome:** `PASS`, `FAIL`, `INSUFFICIENT_DATA`, `NOT_APPLICABLE`, and `reason_code`.

Sensitive details need not be dumped into open logs; store references pointing to an access-controlled evidence store.

## 3. Measurement Units: Verify *Dimension* Before Computing

**Dimension** is the physical nature of a quantity: *mass*, *length*, *area*, *volume*, time, temperature, energy... Two units convert directly only when they share the **same quantity type** and compatible semantic contracts.

| Source Value | Target Unit | Conversion | Reason |
| --- | --- | --- | --- |
| `1250 G` | `KG` | `1250 / 1000 = 1.25 KG` | Same mass dimension. |
| `12 CM` | `M` | `12 / 100 = 0.12 M` | Same length dimension. |
| `2500 CM2` | `M2` | `2500 / 10000 = 0.25 M2` | Area converts by the **square** of the length factor. |
| `2500000 MM3` | `M3` | `2500000 / 1000000000 = 0.0025 M3` | Volume converts by the **cube** of the length factor. |
| `98.6 DEG_F` | `DEG_C` | `(98.6 - 32) × 5 / 9 = 37 DEG_C` | Absolute temperature requires an offset. |
| `10 KG` | `M` | **Cannot convert directly** | Mass and length have different dimensions. |
| `5 L` | `KG` | **Insufficient data** | Requires substance density and conditions; not a pure unit conversion. |

For example, `2500000 MM3` is 2.5 million cubic millimeters, equal to 0.0025 cubic meters; avoid confusing `MM` (millimeter) with numeric notation or product codes.

### 3.1. Unit Identifiers Need a Formal Catalog

Each unit in the catalog should include:

| Attribute | Example | Purpose |
| --- | --- | --- |
| `unit_code` | `G`, `KG`, `CM`, `M`, `DEG_F`, `DEG_C` | Stable code inside the system. |
| `dimension` | `MASS`, `LENGTH`, `TEMPERATURE_ABSOLUTE` | Prevents cross-dimension conversions. |
| `canonical_unit_code` | `KG`, `M`, `DEG_C` | Standard target per policy and metric. |
| `formula_kind` | `MULTIPLICATIVE`, `AFFINE` | Indicates whether an offset is used. |
| `factor` and `offset` | `1/1000`, `-160/9` in corresponding transform | Enables reproducible calculations. |
| `valid_from`, `valid_to` | Version validity interval | Supports evolving conventions and sources. |
| `catalog_version`, `status` | `units-v3`, `APPROVED` | Governance and auditing. |

These codes are **illustrative learning-system codes**; production setups may adopt other code sets (such as UN/CEFACT or UCUM). Never treat unapproved aliases (like `"T"` or `"oz"`) as unambiguous units when they can carry multiple meanings.

### 3.2. Multiplicative vs. Affine Formulas

For length/mass within the same dimension, typically:

```text
canonical_value = raw_value * conversion_factor

1250 G * (1 KG / 1000 G) = 1.25 KG
12 CM * (1 M / 100 CM) = 0.12 M
```

For absolute temperature:

```text
DEG_C = (DEG_F - 32) * 5 / 9
      = (DEG_F * 5 - 160) / 9

98.6 DEG_F -> (98.6 * 5 - 160) / 9 = 37 DEG_C
```

A lossless way to store rational coefficients is:

```text
canonical_value =
    (raw_value * factor_numerator + offset_numerator)
    / factor_denominator
```

For `G -> KG`: `numerator=1`, `denominator=1000`, `offset=0`. For `DEG_F -> DEG_C`: `numerator=5`, `denominator=9`, `offset_numerator=-160`.

**Never use the absolute-temperature affine formula to convert temperature differences.** A delta of `9 DEG_F` equals a delta of `5 DEG_C` (multiply by `5/9`, **do not subtract 32**). Separate `TEMPERATURE_ABSOLUTE` from `TEMPERATURE_DIFFERENCE` in quantity types/rules.

### 3.3. Not Every Standardization Is Linear Math

- **Packaging units:** `1 BOX = 12 PCS` holds only for a specific SKU configuration version and box count; never assume globally for every `BOX`.
- **Volume to mass:** requires density, material, and temperature/conditions; without them, mark insufficient data.
- **Timezones:** converting `local datetime` to UTC requires offsets/zones and DST ambiguity rules; never subtract a fixed hour count across all records.
- **Context-dependent units:** power vs. energy, or time vs. transaction counts cannot convert via fixed factors.
- **Identifiers:** `"000123"` is a code, not a measured quantity; casting to integer strips meaning.

When conversion depends on SKU, location, or time-varying reference data, govern **context keys** and effective dates just like FX rates.

## 4. Currencies: More Than Changing `USD` to `VND`

Currency conversion requires distinguishing:

1. **Base/source currency code** and **quote/target currency code**.
2. **Monetary amount** and its business definition: gross revenue, net revenue, receivable, settled cash, refund...
3. **Quote direction**: `1 USD = 25,000 VND` differs from `1 VND = 25,000 USD`.
4. **Rate source and type**: posted rate, execution rate, reporting rate, accounting rate, buy/sell; must be organization-approved.
5. **Effective date/time**: order time, posting date, settlement time, or reporting period? Never default to `CURRENT_DATE`.
6. **Precision/rounding rules**: line-level vs. total rounding, target currency decimal places, `HALF_UP` or other policy.

### 4.1. Reading Exchange Rates and Computing Examples

In this lesson, assume:

```text
base_currency = USD
quote_currency = VND
rate = 25000 VND / 1 USD      # ASSUMED rate for teaching, not a live market rate

amount_in_VND = amount_in_USD * rate
49.99 USD * 25000 = 1,249,750 VND
```

This merely illustrates arithmetic. Operational pipelines must use **rates with approved sources, effective dates, rate types, and versions**. Never hardcode 25,000 as a default, and never pull today's rate when reprocessing historical transactions.

### 4.2. Currency Codes and Decimal Places

Currency codes like `USD` or `VND` must be checked against an **active currency catalog** (e.g., ISO 4217-based, version-managed). Decimal places and posting rules must follow **approved parameters**; never assume every currency uses two decimal places.

In an illustrative contract:

- USD arrives in major units with **2** decimal places.
- Reporting VND is stored as integer VND (**scale = 0**).
- `49.99 USD` satisfies the contract; `49.999 USD` must be flagged as **exceeding source precision**, never silently rounded away to avoid errors.
- Exchange rates can carry many decimal digits even if the target currency uses scale 0; **do not round the FX rate prior to multiplying** unless policy permits.

These scales and rounding choices are **teaching conventions**, not substitutes for an organization's or jurisdiction's accounting/tax rules.

### 4.3. Never Auto-Invert Exchange Rates

If the system holds `USD -> VND`, do not blindly derive `VND -> USD` as `1/rate` and treat it as an official buy/sell rate. Bid/ask spreads, fees, fixing sources, and rounding make the two directions differ.

Likewise, cross-rates like `EUR -> USD -> VND` are valid only if **permitted by policy**, aligned in source/period, and verified for error bounds. **Missing an approved currency pair** must yield pending or reference-error states rather than picking the closest popular rate to keep the pipeline running.

### 4.4. Use the Right Timestamp for Each Purpose

| Purpose | Typical Prescribed Rate Date | What to Confirm |
| --- | --- | --- |
| Daily reporting for day D | Day D reporting rate | Which timezone defines day D, and which fixing source? |
| Ledger transaction | Transaction date or posting date | Organizational policy, version, period-close status. |
| Settlement | Actual settlement timestamp | Payment processor's reconciliation rate, fees, and buy/sell side. |
| Provisional dashboard | Latest **policy-permitted** rate | Labeled provisional or allowed for official publication? |
| Historical backfill | Rate from the **matching historical period** | Never overwrite with current rate; retain source/version. |

A single record can legitimately carry **multiple converted amounts for distinct purposes**. Name them distinctly (e.g., `reporting_amount_vnd`, `settlement_amount_vnd`) with policies attached; never put them all in generic `converted_amount` and compare apples to oranges.

## 5. Rounding Rules and Exact Arithmetic

### 5.1. Why Not Use `float`/`double` for Money?

Binary floating-point cannot represent all decimal fractions accurately. Thus `0.1 + 0.2` may not equal exact `0.3` in binary representation. Across financial reports, tiny errors accumulate over thousands of rows or break reproducibility across systems.

**Sound alternatives:**

- PostgreSQL `NUMERIC(p,s)` or `NUMERIC` with an explicit precision policy.
- Java `BigDecimal` constructed from **decimal strings**, never arbitrary `new BigDecimal(double)`.
- Integer minor-unit representations (`long`/`bigint`) when the contract fixes exponent, value bounds, and overflow safety.

To avoid intermediate overflow in large conversions, use `NUMERIC`/`BigDecimal` for intermediate math and validate target column bounds before writing.

### 5.2. Rounding Stage Matters as Much as Rounding Mode

Suppose three lines are **1.01 USD** each at an illustrative rate of **25,050 VND/USD**, rounding VND to integers via `HALF_UP`.

```text
Method A — convert and round per line:
1.01 * 25050 = 25300.50 -> 25301 VND
3 lines -> 25301 * 3 = 75903 VND

Method B — sum USD first, then convert/round once:
1.01 * 3 = 3.03 USD
3.03 * 25050 = 75901.50 -> 75902 VND

Delta: 1 VND.
```

Both results obey **two different policies**. Neither can be immediately declared wrong. Contracts must specify **rounding at the line, invoice, or report-total stage**, plus how residuals are allocated if totals must reconcile.

### 5.3. Rounding, Scale, and Tolerances

- `scale`: number of fractional digits retained in the result.
- `rounding_mode`: e.g., `HALF_UP`, `HALF_EVEN`, `DOWN`. Chosen by policy, not personal preference.
- `rounding_stage`: upon multiplying rate, after summing lines, or when emitting reports.
- `precision`: total representable digits; validate prior to storage.
- `tolerance`: allowable reconciliation delta, used only with business/measurement justification.

In PostgreSQL, `ROUND(numeric, scale)` follows `numeric` rounding rules; in Java, specify `RoundingMode` explicitly. **Never assume all tools, OSes, or numeric types share default rounding behavior.** Write shared test cases for midpoint ties, negatives, very large numbers, and high-precision rates.

**Never round to hide accuracy defects.** If the contract requires `49.99 USD` and the source sends `49.999 USD`, trigger an independent `FAIL` precision rule or investigate rather than turning it into `50.00` and reporting pass.

## 6. Governing Catalogs and Conversion Validity Periods

Even a conversion like "`g = kg/1000`" that rarely changes should record versions and rule provenance. **Policy-dependent** conversions (BOX/PCS, FX rates, packaging specs, tax rates, code mappings) strictly require effective periods.

### 6.1. Unit Catalog

Illustrative reference table design:

```text
ref_unit_transforms(
    unit_catalog_version,
    unit_code,
    dimension_code,
    canonical_unit_code,
    factor_numerator,
    factor_denominator,
    offset_numerator,
    valid_from,
    valid_to,
    approval_status
)
```

Conversion convention:

```text
canonical_value =
    (raw_value * factor_numerator + offset_numerator)
    / factor_denominator
```

Key constraints:

- `factor_denominator > 0`; `factor_numerator` must be non-null with sign/monotonicity consistent with the measured quantity.
- No **overlapping active rules** for the same `unit_catalog_version + unit_code + dimension + target` when only one formula is permitted.
- `valid_to` uses a half-open bound `[valid_from,valid_to)` to prevent boundary overlaps at version switches.
- Use only `APPROVED` rules; unapproved aliases must be classified separately.
- If multiple target units exist per purpose, **target must belong to the policy key**; never pick an arbitrary row.

### 6.2. FX Rate Catalog

```text
ref_fx_rates(
    rate_set_version,
    base_currency,
    quote_currency,
    fixing_date,
    rate_type,
    rate,
    source_provider,
    approval_status,
    published_at
)
```

Catalog contracts may list historical rows across pairs/types/periods, yet **at most one approved row** may match after pinning a version. Require:

- `rate > 0`, non-NULL, explicit quote direction.
- Valid currency codes for that effective period.
- `APPROVED` rates with trusted provenance; never pick draft rates.
- `fixing_date` derived from the **prescribed business calendar and timezone**, never blindly `DATE(ingested_at)`.
- Period-locking or versioning after financial close; historical rate fixes require new versions and a restatement workflow.
- **Reference readiness**/manifest metadata: having some rows in the table does not prove every required currency pair is present.

### 6.3. Diagram of the Two Conversion Tracks

```mermaid
flowchart TD
    A["Raw value + raw unit/currency + context"] --> B{"Numbers, fields & scope parse?"}
    B -->|No| C["Parse/completeness rule FAIL; conversion U"]
    B -->|Yes| D{"Measurement unit or currency?"}
    D -->|Measurement unit| E["Lookup metric policy + dimension + version"]
    D -->|Currency| F["Lookup currency code + FX policy + fixing date"]
    E --> G{"Catalog ready & unique formula?"}
    F --> H{"Rate set ready for pair/date/type?"}
    G -->|No| I["INSUFFICIENT_DATA + recheck"]
    H -->|No| I
    G -->|Yes, banned unit/wrong dimension| J["FAIL validity rule"]
    H -->|Yes, disallowed currency| J
    G -->|Yes, valid| K["Decimal/rational conversion"]
    H -->|Yes, valid| L["BigDecimal FX * rate"]
    K --> M["Round per policy + check precision"]
    L --> M
    M --> N["Store raw + normalized + lineage"]
    N --> O["Reconcile, metrics, monitoring, publish"]
```

**Important note:** when a rate set is marked ready yet **lacks a required currency pair**, that can be a `FAIL` on the **FX rate coverage rule**, while the transaction awaiting conversion receives `INSUFFICIENT_DATA` on the **conversion rule**. Separating the two rules avoids blaming source transactions for missing reference data.

## 7. Outcome States and Error Reason Codes

For crisp classification, report outcomes **per rule**:

| Rule or Scenario | `PASS` | `FAIL` | `INSUFFICIENT_DATA` | `NOT_APPLICABLE` |
| --- | --- | --- | --- | --- |
| `MEASUREMENT_UNIT_ALLOWED` | Unit exists in code set with matching dimension. | Unit prohibited or wrong dimension **when catalog is complete**. | Catalog unverified or context missing to determine dimension. | Metric is unitless per policy. |
| `MEASUREMENT_CONVERSION` | Valid formula applied; output computed and rounded properly. | Evidenced formula error or output precision violation. | Unparsed raw, missing unit, missing catalog/transform, execution failure. | Conversion unneeded when rule excludes scope. |
| `CURRENCY_CODE_ALLOWED` | Currency permitted for source/transaction type. | Code outside the **approved** set. | Catalog not ready or original currency unknown. | Field is not monetary. |
| `FX_RATE_COVERAGE` | Required rate exists for pair/date/type and is approved. | Past deadline with complete manifest, required rate still missing or invalid. | Before deadline or incomplete references. | Source already in target currency if policy needs no rate. |
| `FX_CONVERSION` | Amount converted per verified rate and rounding policy. | Output calculation wrong despite complete inputs/rules. | Missing rate or required input fields. | Record type exempt from conversion per contract. |

**Never mark conversion `PASS` merely because code threw no exception.** The calculation could have inverted the FX direction, picked the wrong date's rate, used the wrong scale, or written to the wrong target. Conversely, a **job timeout** is `execution_status = FAILED`, not proof that source records failed validation.

### 7.1. Useful Diagnostic Reason Codes

- `RAW_NUMBER_PARSE_ERROR`: value fails numeric grammar per schema.
- `RAW_UNIT_MISSING`: missing unit when metric requires one.
- `UNKNOWN_UNIT_CODE`: code absent from verified catalog.
- `DIMENSION_MISMATCH`: e.g., `G` supplied for a length metric.
- `AMBIGUOUS_UNIT_ALIAS`: alias has multiple meanings or lacks approval.
- `UNIT_TRANSFORM_NOT_READY`: no trustworthy reference formula available.
- `RAW_CURRENCY_MISSING`, `UNAPPROVED_CURRENCY`.
- `FX_PAIR_OR_FIXING_DATE_MISSING`: lookup pair/period unknown.
- `FX_REFERENCE_NOT_READY`, `FX_RATE_MISSING`, `FX_RATE_NOT_APPROVED`.
- `INPUT_PRECISION_EXCEEDED`, `ROUNDING_POLICY_MISSING`.
- `NORMALIZED_VALUE_MISMATCH`: recomputed output differs from stored output.

Pair reason codes with `source_system`, `policy_version`, `run_id`, `raw_row_id`, timestamp, and owner to pinpoint upstream causes.

### 7.2. Never Turn Missing References Into Fabricated Values

When a valid exchange rate is unknown, **never**:

- Hardcode `rate = 1` for USD → VND.
- Use the latest rate regardless of historical transaction date.
- Keep `49.99` unchanged and relabel its currency as VND.
- Emit `0` VND because the rate is `NULL`.
- Drop the record from dashboards without disclosing excluded counts.

Instead: keep raw, assign `INSUFFICIENT_DATA` to conversion, track pending exposure, and publish only policy-evidenced monetary amounts. If reporting permits provisional figures, label them **provisional** rather than presenting them as finalized numbers.

## 8. Data Profiling Before and After Standardization

Profiling reveals whether data is convertible, which segments fail most, and whether behavior shifts after a policy release.

| Target | Key Metrics | Why Needed |
| --- | --- | --- |
| **Raw input** | Received rows, number parse failures, missing unit/currency, unknown codes. | Avoids losing the input denominator due to parse failures. |
| **Unit distribution** | `COUNT` by source, metric, raw unit, dimension. | Catches a source switching `KG` to `G`, odd aliases, or mixed dimensions. |
| **Source values** | Min/max, quantiles by unit and dimension, zero/negative counts. | Different units make raw numbers look extreme; check domain rules. |
| **Converted values** | Min/max/quantiles post-conversion, outliers in canonical unit. | Spots 1,000× or 100× factor errors. |
| **FX** | Pair/date/type/rate version, missing rates, stale rates, rate deltas. | Detects wrong periods or unapproved rates. |
| **Lineage** | Share of outputs with raw + transform version + applied rate. | Ensures reproducibility and auditability. |
| **Reconciliation** | Recalculation deltas, share exceeding tolerance. | Measures calculation accuracy. |
| **Coverage** | `PASS/FAIL/U/N/A` over convertible candidate set. | Prevents treating pending rates or cast errors as passes. |

### 8.1. Two Misleading Anomaly Examples

If most warehouses report weights in `KG` and one switches to `G`, that warehouse's raw values suddenly jump 1,000×. That is **not necessarily a physical defect**; standardize units before running weight-anomaly detection.

Conversely, if a producer emits `1250` while labeling the unit `KG` instead of `G`, the technical `KG -> KG` conversion succeeds cleanly while actual weight is off by 1,000×. Verify SKU specs, physical scales, or authoritative records to catch **accuracy** defects that a unit table alone cannot fix.

### 8.2. Checking Against Expected Source Counts

Suppose a source manifest declares 10,000 products requiring weights, and the pipeline receives 9,500. Among those 9,500 rows:

- `PASS = 8,700` converted.
- `FAIL = 250` confirmed unit/dimension/precision violations.
- `INSUFFICIENT_DATA = 450` missing references or unparsed inputs.
- `NOT_APPLICABLE = 100` products exempt from weight rules per policy.

```text
arrival_coverage = 9,500 / 10,000 = 95.00%
conversion_candidates = 8,700 + 250 + 450 = 9,400
decided = 8,700 + 250 = 8,950
decision_coverage = 8,950 / 9,400 ≈ 95.21%
pass_share_among_decided = 8,700 / 8,950 ≈ 97.21%
confirmed_failure_share_candidates = 250 / 9,400 ≈ 2.66%
```

Never claim "97.21% of the entire source standardized successfully": 500 rows never arrived, 450 are unresolved, and 100 are out of scope. If no manifest exists, report received counts only and explicitly note **unknown source coverage**.

## 9. PostgreSQL: Dimension-Checked Unit Conversion

This design assumes **typed staging**: parsing stored numeric `raw_numeric` as `NUMERIC` when valid, while keeping original strings in raw landing. Unparseable rows **remain in staging** with `parse_status = PARSE_ERROR`; never delete them before computing KPIs.

```text
stg_measurements(
    run_id text,
    raw_row_id text,
    source_system text,
    metric_code text,
    raw_numeric numeric,
    raw_unit_code text,
    observed_at timestamptz,
    parse_status text
)

dq_metric_policies(
    policy_version text,
    metric_code text,
    expected_dimension text,
    canonical_unit_code text,
    is_unit_required boolean
)

ref_unit_transforms(
    catalog_version text,
    unit_code text,
    dimension_code text,
    canonical_unit_code text,
    factor_numerator numeric,
    factor_denominator numeric,
    offset_numerator numeric,
    valid_from timestamptz,
    valid_to timestamptz,
    approval_status text
)

dq_unit_catalog_readiness(
    run_id text,
    catalog_version text,
    reference_complete boolean
)
```

**Mandatory invariants:** one policy row per `(policy_version,metric_code)`; catalog holds **at most one approved transform** per `catalog_version + unit_code + canonical_unit_code + timestamp` with no overlapping validity windows; one readiness row per `(run_id,catalog_version)`. Duplicate reference rows cause `JOIN`s to multiply rows and skew KPIs.

### 9.1. Profiling Raw Units per Metric

```sql
SELECT
    source_system,
    metric_code,
    raw_unit_code,
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (WHERE parse_status = 'PARSE_ERROR')
        AS parse_error_rows,
    COUNT(*) FILTER (
        WHERE raw_numeric IS NULL
    ) AS missing_or_unparsed_numeric_rows,
    MIN(raw_numeric) AS min_known_numeric,
    MAX(raw_numeric) AS max_known_numeric
FROM stg_measurements
WHERE run_id = :run_id
GROUP BY source_system, metric_code, raw_unit_code
ORDER BY source_system, metric_code, raw_unit_code;
```

Compare raw `MIN/MAX` **only within the same unit and metric**. Never average 1,250 `G` and 1.25 `KG` to claim a parcel weighs 625.625 "units."

### 9.2. Sample Catalog Rules

Illustrative conversions:

| Metric | Source Unit | Dimension | Canonical Unit | Numerator | Denominator | Offset Numerator |
| --- | --- | --- | --- | ---: | ---: | ---: |
| `PACKAGE_WEIGHT` | `G` | `MASS` | `KG` | 1 | 1000 | 0 |
| `PACKAGE_WEIGHT` | `KG` | `MASS` | `KG` | 1 | 1 | 0 |
| `PARCEL_LENGTH` | `CM` | `LENGTH` | `M` | 1 | 100 | 0 |
| `PARCEL_LENGTH` | `M` | `LENGTH` | `M` | 1 | 1 | 0 |
| `STORAGE_TEMPERATURE` | `DEG_F` | `TEMPERATURE_ABSOLUTE` | `DEG_C` | 5 | 9 | -160 |
| `STORAGE_TEMPERATURE` | `DEG_C` | `TEMPERATURE_ABSOLUTE` | `DEG_C` | 1 | 1 | 0 |

**Note:** `ref_unit_transforms` need not contain `metric_code`, because formulas belong to units and dimensions; `dq_metric_policies` governs **which dimension and canonical unit each metric permits**. The table above simply illustrates how metrics apply conversions.

### 9.3. Classifying and Computing Canonical Values

```sql
WITH assessed AS (
    SELECT
        m.run_id,
        m.raw_row_id,
        m.source_system,
        m.metric_code,
        m.raw_numeric,
        m.raw_unit_code,
        m.observed_at,
        p.expected_dimension,
        p.canonical_unit_code,
        u.dimension_code AS observed_unit_dimension,
        u.factor_numerator,
        u.factor_denominator,
        u.offset_numerator,
        CASE
            WHEN m.parse_status IS DISTINCT FROM 'PARSED'
              OR m.raw_numeric IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN p.metric_code IS NULL
              OR m.observed_at IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN p.is_unit_required IS FALSE
             AND (
                 m.raw_unit_code IS NULL
                 OR BTRIM(m.raw_unit_code) = ''
             ) THEN 'NOT_APPLICABLE'
            WHEN m.raw_unit_code IS NULL
              OR BTRIM(m.raw_unit_code) = ''
                THEN 'INSUFFICIENT_DATA'
            WHEN r.reference_complete IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN u.unit_code IS NULL
                THEN 'FAIL'
            WHEN u.dimension_code <> p.expected_dimension
                THEN 'FAIL'
            WHEN u.factor_denominator IS NULL
              OR u.factor_denominator <= 0
              OR u.factor_numerator IS NULL
              OR u.offset_numerator IS NULL
              OR u.canonical_unit_code <> p.canonical_unit_code
                THEN 'INSUFFICIENT_DATA'
            ELSE 'PASS'
        END AS unit_conversion_outcome
    FROM stg_measurements AS m
    LEFT JOIN dq_metric_policies AS p
      ON p.policy_version = :policy_version
     AND p.metric_code = m.metric_code
    LEFT JOIN dq_unit_catalog_readiness AS r
      ON r.run_id = m.run_id
     AND r.catalog_version = :catalog_version
    LEFT JOIN ref_unit_transforms AS u
      ON u.catalog_version = :catalog_version
     AND u.unit_code = m.raw_unit_code
     AND u.canonical_unit_code = p.canonical_unit_code
     AND m.observed_at >= u.valid_from
     AND (u.valid_to IS NULL OR m.observed_at < u.valid_to)
     AND u.approval_status = 'APPROVED'
    WHERE m.run_id = :run_id
)
SELECT
    run_id,
    raw_row_id,
    source_system,
    metric_code,
    raw_numeric,
    raw_unit_code,
    canonical_unit_code,
    unit_conversion_outcome,
    CASE
        WHEN unit_conversion_outcome = 'PASS'
            THEN (
                raw_numeric * factor_numerator + offset_numerator
            ) / factor_denominator
        ELSE NULL
    END AS canonical_numeric_unrounded
FROM assessed
ORDER BY source_system, raw_row_id;
```

**Reading results properly:**

- `PASS` means the conversion exists in the approved catalog with matching dimension/target; it **does not** prove the raw quantity is factually true.
- When `raw_unit_code` is absent from a **fully verified** catalog under the active policy, the example returns `FAIL` unit-validity. If the catalog is unready, it returns `INSUFFICIENT_DATA`.
- When a unit code exists with the wrong dimension (e.g., `KG` for `PARCEL_LENGTH`), it returns `FAIL` if the unit and dimension can be looked up.
- For metrics declaring units optional where raw unit is blank, conversion gets `NOT_APPLICABLE`; **if a raw unit is provided**, it is still validated.
- `raw_numeric IS NULL` may concurrently fail a **completeness/parse rule**, while this conversion rule returns `INSUFFICIENT_DATA`.
- The query leaves output unrounded; subsequent steps apply `scale`, `rounding_mode`, and target-type bounds. Never assume all metrics share one scale.

**Reference model limitation:** because the JOIN matches `u` on **target unit**, a valid unit whose formula converts **only to a different target** will fail to join and be classified `FAIL` "disallowed unit" here. Production should look up unit code and dimension **independently** from pairwise conversion tables to separate `UNKNOWN_UNIT_CODE` from `TRANSFORM_TO_TARGET_NOT_READY`; those are distinct causes and distinct rules. Add constraints blocking duplicates/overlaps and never use partially loaded code sets as proof to reject codes.

### 9.4. Reconciling Stored Values Against Recomputed Results

Suppose `normalized_measurements` stores `canonical_numeric`, `policy_version`, `catalog_version`, `raw_row_id`, and `run_id`. After recomputing under the exact same policy version, compare:

```sql
-- "recalculated" is a verified CTE/result from Section 9.3,
-- containing only rows with conversion outcome PASS.
SELECT
    n.run_id,
    n.raw_row_id,
    n.canonical_numeric,
    c.canonical_numeric_unrounded
FROM normalized_measurements AS n
JOIN recalculated AS c
  ON c.run_id = n.run_id
 AND c.raw_row_id = n.raw_row_id
WHERE n.policy_version = :policy_version
  AND n.catalog_version = :catalog_version
  AND ABS(
      n.canonical_numeric - c.canonical_numeric_unrounded
  ) > :approved_tolerance;
```

This is an **illustrative SQL skeleton**, not a standalone runnable query, because `recalculated` must come from an evaluation using the same version and rounding rules. If stored output was rounded, round `c.canonical_numeric_unrounded` at the **same stage and scale** before comparing; `:approved_tolerance` must be non-negative and owner-approved. Never inflate tolerances to mask bugs.

## 10. PostgreSQL: Currency Conversion by Rate Pair and Fixing Date

Suppose inputs are already parsed into decimals:

```text
stg_amounts(
    run_id text,
    raw_row_id text,
    source_system text,
    raw_amount numeric,
    source_currency text,
    fx_fixing_date date,
    parse_status text,
    amount_kind text
)

ref_fx_rates(
    rate_set_version text,
    base_currency text,
    quote_currency text,
    fixing_date date,
    rate_type text,
    rate numeric,
    approval_status text
)

dq_fx_pair_readiness(
    run_id text,
    rate_set_version text,
    base_currency text,
    quote_currency text,
    fixing_date date,
    rate_type text,
    reference_complete boolean
)
```

**Example contract:** accepts only `USD` or `VND` for this dataset; reporting target is `VND`, `rate_type = REPORTING`, approved `rate_set_version`, fixing date determined by source policy. Rules: `USD` allows up to 2 fractional digits and `VND` is integer dong; signed amounts are validated against **`amount_kind`** (e.g., refunds) in a separate rule.

**Full currency code tables** must be governed separately: `source_currency IN ('USD','VND')` is merely this exercise's allowed set, not a list of all currencies.

### 10.1. Checking Currency, Rate Readiness, and Computing VND

```sql
WITH assessed AS (
    SELECT
        a.run_id,
        a.raw_row_id,
        a.source_system,
        a.raw_amount,
        a.source_currency,
        a.fx_fixing_date,
        a.amount_kind,
        f.rate,
        f.approval_status,
        CASE
            WHEN a.parse_status IS DISTINCT FROM 'PARSED'
              OR a.raw_amount IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN a.source_currency IS NULL
              OR a.source_currency = ''
                THEN 'INSUFFICIENT_DATA'
            WHEN a.source_currency NOT IN ('USD', 'VND')
                THEN 'FAIL'
            WHEN a.source_currency = 'USD'
             AND a.raw_amount <> ROUND(a.raw_amount, 2)
                THEN 'FAIL'
            WHEN a.source_currency = 'VND'
             AND a.raw_amount <> ROUND(a.raw_amount, 0)
                THEN 'FAIL'
            WHEN a.source_currency = 'VND'
                THEN 'PASS'
            WHEN a.fx_fixing_date IS NULL
                THEN 'INSUFFICIENT_DATA'
            WHEN r.reference_complete IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN f.rate IS NULL
              OR f.approval_status IS DISTINCT FROM 'APPROVED'
                THEN 'INSUFFICIENT_DATA'
            WHEN f.rate <= 0
                THEN 'INSUFFICIENT_DATA'
            ELSE 'PASS'
        END AS fx_conversion_outcome
    FROM stg_amounts AS a
    LEFT JOIN dq_fx_pair_readiness AS r
      ON r.run_id = a.run_id
     AND r.rate_set_version = :rate_set_version
     AND r.base_currency = a.source_currency
     AND r.quote_currency = 'VND'
     AND r.fixing_date = a.fx_fixing_date
     AND r.rate_type = 'REPORTING'
    LEFT JOIN ref_fx_rates AS f
      ON f.rate_set_version = :rate_set_version
     AND f.base_currency = a.source_currency
     AND f.quote_currency = 'VND'
     AND f.fixing_date = a.fx_fixing_date
     AND f.rate_type = 'REPORTING'
    WHERE a.run_id = :run_id
)
SELECT
    run_id,
    raw_row_id,
    source_system,
    source_currency,
    fx_fixing_date,
    raw_amount,
    rate,
    fx_conversion_outcome,
    CASE
        WHEN fx_conversion_outcome <> 'PASS' THEN NULL
        WHEN source_currency = 'VND' THEN raw_amount
        ELSE ROUND(raw_amount * rate, 0)
    END AS reporting_amount_vnd
FROM assessed
ORDER BY source_system, raw_row_id;
```

**Important points:**

1. `ROUND(numeric, 0)` illustrates converting to **integer VND** at the **per-record** level. If policy mandates invoice-level rounding, adjust the rounding stage and reconcile totals.
2. `fx_fixing_date` **must be resolved upfront** using business dates/timezones and fixing calendars; never use `CURRENT_DATE` during backfills.
3. For `VND -> VND`, the example preserves the amount without requiring an FX rate, while still checking currency code and source precision.
4. When a rate set is marked complete yet lacks a required pair, conversion returns `INSUFFICIENT_DATA`, while a dedicated **`FX_RATE_COVERAGE`** rule must `FAIL` once manifests/deadlines confirm it is missing.
5. If `rate <= 0`, that is a **validity failure in the FX rate table**; conversion stays `INSUFFICIENT_DATA` to avoid fabricating numbers. Monitor reference sources just like primary data.
6. Negative amounts could be valid refunds or invalid order totals; this query **does not check sign against `amount_kind`**. Add a separate rule before marking business `PASS`.
7. `APPROVED` rates could be mutated mid-run unless rate sets are version-locked; use immutable/versioned reference snapshots or proper snapshot isolation.
8. `LEFT JOIN` assumes **one rate** per `(rate_set_version,base_currency,quote_currency,fixing_date,rate_type)` and one readiness row per key. Duplicates multiply rows; enforce uniqueness and flag catalog errors.

**Never use this query directly for financial ledger posting without approved policies and testing.** It illustrates DQ structure and decimal arithmetic, not which rate a real transaction must apply.

### 10.2. Reconciling Exchange Rate Policies and Rounding

Suppose results are stored in `normalized_amounts` with `rate_set_version`, `fx_fixing_date`, `source_currency`, `target_currency`, `rate`, `raw_amount`, `reporting_amount_vnd`, and `rounding_mode`.

Defects to catch with dedicated rules:

- `target_currency <> 'VND'` despite the column being named `reporting_amount_vnd`.
- Output `fx_fixing_date` differs from the source policy's fixing date.
- `rate_set_version` is missing or differs from the pinned version.
- `rate` mismatches the `APPROVED` reference for the **same pair/date/type**.
- `reporting_amount_vnd` differs from recomputation **at the same rounding stage**.
- A record was **converted twice** because the pipeline fed VND output back as USD input.
- A `VND/USD` rate was applied as `USD/VND`, shifting numbers by orders of magnitude.

These checks verify conversion **accuracy/consistency**, not source completeness or original receipt verification.

## 11. Java 17: Measurement Standardization Using `BigDecimal`

This Java 17 snippet applies rational/affine coefficients, dimension checks, and readiness checks. Outputs round to 3 decimal places for illustration; production must use metric-specific scales.

```java
import java.math.BigDecimal;
import java.math.MathContext;
import java.math.RoundingMode;
import java.util.Objects;

public final class MeasurementStandardizer {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA, NOT_APPLICABLE
    }

    public record Input(
        String metricCode,
        BigDecimal rawValue,
        String rawUnit
    ) {}

    public record Policy(
        String metricCode,
        String expectedDimension,
        String canonicalUnit,
        boolean unitRequired,
        int outputScale
    ) {}

    public record Transform(
        String unitCode,
        String dimension,
        String canonicalUnit,
        BigDecimal numerator,
        BigDecimal denominator,
        BigDecimal offsetNumerator,
        boolean approved
    ) {}

    public record Result(
        Outcome outcome,
        String reasonCode,
        BigDecimal canonicalValue,
        String canonicalUnit
    ) {}

    public static Result convert(
        Input input,
        Policy policy,
        Transform transform,
        boolean catalogReady
    ) {
        Objects.requireNonNull(input, "input");
        if (input.rawValue() == null) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "RAW_VALUE_MISSING_OR_UNPARSED", null, null
            );
        }
        if (policy == null
                || !Objects.equals(input.metricCode(),
                                   policy.metricCode())
                || policy.outputScale() < 0) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "METRIC_POLICY_NOT_READY", null, null
            );
        }
        if (blank(input.rawUnit()) && !policy.unitRequired()) {
            return result(
                Outcome.NOT_APPLICABLE,
                "OPTIONAL_UNIT_ABSENT", null, null
            );
        }
        if (blank(input.rawUnit())) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "REQUIRED_UNIT_MISSING", null, null
            );
        }
        if (!catalogReady) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "UNIT_CATALOG_NOT_READY", null, null
            );
        }
        if (transform == null) {
            return result(
                Outcome.FAIL,
                "UNKNOWN_OR_UNAPPROVED_UNIT_FOR_POLICY", null, null
            );
        }
        if (!transform.approved()) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "UNIT_TRANSFORM_NOT_APPROVED", null, null
            );
        }
        if (!Objects.equals(input.rawUnit(), transform.unitCode())) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "TRANSFORM_SOURCE_MISMATCH", null, null
            );
        }
        if (!Objects.equals(policy.expectedDimension(),
                            transform.dimension())) {
            return result(
                Outcome.FAIL,
                "DIMENSION_MISMATCH", null, null
            );
        }
        if (!Objects.equals(policy.canonicalUnit(),
                            transform.canonicalUnit())
                || transform.numerator() == null
                || transform.denominator() == null
                || transform.offsetNumerator() == null
                || transform.denominator().signum() <= 0) {
            return result(
                Outcome.INSUFFICIENT_DATA,
                "TRANSFORM_NOT_USABLE", null, null
            );
        }

        BigDecimal transformed = input.rawValue()
            .multiply(transform.numerator())
            .add(transform.offsetNumerator())
            .divide(transform.denominator(), MathContext.DECIMAL128);

        BigDecimal rounded = transformed.setScale(
            policy.outputScale(), RoundingMode.HALF_UP
        );
        return result(
            Outcome.PASS,
            "CONVERTED_WITH_APPROVED_TRANSFORM",
            rounded,
            policy.canonicalUnit()
        );
    }

    private static Result result(
        Outcome outcome, String reason,
        BigDecimal value, String unit
    ) {
        return new Result(outcome, reason, value, unit);
    }

    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }
}
```

### 11.1. Testing Inputs and Formulas

| Input | Policy / Transform | Outcome |
| --- | --- | --- |
| `1250 G` | MASS → KG, `(1250*1+0)/1000` | `1.250 KG`. |
| `1.25 KG` | MASS → KG, `(1.25*1+0)/1` | `1.250 KG`. |
| `98.6 DEG_F` | TEMPERATURE_ABSOLUTE → DEG_C, `(98.6*5-160)/9` | `37.000 DEG_C`. |
| `12 CM` | LENGTH → M, `12/100` | `0.120 M`. |
| `1250 G` for metric `PARCEL_LENGTH` | Dimension mismatch | `FAIL` unit-dimension. |
| Unapproved `LB?`, catalog not ready | Missing reference | `INSUFFICIENT_DATA`. |
| Raw unit `NULL`, metric requires unit | Missing unit key | `INSUFFICIENT_DATA` conversion; separate completeness `FAIL`. |

**Limitations:** versions, effective dates, source scopes, and aliases are omitted from this example's records; callers must select verified `Policy`/`Transform` entries from a versioned catalog. `MathContext.DECIMAL128` is an illustrative intermediate precision, not a substitute for formal problem precision requirements. Never apply temperature conversions to financial math.

### 11.2. Essential Automated Tests

- Separate **absolute temperature** `DEG_F` from **temperature difference**; test 32°F = 0°C and 212°F = 100°C.
- Verify `KG -> M` has no direct conversion.
- Test `g -> kg` with 0, negative values if metric allows, and very large/small magnitudes.
- Verify `transform.denominator=0` is rejected.
- Verify overlapping/non-unique transforms are blocked at the catalog layer.
- Verify replays under the same version yield identical results without accidentally picking up a newer catalog.
- Check round-trips `G -> KG -> G` within justified tolerances, without relying on round-trips as absolute proof when rounding loses precision.

## 12. Java 17: Date-Aware FX Conversion and Rounding Rules

This Java snippet validates pre-parsed `BigDecimal` amounts. The `FxRate` parameter must be a **direct pair** selected for the right fixing date, rate type, and version; `referenceReady` must come from independent evidence.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.Objects;

public final class ReportingCurrencyConverter {
    public enum Outcome {
        PASS, FAIL, INSUFFICIENT_DATA
    }

    public record MoneyInput(
        String rawRowId,
        BigDecimal amount,
        String sourceCurrency,
        LocalDate fixingDate
    ) {}

    public record FxRate(
        String baseCurrency,
        String quoteCurrency,
        LocalDate fixingDate,
        String rateType,
        BigDecimal quotePerOneBase,
        boolean approved
    ) {}

    public record Result(
        Outcome outcome,
        String reasonCode,
        BigDecimal amountVnd,
        BigDecimal appliedRate
    ) {}

    public static Result convertToVnd(
        MoneyInput money,
        FxRate rate,
        boolean referenceReady
    ) {
        Objects.requireNonNull(money, "money");
        if (money.amount() == null
                || money.sourceCurrency() == null) {
            return new Result(
                Outcome.INSUFFICIENT_DATA,
                "AMOUNT_OR_CURRENCY_MISSING", null, null
            );
        }

        // Illustrative exercise permits only USD/VND.
        if (!"USD".equals(money.sourceCurrency())
                && !"VND".equals(money.sourceCurrency())) {
            return new Result(
                Outcome.FAIL, "CURRENCY_NOT_PERMITTED", null, null
            );
        }
        int inputScale =
            "USD".equals(money.sourceCurrency()) ? 2 : 0;
        try {
            money.amount().setScale(
                inputScale, RoundingMode.UNNECESSARY
            );
        } catch (ArithmeticException ex) {
            return new Result(
                Outcome.FAIL, "INPUT_PRECISION_EXCEEDED", null, null
            );
        }

        if ("VND".equals(money.sourceCurrency())) {
            return new Result(
                Outcome.PASS, "ALREADY_TARGET_CURRENCY",
                money.amount().setScale(0), BigDecimal.ONE
            );
        }

        if (money.fixingDate() == null
                || !referenceReady
                || rate == null
                || !rate.approved()
                || rate.quotePerOneBase() == null) {
            return new Result(
                Outcome.INSUFFICIENT_DATA,
                "FX_REFERENCE_NOT_READY", null, null
            );
        }
        if (!"USD".equals(rate.baseCurrency())
                || !"VND".equals(rate.quoteCurrency())
                || !"REPORTING".equals(rate.rateType())
                || !Objects.equals(money.fixingDate(),
                                   rate.fixingDate())
                || rate.quotePerOneBase().signum() <= 0) {
            return new Result(
                Outcome.INSUFFICIENT_DATA,
                "FX_RATE_SCOPE_OR_VALIDITY_MISMATCH", null, null
            );
        }

        BigDecimal converted = money.amount()
            .multiply(rate.quotePerOneBase())
            .setScale(0, RoundingMode.HALF_UP);
        return new Result(
            Outcome.PASS, "CONVERTED_WITH_APPROVED_RATE",
            converted, rate.quotePerOneBase()
        );
    }
}
```

**Sample test:** `49.99 USD` with rate `25000` VND/USD (assumed rate, matching fixing date) returns `1,249,750 VND`. `49.999 USD` returns `FAIL` precision instead of rounding to 50.00. When rate references are unready, the outcome is `INSUFFICIENT_DATA`, never emitting 0 VND.

**Java limitations:**

- The class omits `rate_set_version`, provider, timestamp/source evidence; the rate-selection layer must govern and validate those prior to invocation.
- `sourceCurrency` is already normalized; raw alias/locale/format parsing belongs in an earlier rule.
- For `VND -> VND`, `BigDecimal.ONE` is an **identity factor**, not a market rate.
- `HALF_UP` and scale 0 are **illustrative policies**; production may require other rounding modes or invoice-level rounding.
- Negative signs require business rules per `amount_kind`; this method does not evaluate refund validity.
- Never pass `referenceReady=true` without a trusted manifest, fixing date, and rate source/version; when unverified, stay `INSUFFICIENT_DATA`.
- Never use `Double.parseDouble`, never convert `BigDecimal` to `double` before multiplying rates, and never pull current rates for historical records.

## 13. Detecting Conversion Defects and Reconciling Across Quality Dimensions

### 13.1. Catching Wrong Factors, Wrong Directions, and Double Conversions

| Symptom | Example | Mitigation |
| --- | --- | --- |
| **1,000× factor error** | `1250 G` becomes `1250 KG`. | Recompute from catalog; metric range anomaly rules. |
| **Wrong dimension** | `250 CM2` converted to `2.5 M2` using length factor. | Unit dictionary and dimension check. |
| **Missing offset** | `98.6 DEG_F` × `5/9` → ~54.78°C. | Test 32°F/212°F benchmarks; affine formulas. |
| **Inverted FX direction** | Treating `25000 USD/VND` as `25000 VND/USD`. | Enforce `base/quote` pair and rate units. |
| **Wrong-date rate** | Last month's transaction uses today's rate. | Fixing date, rate-set version, policy-as-of. |
| **Double conversion** | Already-VND amount multiplied by USD→VND again. | Explicit target currency column, idempotent transforms, lineage. |
| **Cross-system rounding divergence** | Line-sum differs from invoice-level conversion. | Lock rounding stage, reconcile, allocate residuals. |
| **Missing rate turns into 0** | Multiplying with `COALESCE(rate,0)`. | Use U + catalog coverage alerts; never fabricate 0. |
| **Source unit mislabeled** | True weight is grams yet labeled `KG`. | Reconcile SKU specs/physical scales, post-normalization anomaly checks. |

**No arithmetic formula can validate raw truth** when source labels lie. Conversion formulas verify **transformation correctness**, while business accuracy requires independent source documents.

### 13.2. Result Bounds When Data Remains Unresolved

With `P` PASS, `F` confirmed FAIL, `U` insufficient data, and `A` not applicable:

```text
candidates = P + F + U
decided = P + F
decision_coverage = decided / candidates
pass_share_decided = P / decided
confirmed_failure_lower_bound = F / candidates
possible_failure_upper_bound = (F + U) / candidates
```

Ratios are meaningful only when denominators are positive; use `NULLIF(...,0)` in SQL. The two bounds are **conservative scenarios over the candidate set**, not statistical confidence intervals or whole-source error rates. If a `U` later turns out `NOT_APPLICABLE`, recompute the denominator.

### 13.3. Reference Catalog Quality Metrics

Catalogs themselves are data requiring quality checks:

- Count of unapproved unit/currency codes still used in production.
- Count of transforms with denominator 0, missing factors, or wrong dimensions.
- Count of formulas with **overlapping effective periods** or missing formulas for valid units.
- Count of missing FX pairs per fixing calendar, source, and rate type.
- Rate of draft rates, provider-less rates, or rates edited after period close.
- Tables/groups still pinned to deprecated policy versions outside allowed windows.
- Catalog/rate publication lag and backlog of records awaiting reprocessing.

You cannot blame source records with `FAIL` when the reference catalog itself lacks sufficient evidence; run dedicated **quality of reference data** rules and alert catalog owners.

## 14. Safe, Replayable Standardization Pipeline

```mermaid
flowchart LR
    A["Raw ingest + manifest"] --> B["Parse & profile raw numbers/codes"]
    B --> C["Data contract: metric, dimension, currency, kind"]
    C --> D["Units / FX catalog + version/readiness"]
    D --> E["Apply Decimal conversion & rounding policy"]
    E --> F{"PASS / FAIL / U / N/A"}
    F -->|PASS| G["Canonical & reporting layer"]
    F -->|FAIL| H["Quarantine + source/policy ticket"]
    F -->|INSUFFICIENT| I["Await rate/catalog + recheck_at"]
    F -->|N/A| J["Retain raw + exemption reason"]
    G --> K["Reconciliation, invariants, freshness, metrics"]
    H --> L["Fix root cause + idempotent replay"]
    I --> L
    L --> D
    J --> K
```

### 14.1. Reproducibility Constraints

A conversion is reproducible when **identical raw data + identical policy + identical reference/version + identical rounding rule** produces **identical outputs**. To ensure this:

1. Preserve raw values, raw codes, and business timestamps.
2. Stamp `policy_version`, `unit_catalog_version`/`rate_set_version`, and `reference_snapshot`.
3. Record `target_unit`/`target_currency`, `scale`, `rounding_mode`, and `rounding_stage`.
4. Never mutate historical rates in place without bumping versions/recording restatements.
5. Update canonical tables via an **idempotent key** (`run_id + raw_row_id + transformation_version` or appropriate business key) instead of inserting duplicates on retries.
6. Track input, rejected, pending, succeeded, and target counts; never let "pass rate among survivors" hide dropped data.

### 14.2. Handling Source–Target Deltas Deliberately

If rounding causes a 1 VND total discrepancy:

- Confirm the approved rounding policy at line/invoice/total level.
- Reconcile rate/scale/`amount_kind` per transaction.
- Record an explicit **rounding adjustment** per accounting rules if allowed, rather than sneaking it onto an arbitrary row.
- Lock closed periods and publish restatements when adjusting finalized reports.

For physical measurements, verify alignment with measurement device resolution/uncertainty. If a scale reads only to 0.1 kg, writing `1.234567 KG` post-standardization does not raise physical accuracy; separate **representational precision** from **measurement accuracy**.

### 14.3. Illustrative Audit Log

```yaml
run_id: "dq-20261210-1600"
raw_row_id: "shipment-00125"
source_system: "WH_A"
metric_code: "PACKAGE_WEIGHT"
raw_value: "1250"
raw_unit_code: "G"
canonical_value: "1.250"
canonical_unit_code: "KG"
rule_id: "PACKAGE_WEIGHT_STANDARDIZATION"
rule_version: "2.0"
unit_catalog_version: "units-v3"
transform: "(raw * 1 + 0) / 1000"
scale: 3
rounding_mode: "HALF_UP"
outcome: "PASS"
reason_code: "CONVERTED_WITH_APPROVED_TRANSFORM"
evaluated_at: "2026-12-10T16:00:00+07:00"
execution_status: "SUCCEEDED"
owner: "warehouse-data"
```

This sample contains **no sensitive data**, solely demonstrating traceability. For FX, include `base_currency`, `quote_currency`, `fx_fixing_date`, `rate_type`, `applied_rate`, `rate_provider`, `rate_set_version`, and `rounding_stage`.

## 15. Practice Exercises with Solutions

### Exercise 1 — Unit Conversion and Dimension Recognition

Suppose policies mandate kg, m, and °C for their respective metrics. Classify:

| Input | Target | Answer |
| --- | --- | --- |
| `750 G` | KG | `0.750 KG`. |
| `2.5 KG` | KG | `2.500 KG`. |
| `350 CM` | M | `3.500 M`. |
| `2500 CM2` | M2 | `0.2500 M2`, dividing by 10,000. |
| `32 DEG_F` | DEG_C (absolute temperature) | `0 DEG_C`. |
| `9 DEG_F` as a **temperature difference** | DEG_C difference | `5 DEG_C` difference, **do not subtract 32**. |
| `10 KG` | M | **FAIL dimension**. |
| `5 L` | KG, substance/density unknown | **INSUFFICIENT_DATA**; cannot convert directly. |

**Explanation:** valid conversions require matching both factor and quantity type. Absolute temperatures and temperature deltas share similar notation yet follow different offset rules.

### Exercise 2 — Currencies and Rate Direction

Assume (for learning only) `1 USD = 25,000 VND` and VND rounds to integer dong:

1. `12.50 USD` → `312,500 VND`.
2. `49.99 USD` → `1,249,750 VND`.
3. `10.015 USD` under input scale 2 → **FAIL precision**, never auto-round and convert.
4. `20,000 VND` → `20,000 VND` via identity transform, no USD rate needed.
5. `12.50 EUR` when rate set covers only USD/VND → no approved pair available; if currency catalog is unready, `INSUFFICIENT_DATA`; if source policy strictly restricts to verified USD/VND, **FAIL allowed currency**.

**Question:** Can `1/25000` automatically serve as the official VND/USD **buying** rate? **Not automatically.** Check direction, source, bid/ask, rate type, fixing date, and policy.

### Exercise 3 — Line-Level vs. Invoice-Level Rounding

Three lines of `1.01 USD` each, illustrative rate `25050 VND/USD`, `HALF_UP` to integer VND.

**Answer:**

```text
line rounding: 25301 + 25301 + 25301 = 75903 VND
invoice rounding: 3.03 * 25050 = 75901.50 -> 75902 VND
difference = 1 VND
```

If Report A uses line rounding and B uses invoice rounding, verify **both policies** before calling either an error. Once a contract picks one policy, deviations constitute a `FAIL` in conversion consistency/accuracy.

### Exercise 4 — Exchange Rates Across Time

Suppose two **assumed** rates exist for `USD -> VND`:

| Fixing Date | Rate | Status |
| --- | ---: | --- |
| 2026-12-09 | 25,000 | APPROVED |
| 2026-12-10 | 25,050 | APPROVED |

An order occurs on Dec 09 yet is ingested on Dec 10. Reporting policy specifies **fixing date equals transaction date**.

**Answer:** use 25,000 from **Dec 09**, never picking 25,050 simply because ingestion ran on Dec 10. If the Dec 09 rate is not finalized yet, keep conversion as `INSUFFICIENT_DATA` and track readiness rather than using Dec 10's rate to paper over the gap.

### Exercise 5 — P/F/U/N/A Classification

A batch has 2,000 received rows: `P=1,700`, `F=100`, `U=150`, `A=50`. The manifest says the source expected 2,100 rows.

```text
arrival_coverage = 2000 / 2100 ≈ 95.24%
conversion_candidates = 1700 + 100 + 150 = 1950
decided = 1700 + 100 = 1800
decision_coverage = 1800 / 1950 ≈ 92.31%
pass_share_decided = 1700 / 1800 ≈ 94.44%
confirmed_failure_lower_bound = 100 / 1950 ≈ 5.13%
possible_failure_upper_bound = (100 + 150) / 1950 ≈ 12.82%
```

Never report 94.44% **whole-source** standardization success: 100 rows never arrived and 150 remain inconclusive. These two bounds describe candidate-set scenarios, not statistical confidence intervals.

### Exercise 6 — SQL Profiling and Detecting Catalog Row Multiplication

Tasks:

1. Group `stg_measurements` by `source_system,metric_code,raw_unit_code`; summarize `NULL`s, parse errors, and new units.
2. Find `(unit_code,canonical_unit_code)` pairs within a `catalog_version` having **two overlapping effective windows**. Never use `SELECT DISTINCT` to hide them.
3. Detect when `LEFT JOIN ref_fx_rates` produces multiple rows per `raw_row_id`; explain why `COUNT(*)`-based PASS rates falsely rise.
4. Check a batch with zero rows despite a manifest expecting 500; explain why zero conversion errors in the output table **does not** prove quality passed.

**Hints:** reconcile catalog keys, enforce unique constraints, and check interval overlaps. For historical data, match `[valid_from,valid_to)` by key and version. Empty tables must be flagged via manifests rather than inferred from zero errors.

### Exercise 7 — Java 17 and Reproducibility Checks

Extend the Java examples to:

1. Track `policy_version`, `catalog_version`, `effective_at`, and `source_system` during transform selection.
2. Test `32 DEG_F -> 0 DEG_C`, `212 DEG_F -> 100 DEG_C`, and `1250 G -> 1.250 KG`.
3. Test a disallowed currency and `referenceReady=false`.
4. Verify `49.99 USD` at illustrative rate `25000` yields `1249750 VND` without passing through `double`.
5. After bumping rate versions, **replaying with the old version** must yield the exact old output; **restatements** happen only via approved versions/policies.
6. Ensure `U` never turns into `PASS` due to swallowed lookup errors.

### Exercise 8 — True or False?

| Statement | True/False | Explanation |
| --- | --- | --- |
| "`1250 G` and `1.25 KG` have the same mass." | **True** | After approved conversion both equal 1.25 kg. |
| "Multiplying by `5/9` suffices to convert absolute °F to °C." | **False** | Requires the `-32` offset. |
| "Kilograms convert to liters via one universal factor for all products." | **False** | Different dimensions; requires density/context. |
| "Orders sharing `currency_code` always share monetary semantics." | **False** | Gross/net, tax, settlement, and refunds differ. |
| "Pinning rate pair/date/type/version makes conversions reproducible." | **True**, given fixed inputs/rounding | Also requires fixed policy, precision, and evidence sources. |
| "Today's FX rate works for all historical transactions." | **False** | Must follow fixing dates and prescribed purposes. |
| "A `NULL` rate should become 0 to keep pipelines flowing." | **False** | Fabricates amounts; requires `U` and remediation. |
| "A 1 VND gap between line sum and invoice total can stem from rounding stage." | **True** | Verify policy before flagging an error. |
| "A successfully normalized measurement proves real-world accuracy." | **False** | Valid math does not verify source labels/readings. |
| "PASS rate on received data proves no source batches were lost." | **False** | Requires manifests and arrival coverage. |

## 16. Key Takeaways

- **Data standardization must preserve meaning**, not just numbers: define **quantity/dimension, source–target units, base–quote currencies, value kind, and timestamps** explicitly.
- Measurement conversions can use **factors or affine formulas**; area/volume scale by powers, absolute temperature differs from temperature deltas, and cross-dimension conversions are forbidden without context.
- FX conversion requires **proper pair direction, rate type, fixing date, source, version, readiness**, and explicit **scale/rounding-stage** policies. Never use current rates for history, never use `float/double`, and never use fake rates when references are missing.
- Retain **raw, canonical, conversion policy, applied transform/rate, reference version, outcome, reason code, and evaluation timestamp** for reconciliation and replay. A technically running conversion does not prove the inputs are accurate.
- Combine **profiling, PostgreSQL SQL, Java `BigDecimal`, P/F/U/N/A metrics, source coverage, anomaly checks, and pipeline monitoring** to govern all six dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
