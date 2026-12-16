# Distinguishing Duplicate-Record Detection from Entity Matching

An e-commerce system receives two records with the same `event_id` after an API retry: that may be **one duplicated event ingestion**. At the same time, the CRM records customer `CRM-101` and the mobile app records `APP-900`; two records with different IDs that may reflect **the same person**. If `DISTINCT` is used to handle both situations, the system may both **fail to detect duplicate entities** and **wrongly merge different people**.

This lesson belongs to the **Entity Matching** chapter of the **DATA_QUALITY** module. Within the module's scope, data quality is examined across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking format alone. Learners practice data profiling, setting rules and metrics, detecting anomalies, handling erroneous records, monitoring pipelines, and controlling quality with SQL/Java. The focus of this lesson is **distinguishing duplicate-record detection from entity matching / entity resolution**, and then connecting them into a safe, measurable, and auditable data pipeline.

> **Key takeaway:** **"Two rows are copies of the same record"** does not mean **"two records represent the same real-world entity"**. The two tasks differ in grain, evidence, error consequences, and evaluation metrics.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish physical duplicates, business key duplicates, retry events, valid update records, and two profiles of the same entity.
2. Determine **grain**, namespace, composite key, and time scope before checking uniqueness.
3. Explain why **different IDs do not prove different people**, and why **matching name/phone number alone is not sufficient to prove the same person**.
4. Build an entity matching workflow consisting of **controlled standardization → candidate generation (blocking) → feature comparison → scoring/rules → adjudication → entity ID assignment**.
5. Write PostgreSQL SQL to measure key duplicates, detect conflicting payloads, and generate cross-source candidate pairs.
6. Use Java 17+ to demonstrate source key checking and pair ranking based on explicit evidence without uncontrolled automatic merging.
7. Evaluate both the candidate generation step and the classification step using **precision, recall, and F1**, separating **false merges** from **missed links**.
8. Design auditing, quality gates, exception handling, downstream impact measurement, and recoverable **merge/split** mechanisms.

## 2. Two Different Problems from the Root Question

### 2.1. Duplicate-record detection

The question is:

> "In this dataset, are there multiple rows representing **the same record unit expected to appear only once**?"

Examples:

- An event with `(tenant_id, source_system, event_id)` is received twice due to a retry.
- A `customer_current` snapshot has two rows for the same `(tenant_id, source_customer_id)`, even though the contract allows only one current version.
- A fact table has two rows for the same `(order_id, line_no, business_date)` because a JOIN multiplied the data.

There is usually a **clearly defined key**, and the check can be **deterministic by rule** after excluding missing/invalid keys. However, a duplicate key **does not by itself determine which row is right**: two rows may share `event_id` yet have different payloads, requiring conflict handling rather than arbitrary deletion.

### 2.2. Entity matching / entity resolution

The question is:

> "Do two profiles with **different source keys**, even from different systems, represent **the same real entity**?"

Examples:

- `CRM-101` and `APP-900` may be the same customer.
- `SUPPLIER-44` in ERP and `VENDOR-B7` on the invoicing platform may be the same supplier.
- Two differently written addresses may be the same place; two people with the same full name and birth date **can still be different people**.

This task typically requires **multiple attributes, independent evidence, effective timestamps, models/rules, and sometimes manual verification**. A pair evaluated as a match may trigger merging personal data, balances, access permissions, or transaction history. Therefore, **false positives (wrongly merging different people)** can be more severe than missing a truly matching pair.

### 2.3. Direct comparison

| Aspect | Duplicate-record detection | Entity matching |
|---|---|---|
| Grain | Row/event/version per contract | Real-world entity and multiple profiles describing it |
| Core information | Business key, snapshot, idempotency, payload | Name, ID, address, phone, birth date, verification evidence |
| Common scope | Within source, batch, snapshot, or full history | Cross-source, cross-period, multiple identifiers |
| First method | `GROUP BY`, `COUNT(*)`, unique key, payload hash | Blocking, standardization, feature comparison, pair classification |
| Conclusion type | Repeated key, excess rows, payload conflict | MATCH / NON_MATCH / REVIEW / UNKNOWN |
| Action | Block duplicate retries, dedup when safe, fix JOIN | Link canonical ID, merge/split decisions and survivorship |
| Metrics | Duplicate groups, excess rows, invalid keys | Precision, recall, false merges, missed links, cluster quality |
| Error risk | Losing or duplicating transactions/records | Wrongly merging identities, leaking/wrong access permissions, wrong reports |
| Requires independent verification? | When keys match but values conflict | Often needed when evidence is insufficient or risk is high |

**The boundary is not absolute:** A system for "duplicate customer profiles" may actually be performing **entity resolution within a single source**. Thus the task name is not enough; you must examine whether it searches for **copies of the same key/version** or for **profiles with different keys belonging to the same entity**.

## 3. Running Example: Customer Profiles from Two Systems

Suppose a snapshot contains the following profiles. Phone numbers have already been tagged by the source in E.164 format **after a technical standardization and verification step**; this is synthetic data for learning purposes.

| Record | Tenant | Source | Source ID | Full name | Phone |
|---|---|---|---|---|---|
| R1 | T1 | CRM | C-101 | Nguyễn Văn An | `+84901234567` |
| R2 | T1 | CRM | C-101 | Nguyễn Văn An | `+84901234567` |
| R3 | T1 | APP | A-900 | Nguyễn Văn An | `+84901234567` |
| R4 | T1 | APP | A-901 | Nguyễn Văn Anh | `+84901234568` |
| R5 | T1 | CRM | C-102 | Nguyễn Văn An | `+84907654321` |
| R6 | T1 | APP | A-902 | Nguyễn V. An | Unverified |
| R7 | T2 | CRM | C-101 | Nguyễn Văn An | `+84901234567` |

The **assumed** source contract for `CRM` allows only one current row for `C-101` per snapshot; `R1/R2` therefore form **one duplicate-key group**, with **one excess row** if payloads are equivalent. In practice, both payload and update timestamp must be checked before deciding to drop a row.

`R1/R3`, by contrast, is an **entity matching candidate pair**: different source and different source ID, yet matching name/phone. That **does not automatically prove** they are the same person, because a phone number may be shared, reassigned, or misattributed by the source. `R1/R5` share a name but have different numbers; they must not be auto-merged solely by full name. `R1/R7` share name, ID, and phone, yet belong to **two different tenants**: by default they **must not be linked across tenants** without a legal basis and authorization policy allowing it.

`R6` lacks a phone number, so a candidate generator relying only on phone numbers will **never consider** it, even though in reality it may match another customer. This is why **blocking coverage** must be distinguished from the accuracy of the subsequent classification step.

## 4. Grain and Namespace: Avoiding Misdefining "Duplicate"

Before writing `COUNT(*)`, explicitly write down what one row represents:

- `raw_customer_event`: a **CDC event**; the same customer may have multiple valid UPDATE events.
- `customer_current_snapshot`: one **current record of a customer** by source ID in a snapshot; key repetition may be a violation.
- `customer_history`: one **effective version**; multiple rows with the same customer ID may be valid if effective intervals do not overlap.
- `golden_customer`: one **resolved entity**, which may link multiple source IDs; a global entity ID must have its own issuance/maintenance process.

Example with the same `source_customer_id='C-101'`:

```text
(T1, CRM, C-101, snapshot S1) → 1 record expected
(T1, CRM, C-101, snapshot S2) → 1 record expected

The same ID in S1 and S2 is normal for historical snapshots.
Two rows with the same ID inside S1 may be a duplicate.
```

In an event log, `(tenant_id, source_system, event_id)` may have to be unique **across all history**, regardless of partition date. **Do not use a new batch or a new surrogate row ID to make a retry event appear "unique".**

### 4.1. Composite keys and source keys

| Key | Meaning | What not to do |
|---|---|---|
| `(tenant,source,source_customer_id)` | Identifies a profile in the source's namespace | Compare `source_customer_id` alone across sources |
| `(tenant,source,event_id)` | One source event | Treat every UPDATE event of the same customer as a duplicate |
| `(snapshot,tenant,source,source_customer_id)` | One current profile at a snapshot | Use it to infer which people match across sources |
| `global_entity_id` | Entity identifier governed by the matching workflow | Auto-assign the same ID just because name or phone matches |

`NULL` fields, empty IDs, whitespace, and letter-case conventions must be checked **before** computing uniqueness. Source ID standardization rules must be versioned; do not assume `'ab'` and `'AB'` are the same ID if the source is case-sensitive.

## 5. End-to-End Workflow: From Source Data to Global Entity ID

The two processes should have a **clear boundary** while coordinating within the same pipeline:

```text
Raw records, CDC events, manifests
       │
       ▼
Source profiling + key validation
       │
       ├── invalid key / exact retry / conflicting duplicate
       │          │
       │          └── audit, quarantine, idempotent dedup
       ▼
Valid source records (unique within source contract)
       │
       ▼
Standardization + evidence quality
       │  name, phone, date, address, source/tenant, as-of
       ▼
Candidate generation (blocking)
       │
       ├── no candidate (does not mean definite NON_MATCH)
       ▼
Feature comparison + scoring / rules
       │
       ├── clear non-match → do not link
       ├── review / insufficient evidence → pending review
       └── high-confidence candidate → policy gate
                                        │
                               human/authority approval
                                        │
                                        ▼
                         Link decisions + global entity IDs
                                        │
                           merge / split / survivorship
                                        │
                                        ▼
                         downstream reconciliation + audit
```

A system may use strong evidence to automatically link certain pairs approved by the business owner. However, **a high score does not automatically grant permission to merge identities** in all cases. Thresholds must be set based on the consequence of wrong merges, tested against verified labels, and paired with a decision-reversal mechanism.

## 6. Step One: Exact Duplicate-Record Detection with SQL

### 6.1. Illustrative data in PostgreSQL

Assume **PostgreSQL 15+** and a table holding one current profile per source key in a snapshot:

```sql
-- RAW table intentionally has no UNIQUE business key constraint
-- so duplicate-ingested input data can be profiled.
CREATE TABLE raw_customer_profiles (
    snapshot_id TEXT NOT NULL,
    ingest_row_id TEXT NOT NULL,
    tenant_id TEXT,
    source_system TEXT,
    source_customer_id TEXT,
    full_name TEXT,
    phone_e164 TEXT,
    birth_date DATE,
    source_updated_at TIMESTAMPTZ,
    payload_hash TEXT,
    PRIMARY KEY (snapshot_id, ingest_row_id)
);
```

Expected grain: **one row per `(snapshot_id,tenant_id,source_system,source_customer_id)`** in the current snapshot table; this is **not** a CDC event log.

`payload_hash` should be generated from **source payloads standardized under versioned rules**, without hashing technical columns that change per ingestion such as `ingest_row_id`. Identical hashes support duplicate detection, but semantic equivalence of important fields must still be examined and the hash should not be treated as an absolute source of truth.

### 6.2. Measure missing keys before counting duplicates

```sql
-- $1: finalized snapshot_id.
WITH scoped AS (
    SELECT
        snapshot_id,
        ingest_row_id,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(source_customer_id), '') AS customer_key
    FROM raw_customer_profiles
    WHERE snapshot_id = $1
)
SELECT
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE tenant_key IS NULL
           OR source_key IS NULL
           OR customer_key IS NULL
    ) AS invalid_business_key_rows,
    COUNT(*) FILTER (
        WHERE customer_key IS NULL
    ) AS missing_customer_id_rows
FROM scoped;
```

Do not use `COALESCE(source_customer_id,'UNKNOWN')` to collapse multiple rows with missing IDs into one "duplicate" record. When the denominator is 0 or the snapshot is incomplete, the uniqueness result must be **UNKNOWN/NOT_MEASURED**, never assumed to pass.

### 6.3. Count duplicate groups, excess rows, and payload conflicts

```sql
WITH eligible AS (
    SELECT
        snapshot_id,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(source_customer_id), '') AS customer_key,
        payload_hash
    FROM raw_customer_profiles
    WHERE snapshot_id = $1
),
key_groups AS (
    SELECT
        snapshot_id,
        tenant_key,
        source_key,
        customer_key,
        COUNT(*) AS occurrences,
        COUNT(DISTINCT payload_hash) AS non_null_hash_variants,
        COUNT(*) FILTER (WHERE payload_hash IS NULL)
            AS missing_hash_rows
    FROM eligible
    WHERE tenant_key IS NOT NULL
      AND source_key IS NOT NULL
      AND customer_key IS NOT NULL
    GROUP BY
        snapshot_id, tenant_key, source_key, customer_key
)
SELECT
    COUNT(*) AS distinct_source_keys,
    COALESCE(
        SUM(occurrences), 0
    ) AS eligible_rows,
    COUNT(*) FILTER (
        WHERE occurrences > 1
    ) AS duplicate_key_groups,
    COALESCE(
        SUM(occurrences - 1) FILTER (WHERE occurrences > 1), 0
    ) AS duplicate_excess_rows,
    COALESCE(
        SUM(occurrences) FILTER (WHERE occurrences > 1), 0
    ) AS rows_in_duplicate_groups,
    COUNT(*) FILTER (
        WHERE occurrences > 1
          AND (
              non_null_hash_variants > 1
              OR missing_hash_rows > 0
          )
    ) AS duplicate_groups_needing_payload_review
FROM key_groups;
```

Three metrics must not be called by the same name:

- **`duplicate_key_groups`:** number of keys with at least two rows.
- **`duplicate_excess_rows`:** sum of `occurrences-1`; physical rows exceeding one row per key.
- **`rows_in_duplicate_groups`:** all rows in duplicate groups, including the representative row.

For example, one key with **4 rows** and another key with **2 rows**: there are **2 groups**, **6 involved rows**, but only **4 excess rows**.

`COUNT(DISTINCT payload_hash)` ignores `NULL`, so the query also measures `missing_hash_rows`; multiple rows with null hashes **must not be concluded to be identical copies**. Two different hashes may stem from JSON key ordering or irrelevant fields; a canonicalization contract and source-content inspection are needed for adjudication.

### 6.4. Why are `DISTINCT` and `ROW_NUMBER` not enough?

```sql
-- Does not automatically equate to proper entity detection:
SELECT DISTINCT full_name, phone_e164
FROM raw_customer_profiles;
```

The query above may **erase two people sharing a name and a shared phone**, while two retry records may differ in ingestion timestamp and still remain if all columns are selected.

```sql
-- Example ordering by source version only; must not
-- be used to decide when version is unreliable.
ROW_NUMBER() OVER (
    PARTITION BY snapshot_id, tenant_id,
                 source_system, source_customer_id
    ORDER BY source_updated_at DESC NULLS LAST,
             ingest_row_id DESC
)
```

If the same key has **two conflicting payloads with the same source version**, picking the "latest row by arrival time" can be wrong because events may arrive out of order. A **source sequence/version, evidence, or business decision** is required before choosing the right version. Deduplicating a verified-equivalent retry is completely different from **merging two source customer IDs** into the same person.

## 7. Step Two: Standardizing Attributes to Build Matching Evidence

Entity matching requires comparing attributes across sources. However, standardization steps must **respect meaning** and not strip away distinguishing evidence.

| Attribute | Can be standardized | Should not be inferred automatically |
|---|---|---|
| Name | Unicode NFC, strip excess whitespace, standardize case per contract | Strip Vietnamese diacritics and treat two names as definitely the same person |
| Phone | Convert via country metadata to E.164, validate number at the appropriate numbering-plan level | Same phone means same person; phone never changes owner |
| Email | Standardize domain, handle case per source policy, verify email | Strip dots and `+` suffixes for **all** providers |
| Birth date | Parse to `DATE` using confirmed source format | Same birth date guarantees same person; missing DOB means definitely different |
| Address | Standardize components, province/city, house number, geographic catalog version | Identical address means one person |
| Document ID | Verify legality, scope, and authorization to use the source | Share or join sensitive identifiers across unauthorized tenants |

### 7.1. Keep raw alongside standardized versions

For example, `"Nguyễn  Văn  An"` and `"NGUYỄN VĂN AN"` can become closely comparable forms after Unicode/whitespace/case standardization. However, name similarity **is not enough to merge identities**.

Store them separately:

```text
raw.full_name               -- original value
normalized.name_for_match   -- for candidate generation
normalizer_version          -- logic version
normalization_warnings      -- unusual characters, missing diacritics, transliteration
source_system, event_time   -- source and effective timestamp
```

Do not coerce ID codes, phone numbers, or postal codes into numeric types if leading zeros or characters carry meaning. `NULL` values must be treated as **missing evidence**, not evidence that two values are equal.

### 7.2. Defining "match" at a point in time

The same customer may change phone number, address, or name. Conversely, a phone number may be reassigned by a carrier to someone else after some time. When linking historical records, determine:

- Are we comparing records **at the same point in time**, or "ever the same person"?
- Does `phone_e164` evidence have `valid_from/valid_to` or a verification timestamp?
- Were name and address updated after a change, or are they an old snapshot?
- Do tenant access permissions allow viewing/comparing that information?

Comparing an old record against a current record without accounting for effective time causes both **false non-matches** (person changed phone) and **false matches** (number was reassigned).

## 8. Step Three: Candidate Generation (Blocking)

### 8.1. Why not compare all pairs?

With `N` records, the number of unordered pairs in an all-pairs comparison is:

\[
\frac{N(N-1)}{2}
\]

With **1,000,000 records**, there are roughly **499,999,500,000 pairs**. Running detailed comparisons on every pair across every source in every batch is infeasible by default.

**Blocking** uses cheap signals to reduce the number of pairs, for example:

- Same tenant and **verified** E.164 phone number.
- Same tenant, same birth date, and sufficiently similar standardized name.
- Same organization code verified by a trusted source.
- Same postcode and part of business name, if the observed unit is a business.

A multi-column blocking rule produces **candidate pairs** without asserting that they match. **Multiple blocking passes** can be used to raise recall, followed by deduplicating pairs via a canonical pair key and measuring the remaining pair count.

### 8.2. SQL to generate candidates by standardized phone

For this example, the `phone_e164` column is assumed to have been pre-standardized/checked; the regex below only performs simple E.164 shape validation and **does not replace phone verification and usage authorization**.

```sql
-- $1 = fixed snapshot_id; generate pairs ACROSS DIFFERENT sources
-- and within the same tenant; do not link across tenants.
WITH eligible AS (
    SELECT
        snapshot_id,
        tenant_id,
        source_system,
        source_customer_id,
        full_name,
        phone_e164,
        birth_date
    FROM raw_customer_profiles
    WHERE snapshot_id = $1
      AND tenant_id IS NOT NULL
      AND source_system IS NOT NULL
      AND source_customer_id IS NOT NULL
      AND phone_e164 ~ '^\+[1-9][0-9]{7,14}$'
),
unique_source_records AS (
    -- Only records whose key duplicates were resolved in the
    -- previous step may be used; this CTE illustrates the clean-data requirement.
    SELECT *
    FROM eligible
)
SELECT
    a.tenant_id,
    a.source_system AS left_source,
    a.source_customer_id AS left_source_id,
    b.source_system AS right_source,
    b.source_customer_id AS right_source_id,
    a.phone_e164 AS shared_phone,
    a.full_name AS left_name,
    b.full_name AS right_name,
    a.birth_date AS left_dob,
    b.birth_date AS right_dob
FROM unique_source_records AS a
JOIN unique_source_records AS b
  ON a.snapshot_id = b.snapshot_id
 AND a.tenant_id = b.tenant_id
 AND a.source_system < b.source_system
 AND a.phone_e164 = b.phone_e164;
```

**Important limitation:** The CTE named `unique_source_records` **does not itself remove duplicates**; the codebase must ensure the input table has been checked and resolved to `duplicate_excess_rows = 0` per contract before applying the query, or use an accepted table with enforced uniqueness. Otherwise, a CRM profile ingested twice can **double the number of candidate pairs**, skewing entity matching metrics.

The condition `a.source_system < b.source_system` imposes a source-pair order and avoids bidirectional A/B comparisons for *two different sources*. It does **not** generate pairs within the same source; if the problem includes two different source IDs **within one system**, a different blocking rule and ordering on the **per-row composite key** are required.

An identical phone number is only a **signal**. Relatives may share a number, or it may be a switchboard, a shared account, or a reassigned number. Do not automatically conclude `MATCH` just because the query returns a pair.

### 8.3. Do not leave candidate generation invisible to metrics

If a person changes numbers and two systems store the old and new numbers differently, phone-based blocking **misses** the true matching pair. **Blocking recall** must be evaluated on a representative set of gold labels, separately from the classification model's precision/recall.

Example strategy:

```text
Pass A: same validated phone within same tenant
Pass B: same DOB + similar name within same tenant
Pass C: same verified organization identifier (if permitted)
                   │
                   ▼
     UNION pairs with canonical pair_key
                   │
                   ▼
         Feature comparison / review
```

Track **the share of records with no candidates**, pair counts per pass, overlap across passes, coverage of groups missing attributes, and processing cost. Do not treat "no candidate pair" as proof of `NON_MATCH`.

## 9. Step Four: Feature Comparison and Pair Decisions

A candidate pair may have the following features:

| Feature | Example | Meaning |
|---|---|---|
| `verified_phone_equal` | Same verified E.164 | Strong signal in some contexts, not absolute |
| `normalized_name_similarity` | Name similarity score | Suggestive; very prone to collision on common names |
| `birth_date_equal` | Identical birth date | Adds evidence when the field is reliable |
| `address_overlap` | Matching address components | Suggestive; multiple people share an address |
| `known_identifier_conflict` | Two IDs confirmed by an authoritative source to belong to different people | May act as a policy veto constraint |
| `temporal_consistency` | Whether the phone number was valid during the same period | Prevents false merges caused by stale data |

### 9.1. Three-zone decision rule

Example **for illustration**, not a universal threshold:

```text
evidence score >= 0.90:
    HIGH_CONFIDENCE_CANDIDATE → policy gate / review when risk is high

0.70 <= evidence score < 0.90:
    REVIEW → additional verification

evidence score < 0.70:
    LOW_CONFIDENCE → do not auto-link
```

Thresholds must be calibrated using a **verified labeled dataset**, by source and by the consequence of a false merge. A score of 0.92 **does not automatically mean a 92% probability of being the same person** unless the model has been calibrated and validated as such. If authoritative evidence conflicts (e.g., verified identifiers belonging to two different people), policy may **block the merge** despite a high similarity score.

### 9.2. SQL to rank candidates using `pg_trgm` (optional extension)

PostgreSQL provides the `pg_trgm` extension to measure text similarity. To run this example, you must **have privileges and permission to install the extension**; it is not available in every environment by default.

```sql
-- Run only when an administrator has approved the extension:
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Candidate pairs were generated earlier (table/CTE) and
-- verified so each pair appears only once.
SELECT
    c.tenant_id,
    c.left_source,
    c.left_source_id,
    c.right_source,
    c.right_source_id,
    SIMILARITY(
        LOWER(BTRIM(c.left_name)),
        LOWER(BTRIM(c.right_name))
    ) AS name_similarity,
    CASE
        WHEN c.left_dob IS NOT NULL
         AND c.right_dob IS NOT NULL
         AND c.left_dob = c.right_dob
        THEN TRUE ELSE FALSE
    END AS same_known_birth_date
FROM dq_entity_candidate_pair AS c
WHERE c.snapshot_id = $1
  AND c.left_name IS NOT NULL
  AND c.right_name IS NOT NULL;
```

`dq_entity_candidate_pair` is a **materialized candidate table** produced from the blocking passes, containing the fields selected in Section 8.2 and `snapshot_id`; it is not created by this snippet's `CREATE` statement. In production, add a stable pair key, `blocking_rule_version`, and provenance for each feature.

`SIMILARITY` **does not fully handle all Vietnamese variations** (diacritics, abbreviations, reversed name order, transliteration) and does not prove the same entity. `LOWER` also does not solve Unicode normalization completely. A Vietnamese test suite and verified standardization rules are required before using the score to make decisions.

## 10. Evaluating Matching: Do Not Rely on Accuracy Alone

### 10.1. Pair outcomes

Given a set of **pairs verified by human evaluators**:

| | Actual MATCH | Actual NON_MATCH |
|---|---:|---:|
| Predicted MATCH | **TP**: correct match | **FP**: false merge |
| Predicted NON_MATCH | **FN**: missed link | **TN**: correct non-merge |

Metrics:

\[
\mathrm{Precision}=\frac{TP}{TP+FP}
\]

\[
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

\[
F_1=\frac{2 \times \mathrm{Precision} \times \mathrm{Recall}}{\mathrm{Precision}+\mathrm{Recall}}
\]

Precision states: **among pairs predicted as match, how many truly match?** Recall states: **among truly matching pairs, how many were found?**

In real systems, the proportion of **NON_MATCH pairs is huge**; overall accuracy can be very high even when the model finds zero matches. For high-risk identity merging, inspect **FP/false merges**, precision, and error patterns by cohort; for fraud detection or customer aggregation systems, missed links also carry substantial cost.

### 10.2. Numerical example including blocking

Suppose there are **120 true MATCH pairs** across the full dataset evaluated via an appropriate labeling methodology. Blocking places only **100 of those 120 pairs** into the candidate list; 20 true MATCH pairs are dropped before scoring.

Out of **1,000 labeled candidate pairs** consisting of 100 MATCH and 900 NON_MATCH pairs, the classifier yields:

| Outcome on candidate pairs | Pair count |
|---|---:|
| TP | 72 |
| FP | 18 |
| FN (within candidates) | 28 |
| TN | 882 |
| **Total** | **1,000** |

Calculations:

```text
Precision in candidate pool
  = 72 / (72 + 18) = 80%

Classifier recall in candidate pool
  = 72 / (72 + 28) = 72%

F1 in candidate pool
  = 2 × 0.80 × 0.72 / (0.80 + 0.72)
  ≈ 75.79%

Blocking recall
  = 100 / 120 ≈ 83.33%

End-to-end recall (across all true matches)
  = 72 / 120 = 60%

Total missed matches:
  28 classified NON_MATCH in candidate pool
  + 20 not generated by blocking
  = 48
```

Key point: **72% classifier recall** does not mean **72% end-to-end recall**. The model **cannot classify** pairs that are never fed to it. When blocking is too strict, improving the scorer may not improve the final outcome.

This example assumes the 120 true MATCH pairs were identified via an **appropriate evaluation sample / gold set**. In very large systems, it is impossible to know all true MATCH pairs exactly by default; blocking must be evaluated using a sufficiently diverse validation set, well-designed sampling, and explicit uncertainty reporting. Never generalize precision/recall from a convenience sample to the entire system.

### 10.3. SQL to compute the confusion matrix from adjudicated labels

Suppose there are two tables for **predictions** and **final labels**:

```text
dq_pair_prediction(
    evaluation_id, pair_id, predicted_label
)
dq_pair_gold_label(
    evaluation_id, pair_id, gold_label
)

predicted_label ∈ {MATCH, NON_MATCH, REVIEW}
gold_label ∈ {MATCH, NON_MATCH, UNDECIDABLE}
```

Evaluate pairs that **have an adjudicated conclusion** and binary prediction:

```sql
WITH labeled AS (
    SELECT
        p.pair_id,
        p.predicted_label,
        g.gold_label
    FROM dq_pair_prediction AS p
    JOIN dq_pair_gold_label AS g
      ON g.evaluation_id = p.evaluation_id
     AND g.pair_id = p.pair_id
    WHERE p.evaluation_id = $1
      AND p.predicted_label IN ('MATCH','NON_MATCH')
      AND g.gold_label IN ('MATCH','NON_MATCH')
)
SELECT
    COUNT(*) FILTER (
        WHERE predicted_label = 'MATCH'
          AND gold_label = 'MATCH'
    ) AS tp,
    COUNT(*) FILTER (
        WHERE predicted_label = 'MATCH'
          AND gold_label = 'NON_MATCH'
    ) AS fp,
    COUNT(*) FILTER (
        WHERE predicted_label = 'NON_MATCH'
          AND gold_label = 'MATCH'
    ) AS fn,
    COUNT(*) FILTER (
        WHERE predicted_label = 'NON_MATCH'
          AND gold_label = 'NON_MATCH'
    ) AS tn,
    COUNT(*) AS assessed_binary_pairs
FROM labeled;
```

**Report separately** the counts of `REVIEW`, `UNDECIDABLE`, pairs lacking a gold label, and pairs skipped in blocking. Measuring only on pairs where the model is confident or that reviewers already accepted can **severely bias** metrics. Measure review coverage, inconclusive labels, and verify that gold labels adequately represent cohorts/sources.

In addition, always verify `(evaluation_id,pair_id)` is **unique** in both tables; a many-to-many JOIN can multiply statistics.

## 11. Risks When Moving from Match Pairs to Entity Clusters

A model returns **similar pairs**; however, entity resolution typically requires a set of **entity clusters**.

Suppose:

```text
A similar to B: MATCH
B similar to C: MATCH
A different from C: strong evidence they are two different people
```

If **connected components** are computed on the graph assuming every `MATCH` edge is certainly true, A, B, and C will be merged into one entity. That is a **transitive false merge**: one wrong edge can contaminate an entire group.

### 11.1. Constraints required before forming clusters

- Profiles must belong to an **allowed linking scope** (tenant, organization, entity type, processing purpose).
- Must not merge when a reliable **cannot-link constraint** exists, such as two identifiers verified by owners as two different people.
- A current source record should belong to **only one entity cluster per decision version**, unless a special model explicitly allows multiple labeled relationships.
- Clusters must check **within-group compatibility**, not just isolated edges; record decision provenance and confidence levels.
- **Do not treat email/phone distinctness as absolute**: one person can have multiple emails; multiple people can share one email.
- Large or abnormal clusters, or clusters with conflicting verified identifiers, must be routed to `REVIEW/BLOCK`.

### 11.2. Survivorship differs from entity matching

**Matching** decides which profiles may be the same entity. **Survivorship** selects which value appears in the canonical profile:

| Field | Source example | Survivorship rule requiring approval |
|---|---|---|
| Name | CRM: Nguyễn Văn An; APP: Nguyen Van An | Prefer verified name from authoritative source or keep multiple aliases |
| Phone | CRM old number; APP new number | Use effective time and verification status, not arbitrary largest timestamp |
| Address | ERP: billing address; APP: shipping address | Do not force two address types into one field |
| Birth date | Two conflicting sources | Hold conflict, adjudicate with evidence; do not pick by majority |

**Do not overwrite raw data.** The golden entity table must store **source lineage**, rule version, winning source per field, and decision history. When new evidence arrives, a merge decision may require a **split** and recomputation of downstream consumers.

## 12. Java 17+: Separating Key-Duplicate Checks from Pair Evaluation

The following Java example illustrates **two distinct operations**. First, counting duplicate source keys within a snapshot. Then, evaluating a **cross-source, same-tenant** pair using standardized attributes. The score serves **triage/review** only and never auto-merges.

```java
import java.time.LocalDate;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Pattern;

public final class DuplicateVsEntityMatch {
    private static final Pattern SIMPLE_E164 =
        Pattern.compile("\\+[1-9][0-9]{7,14}");

    public record Profile(
        String snapshot,
        String tenant,
        String source,
        String sourceCustomerId,
        String fullName,
        String phoneE164,
        LocalDate birthDate
    ) {}

    public record SourceKey(
        String snapshot,
        String tenant,
        String source,
        String sourceCustomerId
    ) {}

    public record DuplicateMetrics(
        int eligibleRows,
        int invalidKeyRows,
        int duplicateGroups,
        int duplicateExcessRows
    ) {}

    public enum PairStatus {
        NOT_ELIGIBLE, LOW_EVIDENCE, REVIEW, HIGH_CONFIDENCE_REVIEW
    }

    public record PairEvidence(
        PairStatus status,
        int score,
        boolean verifiedPhoneEquals,
        boolean normalizedNameEquals,
        boolean knownBirthDateEquals
    ) {}

    private static boolean blank(String s) {
        return s == null || s.isBlank();
    }

    public static DuplicateMetrics detectSourceDuplicates(
            List<Profile> rows) {
        if (rows == null)
            throw new IllegalArgumentException("Missing rows");

        Map<SourceKey, Integer> counts = new HashMap<>();
        int invalid = 0;
        for (Profile r : rows) {
            if (r == null || blank(r.snapshot())
                    || blank(r.tenant()) || blank(r.source())
                    || blank(r.sourceCustomerId())) {
                invalid++;
                continue;
            }
            SourceKey key = new SourceKey(
                r.snapshot(), r.tenant(), r.source(),
                r.sourceCustomerId()
            );
            counts.merge(key, 1, Integer::sum);
        }

        int groups = 0;
        int excess = 0;
        for (int count : counts.values()) {
            if (count > 1) {
                groups++;
                excess += count - 1;
            }
        }
        return new DuplicateMetrics(
            rows.size() - invalid, invalid, groups, excess
        );
    }

    // Demo: light standardization for COMPARISON purposes.
    // Does not strip Vietnamese diacritics or replace raw names.
    private static String normalizedName(String raw) {
        if (blank(raw)) return null;
        return raw.trim().replaceAll("\\s+", " ")
            .toLowerCase(Locale.ROOT);
    }

    private static boolean validPhone(String phone) {
        return phone != null
            && SIMPLE_E164.matcher(phone).matches();
    }

    public static PairEvidence compareForReview(
            Profile a, Profile b) {
        if (a == null || b == null || blank(a.tenant())
                || !a.tenant().equals(b.tenant())
                || blank(a.source()) || blank(b.source())
                || a.source().equals(b.source())
                || blank(a.sourceCustomerId())
                || blank(b.sourceCustomerId())) {
            return new PairEvidence(
                PairStatus.NOT_ELIGIBLE, 0, false, false, false
            );
        }

        boolean samePhone = validPhone(a.phoneE164())
            && validPhone(b.phoneE164())
            && a.phoneE164().equals(b.phoneE164());

        String nameA = normalizedName(a.fullName());
        String nameB = normalizedName(b.fullName());
        boolean sameName = nameA != null
            && nameA.equals(nameB);

        boolean sameDob = a.birthDate() != null
            && a.birthDate().equals(b.birthDate());

        // Illustrative score for queueing REVIEW, NOT a match
        // probability, must not auto-merge.
        int score = (samePhone ? 60 : 0)
                  + (sameName  ? 25 : 0)
                  + (sameDob   ? 15 : 0);

        PairStatus status = score >= 85
            ? PairStatus.HIGH_CONFIDENCE_REVIEW
            : score >= 60
              ? PairStatus.REVIEW
              : PairStatus.LOW_EVIDENCE;

        return new PairEvidence(
            status, score, samePhone, sameName, sameDob
        );
    }

    public static void main(String[] args) {
        Profile crm = new Profile(
            "S1", "T1", "CRM", "C-101",
            "Nguyễn Văn An", "+84901234567",
            LocalDate.of(1990, 5, 12)
        );
        Profile crmRetry = crm;
        Profile app = new Profile(
            "S1", "T1", "APP", "A-900",
            "Nguyễn Văn An", "+84901234567",
            LocalDate.of(1990, 5, 12)
        );
        Profile differentTenant = new Profile(
            "S1", "T2", "APP", "A-901",
            "Nguyễn Văn An", "+84901234567",
            LocalDate.of(1990, 5, 12)
        );

        System.out.println(detectSourceDuplicates(
            List.of(crm, crmRetry, app)
        ));
        // eligibleRows=3, duplicateGroups=1,
        // duplicateExcessRows=1

        System.out.println(compareForReview(crm, app));
        // HIGH_CONFIDENCE_REVIEW, score=100
        System.out.println(
            compareForReview(crm, differentTenant).status()
        );
        // NOT_ELIGIBLE: different tenant, do not auto-link
    }
}
```

**Conditions and limitations:**

- `SourceKey` includes **snapshot, tenant, source, and source ID**, so two profiles in CRM/APP are not treated as duplicates of each other. Duplicate source keys within a snapshot are only a **grain-level error signal**, not sufficient to decide which row to keep.
- `SIMPLE_E164` checks format only; it does not verify who owns the number or whether it is still active. The `samePhone` variable in the example compares **validator-checked values**, not legal proof of subscriber ownership.
- `normalizedName` only normalizes ASCII whitespace and letter case; production requires versioned Unicode normalization, alias/transliteration handling, and Vietnamese tests. The code does not strip diacritics to avoid equating two distinct names.
- The `60/25/15` weights are **arbitrarily chosen for illustration** and must not be deployed to production as a calibrated model; thresholds carry no probabilistic meaning.
- Two profiles from different sources/tenants or lacking features are not automatically `NON_MATCH` in the real world; `NOT_ELIGIBLE/LOW_EVIDENCE` indicates **insufficient evidence and policy prohibiting linking**.
- Before matching, source records must be verified unique, and in practice **effective dates, source reliability, conflicting identifiers, human review, auditing, and security gates** are also required.

## 13. Governing Match, Merge, and Split Decisions

### 13.1. Persist pair-level decisions

A simple audit design:

```text
dq_match_decision(
    decision_id,
    snapshot_id,
    tenant_id,
    left_source, left_source_id,
    right_source, right_source_id,
    decision,                 -- MATCH/NON_MATCH/REVIEW/UNDECIDABLE
    decision_method,          -- RULE/MODEL/HUMAN
    score, model_version, blocking_version,
    evidence_ref, reviewer_id,
    decided_at, supersedes_decision_id
)
```

Each pair requires a **canonical pair key independent of A/B direction**. With multiple blocking passes, pair `(A,B)` must be stored only once per evaluation/version. Do not concatenate key components using unescaped strings, which can collide; use structured/tuple types with explicit namespace boundaries.

Decisions must be **versioned**. When a new model/rule yields a different outcome, create a new decision or mark the old one `SUPERSEDED` with lineage; **never overwrite old audit records**.

### 13.2. Linking source records to a global entity ID

A mapping model may look like:

```text
entity_link_history(
    tenant_id,
    source_system,
    source_entity_id,
    global_entity_id,
    valid_from,
    valid_to,
    decision_id,
    link_status
)
```

Verify that within the same namespace, **a current source record does not simultaneously point to two global entity IDs** if the contract permits only one link. Changes due to merge/split require **non-overlapping validity ranges**, timestamps, and evidence.

**Global entity ID does not have to be derived from name/phone.** Issue a stable surrogate ID under governance policy. If two entities are merged, designate a representative ID or versioned alias; if split later, there must be a recovery procedure that preserves historical links.

### 13.3. Merge/split and downstream impact

When two customers A/B are wrongly linked:

- Revenue, credit limits, support histories, personal data, and marketing campaigns may be mixed.
- An access control system might let person A view person B's data if it trusts that the global ID represents the same person.
- ML training data may suffer **label leakage** or entity overlap between train and test splits.

Therefore, **false merges must be prioritized for investigation**. For sensitive consumers, automatic merging may have to be **BLOCKED**, publishing only `POSSIBLE_MATCH` pending verification. Upon splitting, link history must be reconstructed, facts restated, and downstream propagation inspected.

**Privacy and authorization** must be designed from the start: use only necessary and authorized attributes, avoid copying PII into logs, protect evidence refs, restrict cross-tenant matching, manage retention, and audit access to golden profiles. Simply hashing email/phone **does not guarantee safe anonymization** if values come from a small space, are easily guessed, or are shared improperly.

## 14. Quality Governance Metrics by Stage

### 14.1. Source dedup metrics

| Metric | Formula / Meaning |
|---|---|
| `invalid_source_key_rows` | Rows missing required source key fields per contract |
| `duplicate_source_key_groups` | Number of key groups with more than one row |
| `duplicate_excess_rows` | Sum of `occurrences-1` over duplicate groups |
| `conflicting_duplicate_groups` | Same-key groups with incompatible payloads |
| `dedup_accepted_rows` | Rows retained after dedup policy |
| `dedup_quarantine_rows` | Rows requiring handling rather than silent deletion |
| `source_to_accepted_key_mismatch` | Missing, extra, or multiplied keys |

### 14.2. Entity matching metrics

| Metric | Formula / Meaning |
|---|---|
| `candidate_pairs` | Number of pairs generated by blocking, unique by pair key |
| `candidate_reduction_ratio` | 1 − candidate pairs / eligible all-pairs |
| `blocking_recall` | True MATCH in candidate pool / true MATCH in validation set |
| `pair_precision` | `TP/(TP+FP)` on appropriately labeled dataset |
| `pair_recall` | `TP/(TP+FN)` within the stated evaluation scope |
| `end_to_end_recall` | Detected true MATCH / total true MATCH per gold set |
| `false_merge_count` | Distinct-entity pairs/clusters wrongly merged |
| `missed_link_count` | True links missed |
| `review_pending_pairs` | Pairs with insufficient evidence or awaiting adjudication |
| `undecidable_pairs` | Reviewed pairs lacking conclusive evidence |
| `conflicted_clusters` | Groups violating cannot-link constraints or having conflicting verified attributes |
| `entity_count_change` | Change in entity count after merge/split; must be explainable |
| `merge_reversal_count` | Number of merge decisions that had to be reverted, by time and source |

Do not sum `candidate_pairs` and `duplicate_excess_rows` into a single combined rate: the two figures belong to **two different units of observation**. One data row can participate in many candidate pairs, and dropping a pair may not reduce the number of stored rows.

### 14.3. Illustrative quality gates

| Context | Gate | Decision |
|---|---|---|
| Payment fact ingestion | Unique event key, no payload conflict, monetary reconciliation | **BLOCK/quarantine** if unresolved |
| Building golden customer | Links do not violate tenant/cannot-link, strong supporting evidence | **REVIEW/BLOCK** auto-merge when risk is high |
| Exploratory analytics dashboard | May retain unmerged `POSSIBLE_MATCH` pairs | **WARN** and disclose coverage/uncertainty |
| Deploying new model/rule | Golden tests, blocking recall, and false merges do not degrade past approved thresholds | **Shadow run** prior to release |
| Cluster false-merge incident | Affected customer set isolated and split/restate plan in place | **BLOCK** sensitive consumers, remediate and notify per policy |

Thresholds must be approved by **business owners and consumers**; there is no single "standard" precision/recall threshold for every problem. In domains with security or financial consequences, **one critical false merge** can outweigh many correctly matched pairs.

## 15. Quality Control, Monitoring, and Incident Lifecycle

A reliable entity matching pipeline should have the following stages:

1. **Source profiling:** row count, missing IDs, missing phone/email, name length, tenant/source distribution, source version, and update frequency.
2. **Pre-matching dedup:** check composite keys, retry/idempotency, payload conflicts; preserve raw and quarantine. Avoid having one doubly ingested profile multiply candidate pairs.
3. **Versioned blocking:** track pair counts, pair inclusion reasons, candidate/no-candidate ratio, and cohort coverage.
4. **Evidence evaluation:** record permitted feature values, quality/validity, model version, score, and veto constraints.
5. **Review/adjudication:** independent evaluation process for high-risk pairs, labels `MATCH/NON_MATCH/UNDECIDABLE`, and auditable evidence.
6. **Entity clustering:** check cluster-wide consistency, source-link uniqueness, cannot-link constraints, and abnormal cluster-size limits.
7. **Survivorship and publication:** retain raw, record field-level lineage, publish golden IDs by snapshot, check permissions and purpose of use.
8. **End-to-end reconciliation:** do not lose source records, do not multiply revenue, do not auto-merge facts; distinguish entity count reduction due to valid merges from dropped rows.
9. **Drift monitoring:** precision/recall by cohort, false merges, score distribution, blocking size shifts after deployment, split/reversal frequency.
10. **Remediation/recovery:** upon detecting a false merge, freeze affected results, issue a versioned split decision, restate downstream, and re-verify.

For example, after a release, `matched_pairs` rises 30% and golden entities drop 20%. This may reflect genuinely better recognition, or **widespread false merging**. Do not treat a higher merge count as a success KPI. Inspect evidence, error rates, and impacts across source/tenant cohorts.

When using `source_updated_at` and record history, avoid applying new matching rules to old snapshots and publishing historical changes **without an audit trail**. Changing an identity decision may require consumers to recompute reports, or even re-check access permissions.

## 16. Practice Exercises with Answers

### 16.1. Exercise A — Distinguishing problem types

A customer snapshot contains the following rows:

| Row | Tenant | Source | Source ID | Name | Phone |
|---|---|---|---|---|---|
| A | T1 | CRM | C-1 | Trần Thị Mai | `+84911111111` |
| B | T1 | CRM | C-1 | Trần Thị Mai | `+84911111111` |
| C | T1 | APP | A-8 | Trần Thị Mai | `+84911111111` |
| D | T1 | APP | A-9 | Trần Thị Mai | `+84922222222` |
| E | T2 | CRM | C-1 | Trần Thị Mai | `+84911111111` |

Assume one current row per `(snapshot,tenant,source,source_id)`. Answer:

1. Which pair is a **source key duplicate**? How many duplicate groups and excess rows are there?
2. Which pair is a **cross-source entity matching candidate**?
3. Should D be auto-merged with A just because they share a name? Should E be auto-merged with A because everything matches except tenant?
4. If B has a different cumulative amount than A, can `DISTINCT` be used to keep an arbitrary row?
5. After linking A and C, must C be deleted from the raw table?

**Answer A:**

1. **A/B** share the same tenant, source, and source ID within one snapshot → **1 duplicate group**, **1 excess row**. Payload/retry events must be inspected before dropping.
2. **A/C** is a stronger cross-source candidate because phone and name match in T1; still requires verification per policy. D may also be considered in a name pass + other evidence, not auto-matched.
3. **No**, do not auto-merge D with A: names may belong to different people or numbers may have changed, requiring additional evidence. **Do not** merge across tenants T2 and T1 unless policy permits.
4. **No.** Same key with conflicting values must be resolved using source version/evidence, not by picking an arbitrary record.
5. **No.** Preserve raw A and C with source lineage; global entity ID is a **linking layer**, not a reason to delete original records.

### 16.2. Exercise B — Confusion matrix and blocking

In a validation set, there are **120 true MATCH pairs**. Blocking generates **100** of them and **1,000 labeled candidate pairs** in total, consisting of 100 MATCH and 900 NON_MATCH. The classifier predicts MATCH for 90 pairs: 72 correct and 18 incorrect. In the candidate pool, the remaining 28 true MATCH pairs are predicted NON_MATCH.

Tasks:

1. Compute `TP, FP, FN, TN` in the candidate pool.
2. Compute precision, recall, and F1 **of the classifier on the candidate pool**.
3. Compute blocking recall and end-to-end recall.
4. State the risk if the team only reports 72% recall without inspecting blocking.
5. In a financial system, why can precision and false merges matter more than the number of linked pairs?

**Answer B:**

```text
TP = 72
FP = 18
FN (candidate pool) = 28
TN = 900 - 18 = 882

Precision = 72/(72+18) = 80%
Classifier recall = 72/(72+28) = 72%
F1 ≈ 75.79%

Blocking recall = 100/120 ≈ 83.33%
End-to-end recall = 72/120 = 60%

Missed in candidate pool = 28
Missed in blocking       = 20
Missed end-to-end        = 48
```

Without measuring blocking, the team easily **overestimates** its ability to find all true entity pairs. In sensitive domains, wrong merges can mix financial data and access rights; false merges must be capped, independently verified, and backed by split/rollback capability.

### 16.3. Exercise C — Designing a safe pipeline

Suppose CRM has 500,000 profiles and APP has 700,000 profiles. An experimental strategy produces 200,000 candidate pairs by phone. After deployment, candidate pairs triple while source record counts remain unchanged.

Propose investigation steps:

1. Check source key duplicates before and after deployment, accepted row counts, and payload conflicts.
2. Check changes in phone normalizer, missing numbers, dummy numbers, shared numbers, and blocking rule version.
3. Measure the distribution of **candidates per phone/record**, detecting popular numbers generating many pairs.
4. Confirm `candidate pair key` deduplicates pairs across multiple blocking passes and does not emit the same pair in reversed order.
5. Measure false merges/recall on a validation sample by source and risk cohort; do not treat more candidates as progress.
6. Verify no cross-tenant linking, no unauthorized expansion of PII usage purpose, and no release of unapproved global IDs.
7. If errors may impact consumers, use a **shadow run**, block auto-merge, open an incident, and roll back to the previous rule version; preserve full audit trails.

**Exercise takeaway:** A matching strategy is only good when it **finds true links and avoids false links at an acceptable cost**, not when it generates more pairs.

## 17. Key Takeaways

**Duplicate-record detection** focuses on **a repeated record/event/version within a defined key and grain**; the primary solutions are key validation, payload verification, idempotency, and source → accepted → fact reconciliation. **Entity matching** focuses on **multiple differently keyed profiles that may refer to the same real-world entity**; it requires blocking, attribute evidence, pair evaluation, precision/recall, review, clustering, survivorship, auditing, and merge/split mechanisms. Do not use `DISTINCT` to replace entity resolution, do not treat matching name/phone as sufficient proof to merge, and do not overlook false merges just because overall accuracy looks high. Only by **defining grain clearly, controlling errors at every step, and preserving decision provenance** can a pipeline use linked data reliably.
