# Standardizing Numbers, Separators, and Locale Formats

One source sends `1.234,56` while another sends `1,234.56`. Both may mean **one thousand two hundred thirty-four point five six**. Yet the string `1,234` can mean **1.234** (one point two three four) under one source contract, or **1,234** (one thousand two hundred thirty-four) under another. If a pipeline simply strips all dots and commas or guesses formats, values can be off by **a factor of 1,000** and still pass type casting.

This lesson belongs to the **Data Standardization** chapter of the **DATA_QUALITY** module. The module evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**; learners practice data profiling, quality rules and metrics, anomaly detection, error-record handling, and pipeline monitoring with SQL/Java. This topic dives into **locale-aware numeric and separator standardization**: clarifying how numeric strings are parsed, controlling decimal precision, storing canonical values, and preserving an audit trail.

> **Principle:** Before parsing a string as a number, you must know **which format contract the string belongs to**. Proper standardization is a **conditional, explainable, and testable** transformation—not arbitrary character replacement until a cast succeeds.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **decimal separators**, **thousands grouping separators**, **negative signs**, spaces, and Unicode characters inside numeric strings.
2. Explain why the same string can denote **different values** when the locale is unconfirmed.
3. Design a standardization contract covering `locale_tag`, unit/currency, precision, scale, whitespace rules, number formatting, and ambiguity handling.
4. Validate **source formatting prior to type conversion**; classify `MISSING`, `UNKNOWN_LOCALE`, `INVALID_FORMAT`, and `OVER_PRECISION`.
5. Use PostgreSQL `NUMERIC` and Java 17+ `BigDecimal` to store exact decimals without uncontracted rounding.
6. Write profiling queries by source/locale, reconcile `raw → parsed → published`, and detect format shifts after deployments.
7. Separate **number standardization** from **unit conversion, FX conversion, percentage calculation, and business rounding**.
8. Configure metrics, quality gates, quarantine, regression tests, and exercises handling ambiguous strings.

## 2. Three Things Commonly Mixed Up: Value, Representation, and Meaning

A numeric value has at least three layers:

| Layer | Example | Question to Answer |
|---|---|---|
| **Textual representation** | `1.234,56`, `1,234.56` | Which characters represent grouping and decimal separators? |
| **Canonical numeric value** | `1234.56` | What is the exact decimal value decoded per contract? |
| **Business semantics** | `1234.56 USD`, `1234.56 kg`, `12.3456%` | Is this money, mass, a ratio, or a count? What domain/rounding rules apply? |

Two distinct text strings can yield the **same numeric value** after standardization; yet you must not conclude two values mean the same thing if they differ in **measurement unit, currency, or timestamp**.

- **Validity:** does the source format match the published standard?
- **Consistency:** is the same quantity represented/converted consistently across layers?
- **Accuracy:** does the final value match authoritative receipts or reality?
- **Completeness:** are values and required locale/unit metadata present for interpretation?
- **Uniqueness:** was an event ingested twice, double-counting the total?
- **Timeliness:** does standardized data arrive in time for consumers?

Consequently, a successful `CAST` **does not prove data is right**. A string can be parsed under the **wrong locale** and still become a valid number.

## 3. Locale-Specific Separators

### 3.1. Typical Conventions

| Illustrative Locale/Contract | Decimal Separator | Common Grouping Separator | Writing 1234.56 |
|---|---|---|---|
| `vi-VN` (lesson contract) | Comma `,` | Dot `.` | `1.234,56` |
| `en-US` (lesson contract) | Dot `.` | Comma `,` | `1,234.56` |
| Conventions using spaces | Comma `,` | Space or NBSP/narrow NBSP | `1 234,56` or `1 234,56` |
| `hi-IN` Indian grouping | Dot `.` | Comma grouping 3 then 2 digits | `1,23,456.78` represents 123456.78 |

These examples illustrate **differences**, not a claim that every application or user in a country exports numbers identically. Each source system's contract is the governing authority. Specifically, `fr-FR` or space-grouped sources may use **U+00A0 (NO-BREAK SPACE)** or **U+202F (NARROW NO-BREAK SPACE)** rather than an ASCII space; visually they look alike, yet bytes differ.

In this lesson, the practice parser **supports only two approved formats**: `vi-VN` and `en-US`, ASCII minus `-`, optional grouping separators, and up to four fractional digits. Supporting sources with different grouping requires adding a **dedicated rule/version and matching tests**, never silently stripping all whitespace.

### 3.2. Same String, Two Values

| Source String | If `vi-VN` | If `en-US` |
|---|---:|---:|
| `1,234` | 1.234 | 1234 |
| `1.234` | 1234 | 1.234 |
| `1.234,56` | 1234.56 | Fails lesson rule |
| `1,234.56` | Fails lesson rule | 1234.56 |
| `1234,5` | 1234.5 | Fails lesson rule |
| `1234.5` | Fails lesson rule | 1234.5 |

**Note:** A comma in a Vietnamese display table and a dot in the canonical value are two **representations**. Stored as `NUMERIC`, numbers carry neither grouping separators nor locales; canonical notation such as `1234.56` is simply an invariant text representation for interchange/comparison.

If a source sends `1,234` **without a known locale**, the right state is neither `1234` nor `1.234`, but **`UNKNOWN_LOCALE` or `AMBIGUOUS_FORMAT`** per contract. Never guess based on "what looks reasonable" and overwrite raw data.

### 3.3. Signs, Spaces, and Symbols

Strings requiring deliberate handling:

- `-123,45`: valid under `vi-VN` syntax; whether **business-valid** depends on whether the field is a refund, revenue, quantity, etc.
- `(123.45)`: some accounting systems wrap negatives in parentheses, which this lesson's parser **does not support** without a dedicated rule.
- `+123.45`: explicit plus sign; do not pass it automatically if the contract permits only an optional minus sign.
- `1 234,56`: may contain NBSP; do not run `REPLACE(text, ' ', '')` expecting all whitespace types to be handled.
- `−123.45`: uses Unicode minus `U+2212`, **different bytes** from ASCII `-123.45`.
- `1e3`, `1E+3`: scientific notation; excluded from the illustrative input format even though programming languages understand it.
- `NaN`, `Infinity`: not valid monetary or quantity values under standard contracts.

**Rule:** validate the entire string after approved preprocessing steps. Support extra variants only when **source, meaning, and conversion are verified**.

## 4. Designing the Standardization Contract Before Writing One Line of SQL

Example pipeline ingesting transactions from two sources:

```text
raw_amount_events(
    batch_id TEXT,
    row_id TEXT,
    source_system TEXT,
    locale_tag TEXT,
    amount_raw TEXT,
    currency_code TEXT,
    amount_kind TEXT,
    ingested_at TIMESTAMPTZ
)
```

Illustrative rule specification:

| Attribute | Specification |
|---|---|
| `rule_id` | `LOCALE_DECIMAL_PARSE` |
| `rule_version` | `1.0.0` |
| Grain | One unique raw row per `(batch_id, row_id)` |
| Valid locales | `vi-VN`, `en-US` only; sourced from contracted source metadata |
| Decimal separator | `,` for `vi-VN`; `.` for `en-US` |
| Grouping separator | `.` for `vi-VN`; `,` for `en-US`; **three-digit groups** |
| Sign | Optional leading `-`; `+` and accounting parentheses unsupported |
| Integer part | Up to **14 digits**, excluding grouping separators and minus sign |
| Fractional part | Up to **4 digits**; if a decimal separator appears, at least 1 digit must follow |
| Whitespace | Leading/trailing ASCII U+0020 spaces only, then trimmed; internal spaces disallowed |
| Canonical representation | String `-1234.56` or `1234.56`, **no grouping separators** |
| Canonical numeric type | `NUMERIC(18,4)` (PostgreSQL) / `BigDecimal` (Java) |
| Missing `amount_raw` | `MISSING_AMOUNT`; never convert to 0 |
| Missing or unknown `locale_tag` | `UNKNOWN_LOCALE`; never guess format |
| Pattern failure | `INVALID_FORMAT`; keep raw for investigation |
| Precision exceeded | `OVER_PRECISION`; never coerce into a smaller type |
| Timestamps & evidence | `batch_id`, `row_id`, `source_system`, `rule_version`, `checked_at` |

**This is a teaching contract, not a mandatory global standard.** A source might mandate exactly two fractional digits, forbid grouping separators, include percentages, allow parenthesized negatives, or send scientific notation. Create a suitable rule/version instead of forcing every source into the configuration above.

### 4.1. A Numeric String Does Not Carry Its Unit

`12,50` under `vi-VN` is the decimal number **12.50**, not yet **12.50 VND**. Keep currency codes (`VND/USD`) or units (`kg/g`) in a dedicated field. Never infer currency from locale: a Vietnamese user can enter a USD transaction, and an `en-US` source can emit VND.

**Representation standardization** happens prior to **unit/FX conversion**. Example:

```text
amount_raw = '12,50'
locale_tag = 'vi-VN'
currency_code = 'USD'
             │ parse per vi-VN
             ▼
amount_decimal = 12.50
currency_code  = USD
             │ apply approved USD→VND quote
             ▼
amount_vnd = 312500 (at illustrative rate 25000 VND/USD)
```

Do not claim `parse` already converted USD to VND: those are two independent steps with separate contracts and evidence sources.

## 5. Step-by-Step Safe Standardization Flow

For each row:

1. **Keep raw immutable:** store original `amount_raw`, locale tag, source, trace keys, unit/currency, timestamps, and schema version.
2. **Validate metadata:** is `locale_tag` in the supported catalog and trusted per source contract? If not, return `UNKNOWN_LOCALE`.
3. **Apply approved whitespace handling:** in this lesson, trim only edge ASCII spaces; never strip arbitrary internal characters.
4. **Validate full string:** sign, integer digit count, exact three-digit grouping, valid decimal separator, and bounded fractional digits.
5. **Convert to invariant representation:** remove **only the identified locale's grouping separator**, and convert **only its decimal separator** to `.`.
6. **Check precision before casting:** integer digits must fit `NUMERIC(18,4)`; reject instead of silently rounding.
7. **Parse into exact decimal:** `NUMERIC`/`BigDecimal`; never use `float/double` for money or exact decimal values.
8. **Run separate business domain checks:** e.g., quantity ≥ 0, non-negative fee, refunds negative, valid currency.
9. **Round/convert units under a separate contract when needed:** keep both before/after values, mode, and version.
10. **Record outcome and evidence:** status, reason code, canonical number, raw, version, snapshot, metrics, and accept/quarantine action.

Processing diagram:

```text
RAW: original string + source locale + unit
       │
       ├── missing/unknown locale ─────────────────► QUARANTINE / UNKNOWN
       ▼
Strict lexical validation
       ├── malformed grouping / extra punctuation ─► INVALID_FORMAT
       ▼
Locale-aware normalization
       ├── too many integer/fraction digits ───────► OVER_PRECISION
       ▼
Exact decimal parse (NUMERIC / BigDecimal)
       ├── domain / sign / currency rule fails ────► BUSINESS_INVALID
       ▼
Canonical typed value + raw lineage
       │
       ├── approved unit/FX/rounding transformations
       ▼
ACCEPTED → FACT → reconciliation + monitoring
```

### 5.1. Why Not "Try Parsing Both Locales"?

A dangerous heuristic tries `vi-VN` first; if it fails, tries `en-US`; and if both succeed, picks the first. On `1,234`, **both succeed yet yield two different values**. The output then depends on **fallback order**, not on what the source data actually meant.

Sources omitting locale metadata may need resolution via **source schema, API contract, file type, versioned config, or vendor confirmation**. When uncertain and the difference matters, **quarantine/UNKNOWN** is safer than guessing.

### 5.2. Why Not Strip All Dots and Commas?

Example:

```text
Input vi-VN:      1.234,56
Replace all . , : 123456        (wrong; lost decimal separator)
Correct parse:    1234.56

Input en-US:      1,234.56
Strip all commas: 1234.56        (valid *only* after verifying en-US)
Yet input:        12,34.56
Strip commas:     1234.56        (looks right, yet original grouping was broken)
```

That means **order is mandatory**: validate original shape **then** normalize. Skipping validation turns malformed strings like `12,34.56` into valid numbers, erasing evidence of upstream defects.

## 6. Decimal Precision, Scale, and Rounding

### 6.1. Precision/Scale Is Distinct from Separators

`NUMERIC(18,4)` stores up to **18 decimal digits**, with **4 digits to the right of the decimal point**, leaving up to 14 integer digits in typical usage.

| Source String | Locale | Numeric Value | Representation Verdict |
|---|---|---|---|
| `1.234,56` | `vi-VN` | 1234.56 | Valid, 2 fractional digits |
| `1.234,5600` | `vi-VN` | 1234.5600 | Valid under contract allowing up to 4 digits |
| `1.234,56789` | `vi-VN` | — | Invalid: **5** fractional digits |
| `1,2300` | `vi-VN` | 1.2300 | 4 digits in representation, numerically equal to 1.23 |
| `123456789012345` | `en-US` | — | Exceeds 14 integer digits; do not auto-round |
| `123.456.789.012.345,67` | `vi-VN` | — | Valid grouping, yet 15 integer digits exceed precision |

`1,2300` having 4 fractional digits **does not imply** inaccurate value. If a rule allows at most 2 digits **in the source string**, it fails representation. If a rule requires exact storage to `0.01`, it may pass on **value** since `1.2300 = 1.23`. Distinguish the two rules.

### 6.2. Casting Before Validation Can Erase Original Errors

In PostgreSQL, casting `1.23456` to `NUMERIC(18,4)` **rounds** per the type's semantics. If the contract forbids more than 4 decimal places, casting destroys evidence that the source sent 5 digits.

```sql
SELECT
    '1.23456'::NUMERIC(18,4) AS cast_value,
    -- PostgreSQL result: 1.2346
    ROUND(2.5::NUMERIC, 0) AS positive_half,
    ROUND(-2.5::NUMERIC, 0) AS negative_half;
    -- Results: 3 and -3
```

In PostgreSQL, `ROUND(numeric, scale)` rounds exact midpoint `NUMERIC` ties **away from zero**. Java `BigDecimal.setScale(..., RoundingMode.HALF_UP)` matches this behavior on those numbers. However, **no single rounding mode fits every business**: `HALF_EVEN`, `HALF_UP`, `DOWN`, and rounding stage must be confirmed by the contract.

**Number standardization does not authorize rounding.** This lesson's parser accepts up to four fractional digits and retains exact decimal values; rounding to 2 currency decimals or 0 VND digits happens in a **separate business step** with versioning.

### 6.3. Exact Decimals Differ from `double`

`double/float` use binary representation, which cannot represent many decimal fractions like 0.1 exactly. Never check `double == 0.3` or sum money with `double` and treat the result as exact source truth.

In Java:

```java
BigDecimal a = new BigDecimal("0.1");
BigDecimal b = new BigDecimal("0.2");
System.out.println(a.add(b)); // 0.3

double x = 0.1 + 0.2;
System.out.println(x == 0.3); // false
```

Construct `BigDecimal` from **canonical strings**, never `new BigDecimal(0.1)`. In SQL, prefer `NUMERIC/DECIMAL` whenever exact decimal values are required.

## 7. PostgreSQL: Creating Raw Tables and Format Validation

Examples use **PostgreSQL 15+**. `$1` is the `batch_id` parameter. To keep SQL portable without depending on environment-specific locale libraries, we write **explicit patterns** for the two input contracts.

### 7.1. Storing Raw as Strings

```sql
CREATE TABLE raw_amount_events (
    batch_id TEXT NOT NULL,
    row_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    locale_tag TEXT,
    amount_raw TEXT,
    currency_code TEXT,
    amount_kind TEXT,
    ingested_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id, row_id)
);
```

**Important:** if the source is CSV, run a proper CSV parser handling quotes, comma delimiters, and encoding **before** inspecting `amount_raw`. Never run `SPLIT(',')` on a CSV line containing `"1,234.56"` and blame locale errors. Separating **field delimiters** from **internal number separators** is a separate task.

If a source provides `source_system` without row-level `locale_tag`, you may assign locale from a **governed, versioned contract** per source and record the provenance of that assignment. Never fall back to the processing server's current locale.

### 7.2. Classifying and Producing Canonical Values by Locale

This illustration allows three-digit grouping or **no grouping**, an optional `-` sign, and 1–4 fractional digits if present. Leading/trailing ASCII spaces are permitted, while internal spaces are invalid.

```sql
WITH input_rows AS (
    SELECT
        batch_id, row_id, source_system,
        locale_tag, amount_raw, currency_code,
        NULLIF(BTRIM(amount_raw), '') AS amount_token
    FROM raw_amount_events
    WHERE batch_id = $1
),
lexical AS (
    SELECT
        *,
        CASE
            WHEN locale_tag = 'vi-VN'
             AND LENGTH(amount_token) <= 40
             AND amount_token ~
                '^-?([0-9]{1,14}|[0-9]{1,3}(\.[0-9]{3})+)(,[0-9]{1,4})?$'
                THEN REPLACE(REPLACE(amount_token, '.', ''), ',', '.')
            WHEN locale_tag = 'en-US'
             AND LENGTH(amount_token) <= 40
             AND amount_token ~
                '^-?([0-9]{1,14}|[0-9]{1,3}(,[0-9]{3})+)(\.[0-9]{1,4})?$'
                THEN REPLACE(amount_token, ',', '')
            ELSE NULL
        END AS canonical_token
    FROM input_rows
),
sized AS (
    SELECT
        *,
        CASE
            WHEN canonical_token IS NOT NULL
            THEN LENGTH(
                LTRIM(SPLIT_PART(canonical_token, '.', 1), '-')
            )
            ELSE NULL
        END AS integer_digits
    FROM lexical
),
classified AS (
    SELECT
        *,
        CASE
            WHEN amount_token IS NULL
                THEN 'MISSING_AMOUNT'
            WHEN locale_tag IS NULL
              OR locale_tag NOT IN ('vi-VN', 'en-US')
                THEN 'UNKNOWN_LOCALE'
            WHEN canonical_token IS NULL
                THEN 'INVALID_FORMAT'
            WHEN integer_digits > 14
                THEN 'OVER_PRECISION'
            ELSE 'OK'
        END AS parse_status
    FROM sized
)
SELECT
    batch_id, row_id, source_system,
    locale_tag, amount_raw, currency_code,
    parse_status, canonical_token,
    CASE
        WHEN parse_status = 'OK'
        THEN canonical_token::NUMERIC(18,4)
        ELSE NULL
    END AS amount_decimal
FROM classified
ORDER BY row_id;
```

**Why is this query safer than a direct `CAST`?**

- `BTRIM` here trims only leading/trailing ASCII spaces by default, without stripping NBSP or internal spaces. Java in Section 9 enforces the same policy.
- Regex checks the **entire string**, valid locale-specific grouping, and at most 4 fractional digits, while bounding input length.
- Only when the pattern passes are the respective grouping separator removed and decimal separator replaced. Thus `1.234,56` → `1234.56`, while `12.34,56` → `INVALID_FORMAT`.
- After normalization, `integer_digits` enforces at most 14 integer digits. Correctly grouped strings exceeding the integer digit limit are classified `OVER_PRECISION`, never coerced.
- Only `parse_status='OK'` casts to `NUMERIC(18,4)`; `NULL` and malformed strings are never turned into 0.
- `canonical_token` is an **intermediate representation**, not source data. When storing in a metric store, retain `amount_raw` and `locale_tag` for traceability.
- The regex uses `[0-9]`, meaning **ASCII digits**; other numerals such as Arabic-Indic digits are rejected unless explicitly contracted.

**Known limitations:** the query only checks syntax and numeric representability. It does not prove the source-provided `locale_tag` is **truthful**, does not check currency/units, does not verify amounts against source documents, and does not catch duplicate or missing records.

### 7.3. Tricky Strings to Verify via a Test Matrix

| `locale_tag` | `amount_raw` | Result |
|---|---|---|
| `vi-VN` | `1.234,56` | `OK → 1234.5600` |
| `en-US` | `1,234.56` | `OK → 1234.5600` |
| `vi-VN` | `1,234` | `OK → 1.2340` |
| `en-US` | `1,234` | `OK → 1234.0000` |
| `vi-VN` | ` 25,50 ` | `OK → 25.5000` |
| `en-US` | `12,34.56` | `INVALID_FORMAT`, bad grouping |
| `vi-VN` | `12.34,56` | `INVALID_FORMAT`, bad grouping |
| `vi-VN` | `1234,56789` | `INVALID_FORMAT`, over 4 fractional digits |
| `en-US` | `1,234.5678` | `OK → 1234.5678` |
| `vi-VN` | `123.456.789.012.345,67` | `OVER_PRECISION` |
| Missing locale | `1,234` | `UNKNOWN_LOCALE` |
| `fr-FR` (unsupported) | `1 234,56` | `UNKNOWN_LOCALE` |
| `vi-VN` | `1 234,56` | `INVALID_FORMAT` (contains NBSP) |
| `en-US` | `(1,234.56)` | `INVALID_FORMAT` (parenthesized negative unsupported) |
| `en-US` | `NULL` | `MISSING_AMOUNT` |

If inputs **must contain exactly two decimal places**, create a separate pattern version: the current contract deliberately allows 0 to 4 digits. Never run tests expecting two digits and assume the rule didn't change.

## 8. PostgreSQL: Profiling Metrics, States, and Reconciliation

Store **every parse result** in a versioned table rather than mutating data in memory and discarding evidence:

```sql
CREATE TABLE dq_amount_parse_result (
    batch_id TEXT NOT NULL,
    row_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    locale_tag TEXT,
    parse_status TEXT NOT NULL,
    canonical_token TEXT,
    amount_decimal NUMERIC(18,4),
    rule_version TEXT NOT NULL,
    checked_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id, row_id),
    CHECK (parse_status IN (
        'OK', 'MISSING_AMOUNT', 'UNKNOWN_LOCALE',
        'INVALID_FORMAT', 'OVER_PRECISION'
    )),
    CHECK (
        (parse_status = 'OK' AND amount_decimal IS NOT NULL)
        OR (parse_status <> 'OK' AND amount_decimal IS NULL)
    )
);
```

In systems requiring multiple evaluations over the same snapshot, include **`run_id` in an append-only audit key** instead of overwriting old results. The DDL above illustrates a **current parse-state table for a single batch**, not a replacement for audit history.

### 8.1. Monitoring Quality by Source and Locale

```sql
SELECT
    source_system,
    locale_tag,
    COUNT(*) AS checked_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'OK'
    ) AS parsed_ok_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'MISSING_AMOUNT'
    ) AS missing_amount_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'UNKNOWN_LOCALE'
    ) AS unknown_locale_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'INVALID_FORMAT'
    ) AS invalid_format_rows,
    COUNT(*) FILTER (
        WHERE parse_status = 'OVER_PRECISION'
    ) AS over_precision_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE parse_status <> 'OK'
        ) / NULLIF(COUNT(*), 0), 4
    ) AS rejected_pct
FROM dq_amount_parse_result
WHERE batch_id = $1
GROUP BY source_system, locale_tag
ORDER BY rejected_pct DESC NULLS LAST, source_system;
```

The denominator must be the **evaluated source-row population**, with matching rule version and finalized batch. If the result table records only failing rows and omits passing ones, rates will be wrong. Never let `parse_status='OK'` mask missing source feeds: `checked_rows=0` must be reconciled against ingestion schedules and manifests.

### 8.2. Reconciling Raw Against Parse Results

```sql
-- Detect raw rows lacking a parse classification in the batch.
SELECT
    r.source_system,
    COUNT(*) AS raw_without_parse_result
FROM raw_amount_events AS r
LEFT JOIN dq_amount_parse_result AS p
  ON p.batch_id = r.batch_id
 AND p.row_id = r.row_id
WHERE r.batch_id = $1
  AND p.row_id IS NULL
GROUP BY r.source_system;
```

Do not check only raw → parsed; also search for parse results **lacking a matching raw row**, and verify `(batch_id,row_id)` uniqueness. When comparing accepted → fact, require one fact record per **contract-accepted row**; do not expect malformed raw rows to be published.

### 8.3. Reconciling Canonical Numbers After Transformation

Suppose `fact_amount_events(batch_id,row_id,amount_decimal,currency_code)` holds **one fact row per published `OK` row**; discrepancies can be detected via:

```sql
SELECT
    p.batch_id,
    p.row_id,
    p.amount_decimal AS expected_decimal,
    f.amount_decimal AS published_decimal
FROM dq_amount_parse_result AS p
LEFT JOIN fact_amount_events AS f
  ON f.batch_id = p.batch_id
 AND f.row_id = p.row_id
WHERE p.batch_id = $1
  AND p.parse_status = 'OK'
  AND (
      f.row_id IS NULL
      OR f.amount_decimal IS DISTINCT FROM p.amount_decimal
  );
```

This query checks identical `amount_decimal` values **prior to subsequent business transformations**. If the fact table stores **converted VND** or **0-decimal rounded** amounts, compare against the expected formula **after conversion/rounding**, rather than comparing directly to source `amount_decimal`.

In production, also check for **extra fact rows, duplicate fact rows, currency mismatches, and quarantine states**. A one-way `LEFT JOIN` does not prove complete data conservation.

## 9. Java 17+: Strict Parser and BigDecimal

Java offers `NumberFormat`, `DecimalFormat`, and `Locale` for formatting/parsing localized numbers. However, depending on configuration and APIs, some format parsers **can accept valid prefixes of a string or ignore grouping errors**. For data quality gates, use **full-string validation + explicit business rules** before constructing `BigDecimal`.

The code below deliberately matches PostgreSQL rules from Section 7: trims only leading/trailing ASCII spaces, applies dedicated patterns for `vi-VN`/`en-US`, caps at 14 integer digits and 4 fractional digits, and never silently rounds bad data:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.regex.Pattern;

public final class LocaleNumberNormalizer {
    public enum Status {
        OK, MISSING_AMOUNT, UNKNOWN_LOCALE,
        INVALID_FORMAT, OVER_PRECISION
    }

    public record Result(
        Status status,
        String canonicalToken,
        BigDecimal decimalValue
    ) {}

    // Matcher.matches() validates the ENTIRE string, not just a prefix.
    private static final Pattern VI = Pattern.compile(
        "-?([0-9]{1,14}|[0-9]{1,3}(\\.[0-9]{3})+)(,[0-9]{1,4})?"
    );
    private static final Pattern US = Pattern.compile(
        "-?([0-9]{1,14}|[0-9]{1,3}(,[0-9]{3})+)(\\.[0-9]{1,4})?"
    );

    public static Result parse(String localeTag, String raw) {
        // Trim only leading/trailing U+0020: matches default BTRIM
        // in the illustrative SQL contract.
        String token = raw == null ? null
            : raw.replaceAll("^ +| +$", "");

        if (token == null || token.isEmpty()) {
            return new Result(Status.MISSING_AMOUNT, null, null);
        }

        Pattern rule;
        if ("vi-VN".equals(localeTag)) {
            rule = VI;
        } else if ("en-US".equals(localeTag)) {
            rule = US;
        } else {
            return new Result(Status.UNKNOWN_LOCALE, null, null);
        }

        if (token.length() > 40 || !rule.matcher(token).matches()) {
            return new Result(Status.INVALID_FORMAT, null, null);
        }

        String canonical;
        if ("vi-VN".equals(localeTag)) {
            canonical = token.replace(".", "").replace(',', '.');
        } else {
            canonical = token.replace(",", "");
        }

        String integerPart = canonical.contains(".")
            ? canonical.substring(0, canonical.indexOf('.'))
            : canonical;
        if (integerPart.startsWith("-"))
            integerPart = integerPart.substring(1);

        if (integerPart.length() > 14) {
            return new Result(Status.OVER_PRECISION, null, null);
        }

        BigDecimal exact = new BigDecimal(canonical)
            .setScale(4, RoundingMode.UNNECESSARY);
        return new Result(Status.OK, canonical, exact);
    }

    public static void main(String[] args) {
        System.out.println(parse("vi-VN", "1.234,56"));
        // OK: canonicalToken=1234.56, decimalValue=1234.5600

        System.out.println(parse("en-US", "1,234.56"));
        // OK: canonicalToken=1234.56, decimalValue=1234.5600

        System.out.println(parse("vi-VN", "1,234"));
        // OK: decimalValue=1.2340

        System.out.println(parse("en-US", "1,234"));
        // OK: decimalValue=1234.0000

        System.out.println(parse("en-US", "12,34.56"));
        // INVALID_FORMAT
    }
}
```

**Points to remember:**

- `Matcher.matches()` checks the entire string; it will not accept `123abc` just because prefix `123` is valid.
- Java `String.replace(CharSequence, CharSequence)` performs literal replacement when stripping grouping characters, not regex.
- `setScale(4, RoundingMode.UNNECESSARY)` **never rounds**: for strings passing the pattern, fractional digits are ≤4, so scaling is exact.
- `BigDecimal` stores exact decimals; `compareTo` compares numeric value, whereas `equals` distinguishes scale. Storing as `1234.5600` does not mean the raw input contained four decimal digits.
- Both sides' contracts permit trimming edge ASCII spaces. Sources containing tabs, NBSP, Unicode minus signs, or different digit limits must be handled via a **new rule**, rather than silently loosening the validator.
- In production, also return `row_id`, `rule_version`, `reason_code`, raw reference, timestamp, and severity; this snippet only demonstrates parsing logic.

### 9.1. Never Use the Host Machine's Locale

Code such as:

```java
// Unsuitable for determining source data meaning:
java.util.Locale locale = java.util.Locale.getDefault();

// Specify the contract's locale rather than reading the host:
java.util.Locale configured =
    java.util.Locale.forLanguageTag("vi-VN");
```

Even when specifying the locale in code, still verify **the actual source complies with that contract**. A misconfigured locale can yield syntactically valid numbers with wrong values; that is an **accuracy risk** `BigDecimal` alone cannot catch.

### 9.2. Cross-Testing PostgreSQL and Java

A pipeline may use SQL in staging and Java in APIs. Maintain **golden test vectors** executed across **both**:

| Case | SQL | Java | Expectation |
|---|---|---|---|
| `vi-VN / 1.234,56` | `1234.5600` | `1234.5600` | Same value |
| `en-US / 1,234.56` | `1234.5600` | `1234.5600` | Same value |
| `vi-VN / 1,234` | `1.2340` | `1.2340` | Same value |
| `en-US / 1,234` | `1234.0000` | `1234.0000` | Same value |
| `vi-VN / 12.34,56` | `INVALID_FORMAT` | `INVALID_FORMAT` | Same reason |
| `en-US / 12,34.56` | `INVALID_FORMAT` | `INVALID_FORMAT` | Same reason |
| `vi-VN / 123.456.789.012.345,67` | `OVER_PRECISION` | `OVER_PRECISION` | Same reason |
| `vi-VN / NULL` | `MISSING_AMOUNT` | `MISSING_AMOUNT` | Same reason |

Add cases for **negatives, zero, 4 fractional digits, 5 fractional digits, leading zeros, missing locale, NBSP, Unicode minus, and control characters**. Any library/regex change must pass the entire suite before deployment.

## 10. Display Formatting Differs from Canonical Storage Form

You can store **one canonical decimal** and format it per user locale for display:

```text
Canonical numeric value: 1234.56

Display vi-VN: 1.234,56
Display en-US: 1,234.56
```

That is **number-to-string formatting**, not source-string parsing. When storing in APIs or exchanging between systems, prefer:

- Explicitly typed numeric fields per schema, or
- Invariant decimal strings **with no grouping separators**, using `.` as the decimal separator, paired with currency/unit and declared precision/scale.

Sending JSON with `"amount": "1.234,56"` without a locale invites consumer misinterpretation. Sending a JSON number `1234.56` to a consumer using `double` can cause monetary precision issues downstream; for monetary workflows, use **invariant decimal strings**, **integers in agreed minor units**, or a dedicated decimal schema, per inter-system contract.

**Never transmit a string containing grouping separators as if it were a canonical numeric value.** Grouping is for presentation; the canonical layer must be stable and versioned.

## 11. Special Cases Requiring Dedicated Rules

### 11.1. Special Whitespace Separators

Some sources format `1 234,56` using U+202F. Never do:

```text
Strip all whitespace → parse immediately
```

Because a space can be a valid grouping separator **in one source** yet an invalid character in another. The safe approach is: identify the exact Unicode character, confirm source locale/format, verify grouping positions, then transform under a versioned rule. If unsupported, return `UNSUPPORTED_FORMAT` or `INVALID_FORMAT` rather than silently accepting.

### 11.2. Indian and International Grouping Notations

`12,34,567.89` can be valid under an Indian grouping rule, yet **fails this lesson's `en-US` parser** because group `34` does not have 3 digits. Never write global logic assuming "every comma is a thousands separator." Add source contracts and golden tests for each grouping convention when actually needed.

### 11.3. Percentages, Currencies, Quantities, and Phone Numbers

- `12,5%` is not just a number with a comma: the parser must handle `%` and specify whether the canonical value is **12.5 percentage points** or **0.125 ratio**, per contract.
- `1.234,56 €` combines number and currency symbol: separate numeric value and currency properly; never strip `€` while forgetting to record the unit.
- `00123` may be a product/ZIP/ID code; **never convert to numeric** if leading zeros carry identity.
- `+84 901 ...` is a phone number, **not** an arithmetic quantity. The `+` sign and spaces carry distinct semantics.

The first rule is confirming which fields truly represent **arithmetic quantities**. Never standardize IDs, invoice codes, phone numbers, or area codes as money or quantities.

### 11.4. Inputs That Are Syntactically Valid Yet Semantically Wrong

A source configured as `en-US` that silently switched to `vi-VN` may send `1,234`. Both parsers accept it yet yield **different values**. Regex cannot prove the locale is right. You must:

1. Check source schema and producer application version.
2. Inspect format change notices, deployment logs, and file metadata.
3. Profile value distributions and separator ratios.
4. Reconcile a sample against authoritative source documents.
5. Publish a new contract version once confirmed; never silently rewrite historical data.

Distribution alerts are **investigation triggers**, not sufficient evidence to unilaterally switch locales and alter monetary amounts.

## 12. Designing Quality Metrics and Anomaly Alerts

A metric store should record `dataset`, `batch_id`, `source_system`, `locale_tag`, `rule_id`, `rule_version`, `checked_at`, numerator, denominator, gate verdict, and evidence links.

| Metric | Definition | Purpose |
|---|---|---|
| `raw_rows` | Total received rows in batch | Input denominator |
| `missing_amount_rows` | Raw `NULL` or blank per contract | Completeness |
| `unknown_locale_rows` | Missing or unsupported locale | Metadata quality & parseability |
| `invalid_format_rows` | Fails source pattern | Representation validity |
| `over_precision_rows` | Integer digits exceed declaration | Prevents overflow/precision loss |
| `parsed_ok_rows` | Parsed into exact decimal | Standardization coverage |
| `parse_reject_rows` | All statuses other than `OK` | Set needing remediation/quarantine |
| `parse_reject_pct` | `100 × parse_reject_rows / raw_rows` | Tracks defect rate |
| `parse_result_coverage` | Raw rows with exactly one parse result / raw rows | Prevents dropping rows before measurement |
| `value_reconciliation_mismatch` | Published value differs from canonical after relevant rules | Detects faulty transformations |
| `unexpected_separator_shift` | Sharp shift in separator ratios per source | Alerts on format changes |
| `amount_exposure_of_rejected_rows` | Impact value if safely derivable from evidence | Assesses risk; never guess values for unparsed rows |

**Never sum all rule failures and call that the distinct failed row count** if one row can break multiple rules. When storing multiple `reason_code`s per row, compute `distinct_rejected_rows` by source key.

### 12.1. Baselines and Risk-Based Thresholds

Suppose source `WEB_VN` historically passed the `vi-VN` parser for over **99.9%** of rows across finalized batches. Post-deploy, the invalid-format rate jumps from **0.1%** to **12%**, mostly strings like `1,234.56`. This signals the source may have shifted to `en-US` formatting—**not permission** for the pipeline to auto-switch locales and keep publishing.

Illustrative thresholds:

- Monetary settlement datasets: **zero tolerance** for unparseable amounts or unverified locales; **BLOCK** affected batches/consumers.
- Non-transactional research datasets: may **WARN + quarantine** bad rows if consumers consent and dropped counts are disclosed.
- A sudden shift in separator usage by source can trigger **early investigation**, even before breaching batch-wide error thresholds.
- When `raw_rows = 0`, reject rate is **undefined**. Inspect manifests/heartbeats rather than marking `PASS` just because zero errors occurred.

Thresholds require an **approver, scope, version, and intended use**. Never use an averaged "quality score" to hide a 1,000× misparsed amount.

## 13. Preventing Errors at Every Pipeline Boundary

A safe pipeline can place independent gates at each stage:

**At ingestion:**

- Verify UTF-8 encoding, file/API schema, CSV delimiters, and quoting/escaping.
- Preserve raw string, source, locale metadata, hash/row ID, and snapshot.
- Verify expected row counts and unique keys so retries do not create duplicates.

**At validation/standardization:**

- Verify contracted locale; run versioned strict parser.
- Separate `MISSING/UNKNOWN_LOCALE/INVALID_FORMAT/OVER_PRECISION`, preserving reasons.
- Ensure `amount_decimal` is created without silent rounding or binary floats for money.

**At business transformation:**

- Check sign/range, currency, unit, and scale of published outputs.
- Convert units/FX using authoritative sources and timestamps with explicit rounding policies.
- Maintain idempotency; avoid row-multiplying JOINs.

**At publication:**

- Reconcile raw → parsed → accepted/quarantine → fact.
- Compare values in the **same unit and stage**, never comparing USD amounts directly to VND.
- Monitor reject rates by source/version and separator shifts.

Typical failure chain:

```text
Partner changes "1.234,56" → "1,234.56" without changing schema
    │
    ├─ strict vi-VN validator → INVALID_FORMAT, quarantine + alert
    │
    └─ if using "strip dots and commas" → 123456, may pass numeric cast
                                          → wrong money/quantity
                                          → wrong reports despite fake-pretty validity metric
```

**Failing early is better than publishing type-valid yet semantically wrong numbers.** Quarantine needs clear ownership, deadlines, and replay mechanisms; never silently drop errors and claim 100% output quality.

## 14. Investigation and Remediation Workflow When Source Formats Shift

1. **Confirm the incident:** lock down batch/source, timestamps, raw samples, failing patterns, and rule version; never alter raw data.
2. **Segment:** by `source_system`, API version, locale, date, file sender, file format, currency, and event type.
3. **Verify contract:** is the source authorized to change formats? Is locale metadata emitted alongside values? Was there a schema change notice?
4. **Reconcile samples:** use authoritative receipts/sources to distinguish parsing bugs from real economic data shifts.
5. **Finalize new rule:** add valid locale or pattern, define conversion, and test ambiguous cases.
6. **Shadow-run:** on the same snapshot, compare old/new parser versions; count `OK → FAIL`, `FAIL → OK`, and **numeric value** shifts.
7. **Approve and deploy:** release only after source owner and consumer sign-off, with versioning, audit, restatement policy, and rollback.
8. **Idempotent replay:** re-ingest quarantined rows; reconcile key sets, row counts, total amounts after proper FX/rounding, and publication time.
9. **Monitor post-fix:** reject rates, mismatches, locale distributions, and historical report impacts.

When two parsers produce **two different numeric values on the same string**, never pick one based on prevalence of other values. Require source evidence; otherwise keep **`AMBIGUOUS/UNKNOWN`**.

## 15. Practice Exercise with Solutions

Suppose a batch contains **12 monetary rows**. The contract matches Section 4: `vi-VN/en-US`, up to 14 integer digits and 4 fractional digits, three-digit grouping, optional leading minus, trimming only outer ASCII spaces. All rows carry currency in metadata; this exercise **evaluates only representation and numeric value**, without currency conversion.

| Row | `locale_tag` | `amount_raw` |
|---|---|---|
| R01 | vi-VN | `1.234,56` |
| R02 | en-US | `1,234.56` |
| R03 | vi-VN | `1,234` |
| R04 | en-US | `1,234` |
| R05 | vi-VN | ` 25,50 ` |
| R06 | en-US | `12,34.56` |
| R07 | vi-VN | `12.34,56` |
| R08 | vi-VN | `1234,56789` |
| R09 | en-US | `-10.50` |
| R10 | missing | `1,234` |
| R11 | vi-VN | `123.456.789.012.345,67` |
| R12 | vi-VN | `NULL` |

**Tasks:**

1. Classify each row as `OK/MISSING_AMOUNT/UNKNOWN_LOCALE/INVALID_FORMAT/OVER_PRECISION` and write canonical values for `OK` rows.
2. Count `OK` rows, each rejection category, and the batch reject rate.
3. Explain why R03 and R04 have identical strings yet different values. Can R10 be auto-converted to either value?
4. For R05, why are outer spaces stripped while spaces between groups fail under this contract?
5. Why shouldn't `1234,56789` be cast to `NUMERIC(18,4)` and marked pass?
6. If a system publishes R01, R02, R03, R04, R05, R09 without currency conversion, what is the arithmetic sum of **canonical values**? Why is that arithmetic sum **not automatically a valid report total**?
7. Name at least six audit/metric fields to retain and three verification steps when deploying a new parser version.

### 15.1. Answers and Explanations

| Row | Status | Canonical Value or Reason |
|---|---|---|
| R01 | `OK` | `1234.56` |
| R02 | `OK` | `1234.56` |
| R03 | `OK` | `1.234` |
| R04 | `OK` | `1234` |
| R05 | `OK` | `25.50` |
| R06 | `INVALID_FORMAT` | Grouping `12,34` violates `en-US` standard |
| R07 | `INVALID_FORMAT` | Grouping `12.34` violates `vi-VN` standard |
| R08 | `INVALID_FORMAT` | 5 fractional digits |
| R09 | `OK` | `-10.50` |
| R10 | `UNKNOWN_LOCALE` | Ambiguous string, do not guess |
| R11 | `OVER_PRECISION` | 15 integer digits after removing grouping separators |
| R12 | `MISSING_AMOUNT` | `NULL` value |

There are **6 `OK` rows** and **6 rejected rows**, a **50%** reject rate. Rejection breakdown: **3 `INVALID_FORMAT`, 1 `UNKNOWN_LOCALE`, 1 `OVER_PRECISION`, and 1 `MISSING_AMOUNT`**.

**R03 vs. R04:** Under `vi-VN`, comma is the decimal separator: `1,234 → 1.234`. Under `en-US`, comma is the thousands separator: `1,234 → 1234`. **R10** lacks a trusted locale, so it cannot be unambiguously interpreted.

**R05:** Only leading/trailing ASCII spaces may be trimmed; internal spaces between groups are outside the pattern. Supporting NBSP or space grouping requires a dedicated rule to avoid accepting malformed inputs blindly.

**R08:** Bypassing source validation and casting directly **rounds before knowing the input violated scale**. Parsing must classify `INVALID_FORMAT` and preserve raw for traceability.

**Arithmetic sum of the six `OK` rows:**

```text
R01  1234.560
R02  1234.560
R03     1.234
R04  1234.000
R05    25.500
R09   -10.500
----------------
      3719.354
```

**3719.354 is merely the arithmetic sum of canonical numbers.** If these rows span **multiple currencies**, you cannot treat it as valid revenue/total money until verifying currencies, sign directions, FX rates, timestamps, and rounding policies. In workflows permitting only `SALE > 0`, R09 may still be blocked at **business validity** despite passing numeric parsing.

Fields to retain: `batch_id`, `row_id`, `source_system`, `locale_tag`, `amount_raw` (or access-controlled raw reference), `parse_status`, `canonical_token`, `amount_decimal`, `rule_id/version`, `checked_at`, `currency_code`, `reason_code`, `run_id`, and `evidence_ref`. When changing parser versions: run **golden tests** on both SQL and Java, **dual-run** on the same snapshot to count status and value shifts, and **reconcile accepted/quarantine/fact** post-replay before consumer release.

## 16. Key Takeaways

Locale-aware number standardization is the process of **knowing the locale contract → validating the entire source string → verifying decimal separator, grouping, sign, and length → converting to an invariant decimal form → parsing with an exact numeric type → validating business domain rules and reconciling end-to-end**. Never guess locale from string appearance, never strip separators blindly, and never silently round to pass validators. Retain **raw, locale, rule version, canonical value, status, and source evidence** to distinguish formatting defects from value defects, audit changes, and reprocess affected rows accurately.
