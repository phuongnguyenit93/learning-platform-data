# Narrowing Candidate Pairs to Reduce Comparison Cost

When matching customer profiles between a CRM system and a sales platform, two rows with similar names, addresses, or phone numbers **might** be the same person. Yet comparing **every row of source A** against **every row of source B** causes scoring cost to explode. With 100,000 profiles in A and 200,000 in B, there are **20 billion pairs** to compare. Even if comparing name and address takes only a fraction of a millisecond, processing billions of pairs is not easy to operate.

**Candidate generation / blocking** passes only pairs **showing plausible signs** into similarity computation and decisioning. For instance, you might propose profile pairs sharing **city + birth year**, or sharing **the last four digits of a phone number**. These rules cut compute volume, at a risk: **truly same-person pairs can be dropped at the blocking stage** if a city changed, birth year is missing, or a phone number was updated.

Within the **Entity Matching** chapter of the **DATA_QUALITY** module, this lesson teaches how to balance **cost reduction** against **retaining true pairs**. Learners practice designing multi-pass blocking, unioning and deduplicating pairs, computing **pair completeness**, **reduction ratio**, and **candidate precision** on labeled data, programming in **PostgreSQL/Java 17**, monitoring drift, and building quality controls without blindly merging distinct entities.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain the role of **candidate generation** in an entity matching pipeline, separating pair generation from **scoring** and **same-entity decisions**.
2. Compute exact candidate space sizes for **cross-source matching** and **single-source internal deduplication**.
3. Design blocking rules via **standardized keys, multi-pass, sorted neighborhood**, or approximate methods, understanding each method's prerequisites.
4. Distinguish **true matches missed by blocking** from **false positives generated during similarity evaluation**.
5. Correctly compute **candidate-level pair completeness/recall**, **reduction ratio**, **candidate precision**, and per-block pair counts.
6. Use PostgreSQL to generate, union, record reasons for, and measure candidate pairs **without evaluating the full Cartesian product at scale**.
7. Use Java 17 to build an **inverted index** by blocking key and deduplicate pairs across passes.
8. Design privacy safeguards, versioned standardization, **hot block** monitoring, regression testing, and handling for pairs lacking evidence.

## 2. The Performance Problem: All-Pairs Comparison Is Infeasible

Suppose there are two profile datasets:

- Source **A** has `n` records.
- Source **B** has `m` records.

Comparing every A record against every B record yields:

\[
P_{\text{cross}} = n \times m
\]

With `n = 100,000`, `m = 200,000`:

\[
P_{\text{cross}} = 100000 \times 200000
= 20,000,000,000\text{ pairs}
\]

Retaining only **2 million candidate pairs**, the reduction ratio relative to the full pair space is:

\[
RR = 1-\frac{2,000,000}{20,000,000,000}
=99.99\%
\]

The reduction is huge, yet **insufficient** to claim high matching quality: the system may also have discarded truly matching pairs. Measure **how many true matches were retained** alongside reduction.

### 2.1. Cross-source matching vs. single-source deduplication

| Problem | Pair space to consider | Formula |
|---|---|---|
| **Cross-source** A ↔ B | Every A with every B | `n × m` |
| **Internal dedup** within one source, excluding self-pairs and symmetric duplicates | Unordered record pairs | `n(n−1)/2` |
| **Multi-source matching** | Pairs among sources permitted to compare | Sum of relevant source-size products per policy |
| **Across versions of the same ID** | May need to exclude same-version historical pairs or non-applicable pairs | Depends on grain and purpose |

**Do not use `n²` as the internal pair count** and exaggerate savings; exclude `(x,x)` and symmetric `(a,b)/(b,a)` if only unordered pairs are needed.

For cross-source matching, identical `customer_id` strings in two sources **do not by default** denote the same person. IDs may be issued independently per source; scope by `source_system`, `tenant`, or **governed identifiers** to avoid wrong joins.

## 3. Where Does Candidate Generation Sit in the Workflow?

A typical pipeline:

~~~mermaid
flowchart TD
    A["Source A and Source B"] --> B["Data profiling + grain confirmation"]
    B --> C["Standardize fields for blocking keys"]
    C --> D["Multi-pass candidate generation"]
    D --> E["UNION pairs and deduplicate candidate pairs"]
    E --> F["Detailed comparison: name, address, time, ID"]
    F --> G["Scoring and confidence level"]
    G --> H{"Decision policy"}
    H -- "Confident" --> I["Match per approved rules"]
    H -- "Mismatch" --> J["Non-match"]
    H -- "Uncertain" --> K["Human review / UNKNOWN"]
    I --> L["Linkage, cluster, audit"]
    J --> L
    K --> L
    D --> M["Metrics: reduction and pair completeness"]
    L --> N["Monitoring / feedback / rule tuning"]
~~~

**Candidate generation** answers only:

> "Is this record pair worth the cost of detailed comparison?"

It **does not answer**:

> "Are these two records definitely the same person?"

A pair sharing birth year, city, and part of a phone number can still be **two different people**. Conversely, one person can change phone numbers, move addresses, or have a mistyped birth year. Blocking needs **multiple pathways to find true pairs**, while scoring needs **sufficiently strong independent evidence** prior to merging.

### 3.1. Three distinct outcome layers

| Layer | Outcome | Common error |
|---|---|---|
| **Blocking** | Whether pair enters the candidate set | **Candidate-stage false negative**: true match dropped, scorer never sees it |
| **Comparison/scoring** | Similarity score, features, and confidence | High score for two people sharing a name, or low score for a person who moved |
| **Decision/entity resolution** | MATCH / NON_MATCH / REVIEW, or link/cluster | Merging different people, splitting one person into multiple profiles, error propagation via clustering |

A **candidate pair** scoring low in detailed comparison does **not** mean blocking "failed" in the sense of having to emit zero false candidates. Conversely, stricter blocking produces fewer noisy pairs yet drops real people.

## 4. Lock Grain, Scope, and Label Sources Before Narrowing

Before optimizing algorithms, agree on:

| Question | Example |
|---|---|
| What entity is being matched? | **An individual customer**, not a transaction |
| How many rows per person can a source hold? | CRM may allow multiple accounts per person |
| Cross-source or within-source dedup? | CRM A vs. checkout B |
| Tenant/source namespace? | Do not compare across tenants unless contract permits |
| Do identical-looking pairs still need checking? | Two people sharing full name and birth year are still two people |
| Is many-to-one allowed? | Depends on problem; do not force one-to-one if one person validly holds multiple profiles |
| Where do truth labels come from? | Benchmark verified by authoritative data/reviewers |
| When is data observed? | `evaluated_at`, `snapshot_id`, rule/normalization version |
| Are attributes lawful to use? | Control access rights, purpose of use, and personal data retention |

**Identity matching is an evidence-backed hypothesis**, not deleting rows that share a name. In DATA_QUALITY, **record** uniqueness and **real-world entity** uniqueness are related yet distinct problems.

When sources provide trusted IDs issued by an authoritative system, they can form strong blocking keys. Still, typos, reused IDs, misissued IDs, and privacy rules must be accounted for. Never treat matching IDs as absolute proof in all contexts.

## 5. Sample Dataset: Six A Profiles and Seven B Profiles

Use a small dataset to **compute every pair by hand and verify in code**. Values in `name_norm` and `city_norm` reflect a **tested standardization rule**; written unaccented here for convenience, without implying Vietnamese diacritics may be stripped arbitrarily in production.

Both sources use independent record keys `A1..A6` and `B1..B7`. Column `phone_last4` represents the **last four digits permitted in this illustrative exercise**, not a unique identifier.

### 5.1. Source A profiles

| a_id | name_norm | city_norm | birth_year | phone_last4 |
|---|---|---|---:|---|
| **A1** | Nguyen Minh Anh | HCM | 1990 | 1234 |
| **A2** | Tran Thi Binh | HN | 1988 | 2345 |
| **A3** | Le Quoc Cuong | DN | 1992 | 3456 |
| **A4** | Pham Gia Dung | HCM | 1985 | 4567 |
| **A5** | Hoang Ngoc Em | HN | 1995 | 5678 |
| **A6** | Vo Van Phuc | HCM | 1979 | 6789 |

### 5.2. Source B profiles

| b_id | name_norm | city_norm | birth_year | phone_last4 |
|---|---|---|---:|---|
| **B1** | Nguyen Minh Anh | HCM | 1990 | 1234 |
| **B2** | Tran Thi Binh | HN | 1988 | 2345 |
| **B3** | Le Quoc Cuong | **HUE** | 1992 | 3456 |
| **B4** | Pham Gia Dung | HCM | 1985 | **8888** |
| **B5** | Hoang Ngoc Em | HN | **NULL** | 5678 |
| **B6** | Nguyen Minh Anh | HCM | 1990 | **9000** |
| **B7** | Vo Van Phuc | HCM | **1980** | 6789 |

**Ground truth for the example**, assumed independently verified:

| True match | Why a single rule might miss it |
|---|---|
| **A1–B1** | Sample fields all match |
| **A2–B2** | Sample fields all match |
| **A3–B3** | Person actually moved cities DN → HUE |
| **A4–B4** | Person changed phone number |
| **A5–B5** | Source B missing birth year |

**A6 has no true counterpart in B. B6 and B7 have no true counterpart in A.** In **this simulated dataset**, all 42 pairs are accurately labeled, allowing candidate precision calculation without guessing that "unlabeled" pairs are false. In real data, labels are typically **incomplete**, requiring dedicated evaluation methods.

Sharing a name does not mean the same person: **B6 shares full name, city, and birth year with A1 yet is a different person** per verified labels. **B7 shares the last four digits with A6** yet is also a different person. Both are included to test distinguishing **candidates** from **verified matches**.

There are `6 × 7 = 42` cross-source pairs: **5 true pairs** and **37 non-matching pairs**.

## 6. Two Complementary Blocking Passes

Define two pair-generation rules. Use only eligible field values; when missing, **skip that pass** for that record—never match NULLs with each other.

### 6.1. Pass P1: same city and birth year

\[
P_1(a,b)
=(a.city=b.city)\land(a.birth\_year=b.birth\_year)
\]

Used only when both **standardized city** and **birth year** are populated.

Generated pairs:

| Candidate | P1 reason | True match? |
|---|---|---|
| A1–B1 | HCM + 1990 | **Yes** |
| A1–B6 | HCM + 1990 | **No** |
| A2–B2 | HN + 1988 | **Yes** |
| A4–B4 | HCM + 1985 | **Yes** |

P1 yields **4 pairs**, retaining **3/5 true matches = 60.00%**. It **misses A3–B3** due to a city move and **A5–B5** because B5 lacks birth year.

**Note:** city and birth year form a fairly coarse blocking key. In real data, an `HCM + 1990` block can hold tens of thousands of people, so **block sizes** must be measured prior to adoption.

### 6.2. Pass P2: same last four phone digits

\[
P_2(a,b)=(a.phone4=b.phone4)
\]

Used only when `phone_last4` has **exactly four digits** and is authorized for use.

| Candidate | P2 reason | True match? |
|---|---|---|
| A1–B1 | 1234 | **Yes** |
| A2–B2 | 2345 | **Yes** |
| A3–B3 | 3456 | **Yes** |
| A5–B5 | 5678 | **Yes** |
| A6–B7 | 6789 | **No** |

P2 yields **5 pairs**, retaining **4/5 true matches = 80.00%**. It recovers **A3–B3** and **A5–B5** missed by P1, yet **misses A4–B4** because the phone changed.

**The last four digits are not a strong identifier** and easily collide in large datasets. They serve solely as a **candidate-generation signal** here and must never decide same-person identity alone. With real personal data, enforce authority, access controls, and proper retention; avoid dumping raw phone numbers into unnecessary logs.

### 6.3. Unioning P1 and P2

Take the **UNION by pair ID**:

\[
C=C_{P1}\cup C_{P2}
\]

Two pairs, **A1–B1 and A2–B2**, are generated by both P1 and P2, yet only need **detailed comparison once** per pair.

\[
|C|=4+5-2=\boxed{7\text{ pairs}}
\]

Final list:

| Candidate pair | Generating pass(es) | Ground truth in example |
|---|---|---|
| **A1–B1** | P1 and P2 | MATCH |
| **A1–B6** | P1 | NON_MATCH |
| **A2–B2** | P1 and P2 | MATCH |
| **A3–B3** | P2 | MATCH |
| **A4–B4** | P1 | MATCH |
| **A5–B5** | P2 | MATCH |
| **A6–B7** | P2 | NON_MATCH |

**Result:** **All 5 true matches lie inside the 7 candidate pairs**, while 2 candidate pairs are non-matches. This is a strong result for the **narrowing step**: zero missed true pairs in the sample while cutting 42 comparisons down to 7.

## 7. Measuring Blocking Quality with Three Key Metrics

Let:

- \(\mathcal{U}\): set of **all comparable pairs** in scope, of size \(|\mathcal{U}|\).
- \(\mathcal{T}\): set of **verified truly same-entity pairs**.
- \(\mathcal{C}\): set of deduplicated **candidate pairs** across all blocking passes.

### 7.1. Pair completeness (PC): how many true matches were retained?

Another common name: **blocking recall**.

\[
PC=\frac{|\mathcal{C}\cap\mathcal{T}|}{|\mathcal{T}|}
\]

For P1: \(\,PC=3/5=60.00\%\).

For P2: \(\,PC=4/5=80.00\%\).

For UNION P1+P2: \(\,PC=5/5=\boxed{100.00\%}\).

**Most critical risk:** a true match dropped **before the scorer** will never get a chance to be detected via similarity, no matter how accurate the scoring model is.

If **no true matches exist** in the labeled set, PC's denominator is 0 and must be reported as **N/A**, never defaulted to 100%.

### 7.2. Reduction ratio (RR): how much of the pair space was eliminated?

\[
RR=1-\frac{|\mathcal{C}|}{|\mathcal{U}|}
\]

For P1: \(RR=1-4/42=\boxed{90.48\%}\).

For P2: \(RR=1-5/42=\boxed{88.10\%}\).

For UNION: \(RR=1-7/42=\boxed{83.33\%}\).

**A high RR can be a bad sign** if paired with low PC. P1 looks "cheaper" than UNION, yet misses two of five true matches. Never optimize pair reduction while ignoring **false-negative** cost.

### 7.3. Candidate precision / pair quality (PQ)

When **all pairs in the evaluation set carry trusted labels**, you can compute:

\[
PQ=\frac{|\mathcal{C}\cap\mathcal{T}|}{|\mathcal{C}|}
\]

P1: \(PQ=3/4=\boxed{75.00\%}\).

P2: \(PQ=4/5=\boxed{80.00\%}\).

UNION: \(PQ=5/7=\boxed{71.43\%}\).

This measures **purity of the candidate set in the fully labeled example**; it is **not the precision of final MATCH outcomes**. After scoring, many candidates are filtered out and **verified match** precision may differ.

In production, when **only a subset of pairs is labeled**, never treat unlabeled pairs as NON_MATCH to compute PQ. Use **audited samples with explicit sampling designs**, reporting scope/sample size and uncertainty. True matches **outside the candidate set** are hard to catch; evaluate regressions via independent benchmark labels or sampling from rejected regions.

### 7.4. Comparison table for P1, P2, UNION

| Strategy | Candidate count | True matches retained | Pair completeness | Reduction ratio | Sample candidate precision |
|---|---:|---:|---:|---:|---:|
| **P1: city + birth_year** | 4 | 3/5 | **60.00%** | **90.48%** | **75.00%** |
| **P2: phone_last4** | 5 | 4/5 | **80.00%** | **88.10%** | **80.00%** |
| **P1 ∪ P2** | 7 | 5/5 | **100.00%** | **83.33%** | **71.43%** |
| **No blocking** | 42 | 5/5 | 100.00% | 0.00% | 5/42 ≈ 11.90% |

**A huge reduction ratio does not mean total system runtime drops in exact proportion.** Account for **standardization, index building/transfer, shuffle/partitioning, pair emission, deduplication, scoring, and IO**. Still, \(|\mathcal{C}|\) remains a very useful primary metric for controlling scale.

### 7.5. Effect of adding another blocking pass

Under pure **UNION** where new passes only **add pairs**:

- Candidate count **never decreases**.
- Pair completeness on **the same labeled set** **never decreases**.
- Reduction ratio **never increases**, since the candidate set grows.
- Candidate precision **may increase or decrease**, depending on how many true matches the new pairs add.

This is a mathematical property of set union. In real systems with **per-block caps, top-K, or global quotas**, an additional rule can displace earlier pairs. Monotonic PC is then no longer guaranteed; re-measure after capping.

## 8. Standardizing Blocking Keys Without Wrongly Merging Entities

Before forming blocks, **standardize each field per contract**:

| Field | Safe to do | Avoid |
|---|---|---|
| **City** | Map approved aliases: `TP.HCM`, `Hồ Chí Minh` → `HCM` | Merging `Đà Nẵng` and `Huế` due to proximity |
| **Birth year** | Parse valid years from trusted data | Inferring from vague age or defaulting NULL to 1900 |
| **Phone number** | Standardize national format per standards and usage rights | Arbitrarily dropping area/country codes or treating last 4 digits as unique |
| **Full name** | NFC, whitespace, policy-based abbreviations; keep raw | Arbitrarily stripping diacritics/transliterating and treating similar names as same person |
| **Email** | Standardize domain, provider-permitted forms | Stripping dots or `+tag` across all providers |
| **Identifier** | Preserve leading zeros, namespace, and version | Casting to numeric and losing `"00123"` |
| **Address** | Geographic components against standard reference | Treating moving house as proof of different people |

If one pass's key is missing, **skip that pass** while still letting the record enter other passes. **Never form a giant `NULL=NULL` block**: millions of rows missing birth year will compare against each other if blank values are joined together.

### 8.1. Versioned standardization

Data should carry:

- `raw_value` or raw reference.
- `normalized_value`.
- `normalization_rule_version`.
- `source_system`, `schema_version`, `snapshot_id`.
- `evaluated_at` and effective timestamps if source encoding changes.

A change in a normalizer can shift two records from separate blocks into the same block, or vice versa. Always evaluate **candidate sets before/after** and track versions; never silently change algorithms mid-run across partitions.

## 9. Candidate-Narrowing Strategies

| Strategy | How it works | Strengths | Risks/limits |
|---|---|---|---|
| **Exact blocking key** | Same `city_norm + birth_year` | Easy to index, easy to explain | Error in one field causes misses |
| **Multi-pass blocking** | UNION across multiple keys | Overcomes weaknesses of individual keys | Increases candidates and requires dedup |
| **Sorted neighborhood** | Sort by near-meaning key, compare within window `w` | Catches minor typos/character edits | Sort key order and window size affect recall |
| **Canopy clustering** | Use cheap metric for loose canopies, expensive scoring inside | Cuts heavy feature cost | Canopy thresholds affect coverage |
| **Token/phonetic blocking** | Shared name tokens, soundex/phonetics, or n-grams | Helpful when character spelling diverges | Common names/surnames create hot blocks |
| **LSH/MinHash** | Probabilistic hashing for high-Jaccard strings | Finds near-duplicates at scale | Does not guarantee retaining all true matches |
| **ANN/vector retrieval** | Top-K nearest neighbors in embedding space | Captures semantic/representational similarity | Depends on embedding, index, tuning, and bias risks |
| **Domain-specific keys** | Governed order/entity IDs, provider customer IDs | Strong and precise within valid scope | Namespaces, changing IDs, dummy IDs, or reuse |

### 9.1. What is sorted neighborhood?

Suppose you form a standardized key from **name and birth year**, sort all profiles by that key, and compare items within a **sliding window of size `w`**. With `w=5`, each row is compared against only a few neighbors rather than the entire dataset.

Advantage: `"nguyen minh anh"` and `"nguyen min anh"` sit near each other after sorting. Risk: two names for the same person sit far apart if the leading characters changed, or many people share a common surname. For cross-source matching, ensure only **A–B** pairs per contract are emitted rather than irrelevant intra-source pairs.

Using **multiple sort keys** (e.g., name, address, properly masked phone) mitigates single-key risk. Still inspect **same-name different-people** cases.

### 9.2. Canopy, LSH, and ANN are not "magic"

These techniques reduce expensive similarity computations, yet they **still have candidate-stage false negatives**. Top-K vector search returns only K nearest neighbors in representation space; if a true match falls outside top-K or embeddings misrepresent meaning, it is missed.

Document explicitly:

- **Feature space** used for retrieval.
- **Top-K, radius, threshold, hash table count / window size**, and version.
- **Ground truth/holdout** for checking pair completeness.
- Quality variance across **language, region, common-name cohorts, and sources**.
- Fallback mechanisms for sparse records.

An ML-based candidate generator does not exempt teams from data quality evaluation and auditing.

## 10. PostgreSQL: Creating the Validation Dataset

Examples run within **one PostgreSQL session** using **TEMP TABLE**s without touching production data. `name_norm` illustrates a standardized field, **not used to determine true matches**. `city_norm` is assumed properly mapped against reference data.

~~~sql
CREATE TEMP TABLE dq_demo_a (
    a_id TEXT PRIMARY KEY,
    name_norm TEXT NOT NULL,
    city_norm TEXT,
    birth_year INTEGER,
    phone_last4 TEXT
);

INSERT INTO dq_demo_a
    (a_id, name_norm, city_norm, birth_year, phone_last4)
VALUES
('A1','Nguyen Minh Anh','HCM',1990,'1234'),
('A2','Tran Thi Binh','HN',1988,'2345'),
('A3','Le Quoc Cuong','DN',1992,'3456'),
('A4','Pham Gia Dung','HCM',1985,'4567'),
('A5','Hoang Ngoc Em','HN',1995,'5678'),
('A6','Vo Van Phuc','HCM',1979,'6789');

CREATE TEMP TABLE dq_demo_b (
    b_id TEXT PRIMARY KEY,
    name_norm TEXT NOT NULL,
    city_norm TEXT,
    birth_year INTEGER,
    phone_last4 TEXT
);

INSERT INTO dq_demo_b
    (b_id, name_norm, city_norm, birth_year, phone_last4)
VALUES
('B1','Nguyen Minh Anh','HCM',1990,'1234'),
('B2','Tran Thi Binh','HN',1988,'2345'),
('B3','Le Quoc Cuong','HUE',1992,'3456'),
('B4','Pham Gia Dung','HCM',1985,'8888'),
('B5','Hoang Ngoc Em','HN',NULL,'5678'),
('B6','Nguyen Minh Anh','HCM',1990,'9000'),
('B7','Vo Van Phuc','HCM',1980,'6789');

-- Verified label set in the lesson scenario.
CREATE TEMP TABLE dq_demo_truth (
    a_id TEXT NOT NULL REFERENCES dq_demo_a(a_id),
    b_id TEXT NOT NULL REFERENCES dq_demo_b(b_id),
    PRIMARY KEY (a_id,b_id)
);

INSERT INTO dq_demo_truth VALUES
('A1','B1'), ('A2','B2'), ('A3','B3'),
('A4','B4'), ('A5','B5');
~~~

**Label warning:** `dq_demo_truth` is a synthetic ground truth **verified across all 42 pairs** in the simulation. In real settings, possessing only confirmed matches does not mean all other pairs are non-matches; design appropriate labeling and validation methods.

### 10.1. Checking input eligibility

Before generating pairs, separate **missing values** from **invalid values**:

~~~sql
SELECT
    COUNT(*) AS rows_a,
    COUNT(*) FILTER (
        WHERE city_norm IS NULL OR birth_year IS NULL
    ) AS unavailable_city_year_block,
    COUNT(*) FILTER (
        WHERE phone_last4 IS NULL
           OR phone_last4 !~ '^[0-9]{4}$'
    ) AS unavailable_phone_block
FROM dq_demo_a;
~~~

Run the same for `dq_demo_b`. In the sample data, B5 lacks birth year and skips P1, yet still participates in P2. If a phone has `phone_last4='0000'`, that is a **four-character string**, not NULL; check the source contract to know if it is a sentinel or real number.

In real systems, check **completeness/validity of blocking fields** before evaluating outcomes. If one source cohort lacks fields, blocking recall can drop even though the algorithm did not change.

## 11. PostgreSQL: Two-Pass Pair Generation and Deduplication

Both passes run as **two keyed JOINs**, rather than a `CROSS JOIN` over large sets:

~~~sql
CREATE TEMP VIEW dq_demo_candidates AS
WITH candidate_hits AS (
    -- P1: same city and birth year.
    SELECT
        a.a_id, b.b_id,
        'CITY_YEAR'::TEXT AS block_rule
    FROM dq_demo_a AS a
    JOIN dq_demo_b AS b
      ON a.city_norm = b.city_norm
     AND a.birth_year = b.birth_year
    WHERE a.city_norm IS NOT NULL
      AND a.birth_year IS NOT NULL

    UNION ALL

    -- P2: same last four digits, after format validation.
    SELECT
        a.a_id, b.b_id,
        'PHONE4'::TEXT AS block_rule
    FROM dq_demo_a AS a
    JOIN dq_demo_b AS b
      ON a.phone_last4 = b.phone_last4
    WHERE a.phone_last4 ~ '^[0-9]{4}$'
      AND b.phone_last4 ~ '^[0-9]{4}$'
)
SELECT
    a_id, b_id,
    ARRAY_AGG(
        DISTINCT block_rule ORDER BY block_rule
    ) AS block_rules
FROM candidate_hits
GROUP BY a_id, b_id;

SELECT
    a_id, b_id, block_rules
FROM dq_demo_candidates
ORDER BY a_id, b_id;
~~~

Results:

| a_id | b_id | block_rules |
|---|---|---|
| A1 | B1 | `{CITY_YEAR,PHONE4}` |
| A1 | B6 | `{CITY_YEAR}` |
| A2 | B2 | `{CITY_YEAR,PHONE4}` |
| A3 | B3 | `{PHONE4}` |
| A4 | B4 | `{CITY_YEAR}` |
| A5 | B5 | `{PHONE4}` |
| A6 | B7 | `{PHONE4}` |

**`UNION ALL` when recording hits, `GROUP BY (a_id,b_id)` afterward** allows:

- Never scoring pair A1–B1 twice.
- Retaining **which rules produced the pair**, aiding explainability and per-pass evaluation.
- Accurate `COUNT(DISTINCT pair)` instead of counting candidate-generation hits.
- Adding more passes without changing the scorer's output API.

At scale, **materialize candidate pairs with a unique key** `(run_id,a_id,b_id)` or `(a_snapshot,b_snapshot,a_id,b_id)` per contract, store `block_rule_ids`, and index appropriately. This example's `VIEW` is convenient for practice yet may recompute JOINs per query; it is not the only production pattern.

### 11.1. Storing candidate pairs without ID collisions

An illustrative result table schema:

~~~sql
-- Illustrative schema; not required to run the example.
CREATE TABLE candidate_pairs (
    run_id TEXT NOT NULL,
    a_snapshot_id TEXT NOT NULL,
    b_snapshot_id TEXT NOT NULL,
    a_id TEXT NOT NULL,
    b_id TEXT NOT NULL,
    block_rule_ids TEXT[] NOT NULL,
    generated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, a_id, b_id)
);
~~~

If records belong to the same source, enforce `left_id < right_id` so both A–B and B–A are never stored. **Do not place `UNIQUE(name_norm)`** or `UNIQUE(phone_last4)` to "prevent duplicate candidates": many people share those attributes.

If IDs are unique only within each tenant/source, include **namespace** in the stored pair key, or one pair may overwrite another.

## 12. PostgreSQL: Computing PC, RR, and Candidate Precision

The sample label set is complete, so we can JOIN candidates against ground truth to count retained true matches. **Use this query to measure precision only when label completeness/reliability is confirmed.**

~~~sql
WITH universe AS (
    SELECT
        (SELECT COUNT(*)::NUMERIC FROM dq_demo_a) AS a_count,
        (SELECT COUNT(*)::NUMERIC FROM dq_demo_b) AS b_count
),
candidate_counts AS (
    SELECT
        COUNT(*)::NUMERIC AS candidate_count,
        COUNT(*) FILTER (
            WHERE t.a_id IS NOT NULL
        )::NUMERIC AS true_matches_retained
    FROM dq_demo_candidates AS c
    LEFT JOIN dq_demo_truth AS t
      ON t.a_id = c.a_id AND t.b_id = c.b_id
),
truth_counts AS (
    SELECT COUNT(*)::NUMERIC AS true_match_count
    FROM dq_demo_truth
)
SELECT
    u.a_count * u.b_count AS cartesian_pairs,
    c.candidate_count AS candidate_pairs,
    t.true_match_count,
    c.true_matches_retained,
    ROUND(
        100.0 * c.true_matches_retained
        / NULLIF(t.true_match_count, 0), 2
    ) AS pair_completeness_pct,
    ROUND(
        100.0 * (
            1.0 - c.candidate_count
                  / NULLIF(u.a_count * u.b_count, 0)
        ), 2
    ) AS reduction_ratio_pct,
    ROUND(
        100.0 * c.true_matches_retained
        / NULLIF(c.candidate_count, 0), 2
    ) AS candidate_precision_pct
FROM universe AS u
CROSS JOIN candidate_counts AS c
CROSS JOIN truth_counts AS t;
~~~

Results:

| cartesian_pairs | candidate_pairs | true_match_count | true_matches_retained | pair_completeness_pct | reduction_ratio_pct | candidate_precision_pct |
|---:|---:|---:|---:|---:|---:|---:|
| **42** | **7** | **5** | **5** | **100.00** | **83.33** | **71.43** |

**Do not equate "71.43% candidate precision" with precision of the post-merge customer table.** Downstream of blocking are detailed comparisons, business rules, thresholds/reconciliation, and entity conflict resolution.

### 12.1. Counting candidates per pass

Because `block_rules` is an array storing candidate provenance, unnest it to report pairs per pass:

~~~sql
SELECT
    rule_name,
    COUNT(*) AS generated_unique_pairs
FROM dq_demo_candidates AS c
CROSS JOIN LATERAL
    UNNEST(c.block_rules) AS r(rule_name)
GROUP BY rule_name
ORDER BY rule_name;
~~~

Results:

| rule_name | generated_unique_pairs |
|---|---:|
| CITY_YEAR | **4** |
| PHONE4 | **5** |

Total **4 + 5 = 9 hits** differs from **7 final candidate pairs** because A1–B1 and A2–B2 were generated by both passes. Reporting total hits instead of distinct pairs to score **exaggerates actual workload**.

### 12.2. Evaluating a single pass against labels

Filter pairs containing one rule:

~~~sql
SELECT
    c.a_id, c.b_id,
    t.a_id IS NOT NULL AS labeled_match
FROM dq_demo_candidates AS c
LEFT JOIN dq_demo_truth AS t
  ON t.a_id = c.a_id AND t.b_id = c.b_id
WHERE 'CITY_YEAR' = ANY(c.block_rules)
ORDER BY c.a_id, c.b_id;
~~~

In this example CITY_YEAR has 4 pairs and 3 true matches; computing PC must divide by **5 true matches across the full universe**, not by true matches **inside that block**, which would circularly inflate recall to 100%.

## 13. Hot Blocks and Real-World Cost

A block containing `a_b` rows from A and `b_b` rows from B emits:

\[
\text{candidate hits of block } b=a_b\times b_b
\]

Example with city and birth year:

- HCM/1990 has 8,000 A profiles and 10,000 B profiles → **80 million pairs in one block**.
- DN/1992 has 40 A profiles and 30 B profiles → **1,200 pairs**.

If measuring only **block count**, both blocks count as 1 despite a tens-of-thousands-fold difference in cost.

### 13.1. PostgreSQL load estimation before JOIN

~~~sql
WITH a_blocks AS (
    SELECT
        city_norm, birth_year, COUNT(*) AS a_rows
    FROM dq_demo_a
    WHERE city_norm IS NOT NULL
      AND birth_year IS NOT NULL
    GROUP BY city_norm, birth_year
),
b_blocks AS (
    SELECT
        city_norm, birth_year, COUNT(*) AS b_rows
    FROM dq_demo_b
    WHERE city_norm IS NOT NULL
      AND birth_year IS NOT NULL
    GROUP BY city_norm, birth_year
)
SELECT
    a.city_norm, a.birth_year, a.a_rows, b.b_rows,
    (a.a_rows::NUMERIC * b.b_rows::NUMERIC)
        AS estimated_pairs
FROM a_blocks AS a
JOIN b_blocks AS b
  ON a.city_norm = b.city_norm
 AND a.birth_year = b.birth_year
ORDER BY estimated_pairs DESC, a.city_norm;
~~~

On the sample data, `HCM/1990` has 1 row in A and 2 rows in B → **2 candidate hits**, `HN/1988` has 1×1, and `HCM/1985` has 1×1, totaling 4.

Use a sufficiently wide numeric type for the block-size product; `a_rows::NUMERIC * b_rows::NUMERIC` prevents small-integer overflow when estimating on large datasets.

### 13.2. Handling oversized blocks

Options include:

1. **Sub-blocking with an extra key** when a reliable attribute is available: e.g., HCM/1990 plus district or name token.
2. **Cap pairs per block** and explicitly log dropped pair counts; measure recall impact.
3. **Use sorted neighborhood, LSH, or ANN** inside broad blocks rather than emitting the full Cartesian product.
4. **Separate common values** like `UNKNOWN`, `N/A`, `1900`, `HCM` from default keys if they act merely as sentinels or coarse buckets.
5. **Partition and parallelize** by key safely; mitigate skew when one key dominates.
6. **Add fallback passes** to recover true matches dropped by aggressive block splitting.

A rule like **"drop any block over 10,000 pairs"** speeds up pipelines while silently discarding true matches in dense cohorts. Never do this without measuring **recall by block size/source/cohort** and providing an alternative path.

## 14. Java 17: Building Inverted Indexes Instead of All-Pairs Loops

The Java 17 example below uses the exact dataset from Section 5. It builds **two indexes from B**:

- `city+birth_year → list of B`.
- `phone_last4 → list of B`.

For each A record, the program retrieves only **B records in matching blocks**, uniting pairs via `Map<Pair, Set<Rule>>`. The program **never runs a nested loop comparing every A with every B** to create candidates.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public final class EntityCandidateBlocking {
    record Person(
        String id,
        String nameNorm,
        String cityNorm,
        Integer birthYear,
        String phoneLast4
    ) {}

    record Pair(String aId, String bId)
            implements Comparable<Pair> {
        @Override
        public int compareTo(Pair other) {
            int a = aId.compareTo(other.aId);
            return a != 0 ? a : bId.compareTo(other.bId);
        }
    }

    static String cityYearKey(Person p) {
        if (p.cityNorm() == null
                || p.birthYear() == null) {
            return null;
        }
        // Sample catalog city codes contain no separator character.
        return p.cityNorm() + "|" + p.birthYear();
    }

    static String phoneKey(Person p) {
        String value = p.phoneLast4();
        if (value == null || !value.matches("[0-9]{4}")) {
            return null;
        }
        return value;
    }

    static void index(
        Map<String, List<Person>> index,
        String key,
        Person person
    ) {
        if (key != null) {
            index.computeIfAbsent(
                key, ignored -> new ArrayList<>()
            ).add(person);
        }
    }

    static void addCandidate(
        Map<Pair, Set<String>> candidates,
        Person a,
        Person b,
        String rule
    ) {
        Pair pair = new Pair(a.id(), b.id());
        candidates.computeIfAbsent(
            pair, ignored -> new LinkedHashSet<>()
        ).add(rule);
    }

    public static void main(String[] args) {
        List<Person> sourceA = List.of(
            new Person("A1","Nguyen Minh Anh","HCM",1990,"1234"),
            new Person("A2","Tran Thi Binh","HN",1988,"2345"),
            new Person("A3","Le Quoc Cuong","DN",1992,"3456"),
            new Person("A4","Pham Gia Dung","HCM",1985,"4567"),
            new Person("A5","Hoang Ngoc Em","HN",1995,"5678"),
            new Person("A6","Vo Van Phuc","HCM",1979,"6789")
        );
        List<Person> sourceB = List.of(
            new Person("B1","Nguyen Minh Anh","HCM",1990,"1234"),
            new Person("B2","Tran Thi Binh","HN",1988,"2345"),
            new Person("B3","Le Quoc Cuong","HUE",1992,"3456"),
            new Person("B4","Pham Gia Dung","HCM",1985,"8888"),
            new Person("B5","Hoang Ngoc Em","HN",null,"5678"),
            new Person("B6","Nguyen Minh Anh","HCM",1990,"9000"),
            new Person("B7","Vo Van Phuc","HCM",1980,"6789")
        );

        // Inverted index: store a LIST of people per key; do NOT
        // use Map<String, Person> which drops co-blockers.
        Map<String, List<Person>> bByCityYear =
            new HashMap<>();
        Map<String, List<Person>> bByPhone =
            new HashMap<>();
        for (Person b : sourceB) {
            index(bByCityYear, cityYearKey(b), b);
            index(bByPhone, phoneKey(b), b);
        }

        Map<Pair, Set<String>> candidates =
            new TreeMap<>();

        for (Person a : sourceA) {
            String cityKey = cityYearKey(a);
            if (cityKey != null) {
                for (Person b : bByCityYear.getOrDefault(
                        cityKey, List.of())) {
                    addCandidate(
                        candidates, a, b, "CITY_YEAR");
                }
            }

            String phone = phoneKey(a);
            if (phone != null) {
                for (Person b : bByPhone.getOrDefault(
                        phone, List.of())) {
                    addCandidate(
                        candidates, a, b, "PHONE4");
                }
            }
        }

        // For validating the fully labeled simulated dataset only.
        Set<Pair> truth = Set.of(
            new Pair("A1","B1"),
            new Pair("A2","B2"),
            new Pair("A3","B3"),
            new Pair("A4","B4"),
            new Pair("A5","B5")
        );

        long cityHits = 0;
        long phoneHits = 0;
        long retainedTrue = 0;
        for (var entry : candidates.entrySet()) {
            Set<String> rules = entry.getValue();
            if (rules.contains("CITY_YEAR")) cityHits++;
            if (rules.contains("PHONE4")) phoneHits++;
            boolean labeledMatch = truth.contains(entry.getKey());
            if (labeledMatch) retainedTrue++;

            System.out.printf(
                "%s-%s rules=%s labeled_match=%s%n",
                entry.getKey().aId(),
                entry.getKey().bId(),
                String.join(",", rules), labeledMatch);
        }

        long allPairs =
            (long) sourceA.size() * sourceB.size();
        long candidatePairs = candidates.size();

        double reductionRatio =
            100.0 * (1.0 - candidatePairs / (double) allPairs);
        double pairCompleteness =
            100.0 * retainedTrue / truth.size();
        double candidatePrecision =
            100.0 * retainedTrue / candidatePairs;

        System.out.printf(Locale.ROOT,
            "cartesian=%d p1=%d p2=%d union=%d "
            + "truth=%d true_retained=%d%n",
            allPairs, cityHits, phoneHits, candidatePairs,
            truth.size(), retainedTrue);
        System.out.printf(Locale.ROOT,
            "PC=%.2f%% RR=%.2f%% PQ=%.2f%%%n",
            pairCompleteness, reductionRatio,
            candidatePrecision);
    }
}
~~~

Final output:

~~~text
A1-B1 rules=CITY_YEAR,PHONE4 labeled_match=true
A1-B6 rules=CITY_YEAR labeled_match=false
A2-B2 rules=CITY_YEAR,PHONE4 labeled_match=true
A3-B3 rules=PHONE4 labeled_match=true
A4-B4 rules=CITY_YEAR labeled_match=true
A5-B5 rules=PHONE4 labeled_match=true
A6-B7 rules=PHONE4 labeled_match=false
cartesian=42 p1=4 p2=5 union=7 truth=5 true_retained=5
PC=100.00% RR=83.33% PQ=71.43%
~~~

### 14.1. Limitations of the sample program

- The program demonstrates **candidate generation**, not similarity scoring or MATCH decisions. `labeled_match` is used purely to **evaluate against existing labels**.
- In real data, `B` counts inside a popular block can be huge; even with indexes, candidates scale with the product of the two block sizes. Monitor and split blocks.
- Never use `phone_last4` as a unique customer key. This is a technical example with synthetic strings, not guidance to process personal data outside authorized scopes.
- `cityYearKey` joins strings with `|` because sample city codes lack that character. Production should use **explicitly typed record/tuple keys** or length-prefixed encoding to avoid ambiguous composite keys.
- When a source lacks a field, **never use the string `"NULL"` as a shared block value**. Missing fields skip the corresponding pass and count toward coverage metrics.
- In multithreaded/distributed execution, deduplicate `(run_id,a_id,b_id)` in storage and manage a consistent snapshot/version.
- When labels are incomplete, the PQ/PC expressions in code reflect results **only over the verified subset**, not automatically the full dataset.

## 15. Scoring After Blocking: Why a Candidate Is Not a Decision

A complete system must compare retained pairs in detail:

| Comparison feature | Example | How to read |
|---|---|---|
| **Name** | Jaro–Winkler, token similarity, n-gram | Common names or transliterations can yield high scores for different people |
| **Birth date** | Equal, swapped day/month, missing | May be mistyped; not a default hard negative |
| **Address** | Structured components, location, or change history | Moving house can be valid |
| **Phone** | Same controlled identifier, different version, same last digits | Matching last four digits is insufficient proof |
| **Email/source ID** | Authoritative field with clear scope | Check namespace and account sharing |
| **Effective time** | When did both profiles coexist? | Align timestamps and sources |
| **Linkage context** | Contract, household, organization | May be related without being the same individual |

**A1–B6** is a case generated for sharing city, birth year, and name, yet labels show **different people**. **A6–B7** share the last four phone digits and similar names, yet are also different people; merging purely on similarity creates entity-level accuracy and uniqueness errors.

In many applications, **one person holds multiple profiles** or **one account is shared by multiple people**. Define the entity (individual, household, account, organization) and cardinality clearly before inferring. **Never automatically apply transitive closure** to merge A~B and B~C into one person when linking rules do not support it; one false edge contaminates the entire cluster.

## 16. Trade-offs Across Recall, Cost, and Fairness

### 16.1. Why does hard blocking easily miss real people?

The same person can:

- Move between cities, like A3–B3.
- Change phone numbers, like A4–B4.
- Lack birth year in one source, like A5–B5.
- Have varying name transliteration/abbreviations.
- Have historical addresses standardized under updated ward/district names.
- Differ in leading-zero storage on IDs, timezones, or Unicode representations.
- Be merged or split in one source while not yet synced to the other.

Using an **AND of too many attributes** as a blocking key yields very high RR yet low PC. **OR across multiple blocking passes** typically recovers true pairs at higher compute cost. Keep a **hard cases subset** in ground truth to avoid optimizing only for trivial pairs.

### 16.2. Evaluate by cohort, not just averages

A 98% average pair completeness can hide failure in cohorts:

- Profiles with names written in other languages.
- People who moved provinces/cities.
- Customers omitting phone numbers for privacy.
- Manually entered profiles with frequent typos.
- Data from a new source or schema version.

Segment by **source, completeness profile, address changes, language/standardization, and authorized business cohorts**. Cohort quality monitoring must avoid leaking sensitive data; report only aggregates with appropriate privacy thresholds.

Do not treat few candidates in a cohort as a good sign by default. It may be a cohort **lacking enough attributes to be retrieved**.

## 17. Monitoring the Candidate Generation Pipeline

A monitoring contract should log:

| Field | Meaning |
|---|---|
| `run_id`, `dataset_version` | Execution run and source snapshot |
| `a_snapshot_id`, `b_snapshot_id` | The two datasets being matched |
| `blocking_rule_version` | Version of pair-generation passes |
| `normalization_version` | Version of key representations |
| `index_build_at`, `evaluated_at` | When indexes were built and results evaluated |
| `candidate_pair_key`, `block_rule_ids` | The pair and passes that produced it |
| `candidate_generation_status` | COMPLETE/PROVISIONAL/FAILED per run |
| `source_key_coverage` | Share of profiles eligible for each pass |
| `labels_version`, `evaluation_cohort` | Validation labels and scope |
| `reason_code`, `owner`, `change_ticket` | Incident/rule-change traceability |

Important KPIs:

| KPI | Formula | Why is it needed? |
|---|---|---|
| **Candidate count** | Unique pairs after UNION | Measures scoring workload |
| **Candidate hits by rule** | Pairs emitted by each pass | Spots overly broad or low-yield passes |
| **Reduction ratio** | 1 − unique candidates / possible pairs | Measures search-space shrinkage |
| **Pair completeness** | Labeled true pairs in candidates / all labeled true pairs | Guards blocking-level recall |
| **Candidate precision (with complete labels)** | Labeled true candidates / candidates | Measures purity; never replaces final precision |
| **Record candidate coverage** | Records in ≥1 candidate / applicable records | Spots isolated records; does not mean no true match exists |
| **No-block-key rate** | Records missing all permitted blocking keys / total records | Completeness alert |
| **Hot block max/p95** | Pair counts per block and percentiles | Guards against skew and pair explosions |
| **Pair generation latency** | Time from snapshot readiness to completed candidates | Relates to timeliness |
| **Candidate set churn** | Pairs added/dropped between compatible versions | Detects normalizer/rule shift effects |
| **Downstream unresolved rate** | Candidates remaining in REVIEW / total scored candidates | Operational capacity impact |

Do not confuse **record candidate coverage** with **blocking recall**. Record A can enter candidates by pairing with the wrong person while its **true counterpart is still missed**.

### 17.1. Illustrative alerts

- **HIGH:** pair completeness on the holdout label set drops below the data-owner-approved threshold after a blocking-rule change.
- **HIGH:** a block generates pairs exceeding scoring capacity, slowing the pipeline.
- **WARNING:** no-block-key rate spikes in a new source; possible schema change or normalizer error.
- **WARNING:** candidate count drops sharply while source profile counts stay flat; key-mapping bug may be **dropping matches**.
- **UNKNOWN:** label source lacks reliability to measure recall impact; collect additional labeled samples.

Do not set system-wide thresholds solely from the 6×7 sample data. Production thresholds must reflect risk, SLAs, capacity, and the cost of missed true matches.

## 18. Incremental Matching, Backfill, and Timeliness

If 1,000 new profiles arrive every hour, you do not always need to regenerate all candidates system-wide. You can:

1. Record **new or changed entities/records**, along with versions and snapshots.
2. Recompute **changed blocking keys**.
3. Update **index B** for old and new keys.
4. Generate candidates involving affected records.
5. Expire or mark old pairs no longer generated under current rules per policy.
6. Run scorer/review and publish results with `run_id`, version, and lineage.

### 18.1. Risks of stale indexes

If A3 just moved DN → HUE while B has not been re-indexed, a city-based rule may:

- Emit false pairs from stale values.
- Miss new pairs that should have been found.
- Yield non-reproducible outcomes when the two sides update at different times.

**Pin snapshots** of both sources or explicitly document eventual consistency policies. Every evaluation must know **at which point in time** blocking keys were valid. For late-arriving sources, emit **PROVISIONAL** outcomes and recompute after watermark/grace once data arrives.

### 18.2. When algorithms or policies change

For example, adding an approximate-name pass to recover pairs where both phone and address changed. Never silently replace `blocking_rule_version=v1` with v2 while leaving old findings mixed in:

- Retain v1 candidate set and metrics.
- Run v2 on **the same snapshot and holdout labels** to compare PC, RR, hot blocks, and workload.
- Identify **newly generated** and **dropped** pairs.
- Assess impacts on already decided matches/merges.
- Approve cutover; record `result_version` and rollback procedure.

**A newly discovered candidate after backfill** does not mean past conclusions were "never wrong". Operators must be able to trace why v1 omitted the pair and why v2 emitted it.

## 19. Handling Privacy Risks and False Merges

Entity data typically contains personal information. Candidate generation can expose sensitive attributes if indexes or debug logs write raw names, phone numbers, emails, or addresses directly.

Safeguards:

- Restrict **purpose and access permissions** to data strictly needed for matching.
- Log `person_id`, `candidate_pair_id`, `block_rule_id` instead of printing full PII to logs.
- Enforce retention limits on **candidate caches/indexes** and purge per policy.
- Do not treat **unsalted hashes** of phones/emails as strong anonymization: small-domain values are susceptible to dictionary attacks. Evaluate privacy-preserving linkage methods fitting requirements and partners.
- Do not auto-merge under strong conflicts or insufficient evidence.
- Support **manual review** and record reasons when correcting a bad link.
- Protect consistency if an erroneous link already propagated to downstream tables.

Blocking's benefit is not only saving CPU. It also **limits the scope of data retrieved and compared**, though it never replaces access control, data minimization, and identity governance.

## 20. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Picking tiny blocks purely to boost RR | Drops true matches that changed address/phone | Measure pair completeness on hard cases |
| Treating a candidate as MATCH | Wrongly merges people sharing names or last phone digits | Separate candidate, scoring, and decision stages |
| Relying on one city + birth-year pass | Misses movers or profiles missing birth year | Validated multi-pass/fallback design |
| Using `NULL=NULL` to form blocks | Creates massive blocks of missing-data records | Skip pass when key missing; measure coverage |
| Counting total multi-pass hits as candidate count | Double-counts identical pairs | GROUP BY pair, retain rule-list provenance |
| Using name/phone_last4 as UNIQUE ID | Multiple people can share them | Use grain- and scope-appropriate IDs |
| Changing normalizers without versions | Same snapshot is non-reproducible | Pin versions/golden tests |
| Computing PQ by treating all unlabeled as NON_MATCH | Biased evaluation under partial labels | Audit samples and state limitations |
| Measuring RR without PC | Reports success while dropping true matches | Track both simultaneously |
| Hard-capping blocks without reporting drops | Recall drops silently | Log cap/drop counts and verify PC |
| INNER JOINing matched set and calling it all data | Drops records with zero candidates | Report coverage across full input |
| Clustering by similarity edges without controls | False edges propagate via transitive closure | Review/constraints at entity resolution layer |
| Matching stale index against new snapshot | Missing or invalid candidates | Align index/as-of and rebuild with versions |
| Printing full PII into debug logs | Data exposure risk | Masking/IDs/role-based access |
| Deleting old candidates after rule updates | Cannot explain historical differences | Retain lineage and run-versions per policy |

## 21. Practice Exercises

A system wants to match four profiles from **SRC_X** against five profiles from **SRC_Y**. The contract specifies **cross-source** matching and all true pairs in the example have been verified.

| x_id | city_norm | birth_year | phone_last4 |
|---|---|---:|---|
| **E1** | HCM | 1990 | 1111 |
| **E2** | HN | 1988 | 2222 |
| **E3** | DN | 1992 | 3333 |
| **E4** | HCM | 1979 | 4444 |

| y_id | city_norm | birth_year | phone_last4 |
|---|---|---:|---|
| **F1** | HCM | 1990 | 1111 |
| **F2** | HN | 1988 | 2222 |
| **F3** | HUE | 1992 | 3333 |
| **F4** | HCM | 1990 | 9999 |
| **F5** | HCM | 1980 | 4444 |

The **verified** true matches are `E1–F1`, `E2–F2`, and `E3–F3`. **E4 has no true counterpart** in SRC_Y; F4 and F5 are not the same person as any SRC_X profile.

Apply:

- **P1:** equality on `(city_norm,birth_year)`.
- **P2:** equality on valid `phone_last4`.
- **FINAL:** union both passes, keeping **one row per pair** while preserving multiple `block_rule_ids`.

**Questions**

1. How many pairs exist in the Cartesian product SRC_X × SRC_Y?
2. List the pairs generated by P1 and the pairs generated by P2.
3. List the final candidate set after UNION, overlapping pairs across passes, and **false candidates**.
4. Compute **pair completeness**, **reduction ratio**, and **candidate precision** for P1, P2, and UNION on the fully labeled set.
5. If optimizing strictly for RR, would you pick P1 or P2? Why is that decision flawed?
6. Which pass recovers E3–F3? Why does P1 miss it?
7. Why must E4–F5 not be auto-merged despite `phone_last4=4444`?
8. If SRC_Y has 10,000 HCM/1990 rows and SRC_X has 3,000 rows in the same block, how many candidate hits does P1 produce there? What mitigations are needed?
9. If a new profile lacks `city_norm`, `birth_year`, and `phone_last4`, how should candidate generation handle it?
10. Write a PostgreSQL query or Java code to union multiple passes by **pair key**, preserve generating pass provenance, and propose at least eight audit metadata fields.
11. If only **confirmed true matches** are labeled without verifying other pairs, may candidate precision be calculated by treating unlabeled = NON_MATCH?
12. After adding an approximate-name pass, the candidate set grows from 5 to 9 while true matches retained remain 3. Compute the new RR and explain why PC did not change.

### Suggested Answers

1. \(\,4\times5=\boxed{20}\) comparable pairs.
2. **P1:** E1–F1, E1–F4, E2–F2 → **3 pairs**. **P2:** E1–F1, E2–F2, E3–F3, E4–F5 → **4 pairs**.
3. **UNION = 5 pairs**: E1–F1, E1–F4, E2–F2, E3–F3, E4–F5. Two pairs generated by **both passes** are E1–F1 and E2–F2. Two false candidates are **E1–F4 and E4–F5**.
4. With **3** verified true matches:

   | Strategy | Candidates | True retained | PC | RR | Sample PQ |
   |---|---:|---:|---:|---:|---:|
   | P1 | 3 | 2 | 2/3 = **66.67%** | 1−3/20 = **85%** | 2/3 = **66.67%** |
   | P2 | 4 | 3 | 3/3 = **100%** | 1−4/20 = **80%** | 3/4 = **75%** |
   | UNION | 5 | 3 | 3/3 = **100%** | 1−5/20 = **75%** | 3/5 = **60%** |

5. **P1 has higher RR**, yet drops E3–F3. If missing a real person is costly, P2 or UNION may be preferred. Evaluate risk policy, comparison cost, and labeled evaluation data.
6. **P2** recovers E3–F3 via `phone_last4=3333`; P1 misses it because DN ≠ HUE even though both records are verified as the same entity.
7. Last four digits can collide by chance; name, address, birth date, and other evidence must be compared and verified prior to merging.
8. \(\,3,000\times10,000=\boxed{30,000,000}\) candidate hits. Analyze **hot blocks**, split using reliable attributes, use sorted neighborhood/ANN/fallback, and re-measure recall.
9. Record `NO_BLOCK_KEY/UNKNOWN_CANDIDATE_COVERAGE` rather than placing all NULLs into one block; look up from other permitted sources, route to review, or enrich data, preserving the reason no candidates were emitted.
10. Use `UNION ALL` across passes followed by `GROUP BY (x_id,y_id)` and `ARRAY_AGG(DISTINCT rule)`; or Java `Map<Pair,Set<Rule>>`. Metadata includes `run_id`, `source`, `snapshot_id`, `x_id`, `y_id`, `block_rule_ids`, `blocking_rule_version`, `normalization_version`, `generated_at`, `label_version`, `scoring_status`, `reason_code`.
11. **No.** Missing labels do not prove non-match; evaluate on an audited sample and state label coverage.
12. With 9 pairs out of 20, \(\,RR=1-9/20=\boxed{55\%}\). PC remains **3/3=100%** because no new true match was added, while workload rose from 5 to 9. Check whether the new pass adds value in other cohorts or hard cases.

## 22. Implementation Checklist

- [ ] Locked **target entity, grain, source namespace, cardinality**, and lawful scope.
- [ ] Established **snapshot/as-of** and durable record IDs on both sources.
- [ ] Standardized blocking keys with **versions**, avoiding conflating distinct semantics.
- [ ] Designed **multi-pass** blocking recovering missing fields, moves, or phone changes.
- [ ] Recorded **unique candidate pairs** and generating `block_rule_ids`.
- [ ] Measured **pair completeness + reduction ratio** on a clearly scoped label set.
- [ ] Avoided treating **unlabeled** pairs as NON_MATCH when labels are incomplete.
- [ ] Monitored **hot blocks, record candidate coverage, no-block-key rate, workload**.
- [ ] Established **independent scoring/review**, never merging purely on matching blocking keys.
- [ ] Tested **false merges, hard cases, and quality disparities across sources/cohorts**.
- [ ] Enforced controls for **PII, logging, retention, access permissions, and provenance**.
- [ ] Prepared **rollback, backfill, pinned versions, and downstream reconciliation** for rule changes.

## 23. Key Takeaways

- **Blocking/candidate generation** reduces pairs to compare; it **does not confirm** two records are the same entity.
- Cross-source pair space is **`n×m`**; single-source dedup is **`n(n−1)/2`** when excluding self-pairs and symmetric duplicates.
- Measure **pair completeness** to guard against dropped true matches and **reduction ratio** to control cost; never optimize only one.
- **Multi-pass UNION** recovers matches lost due to missing or changed fields, yet increases pair counts and requires deduplication.
- **Nulls, sentinels, faulty standardization, and hot blocks** can trigger pair explosions or drop valid candidates.
- PostgreSQL uses **blocking-key JOIN + UNION ALL + pair GROUP BY**; Java uses **inverted indexes + Map<Pair,Set<Rule>>**.
- Never use **`phone_last4`, name, or city/birth year** as sole proof to merge; candidates require scoring, authoritative data, and review.
- Every metric, candidate set, and outcome must be tied to **snapshot, version, label set, and as-of** for data profiling, anomaly checks, and reproducibility.

In **DATA_QUALITY**, narrowing candidate pairs balances **entity-discovery power** against **comparison cost**. An effective solution cuts compute load without discarding same-person pairs due to missing, changing, or late-arriving data. Combining multi-pass blocking, transparent recall and reduction metrics, SQL/Java practice, and versioned governance helps pipelines detect duplicate entities reliably while safeguarding **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.
