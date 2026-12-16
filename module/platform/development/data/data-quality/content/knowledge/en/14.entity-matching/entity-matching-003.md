# Exact Matching by Keys and Attribute Combinations

## 1. Do Two Identical Rows Truly Refer to the Same Entity?

A **DATA_QUALITY** system receives document data from two sources: **ERP** and **Partner Accounting**. Both sides contain a row:

| Source | Source Document ID | Shared Document ID | Issuer ID | Series | Number | Issued Date |
|---|---|---|---|---|---|---|
| ERP | `erp-row-17` | `G-001` | `TAX01` | `AA26` | `000001` | 10/12/2026 |
| Partner | `partner-row-88` | `G-001` | `TAX01` | `AA26` | `000001` | 10/12/2026 |

If `G-001` is a **verified shared identifier**, this may be an exact key match. But if both sources happen to have a document number `000001`, **matching document numbers alone is not enough**: different issuers may use the same number on the same date.

Another situation: both rows share the exact same series, number, date, and issuer, but lack `G-001`. Then the system may match on an **attribute combination**, provided the data owner confirms that the combination uniquely identifies one document and checks confirm there are no multiple candidates on either side.

**Exact entity matching** checks whether key values or a combination of attributes are **equal under a deterministic comparison contract** to provide evidence that two records may belong to the same entity. It differs from *fuzzy matching*: it does not use name similarity, edit distance, or model scores to make automatic decisions.

However, **"exact" describes the comparison operation, not a guarantee of real-world identity**. Two people can share a full name and birth date; two businesses can share a trade name; a phone number can change owners. If the key is not strong enough, an exact match can still be a **false positive**.

In the DATA_QUALITY module, entity matching connects multiple quality dimensions:

- **Completeness:** are all required components of the matching key present?
- **Validity:** do issuer ID, date, number, and ID meet the contract?
- **Consistency:** do the attributes of two matched rows contradict each other?
- **Uniqueness:** does each key produce at most one candidate per side within the snapshot?
- **Accuracy:** is the matched pair confirmed by an authoritative source?
- **Timeliness:** do both sides have complete snapshots at the same time cutoff?

**Lesson objective:** build a safe exact-matching procedure that does not drop unmatched records, does not blindly auto-join many-to-many, and does not confuse two rows sharing attributes with two entities being guaranteed identical.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **ingestion keys**, **source keys**, **verified shared identifiers**, and **composite business keys**.
2. Lock down grain, source/tenant scope, snapshot, standardization version, and matching policy.
3. Design rules to **match by strong key first**, then **by composite attributes when eligible**.
4. Handle `NULL`, empty strings, numbers with leading zeros, duplicates, retries, fanout, and ambiguous outcomes.
5. Write **PostgreSQL** and **Java 17** to produce one-to-one match pairs or return reasons for not matching.
6. Measure match rate, ambiguous rate, coverage, and quality on labeled data; monitor quality gates, quarantine, and replay.

## 2. Grain and Four Types of Keys That Must Not Be Conflated

Illustrative contract: each source table contains **one representation of an issued document** at a finalized snapshot. Each side may store thousands of documents, yet one logical document must not have two current versions sharing a key on the same side.

| Key type | Example | Meaning | Can it match directly between two sources? |
|---|---|---|---|
| **Ingestion key** | `ingest_row_id = L01` | Identifies a receipt when data is ingested. | **No**; it belongs to the pipeline only and may change on retry. |
| **Source record key** | `erp_document_id = E123` | Identifies internally within one system only. | No, unless a verified cross-source mapping exists. |
| **Shared identifier** | `shared_document_id = G-001` | Global identifier issued by a trusted mechanism. | **Yes**, if the contract proves shared namespace and uniqueness. |
| **Composite key** | `(tenant_id, issuer_tax_id, series, doc_number, issued_on)` | Combination of attributes that jointly identify one object within an approved scope. | **Conditionally**, when all fields are present, properly standardized, and unique. |

### 2.1. Within what scope is a key valid?

`invoice_number = '000001'` can repeat across issuers, across series, or across business units. The *identification scope* must be explicit:

\[
\mathrm{CompositeKey}
= (\mathrm{tenant},\mathrm{issuer},\mathrm{series},
   \mathrm{documentNumber},\mathrm{issuedDate})
\]

This is a **synthetic combination for training**. In a real document system, document number structure, uniqueness across year/series/issuing unit, and effective-time requirements must come from the authoritative source's contract. If the contract asserts number/series are unique regardless of date, the issued date can serve as a **validation attribute** rather than a key component; adding date to the key might prevent a document whose date was corrected from matching its original record.

**Principle:** every field added to a composite must have a **clear identifying justification**. Adding more attributes does not automatically improve quality: it may reduce false matches while increasing missed matches if a valid attribute is corrected, arrives late, or is mapped differently.

### 2.2. A source key is not a global key

If ERP has `document_id = 1001` and Partner also has `document_id = 1001`, these two numbers do not mean the same document. Use them only if:

- Both sides share the **same ID namespace** per contract; or
- There is a verified **crosswalk/mapping**, e.g., `(source_system, source_document_id) → shared_document_id`.

Mapping keys must be unique within their **effective time** and tenant scope. Old or conflicting mappings must be inspected separately rather than arbitrarily resolved via `MAX`.

### 2.3. Strong keys differ from supporting attribute combinations

An issued and verified shared identifier typically carries stronger **identity evidence** than name, address, or phone number. Still, sources can misissue or duplicate IDs; uniqueness and provenance must be checked.

A combination such as `(full_name, birth_date, phone_number)` looks detailed yet **does not guarantee identifying a unique person**: phone numbers can be shared or reassigned, names collide, and birth dates can be mistyped. For personal data or high-impact decisions, generate **candidates for review** rather than automatically merging profiles.

In this lesson, we use **documents with a composite identification contract approved by the owner**, without generalizing that every matching combination suffices to automatically merge entities.

## 3. Define Comparison Semantics Before Joining

Exact matching requires consistent **equality semantics** across SQL, Java, and sources:

| Issue | Example | Rule to specify |
|---|---|---|
| **Data type** | Document number `000012` vs `12` | A **text code with leading zeros**, do not cast to integer. |
| **Case** | `AA26` vs `aa26` | Fold case only when the namespace specifies case-insensitivity. |
| **Unicode** | Precomposed vs decomposed `Cà phê` | NFC may fit names; **ID codes** use their own strict rules. |
| **Whitespace** | `"AA26 "` vs `"AA26"` | Do not silently trim if codes have strict rules; log violations before fixing. |
| **`NULL`** | Missing issuer or date | **Do not** equate two missing values as "equal". |
| **Placeholders** | `UNKNOWN`, `N/A` | Handle as missing/invalid per policy; do not match two placeholders. |
| **Date/time** | `2026-12-10`, `2026-12-09T17:00Z` | Confirm business timezone and date unit before comparing. |
| **Number format** | `1,000`, `1000.00` | Parse typed decimals per locale/contract; currency and unit must match. |
| **Versions** | ID reused after cancellation/year rollover | Require scope/version/effective time to avoid wrong merges. |

### 3.1. Do not turn missing values into fake keys

A dangerous anti-pattern:

```sql
-- WRONG: two rows missing an ID are turned into the same 'UNKNOWN' key.
ON COALESCE(l.issuer_tax_id, 'UNKNOWN')
 = COALESCE(r.issuer_tax_id, 'UNKNOWN')
```

In SQL, `NULL = NULL` returns `UNKNOWN` rather than `TRUE` under three-valued logic. That does not mean you should replace nulls with a placeholder to force two records lacking keys into a matching pair.

For composite matching, every **required** component must pass validity: missing one field → `INELIGIBLE_KEY`, do not generate an exact match pair. If business rules allow optional components, publish **a distinct composite rule** and prove that rule's uniqueness; never silently skip null columns.

### 3.2. Standardization must be per-field and versioned

Before building keys, verify:

1. `tenant_id` and `issuer_tax_id` use issued codes checked against allowlists and namespaces.
2. `doc_series` and `doc_number` are text; preserve leading zeros and meaningful separators.
3. `issued_on` is a `date` in the approved business timezone.
4. `shared_document_id` has verified provenance and uniqueness, not merely a valid regex.
5. If one source uses a different format that the contract permits standardizing, generate a **derived key** tagged with `normalization_version`; always retain raw.

**Do not apply NFC, NFKC, diacritic stripping, lowercasing, trimming, or invisible-character removal as a blanket "cleanup" across all IDs.** Two distinct IDs can collapse into one, creating hard-to-reverse false positives.

## 4. Two Matching Tiers: Shared Key and Business Composite

In this lesson, the illustrative approved policy is:

**Tier 1 — STRONG_ID**

- Uses `(tenant_id, shared_document_id)` when `shared_document_id` is verified, non-blank, and belongs to the shared namespace.
- The ID must not repeat on the same side of the snapshot.
- A pair is accepted only when there is **exactly one ERP row** and **exactly one Partner row** for the same key.
- If the ID is present yet unmatched, **do not automatically fall back to composite matching** because that risks merging two entities carrying conflicting IDs.

**Tier 2 — APPROVED_COMPOSITE**

- Evaluated only when **neither side has `shared_document_id`**.
- Uses `(tenant_id, issuer_tax_id, series, doc_number, issued_on)`.
- All components must be valid and present, using the same standardization policy/version.
- Must have **exactly one candidate per side**.
- Auto-matches only if the owner has **proven this composite uniquely identifies** within the scope; otherwise, the outcome is **`CANDIDATE_REVIEW`**, even when all components match completely.

**Post-check tier — ATTRIBUTE_CONSISTENCY**

After establishing that *two rows belong to the same document*, compare `currency_code`, `amount`, status, and attributes requiring agreement. They can **disagree even when identity matched**.

This yields two independent outcomes:

- `identity_status = MATCHED` or `AMBIGUOUS`, `UNMATCHED`, `INELIGIBLE`.
- `attribute_consistency = PASS`, `FAIL`, or `NOT_EVALUATED`.

If amounts differ, do not erase the identity match and do not declare them two different documents merely because an attribute mismatches. Investigate which system misrecorded or rounded incorrectly.

### 4.1. One-to-one, one-to-many, many-to-many

| Left records | Right records | Classification | Can pairs be emitted automatically? |
|---:|---:|---|---|
| 1 | 1 | `ONE_TO_ONE` | Yes, if the identity rule passes. |
| 1 | 0 | `UNMATCHED_LEFT` | No. |
| 0 | 1 | `UNMATCHED_RIGHT` | No. |
| 2 | 1 | `AMBIGUOUS_LEFT` | No; may be retry, duplicate, or multiple entities. |
| 1 | 2 | `AMBIGUOUS_RIGHT` | No. |
| 2 | 2 | `MANY_TO_MANY` | No; raw JOIN generates **4 pairs** and inflates counts. |
| 0 | 0 | No observed group | Must reconcile against manifest/expected keys. |

A case of "same event ID received twice with identical payload" can be **idempotently deduplicated** prior to matching once verified as a retry. A case of "2 records with different IDs that look alike" is not sufficient grounds to take `MIN(row_id)` and discard the rest. Record the **duplicate/ambiguous** reason.

### 4.2. Do not use `INNER JOIN` as the full report

`INNER JOIN` drops every row without a counterpart, making match rates and completeness look artificially good. Reconciliation must account for:

- One-to-one matched pairs.
- Records present only on left/right.
- Invalid/insufficient keys.
- Duplicate keys on one or both sides.
- Groups missing from **both sides** that the manifest indicates should exist.

In practice, use `FULL OUTER JOIN` after aggregating and checking cardinality, or `UNION ALL` both sides followed by `GROUP BY` on the match key. **Never** JOIN two raw tables directly and count the generated rows as the number of entities.

## 5. Sample Dataset: 8 ERP Records and 8 Partner Records

Assume snapshot `S-001`, all within `tenant_id = T1`, same date `2026-12-10`, and currency VND. Shared identifiers `G001`, `G002`, `G008`, `G009` are issued/approved in this lesson; all composites follow the assumed contract in Section 4.

| Row | Side | Shared ID | Issuer | Series | Number | Amount | Meaning |
|---|---|---|---|---|---|---:|---|
| `L01` | ERP | `G001` | TAX01 | AA26 | 000001 | 100 | Strong match with R01. |
| `L02` | ERP | `G002` | TAX01 | AA26 | 000002 | 200 | Strong match with R02; different amount. |
| `L03` | ERP | — | TAX01 | AA26 | 000003 | 300 | Composite match with R03. |
| `L04` | ERP | — | TAX01 | AA26 | 000004 | 400 | Shares key with L05, causing ambiguity. |
| `L05` | ERP | — | TAX01 | AA26 | 000004 | 400 | Duplicate key on left; retry unconfirmed. |
| `L06` | ERP | — | TAX01 | AA26 | 000006 | 600 | One left, two right. |
| `L07` | ERP | — | TAX01 | AA26 | **NULL** | 700 | Missing a composite component. |
| `L08` | ERP | `G008` | TAX01 | AA26 | 000008 | 800 | No shared ID on right side. |
| `R01` | Partner | `G001` | TAX01 | AA26 | 000001 | 100 | Matches L01. |
| `R02` | Partner | `G002` | TAX01 | AA26 | 000002 | **220** | Identity match, amount differs from L02. |
| `R03` | Partner | — | TAX01 | AA26 | 000003 | 300 | Composite match L03. |
| `R04` | Partner | — | TAX01 | AA26 | 000004 | 400 | One right, two left. |
| `R05` | Partner | — | TAX01 | AA26 | 000006 | 600 | Shares key with R06. |
| `R06` | Partner | — | TAX01 | AA26 | 000006 | 600 | Duplicate key on right; retry unknown. |
| `R07` | Partner | — | TAX02 | BB26 | 000007 | 700 | No ERP counterpart. |
| `R08` | Partner | `G009` | TAX01 | AA26 | 000009 | 900 | No ERP counterpart. |

All rows have `issued_on = 2026-12-10`. The example uses simplified codes like `TAX01`, not real tax registrations or real documents.

### 5.1. Correct outcomes at key-group level

| Group | Left | Right | Identity result | Attribute result |
|---|---|---|---|---|
| Strong `G001` | L01 | R01 | **MATCHED_STRONG** | `PASS` (100 = 100). |
| Strong `G002` | L02 | R02 | **MATCHED_STRONG** | **FAIL** (200 ≠ 220). |
| Composite `TAX01/AA26/000003/10-12` | L03 | R03 | **MATCHED_COMPOSITE** | `PASS`. |
| Composite `…/000004/…` | L04, L05 | R04 | **AMBIGUOUS_LEFT** | `NOT_EVALUATED`. |
| Composite `…/000006/…` | L06 | R05, R06 | **AMBIGUOUS_RIGHT** | `NOT_EVALUATED`. |
| Strong `G008` | L08 | — | **UNMATCHED_LEFT** | `NOT_EVALUATED`. |
| Composite `TAX02/BB26/000007/…` | — | R07 | **UNMATCHED_RIGHT** | `NOT_EVALUATED`. |
| Strong `G009` | — | R08 | **UNMATCHED_RIGHT** | `NOT_EVALUATED`. |
| **Invalid key** | L07 | — | **INELIGIBLE_KEY** | `NOT_EVALUATED`. |

**Summary results:**

- **16** raw records: 8 left + 8 right.
- **15** records eligible to build match keys; **1** record missing a field (`L07`).
- **8 valid key groups**: 3 one-to-one matched groups, 2 ambiguous groups, 3 unmatched groups.
- **3 matched pairs** (6 records): 2 pairs with matching amounts, 1 pair with **identity match but attribute FAIL**.
- Two ambiguous groups contain **6 records** total. No automatic pairs may be emitted for them.
- Three unmatched groups contain **3 records**. No counterpart evidence exists.

Hence **the matched-group rate** among the 8 valid groups is `3/8 = 37.5%`; **the ambiguous-group rate** is `2/8 = 25%`. **The key-eligible record rate** = `15/16 = 93.75%`. These rates measure **different** things and must not all be labeled "matching accuracy".

### 5.2. Do not treat raw JOIN pair counts as match counts

For key `000004`: two left and one right create **2 result rows in a raw INNER JOIN**, yet neither pair is certified one-to-one.

For key `000006`: one left and two right also create **2 JOIN rows**. If both sides have two rows, `2 × 2 = 4` JOIN rows. Four technical rows cannot imply four properly matched documents.

Every formal decision must rely on **left and right candidate counts**, not the number of JOIN rows produced.

## 6. Two-Tier Deterministic Matching Algorithm

```mermaid
flowchart TD
    A["ERP + Partner + expected manifest"] --> B["Lock snapshot/cutoff, schema, key policy"]
    B --> C["Validation + verified source event dedupe"]
    C --> D{"Valid shared ID present?"}
    D -->|Yes| E["STRONG_ID: tenant + shared_document_id"]
    D -->|No| F{"Composite complete and approved?"}
    F -->|Yes| G["COMPOSITE: tenant + issuer + series + no + date"]
    F -->|No| H["INELIGIBLE_KEY / candidate review"]
    E --> I["Group by key, count candidates per side"]
    G --> I
    I --> J{"Cardinality 1:1?"}
    J -->|Yes| K["MATCHED identity"]
    J -->|No| L["AMBIGUOUS or UNMATCHED"]
    K --> M["Post-check amount, currency, status"]
    M --> N["Identity result + DQ results + lineage"]
    H --> N
    L --> N
    N --> O["Quality gate, metrics, quarantine/replay"]
```

### 6.1. Mandatory sequence before matching

1. **Select one snapshot per side**: do not mix multi-version raw CDC with current tables; lock `as_of`, `knowledge_cutoff`, and `source_release`.
2. **Validate technical keys**: `ingest_row_id` is present and unique per side/batch; do not treat receipt IDs as business IDs.
3. **Resolve true retries**: same `(source,event_id)` and identical logical payload can be idempotently deduped; same ID with differing payload must raise an error.
4. **Validate and standardize** per key type using the same policy version across both sources; never use NULL/sentinels as match values.
5. **Select match method** per policy: STRONG first; COMPOSITE only when **no STRONG ID exists** and all fields are valid.
6. **Group and count cardinality** on both sides before picking a pair.
7. **Match one-to-one or preserve ambiguous/unmatched states**, never pick arbitrarily by smallest row ID or closest amount.
8. **Reconcile attributes after identity match**, emitting separate quality rule outcomes.
9. **Compare against expected population** to detect records missing on both sides and coverage; store lineage and reason codes.

### 6.2. When two sources have strong IDs conflicting with the composite

Suppose ERP reports `shared_document_id = G001` and Partner reports `G888`, yet both have identical issuer/series/number/date. **Do not** force the two rows into a composite match when the strong IDs disagree.

Handling steps:

- `IDENTIFIER_CONFLICT` and quarantine/review.
- Inspect the shared ID registry, mapping version, or reused data.
- Switch to an approved fallback rule **only when policy explicitly specifies the exception** with evidence.

Multiple matching attributes can serve as an investigative hint, **not a replacement** for a verified shared ID without an approval process.

## 7. PostgreSQL: Matching 8 + 8 Records with Standalone SQL

The following query uses `VALUES` as synthetic data, splits both sides into groups by **matching method** and **corresponding key**, and then classifies one-to-one, ambiguous, unmatched, and missing keys. There is no raw many-to-many JOIN.

### 7.1. Sample data and key construction

In the sample, `L` denotes ERP and `R` denotes Partner. `shared_id` has passed source and namespace verification; issuer, series, and number codes are canonicalized under **one versioned contract**. `amount` is an exact decimal without floating point.

```sql
WITH
input_rows(
    side, row_id, tenant_id, shared_id,
    issuer, series, document_number, issued_on,
    amount, currency
) AS (
    VALUES
      ('L','L01','T1','G001','TAX01','AA26','000001',
       DATE '2026-12-10',100::numeric,'VND'),
      ('L','L02','T1','G002','TAX01','AA26','000002',
       DATE '2026-12-10',200::numeric,'VND'),
      ('L','L03','T1',NULL::text,'TAX01','AA26','000003',
       DATE '2026-12-10',300::numeric,'VND'),
      ('L','L04','T1',NULL::text,'TAX01','AA26','000004',
       DATE '2026-12-10',400::numeric,'VND'),
      ('L','L05','T1',NULL::text,'TAX01','AA26','000004',
       DATE '2026-12-10',400::numeric,'VND'),
      ('L','L06','T1',NULL::text,'TAX01','AA26','000006',
       DATE '2026-12-10',600::numeric,'VND'),
      ('L','L07','T1',NULL::text,'TAX01','AA26',NULL::text,
       DATE '2026-12-10',700::numeric,'VND'),
      ('L','L08','T1','G008','TAX01','AA26','000008',
       DATE '2026-12-10',800::numeric,'VND'),
      ('R','R01','T1','G001','TAX01','AA26','000001',
       DATE '2026-12-10',100::numeric,'VND'),
      ('R','R02','T1','G002','TAX01','AA26','000002',
       DATE '2026-12-10',220::numeric,'VND'),
      ('R','R03','T1',NULL::text,'TAX01','AA26','000003',
       DATE '2026-12-10',300::numeric,'VND'),
      ('R','R04','T1',NULL::text,'TAX01','AA26','000004',
       DATE '2026-12-10',400::numeric,'VND'),
      ('R','R05','T1',NULL::text,'TAX01','AA26','000006',
       DATE '2026-12-10',600::numeric,'VND'),
      ('R','R06','T1',NULL::text,'TAX01','AA26','000006',
       DATE '2026-12-10',600::numeric,'VND'),
      ('R','R07','T1',NULL::text,'TAX02','BB26','000007',
       DATE '2026-12-10',700::numeric,'VND'),
      ('R','R08','T1','G009','TAX01','AA26','000009',
       DATE '2026-12-10',900::numeric,'VND')
),
classified AS (
    SELECT r.*,
        CASE
            WHEN tenant_id IS NULL OR BTRIM(tenant_id) = ''
                THEN 'INELIGIBLE'
            WHEN shared_id IS NOT NULL
             AND BTRIM(shared_id) <> ''
                THEN 'STRONG'
            WHEN shared_id IS NOT NULL
                THEN 'INELIGIBLE'
            WHEN issuer IS NULL OR BTRIM(issuer) = ''
              OR series IS NULL OR BTRIM(series) = ''
              OR document_number IS NULL
              OR BTRIM(document_number) = ''
              OR issued_on IS NULL
                THEN 'INELIGIBLE'
            ELSE 'COMPOSITE'
        END AS method
    FROM input_rows AS r
),
keyed AS (
    SELECT
        c.*,
        CASE WHEN method = 'STRONG'
            THEN shared_id END AS strong_key,
        CASE WHEN method = 'COMPOSITE'
            THEN issuer END AS issuer_key,
        CASE WHEN method = 'COMPOSITE'
            THEN series END AS series_key,
        CASE WHEN method = 'COMPOSITE'
            THEN document_number END AS number_key,
        CASE WHEN method = 'COMPOSITE'
            THEN issued_on END AS date_key
    FROM classified AS c
    WHERE method <> 'INELIGIBLE'
),
key_groups AS (
    SELECT
        method, tenant_id, strong_key,
        issuer_key, series_key, number_key, date_key,
        COUNT(*) FILTER (WHERE side = 'L') AS left_count,
        COUNT(*) FILTER (WHERE side = 'R') AS right_count,
        ARRAY_AGG(row_id ORDER BY row_id)
            FILTER (WHERE side = 'L') AS left_rows,
        ARRAY_AGG(row_id ORDER BY row_id)
            FILTER (WHERE side = 'R') AS right_rows,
        MAX(amount) FILTER (WHERE side = 'L') AS left_amount,
        MAX(amount) FILTER (WHERE side = 'R') AS right_amount,
        MAX(currency) FILTER (WHERE side = 'L') AS left_currency,
        MAX(currency) FILTER (WHERE side = 'R') AS right_currency
    FROM keyed
    GROUP BY
        method, tenant_id, strong_key,
        issuer_key, series_key, number_key, date_key
),
group_results AS (
    SELECT
        method, tenant_id,
        CASE WHEN method = 'STRONG'
            THEN strong_key
            ELSE CONCAT_WS('/',
                issuer_key, series_key, number_key, date_key::text)
        END AS match_key_label,
        left_count, right_count, left_rows, right_rows,
        CASE
            WHEN left_count > 1 AND right_count > 1
                THEN 'AMBIGUOUS_BOTH'
            WHEN left_count > 1 THEN 'AMBIGUOUS_LEFT'
            WHEN right_count > 1 THEN 'AMBIGUOUS_RIGHT'
            WHEN left_count = 0 THEN 'UNMATCHED_RIGHT'
            WHEN right_count = 0 THEN 'UNMATCHED_LEFT'
            WHEN method = 'STRONG' THEN 'MATCHED_STRONG'
            ELSE 'MATCHED_COMPOSITE'
        END AS identity_status,
        CASE
            WHEN left_count <> 1 OR right_count <> 1
                THEN 'NOT_EVALUATED'
            WHEN left_amount IS NULL OR right_amount IS NULL
              OR left_currency IS NULL OR right_currency IS NULL
                THEN 'NOT_EVALUATED'
            WHEN left_currency = right_currency
             AND left_amount = right_amount THEN 'PASS'
            ELSE 'FAIL'
        END AS attribute_outcome
    FROM key_groups
)
SELECT
    method, tenant_id, match_key_label,
    left_count, right_count, left_rows, right_rows,
    identity_status, attribute_outcome
FROM group_results

UNION ALL

SELECT
    'INELIGIBLE' AS method,
    tenant_id,
    row_id AS match_key_label,
    CASE WHEN side = 'L' THEN 1::bigint ELSE 0::bigint END,
    CASE WHEN side = 'R' THEN 1::bigint ELSE 0::bigint END,
    CASE WHEN side = 'L' THEN ARRAY[row_id]::text[] END,
    CASE WHEN side = 'R' THEN ARRAY[row_id]::text[] END,
    'INELIGIBLE_KEY' AS identity_status,
    'NOT_EVALUATED' AS attribute_outcome
FROM classified
WHERE method = 'INELIGIBLE'
ORDER BY method, match_key_label;
```

The query returns **9 result rows**: eight valid key groups and one ineligible row `L07`. The three one-to-one matched groups are `G001`, `G002`, `TAX01/AA26/000003/2026-12-10`; group `G002` has `attribute_outcome = FAIL` because 200 differs from 220.

**Reading the aggregations properly:**

1. `GROUP BY` on **method + tenant + key components**. STRONG is never grouped with COMPOSITE even when sharing other fields; this guarantees no automatic fallback when a shared ID exists.
2. `COUNT(*) FILTER (WHERE side = 'L'/'R')` is the count of logical candidates **after snapshot standardization and retry deduplication**, not necessarily raw receipts.
3. `ARRAY_AGG(row_id ...)` preserves all candidate IDs for investigation; do not pick `MIN(row_id)` when two candidates exist.
4. `MAX(amount)` simply fetches the value for post-match checking **when each side's count equals 1**. For ambiguous groups, `attribute_outcome = NOT_EVALUATED`, never certifying amount equality via `MAX`.
5. `CONCAT_WS` only builds a **display label** for composite groups. The actual `GROUP BY` key remains the **typed columns**, avoiding unescaped string concatenation as a unique key.
6. `issued_on` stays `date`; `document_number` stays `text` preserving leading zeros. Never use `CAST(document_number AS integer)` for matching.
7. In this lesson, `COMPOSITE` groups are accepted because **an approved identification contract is assumed**. Without that verification, the correct output is **`CANDIDATE_REVIEW`**, not `MATCHED_COMPOSITE`.

### 7.2. Why not use a raw `FULL JOIN` from the start?

Try comparing `L04/L05` with `R04` using:

```sql
-- DO NOT use to certify matching when keys are not yet unique!
SELECT l.row_id, r.row_id
FROM raw_left AS l
JOIN raw_right AS r
  ON l.tenant_id = r.tenant_id
 AND l.issuer = r.issuer
 AND l.series = r.series
 AND l.document_number = r.document_number
 AND l.issued_on = r.issued_on
WHERE l.document_number = '000004';
```

It produces two pairs `(L04,R04)` and `(L05,R04)`. **Neither pair may be accepted** before resolving why two records share the left key. `FULL OUTER JOIN` can also cause fanout when joining on non-unique keys; therefore you must **pre-aggregate and check cardinality** first.

## 8. PostgreSQL: Preflight on Real Tables

Assume data has been loaded into:

```text
document_snapshot(
    run_id              text,
    side                text,       -- L=ERP, R=PARTNER
    ingest_row_id       text,
    source_system       text,
    source_event_id     text,
    tenant_id           text,
    shared_document_id  text,
    issuer_tax_id       text,
    document_series     text,
    document_number     text,
    issued_on           date,
    amount              numeric(18,2),
    currency_code       text,
    source_version      text
)
```

A `run_id` must reference **two finalized snapshots with clear timestamps/versions**. Do not run matching across two continuously updating streams and conclude unmatched items are entity errors. When using multi-version CDC data, materialize the **current logical records** set and resolve retries/tombstones before matching.

### 8.1. Checking ingestion keys and required fields

```sql
SELECT
    side, source_system,
    COUNT(*) AS receipts,
    COUNT(*) FILTER (
        WHERE ingest_row_id IS NULL
           OR BTRIM(ingest_row_id) = ''
           OR tenant_id IS NULL
           OR BTRIM(tenant_id) = ''
    ) AS missing_record_scope,
    COUNT(*) FILTER (
        WHERE shared_document_id IS NULL
          AND (
               issuer_tax_id IS NULL
            OR BTRIM(issuer_tax_id) = ''
            OR document_series IS NULL
            OR BTRIM(document_series) = ''
            OR document_number IS NULL
            OR BTRIM(document_number) = ''
            OR issued_on IS NULL
          )
    ) AS missing_match_key,
    COUNT(*) FILTER (
        WHERE shared_document_id IS NOT NULL
          AND BTRIM(shared_document_id) = ''
    ) AS blank_strong_id
FROM document_snapshot
WHERE run_id = :run_id
GROUP BY side, source_system;
```

**Note:** `missing_match_key` is quick profiling only; it is not sufficient to publish matches. You must still check code allowlists, shared ID trustworthiness, mapping versions, date validity, and snapshot status. A non-empty `shared_document_id` **outside the approved namespace** must still raise an error, never be treated as strong merely because it is non-null.

### 8.2. Detecting multiple receipts and conflicting event IDs

```sql
-- ingest_row_id must be unique within each side of a run.
SELECT side, ingest_row_id, COUNT(*) AS receipts
FROM document_snapshot
WHERE run_id = :run_id
GROUP BY side, ingest_row_id
HAVING COUNT(*) > 1;

-- Same event ID with differing logical payloads.
SELECT
    side, source_system, source_event_id,
    COUNT(*) AS raw_receipts,
    COUNT(DISTINCT (
        tenant_id, shared_document_id, issuer_tax_id,
        document_series, document_number, issued_on,
        amount, currency_code, source_version
    )) AS distinct_payloads
FROM document_snapshot
WHERE run_id = :run_id
  AND source_event_id IS NOT NULL
GROUP BY side, source_system, source_event_id
HAVING COUNT(DISTINCT (
    tenant_id, shared_document_id, issuer_tax_id,
    document_series, document_number, issued_on,
    amount, currency_code, source_version
)) > 1;
```

If the same event ID and identical logical payload arrive multiple times, deduplicate idempotently and retain `receipt_count`. If payloads differ, report **`CONFLICTING_SOURCE_EVENT_ID`** rather than picking `MAX(ingested_at)` to hide the conflict.

### 8.3. Detecting duplicate strong keys within one side

```sql
SELECT
    side, tenant_id, shared_document_id,
    COUNT(*) AS candidate_count
FROM document_snapshot
WHERE run_id = :run_id
  AND shared_document_id IS NOT NULL
  AND BTRIM(shared_document_id) <> ''
GROUP BY side, tenant_id, shared_document_id
HAVING COUNT(*) > 1;
```

This check should run on the **deduplicated logical current set**, not raw receipts; otherwise retries trigger false "duplicate entity" alarms. When two candidates exist on the same side, investigate before matching one-to-one.

### 8.4. Detecting conflicting strong IDs on the same attribute combination

If two rows have identical composites yet different shared IDs, that is an **investigation signal**:

```sql
SELECT
    tenant_id, issuer_tax_id, document_series,
    document_number, issued_on,
    COUNT(DISTINCT shared_document_id)
        AS distinct_strong_ids
FROM document_snapshot
WHERE run_id = :run_id
  AND shared_document_id IS NOT NULL
  AND BTRIM(shared_document_id) <> ''
  AND issuer_tax_id IS NOT NULL
  AND document_series IS NOT NULL
  AND document_number IS NOT NULL
  AND issued_on IS NOT NULL
GROUP BY
    tenant_id, issuer_tax_id, document_series,
    document_number, issued_on
HAVING COUNT(DISTINCT shared_document_id) > 1;
```

Do not automatically conclude the two strong IDs definitely refer to the same document if the composite key lacks sufficient identity evidence. Emit `POTENTIAL_ID_CONFLICT` and inspect authoritative sources, corrections/reissues, or number-reuse policies.

## 9. Outcomes When Data Is Not Yet Eligible for Evaluation

| Situation | Identity outcome | Related DQ outcome | Why? |
|---|---|---|---|
| Valid shared ID present, no counterpart found. | `UNMATCHED` | Completeness may be `NOT_EVALUATED` if source is not finalized. | May be a missing source, not wrong identity. |
| Missing one composite component and no shared ID. | `INELIGIBLE_KEY` | Input completeness/validity `FAIL`. | Insufficient evidence for exact comparison. |
| Two records share strong ID on one side, retry unresolved. | `AMBIGUOUS` | Logical uniqueness `FAIL` if confirmed true duplicate. | One-to-many JOIN is not a certified pair. |
| Composite has one candidate per side, but policy does not prove uniqueness. | `CANDIDATE_REVIEW` | `NOT_EVALUATED` for auto-identity rule. | Matching attributes do not guarantee same entity. |
| Two records have equal strong IDs but different amounts. | `MATCHED` | **Attribute consistency `FAIL`**. | Identity and consistency are two separate rules. |
| Two differing strong IDs with identical composite. | `IDENTIFIER_CONFLICT_REVIEW` | Identity not yet certified. | Do not fall back to override authoritative IDs. |
| One source misses an entire batch. | Insufficient evidence for all pairs. | `NOT_EVALUATED` and source-presence rule `FAIL` past SLA. | Cannot simply count unmatched from arrived data. |
| Both sources omit a document expected by manifest. | `NO_CANDIDATE` when joining expected keys. | Completeness/snapshot coverage requires handling. | No row in either input self-reports missingness. |

### 9.1. Waiting for late data is not ignoring errors

In asynchronous flows, ERP may publish its snapshot at 10:00 while Partner finishes only at 10:30. Matching at 10:05 creates many `UNMATCHED_LEFT` entries, yet that **does not prove Partner is missing documents**.

Lock `snapshot_cutoff`, `source_watermark`, `allowed_lateness`, batch/manifest schedules, and SLAs for both sources. Only after knowing the population is complete per contract should missing-counterpart errors be raised at the quality level. Before that point, outcomes can be `NOT_EVALUATED / SNAPSHOT_INCOMPLETE` with provisional counts.

### 9.2. Separating identity from current records

One document may have:

- Multiple valid `CREATED`, `CORRECTED`, `VOIDED` events over time.
- One shared identifier persisting across revisions.
- Two differing amounts because one system has not yet applied a correction.

Select the right **grain and snapshot** before matching. If the contract requires matching **per revision**, the key may need `revision`; if matching **logical documents**, revision is an attribute explaining discrepancies rather than an identity key component.

## 10. Java 17: Order-Independent Exact Matching

A service can implement the same structure as SQL. The Java 17 example receives a set of records that have already been:

- Read and parsed into proper types.
- Selected from two compatible snapshots.
- Verified so shared IDs belong to a trusted namespace.
- Resolved for evidenced CDC retries, or intentionally kept with true duplicates to report ambiguity.
- Standardized on key components under the same policy version.

The following Java example uses `String` for codes to **preserve leading zeros**, `LocalDate` for document dates, and `BigDecimal` for amounts. It uses no fuzzy similarity and does not alter input text.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class ExactDocumentMatcher {
    public record Doc(
        String side,              // "L" (ERP), "R" (PARTNER)
        String rowId,
        String tenantId,
        String sharedId,
        String issuer,
        String series,
        String documentNumber,
        LocalDate issuedOn,
        BigDecimal amount,
        String currency
    ) {}

    // Typed key record; do not concatenate strings as an identity key.
    public record MatchKey(
        String method,
        String tenantId,
        String sharedId,
        String issuer,
        String series,
        String documentNumber,
        LocalDate issuedOn
    ) {}

    public record MatchResult(
        String method,
        String tenantId,
        String matchKeyDisplay,
        List<String> leftRows,
        List<String> rightRows,
        String identityStatus,
        String attributeOutcome
    ) {}

    private static boolean present(String s) {
        return s != null && !s.isBlank();
    }

    private static MatchKey makeKey(Doc d) {
        if (!present(d.tenantId())) return null;

        if (d.sharedId() != null) {
            if (!present(d.sharedId())) return null;
            return new MatchKey(
                "STRONG", d.tenantId(), d.sharedId(),
                null, null, null, null);
        }

        if (!present(d.issuer()) || !present(d.series())
                || !present(d.documentNumber())
                || d.issuedOn() == null) {
            return null;
        }
        return new MatchKey(
            "COMPOSITE", d.tenantId(), null,
            d.issuer(), d.series(),
            d.documentNumber(), d.issuedOn());
    }

    private static String display(MatchKey key) {
        if ("STRONG".equals(key.method())) return key.sharedId();
        return key.issuer() + "/" + key.series()
            + "/" + key.documentNumber() + "/" + key.issuedOn();
    }

    private static List<String> ids(List<Doc> docs) {
        return docs.stream()
            .map(Doc::rowId)
            .sorted()
            .toList();
    }

    public static List<MatchResult> match(List<Doc> documents) {
        Objects.requireNonNull(documents);
        Map<MatchKey, List<Doc>> groups = new HashMap<>();
        Set<String> receiptKeys = new HashSet<>();
        List<MatchResult> results = new ArrayList<>();

        for (Doc d : documents) {
            Objects.requireNonNull(d);
            if (!("L".equals(d.side()) || "R".equals(d.side()))
                    || !present(d.rowId())) {
                throw new IllegalArgumentException(
                    "Bad source side / row ID: validate input");
            }
            String receiptKey = d.side() + "\u0000" + d.rowId();
            if (!receiptKeys.add(receiptKey)) {
                throw new IllegalArgumentException(
                    "Duplicate receipt ID: " + receiptKey);
            }

            MatchKey key = makeKey(d);
            if (key == null) {
                results.add(new MatchResult(
                    "INELIGIBLE", d.tenantId(), d.rowId(),
                    "L".equals(d.side()) ? List.of(d.rowId()) : List.of(),
                    "R".equals(d.side()) ? List.of(d.rowId()) : List.of(),
                    "INELIGIBLE_KEY", "NOT_EVALUATED"));
            } else {
                groups.computeIfAbsent(key, k -> new ArrayList<>()).add(d);
            }
        }

        for (var entry : groups.entrySet()) {
            MatchKey key = entry.getKey();
            List<Doc> left = entry.getValue().stream()
                .filter(d -> "L".equals(d.side())).toList();
            List<Doc> right = entry.getValue().stream()
                .filter(d -> "R".equals(d.side())).toList();

            String identity;
            String attribute = "NOT_EVALUATED";
            if (left.size() > 1 && right.size() > 1) {
                identity = "AMBIGUOUS_BOTH";
            } else if (left.size() > 1) {
                identity = "AMBIGUOUS_LEFT";
            } else if (right.size() > 1) {
                identity = "AMBIGUOUS_RIGHT";
            } else if (left.isEmpty()) {
                identity = "UNMATCHED_RIGHT";
            } else if (right.isEmpty()) {
                identity = "UNMATCHED_LEFT";
            } else {
                identity = "STRONG".equals(key.method())
                    ? "MATCHED_STRONG" : "MATCHED_COMPOSITE";

                Doc l = left.get(0);
                Doc r = right.get(0);
                if (l.amount() != null && r.amount() != null
                        && l.currency() != null && r.currency() != null) {
                    attribute = (l.amount().compareTo(r.amount()) == 0
                            && l.currency().equals(r.currency()))
                        ? "PASS" : "FAIL";
                }
            }

            results.add(new MatchResult(
                key.method(), key.tenantId(), display(key),
                ids(left), ids(right), identity, attribute));
        }

        // Stable output even when HashMap/List inputs vary in order.
        results.sort(
            Comparator.comparing(
                MatchResult::method, Comparator.nullsFirst(
                    Comparator.naturalOrder()))
                .thenComparing(
                    MatchResult::tenantId, Comparator.nullsFirst(
                        Comparator.naturalOrder()))
                .thenComparing(MatchResult::matchKeyDisplay));
        return List.copyOf(results);
    }
}
```

### 10.1. Java call example for three key groups

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;

class DemoExactMatch {
    static ExactDocumentMatcher.Doc doc(
        String side, String rowId, String sharedId,
        String no, String amount
    ) {
        return new ExactDocumentMatcher.Doc(
            side, rowId, "T1", sharedId,
            "TAX01", "AA26", no,
            LocalDate.parse("2026-12-10"),
            new BigDecimal(amount), "VND");
    }

    public static void main(String[] args) {
        var records = List.of(
            doc("L", "L01", "G001", "000001", "100"),
            doc("R", "R01", "G001", "000001", "100"),
            doc("L", "L02", "G002", "000002", "200"),
            doc("R", "R02", "G002", "000002", "220"),
            doc("L", "L03", null, "000003", "300"),
            doc("R", "R03", null, "000003", "300"));

        ExactDocumentMatcher.match(records)
            .forEach(System.out::println);
        // G001: MATCHED_STRONG + PASS
        // G002: MATCHED_STRONG + FAIL (amount differs)
        // TAX01/AA26/000003/2026-12-10:
        // MATCHED_COMPOSITE + PASS
    }
}
```

### 10.2. Key points to understand thoroughly

1. `MatchKey` is a **typed record** containing `method`, `tenantId`, and only the components belonging to the active method. Do not use `/`‑concatenated strings as keys in `HashMap`: if real values contain `/`, collisions or misreads can occur.
2. STRONG takes precedence when `sharedId` is non-null and valid; an empty `sharedId` is an **ineligible** input, never interpreted as "missing ID" for fallback.
3. COMPOSITE requires **all components present**. A `documentNumber = "000001"` does not turn into `"1"` because the code performs no numeric coercion.
4. Java's `BigDecimal.compareTo` compares numerical value, so `200.0` and `200.00` are monetarily equal under the example contract. If scale needs comparing, write a separate rule.
5. When cardinality is not 1:1, the code **does not pick a pair**, even if amounts agree. `identityStatus` and `attributeOutcome` are two separate questions.
6. The code **does not judge the trustworthiness of shared IDs** or composites; those steps belong to validation, mapping, and policy approval before `match`. This is an important pedagogical assumption so string equality is never mistaken for identity certification.
7. In production, attach `run_id`, `source_release`, `snapshot_cutoff`, `match_rule_version`, and `normalization_version` to every result. The Java example returns domain data; storing evidence and handling retries belong to orchestration.
8. Personal data or real documents may be sensitive; do not log full values or documents in public logs. Use trace IDs or access-controlled links.

### 10.3. Determinism tests

A basic test suite should:

- Shuffle input order randomly; results ordered by `method + tenant + key` **do not change**.
- Add a duplicate on side L; `MATCHED_STRONG` changes to `AMBIGUOUS_LEFT` unless confirmed as retry.
- Change `document_number = "000003"` to `"0003"` on R03: **no match**, because leading zeros are part of the key.
- Change `tenant_id = T1` to `T2` on R03: **no match**, even when all other fields match.
- Test `sharedId = ""`: **INELIGIBLE_KEY**, no fallback.
- Test two rows sharing `G002` with differing amounts: identity stays MATCHED, monetary post-check **FAIL**.
- Test two rows both having `amount = NULL`: identity may be MATCHED on strong key, yet amount post-check is **NOT_EVALUATED**; do not treat two nulls as equal.

## 11. Metrics: How Much Matched and Is It Correct?

Matching is often reported as a single "match accuracy" rate, but there are multiple objectives:

| Metric | Numerator | Denominator | How to interpret? |
|---|---|---|---|
| **Key eligibility rate** | Records with complete, valid keys | Records in scope required to match | Data sufficiency. |
| **One-to-one matched group rate** | Key groups with 1 left + 1 right and approved policy | Observed valid key groups | Grouping match rate, **not precision**. |
| **Ambiguous group rate** | Valid groups with multiple candidates on a side | Valid key groups | Risk of fanout or duplicates. |
| **Unmatched group rate** | Valid groups present on only one side | Valid key groups | Missing counterpart or unsynced state. |
| **Attribute consistency on matched pairs** | Matched pairs passing attribute post-checks | Matched pairs with sufficient post-check data | Matching and post-match data quality differ. |
| **Evaluation coverage** | Expected units with valid final evaluation outcomes | Expected units from manifest | Are missing-both-sides records detected? |
| **Source snapshot completeness** | Source batches/partitions/keys received completely | Expected per schedule/manifest | Is data sufficient to interpret unmatched? |
| **False-match rate** | Pairs predicted match whose ground truth differs | **Properly labeled** predicted-match pairs | Measurable only with independent verification data. |
| **Missed-match rate** | Ground-truth same-entity pairs missed by system | Labeled true-match pairs | Detects false negatives; never infer from unmatched count. |

### 11.1. Precision and recall are meaningful only with ground truth

In matching verified by an authoritative person/source:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

Where:

- `TP`: system predicts matched and the true entities are the same object.
- `FP`: system predicts matched yet in reality they are two different objects.
- `FN`: two objects are actually the same yet the system fails to match them.

**You cannot** take `3/8 = 37.5%` in the example dataset and call it precision or recall. We lack ground truth across all pairs/keys, and ambiguous/unmatched groups can contain very different situations.

With exact matching, precision can be high when keys are authoritative and verified, yet **is not automatically 100%**. Recall can be low if sources lack shared IDs or a composite field is erroneous/late. A representative labeled set for realistic scenarios is required to measure it.

### 11.2. Metrics on the 16-record dataset

| Metric | Calculation | Result |
|---|---|---:|
| Raw row count | 8 L + 8 R | **16** |
| Key-eligible records | 16 − 1 missing key | **15** |
| Key eligibility on raw | `15/16` | **93.75%** |
| Valid key groups | 3 matched + 2 ambiguous + 3 unmatched | **8** |
| One-to-one matched group rate | `3/8` | **37.5%** |
| Ambiguous group rate | `2/8` | **25%** |
| Unmatched group rate | `3/8` | **37.5%** |
| Attribute pass rate on checked pairs | `2/3` | **66.67%** |
| Attribute failure rate on checked pairs | `1/3` | **33.33%** |

These are **measurements on the observed snapshot**. Without an independent manifest, we cannot claim **evaluation coverage over all expected documents**. If the manifest lists 10 groups that should have appeared while only eight have data, two `NO_CANDIDATE`/`NOT_EVALUATED` groups must be added to the coverage report.

### 11.3. SQL to measure outcomes from expected groups

Assume the following tables have **exactly one row per group**:

- `dq_expected_match_groups(run_id, group_id)`: groups expected by owner/manifest.
- `dq_match_group_results(run_id, rule_version, group_id, identity_status, attribute_outcome)`: one final result per group in the run.

`group_id` here must be a stable ID derived from **typed keys + method + namespace + policy_version** or an authoritative mapping, not an arbitrary collision-prone `CONCAT` string.

```sql
WITH expected AS (
    SELECT group_id
    FROM dq_expected_match_groups
    WHERE run_id = :run_id
),
actual AS (
    SELECT group_id, identity_status, attribute_outcome
    FROM dq_match_group_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT e.group_id, a.identity_status, a.attribute_outcome
    FROM expected AS e
    LEFT JOIN actual AS a ON a.group_id = e.group_id
)
SELECT
    COUNT(*) AS expected_groups,
    COUNT(*) FILTER (
        WHERE identity_status IN (
            'MATCHED_STRONG', 'MATCHED_COMPOSITE'
        )
    ) AS matched_groups,
    COUNT(*) FILTER (
        WHERE identity_status LIKE 'AMBIGUOUS%'
    ) AS ambiguous_groups,
    COUNT(*) FILTER (
        WHERE identity_status LIKE 'UNMATCHED%'
    ) AS unmatched_groups,
    COUNT(*) FILTER (
        WHERE identity_status IS NULL
           OR identity_status IN ('NOT_EVALUATED','NO_CANDIDATE')
    ) AS missing_or_not_evaluated,
    COUNT(*) FILTER (
        WHERE attribute_outcome = 'FAIL'
    ) AS matched_attribute_conflicts,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE identity_status IS NOT NULL
              AND identity_status NOT IN (
                  'NOT_EVALUATED','NO_CANDIDATE'
              )
        ) / NULLIF(COUNT(*), 0), 2
    ) AS evaluation_coverage_pct
FROM joined;
```

Real reporting must distinguish row-level `INELIGIBLE_KEY`, group-level `UNMATCHED`, and matched-pair-level `attributeOutcome`. Do not combine them into one "error record rate" without aligning grain. The expected-groups query does not replace raw-record eligibility metrics.

You must also **anti-join** `dq_match_group_results` back to expected groups to spot out-of-manifest groups; the result table needs a uniqueness constraint on `(run_id,rule_version,group_id)`, otherwise JOINs inflate denominators. If `expected_groups = 0`, return `NULL/N/A` and verify batch presence rather than reporting 100%.

## 12. Monitoring Quality Gates, Quarantine, and Replay

```mermaid
flowchart LR
    A["Raw two sources + expected manifest"] --> B["Validate schema/key/namespace"]
    B --> C["Choose same-cutoff logical snapshots"]
    C --> D["Verified retry dedupe, strong ID mapping"]
    D --> E["Exact match-key groups + counts per side"]
    E --> F{"Cardinality & policy?"}
    F -->|1:1 approved| G["Identity MATCHED"]
    F -->|Ambiguous| H["Quarantine group + provenance"]
    F -->|Unmatched| I["Await source SLA or investigate"]
    F -->|Ineligible| J["Key completeness/validity issue"]
    G --> K["Compare amount/currency/status"]
    K --> L["Identity + attribute outcomes"]
    H --> M["Metrics + quality gates"]
    I --> M
    J --> M
    L --> M
    M --> N["Owner fix / replay versioned result"]
```

### 12.1. Classifying incidents for proper remediation

| Reason code | Possible cause | Recommended action |
|---|---|---|
| `INVALID_SHARED_ID` | ID in wrong namespace, missing source evidence. | Halt strong match, check registry/mapping. |
| `INELIGIBLE_KEY` | Missing composite component or wrong type/case. | Log completeness/validity FAIL; do not equate NULLs. |
| `DUPLICATE_SOURCE_EVENT` | Identical-payload retry or reused event ID. | Idempotent retry resolution; quarantine if payloads conflict. |
| `AMBIGUOUS_LEFT/RIGHT` | Multiple candidates sharing key on one side. | Check revision/duplicate/identity; never choose arbitrarily. |
| `MANY_TO_MANY` | Both sides have multiple candidates on key. | Block fanout, review each group. |
| `UNMATCHED_LEFT/RIGHT` | One source missing delivery, missing mapping, or different ID. | Check manifest/watermark, reconcile after SLA. |
| `IDENTIFIER_CONFLICT` | Differing strong IDs with identical composite. | Prioritize verifying ID-issuing source; no automatic fallback. |
| `MATCHED_ATTRIBUTE_CONFLICT` | Identity matched, yet amount/currency/status differ. | Keep identity link; open consistency/accuracy investigation rule. |
| `SNAPSHOT_INCOMPLETE` | Sides differ in cutoff or batch is missing. | `NOT_EVALUATED`, monitor timeliness, do not conclude missing. |

### 12.2. Impact-based quality gates

- **Block publishing canonical identity mappings** when strong IDs conflict, a key has unresolved multiple entities, or a composite lacks owner-certified uniqueness.
- **Quarantine the entire group** rather than dropping one record; store `left_candidate_ids`, `right_candidate_ids`, match method, raw reference, rule version, and owner.
- **Allow matched pairs failing attribute post-checks** only if consumers handle `provisional/conflicted` status and business rules permit it; if financial systems require exact amounts, block downstream publication.
- **Verify completeness on both sides**: batch/partition/expected document counts, freshness/watermark, and latency are monitored independently.
- **Do not treat zero unmatched as success** if the dataset is empty or an INNER JOIN dropped unmatched rows.

### 12.3. Lineage and post-correction handling

An auditable match outcome should record:

```text
run_id / snapshot_id / as_of / knowledge_cutoff
left_source / right_source / tenant_id
match_rule_id / rule_version / normalization_version
match_method / typed_key_reference
left_candidate_ids / right_candidate_ids
left_count / right_count / identity_status
attribute_rule_id / attribute_outcome / reason_code
raw_reference / source_release / checked_at / owner
manual_review_decision / reviewed_at / reviewer_role
```

**Reproduce:** use the same raw snapshots, key policy, mapping, Unicode/typing rules, cutoff, and rule version to recreate past decisions.

**Re-evaluate:** when sources send late data, fix keys, update mappings, clarify duplicates, or approve a new composite policy, create a **new run/version**, record before-and-after diffs, and never overwrite old evidence.

### 12.4. Anomaly monitoring

1. **Matched rate drops after changing document-number formatting**: check leading zeros, trimming/case, and parser version.
2. **Ambiguous rises while raw count stays stable**: data may have multiplied in staging JOINs or dedup rules changed.
3. **Strong matches drop, composites rise**: source lost shared IDs or mapping quality degraded; do not treat rising composites as automatic improvement.
4. **Attribute conflicts rise within matched groups**: check rounding rules, currency, recording timestamps, and adjustment records.
5. **Unmatched spikes in one source/partition**: check SLA and watermark before raising identity errors.
6. **Missing expected groups rise while both MATCH/FAIL drop**: data is not cleaner—coverage weakened.

A dashboard should separate charts for **key eligibility**, **match method mix**, **ambiguous groups**, **source presence**, **attribute failures**, and **evaluation coverage** by source/tenant/run/policy version, instead of showing a single "match success" number.

## 13. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| `JOIN ON document_number` omitting issuer/series/tenant. | Wrongly joins two documents from different entities. | Lock grain and full authoritative keys. |
| Casting document numbers to integer. | `000001` and `1` mix, losing leading zeros. | Preserve text type when contract defines IDs as text. |
| Using `COALESCE(NULL, 'UNKNOWN')` on keys. | Incomplete records merge into a fake entity. | Insufficient key → `INELIGIBLE_KEY`. |
| `INNER JOIN` followed by announcing 100% matched. | All unmatched rows are dropped from the denominator. | Use expected keys and two-sided cardinality groups. |
| `ROW_NUMBER ORDER BY ingest_time DESC` picking one row on key duplicates. | Hides duplicates, confuses retries with multiple entities. | Verify source event/revision first; ambiguous if unclear. |
| `DISTINCT` to force one row per side. | May erase conflicting evidence or miss retries with differing metadata. | Deduplicate verified logical events and keep lineage. |
| Matching by person name + birth date and declaring certainty. | Easily merges different people sharing name/DOB; severe impact. | Composite must be proven identifying; route weak cases to review. |
| Applying NFKC, lowercase, and diacritic stripping to all IDs. | Causes ID collisions, alters meaning and namespace. | Versioned per-field validation/standardization. |
| Treating differing amounts as **identity non-match**. | Loses links needed to investigate financial discrepancies. | Identity match and attribute consistency are separate rules. |
| Taking `MAX(amount)` in multi-candidate groups. | Picks a plausible-looking number without knowing which record owns it. | Enforce 1:1 cardinality before post-checks. |
| Treating matched rate as precision/recall. | Misleading quality reporting without ground truth. | Compute precision/recall only on independently verified data. |
| Ignoring manifests or mismatched source cutoffs. | Creates false unmatched or misses documents absent on both sides. | Pin snapshot/watermark; measure presence and coverage separately. |

## 14. Practice Exercises

Use the **8 ERP rows + 8 Partner rows** and the contract from Sections 5–7. All codes, dates, and amounts are synthetic. Unless stated otherwise, each row is a logical current record in the same snapshot; duplicates in the example **have not yet been confirmed as retries**.

### Exercise 1 — Identify key types properly

1. Explain why `ingest_row_id` cannot match two systems, and when `shared_document_id` is authoritative.
2. List all composite components in the lesson. Why shouldn't `document_number` be matched alone?
3. Can two rows with `tenant=T1`, `issuer=TAX01`, `series=AA26`, `number=000001`, `issued_on=10/12` be treated as one document without a shared ID? What condition is mandatory?
4. If `document_number='000001'` on the left and `'1'` on the right, is exact matching allowed to strip leading zeros automatically?
5. If `shared_document_id=G001` on the left and `G888` on the right while composites match, why not fall back automatically?

### Exercise 2 — Cardinality and identity outcomes

1. List the three one-to-one matched groups, two ambiguous groups, and three unmatched groups in the dataset.
2. Explain why `L04/L05` cannot simply pick one row to pair with `R04`, even though all three have amount 400.
3. If an extra row `R09` duplicates composite `000003`, how does the outcome of group `L03/R03/R09` change?
4. If additional evidence confirms `L05` is a **physical retry with the same source event ID/payload** as `L04`, can it be deduped and matched to `R04`? Which metadata must be retained?
5. If data arrives from only one side across an entire batch, does `matched_count = 0` mean no customer/document has a real-world counterpart?

### Exercise 3 — PostgreSQL and Java 17

1. Run `WITH input_rows(...)` in Section 7; verify exactly **9 group/ineligible rows** and the reason for `G002`.
2. Test a row with `shared_id = ''`; explain why it must not be treated as `NULL` to fall back to composite.
3. Test a composite row missing `issued_on`: it must not match another row also missing the date.
4. Shuffle the order of `List<Doc>` before calling `ExactDocumentMatcher.match`. Do key-level outcomes change?
5. Test amounts `200.0` and `200.00` using Java `BigDecimal.compareTo`. What is the difference between numerical equality and formatting equality?
6. Change `currency_code` (`VND` vs `USD`) while keeping shared ID equal. What do identity and attribute post-checks return?

### Exercise 4 — Metrics and operations

1. Compute key eligibility rate, matched-group rate, ambiguous-group rate, and matched-attribute consistency rate on the snapshot.
2. If the manifest expects **10 groups**, yet only eight groups have observed keys, can evaluation coverage be called 100%? How must the other two groups be represented?
3. Suppose one system sends a correction one hour late. Which additional timestamps/versions must you store to reproduce the match result published prior to the correction?
4. A team proposes: "Every pair sharing company name, phone number, and region code is an exact match sufficient to merge suppliers." Point out the risks and conditions required before a rule can execute automatically.
5. Design a `dq_match_group_results` table and two quality gates: one blocking ambiguous strong IDs; one permitting amount publication only when monetary post-checks PASS.

### Exercise 5 — Failure analysis of mis-matching

Given two source records:

```text
ERP:
  tenant=T1, issuer=TAX01, series=AA26,
  document_no=000012, shared_id=G012

PARTNER:
  tenant=T1, issuer=TAX01, series=AA26,
  document_no=12, shared_id=NULL
```

1. Why do the lesson's rules **not** match these two rows?
2. Even if ERP had not received `shared_id`, why would they still not match under composite rules?
3. If operations wants to equate `000012` with `12`, what evidence/policy changes are needed before enabling it?
4. If issuer `TAX02` also has document number `12`, what problem arises from a matching rule omitting issuer?

### Reference Answers and Self-Check Criteria

**Exercise 1:** `ingest_row_id` is a pipeline receipt ID only. `shared_document_id` is used directly **only when namespace, source, and uniqueness are verified**. The composite comprises tenant, issuer, series, number, and issued date under the illustrative contract. Leading zeros are part of `text` and must not be altered arbitrarily. Conflicting shared IDs require investigating the ID-issuing source, not bypassing via composites without control.

**Exercise 2:** `MATCHED` are `G001`, `G002`, and composite `TAX01/AA26/000003/2026-12-10`. `AMBIGUOUS_LEFT` is group `000004`; `AMBIGUOUS_RIGHT` is `000006`. `UNMATCHED` are `G008` (left), `TAX02/BB26/000007/2026-12-10`, and `G009` (right). `L07` is `INELIGIBLE_KEY`, not a reliably keyed unmatched row. If `R09` shares a key with `R03`, group `000003` becomes `AMBIGUOUS_RIGHT`. If `L05` is a **verified** retry of `L04`, it can be idempotently deduped while keeping receipt lineage and then considered for 1:1 matching.

**Exercise 3:** strong pair `G002` has identity `MATCHED_STRONG` yet amount post-check `FAIL`. Empty shared ID or composite missing date yields `INELIGIBLE_KEY`. Shuffling input order does not alter key-sorted output. `BigDecimal("200.0").compareTo(BigDecimal("200.00")) == 0`; if scale/representation carries business meaning, validate it separately. Differing currency with identical shared ID produces `MATCHED_STRONG` + `FAIL` on currency post-check.

**Exercise 4:** `15/16 = 93.75%` eligible records, `3/8 = 37.5%` matched groups, `2/8 = 25%` ambiguous groups, `2/3 ≈ 66.67%` attribute PASS among eligible matched pairs. If expected groups are 10 while only eight have final outcomes, **evaluation coverage is at most 8/10 = 80%**; the two absent groups need `NO_CANDIDATE`/`NOT_EVALUATED` and batch-presence checks. For late corrections, store `as_of`, `knowledge_cutoff`, source release/cutoff, standardization, and match rule versions. Composites of name/phone/region do not guarantee identity because values collide, change owners, or err; approval policies and typically manual review are required.

**Exercise 5:** when ERP has a strong shared ID, policy **does not fall back** to composite. Even without the strong ID, `000012` differs from `12` under exact text equality, so they do not match. To establish a new canonical mapping, the data owner must prove the number namespace ignores leading zeros, test collisions dataset-wide, record `normalization_version`, and test rollback. Omitting `issuer` can merge two documents from different issuers into one.

## 15. Exact-Matching Implementation Checklist

1. **Define entity and grain:** source record, logical document, version, tenant, and snapshot.
2. **Classify keys:** receipt ID, source ID, verified shared ID, and approved composite key; never conflate them.
3. **Agree on equality semantics:** data types, Unicode/case, leading zeros, timezone, placeholders, NULL, and standardization version.
4. **Run preflight checks:** key completeness, validity, source event retries, uniqueness, namespace, source release, and watermark.
5. **Execute rules in order:** STRONG first; COMPOSITE only when eligible and uniqueness is verified.
6. **No fallback on strong ID conflicts:** open conflict/review instead of forcing numbers to match.
7. **Group and count both sides:** only 1:1 cardinality emits a matched pair; ambiguous never picks `MIN/MAX` arbitrarily.
8. **Preserve unmatched records:** retain left-only/right-only groups and reconcile manifests for groups absent on both sides.
9. **Separate identity from attribute rules:** a matched pair can still FAIL on amount, currency, status, or validity.
10. **Measure metrics at the right grain:** eligibility on records, match/ambiguous on groups, post-checks on pairs, coverage on expected population.
11. **Do not infer precision from match rate:** independent ground truth is needed to measure false positives/false negatives.
12. **Operate with control:** lineage, quality gates, quarantine, review, idempotent replay, owners, and versioned reports.

**Key takeaway:** **Exact matching by keys and attribute combinations** is not simply joining two tables where several columns satisfy `=`. Before concluding two rows belong to **the same entity**, you must know **within what scope the key is authoritative**, whether standardized data **preserves meaning**, and whether each side has **exactly one valid candidate**. Preserving ambiguous/unmatched outcomes, separating identity matching from attribute checks, and measuring full coverage enable **DATA_QUALITY** systems to reconcile via SQL/Java without silently merging distinct entities.
