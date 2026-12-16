# Character Pattern Validation and the Limits of Regular Expressions

**Chapter:** Validity  
**Module:** `DATA_QUALITY`

Suppose a system receives the order reference `ORD-12345678`. A regular expression (**regex**) can verify that this code has the exact structure `ORD-` followed by eight digits. However, if `ORD-12345678` does not exist in the source system, the regex still returns **pattern match**. Similarly, the string `2026-02-31` has the shape `YYYY-MM-DD` yet is not a real calendar date.

That is a critical boundary when assessing **validity**: regex enforces part of a data contract regarding **allowed characters, structure, and length**; it **does not by itself prove** a value is business-accurate, exists at the source, is consistent with other records, or arrived on time. In the `DATA_QUALITY` module, regex is valuable for building rules and profiling metrics, but must be paired with domain rules, dedicated parsers, source reconciliation, and pipeline controls.

## Learning Objectives

After this lesson, learners can:

1. Read and design regexes for **allowed character sets, positions, character counts, and full-string structure**.
2. Distinguish **non-empty**, **pattern-match**, **value-domain**, **semantic**, and **authoritative-source** checks.
3. Apply regex conditionally while handling `MISSING`, `NOT_APPLICABLE`, and `UNKNOWN_CONTEXT` separately.
4. Write SQL (PostgreSQL) and Java to measure pattern pass rates with clear denominators and trace violations.
5. Identify risks from **input length, Unicode, regex engine differences, normalization, and catastrophic backtracking**.
6. Design boundary test cases and monitoring plans when deploying character-pattern rules in a pipeline.

## 1. Which Part of Validity Does Regex Solve?

**Validity** asks: *does the value conform to the representation and domain rules specified for its intended use?* In practice, validity rules span several categories:

| Rule Category | Example | How Suitable Is Regex? |
| --- | --- | --- |
| **Character set** | Code contains only ASCII uppercase letters and digits. | **Suitable:** expressible via character classes. |
| **Structure / Length** | Order code formatted as `ORD-` + exactly 8 digits. | **Suitable:** verifies prefix and character counts. |
| **Allowed list** | `currency` accepts only VND, USD per supported source. | Enumeration is possible, but a **catalog/lookup** is easier to govern and more accurate. |
| **Numeric range** | `amount > 0` or within approved limits. | **Do not use regex** on numeric strings; use numeric types and comparisons. |
| **Valid calendar date** | `2026-02-28` valid, `2026-02-31` invalid. | Regex can check **shape**; a date parser is needed for real calendar validation. |
| **Cross-field relation** | `end_at >= start_at`. | Use parsed temporal comparison, not regex. |
| **Existence / Source match** | Customer code exists and belongs to the right tenant. | Requires foreign/reference lookup and source reconciliation. |
| **Truth / Completeness / Timeliness** | Collected cash matches ledger; events arrived completely and on time. | Requires separate accuracy, completeness, timeliness, or consistency checks. |

A regex **match** does not mean a record `PASS`es all validity rules. If the contract only states "the code must have eight digits," regex verifies **structure**; proving the code is real or linked to the right order requires additional rules.

### Pattern Rules Must Come from the Contract, Not from a Few Sample Values

Before writing an expression, specify:

- **Which field?** E.g., `order_ref`, `customer_code`, `phone_e164`.
- **Who must have it?** All orders, only registered customers, or only SMS notifications?
- **Character set?** ASCII uppercase, Unicode letters, ASCII digits, ASCII hyphen, plus sign?
- **Structure?** Prefix, character groups, delimiters, min/max length.
- **Are whitespace or lowercase allowed?** Check raw data or after approved normalization?
- **Does the rule vary by source/version?** Legacy codes may differ from new formats.
- **Who approves?** Data/application owners must confirm constraints to avoid mislabeling valid data.

## 2. Core Regex Building Blocks

Consider the illustrative rule:

~~~regex
^ORD-[0-9]{8}$
~~~

This pattern describes a string that **starts with `ORD-`, is followed by exactly eight ASCII digits, and ends immediately after**.

| Token | Meaning in Example | Note |
| --- | --- | --- |
| `^` | Start of string in normal mode. | Understand each engine's multiline options; prefer full-match APIs when available. |
| `ORD-` | Literal letters and hyphen. | Case sensitivity depends on engine configuration. |
| `[0-9]` | One ASCII digit from 0 to 9. | Clearer than `\d` when the contract requires strictly ASCII. |
| `{8}` | Repeat exactly 8 times. | Use `{m,n}` for a range of m to n repetitions. |
| `$` | End of string as defined by the engine. | Some line-oriented modes differ; test inputs containing newlines. |
| `[A-Z]` | One ASCII uppercase letter A–Z. | Does not automatically include accented letters (e.g., Vietnamese diacritics). |
| `[A-Za-z0-9]` | ASCII Latin letter or ASCII digit. | Does not imply every identifier allows this full set. |
| `\+` | Literal plus sign `+`. | Unescaped `+` is a repetition quantifier. |
| `.` | Any character per engine/flags rules. | Usually too permissive for identifiers; avoid `.*`. |
| `(A\|B)` | Either branch A or B. | Group properly so anchors cover the entire expression. |
| `?`, `*`, `+` | Zero/one, zero/more, one/more repetitions. | `*` matches an empty string unless constrained otherwise. |

**Distinguishing `\d` from `[0-9]`:** How `\d` handles Unicode digits depends on engine and flags. If the contract permits **ASCII digits only**, write `[0-9]` explicitly. Similarly, `\w` may include underscores or Unicode word characters depending on mode and should not replace an explicitly defined business character set.

### 2.1. Why Full-String Matching Matters

Sample values:

| Value | Result with `^ORD-[0-9]{8}$` | Reason |
| --- | --- | --- |
| `ORD-12345678` | **Match** | Exact prefix and eight digits. |
| `ORD-1234567` | **No match** | Only seven digits. |
| `ORD-123456789` | **No match** | Nine digits. |
| `XORD-12345678` | **No match** | Extra leading character. |
| `ORD-12345678-X` | **No match** | Extra trailing characters. |
| `ord-12345678` | **No match** | Lowercase disallowed under current pattern. |
| ` ORD-12345678` | **No match** | Leading whitespace. |
| `ORD-１２３４５６７８` | **No match** | Full-width digits, not ASCII `0–9`. |

If you only search for a **substring match**, `XORD-12345678` can slip through when unanchored. Use **full-match** in Java or properly anchored regex in PostgreSQL and test boundary behavior.

## 3. Designing Patterns for Common Data Types

### 3.1. Order References and Customer Codes

Assume the source contract specifies:

- `order_ref`: prefix `ORD-` + **8 ASCII digits**, e.g., `ORD-12345678`.
- `customer_code`: **2 uppercase ASCII letters** + hyphen + **6 digits**, e.g., `AB-123456`.

~~~regex
^ORD-[0-9]{8}$
^[A-Z]{2}-[0-9]{6}$
~~~

These patterns **do not** verify that `ORD-12345678` is a real order, that `AB-123456` belongs to the right customer, that codes are unique, or that the customer is active. Those checks require source reconciliation, reference lookups, or uniqueness rules.

If legacy codes have another shape, avoid broadening unconditionally to `.*`. Instead, attach **contract versions by source/effective window**, allowing owner-approved patterns and reporting rates per version.

### 3.2. International Phone Numbers

A **preliminary shape check** with `+` and ASCII digits:

~~~regex
^\+[1-9][0-9]{1,14}$
~~~

This accepts `+`, a first digit from 1–9, and 1–14 more digits, i.e., **2–15 digits** after `+`. It is an **illustrative format screen**, not verification that a phone number is dialable or carrier-assigned. In practice, E.164 rules and regional numbering-plan metadata require an up-to-date specialized library.

Values like `+84901234567` match the shape yet do not prove the number is active, belongs to the customer, or can receive SMS. Some country codes/lengths require specific checks. Never use this simple regex to claim phone-number **accuracy**.

### 3.3. Dates and Emails: Do Not Solve Everything with One Regex

A syntactic date pattern:

~~~regex
^[0-9]{4}-[0-9]{2}-[0-9]{2}$
~~~

This allows `2026-02-31` and `2026-13-45` because it checks only digit positions and counts. **Valid dates** must be parsed using a date type and calendar validator, such as `LocalDate.parse` in Java; only then should business conditions like "not in the future" or "after start date" be checked.

Similarly, email syntax and internationalized addresses are complex. A simple regex like `^.+@.+\..+$` can **hint that input looks like an email**, but does not validate full syntax, mail-receiving domains, address existence, or mailbox ownership. Use a parser matching system contracts, international email policies, and verification workflows where needed.

### 3.4. Accented Letters and Unicode

`^[A-Z]+$` rejects Vietnamese names like `Đặng`, while `[A-Za-z ]+` also excludes accented letters. For **person names**, ASCII-only regex is unsuitable unless the contract truly restricts input to ASCII.

Java supports Unicode character classes such as `\p{L}` (letters) and `\p{M}` (combining marks), though not every engine supports identical syntax or semantics. In Java, `[\p{L}\p{M} ]+` permits Unicode letters, combining marks, and spaces, yet **does not validate that a string is a valid person name**. Punctuation, hyphens, Unicode canonical composition, and display-name policies must be defined separately.

Before normalizing Unicode, distinguish **normalization for display/search** from **altering identifier keys**. Changing Unicode normalization forms, case-folding, or converting full-width digits to ASCII can cause previously distinct values to collide; preserve raw values and finalize policies with owners.

## 4. When Regex Should Not Be the Primary Tool

Regex is well-suited to checking whether **a string belongs to a well-defined character language**. However, many data quality rules require knowledge regex lacks:

| Question | Why Regex Is Insufficient | Complementary Check |
| --- | --- | --- |
| Does `ORD-12345678` exist? | Valid syntax does not prove entity existence. | Query `orders`/authoritative source by key and tenant. |
| Is `2026-02-31` a real date? | Year-month-day shape does not ensure calendar validity. | Parse as `DATE`/`LocalDate` with strict checks. |
| Is `000100` 100 or 1.00? | Requires unit contract and numeric type; shape is ambiguous. | Parse number, currency, scale/unit, and reconcile. |
| Is `VND` currently allowed by source? | Three uppercase letters match unsupported codes too. | Currency catalog by source, version, and effective date. |
| Is email/phone verified as customer's? | Pattern does not prove ownership. | Verified contact records and confirmation workflows. |
| Was the order sent twice? | Each ID can match the pattern even when duplicated. | Uniqueness/idempotency check on business key. |
| Did records arrive completely and on time? | Cannot see **missing** records or SLA compliance. | Manifest/sequence, timestamps, and availability checks. |
| Are two fields consistent? | Per-field regex does not check cross-field relationships. | Cross-field rules, joins, and lifecycle validation. |

A string `ORD-12345678` can **match regex** and be **non-NULL**, yet still fail accuracy, consistency, or uniqueness. In reports, name the metric accurately as **reference-code pattern match rate**, rather than folding it into "order accuracy."

## 5. Applicability Conditions and Outcome Classification

Illustrative scenario: an e-commerce system ingests order events. The contract specifies:

- `order_ref` is **required for all in-scope events** and must match `^ORD-[0-9]{8}$`.
- `customer_code` is **required only for `REGISTERED` customers**, matching `^[A-Z]{2}-[0-9]{6}$`.
- For `customer_type = GUEST`, `customer_code` is **not required**, so this rule evaluates to `NOT_APPLICABLE`.
- If `customer_type` is missing or out of domain, applicability cannot be determined: `UNKNOWN_CONTEXT`.
- `phone_e164` is required if `notification_channel = SMS`. For `NONE`, the SMS phone check is **not applicable**; if channel is unknown, `UNKNOWN_CONTEXT`.

### Why Outcomes Need More Than PASS/FAIL

| Rule Outcome | Meaning | Counted as PASS? |
| --- | --- | --- |
| `PASS` | Record is in check scope and matches full pattern. | **Yes**, for this rule only. |
| `MISSING` | Required field is NULL, empty, or whitespace-only per contract. | No; usually a **completeness** violation. |
| `FAIL_PATTERN` | Field has a value that fails structural matching. | No; violates this **validity** rule. |
| `NOT_APPLICABLE` | Rule is not required in this valid context. | **No**; track separately. |
| `UNKNOWN_CONTEXT` | Insufficient context to select check branch. | **No**; requires context inspection. |
| `CHECK_ERROR` | Validator failed to execute or pattern contract failed to load. | **No**; keep unverified and handle execution error. |

Never filter `WHERE order_ref IS NOT NULL` and measure only the remainder to report "100% valid codes"; missing rows were excluded before measurement. Also never write `NULL ~ pattern` in SQL assuming it returns `FALSE`: in SQL, matching against `NULL` yields **UNKNOWN/NULL**, so classify `MISSING` in an explicit `CASE` branch.

### When to Normalize Before Pattern Matching

Normalize only if **permitted by contract and fully traceable**:

- **Trimming whitespace:** If a source commits never to send trailing/leading spaces, `" ORD-12345678"` must be `FAIL_PATTERN` to expose the source bug; do not silently `TRIM` and mark PASS.
- **Case folding:** If a source accepts case-insensitive codes, canonicalize before matching, while keeping the raw value and tracking normalization rate.
- **Unicode normalization:** Apply a consistent form for relevant text fields; avoid altering identifier keys without evaluating collision risk.
- **Lookalike characters:** ASCII hyphen `-` differs from Unicode dashes; ASCII digits differ from full-width digits. ASCII regex may intentionally reject lookalikes to preserve interoperability.

In this lesson, **raw values are preserved** and **not trimmed before matching**. `BTRIM` is used solely to detect empty/whitespace-only fields. Any non-empty value with surrounding spaces yields `FAIL_PATTERN`.

## 6. SQL Practice with PostgreSQL

Assume `raw_order_events` holds **one row per physical intake** (a logical event may be re-sent on retry):

~~~text
ingest_id             BIGINT        -- technical intake key, not NULL
tenant_id             TEXT
source_system         TEXT
event_id              TEXT
order_ref             TEXT
customer_type         TEXT
customer_code         TEXT
notification_channel  TEXT
phone_e164            TEXT
ingested_at           TIMESTAMPTZ   -- stamped by ingestion layer, not NULL
~~~

**Scope assumption:** Intakes with `ingested_at` from `2026-11-01 00:00:00+07` to **before** `2026-11-02 00:00:00+07`. The table includes retries; metrics below have **physical intakes** as denominator, not logical events or distinct orders. To measure quality per logical event, first confirm the key `(tenant_id, source_system, event_id)` and resolve replays/conflicts per contract.

### 6.1. Classifying Three Independent Rules

~~~sql
WITH scoped AS (
    SELECT
        ingest_id,
        COALESCE(NULLIF(BTRIM(source_system), ''),
                 '__MISSING_SOURCE__') AS source_group,
        order_ref,
        customer_type,
        customer_code,
        notification_channel,
        phone_e164
    FROM raw_order_events
    WHERE ingested_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ingested_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
),
checked AS (
    SELECT
        ingest_id,
        source_group,
        CASE
            WHEN order_ref IS NULL OR BTRIM(order_ref) = ''
                THEN 'MISSING'
            WHEN order_ref ~ '^ORD-[0-9]{8}$'
                THEN 'PASS'
            ELSE 'FAIL_PATTERN'
        END AS order_ref_result,
        CASE
            WHEN customer_type IS NULL
              OR customer_type NOT IN ('REGISTERED', 'GUEST')
                THEN 'UNKNOWN_CONTEXT'
            WHEN customer_type = 'GUEST'
                THEN 'NOT_APPLICABLE'
            WHEN customer_code IS NULL OR BTRIM(customer_code) = ''
                THEN 'MISSING'
            WHEN customer_code ~ '^[A-Z]{2}-[0-9]{6}$'
                THEN 'PASS'
            ELSE 'FAIL_PATTERN'
        END AS customer_code_result,
        CASE
            WHEN notification_channel IS NULL
              OR notification_channel NOT IN ('SMS', 'NONE')
                THEN 'UNKNOWN_CONTEXT'
            WHEN notification_channel = 'NONE'
                THEN 'NOT_APPLICABLE'
            WHEN phone_e164 IS NULL OR BTRIM(phone_e164) = ''
                THEN 'MISSING'
            WHEN phone_e164 ~ '^\+[1-9][0-9]{1,14}$'
                THEN 'PASS'
            ELSE 'FAIL_PATTERN'
        END AS phone_result
    FROM scoped
)
SELECT
    source_group,
    rule_name,
    result,
    COUNT(*) AS received_rows
FROM checked
CROSS JOIN LATERAL (
    VALUES
        ('VAL-ORDER-REF-01', order_ref_result),
        ('VAL-CUSTOMER-CODE-01', customer_code_result),
        ('VAL-PHONE-FORMAT-01', phone_result)
) AS per_rule(rule_name, result)
GROUP BY source_group, rule_name, result
ORDER BY source_group, rule_name, result;
~~~

The query evaluates three rules by their **own applicability conditions** and groups by `source_group`. Each intake emits three outcomes (one per rule); never sum `received_rows` across rules and call that "distinct failing records."

**Reading results correctly:**

- `order_ref_result = MISSING` reflects a missing required field, not a malformed value.
- `customer_code_result = NOT_APPLICABLE` represents GUEST customers, not PASS; `UNKNOWN_CONTEXT` occurs when customer type cannot be determined.
- `phone_result = FAIL_PATTERN` only means the phone field **violates the illustrative format**, not whether the number is real or SMS-capable.
- If `source_system` is missing, rows fall into `__MISSING_SOURCE__` rather than disappearing. Add a dedicated rule for missing source keys.
- The table contains only arrived intakes; the query cannot see events that **never arrived**, nor measure errors if ingest timestamps fall outside input assumptions.

### 6.2. Computing Metrics with Exact Denominators

Reuse the exact two CTEs `scoped` and `checked` above, replacing the final `SELECT` with:

~~~sql
SELECT
    source_group,
    COUNT(*) AS observed_receipts,
    COUNT(*) FILTER (
        WHERE order_ref_result = 'PASS'
    ) AS order_ref_pass,
    COUNT(*) FILTER (
        WHERE order_ref_result = 'MISSING'
    ) AS order_ref_missing,
    COUNT(*) FILTER (
        WHERE order_ref_result = 'FAIL_PATTERN'
    ) AS order_ref_bad_pattern,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE order_ref_result = 'PASS'
        ) / NULLIF(COUNT(*), 0), 2
    ) AS strict_order_ref_pass_pct,
    COUNT(*) FILTER (
        WHERE customer_code_result IN
              ('PASS', 'MISSING', 'FAIL_PATTERN')
    ) AS customer_code_applicable,
    COUNT(*) FILTER (
        WHERE customer_code_result = 'PASS'
    ) AS customer_code_pass,
    COUNT(*) FILTER (
        WHERE customer_code_result = 'NOT_APPLICABLE'
    ) AS customer_code_not_applicable,
    COUNT(*) FILTER (
        WHERE customer_code_result = 'UNKNOWN_CONTEXT'
    ) AS customer_code_unknown_context,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE customer_code_result = 'PASS'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE customer_code_result IN
                      ('PASS', 'MISSING', 'FAIL_PATTERN')
            ), 0
        ), 2
    ) AS customer_code_pass_pct_on_applicable
FROM checked
GROUP BY source_group
ORDER BY observed_receipts DESC;
~~~

Here:

- `strict_order_ref_pass_pct` uses **all in-scope intakes** as denominator because `order_ref` is mandatory for all.
- `customer_code_pass_pct_on_applicable` uses only the `REGISTERED` cohort with resolved context; `GUEST` rows are excluded from the denominator and reported separately.
- If `customer_code_applicable = 0`, the percentage returns `NULL`, meaning **insufficient applicable items to compute**, not 100%.
- `MISSING` and `FAIL_PATTERN` can be combined into a **mandatory format/code failure rate**, but keep both counts separate to know whether to fix **missing data** or **malformed structure**.
- Acceptance thresholds (e.g., 99.5%) must be **approved by business owners** per intended use. A high global rate can mask a severely failing small source, so break down by source/tenant/version.

### 6.3. Testing Regex Boundaries Directly in SQL

Test patterns on small inputs **before scanning millions of rows**:

~~~sql
WITH cases(value, expected_match) AS (
    VALUES
        ('ORD-12345678'::text, TRUE),
        ('ORD-00000000'::text, TRUE),
        ('ORD-1234567'::text, FALSE),
        ('ORD-123456789'::text, FALSE),
        ('XORD-12345678'::text, FALSE),
        ('ORD-12345678X'::text, FALSE),
        ('ord-12345678'::text, FALSE),
        (' ORD-12345678'::text, FALSE),
        (NULL::text, FALSE)
)
SELECT
    value,
    expected_match,
    COALESCE(value ~ '^ORD-[0-9]{8}$', FALSE) AS actual_match,
    expected_match = COALESCE(
        value ~ '^ORD-[0-9]{8}$', FALSE
    ) AS test_passed
FROM cases;
~~~

**Treating `NULL` here** is a *Boolean pattern-match test* specific to the test harness, not a data evaluation policy. In production rules, `NULL` must yield `MISSING` rather than being folded into `FAIL_PATTERN`.

PostgreSQL uses `~` for **case-sensitive** regex matching and `~*` for case-insensitive matching. These operators follow PostgreSQL's regex semantics. **Do not copy Java patterns verbatim** with Java-specific syntax into SQL without testing. Nor should you replace `~` with `LIKE` assuming equivalent semantics.

## 7. Java: Compile Patterns Once and Use Full-Match

In Java 17+, use `java.util.regex.Pattern` and `Matcher.matches()` to validate the **entire string**. Compile each `Pattern` once rather than recompiling per record, especially in high-volume streams.

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.regex.Pattern;

enum RuleState {
    PASS, MISSING, FAIL_PATTERN, NOT_APPLICABLE, UNKNOWN_CONTEXT
}

record OrderInput(
        String orderRef,
        String customerType,
        String customerCode,
        String notificationChannel,
        String phoneE164) {}

record RuleFinding(String ruleId, RuleState state, String reasonCode) {}

final class FormatChecks {
    // .matches() implicitly requires the entire input to match the pattern.
    private static final Pattern ORDER_REF =
            Pattern.compile("ORD-[0-9]{8}");
    private static final Pattern CUSTOMER_CODE =
            Pattern.compile("[A-Z]{2}-[0-9]{6}");
    private static final Pattern PHONE_E164_SHAPE =
            Pattern.compile("\\+[1-9][0-9]{1,14}");

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    private static RuleFinding requiredShape(
            String ruleId, String value, Pattern pattern) {
        if (blank(value)) {
            return new RuleFinding(ruleId, RuleState.MISSING, "EMPTY_VALUE");
        }
        if (!pattern.matcher(value).matches()) {
            return new RuleFinding(
                    ruleId, RuleState.FAIL_PATTERN, "WRONG_SHAPE");
        }
        return new RuleFinding(ruleId, RuleState.PASS, "MATCHED");
    }

    static List<RuleFinding> check(OrderInput row) {
        List<RuleFinding> out = new ArrayList<>();
        if (row == null) {
            out.add(new RuleFinding(
                    "INPUT-CONTEXT-01", RuleState.UNKNOWN_CONTEXT,
                    "MISSING_RECORD"));
            return List.copyOf(out);
        }

        out.add(requiredShape(
                "VAL-ORDER-REF-01", row.orderRef(), ORDER_REF));

        if ("GUEST".equals(row.customerType())) {
            out.add(new RuleFinding(
                    "VAL-CUSTOMER-CODE-01", RuleState.NOT_APPLICABLE,
                    "GUEST_HAS_NO_REQUIRED_CUSTOMER_CODE"));
        } else if ("REGISTERED".equals(row.customerType())) {
            out.add(requiredShape(
                    "VAL-CUSTOMER-CODE-01",
                    row.customerCode(), CUSTOMER_CODE));
        } else {
            out.add(new RuleFinding(
                    "VAL-CUSTOMER-CODE-01", RuleState.UNKNOWN_CONTEXT,
                    "UNKNOWN_CUSTOMER_TYPE"));
        }

        if ("NONE".equals(row.notificationChannel())) {
            out.add(new RuleFinding(
                    "VAL-PHONE-FORMAT-01", RuleState.NOT_APPLICABLE,
                    "SMS_NOT_REQUESTED"));
        } else if ("SMS".equals(row.notificationChannel())) {
            out.add(requiredShape(
                    "VAL-PHONE-FORMAT-01",
                    row.phoneE164(), PHONE_E164_SHAPE));
        } else {
            out.add(new RuleFinding(
                    "VAL-PHONE-FORMAT-01", RuleState.UNKNOWN_CONTEXT,
                    "UNKNOWN_NOTIFICATION_CHANNEL"));
        }
        return List.copyOf(out);
    }
}
~~~

**Key points to remember:**

- `Matcher.matches()` validates the **entire** string; `Matcher.find()` matches a substring and can let codes with extra characters pass if misused.
- Java requires escaping `\` inside **Java string literals**: `Pattern.compile("\\+[1-9][0-9]{1,14}")` builds a regex starting with a literal plus sign. PostgreSQL and Java string literal rules differ.
- `String.isBlank()` detects empty or whitespace-only strings. Non-empty strings are checked **as-is** by `Pattern`, not trimmed to PASS.
- Output codes assess only **the shape of three illustrative fields** and applicability status; they do not verify whether codes exist, phone numbers are provisioned, or IDs are duplicated across records.
- When `SMS` requires a phone number, `MISSING` may lead to quarantine/not sending SMS; `FAIL_PATTERN` requires distinct handling per policy. Never allow `UNKNOWN_CONTEXT` records to flow forward as PASS.

### 7.1. Validating Dates with a Parser, Not Regex Alone

Even after a date string matches `^[0-9]{4}-[0-9]{2}-[0-9]{2}$`, parse it to verify calendar validity:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.regex.Pattern;

final class DateTextRule {
    private static final Pattern SHAPE =
            Pattern.compile("[0-9]{4}-[0-9]{2}-[0-9]{2}");
    private static final DateTimeFormatter STRICT_ISO_DATE =
            DateTimeFormatter.ISO_LOCAL_DATE
                    .withResolverStyle(ResolverStyle.STRICT);

    static boolean isRealIsoDate(String raw) {
        if (raw == null || !SHAPE.matcher(raw).matches()) return false;
        try {
            LocalDate.parse(raw, STRICT_ISO_DATE);
            return true;
        } catch (DateTimeParseException ex) {
            return false;
        }
    }
}
~~~

For example, `2026-02-28` returns **true**, while `2026-02-31` returns **false**. `2024-02-29` is a valid leap day; `2025-02-29` is invalid. If an application needs to verify that a date is not in the future, add a dedicated **business rule** specifying time zone and cutoff; the parser alone does not know that requirement.

## 8. Technical Limits and Risks of Regex

### 8.1. Regex Engines Are Not Identical Across Platforms

Never assume a pattern written for Java behaves identically in PostgreSQL, Python, JavaScript, or an ETL tool. Differences to verify include:

- **Unicode character class syntax**, POSIX classes, and shorthands like `\d`, `\w`.
- **Anchors** and the effect of multiline / newline modes.
- **Look-ahead, look-behind, backreferences**, and supported engine features.
- **Escaping** inside regex syntax, programming language strings, and SQL literals.
- **Case-insensitive matching**, Unicode case folding, and locale rules.
- **Whether the API performs full-string match or substring search**.

For example, `ORDER_REF.matcher(value).matches()` in Java is already full-match, whereas PostgreSQL `value ~ 'ORD-[0-9]{8}'` matches **a substring** inside a longer string; use `^...$` with `~` and test boundaries. Maintain a **shared test suite** across both engines rather than comparing patterns visually.

### 8.2. Performance and Expensive Backtracking Expressions

Regex execution is not always linear in input length. Patterns with multiple branches and nested quantifiers can trigger **CPU-heavy backtracking** on long near-matching inputs, such as `(a+)+$` tested against many `a`s ending with a mismatching character.

Practical safeguards:

1. **Enforce input length limits before running regex** per contract: if an order reference has an expected length of 12 characters, never run regex over megabyte-long strings.
2. **Prefer simple, tightly bounded patterns**: `ORD-[0-9]{8}` is easier to evaluate than patterns packed with `.*` groups.
3. **Never concatenate untrusted input directly into a regex**. If users enter search text, distinguish **literal text** from a **governed regex**; Java offers `Pattern.quote(...)` for literals.
4. **Compile/configure patterns once**, version them, and test against very short, very long, and end-mismatching inputs.
5. **Configure execution timeouts and resource limits** if supported by the platform so a single complex regex cannot stall the pipeline.
6. **Monitor CPU, evaluation latency, timeout rate, and `CHECK_ERROR`** alongside `FAIL_PATTERN` rate.

For parsing dates, JSON, addresses, or context-dependent syntax, prefer **dedicated parsers/libraries** over giant unmaintainable regexes.

### 8.3. Normalization Can Mask Source Defects

The string `"ord-12345678"` can be converted to `"ORD-12345678"` to pass regex, but only if the contract **permits case-insensitive codes**. If the source is required to send uppercase, silent conversion hides defects. Best practice stores:

| Recorded Field | Example | Meaning |
| --- | --- | --- |
| `raw_value` | `ord-12345678` | Evidence of what the source actually sent. |
| `normalized_value` | `ORD-12345678` | Produced only by an approved normalization rule. |
| `normalization_rule_version` | `NORM-ORDER-REF-v2` | Tracks transformation changes. |
| `raw_shape_result` | `FAIL_PATTERN` | Distinguishes source defects from cleaned data. |
| `canonical_shape_result` | `PASS` | Shows the post-normalization value is usable per contract. |

Avoid writing personal data into broad logs; error codes, source, safe references, outcomes, and rule versions usually suffice for investigation. Handle phone numbers and emails under data-protection policies.

## 9. Measuring Quality and Operationalizing Rules in Pipelines

### 9.1. Name Metrics Precisely

Suppose **10,000 intakes** were received and evaluated with these illustrative rules:

| Rule | PASS | MISSING | FAIL_PATTERN | NOT_APPLICABLE | UNKNOWN_CONTEXT |
| --- | ---: | ---: | ---: | ---: | ---: |
| `VAL-ORDER-REF-01` | 9,650 | 220 | 130 | 0 | 0 |
| `VAL-CUSTOMER-CODE-01` | 7,700 | 180 | 120 | 1,900 | 100 |

For `order_ref` required on all records:

\[
\text{Overall PASS Rate}
=\frac{9\,650}{10\,000}\times100\%=96{.}50\%.
\]

Among **non-empty** values of this field:

\[
\text{Pattern Match Rate Among Present}
=\frac{9\,650}{9\,650+130}\times100\%
\approx98{.}67\%.
\]

These two metrics do not contradict: one measures **completeness + structure**, while the other measures **structure among present values**. Keep names and denominators explicit.

For `customer_code`, only **7,700 + 180 + 120 = 8,000** intakes belong to `REGISTERED` with resolved context where the code is mandatory:

\[
\text{PASS Rate on Applicable Cohort}
=\frac{7\,700}{8\,000}\times100\%
=96{.}25\%.
\]

The **1,900** `GUEST` records are `NOT_APPLICABLE`, and **100** records with missing/invalid customer type are `UNKNOWN_CONTEXT`. Never fold these two groups into PASS or hide them when reporting the full dataset.

**Important:** Figures reflect **checked intakes**, not unique logical events, completeness of unarrived events, or semantic accuracy of codes. Retries can multiply intakes and skew metrics if the real target is **logical event** quality.

### 9.2. Sample Rule Registry Entry and Action

| Attribute | Example `VAL-ORDER-REF-01` |
| --- | --- |
| `rule_id / version` | `VAL-ORDER-REF-01 / v1.0` |
| `scope / grain` | All order intakes in the window; deduplicate separately when reporting per logical event. |
| `applicability` | All events obligated to carry `order_ref`. |
| `missing condition` | `NULL`, empty string, whitespace-only. |
| `pattern / engine` | PostgreSQL `^ORD-[0-9]{8}$`; Java `ORD-[0-9]{8}` + `matches()`. |
| `normalization` | Do not modify raw input before checking; report separately if approved canonicalization applies. |
| `success condition` | Value present and matches full pattern. |
| `severity` | Based on downstream impact at point of use; e.g., `HIGH` if used as a reconciliation key. |
| `on failure` | Tag violation code, quarantine or alert as appropriate; never delete automatically. |
| `owner / review` | Data Owner approves rule; Data Engineering implements and monitors. |
| `evidence` | `run_id`, rule version, source, ingest ID, timestamp, status code. |

Do not set severity based solely on "regex mismatch." A malformed secondary description field may be low impact, whereas a malformed payment identifier can be critical. Assess severity by **potential impact on decisions or transactions**.

### 9.3. Recommended Evaluation Flow

~~~mermaid
flowchart TD
    A[Ingest data, preserve raw value] --> B[Inspect context and applicability]
    B --> C{Context known?}
    C -->|No| D[UNKNOWN_CONTEXT: verify/quarantine]
    C -->|Yes| E{Rule applies?}
    E -->|No| F[NOT_APPLICABLE: track count]
    E -->|Yes| G{Required field present?}
    G -->|No| H[MISSING: handle completeness]
    G -->|Yes| I[Run full-match regex check]
    I -->|Mismatch| J[FAIL_PATTERN: record evidence]
    I -->|Match| K[Structurally PASS]
    K --> L[Check domain/parser/reference as needed]
    L --> M[Publish data per quality policy]
    D --> N[Manage defects and monitor pipeline]
    H --> N
    J --> N
    F --> N
    M --> N
~~~

When a record receives `FAIL_PATTERN`, the system can **quarantine, alert, fix at the source, or replay** after remediation. When a regex times out or the rule registry is unavailable, emit `CHECK_ERROR`—**never simulate PASS**. When a source introduces a new schema/version, update approved rules and regression-test historical data rather than loosening to `.*`.

Monitor outcomes by **source, tenant, schema version, transaction type, and time window**. A source with a 30% invalid-code rate can be masked by a 99% system-wide average. Always display **counts alongside rates**, plus counts of records lacking context.

## 10. Boundary Test Suite and Common Mistakes

### 10.1. Recommended Test Case Matrix

| Test Category | Sample Input | Expected |
| --- | --- | --- |
| Valid baseline | `ORD-12345678` | PASS `VAL-ORDER-REF-01`. |
| Below length limit | `ORD-1234567` | FAIL_PATTERN. |
| Above length limit | `ORD-123456789` | FAIL_PATTERN. |
| Letter instead of digit | `ORD-1234A678` | FAIL_PATTERN. |
| Extra leading/trailing chars | `XORD-12345678`, `ORD-12345678-X` | FAIL_PATTERN. |
| Whitespace | ` ORD-12345678`, `ORD-12345678 ` | FAIL_PATTERN under no-trim contract. |
| Case sensitivity | `ord-12345678` | FAIL_PATTERN if uppercase-only. |
| Unicode hyphen | `ORD‐12345678` with non-ASCII Unicode hyphen | FAIL_PATTERN. |
| Non-ASCII digits | `ORD-１２３４５６７８` | FAIL_PATTERN. |
| NULL/empty/spaces | `NULL`, `''`, `'   '` | MISSING, not FAIL_PATTERN. |
| Newline, control chars | `ORD-12345678\n` with newline input | Must be rejected if contract forbids trailing chars; test engine/flags. |
| Non-applicable field | GUEST missing customer_code | NOT_APPLICABLE. |
| Missing context | Unknown customer_type | UNKNOWN_CONTEXT. |
| Extremely long input | 1 million unexpected chars | Reject via input length limit; do not run costly regex. |
| Shape-valid impossible date | `2026-02-31` | Shape regex matches; date parser returns FAIL. |
| Shape-valid unverified phone | `+84901234567` | Only preliminary shape PASS; number existence unconfirmed. |

### 10.2. Common Design Pitfalls

| Mistake | Why It Is Wrong | Fix |
| --- | --- | --- |
| Using unanchored regex or `find()` to validate codes. | Accepts strings containing extra characters. | Use `matches()` or full-string anchored regex; test boundaries. |
| Writing `.*` where format is unclear. | Matches nearly everything, neutralizing the rule. | Lock down contract; if unknown, set rule status `PENDING_APPROVAL`. |
| Using `\d` assuming ASCII-only. | Behavior can vary by engine/flags. | Write `[0-9]` when contract specifies ASCII. |
| Using `[A-Z]` for Vietnamese names. | Wrongly rejects valid accented letters. | Choose Unicode handling per purpose and test with real data. |
| Treating date regex as a calendar parser. | Lets `2026-02-31` pass shape checks. | Use a strict date parser. |
| Assuming any three uppercase letters are a valid currency. | Arbitrary strings like `XYZ` also have three uppercase letters. | Lookup supported catalog and time-effective rules. |
| Concluding pattern-valid means business-valid. | Does not verify existence, ownership, or consistency. | Reconcile against authoritative source/relations. |
| Filtering `NULL` out before computing rates. | Shrinks denominator, inflating quality artificially. | Report MISSING, FAIL_PATTERN, and PASS separately. |
| Auto-trimming/uppercasing all inputs before measurement. | Hides source defects and mutates identifiers. | Normalize only per contract; retain raw and logic version. |
| Copying Java regex verbatim to PostgreSQL. | Escaping, syntax, anchors, and Unicode differ. | Use shared test cases and test in the target engine. |
| Nested repetition branches on unbounded input. | Risks CPU exhaustion and pipeline stalls. | Keep patterns simple, cap input length, monitor runtime. |
| Counting `CHECK_ERROR` as `PASS` on timeout. | Unverified data becomes "valid." | Record check execution errors separately; retry/quarantine by risk. |

## 11. Hands-on Exercise

Sources `WEB` and `POS` emit order intakes. During a period, **5,000 intakes** are in scope (assuming source completeness is measured separately):

- `order_ref`: **4,750** intakes match `^ORD-[0-9]{8}$`, **100** are missing the code, and **150** have a value that fails the pattern.
- `customer_type`: **3,800** intakes are `REGISTERED`, **1,100** are `GUEST`, and **100** are missing or invalid.
- Among the **3,800** `REGISTERED` intakes: **3,600** `customer_code` values match `^[A-Z]{2}-[0-9]{6}$`, **120** are missing, and **80** fail the pattern.
- Among the **150** pattern-failing `order_ref` values, **40** are `ord-12345678` proposed to be uppercased; normalization has not yet been approved.
- A date field arrives as `2026-02-31`, matching `^[0-9]{4}-[0-9]{2}-[0-9]{2}$`.

**Questions:**

1. Compute the **overall `order_ref` PASS rate** across all 5,000 intakes and the **pattern match rate among present `order_ref` values only**.
2. Compute the `customer_code` PASS rate on the **cohort required to have a code**; explain why the 1,100 `GUEST` rows are excluded from that denominator.
3. Contrast conclusions for the **40 lowercase codes** before and after an approved normalization policy. Without approval, should they count as PASS?
4. Is `2026-02-31` valid? Identify the two required validation layers.
5. `+84901234567` matches the preliminary regex; can you conclude it is the phone number registered to the customer?
6. Propose a **shared regex test suite** across SQL and Java and a monitoring approach preventing small sources from being hidden by system-wide averages.
7. In the pipeline, if overload causes regex timeouts on extremely long inputs, what should the evaluation status and safe action be?

### Suggested Answers

1. Overall PASS rate: \(4,750/5,000=\mathbf{95\%}\). Match rate among present: \(4,750/(4,750+150)\approx\mathbf{96.94\%}\). The two metrics have different denominators; the 100 missing values must not be silently dropped from the overall PASS rate.
2. Applicable cohort PASS rate: \(3,600/3,800\approx\mathbf{94.74\%}\). The **1,100 GUEST** records are NOT_APPLICABLE, and **100** records with unknown customer type are UNKNOWN_CONTEXT. Never count those cohorts as PASS or place them in `customer_code`'s applicable denominator.
3. Under the current uppercase contract, **those 40 codes are FAIL_PATTERN**. Only after a case-normalization policy is approved can canonical values be produced while **preserving raw values** and reporting normalization rate separately. Do not silently fix them to boost PASS.
4. Regex verifies only **shape**, whereas a calendar parser must reject `2026-02-31`. Afterward, if required, validate business date bounds such as not being in the future relative to the cutoff.
5. **No.** A shape regex does not verify carrier assignment, reachability, or ownership. Appropriate verification tools/sources are required.
6. The test suite should cover valid strings, too short/long, leading/trailing characters, lowercase, Unicode, whitespace, `NULL`, newlines, and oversized inputs. Run identical expected outcomes on SQL and Java; break dashboards down by source with explicit numerators/denominators and separate MISSING/FAIL_PATTERN counts.
7. Emit **CHECK_ERROR**, not PASS. Enforce input length limits, log errors/metrics, and perform bounded retries or quarantine per point-of-use severity; fix the pattern or config before unblocking unverified data.

## Key Takeaways

- Regex is effective for checking **character sets, lengths, and structure**, yet covers only **part** of validity.
- Always check **the entire string** and separate `MISSING`, `FAIL_PATTERN`, `NOT_APPLICABLE`, `UNKNOWN_CONTEXT`, and `CHECK_ERROR`; never push missing data into valid counts.
- Matching a pattern does not prove **real calendar dates, existing IDs, owned phone numbers/emails, accurate amounts**, or complete/timely data.
- Java and PostgreSQL regexes differ in **engine, escaping, Unicode, flags, and matching behavior**; use a shared test suite and rule versions.
- Limit input length, avoid backtracking-prone patterns, never build regex directly from untrusted input, and preserve raw values during normalization.
- In `DATA_QUALITY`, tie regex to **source contracts, applicability conditions, SQL/Java metrics, alerts, defect handling, and pipeline monitoring** for evidence-based quality conclusions.
