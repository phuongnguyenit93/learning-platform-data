# Verifying Idempotency, Information Loss, and Introduced Defects

## Learning Objectives

In the **Data Standardization** chapter of the **DATA_QUALITY** module, a pipeline can run cleanly and produce more "uniform" values while still corrupting information: stripping leading zeros from identifiers, dropping Vietnamese diacritics, truncating codes, turning NULL into 0, or merging two distinct customers. Conversely, a seemingly harmless rule like removing a leading space can **keep changing outputs on every re-run**, causing replays and backfills to differ from the initial run.

Therefore, after designing a standardization transformation, answer three separate questions:

1. **Idempotency:** does applying the rule a second time leave the output unchanged?
2. **Information loss:** does the rule erase business-meaningful distinctions, cause key collisions, or prevent tracing back to the source?
3. **Introduced defects:** does the rule create wrong values, duplicate rows, dropped records, wrong data types, or contradictions with authoritative sources?

This is a self-contained lesson within **DATA_QUALITY**: evaluating data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, practicing data profiling, rule/metric design, anomaly detection, error handling, and pipeline monitoring with **PostgreSQL and Java 17**.

After this lesson, learners can:

- Precisely state and test **`f(f(x)) = f(x)`**, distinguishing it from determinism and side-effect-free replay safety.
- Distinguish **loss of raw representation** from **loss of business-meaningful distinctions**, understanding when many-to-one normalization is allowed.
- Build checks for **idempotency, collisions, row/key conservation, domains, NULLs, and authoritative reconciliation**.
- Write SQL and Java tests covering both **safe rules** and **intentionally flawed rules** on the same dataset.
- Persist raw values, rule versions, before/after traces, PASS/FAIL/UNKNOWN outcomes, and batch results for auditability.
- Propose quarantine, rollback, replay, and alerting when standardization alters data quality.

> **Principle:** **Idempotent does not mean accurate, lossless, or safe.** A function that always returns the empty string is idempotent yet destroys nearly all content.

## 1. Placing Standardization in the Right Business Context

Data standardization transforms an input representation into a unified form per a **data contract**. Examples:

| Field | Source Data | Suitable Standardization | Condition |
|---|---|---|---|
| Case-insensitive ASCII customer code | `" ab-001 "` | `"AB-001"` | Contract permits outer space trimming and uppercasing |
| Display name | `"NGUYỄN THỊ LAN"` | Keep raw/display; build separate matching key | Never strip accents or verified styling |
| String date | `"03/04/2026"` | ISO date parsed under confirmed locale | Confirm whether string is `dd/MM` or `MM/dd` |
| Price | `"1.250,50"` | DECIMAL `1250.50` if locale specifies | Never use float for money |
| Weight | `1.2 kg` | `1200 g` | Trusted source unit, explicit rounding rule |
| Identifier with leading zeros | `"AC-001"` | Keep `"AC-001"` | Leading zeros are part of the identifier |
| Security token | `"AbC123"` | Usually preserve verbatim | Never auto-lowercase/uppercase |

**There is no "universal standardization rule for every field."** For this lesson's customer codes, trimming outer whitespace and standardizing case is **permitted by contract**. Yet converting codes to integers, truncating characters, or stripping leading zeros can merge distinct identifiers.

### 1.1. Four Columns to Separate

- **`raw_value`:** original received input, never overwritten.
- **`normalized_candidate`:** output of a specific rule, possibly needing further checks.
- **`canonical_value` / `canonical_id`:** value approved by an authoritative source or verification workflow.
- **`rule_version` + provenance:** rule name, configuration, code/Unicode version, run timestamp, source, ID, and check outcome.

For instance, two rows from WEB and CRM belong to the same customer:

~~~text
entity_id = C01
WEB raw_code = "  ab-001"
CRM raw_code = "AB-001"

normalized_code = "AB-001"
canonical_id = C01  (confirmed by identity management source)
~~~

For another customer, **"AC-001" and "AC-1"** are defined by contract as **two distinct codes**. Stripping leading zeros from the numeric suffix causes a defect even though the output looks shorter.

## 2. Idempotency: Running Once or Multiple Times Yields the Same Result

A normalization function **f** is idempotent when:

\[
\boxed{f(f(x)) = f(x)}
\]

for **every input within the contracted domain**, including boundary cases like empty strings and NULL if accepted by the function.

This property matters because data pipelines experience **retries, replays, backfills, job failure restarts, and target table refreshes**. If the same record standardized twice yields two outputs, consumers can see two inconsistent representations of the same event.

### 2.1. Idempotent Example

Assume customer codes are ASCII; stripping all outer ordinary spaces and converting **a–z** to **A–Z** is allowed, while digits and hyphens stay intact.

~~~text
f("  ab-001 ") = "AB-001"
f("AB-001")    = "AB-001"

f(f("  ab-001 ")) = "AB-001" = f("  ab-001 ")
~~~

For Vietnamese names, a matching key can apply **NFC + whitespace collapse + locale lowercasing**. Designed and tested properly, re-applying that key drops no further characters. Meanwhile, display names and raw inputs remain stored separately.

### 2.2. Non-Idempotent Example

A buggy function deletes only **one** leading ASCII space:

~~~text
g("  ab-001")    = " ab-001"
g(g("  ab-001")) = "ab-001"

=> g(g(x)) != g(x)
~~~

This bug commonly occurs when using single-match replacements instead of stripping all target characters, or when multi-stage pipelines run steps in an unstable order.

### 2.3. Idempotency Differs from Determinism and Replay Safety

| Property | Question | Test Example |
|---|---|---|
| **Deterministic** | Do identical input + version + config always return identical output? | Two workers compute the same key for a code |
| **Idempotent** | Does the second application match the first? | `f(f(x)) = f(x)` |
| **Replay-safe** | Does re-running the job avoid duplicate rows, duplicate transactions, or wrong state transitions? | Upsert with idempotency key; no row multiplication |
| **Semantic-preserving** | Are business-meaningful distinctions kept? | AC-001 is not merged with AC-1 |
| **Auditable** | Can transformations be explained and reproduced? | Store raw, rule version, output, and decision |

**A function can be deterministic and idempotent yet still lose information.** Conversely, an idempotent string function does not make a *data write pipeline* idempotent if every retry `INSERT`s another row.

### 2.4. Test the Full Domain, Not Just a Few Happy Values

Testing `"AB-001"` checks only one passing case. Test suites must cover:

- Already-clean strings, strings with two or more leading/trailing spaces.
- Uppercase and lowercase letters, non-ASCII characters if contract permits ASCII only.
- `NULL`, empty strings, whitespace-only strings, unparseable inputs.
- Precomposed Unicode and decomposed combining marks (NFC/NFD).
- Codes with leading zeros; codes near column length limits.
- Replayed identical inputs, duplicate records, multi-source records.
- Inputs near deadlines and numeric/date rounding boundaries.

**Idempotency is an algorithmic property.** A 100% pass on one sample does not formally prove it for every conceivable input.

## 3. Information Loss: What Must Actually Be Preserved?

A **non-injective (many-to-one)** function maps multiple inputs to one output:

~~~text
x1 != x2
f(x1) = f(x2)
~~~

This is not automatically a bug. If the contract states **" ab-001 "** and **"AB-001"** are the same code, collapsing two *representations* is the exact goal. Yet if **"AC-001"** and **"AC-1"** belong to two different customers, producing **"AC-1"** for both destroys distinguishability.

### 3.1. Three Forms of Information Loss

| Loss Form | Example | Impact |
|---|---|---|
| **Raw representation loss** | Trimming spaces or changing case and overwriting raw | Cannot reconstruct exact original input |
| **Business distinction loss** | Merging AC-001 and AC-1; collapsing Hòa and Hoa | Risks merging two entities or altering meaning |
| **Provenance loss** | Storing only final output without source/version/reason | Cannot audit or recover cleanly |

Even **semantically approved** standardization loses exact raw formatting. For auditability, **keep raw immutable** instead of hoping to invert the normalized key via $f^{-1}$.

### 3.2. Transformations Prone to Information Loss

- **Stripping leading zeros from IDs:** `"AC-001"` → `"AC-1"` even when both codes differ.
- **Truncating strings:** `"ZZ-101"` and `"ZZ-102"` → both become `"ZZ-10"`.
- **Stripping Vietnamese diacritics:** `"Hòa"` and `"Hoa"` → `"Hoa"`; `"Lê"` and `"Le"` → `"Le"`.
- **Converting Đ to D:** `"Đặng"` and `"Dang"` collapse when combined with accent removal.
- **Premature rounding:** `1.004` and `1.005` collapse at coarse precision.
- **Bad casts/parses:** `"1.250,50"` parsed as `125050` or timezone-shifted timestamps.
- **Replacing NULL with 0:** missing measurements misread as real zeros.
- **Forcing everything lowercase:** corrupts case-sensitive tokens or identifiers.
- **Stripping "weird" characters:** deletes legitimate characters in multilingual names or text.
- **JOIN/dedup on new keys:** two distinct entities merge and one record gets dropped.

### 3.3. Never Interpret "Duplicate Keys" Mechanically

A matching key has two interpretations:

1. **Permitted representation collapse:** multiple source rows for the **same canonical ID** produce the same key—often the intended purpose of standardization.
2. **Cross-entity collision:** one key maps to **multiple distinct canonical IDs**, endangering uniqueness and accuracy.

Verify collisions against **authoritative IDs** or independent entity evidence. Without trusted IDs/sources, emit **`UNKNOWN_REVIEW`** rather than concluding two people/products are one.

Person names in particular are unsuitable as **unique identifiers**: two distinct people can share the exact same name even before any normalization.

## 4. New Defects Introduced Post-Standardization

A record can pass regex/type checks while failing business checks. Compare **before and after** across DATA_QUALITY dimensions:

| DQ Dimension | Defects Standardization Can Introduce | Verification |
|---|---|---|
| **Completeness** | Unparseable rows dropped, NULL turned into empty string, columns deleted | Compare row counts, key coverage, before/after NULLs |
| **Validity** | Codes transformed into out-of-domain chars, invalid dates | Re-validate pattern/domain and types post-transform |
| **Accuracy** | Wrong units, wrong amounts, altered names/accents, skewed math | Reconcile against authoritative source and approved rules |
| **Consistency** | SQL generates different keys than Java; mappings shift by environment | Compare identical input/rule/version across runtimes |
| **Uniqueness** | Two distinct canonical IDs share one normalized key | Collision tests against authoritative IDs |
| **Timeliness** | Heavy normalization or replays stall pipelines past SLA | Track SLAs, backlogs, watermarks, attempt histories |

**Passing format validation does not prove correctness.** Turning `"AC-001"` into `"AC-1"` still satisfies an alphanumeric-hyphen regex while breaking **identity semantics**.

### 4.1. Decision Tree for Governing a New Rule

~~~mermaid
flowchart TD
    A["Raw + data contract + rule version"] --> B["Run rule on test data"]
    B --> C{"Output idempotent?"}
    C -->|No| D["FAIL: fix algorithm"]
    C -->|Yes| E{"Preserves business invariants?"}
    E -->|No| F["FAIL/QUARANTINE: collision or semantic loss"]
    E -->|Insufficient evidence| G["UNKNOWN: review with data owner"]
    E -->|Yes| H{"No dropped rows or new defects?"}
    H -->|No| I["FAIL: inspect mapping/dedup/parse"]
    H -->|Yes| J["APPROVED: deploy versioned"]
    J --> K["Monitor & safe replay"]
~~~

Do not consider a rule ready for release just because it passed idempotency tests. Evaluate **real-data behavior and cross-table invariants**.

## 5. Practice Contract: Customer Codes and Names

To make hand verification exact, assume:

- **Grain:** one record arriving from a source; multiple sources may reference the same entity.
- **`entity_id`:** ID confirmed by an authoritative identity system, serving as independent ground truth for collision detection.
- **Valid code:** **two ASCII letters + hyphen + one to three digits**, e.g., `"AC-001"`, `"AC-1"`, `"EF-02"`. **Leading zeros are significant**.
- **Permitted code equivalence:** trim leading/trailing ASCII spaces, convert **a–z to A–Z**. Never strip zeros, remove hyphens, or truncate.
- **Name:** preserve raw/display. Build optional search keys using **Unicode NFC, whitespace collapse, and Vietnamese lowercasing**; never strip accents.
- **NULL code:** `UNKNOWN` (absent code to evaluate); **malformed code:** `FAIL_VALIDITY`. Both remain inside the 12-row expected set.
- **Never infer `entity_id` purely from names or unverified codes**; the example supplies `entity_id` as teaching ground truth.

### 5.1. 12-Row Dataset

| Row ID | `entity_id` | `raw_code` | `raw_name` | Explanation |
|---:|---|---|---|---|
| 1 | C01 | `"  ab-001"` | `"NGUYỄN   THỊ LAN"` | Two leading spaces, lowercase |
| 2 | C01 | `"AB-001"` | `"Nguyễn Thị Lan"` | Same entity C01, second source |
| 3 | C02 | `" ac-001 "` | `"Hòa"` | Code with significant leading zeros |
| 4 | C03 | `"AC-1"` | `"Hoa"` | **Distinct from C02**, never merge |
| 5 | C04 | `"ZZ-101"` | `"Đặng"` | Full code |
| 6 | C05 | `"ZZ-102"` | `"Dang"` | **Distinct from C04** |
| 7 | C06 | `"BD-007"` | `"TRẦN   AN"` | Same C06 as row 8 |
| 8 | C06 | `" bd-007 "` | `"Trần An"` | Different casing and spacing |
| 9 | C07 | `"EF-02"` | `"Lê"` | Distinct from EF-2 |
| 10 | C08 | `"EF-2"` | `"Le"` | **Distinct from C07** |
| 11 | C09 | NULL | `"Bình"` | Missing code |
| 12 | C10 | `"AA/999"` | `"Bình"` | Malformed code; name matches someone else |

There are **12 raw rows** across **10 `entity_id`s**. Pairs (1,2) and (7,8) share `entity_id`, so yielding identical normalized codes is intended. **C09** and **C10** sharing the exact name `"Bình"` demonstrates that even **exact name matches** never justify merging identities.

### 5.2. Expected Results of the Safe Code Rule

Function **`f_code`**: strip leading/trailing ASCII spaces, convert `a–z` to `A–Z`, **keep digits and hyphens intact**.

| Row | `f_code(raw_code)` | Assessment |
|---:|---|---|
| 1, 2 | AB-001 | PASS, same C01 |
| 3 | AC-001 | PASS, distinct from AC-1 |
| 4 | AC-1 | PASS, distinct from AC-001 |
| 5 | ZZ-101 | PASS |
| 6 | ZZ-102 | PASS |
| 7, 8 | BD-007 | PASS, same C06 |
| 9 | EF-02 | PASS, distinct from EF-2 |
| 10 | EF-2 | PASS, distinct from EF-02 |
| 11 | NULL | UNKNOWN_MISSING_CODE |
| 12 | AA/999 | FAIL_FORMAT |

Expected summary:

~~~text
Raw rows                              = 12
Distinct authority entity_id          = 10
PASS code rule                        = 10
FAIL code format                      = 1
UNKNOWN missing code                  = 1
Distinct valid normalized code keys   = 8
Safe-code collision between different entity_id = 0
f_code(f_code(x)) != f_code(x)         = 0 rows
~~~

PASS rate over all 12 rows = **10/12 ≈ 83.33%**. If reporting solely over decided PASS/FAIL rows, **10/11 ≈ 90.91%**, while disclosing **1 UNKNOWN**.

### 5.3. Two Flawed Rules That Are Still Idempotent

**Dangerous Rule A:** strip leading zeros from the numeric suffix.

~~~text
AC-001 -> AC-1
AC-1   -> AC-1

EF-02  -> EF-2
EF-2   -> EF-2
~~~

Two source codes belonging to **two distinct `entity_id`s** collapse into one key. The rule is still idempotent: once leading zeros are gone, running it again changes nothing. It creates **2 business collision groups**: **AC-1** (C02/C03) and **EF-2** (C07/C08).

**Dangerous Rule B:** keep only the first five characters.

~~~text
ZZ-101 -> ZZ-10
ZZ-102 -> ZZ-10
~~~

This function is also **idempotent**: an already-truncated string shrinks no further. Yet it drops distinguishing digits and introduces **a new collision** between C04 and C05.

### 5.4. Information Loss in Vietnamese Names

Stripping accents creates additional collisions:

~~~text
Hòa       -> hoa     (C02)
Hoa       -> hoa     (C03)

Đặng      -> dang    (C04, if stripping accents and converting Đ to D)
Dang      -> dang    (C05)

Lê        -> le      (C07)
Le        -> le      (C08)
~~~

**Three groups that were distinct before accent removal become identical afterward.** That represents loss of distinctiveness in **search keys**, not proof that any name is wrong. Here the identity authority confirmed distinct entity IDs, so **accentless keys must never be used to merge**.

## 6. PostgreSQL Practice: Testing Idempotency and Collisions

Examples use **PostgreSQL** temporary tables, needing no write access to production tables. To keep ASCII code behavior deterministic, the example uses `"C"` collation for `UPPER` and restricts valid patterns to ASCII letters/digits.

### 6.1. Creating the Raw Set with Independent `entity_id`

~~~sql
CREATE TEMP TABLE raw_customer_input (
    row_id       integer PRIMARY KEY,
    entity_id    text NOT NULL,
    source_name  text NOT NULL,
    raw_code     text,
    raw_name     text
);

INSERT INTO raw_customer_input
    (row_id, entity_id, source_name, raw_code, raw_name)
VALUES
( 1, 'C01', 'WEB',     '  ab-001', 'NGUYỄN   THỊ LAN'),
( 2, 'C01', 'CRM',     'AB-001',   'Nguyễn Thị Lan'),
( 3, 'C02', 'WEB',     ' ac-001 ', 'Hòa'),
( 4, 'C03', 'CRM',     'AC-1',     'Hoa'),
( 5, 'C04', 'APP',     'ZZ-101',   'Đặng'),
( 6, 'C05', 'APP',     'ZZ-102',   'Dang'),
( 7, 'C06', 'WEB',     'BD-007',   'TRẦN   AN'),
( 8, 'C06', 'CRM',     ' bd-007 ', 'Trần An'),
( 9, 'C07', 'APP',     'EF-02',    'Lê'),
(10, 'C08', 'APP',     'EF-2',     'Le'),
(11, 'C09', 'WEB',     NULL,       'Bình'),
(12, 'C10', 'WEB',     'AA/999',   'Bình');
~~~

This is a **teaching raw snapshot**. The illustrative `entity_id`s are confirmed by an authoritative source. In production, never generate `entity_id` by taking `LOWER(raw_name)` and treating it as identity.

### 6.2. Profiling Completeness and Validity

~~~sql
SELECT
    count(*) AS raw_rows,
    count(DISTINCT entity_id) AS authority_entities,
    count(*) FILTER (WHERE raw_code IS NULL)
        AS missing_codes,
    count(*) FILTER (WHERE raw_name IS NULL)
        AS missing_names
FROM raw_customer_input;
~~~

Result:

~~~text
raw_rows         = 12
authority_entities = 10
missing_codes    = 1
missing_names    = 0
~~~

Derive **`candidate_code`** without overwriting raw:

~~~sql
CREATE TEMP VIEW safe_code_audit AS
WITH normalized AS (
    SELECT
        row_id,
        entity_id,
        source_name,
        raw_code,
        raw_name,
        upper(btrim(raw_code) COLLATE "C") AS safe_code
    FROM raw_customer_input
)
SELECT
    *,
    CASE
        WHEN raw_code IS NULL
            THEN 'UNKNOWN_MISSING_CODE'
        WHEN safe_code ~ '^[A-Z]{2}-[0-9]{1,3}$'
            THEN 'PASS'
        ELSE 'FAIL_FORMAT'
    END AS code_verdict
FROM normalized;
~~~

Here **`btrim(text)`** strips ASCII spaces from both ends. The contract allows only ASCII characters in codes; for Vietnamese or Turkish text, **never use this as a generic casing rule**.

~~~sql
SELECT
    row_id, entity_id, raw_code, safe_code, code_verdict
FROM safe_code_audit
ORDER BY row_id;
~~~

Results match Section 5.2. `raw_code = NULL` yields `safe_code = NULL` in SQL, never converting into `"NULL"` or an empty string.

### 6.3. Testing `f(f(x)) = f(x)` Across the Entire Dataset

~~~sql
SELECT
    row_id,
    raw_code,
    safe_code AS first_pass,
    upper(btrim(safe_code) COLLATE "C") AS second_pass
FROM safe_code_audit
WHERE safe_code IS DISTINCT FROM
      upper(btrim(safe_code) COLLATE "C")
ORDER BY row_id;
~~~

Expected: **0 violating rows**. Use **`IS DISTINCT FROM`** for null-safe comparisons; standard **`<>`** evaluates to UNKNOWN when either side is NULL, silently skipping rows in `WHERE`.

When testing idempotency, verify **`NULL → NULL`** behaves consistently while still reporting **`UNKNOWN_MISSING_CODE`** under separate completeness/validity metrics. **An idempotent NULL is not quality-passing data.**

Look at a non-idempotent example:

~~~sql
SELECT
    regexp_replace('  ab-001', '^ ', '') AS first_pass,
    regexp_replace(
        regexp_replace('  ab-001', '^ ', ''),
        '^ ', ''
    ) AS second_pass;
~~~

Result:

~~~text
first_pass  = " ab-001"
second_pass = "ab-001"
~~~

Deleting **one** space per call makes outputs depend on how many times the job runs. If a pipeline reprocesses an already-transformed row, the result shifts from the initial pass.

### 6.4. Checking Collisions on the Safe Rule

~~~sql
SELECT
    safe_code,
    count(*) AS rows_with_key,
    count(DISTINCT entity_id) AS distinct_entities
FROM safe_code_audit
WHERE code_verdict = 'PASS'
GROUP BY safe_code
HAVING count(DISTINCT entity_id) > 1
ORDER BY safe_code;
~~~

Expected: **0 rows**, because matching keys belong strictly to the same `entity_id` (C01 or C06). That confirms compatibility with the **test sample's** contract, though not an absolute guarantee across all future inputs.

By contrast, groups with multiple rows yet **one `entity_id`** are normal here:

~~~sql
SELECT
    safe_code,
    count(*) AS source_rows,
    count(DISTINCT entity_id) AS distinct_entities
FROM safe_code_audit
WHERE code_verdict = 'PASS'
GROUP BY safe_code
HAVING count(*) > 1
ORDER BY safe_code;
~~~

Expected: **`AB-001`** and **`BD-007`**, each with two rows and **one `entity_id`**. Never delete source rows or declare a uniqueness failure without checking the target data product's grain.

### 6.5. Demonstrating Leading-Zero Loss

An **intentionally unsafe** transform splits the code and strips all leading zeros from the numeric part:

~~~sql
CREATE TEMP VIEW dangerous_zero_stripping AS
SELECT
    row_id,
    entity_id,
    safe_code,
    split_part(safe_code, '-', 1)
      || '-'
      || ltrim(split_part(safe_code, '-', 2), '0')
      AS risky_code
FROM safe_code_audit
WHERE code_verdict = 'PASS';
~~~

**Never deploy this view in production.** For all-zero suffixes, **`ltrim(..., '0')`** can even leave an empty suffix. It exists strictly to illustrate a transformation that destroys business distinctions.

~~~sql
SELECT
    risky_code,
    array_agg(DISTINCT safe_code ORDER BY safe_code)
        AS source_keys,
    array_agg(DISTINCT entity_id ORDER BY entity_id)
        AS authority_entities,
    count(DISTINCT entity_id) AS entity_count
FROM dangerous_zero_stripping
GROUP BY risky_code
HAVING count(DISTINCT entity_id) > 1
ORDER BY risky_code;
~~~

Expected: **2 harmful collision groups**:

| `risky_code` | Distinct Safe Keys | Authority Entity IDs |
|---|---|---|
| **AC-1** | AC-001, AC-1 | C02, C03 |
| **EF-2** | EF-02, EF-2 | C07, C08 |

Testing idempotency on the dangerous view fails to catch this bug, because once leading zeros are stripped, subsequent runs change nothing further. This proves concretely that **idempotency and semantic preservation are two independent verification gates**.

### 6.6. Catching Truncation Collisions

~~~sql
WITH truncated AS (
    SELECT
        row_id,
        entity_id,
        safe_code,
        left(safe_code, 5) AS truncated_key
    FROM safe_code_audit
    WHERE code_verdict = 'PASS'
)
SELECT
    truncated_key,
    array_agg(DISTINCT safe_code ORDER BY safe_code)
        AS original_keys,
    array_agg(DISTINCT entity_id ORDER BY entity_id)
        AS entity_ids
FROM truncated
GROUP BY truncated_key
HAVING count(DISTINCT entity_id) > 1
ORDER BY truncated_key;
~~~

Expected: one group **`ZZ-10`**, collapsing **`ZZ-101`** (C04) and **`ZZ-102`** (C05). **`LEFT(code,5)`** is idempotent yet fails to preserve codes.

Never use `VARCHAR(5)`, `SUBSTRING`, or silent length truncation "so inserts don't error"; instead of truncating quietly, return **`FAIL_LENGTH`** and quarantine to retain complete inputs.

### 6.7. Aggregating P/F/UNKNOWN Without Dropping Invalid Rows

~~~sql
SELECT
    count(*) AS expected_rows,
    count(*) FILTER (
        WHERE code_verdict = 'PASS'
    ) AS pass_count,
    count(*) FILTER (
        WHERE code_verdict = 'FAIL_FORMAT'
    ) AS fail_count,
    count(*) FILTER (
        WHERE code_verdict = 'UNKNOWN_MISSING_CODE'
    ) AS unknown_count,
    round(
        100.0 * count(*) FILTER (
            WHERE code_verdict = 'PASS'
        ) / nullif(count(*), 0), 2
    ) AS strict_pass_pct
FROM safe_code_audit;
~~~

Result: **`D=12, P=10, F=1, Q=1, strict=83.33%`**. The invariant **`12 = 10 + 1 + 1`** must always hold.

This measures **post-standardization code validity**; it is **not** a "lossless rate" or "business accuracy rate." Report collisions separately using their eligible population and verification source.

### 6.8. NFC Example and Name Byte Differences

UTF-8 PostgreSQL provides **`normalize(text, NFC)`**. To verify byte equality of two canonically equivalent Unicode representations:

~~~sql
SELECT
    convert_to(U&'e\0301', 'UTF8') =
      convert_to(U&'\00E9', 'UTF8')
      AS raw_same_bytes,
    convert_to(normalize(U&'e\0301', NFC), 'UTF8') =
      convert_to(normalize(U&'\00E9', NFC), 'UTF8')
      AS same_bytes_after_nfc;
~~~

Expected: **`raw_same_bytes = false`**, **`same_bytes_after_nfc = true`**. NFC **neither strips accents** nor converts **Đ into D**.

Never assume SQL **`LOWER`** matches Java's locale/Unicode version. When international names are case-converted across runtimes, share **conformance fixtures**, versions, and collation policies. For person names, keep raw/display and never use accentless keys to infer identity.

## 7. Java 17 Practice: Testing All Three Properties Independently

Java 17 enables property checks and `entity_id` verification. The example performs **explicit ASCII uppercasing** on codes to stay independent of the host's default locale. Vietnamese names produce keys **strictly for search**, never for identification.

### 7.1. Core Test Suite

~~~java
import java.text.Normalizer;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.regex.Pattern;

public final class NormalizationSafetyInspector {
    enum Verdict { PASS, FAIL_FORMAT, UNKNOWN_MISSING_CODE }

    record Row(
        int id, String entityId, String rawCode, String rawName
    ) {}

    private static final Pattern CODE_PATTERN =
        Pattern.compile("^[A-Z]{2}-[0-9]{1,3}$");

    // Strip only U+0020 SPACE at both ends per code contract.
    static String trimAsciiSpaces(String s) {
        int first = 0;
        int last = s.length();
        while (first < last && s.charAt(first) == ' ') first++;
        while (last > first && s.charAt(last - 1) == ' ') last--;
        return s.substring(first, last);
    }

    // Map strictly a-z to A-Z; never touch other Unicode chars.
    static String upperAscii(String s) {
        StringBuilder b = new StringBuilder(s.length());
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            b.append(c >= 'a' && c <= 'z'
                ? (char) (c - ('a' - 'A')) : c);
        }
        return b.toString();
    }

    static String safeCode(String raw) {
        if (raw == null) return null;
        return upperAscii(trimAsciiSpaces(raw));
    }

    static Verdict checkCode(String candidate) {
        if (candidate == null) return Verdict.UNKNOWN_MISSING_CODE;
        return CODE_PATTERN.matcher(candidate).matches()
            ? Verdict.PASS : Verdict.FAIL_FORMAT;
    }

    // Buggy helper: strips at most ONE leading ASCII space.
    static String badOneSpaceTrim(String raw) {
        return raw == null ? null : raw.replaceFirst("^ ", "");
    }

    // Buggy helper: strips leading zeros from identifier suffix.
    static String badDropLeadingZeros(String code) {
        int hyphen = code.indexOf('-');
        String prefix = code.substring(0, hyphen + 1);
        String digits = code.substring(hyphen + 1);
        int k = 0;
        while (k < digits.length() && digits.charAt(k) == '0') k++;
        return prefix + digits.substring(k);
    }

    static String compactNfc(String raw) {
        if (raw == null) return null;
        String nfc = Normalizer.normalize(
            raw, Normalizer.Form.NFC);
        String spaced = nfc.replaceAll(
            "(?U)[\\p{Z}\\s]+", " ").trim();
        return Normalizer.normalize(
            spaced, Normalizer.Form.NFC);
    }

    static String safeNameKey(String raw) {
        String cleaned = compactNfc(raw);
        return cleaned == null ? null
            : Normalizer.normalize(
                cleaned.toLowerCase(Locale.forLanguageTag("vi-VN")),
                Normalizer.Form.NFC);
    }

    // Intentionally unsafe: strips all combining marks and maps đ to d.
    static String badAccentlessName(String safeName) {
        String decomposed = Normalizer.normalize(
            safeName, Normalizer.Form.NFD);
        String withoutMarks = decomposed.replaceAll(
            "\\p{M}+", "");
        return Normalizer.normalize(
            withoutMarks.replace('đ', 'd').replace('Đ', 'D'),
            Normalizer.Form.NFC);
    }

    static void group(
            Map<String, Set<String>> result,
            String key, String authorityEntity) {
        result.computeIfAbsent(key, k -> new HashSet<>())
              .add(authorityEntity);
    }

    static long crossEntityGroups(Map<String, Set<String>> groups) {
        return groups.values().stream()
            .filter(ids -> ids.size() > 1).count();
    }

    public static void main(String[] args) {
        List<Row> rows = List.of(
            new Row( 1, "C01", "  ab-001", "NGUYỄN   THỊ LAN"),
            new Row( 2, "C01", "AB-001",   "Nguyễn Thị Lan"),
            new Row( 3, "C02", " ac-001 ", "Hòa"),
            new Row( 4, "C03", "AC-1",     "Hoa"),
            new Row( 5, "C04", "ZZ-101",   "Đặng"),
            new Row( 6, "C05", "ZZ-102",   "Dang"),
            new Row( 7, "C06", "BD-007",   "TRẦN   AN"),
            new Row( 8, "C06", " bd-007 ", "Trần An"),
            new Row( 9, "C07", "EF-02",    "Lê"),
            new Row(10, "C08", "EF-2",     "Le"),
            new Row(11, "C09", null,       "Bình"),
            new Row(12, "C10", "AA/999",   "Bình")
        );

        int pass = 0, fail = 0, unknown = 0;
        int idempotencyViolations = 0;
        Map<String, Set<String>> safeCodeEntities = new HashMap<>();
        Map<String, Set<String>> riskyZeroEntities = new HashMap<>();
        Map<String, Set<String>> truncatedEntities = new HashMap<>();
        Map<String, Set<String>> dangerousToSafeNames = new HashMap<>();

        for (Row row : rows) {
            String first = safeCode(row.rawCode());
            String second = safeCode(first);
            if (!Objects.equals(first, second)) idempotencyViolations++;

            Verdict verdict = checkCode(first);
            switch (verdict) {
                case PASS -> {
                    pass++;
                    group(safeCodeEntities, first, row.entityId());
                    group(riskyZeroEntities,
                        badDropLeadingZeros(first), row.entityId());
                    group(truncatedEntities,
                        first.substring(0, Math.min(5, first.length())),
                        row.entityId());
                }
                case FAIL_FORMAT -> fail++;
                case UNKNOWN_MISSING_CODE -> unknown++;
            }

            String safeName = safeNameKey(row.rawName());
            String riskyName = badAccentlessName(safeName);
            // Group distinct SAFE names under the same accentless key.
            group(dangerousToSafeNames, riskyName, safeName);
        }

        long safeCodeConflicts = crossEntityGroups(safeCodeEntities);
        long harmfulZeroGroups = crossEntityGroups(riskyZeroEntities);
        long harmfulTruncGroups = crossEntityGroups(truncatedEntities);
        long newNameMerges = crossEntityGroups(dangerousToSafeNames);

        if (pass != 10 || fail != 1 || unknown != 1
                || idempotencyViolations != 0
                || safeCodeConflicts != 0
                || harmfulZeroGroups != 2
                || harmfulTruncGroups != 1
                || newNameMerges != 3) {
            throw new AssertionError("Normalization test suite mismatch");
        }

        String sample = "  ab-001";
        String firstBad = badOneSpaceTrim(sample);
        String secondBad = badOneSpaceTrim(firstBad);
        if (firstBad.equals(secondBad)) {
            throw new AssertionError("Buggy helper must be non-idempotent");
        }

        if (!"hòa".equals(safeNameKey("Hòa"))
                || !"hoa".equals(safeNameKey("Hoa"))
                || safeNameKey("Hòa").equals(safeNameKey("Hoa"))) {
            throw new AssertionError("Vietnamese accents were lost");
        }

        System.out.println("P/F/Q=" + pass + "/" + fail + "/" + unknown);
        System.out.println("Idempotency violations=" + idempotencyViolations);
        System.out.println("Safe code cross-ID collisions=" + safeCodeConflicts);
        System.out.println("Risky zero-stripping collisions=" + harmfulZeroGroups);
        System.out.println("Risky truncation collisions=" + harmfulTruncGroups);
        System.out.println("New accent-removal name merges=" + newNameMerges);
        System.out.println("One-space trim non-idempotent=true");
    }
}
~~~

Expected output when running on **Java 17**:

~~~text
P/F/Q=10/1/1
Idempotency violations=0
Safe code cross-ID collisions=0
Risky zero-stripping collisions=2
Risky truncation collisions=1
New accent-removal name merges=3
One-space trim non-idempotent=true
~~~

### 7.2. Interpreting Each Check

- **Idempotency violations = 0:** **`safeCode`** stops changing the value after one pass. This tests the 12-row dataset, not a formal proof across every possible Unicode character.
- **Safe cross-ID collisions = 0:** among valid codes, no key collides across distinct `entity_id`s in the sample.
- **Risky zero collisions = 2:** two code pairs collapse erroneously when leading zeros are dropped.
- **Risky truncation collisions = 1:** pair ZZ-101/ZZ-102 merges when truncated to 5 characters.
- **New accent-removal name merges = 3:** three name groups **differ before accent removal** yet **match afterward**.
- **P/F/Q = 10/1/1:** code validity is a separate metric; NULL or invalid codes never count as PASS just because `f(f(x))` is stable.

**Subtle case:** C09 and C10 share the name `"Bình"` despite having distinct `entity_id`s. Their name keys already match **before** accent removal; therefore **`newNameMerges`** compares **sets of safe name keys** before/after rather than attributing all duplicate names to accent removal. This proves **names cannot serve as unique IDs**, even when name normalization itself is bug-free.

### 7.3. Limitations of the Illustrative Code

- Uses **`Locale` `vi-VN`** solely for names in this sample; multilingual datasets need per-field locales rather than the host locale.
- **`badAccentlessName`** intentionally demonstrates collision harm; **never use it as a production name normalizer**.
- Java handles `raw_code` NULL without throwing, returning **`UNKNOWN_MISSING_CODE`** per contract; if the field is mandatory, completeness checks may treat it as FAIL.
- **`badDropLeadingZeros`** can leave an empty suffix on all-zero codes, showing further data loss. Never use dangerous helpers outside tests.
- **Never treat** passing 12 samples as absolute proof. Add property-based tests, valid fuzzing, and representative regression suites.
- Whenever Java and SQL produce different keys due to collation, Unicode, or whitespace differences, enforce **shared fixtures** and versions before release.
- Counting **cross-ID collisions** requires `entity_id` from a trusted authority. If `entity_id` were derived from `normalized_key` itself, the check becomes circular and catches nothing.

## 8. Verification Gates to Place in Pipelines

A data-product test suite should split into independent gates.

### 8.1. Gate A — Stability and Idempotency

**Invariant:**

~~~text
normalized_1 = f(raw, rule_version)
normalized_2 = f(normalized_1, rule_version)

normalized_1 == normalized_2
~~~

For multi-stage chains (`trim → parse → map → serialize`), test the **entire composed function**, not each step in isolation. Two idempotent functions **do not guarantee** their composition is idempotent if they interact or run in an unstable order.

Log tested object counts, untested segments, and error-triggering inputs.

### 8.2. Gate B — Business Distinction Preservation

An equivalence policy defines which differences **may collapse**. Example:

~~~text
Per ASCII code contract:
" ab-001 " ~ "AB-001"   (same meaning)
"AC-001"   !~ "AC-1"    (different meaning)
"EF-02"    !~ "EF-2"    (different meaning)
~~~

If two values are **non-equivalent** per contract yet `f` produces identical output, raise **`HARMFUL_COLLISION`**. If equivalence lacks sufficient evidence, emit **`UNKNOWN_IDENTITY`** instead of merging automatically.

This gate catches far more than checking `COUNT(DISTINCT normalized_key)`, because a flawed transform can simultaneously split groups due to parser inconsistencies while collapsing meaningful distinctions.

### 8.3. Gate C — No Dropped Rows, No Multiplied Rows

Compare:

- **Expected raw row count** vs. rows passing through every stage.
- **Expected business key set** vs. post-normalization key set.
- **Duplicate row count**, replay count, and quarantined event count.
- **One-to-one mappable entities** vs. multi-ID collision groups.

If a pipeline JOINs on `normalized_key` and emits **2 target rows from 1 source row**, a uniqueness/count defect occurred. If deduplication on the new key drops one of two IDs, a completeness/accuracy defect occurred.

Never measure rates solely over **parsed survivors**: rejected rows must remain in denominators or appear under explicit dispositions.

### 8.4. Gate D — Formatting and Accuracy Invariants

Post-standardization, verify:

| Invariant | Example |
|---|---|
| **Value domain** | Codes remain pattern-valid; statuses stay in catalog |
| **Units and precision** | 1.25 kg becomes 1250 g, not 1250000 g |
| **NULL semantics** | NULL remains missing evidence, never replaced by 0 |
| **Absolute instants** | Timezone conversion never shifts instants |
| **Totals and counts** | Monetary sums match before/after when rules preserve money |
| **ID mapping** | No canonical ID shifts onto a different entity |
| **Row lineage** | Every output traces back to source and rule version |
| **Error events** | Unparseable records receive reason codes and quarantine |

A rule can be idempotent and collision-free on keys yet still **round money wrongly** or **shift timestamps by wrong timezones**. Verification gates must stay independent.

### 8.5. Gate E — Version Compatibility and Reproducibility

**`f_v1`** and **`f_v2`** need not emit identical outputs:

~~~text
f_v1(x) != f_v2(x) can be an intentional policy change.

Yet within one run:
  f_v1(f_v1(x)) must = f_v1(x)
  and f_v1's output on the same input/version
  must remain reproducible in supported environments.
~~~

Whenever ICU/Unicode, locales, number parsers, schemas, or mapping logic change, bump **`rule_version`** and run backward compatibility checks. Never feed `f_v1` outputs into `f_v2` and treat differences as proof `f_v1` lacked idempotency.

## 9. Safe Rollout Plan for a New Standardization Rule

### 9.1. Pre-Deployment

1. **Document the data contract**: field, domain, which differences collapse, which distinctions must stay.
2. **Gather profiling data**: length distributions, NULLs, Unicode chars, casing, leading zeros, duplicates, and source coverage.
3. **Build a shadow run** on representative data without overwriting serving tables.
4. **Run property tests**: idempotency, determinism, coverage, collisions, and round-trips where transformations are designed to be invertible.
5. **Review with data owners** any colliding groups and values at risk of semantic loss.
6. **Approve thresholds** for metrics, impact bounds, rollback steps, and `UNKNOWN` handling.

### 9.2. During Deployment

- **Keep raw immutable** and add new normalized columns/tables tagged with rule version.
- Where feasible, run **dual-write/shadow comparisons** to compare counts, values, search recall, and collisions before switching traffic.
- Execute **idempotent upserts keyed properly**, never `INSERT`ing duplicates on replays.
- Avoid changing ID mappings, Unicode libraries, and name standardization simultaneously when isolating defects would become difficult.
- Enforce **data quality gates** on critical errors: dropped records or collisions across distinct canonical IDs must trigger block/quarantine policies.
- Publish affected sources/cohorts and rule activation timestamps so trend shifts are explainable.

### 9.3. Post-Deployment

- Monitor **idempotency failures, semantic collisions, NULL shifts, source coverage, invalid outputs, runtime, and error rates**.
- Segment by **`batch`, `source_system`, `locale`, `field_name`, `rule_version`, and consumer**.
- When alerts fire, inspect raw samples and lineage to separate algorithm defects from upstream data defects.
- When rolling back, don't just revert code: transformed/merged target data must be **restored from raw/snapshots** and audited for impact.
- When backfilling, create **new evaluation history** preserving earlier outputs instead of silently rewriting reports.

## 10. Metric Design and Evaluation History

A standardization dashboard should track independent metrics rather than one vague "normalization quality" score.

| Metric | Numerator / Denominator or Unit | Meaning |
|---|---|---|
| **IDEMPOTENCY_PASS_RATE** | Inputs where `f(f(x)) = f(x)` / testable eligible inputs | Rule stability |
| **IDEMPOTENCY_VIOLATIONS** | Inputs differing between pass 1 and pass 2 | Cases requiring algorithm fixes |
| **CODE_VALIDITY_RATE** | Raw records with contract-valid normalized code / raw records requiring code | Code-domain quality, P/F/UNKNOWN |
| **HARMFUL_COLLISION_GROUPS** | Normalized keys absorbing multiple non-equivalent authority IDs | False-merge risk |
| **NEW_COLLISION_RATE** | New collision groups introduced by rule / policy-eligible groups | Measures loss of distinctiveness |
| **ROW_PRESERVATION_RATE** | Source events mapped/traced to output / expected source events | Detects dropped records |
| **UNKNOWN_IDENTITY_RATE** | Groups lacking equivalence proof / groups needing reconciliation | Unresolvable share |
| **NORMALIZATION_CHANGE_RATE** | Rows whose candidate differs from raw / eligible rows | Impact scope; **not automatically an error rate** |
| **REPLAY_DUPLICATE_COUNT** | Duplicate records caused by replays at target grain | Pipeline idempotency control |
| **TRANSFORMATION_ERROR_RATE** | Evidenced parse/mapping failures / in-scope records | Technical defects introduced |

**In the 12-row dataset:**

- **`safeCode` IDEMPOTENCY_PASS_RATE:** 12/12 on test sample under `NULL→NULL`; yet **never treat NULL as a valid code**.
- **CODE_VALIDITY:** P/F/Q = 10/1/1, strict PASS **83.33%**.
- **HARMFUL_COLLISION_GROUPS** with safe code: **0**.
- With zero-stripping rule: **2** harmful collision groups.
- With 5-char truncation rule: **1** harmful collision group.
- With accentless names: **3** groups **distinct beforehand** collapse after transformation; and the `"Bình"` pair shows names are not unique identifiers.

### 10.1. Do Not Equate "Difference" with "Error"

Turning `" ab-001 "` into `"AB-001"` changes raw—which is the **goal of standardization**, not a defect. A dashboard merely saying "10% of data changed" without semantics misleads stakeholders.

Useful operational labels:

- **`PASS_CANONICAL`:** already canonical or validly standardized per contract.
- **`FAIL_IDEMPOTENCY`:** second pass changed the output.
- **`FAIL_INVALID_OUTPUT`:** output violates format/domain.
- **`FAIL_HARMFUL_COLLISION`:** merged two proven-distinct identifiers.
- **`UNKNOWN_EQUIVALENCE`:** insufficient evidence two raw values denote the same entity.
- **`UNKNOWN_MISSING_INPUT`:** no input value present to normalize.
- **`QUARANTINED`:** record held for verification, not yet proven wrong.

A single record can fail **multiple rules** concurrently. If a dashboard needs one label per row, define **priority ordering** while retaining **all individual failure codes**.

### 10.2. Denominators and History

For a scoped rule:

~~~text
D = PASS + FAIL + UNKNOWN

Strict pass rate = PASS / D  (if D > 0)
Verified-only rate = PASS / (PASS + FAIL)
D = 0 -> N/A, never default to 100%
~~~

Store **`batch_id`, source snapshot, `evaluated_at`, `rule_version`, population count, P/F/Q, collision groups, and `PROVISIONAL/FINAL` status**. When rules upgrade from v1 to v2, keep **separate versioned metric series** instead of stitching points together under one definition.

Because standardization may re-run on the **same batch** during investigations, store **`run_id`/`supersedes`** and before/after counts. Never sum two runs of the same cohort as independent raw batches.

## 11. Case Scenarios and Practice Exercises

### Exercise 1 — Defining Idempotency

Function A strips all leading/trailing ASCII spaces. Function B strips only one leading space. For `"  AB-001"`, compute outputs after the first and second passes of each function. Which is idempotent?

### Exercise 2 — Idempotent Yet Wrong

A rule turns every `customer_code` string into the empty string. Is it idempotent? Why is it completely unacceptable?

### Exercise 3 — Distinguishing Benign vs. Harmful Collisions

Entity `C01` has `" ab-001 "` from WEB and `"AB-001"` from CRM. Entity `C02` has `"AC-001"`, and entity `C03` has `"AC-1"`. If normalizing case/spaces, which merges are valid? If additionally stripping leading zeros, which group merges erroneously?

### Exercise 4 — Checking the 12 Rows

From Section 5, compute P/F/UNKNOWN for code validity, count distinct valid code keys, cross-entity collisions under `safeCode`, and collisions after stripping leading zeros or truncating to 5 characters.

### Exercise 5 — Vietnamese Names

An engineer proposes stripping all Vietnamese accents and using `normalized_name` as a unique key. Analyze at least three risks using `Hòa/Hoa`, `Đặng/Dang`, `Lê/Le`, and two people named `"Bình"` as examples.

### Exercise 6 — NULLs and Dropped Data

Out of 100 raw records, a parser silently drops 5 malformed records while the remaining 95 are idempotent. Can we report "100% safe standardized data"? What additional metrics are needed?

### Exercise 7 — SQL and Java Generating Divergent Keys

A batch has multilingual codes and names; Java and PostgreSQL emit different `comparison_key` values. List the metadata/configurations to inspect and how to avoid overwriting serving data before fixing the rule.

### Exercise 8 — Deployment Plan

A new rule changes **`customer_code = AC-001`** to **`AC-1`**, while the database already holds both codes belonging to two distinct `entity_id`s. Propose preflight checks, rollout, quarantine, and rollback controls.

### Exercise 9 — Write-Path Idempotency

A string normalization function is completely idempotent. Yet the event consumer `INSERT`s a new row into the target table on every retry. Explain why the pipeline is **not replay-safe** and how to fix it.

### Exercise 10 — Designing Automated Tests

Draft a matrix of at least five boundary input classes for a code standardization rule and three mandatory **invariants**. Specify when manual review is required instead of auto-fixing.

### Answers and Hints

1. Function A: `"AB-001"` on both passes ⇒ **idempotent**. Function B: pass one `" AB-001"`, pass two `"AB-001"` ⇒ **not idempotent**.
2. Yes, since `f(f(x)) = "" = f(x)`. Yet it **destroys all code meaning**, colliding every identifier and breaking uniqueness/accuracy.
3. C01 WEB/CRM producing **`AB-001`** is a permitted equivalence. C02/C03 collapsing `AC-001`/`AC-1` when stripping leading zeros is a **harmful collision**.
4. P/F/Q = **10/1/1**, yielding **8** safe code keys across 10 valid rows; **0** cross-ID collisions with `safeCode`; **2** groups after stripping zeros (`AC-1`, `EF-2`); **1** group after 5-char truncation (`ZZ-10`).
5. Stripping accents loses letters/phonemes, merges distinct individuals, breaks display styling, and prevents recovering raw if overwritten. Even two people named **Bình** prove names are not IDs. Keep **independent canonical IDs + raw/display + search keys**.
6. **No.** Expected denominator is 100, and 5 records were dropped. Report **row preservation, reject/quarantine counts, parse errors, output validity, collisions, and source coverage**. Idempotency on the 95 survivors applies only to the tested subset.
7. Compare **locale, Unicode NFC/NFKC, casefold/LOWER, ICU/collation versions, whitespace rules, encoding, rule version, field contract, and raw bytes**. Use conformance fixtures and shadow runs; never overwrite raw/canonical IDs.
8. Block release due to collision between C02/C03, retain raw, flag `HARMFUL_COLLISION`, get owner verification, and deploy only a version preserving leading zeros. If already released, restore from raw/snapshots, replay idempotently, and log audit/revisions.
9. Idempotency of the **normalization function** does not guarantee idempotency of **side effects**. You need `event_id`/idempotency keys, unique constraints, conditional upserts/transactions, and retry auditing.
10. Include leading-zero codes, repeated spaces, invalid patterns, NULLs, max-length strings, out-of-scope case sensitivity, and odd Unicode. Invariants: **`f(f(x))=f(x)`**, never merge distinct IDs, never drop rows or turn NULL into real values; add domain and error-code checks. When equivalence evidence is lacking, use **`UNKNOWN/REVIEW`**.

## 12. Pre-Approval Checklist for a Standardization Rule

- [ ] Defined **field, grain, source, data owner, and equivalence contract**.
- [ ] Maintained **immutable raw**, normalized candidate, canonical ID, and lineage.
- [ ] Tested **`f(f(x)) = f(x)`** on normal, boundary, NULL, Unicode, and replay inputs.
- [ ] Separated **determinism**, **function idempotency**, and **write-path idempotency**.
- [ ] Avoided treating **idempotency** as proof of **no information loss**.
- [ ] Distinguished **raw representation loss** from **business semantic distinction loss**.
- [ ] Never stripped leading zeros, truncated strings, stripped accents, rounded, or defaulted without a contract.
- [ ] Checked **collisions against independent identity sources**, never self-generated normalized keys.
- [ ] Reconciled **row counts, key sets, NULLs, domains, and authoritative sources** before/after.
- [ ] Published **P/F/UNKNOWN, denominators, and insufficient-evidence counts**.
- [ ] Verified **SQL/Java parity using shared fixtures, versions, locales, timezones, and Unicode/collations**.
- [ ] Established **quarantine, reason codes, owners, audits, rollbacks, and idempotent replays**.
- [ ] Tracked **`rule_version`, `run_id`, source snapshots, and metric/revision history**.
- [ ] Monitored **new collisions, missing records, parse errors, replay duplicates, and performance**.
- [ ] Confirmed the rule does not degrade **completeness, validity, accuracy, consistency, uniqueness, or timeliness**.

**Conclusion:** Verifying safe standardization requires at least three independent layers of evidence: **an idempotent function**, **preservation of protected business distinctions**, and **no newly introduced data/pipeline defects**. Confirming `f(f(x)) = f(x)` is only the starting point. By preserving raw data, checking collisions against authoritative sources, reconciling row counts and P/F/UNKNOWN metrics, and running versioned SQL/Java monitoring, **DATA_QUALITY** teams can normalize representations while safeguarding identity, meaning, and auditability.
