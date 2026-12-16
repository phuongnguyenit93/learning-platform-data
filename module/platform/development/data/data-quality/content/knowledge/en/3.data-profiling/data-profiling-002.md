# Profiling Structure, Data Types, and Representation Conventions

## Objectives and Position in Data Quality Assessment

In the **Data Profiling** chapter of the **DATA_QUALITY** module, the first step of data profiling is identifying the exact form in which data is stored and exchanged: what columns a table has, what their physical types are, whether values follow a consistent convention, and whether the actual structure matches what the data consumer expects.

A **TEXT** field may contain customer IDs, dates, monetary amounts, or free-form text. Having all values be "readable" does not mean they can be safely summed, sorted chronologically, joined on keys, or reconciled. Similarly, a field declared as **TIMESTAMP** does not automatically guarantee a consistent time zone or reflect the true business event time.

After this lesson, learners will be able to:

1. Collect **structural metadata**: column names, count, order, physical types, nullability, length/precision, constraints, and keys.
2. Distinguish **storage type**, **business semantic type**, and **representation convention**; identify drift across these three layers.
3. Profile actual values to find mixed types, inconsistent formats, missing-data tokens, type/schema changes, ambiguous timestamps, and unconvertible values.
4. Write **PostgreSQL** profiling queries with explicit numerators/denominators and use **Java** to validate formats against a data contract.
5. Document findings, propose quality rules, choose error-record handling strategies, and monitor changes in pipelines.

This lesson focuses on **structure, types, and representation**. The dimensions of DATA_QUALITY include **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; structural profiling provides the input for designing measurements across those dimensions, though format checking alone does not prove overall data quality.

## 1. Three Layers to Observe Separately

| Layer | Question | Example on an amount field |
|---|---|---|
| **Storage type (physical type)** | How does the DBMS or file store the value? | PostgreSQL: **text**, **numeric(18,2)**; CSV: character string |
| **Logical/business type (logical type)** | What does the value mean and which operations are allowed? | Transaction amount, currency VND, whether negative values are allowed |
| **Representation convention (representation)** | Under which rules are strings or bits standardized? | Decimal point is a dot, no thousands separator, e.g. **1250.50** |

A **varchar(20)** column may be long enough yet still have the wrong data type. For instance, postal codes or order IDs may consist of digits but are **not numbers for arithmetic**: casting to integer can strip leading zeros, alter keys, or create collisions between two identifiers.

Likewise, **2026-11-05**, **05/11/2026**, and **11/05/2026** can represent the same or different dates depending on convention. Without a source/target agreement, guessing by locale is unsafe.

### Example: Three Systems Describing the Same Transaction

| Attribute | Partner CSV file | Staging table | Expectation in analytics table |
|---|---|---|---|
| Order ID | **"000124"** | text **"000124"** | six-digit string, preserving leading zeros |
| Transaction date | **"05/11/2026"** | text | date, source confirms day/month/year |
| Monetary amount | **"1.250,50"** | text | numeric(18,2) = 1250.50 after confirming decimal rule |
| Status | **"paid"** | text | one of **PAID**, **PENDING**, **FAILED** |
| Updated time | **"2026-11-05 08:30:00"** | text | instant with offset or time zone confirmed by source |

Do not convert immediately during profiling. Preserve raw value evidence, measure the prevalence of each variant, and confirm conventions with the data producer before transforming.

## 2. Structural Metadata Profiling

### 2.1. Information to Catalog

For each data source, record at least:

| Category | Attributes to check | Why it matters |
|---|---|---|
| Data product identity | Database/schema/table, file/path, topic/API, version | Know the exact object being compared |
| Shape | Column count, names, order (critical for positional files), nested types | Detect missing/added/renamed columns, JSON/Avro changes |
| Storage type | Integer, bigint, decimal, floating point, text, date, timestamp, boolean, array/JSON | Determine valid checks and casting risks |
| Constraints | NOT NULL, primary key, unique, foreign key, CHECK, default | Distinguish declared intent from actual data quality |
| Size and precision | String length, precision/scale, overflow potential | Prevent truncation, rounding, or overflow |
| Unit/grain | Does one row represent an order, an event, or a line item? Currency/measurement unit? | Determine keys, summability, and duplicate checks |
| Protocol and representation | Charset, BOM, delimiter, quoting, locale, timezone, format version | Read bytes and semantics accurately |
| Lifecycle context | Observation date, environment, row count, last update, source owner | Distinguish official schema from actual snapshot |

**Do not rely solely on declared schemas.** A table may have a NOT NULL constraint while an upstream source sends the token **"N/A"** instead of NULL. A numeric column may have already rounded values or dropped unparseable records before loading. Profile both **raw landing/staging** and **consumption tables** when access and data permit.

### 2.2. Querying Metadata in PostgreSQL

The following example assumes an existing table **public.orders**. Substitute the schema/table name for the source under evaluation; the query only reads metadata.

~~~sql
SELECT
    ordinal_position,
    column_name,
    data_type,
    udt_name,
    character_maximum_length,
    numeric_precision,
    numeric_scale,
    is_nullable,
    column_default
FROM information_schema.columns
WHERE table_schema = 'public'
  AND table_name = 'orders'
ORDER BY ordinal_position;
~~~

For example: **numeric_precision = 18**, **numeric_scale = 2** describes how the DBMS stores decimals; it **does not prove** the amount matches the source transaction. **is_nullable = YES** indicates the column allows NULL; it does not indicate the actual missing-value rate.

List keys and constraints described in the information schema:

~~~sql
SELECT
    tc.constraint_name,
    tc.constraint_type,
    kcu.column_name,
    kcu.ordinal_position AS position_in_constraint
FROM information_schema.table_constraints AS tc
LEFT JOIN information_schema.key_column_usage AS kcu
       ON kcu.constraint_catalog = tc.constraint_catalog
      AND kcu.constraint_schema = tc.constraint_schema
      AND kcu.constraint_name = tc.constraint_name
      AND kcu.table_schema = tc.table_schema
      AND kcu.table_name = tc.table_name
WHERE tc.table_schema = 'public'
  AND tc.table_name = 'orders'
ORDER BY tc.constraint_name, kcu.ordinal_position;
~~~

Note: the column result can be NULL for certain constraint types that do not directly attach a column list. **CHECK**, expression indexes, partial indexes, partitioning, or detailed DBMS-specific type definitions may require inspecting DDL or specific system catalogs. NOT NULL nullability may appear in column metadata; the constraint list above does not replace checking **is_nullable**.

For CSV/JSON/API files, metadata may come from schema documentation, JSON Schema, OpenAPI, Avro/Protobuf, or the payload itself. Record both **expected structure** (contract) and **observed structure** (profiling result), especially when the source does not enforce constraints at ingestion.

### 2.3. Frequently Misunderstood Data Types

| Type | Profiling risk | Questions to confirm |
|---|---|---|
| **TEXT/VARCHAR** | Contains dates/money/numbers in multiple locales, whitespace, invisible characters | Is this free text or a defined value domain? |
| **INTEGER/BIGINT** | Loses leading zeros; may overflow when cast from string; NULL may be replaced with 0 | Is it a quantity or an identifier? |
| **NUMERIC(p,s)** | Rounding/truncation during conversion; unclear unit or negative sign | Which precision/scale and rounding rule are approved? |
| **REAL/DOUBLE PRECISION** | Binary representation error in exact monetary comparisons | Should decimal be used for values requiring reconciliation? |
| **DATE** | Loses time-of-day; calendar date in a local time zone | Which time zone is the business date based on? |
| **TIMESTAMP WITHOUT TIME ZONE** | Does not represent a unique UTC instant | Does the source have an out-of-band time zone convention? |
| **TIMESTAMPTZ** | PostgreSQL stores an absolute instant; display depends on session time zone | When exporting files/APIs, are offset and format consistent? |
| **BOOLEAN** | Source may send **Y/N**, **0/1**, **true/false**, **unknown** | How does unknown differ from false? |
| **JSON/ARRAY** | Records in the same column have different shapes, missing keys, changing key types | Which nested paths are required, and which version is active? |

## 3. Profiling Representation Conventions

### 3.1. Column Names, Identifiers, and Value Sets

Check **snake_case / camelCase** forms, casing, aliases, and suffix naming such as **_id**, **_at**, **_amount**; verify whether versions and owners exist. The difference between **customer_id** and **clientId** may just be naming, or it may be a different business definition. Do not merge them without verification.

For identifiers, observe:

- Are values case-sensitive? Are **ab12** and **AB12** one key or two?
- Are leading zeros significant? Are **000124** and **124** the same order?
- Are there leading/trailing spaces or Unicode characters that look like ASCII?
- Does the ID have a fixed length, regex, checksum, or namespace/prefix?
- Are empty values, **NULL**, **unknown**, or **-** being used as sentinels for missing data?

**Rule:** Do not apply trim, upper, lpad, integer casting, or Unicode NFKC to keys by default. Normalizing identifiers can merge two distinct records; normalize only according to **rules confirmed by the source and data owner**. Keep original values for reconciliation.

### 3.2. Text, Unicode, and Encoding

When receiving files, inspect charset (commonly UTF-8), BOM, delimiters, quote escaping, and newlines inside quoted fields. A comma-delimited CSV file might simultaneously contain a monetary value **1,250.50**; commas inside values must be properly quoted. If a parser splits columns incorrectly, errors appear as false **schema drift**.

Vietnamese strings such as **“Hòa”** may look identical while having different Unicode code point sequences (precomposed vs. combining diacritics). Inspect byte length, character count, NFC/NFD normalization, and control characters when encountering erratic joins or comparisons. NFC can be useful for display text **if agreed upon**; it is not a safe default rule for keys, digital signatures, passwords, or byte-exact comparisons.

Distinguish:

- **True NULL**: missing value at the storage layer.
- **Empty string**: string value of length 0.
- **Whitespace**: string containing only spaces/tabs or Unicode whitespace; default **btrim** does not cover all kinds.
- **Sentinel**: strings **"NULL"**, **"N/A"**, **"unknown"**, **"-"**; treat as missing only when specified by the source contract.
- **Zero / false**: usually valid values, not to be treated as missing automatically.

During profiling, record separate rates for each group above before constructing a **business-meaningful completeness** metric.

### 3.3. Dates, Times, and Time Zones

| Source value | Initial assessment | Questions/checks needed |
|---|---|---|
| **2026-11-05** | ISO date format, no time | Which local business date does it represent? |
| **05/11/2026** | Could be November 5 or May 11 | Does the contract specify dd/MM/yyyy? |
| **2026-11-05T08:30:00+07:00** | Has offset, sufficient to pinpoint instant | Is it true event time or merely export time? |
| **2026-11-05T01:30:00Z** | Same instant as the +07:00 line above | Is UTC standardized for comparisons? |
| **2026-11-05 08:30:00** | Missing offset/timezone | Cannot infer time zone from the string alone |
| **2026-02-30** | ISO character shape, but nonexistent date | Regex does not prove calendar validity |

Separate **event time** (when the event occurred), **ingestion time** (when the system received it), **processing time** (when the pipeline processed it), and **reporting date** (cutoff date for reporting). Time-of-day and the date used for aggregation can differ under time zone conversion.

### 3.4. Numbers, Currencies, and Measurement Units

For numbers, profile decimal separators, thousands separators, negative signs, scale, exponents, currency symbols, units, and rounding rules:

| String | Possible interpretation | Risk |
|---|---|---|
| **1250.50** | One thousand two hundred fifty point five zero, dot-decimal format | Unit needs confirmation |
| **1,250.50** | en-US style thousands separator | Parsers expecting only dot-decimal may reject it |
| **1.250,50** | Many European locales' thousands/decimal separators | Direct conversion may fail or misread |
| **1,250** | One point two five or one thousand two hundred fifty | **Ambiguous** without knowing locale |
| **-12.00** | Negative value | Valid or a refund/adjustment? |
| **N/A** | Sentinel | Should not be auto-converted to 0 |
| **1e3** | Exponential notation | Is it allowed by the data contract? |

For monetary data requiring reconciliation, prefer an appropriate decimal type and clearly define **currency**, rounding rules, and scale. Float/double may suit scientific measurements, but exact equality comparisons should not be treated as safe for money.

## 4. Profiling Process: From Expectations to Evidence

A repeatable workflow consists of six steps:

1. **Define scope:** data product, source, version, snapshot timestamp, record count, partition/channel, grain, and the decisions the data supports.
2. **Extract metadata:** columns, types, constraints, nested schema, charset, and source/target contracts.
3. **Sample and compute statistics:** NULL, empty/sentinel rates, lengths, patterns, value frequencies, and rare-value groups. For large sources, use stratified sampling while keeping full scans for critical controls.
4. **Compare against the contract:** flag missing/extra columns, wrong types, unexpected tokens, mixed patterns, ambiguous timestamps, and insufficient precision.
5. **Verify semantics and impact:** ask the owner about edge cases; determine which discrepancies affect joins, calculations, dashboards, or decision-making.
6. **Propose controls:** rule, measurement method, threshold, owner, response action, and execution point (ingestion, staging, batch, API, downstream).

Findings must distinguish **Observed**, **Expected** (described in the contract), and **Validated** (confirmed with the source owner). Observing 95% ISO-formatted strings does not mean the remaining 5% must be discarded: there may be another valid version or an undocumented upstream transformation.

## 5. Practice with Heterogeneous Staging Data

The example uses **PostgreSQL**. Assume a partner pushes orders into staging as strings to preserve raw values. This data is **created for practice** and does not reflect a real production system.

### 5.1. Create Sample Data

~~~sql
CREATE TEMP TABLE raw_orders (
    order_id_raw     text,
    order_date_raw   text,
    amount_raw       text,
    status_raw       text,
    updated_at_raw   text
);

INSERT INTO raw_orders VALUES
('000123', '2026-11-05', '1250.50', 'PAID',    '2026-11-05T08:30:00+07:00'),
('000124', '05/11/2026', '1.250,50', 'paid',    '2026-11-05 08:30:00'),
('124',    '2026-11-05', '1250,50', 'P',       '2026-11-05T01:30:00Z'),
('000125', '2026-02-30', '-12.00',  'UNKNOWN', '2026-11-05T08:30:00+07:00'),
('000126', '',           'N/A',    'PAID',    NULL),
(NULL,     NULL,         NULL,     NULL,      NULL);
~~~

**Hypothetical contract for profiling**:

| Field | Logical type and expected convention |
|---|---|
| **order_id_raw** | Order ID of exactly 6 ASCII digits, preserving leading zeros |
| **order_date_raw** | ISO date **YYYY-MM-DD**, valid calendar date |
| **amount_raw** | Non-negative monetary amount, up to 18 digits with 2 decimal places; string form **digits.digits**, exactly 2 digits after dot |
| **status_raw** | Only uppercase **PAID**, **PENDING**, **FAILED** |
| **updated_at_raw** | ISO 8601 with **T** separator and offset (+hh:mm or Z) |
| **NULL/missing** | Above fields are required in this stream; token **N/A** is not a valid numeric value |

Note: this example uses strict rules to expose discrepancies; a real pipeline might accept lowercase status names or additional formats once the source owner approves the mapping.

### 5.2. Count Actual NULLs and Blanks

~~~sql
SELECT
    count(*) AS total_rows,
    count(*) FILTER (
        WHERE order_id_raw IS NULL
    ) AS null_order_id,
    count(*) FILTER (
        WHERE order_date_raw IS NULL
    ) AS null_order_date,
    count(*) FILTER (
        WHERE order_date_raw IS NOT NULL
          AND btrim(order_date_raw) = ''
    ) AS blank_order_date,
    count(*) FILTER (
        WHERE amount_raw = 'N/A'
    ) AS amount_na_token,
    count(*) FILTER (
        WHERE status_raw IS NULL
    ) AS null_status
FROM raw_orders;
~~~

**Result:** 6 rows; NULL order ID = 1; NULL date = 1 and blank date = 1; sentinel amount **N/A** = 1; NULL status = 1. Counting only NULL while ignoring empty strings/sentinels will overestimate completeness.

### 5.3. Measure Pattern Conformance and Missing-Data Rates

~~~sql
WITH counts AS (
    SELECT
        count(*) AS total_rows,
        count(*) FILTER (
            WHERE order_id_raw ~ '^[0-9]{6}$'
        ) AS canonical_id_rows,
        count(*) FILTER (
            WHERE order_date_raw ~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
        ) AS iso_date_shape_rows,
        count(*) FILTER (
            WHERE amount_raw ~ '^[0-9]+[.][0-9]{2}$'
        ) AS canonical_amount_rows,
        count(*) FILTER (
            WHERE status_raw IN ('PAID', 'PENDING', 'FAILED')
        ) AS canonical_status_rows,
        count(*) FILTER (
            WHERE updated_at_raw ~
                  '^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}([+-][0-9]{2}:[0-9]{2}|Z)$'
        ) AS offset_timestamp_shape_rows
    FROM raw_orders
)
SELECT
    *,
    round(100.0 * canonical_id_rows / nullif(total_rows, 0), 2)
        AS id_conformance_pct,
    round(100.0 * iso_date_shape_rows / nullif(total_rows, 0), 2)
        AS iso_date_shape_pct,
    round(100.0 * canonical_amount_rows / nullif(total_rows, 0), 2)
        AS amount_conformance_pct,
    round(100.0 * canonical_status_rows / nullif(total_rows, 0), 2)
        AS status_conformance_pct
FROM counts;
~~~

Expected result:

| Metric | Rows / total 6 | Percentage |
|---|---:|---:|
| ID matching 6 ASCII digits | 4/6 | 66.67% |
| Date **looking like** ISO | 3/6 | 50.00% |
| Amount matching non-negative form, 2 decimal digits | 1/6 | 16.67% |
| Status in canonical set, uppercase | 2/6 | 33.33% |
| Timestamp **looking like** ISO with offset | 3/6 | 50.00% |

**Critical limitation:** Regex only checks **string shape**. The date **2026-02-30** matches the ISO pattern yet does not exist; a time string **25:99:99+07:00** could also match a pattern despite being invalid. A strict parse step is required to verify valid values. Never conclude **accuracy** from regex results.

If total records equal 0, **nullif(total_rows, 0)** makes the percentage NULL. The report should state **"no records to evaluate"** rather than assuming 100% pass.

### 5.4. Find Status Variants and Outlier Values

~~~sql
SELECT
    coalesce(status_raw, '<NULL>') AS observed_status,
    count(*) AS row_count
FROM raw_orders
GROUP BY status_raw
ORDER BY row_count DESC, observed_status;
~~~

From the actual distribution, the designer can ask the source owner whether **paid** and **P** genuinely mean **PAID**. Only after an approved mapping is obtained should a controlled normalization step be created.

To detect non-canonical monetary values:

~~~sql
SELECT order_id_raw, amount_raw
FROM raw_orders
WHERE amount_raw IS NULL
   OR amount_raw !~ '^[0-9]+[.][0-9]{2}$'
ORDER BY order_id_raw NULLS LAST;
~~~

The query identifies rows needing review. **Do not** automatically replace commas with dots: variants like **1.250,50** and **1,250** can only be processed accurately once the source format and unit are known.

### 5.5. Profile Key Collisions Under Normalization

~~~sql
SELECT
    lpad(order_id_raw, 6, '0') AS candidate_canonical_id,
    count(*) AS row_count,
    array_agg(order_id_raw ORDER BY order_id_raw) AS original_values
FROM raw_orders
WHERE order_id_raw ~ '^[0-9]{1,6}$'
GROUP BY lpad(order_id_raw, 6, '0')
HAVING count(*) > 1;
~~~

The result shows **000124** and **124** **could** merge into the same ID if left-padded. This is a **collision risk report**, not proof that the two records are truly the same order. Choose a normalization policy only after confirming the ID definition with the source owner, then re-check uniqueness and foreign/downstream keys.

### 5.6. Calendar Validity Checks

Do not cast the whole table directly with **order_date_raw::date**: a single invalid value can fail the entire profiling query. Nor should **to_date** be treated as a strict validator without verifying the DBMS's normalization behavior.

Initial classification can be done in SQL as follows:

~~~sql
SELECT
    order_id_raw,
    order_date_raw,
    CASE
        WHEN order_date_raw IS NULL OR btrim(order_date_raw) = ''
            THEN 'MISSING'
        WHEN order_date_raw !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$'
            THEN 'NON_CANONICAL_FORMAT'
        ELSE 'ISO_SHAPE_ONLY_REQUIRES_CALENDAR_CHECK'
    END AS profiling_bucket
FROM raw_orders
ORDER BY order_id_raw NULLS LAST;
~~~

Then use a **strict** date parser in code or a conversion function with controlled error handling. Row **2026-02-30** must be caught at the calendar validation step even though it passed the regex.

## 6. Strict Logical Type Checking in Java

The following **Java 17** example inspects a raw record against the hypothetical contract in Section 5. Java only flags issues; it does not silently mutate the input data. Notably, **ISO_LOCAL_DATE** requires a valid calendar date, and **ISO_OFFSET_DATE_TIME** requires an offset.

~~~java
import java.math.BigDecimal;
import java.text.Normalizer;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Set;

public final class RawOrderInspector {
    public record RawOrder(
            String orderId,
            String orderDate,
            String amount,
            String status,
            String updatedAt) {}

    public static List<String> inspect(RawOrder row) {
        List<String> issues = new ArrayList<>();

        if (row.orderId() == null || !row.orderId().matches("[0-9]{6}")) {
            issues.add("ORDER_ID_NOT_SIX_ASCII_DIGITS");
        }

        if (row.orderDate() == null) {
            issues.add("MISSING_ORDER_DATE");
        } else {
            try {
                LocalDate.parse(row.orderDate(), DateTimeFormatter.ISO_LOCAL_DATE);
            } catch (DateTimeParseException ex) {
                issues.add("INVALID_ISO_CALENDAR_DATE");
            }
        }

        if (row.amount() == null ||
                !row.amount().matches("[0-9]+\\.[0-9]{2}")) {
            issues.add("NON_CANONICAL_AMOUNT");
        } else {
            BigDecimal amount = new BigDecimal(row.amount());
            if (amount.precision() > 18 || amount.signum() < 0) {
                issues.add("AMOUNT_OUT_OF_CONTRACT_RANGE");
            }
        }

        if (row.status() == null ||
                !Set.of("PAID", "PENDING", "FAILED").contains(row.status())) {
            issues.add("UNKNOWN_OR_NON_CANONICAL_STATUS");
        }

        if (row.updatedAt() == null) {
            issues.add("MISSING_UPDATED_AT");
        } else {
            try {
                OffsetDateTime.parse(
                        row.updatedAt(), DateTimeFormatter.ISO_OFFSET_DATE_TIME);
            } catch (DateTimeParseException ex) {
                issues.add("INVALID_TIMESTAMP_OR_MISSING_OFFSET");
            }
        }

        return issues;
    }

    // Use only for text fields when the contract permits NFC.
    public static String normalizeDisplayText(String text) {
        return text == null ? null : Normalizer.normalize(text, Normalizer.Form.NFC);
    }
}
~~~

**Example outcomes:**

- Row **000123**: no errors under the example rules, yet still **not proven accurate** against the order/payment source.
- Row **000124**: date uses a different format, amount uses different separators, status is different casing, and timestamp lacks an offset.
- Row **124**: ID is shorter than 6 characters, amount is non-canonical, and status **P** is not in the allowed set.
- Row **000125**: date **2026-02-30** is rejected by the parser, negative amount fails the canonical pattern, status **UNKNOWN** is unsupported.
- Row **000126**: blank date, amount **N/A**, missing timestamp; status **PAID** is format-valid.
- All-NULL row: missing or invalid on every required field.

**Separate two tasks:** detecting invalid format is a validity check; deciding to map **paid → PAID**, **P → PAID**, or **1.250,50 → 1250.50** is a **business transformation rule** that must be approved by the source owner. Keep raw values, rule version, and transformed results; uninterpretable data should be routed to a quarantine stream for handling.

## 7. Turning Findings into Data Quality Rules

Profiling generates hypotheses about data. Do not treat the **mode** or **majority format** as a new contract automatically; contracts must reflect intended use, source design, and owner confirmation.

| Profiling finding | Possible rule design | Related DQ dimension | Action on failure |
|---|---|---|---|
| Essential column missing | Schema must include required fields and match version | Completeness / validity | Block ingestion of incompatible version, notify owner |
| Varying ID lengths | ID must match approved format; check post-mapping collisions | Validity / uniqueness | Quarantine ambiguous cases, retain raw ID |
| **N/A** token in amount | Amount must be a properly formatted number after allowed mapping | Completeness / validity | Do not coerce to 0; route to error handling |
| Dates in two formats | Each source/version uses one defined date convention | Validity / consistency | Conditional mapping or return error |
| Timestamp without timezone | Events must use timestamps with offset | Validity / timeliness | Do not infer timezone; require source fix |
| Unclear currency/scale | Must include currency code and appropriate precision/scale | Consistency / accuracy (requires reconciliation) | Do not sum unstandardized units |
| Differently written statuses | Versioned domain and source-to-canonical mapping | Validity / consistency | Store raw value, alert on unmapped values |

A metric definition must include **scope**, **numerator**, **denominator**, **time window**, **threshold**, **owner**, and **action**. For example:

> Canonical amount rate = rows in the batch whose amount parses under the approved convention / total rows required to have an amount in the batch. Warning and blocking thresholds must be decided based on business risk; do not assume every stream needs 100%.

If records were rejected by a parser before staging, the staging denominator shrinks. Reconcile **source row count, received rows, parsed rows, quarantined rows, and final valid rows**. Furthermore, a dataset with zero records must report **"no evaluation data"** instead of fabricating a perfect rate.

## 8. Monitoring Drift and Handling Bad Records in Pipelines

**Schema drift** is a change in observed structure: added/removed/renamed columns, type changes, nested fields, nullability, or version changes. **Representation drift** occurs when structure remains unchanged but values change how they are expressed—for example, status changing from **PAID** to **paid**, dates from ISO to dd/MM/yyyy, or amounts switching locale.

~~~mermaid
flowchart LR
    A["Sources: file, API, DB"] --> B["Raw landing<br/>preserve original data"]
    B --> C["Profile schema + pattern"]
    C --> D{"Matches contract?"}
    D -->|Yes| E["Parse/normalize per approved rules"]
    D -->|No| F["Quarantine + error code"]
    E --> G["Business DQ checks"]
    G --> H["Tables/APIs for consumers"]
    C --> M["Drift metrics and alerts"]
    F --> M
    G --> M
~~~

### 8.1. Recommended Monitoring Metrics

- **Schema mismatch count** by source and version: missing columns, extra columns, wrong types, nested key changes.
- **Unparseable rate** per field by batch/window; newly appearing common patterns.
- **NULL, empty, and sentinel rates** per field, by channel/partition; missing expected rows.
- **Length distribution, precision/scale, and domain values**; watch for spikes in unknown codes/statuses.
- **Quarantined record count, processing latency, replay success rate**; input/output reconciliation and stale data state if the pipeline stops running.

Establish baselines accounting for time-of-day, segment, and seasonality. A stable overall average can hide a partner whose entire feed changed schema. Alerts should include **source, timestamp, version, rule, error volume, and escalation owner**.

### 8.2. Root-Cause-Appropriate Error Handling

| Situation | Controlled handling |
|---|---|
| Required column dropped in payload | Do not fabricate values; verify API/schema change and compatibility |
| Data contains harmless extra column | Record drift, evaluate accepting via contract/version update |
| Date uses new format confirmed by source owner | Add versioned parser, keep raw, and test boundary cases |
| Ambiguous amount such as **1,250** | Do not guess locale; await confirmation or quarantine |
| Normalized order ID causes collision | Inspect source and business key before merging/deduping |
| Late events or missing offset | Identify canonical timestamp, recompute latency after verification |

Quarantine should store **record ID**, timestamp, source, version, **error code**, reference pointer to raw data, and resolution status. Avoid putting personal data into logs; manage access permissions and retention according to organizational policy. Once the source or mapping is fixed, replay must be idempotent to prevent duplicate records.

## 9. Documenting Profiling Results into Actionable Artifacts

The table below helps report readers see **what was observed**, **what remains uncertain**, and **what actions are needed**.

| Field/source | Expectation | Observation (6-row sample) | Impact | Action/owner |
|---|---|---|---|---|
| **order_id_raw** | 6 ASCII digits | 4/6 match shape; **124** may collide with **000124** | High if used for joins/transactions | Verify ID generation, source owner |
| **order_date_raw** | Valid ISO calendar date | 3/6 match regex; **2026-02-30** invalid | High for daily reporting | Confirm format version, source owner |
| **amount_raw** | Non-negative decimal, 2 decimal places | 1/6 matches pattern; has **N/A**, commas, negative sign | High for totals and reconciliation | Confirm currency/locale, business owner |
| **status_raw** | PAID/PENDING/FAILED | 2/6 match domain and casing | Medium to high depending on action | Approve mapping, business flow owner |
| **updated_at_raw** | ISO with offset | 3/6 match pattern, one lacks offset | High for time-based processing | Identify time source and time zone |

The **Impact** column is an initial assumption. Adjust it per specific consumer and decision: the same format error might merely trigger a dashboard warning or cause an automated fulfillment system to make a wrong decision.

A "profiling report" should include: **source and run timestamp, scope definition, record counts, expected/observed metadata, metrics with denominators, redacted error examples, uncertainties, normalization decisions, ticket/owner, and re-verification deadline**.

## 10. Practice Exercises and Suggested Answers

**Exercise 1 – Distinguish three layers.** A table stores **postal_code** as INTEGER, where postal code **01234** was loaded as **1234**. Identify the physical type, logical type, and proper representation convention.

**Exercise 2 – Metrics.** Using the 6 rows in Section 5, compute the pattern conformance rate for amounts and the rate of ISO-looking dates. Why can we not claim there are 3 valid dates based on regex alone?

**Exercise 3 – Source change.** Yesterday a partner sent **2026-11-05**; today they sent **05/11/2026**. The schema is still TEXT. What kind of drift is this, and what steps are required before letting the pipeline parse it automatically?

**Exercise 4 – Control design.** A CSV ingestion job strips commas whenever it sees **"1,250"** and converts it to **1250**. State two ways the string could be interpreted and propose how to prevent monetary errors.

**Answers/hints:**

1. The physical type is **INTEGER**; the logical type is **postal code / identifier**, which typically requires a string. The convention must specify length, allowed characters, and the meaning of leading zeros. Lost leading zeros require source reconciliation; do not auto-pad without confirming actual length.
2. Pattern-conforming amounts = **1/6 = 16.67%**; ISO-shaped dates = **3/6 = 50%**. The date **2026-02-30** matches the regex but is calendar-invalid and requires strict parsing; the number of truly valid dates per contract in the sample = **2/6**.
3. This is **representation drift** even though the column type did not change; confirm source/version, locale, and ambiguous dates, test a strict parser, confirm with the owner, document the mapping, and monitor post-deployment.
4. **1,250** can mean **1250** with a thousands separator or **1.25** with a decimal comma. Require the contract to declare locale and canonical convention, validate before conversion, keep raw values, and quarantine ambiguous inputs.

## 11. Checklist Before Completing Structural Profiling

- [ ] Identified **data product, version, grain, observation window, and consumer**.
- [ ] Reconciled **expected vs. actual schema**, including column names, types, nullability, precision/scale, keys, and nested fields.
- [ ] Measured **NULL, empty, sentinel, pattern, length, and value range** with explicit numerators/denominators.
- [ ] Defined rules for **IDs, Unicode/encoding, date-time/timezone, currency, units, and decimals**.
- [ ] Used **semantic parsing/validation**, avoiding treating regex as proof of calendar validity, monetary validity, or accuracy.
- [ ] Recorded **raw values and approved transformations**, checking for collision/meaning-change risks.
- [ ] Assigned **owners, impact levels, DQ rules, error actions, and schema/representation drift monitoring**.
- [ ] Defined handling for **invalid records and missing data**, with evidence for replay and pipeline reconciliation.

**Conclusion:** Profiling structure, data types, and representation conventions surfaces risks directly from how data is formed, stored, and transmitted across systems. It lays the foundation for implementing practical quality checks in SQL/Java, detecting anomalies, controlling bad data, and protecting consumer decisions. However, structurally valid data must still be checked for **completeness, validity, accuracy, consistency, uniqueness, and timeliness** according to its intended use.
