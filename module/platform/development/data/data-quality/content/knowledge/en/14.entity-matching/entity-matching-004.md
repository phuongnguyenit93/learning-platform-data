# Fuzzy Matching for Names and Text Strings

> **Chapter:** Entity Matching  
> **Module:** DATA_QUALITY  
> **Objective:** Understand the nature of **fuzzy matching** for names and text strings, distinguish **textual similarity** from **same entity**, standardize Vietnamese properly in context, generate candidates via *blocking*, compute similarity via edit distance / trigrams / tokens, evaluate false positives and false negatives, store reconciliation evidence, and build safe, monitorable PostgreSQL / Java 17 workflows.

## 1. Similar Names Do Not Mean Two Records Are One

A company gathers its supplier catalog from procurement, warehouse, and accounting systems:

| Source | Record ID | Display Name | Region | Notes |
| --- | --- | --- | --- | --- |
| PROCUREMENT | `P001` | Công ty Gió Mới | HN | Supplier record. |
| FINANCE | `F801` | Cong ty Gio Moi | HN | May differ only in Vietnamese diacritics. |
| WAREHOUSE | `W909` | Cty Gió Mới | HN | May be an abbreviation. |
| FINANCE | `F802` | Công ty Gió Mới Foods | HN | May be a **different** legal entity. |
| PROCUREMENT | `P002` | Công ty An Bình | HCM | Fairly common name. |
| FINANCE | `F803` | Công ty An Bình | HN | Same name, yet **not proven** to be the same legal entity. |

If only exact string comparison `name_a = name_b` is used, pair `P001/F801` fails to match even though it likely refers to the same party. If a rule says "similar name means merge," `P001/F802` or `P002/F803` could **wrongly merge** two distinct suppliers.

The goal of fuzzy matching is not always to return an immediate *yes/no* answer. It helps **find and rank pairs requiring verification**, reduces manual review volume, and supplies data for establishing identity verification rules.

**Foundational principles:**

- `string_similarity` answers **how visually or textually alike two strings look**.
- `entity_match` answers **whether two records describe the same entity under business definitions**.
- `duplicate_record` answers **whether a dataset stores repeated copies of the same entity beyond permitted cardinality**.

These three questions are related yet **not equivalent**. One legal entity can have multiple valid trade names; two legal entities can also share the same display name.

## 2. Define Object, Grain, and Identity Standards First

Matching "entities" must begin from the **entity definition**. Examples:

- **Legal entity:** a business distinguished by a trusted registration identifier within its jurisdiction.
- **Branch:** an operating site or facility; one legal entity may have multiple branches.
- **Supplier account in a system:** a purchasing relationship with the company; sometimes one legal entity has **multiple valid supplier accounts**.
- **Product:** an item or SKU variant; two similar names differing in volume or dimensions may be two distinct SKUs.
- **Address:** a location or delivery unit; different spellings require component standardization without automatically proving the same delivery point.

### 2.1. Why does grain change the conclusion?

Two rows with the same legal entity name may be **duplicates** if `legal_entities_current` specifies one row per legal entity. Yet those same two rows may **both be valid** in `supplier_accounts` when one legal entity holds two accounts across two contracts or branches.

Before writing rules, answer:

| Question | Decision example |
| --- | --- |
| What does **one row** represent? | Legal entity, branch, supplier account, or product variant? |
| What defines **the same entity**? | Same valid registration identifier or same physical site? |
| Within what **scope** is matching permitted? | Tenant, jurisdiction, source system, entity type. |
| Which fields are **most trustworthy**? | Verified registration code, source ID, name, region, category. |
| Which fields are **signals only**? | Abbreviations, diacritic-folded names, fuzzy name match, nearby geo-location. |
| Can one entity have **multiple valid records**? | Yes, in rename histories, accounts, or multi-branch records. |
| What is the **impact of a false merge**? | Mixing payables/contracts of two legal entities, losing audit history. |

**A pair with 99% name similarity may still be prohibited from merging** if verified legal identifiers differ, entity types differ, or scope rules are violated.

### 2.2. Pair matching differs from building consolidated profiles

Systems typically have two phases:

1. **Pair matching:** evaluate record pair A–B, collecting similarity scores, evidence, and decisions.
2. **Entity resolution:** assemble verified pairs into entity clusters, choose reference records, and manage versions/relationships.

Do not automatically rewrite `record_id`, alter foreign keys, or delete source records in Phase 1. Consolidation requires an owner, conflict controls, and undo capability.

## 3. Types of Variation in Names and Text Strings

| Variation | Example | Handling risk |
| --- | --- | --- |
| **Letter case** | `Gió Mới` / `GIÓ MỚI` | Usually standardizable, but align locale/policy. |
| **Vietnamese diacritics** | `Gió Mới` / `Gio Moi` | Stripping diacritics aids candidate retrieval, yet makes distinct names collide. |
| **Unicode** | Precomposed vs base character + combining mark. | Direct byte comparisons differ despite identical rendering. |
| **Whitespace** | `Công  ty Gió Mới` / `Công ty Gió Mới` | Collapse whitespace; avoid mutating format-sensitive IDs. |
| **Abbreviations** | `Công ty` / `Cty` | Mappings must be versioned; abbreviations can be ambiguous. |
| **Punctuation** | `Gió-Mới` / `Gió Mới` | Removing punctuation may strip meaning from brand names. |
| **Word reordering** | `Kho An Bình Bắc` / `An Bình Kho Bắc` | Token-based matching tolerates order better than edit distance; can cause false positives. |
| **Typos** | `Gió Mới` / `Gió Mói` | Edit distance spots minor character differences; insufficient to confirm identity. |
| **Old/new names** | `Gió Mới` / `Gió Mới Việt Nam` | Requires rename history, effective intervals, and evidence. |
| **Same name across organizations** | Two distinct `An Bình` companies. | 100% similarity can still be two entities. |

Especially for Vietnamese, stripping diacritics lowers string distinctiveness; `Đ` and `D` are not the same letter. A system may **fold diacritics for candidate search**, yet preserve the original and **re-compare verified fields** before deciding to merge.

## 4. Text Standardization: Creating Signals, Not Rewriting Facts

A name standardization pipeline may include:

1. **Preserve raw:** keep original string, encoding, and source; never overwrite.
2. **Unicode normalization:** choose `NFC` or `NFKC` per contract and test on real data. `NFKC` may merge compatibility characters that carry distinct meaning.
3. **Policy-driven lowercasing:** e.g., `Locale.ROOT` for stable technical processing; evaluate other locales separately.
4. **Whitespace normalization:** collapse multiple spaces, trim ends and Unicode separators.
5. **Controlled punctuation normalization:** only when punctuation is not an identifying element of names in the dataset.
6. **Approved alias expansion:** `CTY` → `CÔNG TY` in supplier context when mapping has evidence.
7. **Build a separate diacritic-folded form:** for search/blocking, **never replacing the canonical name used as final evidence**.
8. **Store `normalization_version` and variants** to reproduce scores.

### 4.1. Three columns with distinct purposes

| Column | Example | Role |
| --- | --- | --- |
| `raw_name` | `"  Công  ty Gió-Mới  "` | Raw data, auditing, and reference display. |
| `name_normalized` | `"công ty gió mới"` | Preserves diacritics, standardized whitespace and punctuation per policy. |
| `name_folded` | `"cong ty gio moi"` | Diacritic-folded form for candidate generation; lower discriminative power. |

Two rows sharing `name_folded` **are not guaranteed to be the same entity**, especially when legal ID, country, owner, or entity type differ.

### 4.2. When should fuzzy normalization NOT be used?

- **Transaction codes, identifiers:** `INV001` and `INV002` differ by one character yet are two distinct invoices.
- **Product/SKU codes:** `500ML` and `500G` have different dimensions/units; never drop distinguishing characters.
- **Postal codes or house numbers:** changing one digit alters location.
- **Verified business registration IDs:** match **exactly** within scope; never infer approximately from edit distance.
- **Sensitive data:** using names, contact numbers, addresses, or personal data requires proper purpose and access rights; do not dump raw data broadly into evaluation logs.

**Important rule:** Classify fields into **candidate-generation fields** vs. **identity-confirming fields**. Some fields allow exact match only or must not be used for identification.

### 4.3. Unicode and reproducibility

A sequence `ế` can be encoded as composed or decomposed. Character-counting algorithms must behave consistently; in Java, `String.length()` counts **UTF-16 code units**, not user-perceived characters. Java `codePoints()` handles Unicode code points, though one displayed grapheme may still span multiple code points. Normalization reduces variation without eliminating all complex grapheme cases.

For Vietnamese, when stripping diacritics via Unicode decomposition, **`đ` does not automatically become `d`**; an explicit mapping step is required if desired. Never implement diacritic folding differently in environment A versus environment B and expect consistent similarity scores.

## 5. Measure 1: Levenshtein Edit Distance

**Levenshtein distance** is the minimum number of **single-character insertions, deletions, or substitutions** required to transform string A into B, each costing 1 in the basic version.

```text
A = "gio moi"
B = "gio mai"

Replace 'o' in "moi" with 'a' -> edit_distance = 1
Length of each string = 7 code points
```

To convert distance into a preliminary comparable score:

```text
name_similarity =
    1 - levenshtein_distance(a,b) / MAX(length(a),length(b))

"gio moi" vs "gio mai":
    score = 1 - 1 / 7 ≈ 0.8571
```

Values range from **0 to 1** when distance and length follow consistent rules. Both strings empty must be handled explicitly (never return `PASS` match simply because both lack names).

### 5.1. Strengths

- Easy to explain: minimum edit operations separating strings.
- Well suited for typos, a few missing/extra characters, and relatively short strings.
- Useful as a suggestion rule once a small candidate pool is selected.

### 5.2. Limitations

- Semantically blind: `O100` and `O101` look textually close yet are different orders.
- Word reordering yields high edit distance even for the same name.
- Vietnamese diacritics and Unicode inflate distance if unnormalized.
- Very short strings easily score high from a single shared character, causing false positives.
- Basic Levenshtein does not count **transposing two adjacent characters** as a single operation; Damerau–Levenshtein defines that differently.
- Computing across all pairs in large datasets is expensive: each pair typically takes roughly `O(m*n)` time depending on algorithm and lengths `m,n`.

A score of `0.86` **is not an 86% probability of being the same entity**. Without calibration on ground-truth labels, it is merely a similarity function.

## 6. Measure 2: N-grams and Trigram Similarity

**N-grams** split a string into contiguous slices of `n` characters/tokens. With `n=3`, slices are called **trigrams**. Two names sharing many text fragments tend to score higher.

Simple illustrative example without padding:

```text
"giomoi" -> "gio", "iom", "omo", "moi"
"giomai" -> "gio", "iom", "oma", "mai"

Shared trigrams: "gio", "iom"
```

Scoring can use **Jaccard** on the trigram sets:

```text
Jaccard(A,B) = |trigrams(A) ∩ trigrams(B)|
               / |trigrams(A) ∪ trigrams(B)|

For the example above: 2 / 6 ≈ 0.3333
```

This is a **lesson-defined Jaccard**, **not identical** to the `similarity()` formula of PostgreSQL's `pg_trgm` extension. `pg_trgm` uses its own trigram construction and word-boundary padding rules, so its scores will not necessarily match `0.3333` above.

### 6.1. When are trigrams useful?

- Fast retrieval of similar names in large catalogs.
- Tolerant of minor typos and added/omitted characters.
- Pairs well with PostgreSQL `pg_trgm` **GIN/GiST indexes** to speed up candidate queries.

### 6.2. When do trigrams easily mislead?

- Very short names like `An`, `Án`, `A1`: few trigrams, unstable scores.
- Two names sharing common prefixes like `CÔNG TY`, `NHÀ MÁY`, `CỬA HÀNG` may look similar because of boilerplate words rather than identity.
- Special characters, punctuation, and accented Vietnamese may behave inconsistently if sources store them differently.
- Running trigrams solely on `name_folded` erases diacritic distinctions and can increase false positives.

Calibrate thresholds specifically by name type, length, source, and data quality; **no 0.8 or 0.9 threshold fits every dataset**.

## 7. Measure 3: Token Similarity, Word Order, and Semantics

For multi-word names, tokenize and compare token sets:

```text
A = "cong ty gio moi"
B = "cty gio moi"

tokens(A) = {cong, ty, gio, moi}
tokens(B) = {cty, gio, moi}

intersection = {gio, moi} -> 2 tokens
union = {cong, ty, cty, gio, moi} -> 5 tokens
token_jaccard = 2 / 5 = 0.40
```

With an approved alias `cty -> cong ty`, B becomes `cong ty gio moi` and token similarity increases. **Do not infer aliases on the fly from the two rows being checked**, as that creates circular self-confirmation without evidence.

### 7.1. Token-set and token-sort

- **Token-set similarity:** handles shared words in differing order; sets ignore duplicate occurrences.
- **Token-sort similarity:** sorts standardized tokens before string comparison; reduces sensitivity to word reordering.
- **Weighted tokens:** downweight frequent words like `công ty` and emphasize distinctive words; must be learned/designed on real data rather than blindly stripping all legal suffixes.
- **Jaro/Winkler:** suited for some short names and typos; Winkler boosts shared prefixes, which can raise false positives among names sharing boilerplate prefixes.

`Công ty An Bình Logistics` shares many tokens with `Công ty An Bình` yet may be a **different legal entity**. Even high token-set similarity only produces **candidates**.

### 7.2. Semantic models and embeddings

Embeddings can find semantically close names despite textual differences. However, embedding distance **is not proof of same legal entity, same SKU, or same address**. For names and sensitive data, enforce privacy policies and control where data is sent to model services.

Traditional fuzzy name matching is usually most effective when **combining multiple explainable signals**, contextual data, and verification workflows; never treat a high score from a black-box model as truth.

## 8. Do Not Compare All Pairs: Candidate Generation and Blocking

Given `N` records, the number of unordered pairs is:

```text
pairs = N * (N - 1) / 2

N = 100,000 -> 4,999,950,000 pairs
```

Computing Levenshtein across nearly **5 billion pairs** is generally impractical. Systems therefore generate **candidate pairs** first:

1. **Blocking on reliable/relatively stable conditions:** same country, entity type, jurisdiction, tenant, or product group.
2. **Canopy/phonetic/trigram retrieval:** find close-name groups via inverted index or ANN depending on solution.
3. **Select top-K candidates** per record to bound scoring work.
4. **Multi-signal scoring** on each candidate pair.
5. **Review/verification** with independent evidence prior to linking identities.

### 8.1. Blocking cuts cost but can miss matches

For example, a `region_code` key shrinks pair counts but will **miss** a supplier that moved headquarters from HN to HCM or whose region was misentered. Therefore:

- Do not use overly rigid blocking when addresses/names can change.
- Support **multiple candidate-generation paths**: same region **or** same verified registration ID, or very close names source-wide in a bounded fallback set.
- Track **candidate recall**: among truly matching pairs, how many entered the candidate list?
- Isolate records **lacking names or missing regions**; never declare `NO_MATCH` if they were never compared.
- Bound pairs/CPU, log cost and coverage, and detect oversized blocks caused by common names.

### 8.2. Why does top-K not replace verification?

If a record has 30 very similar names because of a shared retail chain brand, keeping only top-1 can pick the wrong branch. Sometimes **many-to-one relationships are real** (one legal entity owns multiple accounts); sometimes rules require **one-to-one** (picking one legal entity ID per source). Cardinality must be part of the contract.

## 9. From Similarity Scores to Evidence-Backed Decisions

A simple scoring model to **prioritize review**, not to be used as a probability:

```text
candidate_score =
    0.70 * normalized_name_similarity
  + 0.20 * region_agreement
  + 0.10 * category_agreement
```

Example with `name_similarity = 0.88`, same region/same category:

```text
score = 0.70 * 0.88 + 0.20 * 1 + 0.10 * 1
      = 0.616 + 0.20 + 0.10
      = 0.916
```

These are **illustrative teaching weights**, not a calibrated model. If region/category is missing, do not silently set it to 0 and conclude different entities; apply an `UNKNOWN` policy, assess metadata quality, and use purpose-built formulas.

### 9.1. Hard constraints and soft signals

| Signal | Justified usage |
| --- | --- |
| Two **verified** legal identifiers match within same registry and entity type | Strong evidence; may confirm match if contract permits and no scope/version conflict exists. |
| Two verified legal identifiers **differ** under a one-ID-per-legal-entity policy | Strong evidence against merging two legal entities, despite identical names. |
| Very high name similarity | Prioritize for review; **does not automatically prove same entity**. |
| Same region, same industry category, same display address | Increases priority, though multiple branches/businesses can share an address. |
| Missing identifier, missing name, or reference source not ready | Hold as unverifiable; do not force `NO_MATCH`. |
| Registration ID from an unverified registry version/scope | Do not treat as authoritative ID. |

If the matching target is **branch**, two records sharing a legal entity ID may only prove the same **parent legal entity**, not the same **branch**. Entity definition always precedes logic.

### 9.2. Two result layers that must not be mixed

**Candidate/identity decision layer**:

| Label | Meaning |
| --- | --- |
| `CANDIDATE` | Close enough to enter the verification queue. |
| `REVIEW_REQUIRED` | Needs human/authoritative source adjudication. |
| `CONFIRMED_SAME_ENTITY` | Evidence of same entity within grain and scope. |
| `CONFIRMED_DIFFERENT_ENTITY` | Evidence of two distinct entities. |
| `INSUFFICIENT_EVIDENCE` | Lacks data/context to decide. |
| `NOT_RETRIEVED` | Pair was not in the examined candidate set; **does not mean** different entities. |

**Rule-level data-quality outcome layer**:

| Example rule | `PASS` | `FAIL` | `INSUFFICIENT_DATA` |
| --- | --- | --- | --- |
| `ONE_ACTIVE_RECORD_PER_LEGAL_ENTITY` | Legal entity has one active record per policy. | Two active records verified as the same legal entity where duplicates are prohibited. | Identity unverified / candidates insufficiently reviewed. |
| `ENTITY_LINK_REFERENCE_EXISTS` | Link points to a canonical entity existing at the proper version. | Link points to a non-existent entity after reference finalized. | Reference not yet ready. |
| `MATCH_EVIDENCE_REQUIRED` | Stored link has evidence per policy. | Link is active yet lacks required verified evidence. | Evidence pending or readiness lacking. |

A candidate confirmed by a reviewer as **different entities** is **not** a DQ error by itself. A name-similar candidate must also **not automatically turn into a uniqueness `FAIL`** before verifying proper grain.

## 10. PostgreSQL: Profiling Names and Building Columns for Matching

Examples use PostgreSQL on a learning dataset:

```text
supplier_records(
    run_id text,
    tenant_id text,
    source_system text,
    record_id text,
    display_name text,
    name_normalized text,
    name_folded text,
    region_code text,
    supplier_category text,
    verified_registry_id text,
    registry_id_is_verified boolean,
    is_active boolean
)
```

**Assumptions:** `(run_id,tenant_id,source_system,record_id)` is the unique key of the snapshot; `name_normalized` and `name_folded` are produced by ETL under a **fixed `normalization_version`**; `region_code` and `supplier_category` are standardized. To keep the example concise, `normalization_version` is omitted from the schema above, yet **production must store it** in metadata/result columns.

### 10.1. Profiling issues causing match failures

```sql
SELECT
    tenant_id,
    source_system,
    COUNT(*) AS received_rows,
    COUNT(*) FILTER (
        WHERE display_name IS NULL OR BTRIM(display_name) = ''
    ) AS missing_display_name_rows,
    COUNT(*) FILTER (
        WHERE name_folded IS NULL OR BTRIM(name_folded) = ''
    ) AS missing_normalized_name_rows,
    COUNT(*) FILTER (
        WHERE region_code IS NULL OR BTRIM(region_code) = ''
    ) AS missing_region_rows,
    COUNT(*) FILTER (
        WHERE registry_id_is_verified IS TRUE
          AND verified_registry_id IS NOT NULL
    ) AS verified_id_rows,
    COUNT(DISTINCT name_folded) AS distinct_known_folded_names
FROM supplier_records
WHERE run_id = :run_id
GROUP BY tenant_id, source_system
ORDER BY tenant_id, source_system;
```

`COUNT(DISTINCT name_folded)` **ignores `NULL`**, so missingness must be reported separately. A low `distinct_known_folded_names` merely indicates many folded names collide, **not duplicate entities**. If a source/batch drops all records, group profiling on this table will not spot the missing source; an input manifest and expected counts/keys are required.

### 10.2. Groups sharing folded names are candidates only

```sql
SELECT
    tenant_id,
    name_folded,
    COUNT(*) AS record_rows,
    COUNT(DISTINCT source_system) AS sources_seen
FROM supplier_records
WHERE run_id = :run_id
  AND name_folded IS NOT NULL
  AND BTRIM(name_folded) <> ''
GROUP BY tenant_id, name_folded
HAVING COUNT(*) > 1
ORDER BY record_rows DESC, tenant_id, name_folded;
```

Results may include two records of **one legal entity**, or **two legal entities sharing a name**. Join back to ID lists and evidence; never run `DISTINCT` and consider duplicates fixed.

## 11. PostgreSQL: `pg_trgm` for Finding Similar Candidates

PostgreSQL provides the `pg_trgm` extension offering `similarity(text,text)`, the `%` operator, and index operators to find similar names.

### 11.1. Preparing an index for candidates

```sql
-- Execute only in environments permitting extension/index creation.
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX idx_supplier_name_folded_trgm
ON supplier_records
USING gin (name_folded gin_trgm_ops);
```

A trigram index on an **ETL-standardized column** avoids relying on the immutability of a configuration-dependent `unaccent(...)` expression. If using PostgreSQL `unaccent` to fold diacritics, check extension permissions, dictionary, version, and the letter `đ`. **Do not assume `lower(unaccent(display_name))` can safely form an immutable expression index** in every environment; materialize `name_folded` via a versioned transform and index that column.

The index can assist candidate queries, yet PostgreSQL's planner also weighs selectivity, predicates, and row counts. Benchmark on representative data rather than assuming every JOIN will use the GIN index.

### 11.2. Setting thresholds for the similarity operator

```sql
-- Example threshold illustrating candidate retrieval, not a threshold
-- proving same entity. Session-scoped configuration.
SET pg_trgm.similarity_threshold = 0.35;

SELECT
    similarity('cong ty gio moi', 'cty gio moi') AS name_score,
    similarity('cong ty an binh', 'cong ty an binh logistics')
        AS similar_but_maybe_different_score;
```

`similarity()` returns a technical score (typically 0–1), **not a match probability**. `%` evaluates against the session's `pg_trgm.similarity_threshold`; in production govern thresholds by version and keep configurations consistent across workers.

### 11.3. Generating cross-source candidates within the same tenant/region

```sql
WITH candidate_pairs AS (
    SELECT
        a.tenant_id,
        a.source_system AS left_source,
        a.record_id AS left_record_id,
        a.display_name AS left_display_name,
        b.source_system AS right_source,
        b.record_id AS right_record_id,
        b.display_name AS right_display_name,
        a.region_code,
        similarity(a.name_folded, b.name_folded) AS name_score,
        a.verified_registry_id AS left_registry_id,
        b.verified_registry_id AS right_registry_id,
        a.registry_id_is_verified AS left_id_verified,
        b.registry_id_is_verified AS right_id_verified
    FROM supplier_records AS a
    JOIN supplier_records AS b
      ON b.run_id = a.run_id
     AND b.tenant_id = a.tenant_id
     AND b.source_system > a.source_system
     AND b.region_code = a.region_code
     AND b.name_folded % a.name_folded
    WHERE a.run_id = :run_id
      AND a.is_active IS TRUE
      AND b.is_active IS TRUE
      AND a.name_folded IS NOT NULL
      AND BTRIM(a.name_folded) <> ''
      AND b.name_folded IS NOT NULL
      AND BTRIM(b.name_folded) <> ''
      AND a.region_code IS NOT NULL
)
SELECT *
FROM candidate_pairs
ORDER BY name_score DESC, tenant_id, left_source, left_record_id;
```

**Important explanations:**

- `b.source_system > a.source_system` emits **one direction of cross-source pairs**, avoiding symmetric A–B/B–A duplicates. It **does not check duplicates within the same source**; add another pass if the contract requires it.
- `b.region_code = a.region_code` is **illustrative blocking**. It can miss suppliers that moved regions or have erroneous/missing region data. Measure blocking recall and design supplementary candidate paths.
- `%` retrieves candidates by threshold, **never proving** same legal entity. Pass `left/right` IDs along with evidence attributes to reviewers.
- Missing folded names must be counted in `NOT_SCORED`/coverage metrics, **not treated as no-match**.
- If a tenant has many sources, candidate counts can explode. Filter source/scope per schedule, monitor cost, cap top-K, and manage indexes/partitions.
- `name_folded` must be regenerated consistently whenever `normalization_version` changes; never mix old and new standards across sources without tracking.

### 11.4. Keeping at most K candidates per record

```sql
WITH candidate_pairs AS (
    -- Same pair-generation logic as 11.3, with at least:
    -- tenant_id, left_source, left_record_id,
    -- right_source, right_record_id, name_score.
    SELECT *
    FROM dq_candidate_pairs
    WHERE run_id = :run_id
),
ranked AS (
    SELECT
        c.*,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, left_source, left_record_id
            ORDER BY
                name_score DESC,
                right_source,
                right_record_id
        ) AS candidate_rank
    FROM candidate_pairs AS c
)
SELECT *
FROM ranked
WHERE candidate_rank <= 5
ORDER BY tenant_id, left_source, left_record_id, candidate_rank;
```

`dq_candidate_pairs` here is an **illustrative intermediate result table** populated from Section 11.3 with `run_id` and a unique pair key. Do not run the statement assuming the table already exists. `K=5` is an **example budget**; shrinking K can drop a true match ranked 6th, raising end-to-end FNs.

### 11.5. Blocking merges when verified identifiers conflict

Assuming `dq_candidate_pairs` contains data **from two independently verified registry IDs sharing the same legal-entity identification scope**:

```sql
SELECT
    tenant_id,
    left_source,
    left_record_id,
    right_source,
    right_record_id,
    name_score,
    CASE
        WHEN left_id_verified IS TRUE
         AND right_id_verified IS TRUE
         AND left_registry_id IS NOT NULL
         AND right_registry_id IS NOT NULL
         AND left_registry_id <> right_registry_id
            THEN 'BLOCKED_BY_VERIFIED_ID_CONFLICT'
        WHEN left_id_verified IS TRUE
         AND right_id_verified IS TRUE
         AND left_registry_id IS NOT NULL
         AND left_registry_id = right_registry_id
            THEN 'CONFIRMED_BY_VERIFIED_ID'
        WHEN name_score >= 0.85
            THEN 'REVIEW_REQUIRED'
        ELSE 'LOW_PRIORITY_CANDIDATE'
    END AS match_decision_proposal
FROM dq_candidate_pairs
WHERE run_id = :run_id;
```

**This is a proposal only:** `CONFIRMED_BY_VERIFIED_ID` may stand as a final conclusion **only when registry IDs are truly authoritative for this entity grain**, with matching code sets and legal scope rather than self-entered IDs; otherwise, emit `REVIEW_REQUIRED`. `LOW_PRIORITY_CANDIDATE` **does not prove different entities**. Tuning `0.85` requires calibration, not merely reducing alert counts.

## 12. Java 17: Unicode Normalization and Code-Point Levenshtein

The snippet below evaluates **two legal-entity names** and returns a proposal; **it does not auto-merge by name**. Runs on Java 17 with no external libraries.

```java
import java.text.Normalizer;
import java.util.Locale;
import java.util.Objects;

public final class VietnameseEntityNameMatcher {
    public enum Decision {
        CONFIRMED_BY_VERIFIED_ID,
        BLOCKED_BY_VERIFIED_ID_CONFLICT,
        REVIEW_REQUIRED,
        LOW_PRIORITY_CANDIDATE,
        INSUFFICIENT_EVIDENCE
    }

    public record Supplier(
        String source,
        String recordId,
        String displayName,
        String regionCode,
        String registryId,
        boolean registryIdVerified
    ) {}

    public record MatchAssessment(
        Decision decision,
        String reasonCode,
        String leftFoldedName,
        String rightFoldedName,
        double nameSimilarity
    ) {}

    // For generating and ranking candidates, NOT an identity key.
    public static String foldForCandidateSearch(String raw) {
        if (raw == null) {
            return "";
        }

        // NFKC may alter compatibility characters.
        String s = Normalizer.normalize(
            raw, Normalizer.Form.NFKC
        ).toLowerCase(Locale.ROOT);

        // Strip combining marks and map đ -> d per example policy.
        s = Normalizer.normalize(s, Normalizer.Form.NFD);
        s = s.replaceAll("\\p{M}+", "");
        s = s.replace('đ', 'd');

        // Punctuation to spaces; do not apply to identifiers.
        s = s.replaceAll("[\\p{P}\\p{S}]", " ");
        s = s.replaceAll("[\\p{Z}\\s]+", " ").trim();
        return s;
    }

    public static int levenshteinCodePoints(
        String left, String right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
        int[] a = left.codePoints().toArray();
        int[] b = right.codePoints().toArray();

        int[] previous = new int[b.length + 1];
        int[] current = new int[b.length + 1];
        for (int j = 0; j <= b.length; j++) {
            previous[j] = j;
        }
        for (int i = 1; i <= a.length; i++) {
            current[0] = i;
            for (int j = 1; j <= b.length; j++) {
                int replaceCost =
                    a[i - 1] == b[j - 1] ? 0 : 1;
                current[j] = Math.min(
                    Math.min(
                        previous[j] + 1,       // delete
                        current[j - 1] + 1     // insert
                    ),
                    previous[j - 1] + replaceCost
                );
            }
            int[] temp = previous;
            previous = current;
            current = temp;
        }
        return previous[b.length];
    }

    public static double normalizedNameSimilarity(
        String foldedA, String foldedB
    ) {
        int lenA = foldedA.codePointCount(0, foldedA.length());
        int lenB = foldedB.codePointCount(0, foldedB.length());
        int maximum = Math.max(lenA, lenB);
        if (maximum == 0) {
            return 0.0;  // Do not treat two empty names as a match.
        }
        int distance = levenshteinCodePoints(foldedA, foldedB);
        return 1.0 - (double) distance / maximum;
    }

    public static MatchAssessment assessPair(
        Supplier left, Supplier right
    ) {
        Objects.requireNonNull(left, "left");
        Objects.requireNonNull(right, "right");
        String a = foldForCandidateSearch(left.displayName());
        String b = foldForCandidateSearch(right.displayName());
        double sim = normalizedNameSimilarity(a, b);

        // ID is meaningful only within same registry and entity type:
        // caller must verify scope/registry before calling.
        boolean haveVerifiedIds =
            left.registryIdVerified()
            && right.registryIdVerified()
            && notBlank(left.registryId())
            && notBlank(right.registryId());

        if (haveVerifiedIds) {
            if (!left.registryId().equals(right.registryId())) {
                return new MatchAssessment(
                    Decision.BLOCKED_BY_VERIFIED_ID_CONFLICT,
                    "AUTHORITATIVE_IDS_DIFFER", a, b, sim
                );
            }
            return new MatchAssessment(
                Decision.CONFIRMED_BY_VERIFIED_ID,
                "AUTHORITATIVE_IDS_AGREE", a, b, sim
            );
        }

        if (a.isEmpty() || b.isEmpty()) {
            return new MatchAssessment(
                Decision.INSUFFICIENT_EVIDENCE,
                "NAME_MISSING_AND_NO_VERIFIED_ID", a, b, sim
            );
        }
        if (sim >= 0.80) {
            return new MatchAssessment(
                Decision.REVIEW_REQUIRED,
                "HIGH_NAME_SIMILARITY_NEEDS_IDENTITY_EVIDENCE",
                a, b, sim
            );
        }
        return new MatchAssessment(
            Decision.LOW_PRIORITY_CANDIDATE,
            "NAME_SCORE_BELOW_REVIEW_THRESHOLD",
            a, b, sim
        );
    }

    private static boolean notBlank(String s) {
        return s != null && !s.isBlank();
    }
}
```

### 12.1. Why does the example not auto-merge when `sim >= 0.80`?

Names can match identically between two different legal entities. `0.80` here is purely an **illustrative review-queue threshold**, not a calibrated threshold. A production rule requires:

- Defining legal entity vs. branch vs. supplier account.
- Policy recognizing trusted registry IDs and **same registry scope**.
- Conflict resolution when attributes disagree, even if ID matches while name/entity type differs.
- Approved reviewer/documentary evidence with version tracking.
- Checking one-to-many relationships, matching rename histories, and late-arriving data.

The Java code only evaluates **the pair passed in**. It does not generate candidates, check missing source records, or guard against stale references; those responsibilities belong to the pipeline.

### 12.2. Unicode and performance limits

- `codePoints()` improves over comparing UTF-16 `char` directly, yet does not fully handle all **grapheme clusters**; test on international data for multilingual apps.
- `NFKC` and diacritic folding can make two different names look alike; retain raw and `normalization_version`.
- Replacing punctuation with spaces helps some names, yet collapses `C++` and `C` together erroneously; tailor by entity type.
- Illustrative Levenshtein runs in `O(m*n)` time and `O(n)` space along the right string. Never apply it directly to all pairs across millions of records.
- `LOW_PRIORITY_CANDIDATE` does not equal **`CONFIRMED_DIFFERENT_ENTITY`**. An entity may completely rebrand.
- Using `double` for `nameSimilarity` is fine for technical scores; **never** derive monetary values, legal ratios, or calibrated probabilities from it.

### 12.3. Minimum test cases

| Case | Score/proposal to verify |
| --- | --- |
| `Công ty Gió Mới` vs `Cong ty Gio Moi` | Folded names match; can queue for review, **does not prove same company**. |
| `Gió Mới` vs `Gió Mói` | Small edit distance after folding; verify edit distance. |
| Two `Công ty An Bình` with differing verified registry IDs | `BLOCKED_BY_VERIFIED_ID_CONFLICT`, even with identical names. |
| Same verified registry ID, differing name due to rebrand | Can return `CONFIRMED_BY_VERIFIED_ID` if same registry/entity grain. |
| Empty name and no registry ID | `INSUFFICIENT_EVIDENCE`; never return match for two empty strings. |
| `C++ Lab` vs `C Lab` | Verify punctuation policy; false-positive risk. |
| `000123` vs `123` in ID field | Do not apply fuzzy name function; compare ID per contract. |
| Two similar-named records across different tenants/entity types | Never auto-link outside approved scope. |

## 13. Evaluating Precision, Recall, Candidate Recall, and Cost

### 13.1. Confusion matrix for match prediction decisions

Given an **independent, same-grain, reviewed** labeled set, a predicted-match pair is treated as positive:

| Predicted | Truly same entity | Truly different entities |
| --- | ---: | ---: |
| Match | **TP**: true entity pair | **FP**: wrongly merged two entities |
| Non-match | **FN**: missed true pair | **TN**: properly excluded different pair |

Example with **1,000 labeled pairs**, of which 70 are truly the same entity. The decision engine predicts 60 matches, consisting of 50 true and 10 different-entity pairs:

```text
TP = 50
FP = 10
FN = 70 - 50 = 20
TN = (1000 - 70) - 10 = 920

precision = TP / (TP + FP) = 50 / 60 ≈ 83.33%
recall    = TP / (TP + FN) = 50 / 70 ≈ 71.43%
FPR       = FP / (FP + TN) = 10 / 930 ≈ 1.08%
FNR       = FN / (FN + TP) = 20 / 70 ≈ 28.57%
```

**Note:** these are illustrative numbers. If the 1,000 pairs were drawn primarily from high-scoring fuzzy candidates, precision/recall on that sample **do not automatically represent** all pairs in the population.

### 13.2. Candidate recall differs from classification recall

A matching system has two steps:

1. **Blocking/retrieval** creates the candidate pair list.
2. **Scoring/decision** selects matching pairs from that list.

If blocking misses a true pair, the classifier **never sees that pair**. Therefore:

```text
candidate_recall =
    true match pairs present in candidate set
    / total true match pairs in full benchmark set
```

When measuring final recall, true matches **not retrieved** must count toward FN. **Do not** measure recall solely over pairs received by the classifier if claiming end-to-end pipeline recall.

### 13.3. Sampling to measure false positives and missed matches

- Include **high-score pairs**, **mid-score pairs**, and **low-score pairs**.
- Sample **outside the candidate set** or across multiple blocking strategies to uncover missed true matches.
- Stratify by source, entity type, name length, presence/absence of diacritics, region, and normalization version.
- Reviewers receive **independent evidence**, not just similarity scores.
- Record `UNRESOLVED` when inconclusive; do not turn uncertain labels into TN.
- If sampling is non-uniform, record sampling probabilities/weights when generalizing rates.

A practical approach is stratified random review across score and source bands, plus high-impact groups (where merging affects large payables). Measure both **false merges** and **missed merges** by business impact, not pair counts alone.

### 13.4. Do not evaluate solely by overall accuracy

In large datasets, **different-entity** pairs vastly outnumber truly same-entity pairs. A classifier always saying "different" can achieve **very high overall accuracy** with zero recall. Thus precision/recall/F1 and real cost/impact KPIs are needed, not just `(TP+TN)/all_pairs`.

### 13.5. Illustrative cost formula

```text
total_cost_estimate =
    false_merge_count * average_false_merge_cost
  + missed_merge_count * average_missed_merge_cost
  + review_cases * average_review_cost
  + compute_and_storage_cost
```

Wrongly merging two suppliers can far outweigh keeping two records for additional review, though cost ratios must be set by the business owner. **Do not tune thresholds solely to reduce alert counts** if doing so increases FN on high-risk sources.

## 14. From Match Pairs to Entity Groups: Avoiding Transitivity Errors

Suppose:

- A looks similar to B, and a reviewer confirms A–B are the same legal entity.
- B looks textually similar to C, so the algorithm flags B–C.
- A and C hold two **different verified registry IDs**.

You cannot deduce "A equals B and B looks like C ⇒ A equals C". **Similarity is not transitive**. Only "same entity" relationships **verified with consistent scope** may form groups.

### 14.1. Warning on graph / connected components

If every edge scoring above 0.85 is added to a graph and connected components are extracted, a single false-positive edge can merge two huge groups. Safer practice:

1. Store the **candidate edges** graph separately from **verified identity links**.
2. Create a verified edge only with sufficient evidence and zero **cannot-link** constraints.
3. Validate the entire group before merging: registry IDs, entity types, tenant/scope, versions, and other confirmed relationships.
4. Ensure cardinality invariants (e.g., at most one canonical legal entity per verified registration) are never broken.
5. Record `merge_version`, reviewer, timestamp, reason, and a **split/undo mechanism** if mistakes surface.

### 14.2. Separate source records from canonical entities

Illustrative design:

```text
source_records(
    source_system, record_id, display_name, normalized_name, ...
)

candidate_pairs(
    run_id, left_source, left_id,
    right_source, right_id, score, retrieval_reason, ...
)

verified_entity_links(
    entity_id, source_system, record_id,
    evidence_id, valid_from, valid_to, decision_version, ...
)

golden_entities(
    entity_id, canonical_display_name, entity_type,
    entity_status, version, ...
)
```

These tables are a **pedagogical design**, not a mandatory schema. Never delete original source records when creating `golden_entities`; a source name retains historical or audit value.

## 15. Measuring Quality and Monitoring the Matching Pipeline

### 15.1. Metrics to surface

| KPI | Definition | Interpretation warning |
| --- | --- | --- |
| `input_arrival_coverage` | Arrived source record IDs / expected from manifest. | Never derive expected counts from received counts. |
| `name_usable_share` | Records with parseable/normalizable name / total records in scope. | Do not drop empty names from the denominator. |
| `candidate_generation_coverage` | Records seen by at least one blocking strategy / eligible records. | Having candidates does not mean having a true match. |
| `candidate_pairs_per_record` | Average/percentile candidates per record. | High candidate counts may reflect overly common names, driving cost. |
| `candidate_recall` | Retrieved true matches / true matches in benchmark set. | Requires labels outside retrieved pairs. |
| `verified_match_precision` | TP/(TP+FP) on properly designed labeled set. | Do not count unreviewed pairs as TN. |
| `verified_match_recall` | TP/(TP+FN), including blocking FNs. | Requires knowing matching universe and sampling. |
| `review_queue_age` | Wait time of unadjudicated candidates. | Set SLAs by risk and owner. |
| `cannot_link_conflicts` | Candidates/clusters conflicting on verified IDs. | Never dismiss alerts just because score is high. |
| `normalization_drift` | Shift in source name/ID distributions across versions. | Scores can shift even when entities do not change. |
| `match_decision_coverage` | Pairs with verified labels / pairs requiring verification per policy. | Do not divide by all `N*(N-1)/2` if rules apply only within scope. |
| `reconciliation_rework` | Links undone/split due to error. | Measures cost of wrong merges in production. |

### 15.2. Example of decision denominators

A batch has **600 candidate pairs** queued for review:

- `CONFIRMED_SAME_ENTITY = 90`.
- `CONFIRMED_DIFFERENT_ENTITY = 210`.
- `INSUFFICIENT_EVIDENCE = 270`.
- `NOT_APPLICABLE = 30` because out of policy scope upon inspection.

```text
candidate_pairs = 600
applicable_candidates = 90 + 210 + 270 = 570
decided = 90 + 210 = 300
decision_coverage = 300 / 570 ≈ 52.63%
confirmed_same_share_among_decided = 90 / 300 = 30%
```

`30%` here is the **share of reviewed pairs confirmed as the same entity**, **not the detector's precision** unless positive/negative predictions and benchmark labels are defined over the same set. Nor can `90/600 = 15%` be interpreted as a source-record duplication rate, since one record can participate in multiple pairs.

### 15.3. Monitoring missing data and unexamined groups

A source sending zero records in a batch generates zero candidates, yielding 0 FP / 0 FN **on observed data**, which does not mean the pipeline is healthy. Check:

- Compare `expected_source_records` from manifest against received records and distinct IDs.
- Check `source_watermark`, `ingested_at`, `published_at` per cohort.
- Report records missing `display_name`, `region_code`, or verified ID.
- Report records missed by blocking and candidates truncated by top-K.
- Distinguish `execution_status` (timeout, index unavailable, job failed) from identity's `INSUFFICIENT_EVIDENCE`.

### 15.4. Safe processing flow

```mermaid
flowchart TD
    A["Raw source records + manifest"] --> B["Profile, parse, preserve raw"]
    B --> C["Normalize names, versioned aliases"]
    C --> D["Blocking/trigram candidate retrieval"]
    D --> E["Score text & context signals"]
    E --> F{"Evidence sufficient?"}
    F -->|Verified authoritative IDs| G["Verify scope + confirm match/conflict"]
    F -->|Only name similarity| H["Review queue"]
    F -->|Missing fields/reference| I["INSUFFICIENT_EVIDENCE + recheck"]
    H --> J["Independent human/reference review"]
    G --> K["Verified link/cannot-link versioned"]
    J --> K
    K --> L["Check cluster constraints & publish entity links"]
    I --> M["Reference readiness / source correction"]
    M --> D
    L --> N["Precision/recall, coverage, drift, split/undo metrics"]
```

### 15.5. Illustrative evidence log

```yaml
run_id: "dq-20261210-1030"
dataset: "master.suppliers"
left_source: "PROCUREMENT"
left_record_id: "P001"
right_source: "FINANCE"
right_record_id: "F801"
entity_grain: "legal_entity"
rule_id: "SUPPLIER_FUZZY_NAME_MATCH"
rule_version: "1.0"
normalization_version: "vi-name-v2"
blocking_strategy: "same_tenant_and_region_pgtrgm"
name_similarity_method: "pg_trgm"
name_similarity: 0.91
score_threshold_version: "thresholds-v1"
match_decision: "REVIEW_REQUIRED"
reason_code: "NAME_SIMILARITY_WITHOUT_VERIFIED_ID"
reference_ready: false
evaluated_at: "2026-12-10T10:30:00+07:00"
execution_status: "SUCCEEDED"
owner: "supplier-master-data"
recheck_at: "2026-12-10T14:00:00+07:00"
```

**Scores and timestamps in the YAML are illustrative**, not real measurements between two names. `reference_ready=false` means independent evidence is not yet sufficient; `match_decision` must not be changed to `CONFIRMED_SAME_ENTITY` simply because `0.91` exceeds a threshold.

For data containing personal information, log only trace keys and minimal metadata under clear retention and access policies. **Do not assume unsalted hashes of names/emails guarantee anonymization**: dictionary values are easily guessed; evaluate privacy protections suited to matching requirements.

## 16. Practice Exercises

### Exercise 1 — Name similarity vs. identity conclusions

Classify the synthetic pairs:

| Pair | Name signal | Sufficient evidence to conclude? |
| --- | --- | --- |
| `Công ty Gió Mới` / `Cong ty Gio Moi` | Diacritic folding may match. | **Not yet**; needs registration ID or independent evidence. |
| `Công ty An Bình` / `Công ty An Bình` | 100% identical name. | **Not yet**; may be two distinct legal entities. |
| Two records with differing names, **same verified registration ID** within same registry scope | Name score may be low. | Can be **same legal entity** per contract; still check type/scope. |
| Very similar names, yet **two differing verified registration IDs** | High similarity. | **Do not merge two legal entities** when registry confirms different entities. |
| Empty name, lacking ID and context | Non-informative. | `INSUFFICIENT_EVIDENCE`. |

**Question:** Why not auto-merge the first pair? Because diacritic folding only shows **possible spelling similarity**, not proof of the same legal entity.

### Exercise 2 — Computing Levenshtein

Given `a = "gio moi"`, `b = "gio mai"`, using one substitution edit distance and code-point length:

```text
levenshtein(a,b) = 1
max_length = 7
normalized_similarity = 1 - 1/7 = 6/7 ≈ 0.8571
```

**Question:** Does `0.8571` mean an 85.71% probability of being the same company? **No.** It is a character-distance score with neither probability calibration nor identity evidence.

### Exercise 3 — Token Jaccard with aliases

Two unaccented names:

```text
A = "cong ty gio moi"
B = "cty gio moi"
```

**Answer before alias mapping:** intersection has 2 tokens `{gio,moi}`, union has 5 tokens, Jaccard = `2/5 = 0.40`. After an **approved** alias `cty -> cong ty`, the two token sets become equal, yet that alone still does not auto-merge entities.

**Follow-up:** If `"logistics"` appears in one name, analyze the effect of stripping all legal/brand suffixes; deleting distinguishing tokens can increase FPs.

### Exercise 4 — Blocking and pair counts

Given `N=100000` records. Without blocking, unordered pairs = **4,999,950,000**. Suppose blocking yields 120,000 candidate pairs, while ground truth contains 500 true matching pairs, of which 450 appear in the candidate set.

```text
candidate_recall = 450 / 500 = 90%
blocking_missed_true_pairs = 500 - 450 = 50
```

**Question:** Can a perfect classifier over the 120,000 candidate pairs achieve 100% final recall? **No**, because 50 true pairs never entered the candidate set; maximum recall under this design is **90%**.

### Exercise 5 — End-to-end precision/recall

A labeled set of 1,000 pairs has 70 same-entity pairs. The system selects 60 match pairs, 50 of which are correct.

**Answer:**

```text
TP = 50
FP = 10
FN = 20
TN = 920
precision ≈ 83.33%
recall ≈ 71.43%
FPR ≈ 1.08%
FNR ≈ 28.57%
```

**Question:** If the labeled set was selected solely from high-scoring candidates, can full-source recall be claimed? **No**; matches dropped by blocking must be included or evaluated via appropriate sampling.

### Exercise 6 — `pg_trgm` SQL and cross-region cases

1. Create a `GIN` index on column `name_folded`.
2. Use `similarity()` and `%` to generate pairs between `PROCUREMENT` and `FINANCE`.
3. Track records lacking `region_code` excluded by blocking to compute coverage.
4. Test a supplier moving headquarters HN → HCM; explain why `same_region` blocking can miss it.
5. Add an independent retrieval path for **verified registry ID** or a budgeted fallback.
6. Evaluate results before and after changing thresholds, reporting candidate count, precision, and recall on an independent labeled set.

**Hint:** Never alter `region_code` to force a JOIN hit. Use versioning and evidence to explain why regions differ.

### Exercise 7 — Java, Unicode, and Vietnamese diacritics

Using `VietnameseEntityNameMatcher`:

1. Verify `"Gió Mới"` and `"Gio Moi"` yield identical folded strings.
2. Check the difference between `đ` and `d`; ensure an explicit policy mapping exists.
3. Verify whitespace-only names return insufficient evidence.
4. Verify two **differing verified** registry IDs never auto-merge even when similarity equals 1.
5. Verify two matching verified registry IDs with a name change require the caller to confirm they share the **same legal scope**.
6. Test `"C++ Lab"` and `"C Lab"` to see the hazard of stripping symbols; tailor standardization per name type.

### Exercise 8 — Clustering and transitivity

Three records A, B, C:

- A and B have similar names and the same verified registry ID.
- B and C have a name score of 0.95 yet **differing verified registry IDs**.
- A and C do not have similar names.

**Task:** Should A, B, and C be merged into one entity via connected components over edges with score ≥ 0.9?

**Answer:** No. Edge B–C is merely a **name signal** carrying a verified-ID conflict. Store a `cannot-link` and merge only A–B when grain, scope, and evidence align.

### Exercise 9 — Designing a DATA_QUALITY rule

A `legal_entities_current` table requires **one active record per verified legal entity**. Design:

- Scope `tenant + legal_registry_scope + legal_entity`.
- Verification evidence for ID, mapping, and catalog version.
- Identity rule `ONE_ACTIVE_RECORD_PER_ENTITY`: `FAIL` if the same verified legal entity appears twice where duplicates are forbidden.
- `INSUFFICIENT_DATA` for new name-similar candidates not yet verified.
- Manifest and arrival coverage to detect missing sources.
- Separate metrics: confirmed duplicate entities, candidate pairs, review backlog, precision/recall, false merges, rework.

**Lesson:** Seeing two identical names is not enough to trigger a uniqueness `FAIL`; you must confirm both records represent the same legal entity and that the table's **grain** forbids multiple rows.

### Exercise 10 — True or False?

| Statement | True/False | Reason |
| --- | --- | --- |
| "100% identical names guarantee the same entity." | **False** | Legal entities can share identical names. |
| "Names differing in Vietnamese diacritics can be candidates for the same entity." | **True** | Folding helps retrieval, not sufficient for auto-merge. |
| "`similarity=0.9` means 90% probability of same entity." | **False** | Technical score without probability calibration. |
| "A verified registration ID can be strong evidence within proper scope." | **True** | Still requires matching registry, entity grain, and version. |
| "Blocking reduces the number of pairs to compare." | **True** | Also increases FNs if overly strict. |
| "No candidate means two entities are definitely different." | **False** | May have been missed by blocking or missing metadata. |
| "Merging records whenever `name_folded` matches is safe enough." | **False** | Folding lowers discriminative power. |
| "If A is similar to B and B is similar to C, A, B, C are always one entity." | **False** | Similarity is not transitive. |
| "Precision/recall require a sufficiently representative truth set." | **True** | Reviewing only alerts cannot measure source-wide FNs. |
| "Match output tables must keep evidence, owner, version, and undo capability." | **True** | Ensures traceability and false-merge remediation. |

## 17. Key Takeaways

- **Fuzzy matching finds candidates; it does not by itself prove identity.** High name scores, matching unaccented names, or overlapping tokens are signals only; verify **entity grain, scope, and independent evidence**.
- Vietnamese name standardization requires policies for **Unicode, diacritics, the letter `đ`, abbreviations, whitespace, and punctuation**; preserve raw and `normalization_version`. Never apply fuzzy rules to transaction codes or identifiers where a single character differentiates entities.
- Combine **Levenshtein, trigram, and token similarity** with **blocking**, context, and verified identity constraints; track **candidate recall** so true matches are not dropped before scoring.
- Separate **candidate decisions** (`REVIEW_REQUIRED`, `CONFIRMED_SAME_ENTITY`, ...) from **DQ outcomes** (`PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE`); never turn an unverified candidate into a uniqueness error or delete records prematurely.
- For DATA_QUALITY, measure **precision/recall, false merges, missed merges, review SLA, coverage, cost, and drift**; implement with PostgreSQL `pg_trgm` and Java 17, preserve lineage, handle versioned replays/merges, and continuously guard **completeness, validity, accuracy, consistency, uniqueness, and timeliness** across the pipeline.
