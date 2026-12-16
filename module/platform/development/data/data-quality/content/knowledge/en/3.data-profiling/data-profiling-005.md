# Profiling Length, Character Patterns, and Type Convertibility

## 1. Position of This Lesson in Data Profiling

In data ingestion systems, not every field arrives in the exact target type required. CSV files may deliver monetary amounts, customer IDs, and transaction dates as strings; partner APIs may send phone numbers with whitespace; legacy systems store dates as `DD/MM/YYYY` while newer ones use `YYYY-MM-DD`. A column declared as `TEXT` does not guarantee that its values share a uniform structure.

**Data profiling** is the step of inspecting a dataset to understand its shape, distribution, and error signals before establishing or adjusting quality rules. Three foundational checks for text fields are:

1. **Length:** how many characters or bytes are present; do values fall within expected bounds?
2. **Character pattern:** do values contain letters, digits, separators, special characters, or unexpected characters; do they match the specified structure?
3. **Type convertibility:** can strings be **safely and deterministically** converted to numbers, dates, timestamps, or other target types?

These three checks primarily provide evidence for the **validity** dimension and partially for **completeness** in Data Quality. They also help surface **consistency** issues when different sources use different representations. However, a value with the right length, valid regex, and successful parse can still be **inaccurate** against reality, **duplicated (uniqueness)**, or **late (timeliness)**. Profiling therefore belongs within a comprehensive six-dimension data quality framework rather than replacing reconciliation and pipeline monitoring.

Running example: the platform receives customer and transaction data from `WEB`, `POS`, and `PARTNER`. Data initially lands in `raw_customer_feed`, where `customer_id_text`, `phone_text`, `amount_text`, and `event_date_text` are all strings. Our task is to discover which formats actually appear and measure convertibility before moving records into a standardized table for SQL, Java, BI, and reporting.

### Learning Outcomes

After this lesson, learners will be able to: choose the right length unit; profile length distributions and character classes; write SQL expressions to detect invalid patterns; test numeric/date conversion without failing entire batches; separate missing, unconvertible, and business-rule-violating values; record metrics; and route defective records into controlled handling.

## 2. Length Profiling: Characters, Bytes, and Display Units

When a requirement states "customer ID at most 20 characters," we must specify precisely what **character** means. Systems commonly measure length in three different ways:

| Unit | Meaning | When to use |
|---|---|---|
| **Byte** | Number of bytes when encoded, usually UTF-8. | Payload limits, file sizes, protocol fields with byte caps. |
| **Unicode code point** | Logical Unicode character unit. | Most text-data length rules, though not always identical to "visible character." |
| **Grapheme cluster** | One user-perceived character, possibly composed of multiple code points. | Display name limits and UI length validation. |

For example, the string `A😀` has **2 code points**, **3 UTF-16 code units** (Java `String.length()`), and **5 UTF-8 bytes**. Two representations `é` (single code point) and `e◌́` (`e` + combining accent, two code points) may render identically. To compare strings consistently, consider Unicode **NFC** normalization per contract; never silently strip diacritics from person names or identifiers.

In PostgreSQL:

```sql
SELECT
    char_length('A😀') AS characters,     -- 2
    octet_length('A😀') AS utf8_bytes;    -- 5 with UTF-8
```

In Java 17:

```java
String text = "A😀";
System.out.println(text.length());                      // 3 UTF-16 units
System.out.println(text.codePointCount(0, text.length())); // 2 code points
System.out.println(text.getBytes(java.nio.charset.StandardCharsets.UTF_8).length); // 5 bytes
```

Both **post-normalization length** and **raw length** matter: ID `" C002 "` is 6 characters before trimming the two outer spaces, and 4 characters afterward. Storing only cleaned values hides which source keeps sending extra whitespace.

### Metrics to Collect

- Row count with `NULL`; row count with empty string `''`; row count with spaces or whitespace only.
- Minimum, maximum, mean, and percentile lengths (p50, p95, p99); count exceeding thresholds.
- Bucketed distribution, such as `0`, `1–4`, `5–10`, `11–20`, `>20` characters.
- Length delta before and after whitespace trimming, Unicode normalization, or mapping.
- Lengths sliced by `source_system`, `batch_id`, and time to spot changes after a source release.

For example, on `customer_id_text`, the contract requires **4–20 code points after trimming boundary whitespace**. Measure missing rate, present-but-out-of-range rate, and boundary-whitespace rate separately. In PostgreSQL, `BTRIM(text)` trims standard whitespace by default per its implementation; **do not assume it normalizes every Unicode whitespace character**. Handling non-breaking spaces (NBSP) or tabs requires explicit rules and per-source tests.

## 3. SQL for Profiling Length Distributions

Assume the following table exists:

| Column | Example type | Meaning |
|---|---|---|
| `batch_id` | `text` | Batch under inspection. |
| `source_system` | `text` | Originating system. |
| `record_id` | `text` | Ingestion row trace ID. |
| `customer_id_text` | `text` | Raw customer ID. |
| `email_text` | `text` | Raw email. |
| `phone_text` | `text` | Raw contact number. |
| `amount_text` | `text` | Monetary amount as string. |
| `event_date_text` | `text` | Business date as string. |

Observation grain in this example: **one record of one ingestion delivery (ingestion record)**. `record_id` supports traceability; resent records may appear multiple times and must be evaluated for business-key uniqueness in a separate step.

Measure lengths per source while preserving a missing-source bucket:

```sql
WITH scoped AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        customer_id_text,
        NULLIF(BTRIM(customer_id_text), '') AS customer_id_norm
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
)
SELECT
    source_group,
    COUNT(*) AS rows_checked,
    COUNT(*) FILTER (WHERE customer_id_text IS NULL) AS null_count,
    COUNT(*) FILTER (WHERE customer_id_text = '') AS empty_count,
    COUNT(*) FILTER (
        WHERE customer_id_text IS NOT NULL AND customer_id_norm IS NULL
    ) AS blank_count,
    COUNT(*) FILTER (WHERE customer_id_norm IS NOT NULL) AS present_count,
    MIN(char_length(customer_id_norm)) AS min_length,
    MAX(char_length(customer_id_norm)) AS max_length,
    ROUND(AVG(char_length(customer_id_norm)), 2) AS avg_length,
    COUNT(*) FILTER (
        WHERE customer_id_norm IS NOT NULL
          AND char_length(customer_id_norm) NOT BETWEEN 4 AND 20
    ) AS out_of_range_count,
    COUNT(*) FILTER (
        WHERE customer_id_text IS NOT NULL
          AND customer_id_text <> BTRIM(customer_id_text)
    ) AS trim_changed_count
FROM scoped
GROUP BY source_group
ORDER BY source_group;
```

Here `null_count`, `empty_count`, and `blank_count` describe distinct phenomena; `blank_count` **includes** empty strings, so do not add these columns together to get total missing. For total missing, use:

```sql
COUNT(*) FILTER (WHERE customer_id_norm IS NULL) AS missing_count
```

On an empty dataset, `GROUP BY` returns zero rows. The job must verify **whether the batch arrived on schedule and with expected counts** via a manifest or ingestion schedule; "zero failed rows" does not equal "passing quality."

To inspect the distribution, use length buckets:

```sql
WITH lengths AS (
    SELECT
        source_system,
        NULLIF(BTRIM(customer_id_text), '') AS normalized_value
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
)
SELECT
    COALESCE(source_system, 'UNKNOWN_SOURCE') AS source_group,
    CASE
        WHEN normalized_value IS NULL THEN 'MISSING'
        WHEN char_length(normalized_value) <= 4 THEN '01-04'
        WHEN char_length(normalized_value) <= 10 THEN '05-10'
        WHEN char_length(normalized_value) <= 20 THEN '11-20'
        ELSE 'GT-20'
    END AS length_bucket,
    COUNT(*) AS row_count
FROM lengths
GROUP BY 1, 2
ORDER BY 1, 2;
```

If `source_system` is sometimes empty or whitespace-only, normalize `source_system` the same way as in the first query so multiple "blank" groups are not generated. Choose bucket bounds based on actual data; a distribution can legitimately be multimodal if one source issues 8-character IDs and another issues 16-character IDs.

## 4. Character Pattern Profiling: From "Looks Like" to Validation Rules

Character patterns detect mixed data formats: phone numbers with `+`, spaces, or hyphens; lowercase mixed into customer IDs; emails containing spaces; postal codes missing leading zeros; or different decimal separators across sources.

### Four Profiling Layers

| Layer | Goal | Illustration |
|---|---|---|
| **Character class stats** | Count digits-only, alphanumeric, punctuation/whitespace strings. | `C001`, `c001`, `C-001`, ` C001 `. |
| **Shape** | Group values by generalized forms such as `LDDD`. | `A123` and `B456` share the shape one letter + three digits. |
| **Contract regex** | Determine whether rows match the canonical template. | `^[A-Z][0-9]{3,8}$` for an example customer ID. |
| **Semantic validation** | Determine whether values are actually allowed. | Does the customer ID exist; does the phone number belong to a valid directory? |

In regex:

- `^` and `$` anchor start/end of string; when matching the **entire value**, avoid unanchored regexes.
- `[A-Z]` matches one ASCII uppercase Latin letter; `[0-9]{3,8}` matches 3–8 ASCII digits.
- `[+-]?` is an optional sign; `\.` is a **literal dot**, distinct from `.` which matches nearly any character.
- `\s` or `\w` can vary across engines/languages; for international contact data, explicitly specify Unicode rules and character sets.

No short regex proves that an email or phone number **exists** or is **reachable**. For example, `name@example.com` may be syntactically valid yet have no mailbox; a 10-digit phone number may be unassigned. Avoid equating **pattern validity** with accuracy.

### SQL to Check Patterns and Surface Anomalous Formats

Illustrative interim contract for an internal source:

- `customer_id_text` after boundary trimming has one uppercase ASCII letter followed by 3–8 digits.
- `phone_text` after boundary trimming has 10 digits starting with `0`. This rule is **illustrative only** and does not cover international phone formats.
- `email_text` is profiled for **indicators** of a local part and domain around `@` with a dot in the domain; do not treat this as full email validation.

```sql
WITH norm AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        NULLIF(BTRIM(customer_id_text), '') AS customer_id_norm,
        NULLIF(BTRIM(phone_text), '') AS phone_norm,
        NULLIF(BTRIM(email_text), '') AS email_norm
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
)
SELECT
    source_group,
    COUNT(*) AS rows_checked,
    COUNT(*) FILTER (
        WHERE customer_id_norm IS NOT NULL
          AND customer_id_norm !~ '^[A-Z][0-9]{3,8}$'
    ) AS customer_id_pattern_fail,
    COUNT(*) FILTER (
        WHERE phone_norm IS NOT NULL
          AND phone_norm !~ '^0[0-9]{9}$'
    ) AS phone_pattern_fail,
    COUNT(*) FILTER (
        WHERE email_norm IS NOT NULL
          AND email_norm !~ '^[^[:space:]@]+@[^[:space:]@]+\.[^[:space:]@]+$'
    ) AS email_shape_fail
FROM norm
GROUP BY source_group;
```

**Watch the denominator:** the three `*_pattern_fail` columns count only **present** values that fail structure; null/blank values must be reported via a separate completeness metric. When measuring **pass rate across all rows required to have a value**, missing rows must count as **failures**; never divide pattern-matching rows by present rows and label it "overall source validity rate."

A way to explore data without locking immediately into a business regex is grouping by length/shape markers:

```sql
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
        AS source_group,
    CASE
        WHEN amount_text IS NULL OR BTRIM(amount_text) = ''
            THEN 'MISSING'
        WHEN BTRIM(amount_text) ~ '^[0-9]+$'
            THEN 'INTEGER_LIKE'
        WHEN BTRIM(amount_text) ~ '^[+-]?[0-9]+\.[0-9]+$'
            THEN 'DOT_DECIMAL'
        WHEN BTRIM(amount_text) ~ '^[0-9]+,[0-9]+$'
            THEN 'COMMA_DECIMAL_OR_SEPARATOR'
        ELSE 'OTHER'
    END AS observed_shape,
    COUNT(*) AS rows_seen
FROM raw_customer_feed
WHERE batch_id = :batch_id
GROUP BY 1, 2
ORDER BY 1, 2;
```

String `1,250` could be **one thousand two hundred fifty** or **one point two five zero**, depending on locale. Profiling only reports that commas appear; **never guess and strip/replace commas** in financial data without a per-source contract.

## 5. Type Convertibility Differs from Business Validity

A string can be **technically convertible** to a target type while still failing intended usage. For example:

| Source string | Technical conversion | Business validation |
|---|---|---|
| `"1250.00"` | Converts to decimal under dot-decimal convention. | Likely valid if amount is non-negative and unit is known. |
| `"-50.00"` | Converts to decimal. | May be invalid for standard sales; valid if defined as a refund. |
| `"1,250.00"` | Fails conversion under this example's **dot-only numeric template**. | Requires confirming thousands-separator/locale convention. |
| `"12.345"` | Converts to a 3-decimal-place number. | Fails a contract permitting at most 2 decimal places. |
| `"2026-02-30"` | Matches `YYYY-MM-DD` shape. | Not an existing calendar date; must be rejected by strict parsing. |
| `"2026/10/05"` | Parseable under an alternative format rule. | Fails contract requiring ISO `YYYY-MM-DD`. |
| `"000123"` | Convertible to integer. | If an identifier, integer casting loses leading zeros and can corrupt keys. |

**Convertibility** requires at least three independent checks:

1. **Syntax:** does the string match allowed representation (sign, decimal mark, digits, length, date format...)?
2. **Target type domain:** does the value fit target-type limits (e.g., decimal with specified precision/scale, valid calendar date)?
3. **Business semantics:** can amounts be negative, are dates too far in the future, should identifiers ever be cast to numbers?

When evaluating conversion, separate at least three statuses: **MISSING**, **PARSE_FAIL**, **PARSE_OK**. Only then evaluate **BUSINESS_RULE_FAIL** on parsed values. Do not turn parse failures into `0` or default dates; that erases audit trails and produces fake accuracy metrics.

### 5.1. Safe Numeric Conversion in PostgreSQL

Avoid running directly:

```sql
-- A single 'abc' value can fail the entire statement.
SELECT amount_text::numeric(12,2)
FROM raw_customer_feed;
```

In this example, the contract allows an optional `+`/`-` sign, 1–9 integer digits, and up to two decimal digits after a dot. The regex bounds **digit counts** so casting to `numeric(12,2)` will not overflow precision. Accepting negative signs at parse time **does not mean** negative amounts pass business rules.

```sql
WITH norm AS (
    SELECT
        batch_id, source_system, record_id,
        NULLIF(BTRIM(amount_text), '') AS amount_norm
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
),
parsed AS (
    SELECT *,
           CASE
               WHEN amount_norm IS NULL THEN 'MISSING'
               WHEN amount_norm ~ '^[+-]?[0-9]{1,9}(\.[0-9]{1,2})?$'
                    THEN 'PARSE_OK'
               ELSE 'PARSE_FAIL'
           END AS parse_status
    FROM norm
)
SELECT
    batch_id, source_system, record_id, amount_norm, parse_status,
    CASE WHEN parse_status = 'PARSE_OK'
         THEN amount_norm::numeric(12,2)
         ELSE NULL END AS amount_value
FROM parsed;
```

Points to note:

- `CASE` guards the cast with conditions that already **bounded range and digit length**, preventing common dirty-data failures; changes to the regex or target type must be tested together.
- `amount_norm = NULL` is recorded as `MISSING`, not `0`.
- `"1,250.00"` and `"12.345"` become `PARSE_FAIL` under the **current contract**; the source team must confirm whether additional formats are supported.
- Parsed values `< 0` become **BUSINESS_RULE_FAIL** when business rules require non-negative money; track that rate separately.
- Monetary fields should use exact decimal types, rounding rules, and consistent `currency`; do not convert currencies by arbitrarily stripping `$`/`₫` symbols.

### 5.2. Strict Date Conversion

Regex `^[0-9]{4}-[0-9]{2}-[0-9]{2}$` only checks **date shape**; it still accepts `2026-02-30`. Date data must actually be parsed.

In PostgreSQL, a helper function can be defined strictly for the contract's ISO date representation. Example for a controlled learning/migration environment:

```sql
CREATE OR REPLACE FUNCTION dq_try_iso_date(value_text text)
RETURNS date
LANGUAGE plpgsql
STABLE
STRICT
AS $$
BEGIN
    IF value_text !~ '^[0-9]{4}-[0-9]{2}-[0-9]{2}$' THEN
        RETURN NULL;
    END IF;
    RETURN value_text::date;
EXCEPTION
    WHEN invalid_datetime_format OR datetime_field_overflow
        THEN RETURN NULL;
END;
$$;

-- The function returns NULL for nonexistent dates or wrong shapes.
SELECT
    event_date_text,
    CASE
        WHEN NULLIF(BTRIM(event_date_text), '') IS NULL THEN 'MISSING'
        WHEN dq_try_iso_date(BTRIM(event_date_text)) IS NULL THEN 'PARSE_FAIL'
        ELSE 'PARSE_OK'
    END AS date_parse_status,
    dq_try_iso_date(BTRIM(event_date_text)) AS event_date
FROM raw_customer_feed
WHERE batch_id = :batch_id;
```

The function uses `::date` after validating shape and catching format/overflow errors. Do not assume `to_date` with a fixed pattern is a strict date validator without checking it: some converters roll/normalize invalid dates forward. For **timestamps**, distinguish **absolute instants**, **time zones**, and **local wall time**; business dates (date-only) must not automatically be treated as UTC timestamps.

## 6. Aggregating Conversion Rates and Quality Thresholds

Two commonly confused metrics:

\[
\mathrm{ParseRateAmongPresent} =
100\times\frac{\text{values successfully parsed}}
{\text{present values eligible for parsing}}
\]

\[
\mathrm{UsableRateAmongExpected} =
100\times\frac{\text{records with successfully parsed values}}
{\text{records required to have values in scope}}
\]

If a field is **required**, usable rate includes missing values in the denominator. If optional, clearly state the eligible population, e.g., only orders choosing a given payment method. Never divide by `COUNT(value)` and label it "overall quality rate": `COUNT(value)` skips `NULL`, while `''` still counts as non-NULL.

SQL example counting by source using the numeric parsing rules from Section 5:

```sql
WITH normalized AS (
    SELECT
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        NULLIF(BTRIM(amount_text), '') AS amount_norm
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
),
assessed AS (
    SELECT source_group, amount_norm,
           CASE WHEN amount_norm ~ '^[+-]?[0-9]{1,9}(\.[0-9]{1,2})?$'
                THEN 1 ELSE 0 END AS parse_ok
    FROM normalized
)
SELECT
    source_group,
    COUNT(*) AS rows_expected,
    COUNT(*) FILTER (WHERE amount_norm IS NULL) AS missing_count,
    COUNT(*) FILTER (WHERE amount_norm IS NOT NULL) AS present_count,
    SUM(parse_ok) AS parse_ok_count,
    COUNT(*) FILTER (
        WHERE amount_norm IS NOT NULL AND parse_ok = 0
    ) AS parse_fail_count,
    ROUND(
        100.0 * SUM(parse_ok)
        / NULLIF(COUNT(*) FILTER (WHERE amount_norm IS NOT NULL), 0), 2
    ) AS parse_rate_among_present_pct,
    ROUND(100.0 * SUM(parse_ok) / NULLIF(COUNT(*), 0), 2)
        AS usable_rate_among_expected_pct
FROM assessed
GROUP BY source_group
ORDER BY source_group;
```

If a group has zero supplied values, `parse_rate_among_present_pct` is `NULL` (insufficient denominator), while `usable_rate_among_expected_pct` equals `0%` if the group has required rows. When a **batch is completely empty**, `GROUP BY` returns no groups; a separate batch/manifest check must flag **missing data** rather than assuming 100%.

**Illustrative thresholds** for a dataset with a required monetary field:

| Rule | Condition | Example handling on violation |
|---|---|---|
| `DQ-LEN-01` | 100% of customer IDs have 4–20 code points after specified normalization. | Quarantine offending rows or fix at source. |
| `DQ-PAT-01` | Internal IDs match `^[A-Z][0-9]{3,8}$`. | Store failing samples and analyze violating source groups. |
| `DQ-NUM-01` | ≥ 99.9% of required amounts parse into contract decimal. | Alert or block publish based on criticality. |
| `DQ-DATE-01` | 100% of required event dates are real calendar dates in ISO form. | Quarantine records lacking a reliable date. |
| `DQ-DOMAIN-01` | Amounts are non-negative for standard sales transactions. | Verify refund exceptions; never silently flip signs. |
| `DQ-VOL-01` | Expected batch and source groups all appear. | Alert on missing batch/source; do not treat `NULL` rate as passing. |

These thresholds are **training examples**; business stakeholders must agree on thresholds based on intended use, risk level, and source characteristics.

## 7. Equivalent Validation in Java 17

Java is well suited for classifying errors right at ingestion before writing to standardized tables. The following example uses `BigDecimal` for money, `LocalDate` with strict resolution for dates, `Pattern` for customer IDs, and returns error codes suitable for batch aggregation. This is a **single-record check**; key-duplicate detection and authoritative-source reconciliation still require dataset-level rules.

```java
import java.math.BigDecimal;
import java.text.Normalizer;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

public final class RawTextProfiler {
    private static final Pattern CUSTOMER_CODE =
        Pattern.compile("[A-Z][0-9]{3,8}");
    private static final Pattern AMOUNT =
        Pattern.compile("[+-]?[0-9]{1,9}(?:\\.[0-9]{1,2})?");
    private static final Pattern DATE_SHAPE =
        Pattern.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}");
    private static final DateTimeFormatter ISO_DATE =
        DateTimeFormatter.ISO_LOCAL_DATE
            .withResolverStyle(ResolverStyle.STRICT);

    public record RawRecord(
        String recordId,
        String customerIdText,
        String amountText,
        String eventDateText
    ) {}

    public record Result(
        String recordId,
        List<String> violations,
        BigDecimal parsedAmount,
        LocalDate parsedEventDate
    ) {}

    private static String normalize(String original) {
        if (original == null) return null;
        String cleaned = Normalizer.normalize(original, Normalizer.Form.NFC)
            .strip();
        return cleaned.isEmpty() ? null : cleaned;
    }

    public static Result inspect(RawRecord raw) {
        List<String> violations = new ArrayList<>();
        String id = normalize(raw.customerIdText());
        String amountText = normalize(raw.amountText());
        String dateText = normalize(raw.eventDateText());

        if (id == null) {
            violations.add("MISSING_CUSTOMER_ID");
        } else {
            int codePoints = id.codePointCount(0, id.length());
            if (codePoints < 4 || codePoints > 20) {
                violations.add("CUSTOMER_ID_LENGTH_FAIL");
            }
            if (!CUSTOMER_CODE.matcher(id).matches()) {
                violations.add("CUSTOMER_ID_PATTERN_FAIL");
            }
        }

        BigDecimal parsedAmount = null;
        if (amountText == null) {
            violations.add("MISSING_AMOUNT");
        } else if (!AMOUNT.matcher(amountText).matches()) {
            violations.add("AMOUNT_PARSE_FAIL");
        } else {
            // Regex and length limit ensure string matches contract.
            parsedAmount = new BigDecimal(amountText);
            if (parsedAmount.signum() < 0) {
                violations.add("NEGATIVE_AMOUNT");
            }
        }

        LocalDate parsedDate = null;
        if (dateText == null) {
            violations.add("MISSING_EVENT_DATE");
        } else if (!DATE_SHAPE.matcher(dateText).matches()) {
            violations.add("EVENT_DATE_FORMAT_FAIL");
        } else {
            try {
                parsedDate = LocalDate.parse(dateText, ISO_DATE);
            } catch (DateTimeParseException ex) {
                violations.add("EVENT_DATE_VALUE_FAIL");
            }
        }

        return new Result(
            raw.recordId(), List.copyOf(violations),
            parsedAmount, parsedDate
        );
    }
}
```

**Distinguishing outcomes:** `"-50.00"` produces `parsedAmount = -50.00` while also receiving `NEGATIVE_AMOUNT` when business rules disallow negative values. Conversely, `"abc"` yields `AMOUNT_PARSE_FAIL` and `parsedAmount = null`; numeric domain rules cannot be evaluated on an unparsed value.

Java `String.length()` returns UTF-16 code units, so the code uses `codePointCount` for code-point length rules. `String.strip()` handles many Unicode whitespace characters but not all (such as NBSP); normalization must be defined and tested per source. If the contract specifies **grapheme clusters**, use a proper grapheme-counting tool rather than `codePointCount`.

In production, keep configuration outside code: date formats, locales, lengths, error codes, severities, and rule versions belong in a catalog. Never dump raw emails or phone numbers into unrestricted logs; use `record_id` and protected data references.

## 8. Profiling by Source, Detecting Anomalies, and Routing Errors

Aggregating by `source_system` can reveal defects isolated to a single API or region. For example, `WEB` sends dot-decimal amounts while `PARTNER` sends comma-formatted amounts. If all sources are forced through one parser before classification, the pipeline turns a representation difference into data errors even when the partner obeys its own contract.

Common workflow:

```mermaid
flowchart LR
    A["Raw: preserve original payload"] --> B["Count nulls, lengths, patterns"]
    B --> C["Classify formats by source"]
    C --> D["Strict parse per contract"]
    D -->|PARSE_OK| E["Check business domain"]
    D -->|MISSING / PARSE_FAIL| F["Quarantine + reason code"]
    E -->|Valid| G["Standardized table"]
    E -->|Violation| F
    F --> H["Investigate, fix source/mapping, replay"]
    H --> D
    G --> I["DQ metrics + pipeline monitoring"]
    F --> I
```

Phenomena worth monitoring:

- p95 `customer_id` length suddenly jumps from 8 to 120 characters after a source deploys a new API;
- share of lowercase characters in customer IDs spikes, indicating a key-generation change;
- new groups of comma-formatted amounts or currency symbols appear;
- rate of shape-valid but **unparseable** dates increases after a source changes timezone/format;
- files still have normal row counts while `NULL` rates on required fields surge;
- `PARSE_OK` stays constant while negative amounts rise, indicating a **business domain** issue rather than a format error.

Drift analysis should compare against baselines of the same source type, day-of-week, and schedule. Higher absolute error counts can simply reflect higher data volume; track **numerator, denominator, and rate** together. For small-volume segments, display `n` and avoid strong statistical conclusions from a handful of rows, while still handling critical required-field errors per record.

### Storing Evidence and Remediation

A violation record should capture `dataset_id`, `batch_id`, `source_system`, `record_id`, `field_name`, `rule_id`, `rule_version`, `observed_shape`, observed length, `reason_code`, evaluation timestamp, and an access-controlled reference to the raw payload. For sensitive fields, record only masked/hashed values or shape statistics rather than exposing raw values on dashboards.

**Quarantine** records that fail mandatory conversion while enabling source fixes, approved mapping updates, or idempotent replay. Lossy transformations (dropping leading zeros on IDs, guessing comma replacements, coercing invalid dates to the next day) are risks, not default "cleaning" steps.

## 9. Hands-On Exercise with a Small Dataset

Suppose batch `B-1210` has 8 rows, amounts must use a dot decimal with **at most 2 decimal digits**, dates follow `YYYY-MM-DD`, and `customer_id` matches `^[A-Z][0-9]{3,8}$` after boundary whitespace trimming.

| record_id | source | customer_id_text | amount_text | event_date_text |
|---|---|---|---|---|
| `r1` | `WEB` | `C001` | `1250.00` | `2026-10-01` |
| `r2` | `WEB` | ` C002 ` | `1,250.00` | `2026-10-02` |
| `r3` | `WEB` | `C003` | `abc` | `2026-02-30` |
| `r4` | `WEB` | `C004` | `-50.00` | `2026-09-12` |
| `r5` | `POS` | `NULL` | `NULL` | `NULL` |
| `r6` | `POS` | `C006` | `0` | `2026-12-01` |
| `r7` | `POS` | `C007` | `12.345` | `2026/10/05` |
| `r8` | `POS` | `C008` | `+70.5` | `2026-11-30` |

In this illustrative table, `NULL` denotes a **true SQL null**, not the string `"NULL"`. The two spaces around ` C002 ` are raw data and must be preserved in raw storage for inspection.

**Practice tasks:**

1. Compute `NULL` count and min/max length of `customer_id_text` before and after trimming boundary whitespace. Explain why `r2`'s length differs.
2. Write a PostgreSQL query classifying `amount_text` into `MISSING`, `PARSE_FAIL`, and `PARSE_OK`. Compute parse rate among present values and usable rate across all 8 rows.
3. Inspect `event_date_text`: separate **wrong shape** from **right shape but nonexistent calendar date**. Do not rely on regex alone to declare dates valid.
4. Under a non-negative sales-amount rule, identify the row that parses as a decimal yet must receive `BUSINESS_RULE_FAIL`.
5. Write Java code using `BigDecimal` and `LocalDate` to classify all three error groups; ensure `NULL` is never turned into 0 or a default date.
6. Suppose `PARTNER` starts sending `1,250.00` more frequently today. Propose how to detect the per-source pattern shift, update the contract/mapping, and replay without creating duplicate transactions.

**Reference answers:**

- `customer_id_text` is missing in **1/8** rows (`r5`); `r2` is **6** code points before trim and **4** after trim. All remaining IDs match the pattern after trim.
- **7/8** rows have `amount_text`; the example numeric template matches `r1, r4, r6, r8`, i.e., **4/7 ≈ 57.14%** among present values and **4/8 = 50%** across the full required set. `r2` uses a comma, `r3` is non-numeric, `r7` has three decimal places, `r5` is missing.
- **7/8** rows have dates; dates parse successfully in `r1, r2, r4, r6, r8`, i.e., **5/7 ≈ 71.43%** among present values. `r3` has valid shape but **2026-02-30 does not exist**; `r7` has wrong separator shape; `r5` is missing.
- `r4` parses numerically but holds `-50.00`, violating the **non-negative amount domain** assumed by the exercise. **Do not** add this error to `PARSE_FAIL`.

## 10. Checklist for Production Implementation

1. **Define grain and contract:** which fields are identifiers, measures, dates, or free text; which are required; whether length is in bytes, code points, or graphemes; whether the contract varies by source/locale.
2. **Preserve raw data:** keep raw payloads and batch metadata to measure pre/post-normalization deltas; protect sensitive data.
3. **Profile before casting:** measure nulls, blanks, length distributions, character patterns, and formats observed in real data.
4. **Separate evaluation layers:** `MISSING`, `PARSE_FAIL`, `PARSE_OK`, and `BUSINESS_RULE_FAIL`; distinguish format from accuracy and timeliness.
5. **Choose right denominators:** publish expected, present, convertible, and failing counts together; detect missing batches or sources.
6. **Control changes:** version regexes/parsers, Unicode/locale mappings, precision/scale limits, and date contracts; review baselines when sources upgrade.
7. **Connect to operations:** record rule ID, owner, reason code, quarantine, quality gates, distribution-shift alerts, and idempotent replay.

Profiling length, character patterns, and type convertibility answers **"how is data currently represented, can it be safely converted to the target type, and where—at which source or rule—do errors originate?"** When combined with accuracy reconciliation, uniqueness checks, consistency validation, and timeliness monitoring, teams have the evidence needed to govern data quality end-to-end across pipelines rather than stopping at format checks.
