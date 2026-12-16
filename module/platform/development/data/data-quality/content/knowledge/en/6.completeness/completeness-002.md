# Distinguishing Null, Empty String, Whitespace, and Placeholder Values

## 1. Completeness Is Not Just Counting NULLs

Suppose a customer table has 10 rows, and only one row has `customer_id IS NULL`. If you immediately report "customer ID is 90% complete", that conclusion may be wrong: the remaining rows might contain `''` (empty string), `'   '` (spaces only), tabs, non-breaking spaces, `'N/A'`, or `'UNKNOWN'`. Under the data contract, all of those strings may **carry no real customer information**.

**Completeness** in the **DATA_QUALITY** module measures the degree to which required data is **present and usable for a defined purpose**. It is one of six quality dimensions alongside **validity, accuracy, consistency, uniqueness, and timeliness**. Simply checking whether a column is SQL `NULL` is only a starting point.

This topic focuses on four manifestations that are frequently conflated:

1. **`NULL`:** absence of a value at the database layer; not a text string.
2. **Empty string `''`:** a text value exists but has **0 characters**.
3. **Whitespace-only string:** contains characters, but after the agreed whitespace-trimming rule, no content remains.
4. **Placeholder/sentinel value:** strings like `'N/A'`, `'UNKNOWN'`, `'NULL'`, or `'-'` that *each field and source* uses to denote "unknown/unavailable".

A value can be **complete in terms of presence** yet **structurally invalid**: `customer_id = '0'` has one character so it is not automatically treated as missing; however, it may fail a rule requiring customer IDs to match `C123`. Likewise, a format-valid code can still be wrong against verified customer records (accuracy) or duplicate a business key (uniqueness).

### Learning Objectives

After this lesson, learners can:

- Classify and accurately count the four missing-value forms without double-counting across groups.
- Distinguish raw values, normalized values, invalid values, and not-applicable situations.
- Determine the **eligible denominator** for business-conditional required fields.
- Write PostgreSQL and Java 17 code for profiling, completeness checks, and failure-reason reporting.
- Set thresholds, monitor source-level shifts, quarantine, and replay without erasing original audit trails.

## 2. Concepts and Differences Across Data Layers

| Observed Data | Actual Value | Suggested Status | Notes |
|---|---|---|---|
| `NULL` | SQL `NULL` | `NULL_VALUE` | No text value; detected by `IS NULL`. |
| `''` | 0-character text | `EMPTY_STRING` | In PostgreSQL, `'' IS NULL` is false. |
| `'   '` | Three regular spaces | `WHITESPACE_ONLY` | `LENGTH` > 0, but `BTRIM` yields empty string. |
| Tab, newline | Whitespace chars other than space | `WHITESPACE_ONLY` per contract | Default PostgreSQL `BTRIM` does not remove all of these. |
| NBSP `U+00A0` | Non-breaking space | `WHITESPACE_ONLY` if contract includes NBSP | Do not assume every trim function shares the same Unicode set. |
| `'N/A'`, `'UNKNOWN'` | Real alphabetic text | `PLACEHOLDER` **per field** | Requires versioned whitelist; could be a valid label in another context. |
| `'NULL'` | Four characters `N U L L` | `PLACEHOLDER` if declared | Not identical to SQL `NULL`. |
| `'0'`, `'false'` | Text representing number/boolean | Initially `PRESENT` | Can be completely valid; do not auto-treat as missing. |
| `' C123 '` | Code with leading/trailing space | `PRESENT` after trim | Log normalization issue separately; retain raw for lineage. |

**Not all tools share the same representation.** In PostgreSQL, empty string and `NULL` are distinct values. Some database engines—such as Oracle with zero-length character strings—behave differently; do not port PostgreSQL assumptions across engines without testing.

At the transport layer, **an absent JSON field**, **a JSON field with `null`**, **a field with `""`**, and **a field with `"null"`** are four distinguishable cases. If the ingestion loader coerces all of them to SQL `NULL`, that distinction is lost. For CSV, blank cells, quoted empty strings, and `NULL` tokens also depend on **parser configuration**; store metadata or raw payloads if the distinction matters.

### Cases That Should Not Be Automatically Turned Into NULL

- **`0` and `0.00`:** zero inventory, zero discount, or zero amount can be valid business values. Mark as missing only if the contract *explicitly* uses 0 as a sentinel.
- **`false`:** a genuine negative boolean choice, such as `is_active = false`; not equivalent to "unanswered".
- **`'-'` or `'N/A'`:** may be a placeholder in one field yet meaningful text in another. Map by `dataset + field + source + version`.
- **`000123`:** an identifier with leading zeros; casting to integer and returning `123` can corrupt the key.
- **Masked value `'***'`:** may be access-control redaction rather than missing source data. Separate **masked/redacted** from missing if the pipeline performs data masking.

## 3. Choose Mutually Exclusive Classes and Retain Raw Data

Instead of storing overlapping flags with unclear precedence, define **mutually exclusive classes** for a string value:

| Label | Condition in Precedence Order | Example |
|---|---|---|
| `NULL_VALUE` | Source value is SQL `NULL`. | `NULL` |
| `EMPTY_STRING` | Source value is not `NULL` and equals `''`. | `''` |
| `WHITESPACE_ONLY` | Source has characters, but becomes empty after the **agreed** trim rule. | `'  '`, tab, NBSP if supported. |
| `PLACEHOLDER` | Trimmed string matches the sentinel list for that **specific field**. | `' n/a '` for `customer_id`. |
| `PRESENT` | Does not belong to the four classes above. | `'C123'`, `'0'`, `'C 123'`. |

This precedence ensures **each row falls into exactly one group**. Consequently, the counts across the five classes sum to the total records in the population; never sum overlapping `COUNT(NULL)`, `COUNT(empty)`, and `COUNT(blank)` flags.

Do not discard raw values right after normalization. A well-designed pipeline stores:

```text
raw_value            = " N/A "
normalized_candidate = "N/A"
classification       = "PLACEHOLDER"
rule_id              = "DQ-COMP-CUSTOMER-001"
rule_version         = "2.0"
status               = "FAIL"  // if customer ID is required
reason_code          = "PLACEHOLDER_VALUE"
```

If the raw value is `' C123 '`, the classification can be `PRESENT` while the system records another rule, `TRIM_NEEDED`. Classifying missingness and detecting **formatting variations that need cleaning** serve two separate purposes.

### Unicode and Whitespace

Do not assume `trim()` or `BTRIM()` strips every whitespace character. Many characters resemble a space:

- **Regular space** `U+0020`: most common boundary character.
- **Tab** `U+0009`, line feed `U+000A`, carriage return `U+000D`: common in copy/pasted text or CSVs.
- **Non-breaking space (NBSP)** `U+00A0`: often introduced from web UIs or spreadsheets.
- **Ideographic space** `U+3000`: can appear in multilingual text.
- **Zero-width space** `U+200B`: not treated as whitespace by every library; can hide inside identifiers and requires a dedicated rule.

For names, addresses, and international text, Unicode NFC unifies equivalent representations, but never arbitrarily strip Vietnamese diacritics, strip all invisible characters, or alter raw content without a contract. Length measured in **bytes**, **Unicode code points**, or **display characters** are also distinct measurements.

## 4. Define "Missing" by Intended Use and Applicability

Consider customer data from `WEB` and `POS`:

| Field | Required Condition | Suggested Completeness Rule |
|---|---|---|
| `order_id` | All sales orders. | Not `NULL`, empty, whitespace, or contracted sentinel. |
| `customer_id` | Only `REGISTERED` orders. | Not in missing classes; `GUEST` does not require customer ID. |
| `phone` | Only orders opting for phone contact. | Must be present if `contact_method = PHONE`; format rule runs only when present. |
| `discount_code` | Only orders actually applying a promo code. | When `discount_applied = true`, promo code is required; otherwise not applicable. |
| `updated_at` | All change-sync records. | Must have a timestamp to measure timeliness; domain range checked by a separate rule. |

Suppose `customer_type = GUEST` and `customer_id = NULL`. The order can **satisfy the contract**: the required customer ID rule returns `NOT_APPLICABLE`. For `REGISTERED` with `customer_id = NULL`, the rule returns `FAIL`. For `customer_type = UNKNOWN`, a separate validity rule on customer type is needed; dependent rules can return `NOT_EVALUATED` until information resolves applicability.

Distinguish **row-level** from **dataset-level** completeness:

- A `REGISTERED` row missing customer ID is a row-level completeness failure.
- An entire missing batch, dropped partition, or source failing to deliver on schedule is a **batch/dataset-level** completeness failure. Without rows, `COUNT(*) FILTER (WHERE value IS NULL)` cannot detect it.
- Data with all fields populated but updated late is a **timeliness** issue, requiring freshness monitoring at ingestion and serving layers.

## 5. Completeness Formulas and Choosing the Right Denominator

For a field required on the eligible record set `R_req`:

\[
\text{Completeness Rate}(\%) =
100 \times \frac{\text{eligible rows with a usable value}}
{\text{total eligible rows required to have a value}}
\]

Under our example rules, "usable value in terms of presence" means classified as **`PRESENT`**, not necessarily passing every validity rule. A code `'0'` counts as **complete in presence** while still being **invalid** under a customer ID regex.

Important companion metrics:

| Metric | Numerator | Denominator | When to Use |
|---|---|---|---|
| `Physical non-null rate` | Values not SQL `NULL` | All rows in inspected set | Profiling physical null behavior. |
| `Logical completeness rate` | Required rows with `PRESENT` | In-scope required rows | Measuring completeness per contract. |
| `NULL / empty / whitespace / placeholder rate` | Rows in each class | Published in-scope rows | Diagnosing source/ETL root causes. |
| `Rule evaluation coverage` | Required evaluations yielding `PASS` or `FAIL` | Expected required evaluations | Detecting skipped rules or unresolved applicability. |
| `Batch/partition presence` | Batches/partitions fully received | Scheduled or manifested batches/partitions | Detecting whole-dataset gaps. |

Specifically:

1. **Do not use cleaned row counts as the denominator** when measuring raw quality: dropped errors disappear.
2. **Do not use `COUNT(field)` as the completeness denominator**: SQL skips `NULL` but still counts empty and whitespace strings.
3. **Do not set completeness = 100% when denominator is 0**: return `NULL`/`N/A`; also check whether a batch is missing.
4. If a field is **optional** across the entire dataset, missing values cannot be called errors without a contextual requirement.
5. Rates broken down by source/product/region must be aggregated using **sum of numerators / sum of denominators**, never by taking a simple average of differently sized group percentages.

## 6. PostgreSQL: Profiling NULL, Empty, Whitespace, and Sentinels Separately

Assume a table `raw_customer_feed` with:

```text
raw_customer_feed(
    batch_id          text,
    ingest_row_id     text,
    source_system     text,
    customer_type     text,    -- REGISTERED / GUEST
    customer_id_text  text,
    email_text        text,
    phone_text        text
)
```

The examples below use PostgreSQL and job parameter `:batch_id`. For `customer_id_text`, the approved policy treats `'N/A'`, `'NA'`, `'UNKNOWN'`, `'NULL'`, and `'-'` as placeholders (case-insensitive, only after boundary trimming).

For illustration, trimming removes **boundary whitespace in POSIX class `[:space:]`** and converts NBSP `U+00A0` to space before trimming. Test under your environment's encoding/collation. `U+200B` is not automatically removed in this example; if required, design an explicit rule.

```sql
WITH scoped AS (
    SELECT
        batch_id,
        ingest_row_id,
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        customer_type,
        customer_id_text
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
),
normalized AS (
    SELECT *,
        BTRIM(
            REGEXP_REPLACE(
                REPLACE(customer_id_text, CHR(160), ' '),
                '^[[:space:]]+|[[:space:]]+$',
                '', 'g'
            )
        ) AS candidate
    FROM scoped
),
classified AS (
    SELECT *,
        CASE
            WHEN customer_id_text IS NULL THEN 'NULL_VALUE'
            WHEN customer_id_text = '' THEN 'EMPTY_STRING'
            WHEN candidate = '' THEN 'WHITESPACE_ONLY'
            WHEN LOWER(candidate) IN
                 ('n/a', 'na', 'unknown', 'null', '-')
                 THEN 'PLACEHOLDER'
            ELSE 'PRESENT'
        END AS value_class
    FROM normalized
)
SELECT
    source_group,
    value_class,
    COUNT(*) AS rows_in_class
FROM classified
GROUP BY source_group, value_class
ORDER BY source_group, value_class;
```

Each row belongs to **one** class because `CASE` evaluates sequentially. The sum of `rows_in_class` across classes for a source equals the input row count from that source. `NULL` in `customer_id_text` remains `NULL` across normalization steps and is not confused with the string `'NULL'`.

### 6.1. Multi-Field Profiling with a Normalized Output Structure

When checking multiple fields with shared classification logic, unpivot them into `(field_name, raw_value)` pairs and apply sentinel policies **per field**:

```sql
WITH values_by_field AS (
    SELECT
        s.batch_id, s.ingest_row_id, s.source_system,
        f.field_name, f.raw_value
    FROM raw_customer_feed AS s
    CROSS JOIN LATERAL (
        VALUES
            ('customer_id', s.customer_id_text),
            ('email', s.email_text),
            ('phone', s.phone_text)
    ) AS f(field_name, raw_value)
    WHERE s.batch_id = :batch_id
),
normalized AS (
    SELECT *,
        BTRIM(REGEXP_REPLACE(
            REPLACE(raw_value, CHR(160), ' '),
            '^[[:space:]]+|[[:space:]]+$', '', 'g'
        )) AS candidate
    FROM values_by_field
)
SELECT
    field_name,
    COUNT(*) AS total_field_observations,
    COUNT(*) FILTER (WHERE raw_value IS NULL) AS null_count,
    COUNT(*) FILTER (WHERE raw_value = '') AS empty_count,
    COUNT(*) FILTER (
        WHERE raw_value IS NOT NULL
          AND raw_value <> ''
          AND candidate = ''
    ) AS whitespace_only_count,
    COUNT(*) FILTER (
        WHERE candidate IS NOT NULL
          AND candidate <> ''
    ) AS nonblank_count
FROM normalized
GROUP BY field_name
ORDER BY field_name;
```

In this query `nonblank_count` **includes placeholders**, because per-field sentinel lists have not yet been applied. Do not use this result to claim logical completeness. To classify placeholders, join against a configuration table keyed by `dataset, field_name, source_system, rule_version, token_normalized` to scope accurately rather than using a global list that misclassifies valid values.

## 7. PostgreSQL: Business-Conditional Completeness Checks

Consider the rule: **only `customer_type = REGISTERED` orders must have meaningful `customer_id`; placeholders listed above do not count as meaningful.** `GUEST` orders are exempt. Any `customer_type` outside these two values must be checked by a domain validity rule for `customer_type`; dependent completeness returns `NOT_EVALUATED`.

```sql
WITH scoped AS (
    SELECT
        batch_id, ingest_row_id,
        COALESCE(NULLIF(BTRIM(source_system), ''), 'UNKNOWN_SOURCE')
            AS source_group,
        customer_type, customer_id_text
    FROM raw_customer_feed
    WHERE batch_id = :batch_id
),
normalized AS (
    SELECT *,
        BTRIM(REGEXP_REPLACE(
            REPLACE(customer_id_text, CHR(160), ' '),
            '^[[:space:]]+|[[:space:]]+$', '', 'g'
        )) AS candidate
    FROM scoped
),
assessed AS (
    SELECT *,
        CASE
            WHEN customer_type = 'GUEST' THEN 'NOT_APPLICABLE'
            WHEN customer_type = 'REGISTERED' THEN
                CASE
                    WHEN candidate IS NOT NULL
                     AND candidate <> ''
                     AND LOWER(candidate) NOT IN
                         ('n/a', 'na', 'unknown', 'null', '-')
                         THEN 'PASS'
                    ELSE 'FAIL'
                END
            ELSE 'NOT_EVALUATED'
        END AS completeness_status
    FROM normalized
)
SELECT
    source_group,
    COUNT(*) AS input_rows,
    COUNT(*) FILTER (
        WHERE customer_type = 'REGISTERED'
    ) AS expected_registered,
    COUNT(*) FILTER (
        WHERE completeness_status = 'PASS'
    ) AS passed_required,
    COUNT(*) FILTER (
        WHERE completeness_status = 'FAIL'
    ) AS failed_required,
    COUNT(*) FILTER (
        WHERE completeness_status = 'NOT_APPLICABLE'
    ) AS not_applicable,
    COUNT(*) FILTER (
        WHERE completeness_status = 'NOT_EVALUATED'
    ) AS not_evaluated,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE completeness_status = 'PASS'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE customer_type = 'REGISTERED'
            ), 0
        ), 2
    ) AS registered_completeness_pct
FROM assessed
GROUP BY source_group
ORDER BY source_group;
```

**The denominator here is the number of `REGISTERED` orders**, not all rows and not just rows with a customer ID. If the source has many unrecognized `customer_type` values, do not treat the entire batch as adequately evaluated just because `REGISTERED` completeness is high; monitor `not_evaluated` alongside `customer_type` validity rules.

If you only need **anomaly alerting**, add a query grouped by `batch_id`, `source_group`, `value_class` on raw data to spot which source started sending `N/A` instead of `NULL`. When computing dataset-wide rates, retain **raw numerators/denominators** from every group.

## 8. Java 17: Classifying Unicode Whitespace and Placeholders

Java helps detect missing values at API boundaries or message stream consumers. Watch out for:

- `String.length()` counts **UTF-16 code units**, not user-perceived characters.
- `String.trim()` and `String.strip()` follow different rules, and `Character.isWhitespace` does not cover every Unicode space such as NBSP.
- For contracted rules, specify the exact character set handled, use code points when needed, and **preserve raw values**.

The Java 17 example below mirrors the `customer_id_text` policy from the SQL section. `isTrimSpace` covers both `Character.isWhitespace` and `Character.isSpaceChar` (capturing NBSP). Production software should configure sentinel whitelists separately per field/source/version.

```java
import java.text.Normalizer;
import java.util.Locale;
import java.util.Set;

public final class CompletenessClassifier {
    enum ValueClass {
        NULL_VALUE, EMPTY_STRING, WHITESPACE_ONLY,
        PLACEHOLDER, PRESENT
    }

    enum CheckStatus {
        PASS, FAIL, NOT_APPLICABLE, NOT_EVALUATED
    }

    record Classified(
        ValueClass valueClass, String normalizedCandidate
    ) {}

    private static final Set<String> CUSTOMER_ID_SENTINELS =
        Set.of("n/a", "na", "unknown", "null", "-");

    private static boolean isTrimSpace(int codePoint) {
        return Character.isWhitespace(codePoint)
            || Character.isSpaceChar(codePoint);
    }

    private static String trimWhitespace(String text) {
        int start = 0;
        int end = text.length();
        while (start < end) {
            int cp = text.codePointAt(start);
            if (!isTrimSpace(cp)) break;
            start += Character.charCount(cp);
        }
        while (end > start) {
            int cp = text.codePointBefore(end);
            if (!isTrimSpace(cp)) break;
            end -= Character.charCount(cp);
        }
        return text.substring(start, end);
    }

    static Classified classifyCustomerId(String raw) {
        if (raw == null) {
            return new Classified(ValueClass.NULL_VALUE, null);
        }
        if (raw.isEmpty()) {
            return new Classified(ValueClass.EMPTY_STRING, "");
        }

        String normalized = Normalizer.normalize(
            raw, Normalizer.Form.NFC);
        String candidate = trimWhitespace(normalized);

        if (candidate.isEmpty()) {
            return new Classified(
                ValueClass.WHITESPACE_ONLY, candidate);
        }
        if (CUSTOMER_ID_SENTINELS.contains(
                candidate.toLowerCase(Locale.ROOT))) {
            return new Classified(ValueClass.PLACEHOLDER, candidate);
        }
        return new Classified(ValueClass.PRESENT, candidate);
    }

    static CheckStatus checkRequiredCustomerId(
        String customerType, String rawCustomerId
    ) {
        if ("GUEST".equals(customerType)) {
            return CheckStatus.NOT_APPLICABLE;
        }
        if (!"REGISTERED".equals(customerType)) {
            return CheckStatus.NOT_EVALUATED;
        }
        return classifyCustomerId(rawCustomerId).valueClass()
            == ValueClass.PRESENT
            ? CheckStatus.PASS : CheckStatus.FAIL;
    }
}
```

Key takeaways:

- `null`, `""`, spaces, tabs, NBSP, and `" N/A "` fall into different classes, yet for `REGISTERED` orders all produce `FAIL` on the customer ID rule.
- `"0"` initially falls into `PRESENT` and passes **completeness**; a separate **validity** rule checks the allowed customer ID pattern.
- A string containing only zero-width space `U+200B` is not necessarily recognized by Unicode space methods; if it occurs in source data, add an explicit rule after impact evaluation.
- Java applies `Normalizer.Form.NFC` before building the candidate; the SQL above does not perform Unicode normalization. If you need **identical SQL and Java results across all Unicode**, normalize datasets through one unified, tested, versioned mechanism or restrict the contract to a defined character set. Never assume two trimming approaches behave identically on arbitrary Unicode.

**API-level checks do not replace dataset-level checks.** SQL is still needed to catch duplicate records, missing full batches, reconciliations, and serving-table freshness; parse/format and accuracy checks must run independently of completeness.

## 9. From Missingness Manifestations to Remediation

In operations, do not automatically turn every placeholder into `NULL` and drop rows. Classify them to find root causes and keep full lineage:

```mermaid
flowchart TD
    A["Raw payload + batch/source/row id"] --> B["Classify raw value"]
    B --> C{"Is field required in this context?"}
    C -->|Not applicable| D["NOT_APPLICABLE; retain raw data"]
    C -->|Undetermined| E["NOT_EVALUATED; report missing metadata"]
    C -->|Required| F{"Has real content per contract?"}
    F -->|Yes| G["PASS completeness; check validity/accuracy separately"]
    F -->|No| H["FAIL + reason_code"]
    H --> I["Quarantine / source feedback / approved cleansing"]
    I --> J["Idempotent replay and re-evaluation"]
    G --> K["Metrics, lineage, and monitoring"]
    E --> K
    J --> K
```

**Reason codes should be clearly separated**: `MISSING_NULL`, `EMPTY_STRING`, `WHITESPACE_ONLY`, `PLACEHOLDER_TOKEN`, `INVALID_APPLICABILITY`. For a record violating multiple fields, retain each violation by `(run_id, ingest_row_id, rule_id, rule_version)`; do not count retries as new failures.

| Case | Typically Appropriate Action | What to Retain |
|---|---|---|
| Required `order_id` is `NULL`/empty. | Quarantine row, do not sum transaction without a key. | Raw payload, row ID, batch, source, rule, and reason. |
| `customer_id` is a placeholder on `REGISTERED` order. | Request source fix or reconcile with authoritative profile. | Original token and sentinel list version. |
| `customer_id` missing on `GUEST`. | Acceptable under contract. | `NOT_APPLICABLE` status to keep denominator accurate. |
| `phone` is whitespace-only, but field is optional. | Log during profiling; do not fail general completeness. | Applicability condition and phenomenon frequency. |
| Source suddenly switches from `NULL` to `'UNKNOWN'`. | Alert on representation shift; inspect mapping or API. | Metrics by class, source, schema version, and shift timestamp. |
| Entire batch has zero rows. | Check schedule, manifest, ingestion status. | Expected volume/partition, SLA, and pipeline incident. |

**Controlled cleansing:** after classification, approved placeholders may be mapped to `NULL` in curated tables, provided **raw value**, `reason_code`, `rule_version`, and transformation rationale are preserved. Do not turn `0` into `NULL`, strip diacritics from people's names, or apply one source's sentinel tokens globally to all other sources.

## 10. Monitoring and Anomaly Detection Over Time

Metrics should be stored by `dataset_id`, `batch_id`, `source_system`, `field_name`, `rule_version`, `checked_at`, including **total rows**, **required rows**, **passing rows**, **missing rows per class**, and **unevaluated rows**. Group by region/product when business-relevant.

Signals to watch:

- **Physical nulls drop while logical completeness stays flat:** source replaced `NULL` with `'N/A'` or empty strings.
- **Whitespace-only spikes after a UI release:** the app saves spacebar-only inputs; frontend validation may have been bypassed.
- **Placeholders spike for one partner:** inspect mappings, CSV quoting, and API releases.
- **Abnormal length distributions:** `'0'`, invisible characters, or systematically truncated codes.
- **Group disparities:** low-volume sources can show high failure percentages from just a few rows; always publish `n`, failure count, and rate.
- **Absent batches:** never report "0 errors" when data has not arrived; monitor schedules and freshness.

Percentages must carry **numerator and denominator**, avoiding storing only rounded percentages. When updating sentinel lists, historical comparisons must pin rule versions or re-evaluate with a new version tag, because counts can shift even when raw data has not changed.

### Illustrative Quality Gate Thresholds

| Rule | Purpose | Example Action |
|---|---|---|
| `DQ-COMP-ORDER-ID`: every order has a real order ID. | Guarantee every transaction has an identifier key. | Quarantine failing rows; withhold unresolved slices from publication. |
| `DQ-COMP-CUSTOMER-ID`: `REGISTERED` orders have customer ID. | Ensure orders join cleanly to customer data. | Attach reason; alert or gate based on impact severity. |
| `DQ-COMP-CONTACT`: orders requesting phone call have contact number. | Support delivery operations. | Route to enrichment/follow-up queue. |
| `DQ-COMP-BATCH`: receive expected sources/partitions. | Prevent reports missing whole days or groups. | Block batch certification and alert ingestion team. |
| `DQ-RULE-COVERAGE`: required rules actually ran. | Avoid declaring data "clean" when checks skipped. | Mark incomplete and treat as pipeline error. |

Real thresholds must be approved by the data owner according to **intended use and criticality**, never blindly set to 100% for every field. An optional field missing 90% of the time may still meet contract; conversely, a financial key missing 0.1% may be unacceptable.

## 11. Practice Exercise: Looking Beyond the NULL Rate

A batch has **10 `REGISTERED` orders** with the following `customer_id_text` values:

| Row | Raw Value | Classification per Lesson Policy |
|---|---|---|
| `r1` | `'C101'` | `PRESENT` |
| `r2` | SQL `NULL` | `NULL_VALUE` |
| `r3` | `''` | `EMPTY_STRING` |
| `r4` | `'   '` (3 spaces) | `WHITESPACE_ONLY` |
| `r5` | Tab only (`U+0009`) | `WHITESPACE_ONLY` |
| `r6` | NBSP only (`U+00A0`) | `WHITESPACE_ONLY` |
| `r7` | `'N/A'` | `PLACEHOLDER` |
| `r8` | `' unknown '` | `PLACEHOLDER` |
| `r9` | `'0'` | `PRESENT` |
| `r10` | `'C999'` | `PRESENT` |

The completeness contract treats `'N/A'`, `'NA'`, `'UNKNOWN'`, `'NULL'`, and `'-'` as placeholders after agreed boundary whitespace trimming. A **separate validity rule** requires customer IDs to match `^C[0-9]{3}$`.

**Tasks:**

1. Compute the **physical non-null** rate and **logical completeness** rate across the 10 orders. Explain why they differ.
2. Compute the count and share of `NULL_VALUE`, `EMPTY_STRING`, `WHITESPACE_ONLY`, `PLACEHOLDER`, and `PRESENT`. Verify the five groups sum to 10.
3. Identify which row passes completeness yet **fails validity** against `^C[0-9]{3}$`.
4. Write a SQL `CASE` classifying the four missing forms in order, including string `'NULL'` and tabs, then compute the pass rate using **all 10 `REGISTERED` orders** as denominator.
5. Add two `GUEST` orders without customer IDs: does `REGISTERED` completeness change? If computing `NULL` rate across the whole batch, what does that metric mean?
6. From Java's `CompletenessClassifier`, explain why `"0"` is classified `PRESENT` yet can `FAIL` another rule; propose how to detect `U+200B` when it appears in IDs.
7. Suppose the next day `POS` sends zero orders despite a schedule expecting 500 orders: can a row-level rule catch this? Propose a batch-level completeness alert and required manifest fields.

### Reference Answers

- `NULL_VALUE = 1`, `EMPTY_STRING = 1`, `WHITESPACE_ONLY = 3`, `PLACEHOLDER = 2`, `PRESENT = 3`; sum `1+1+3+2+3=10`.
- **Physical non-null = 9/10 = 90%** because only `r2` is SQL `NULL`. **Logical completeness = 3/10 = 30%** because only `r1`, `r9`, and `r10` are `PRESENT`. **Logical missingness rate = 7/10 = 70%**.
- `r9` has value `'0'` and counts as **having content**, yet fails `^C[0-9]{3}$`. Measuring validity across all 10 orders, only `r1` and `r10` pass (`2/10 = 20%`); separate missingness causes from pattern failures.
- Adding two `GUEST` orders with blank/NULL IDs keeps the **`REGISTERED` completeness denominator at 10**; the two guest orders return `NOT_APPLICABLE` for the required customer ID rule. The null rate over 12 raw rows answers a **different physical profiling question** and does not directly reflect rule compliance.
- If `POS` sends no batch, compare received record counts against the expected manifest/delivery schedule; raise **missing source/partition** and freshness breach rather than citing "0 row-level failures" as proof of passing.

## 12. Checklist for Deploying Completeness Rules in Pipelines

1. **Clear missingness definition:** separate SQL `NULL`, empty string, whitespace over a published Unicode set, and per-field/source sentinels.
2. **Define applicability:** which groups require the field, at what milestone, and under what business exceptions?
3. **Preserve source data:** raw payload, field presence/absence, parser config, and `ingest_row_id` for lineage.
4. **Separate dimensions:** completeness only measures presence of information; validity, accuracy, uniqueness, consistency, and timeliness need separate rules.
5. **Accurate denominators:** only rows genuinely required to hold the value; report `N/A` on 0 denominator and monitor empty batches/absent sources.
6. **Use explicit statuses:** `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED`; log reason codes and measure rule coverage.
7. **SQL/Java consistency:** test Unicode/whitespace/placeholders with rule versions and a shared golden test dataset.
8. **Operational readiness:** dashboard with counts/rates, owners, source-level alerts, quarantine, failed-record handling, and idempotent replay.

Distinguishing **null, empty strings, whitespace, and placeholders** lets data teams uncover failures masked by strings that "have characters" yet carry no useful information. Combining native classification, business-conditional requirements, properly denominated metrics, and SQL/Java pipeline controls makes completeness an explainable, traceable, and continuously improvable measurement.
