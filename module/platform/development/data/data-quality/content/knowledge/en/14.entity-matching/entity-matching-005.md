# Combining Multiple Signals into a Match Score

## Lesson Objectives

In the **DATA_QUALITY** module, entity matching (*record linkage*) seeks to answer: **do two records coming from different sources describe the same entity?** For example, CRM records `Nguyễn Minh An` while the support system records `NGUYEN MINH AN`; phone numbers can be standardized to the same format, yet the address has changed. Relying solely on name or phone risks **false merges**, whereas requiring every field to match identically **misses** cases that are truly the same person.

This lesson belongs to the **Entity Matching** chapter, covering **"Combining Multiple Signals into a Match Score"**. We will build a scoring approach that is **transparent and reproducible**, while enforcing constraints on **evidence, key scope, decision thresholds, manual review, and quality control**. This is not merely a problem of producing a number; it is the problem of **making risky, auditable linking decisions**.

After this lesson, learners will be able to:

1. Distinguish **candidate generation/blocking**, **match feature extraction**, **scoring**, **decision classification**, and **entity merging**.
2. Combine name, phone, address, email, and birth date signals in a **weighted score** with explicit rules.
3. Properly handle **missing values**, **disagreeing signals**, **correlated signals**, and **veto evidence (must-not-link)**.
4. Design bands for **auto-link candidate / review required / no link / insufficient evidence**, instead of forcing every pair into true/false.
5. Use **PostgreSQL** and **Java 17+** to score 15 synthetic pairs and compute metrics on independent validation labels.
6. Establish quality gates to curb **false merges**, protect privacy, monitor drift, and govern review outcomes.

## 1. What Problem Does a Match Score Solve?

Imagine two systems holding records:

| Field | CRM – Record A | Support – Record B |
| --- | --- | --- |
| Name | Nguyễn Minh An | NGUYỄN MINH AN |
| Phone number | `0912 345 678` | `+84 912 345 678` |
| Address | Sample Ward 1, City X | Sample Ward 1, City X |
| Email | `an.old@example.invalid` | `an.new@example.invalid` |
| Birth date | Source-provided birth date | Same standardized birth date |

Name, phone, address, and birth date may provide **supporting evidence**, while differing emails **do not necessarily refute** a match because emails change. Yet the converse matters equally: multiple people in a household can share the same address and contact phone number, so multiple matching fields **do not automatically prove the same person**.

In a matching workflow, separate:

1. **Scoping:** what entity type is being compared, across which sources/tenants, and as of when?
2. **Candidate generation:** narrow down pairs to compare using blocking or controlled search.
3. **Standardization and signal extraction:** build features per contract.
4. **Scoring and hard-constraint evaluation:** aggregate evidence and detect authoritative conflicts.
5. **Decisioning:** conditional link candidate, send to review, do not link, or insufficient evidence.
6. **Verification and identity governance:** store evidence, decision version, monitor merge/split errors, and support retraction.

**A high score is a signal to prioritize investigation, not a license to silently rewrite primary/foreign keys.** Particularly with personal and financial data, the cost of a single **wrong person merge** typically outweighs the cost of keeping two profiles pending verification.

## 2. Preparing Signals Before Summing Scores

### 2.1. Do not score raw strings lacking shared semantics

Candidate signals include:

| Signal | Post-standardization representation | Notes |
| --- | --- | --- |
| **Name** | Similarity score `name_similarity` in `[0,1]` | Word order, Vietnamese diacritics, abbreviations, and homonyms need dedicated rules. |
| **Phone** | `phone_equal = true/false/NULL` when country context is sufficient | Matching number does not guarantee same person; numbers can be reassigned. |
| **Address** | `address_equal` based on versioned components/region codes | Same household or building is a correlated signal, not a unique identifier. |
| **Email** | `email_equal` per approved canonicalization contract | Do not strip dots, `+tag`, or alter local-part universally across providers. |
| **Birth date** | `birth_date_equal` when data has matching reliability and granularity | Sensitive personal info; matching birth date alone should not be deemed sufficient evidence. |
| **Verified ID** | `verified_id_conflict` from an authoritative identity system | If two IDs definitely belong to different entities, **veto** despite a high score. |

Distinguish an **observable signal** from a **comparison yielding false**:

- `phone_equal = false`: two comparable numbers exist and **differ**.
- `phone_equal = NULL`: one or both sides **lack a number / failed parsing / lack usage permission**.
- `phone_equal = true`: two standardized representations match, yet **owner is not necessarily confirmed**.

Turning `NULL` into `false` without metadata conflates "different numbers" with "no number". Conversely, dropping all missing fields and re-normalizing by the remaining weights can produce a **100% score from a single field**.

### 2.2. Context matters for every signal

A signal is meaningful only when you know:

- `source_system`, `tenant_id`, and the permitted identity set.
- Standardized form and `normalization_version` of each field.
- Country/locale, timezone, and data units where applicable.
- `observed_at` or `effective_at`: to what point in time does the email/phone/address belong?
- `evidence_source` and `evidence_verified_at`: self-declared by user or verified by an authoritative service?
- Authorization to use the field for matching and retention period.
- Grain: one current profile or a CDC/event version?

Do not compare `0912345678` with `+84912345678` via raw string equality; equally, do not blindly prepend `+84` without country justification. Do not assume code `C100` across two tenants is the same object if namespaces are tenant-scoped.

### 2.3. Tiers of evidence strength

Designs commonly distinguish:

1. **Authoritative strong evidence:** same stable identity issued by a verification system matching namespace and effective window.
2. **Similarity evidence:** similar name, matching phone, matching address, matching email.
3. **Veto evidence:** two verified stable IDs subject to a business **must-not-link** constraint.
4. **Insufficient evidence:** missing data or inability to compare at consistent time/units/locale.

A "well-formatted" signal proves **validity** only; it does not prove **accuracy** or same-entity status. Hence **normalization → evidence assessment → scoring → decision** are distinct stages.

## 3. Candidate Generation (Blocking) Before Scoring

If Set A has 1 million records and Set B has 1 million, comparing all pairs requires \(10^{12}\) comparisons. Blocking finds **pairs worth inspecting** before scoring.

Examples of candidate-generation strategies:

- Same `tenant_id` or tenants **permitted** to reconcile.
- Same country region and standardized name prefix when policy permits.
- Same standardized phone **or** same standardized email, if both signals are authorized for processing.
- Same stable alias or reference key within **one namespace**.
- Approximate name search using index/trigram bounded by `top-k` when suitable libraries exist.

**Never rely on a single overly narrow blocking condition.** Blocking solely on same phone means any customer who just changed numbers **never reaches scoring**, even with strong name and other evidence.

Illustrative flow:

~~~mermaid
flowchart TD
    A["Raw CRM / Support / Order"] --> B["Contract & scope / tenant / consent"]
    B --> C["Canonical fields + provenance"]
    C --> D["Candidate generation / blocking"]
    D --> E["Feature comparison"]
    E --> F["Score + evidence coverage + hard veto"]
    F --> G{"Decision"}
    G -->|AUTO_LINK_CANDIDATE| H["Verification gate / identity governance"]
    G -->|REVIEW| I["Evidence-backed human review"]
    G -->|NO_MATCH| J["Do not merge; retain audit"]
    G -->|INSUFFICIENT / HARD_CONFLICT| K["HOLD / investigate / must-not-link"]
    H --> L["Versioned identity graph"]
    I --> L
    L --> M["Quality metrics / drift / rollback"]
~~~

**Two distinct recall levels:**

- **Candidate-generation recall:** how many truly same-entity pairs entered the candidate pool?
- **Scoring/link recall:** among labeled pairs, how many true matches crossed the linking threshold?

A great score cannot rescue a **true match dropped during blocking**. Measure both, not just precision on generated pairs.

## 4. An Explainable Scoring Formula

### 4.1. Illustrative weights

This lab uses five signals with weights summing to 1:

| Signal | Symbol | Weight |
| --- | --- | ---: |
| Name similarity in 0–1 | \(n\) | **0.25** |
| Phone match | \(p\) | **0.30** |
| Address match | \(a\) | **0.15** |
| Email match | \(e\) | **0.15** |
| Birth date match | \(d\) | **0.15** |
| **Total** | | **1.00** |

Observed booleans map `true → 1`, `false → 0`. Name is represented by a similarity score in `[0,1]` computed upstream using **one fixed method/version**.

**Weighted sum score:**

\[
S=0.25n+0.30p+0.15a+0.15e+0.15d.
\]

If a signal is missing, its contribution to \(S\) is **0**, while simultaneously computing **evidence coverage** \(C\):

\[
C=\sum_{i\in\{\text{name, phone, address, email, dob}\}}
w_i\,\mathbf{1}(x_i\ \text{is observed}).
\]

That means:

- Observed `false`: contributes 0 to score, yet its weight **still counts toward coverage**.
- Unobserved `NULL`: contributes 0 to score **and** does not add to coverage.

The illustrative policy requires **\(C\geq0.70\)** for sufficient evidence before returning one of the three score-based conclusions. This coverage threshold is an **assumed policy**, not a universal constant across domains.

### 4.2. Why not divide by the remaining observed weights?

Suppose a pair has only an **exact name match** while phone, address, email, and birth date are all missing:

- `score = 0.25`.
- `coverage = 0.25`.
- **INSUFFICIENT_EVIDENCE**, even though the single observed name signal matches 100%.

Re-normalizing \(0.25/0.25=1.00\) and calling it a "100% match" would cause the system to auto-merge people solely on **matching names**.

Probabilistic models exist that handle missing features using dedicated mechanisms, yet they require **training/calibration and validation**; never treat weight-normalized scores as probabilities.

### 4.3. This score is not a probability

`S = 0.90` means the **formula score** equals 0.90; **it does not mean a 90% probability that the two records represent the same person**. Interpreting a score as a probability requires trusted labels, representative distributions, probability *calibration*, and post-deployment monitoring.

The weights above are for training only, not a default production configuration. Real systems must account for natural collision rates, standardization errors, signal correlation, provenance, and error costs.

## 5. Designing Decisions from Score, Coverage, and Vetoes

An illustrative policy:

| Priority | Condition | Decision | Meaning |
| --- | --- | --- | --- |
| 1 | `same_scope = false` | **OUT_OF_SCOPE** | Forbidden from comparison/merging per contract scope. |
| 2 | `verified_id_conflict = true` | **HARD_CONFLICT** | Evidence prohibits merging, **even with high score**. |
| 3 | `evidence_coverage < 0.70` | **INSUFFICIENT_EVIDENCE** | Not enough evidence; do not force NO_MATCH. |
| 4 | `score >= 0.85` | **AUTO_LINK_CANDIDATE** | Candidate for automatic linking only **if additional gates pass**. |
| 5 | `0.60 <= score < 0.85` | **REVIEW** | Route to human or trusted verification workflow. |
| 6 | `score < 0.60` | **NO_MATCH** | Not proposed for merging under current policy; does not assert absolute non-identity. |

**Order is critical.** A pair scoring 0.95 that is **vetoed** by verified-ID conflict must go to `HARD_CONFLICT` before evaluating thresholds. Never place `CASE WHEN score >= 0.85 THEN MATCH` first and accidentally bypass vetoes.

**AUTO_LINK_CANDIDATE differs from MERGE_EXECUTED.** For sensitive or high-impact data, additional checks—absence of must-not-link constraints, identity graph uniqueness, source verification, and minimum trust—may be required before executing a merge. Never rewrite raw data PK/FKs based on a heuristic score alone.

### 5.1. False positives and false negatives carry different costs

- **False positive:** two different people treated as one; consequences can include sending info to the wrong person, mixing transactions, and wrong access permissions.
- **False negative:** the same person left unlinked; consequences can include duplicate CRM profiles, missed support context, and extra operational overhead.
- **Review:** human effort, latency, and risk of inconsistent judgments.
- **HOLD:** delays publication or linking while preserving explicit uncertainty.

Raising the threshold from 0.85 to 0.90 may reduce auto-links while increasing review volume. Never pick thresholds arbitrarily just to hit a "fewer reviews" target; choose based on **acceptable false-merge limits and business cost**.

### 5.2. Correlation and non-independent evidence

Name and email often share the same name string; address and phone number can be shared within a household. If an additive scoring model treats all signals as independent, evidence can be **double-counted**.

Mitigations:

1. Inspect correlation matrices, common-value frequencies, and per-source characteristics.
2. Downweight or group signals originating from the same root source.
3. Never let shared phones, shared emails, or shared addresses act as "unique keys".
4. Enforce hard constraints on governed identity evidence.
5. Evaluate false positives across source segments, tenants, countries, and signal completeness bands.
6. Calibrate thresholds using independent labels; preserve a review path under uncertainty.

**Additive scoring only illustrates how signals combine**; it does not replace domain assessment or purpose-built discriminative models.

## 6. PostgreSQL Example: Scoring 15 Candidate Pairs

The snippets below use **PostgreSQL** and run sequentially in **the same session** because they create temporary tables. All IDs, features, and labels are **synthetic**; no real personal data is present.

To isolate signal combination, we assume upstream has already:

- Generated candidate pairs via controlled blocking.
- Standardized fields per source/country/tenant and approved rules.
- Computed `name_similarity` in 0–1 via a fixed algorithm.
- Converted the remaining four signals to `true`, `false`, or `NULL` per actual observed evidence.
- Determined `verified_id_conflict` from an **authoritative** source, not inferred from differing phone/email.
- Verified whether the pair lies within permitted scope.

This SQL **does not attempt to demonstrate how name similarity is computed**; that belongs to feature extraction with its own versioning/tests.

### 6.1. Create the candidate pairs table

~~~sql
CREATE TEMP TABLE match_pairs (
    pair_id                    text PRIMARY KEY,
    left_entity_id             text NOT NULL,
    right_entity_id            text NOT NULL,
    same_scope                 boolean NOT NULL,
    name_similarity            numeric(4, 3),
    phone_equal                boolean,
    address_equal              boolean,
    email_equal                boolean,
    birth_date_equal           boolean,
    verified_id_conflict       boolean NOT NULL DEFAULT false,
    CHECK (
        name_similarity IS NULL
        OR name_similarity BETWEEN 0 AND 1
    )
);

INSERT INTO match_pairs (
    pair_id, left_entity_id, right_entity_id,
    same_scope, name_similarity, phone_equal,
    address_equal, email_equal, birth_date_equal,
    verified_id_conflict
) VALUES
    ('P01','A01','B01',true, 1.000, true,  true,  true,  true,  false),
    ('P02','A02','B02',true, 0.900, true,  true,  false, true,  false),
    ('P03','A03','B03',true, 1.000, true,  true,  true,  false, true ),
    ('P04','A04','B04',true, 0.800, true,  true,  NULL,  NULL,  false),
    ('P05','A05','B05',true, 1.000, NULL,  NULL,  NULL,  NULL,  false),
    ('P06','A06','B06',true, 0.900, true,  false, true,  true,  false),
    ('P07','A07','B07',true, 0.000, false, true,  false, false, false),
    ('P08','A08','B08',true, 1.000, true,  true,  NULL,  true,  false),
    ('P09','A09','B09',false,1.000, true,  true,  true,  true,  false),
    ('P10','A10','B10',true, 0.600, true,  true,  true,  true,  false),
    ('P11','A11','B11',true, 0.900, NULL,  true,  true,  true,  false),
    ('P12','A12','B12',true, 1.000, true,  false, true,  true,  false),
    ('P13','A13','B13',true, 0.550, false, true,  false, true,  false),
    ('P14','A14','B14',true, 0.950, true,  NULL,  true,  NULL,  false),
    ('P15','A15','B15',true, 1.000, NULL,  NULL,  true,  NULL,  false);
~~~

`left_entity_id`/`right_entity_id` act as **input record identifiers** in the fixture, not approved canonical IDs. Each pair has a stable `pair_id`; in production, enforce pair uniqueness by `(source, namespace, min(record_id), max(record_id), snapshot_version)` for undirected matching to prevent emitting both directions of the same pair.

### 6.2. Compute score and coverage independently

~~~sql
CREATE TEMP VIEW match_evaluations AS
WITH features AS (
    SELECT
        p.*,
        (
            COALESCE(p.name_similarity, 0) * 0.25
            + CASE WHEN p.phone_equal IS TRUE
                   THEN 0.30::numeric ELSE 0::numeric END
            + CASE WHEN p.address_equal IS TRUE
                   THEN 0.15::numeric ELSE 0::numeric END
            + CASE WHEN p.email_equal IS TRUE
                   THEN 0.15::numeric ELSE 0::numeric END
            + CASE WHEN p.birth_date_equal IS TRUE
                   THEN 0.15::numeric ELSE 0::numeric END
        ) AS raw_score,
        (
            CASE WHEN p.name_similarity IS NOT NULL
                 THEN 0.25::numeric ELSE 0::numeric END
            + CASE WHEN p.phone_equal IS NOT NULL
                   THEN 0.30::numeric ELSE 0::numeric END
            + CASE WHEN p.address_equal IS NOT NULL
                   THEN 0.15::numeric ELSE 0::numeric END
            + CASE WHEN p.email_equal IS NOT NULL
                   THEN 0.15::numeric ELSE 0::numeric END
            + CASE WHEN p.birth_date_equal IS NOT NULL
                   THEN 0.15::numeric ELSE 0::numeric END
        ) AS observed_weight
    FROM match_pairs p
)
SELECT
    f.*,
    ROUND(f.raw_score, 4) AS match_score,
    ROUND(f.observed_weight, 4) AS evidence_coverage,
    CASE
        WHEN f.same_scope IS FALSE
            THEN 'OUT_OF_SCOPE'
        WHEN f.verified_id_conflict IS TRUE
            THEN 'HARD_CONFLICT'
        WHEN f.observed_weight < 0.70
            THEN 'INSUFFICIENT_EVIDENCE'
        WHEN f.raw_score >= 0.85
            THEN 'AUTO_LINK_CANDIDATE'
        WHEN f.raw_score >= 0.60
            THEN 'REVIEW'
        ELSE 'NO_MATCH'
    END AS match_decision
FROM features f;

SELECT
    pair_id,
    match_score,
    evidence_coverage,
    verified_id_conflict,
    match_decision
FROM match_evaluations
ORDER BY pair_id;
~~~

**Why use `numeric` instead of `float` in the fixture?** To test threshold **0.85** reproducibly without binary floating-point representation discrepancies. Scores should still be stored with `scoring_policy_version` and rounding precision; in real systems, do not compare thresholds on post-rounded values if policy specifies comparing raw scores.

### 6.3. Comparing sample outcomes

| Pair | Score | Coverage | Decision | Explanation |
| --- | ---: | ---: | --- | --- |
| P01 | **1.0000** | 1.00 | AUTO_LINK_CANDIDATE | All five signals match. |
| P02 | **0.8250** | 1.00 | REVIEW | Email differs; remaining evidence supports. |
| P03 | **0.8500** | 1.00 | HARD_CONFLICT | Conflicting verified ID; **veto** beats score. |
| P04 | **0.6500** | 0.70 | REVIEW | Email and birth date unobserved; still meets minimum coverage. |
| P05 | **0.2500** | 0.25 | INSUFFICIENT_EVIDENCE | Only name matches. |
| P06 | **0.8250** | 1.00 | REVIEW | High score yet contains a disagreeing signal. |
| P07 | **0.1500** | 1.00 | NO_MATCH | Only address matches. |
| P08 | **0.8500** | 0.85 | AUTO_LINK_CANDIDATE | Email missing, remaining signals suffice. |
| P09 | **1.0000** | 1.00 | OUT_OF_SCOPE | Prohibited from linking despite identical signals. |
| P10 | **0.9000** | 1.00 | AUTO_LINK_CANDIDATE | Very high score, yet illustrative labels show **false positive**. |
| P11 | **0.6750** | 0.70 | REVIEW | Phone missing; not assumed different number. |
| P12 | **0.8500** | 1.00 | AUTO_LINK_CANDIDATE | Address differs; other signals support. |
| P13 | **0.4375** | 1.00 | NO_MATCH | Name only partially similar; most other signals disagree. |
| P14 | **0.6875** | 0.70 | REVIEW | Address and birth date missing; name/phone/email support. |
| P15 | **0.4000** | 0.40 | INSUFFICIENT_EVIDENCE | Name and email match, yet too many fields missing. |

The test suite **intentionally includes pair P10 scoring 0.90 that actually represents different people**. This illustrates what happens when phone, address, and email are shared within a household or organization, or copied. No simple additive scoring formula guarantees zero errors.

### 6.4. Profiling decisions and missing evidence

~~~sql
SELECT
    match_decision,
    COUNT(*) AS pair_count
FROM match_evaluations
GROUP BY match_decision
ORDER BY match_decision;

SELECT
    COUNT(*) AS candidate_pairs,
    COUNT(*) FILTER (
        WHERE same_scope
    ) AS in_scope_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'AUTO_LINK_CANDIDATE'
    ) AS auto_link_candidates,
    COUNT(*) FILTER (
        WHERE match_decision = 'REVIEW'
    ) AS review_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'NO_MATCH'
    ) AS no_match_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'INSUFFICIENT_EVIDENCE'
    ) AS insufficient_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'HARD_CONFLICT'
    ) AS hard_conflicts,
    COUNT(*) FILTER (
        WHERE match_decision = 'OUT_OF_SCOPE'
    ) AS out_of_scope_pairs
FROM match_evaluations;
~~~

Results: **15 pairs**, including **14 in-scope pairs**, **4 AUTO_LINK_CANDIDATE**, **5 REVIEW**, **2 NO_MATCH**, **2 INSUFFICIENT_EVIDENCE**, **1 HARD_CONFLICT**, and **1 OUT_OF_SCOPE**.

Do not sum "phone missing" and "DOB missing" counts and call it the number of defective pairs; one pair can miss multiple fields. To count pairs lacking sufficient evidence, use `match_decision` itself or `COUNT(DISTINCT pair_id)`.

### 6.5. Persisting scoring provenance and versions

Real tables/views should include:

| Field | Example | Purpose |
| --- | --- | --- |
| `pair_id`, `left_ref`, `right_ref` | P10, two-source record IDs | Track generated and reviewed pairs. |
| `candidate_generator_version` | `blocking@v3` | Analyze recall shifts when updating blocking. |
| `feature_version` | `signals@v2` | Reproduce parsing/standardization/name similarity. |
| `scoring_policy_version` | `weighted@v1` | Know which weights/thresholds were applied. |
| `match_score`, `evidence_coverage` | 0.9000 / 1.0000 | Score and evidence sufficiency. |
| `hard_conflict_reason` | `VERIFIED_ID_CONFLICT` | Evidence forbidding merge. |
| `decision` | `AUTO_LINK_CANDIDATE` | Rule-engine decision, not yet merged. |
| `evaluation_as_of`, `input_snapshot_ids` | Timestamp, snapshot list | Reconstruct results at a point in time. |
| `review_status`, `reviewer_reference` | `APPROVED/REJECTED/PENDING` | Review workflow and auditing. |

In the example, numeric features are populated directly. Real systems should also store **provenance and timestamps for each individual field**, not just the five comparison values.

## 7. Evaluating Against Independent Validation Labels

### 7.1. Never use "ground truth labels" as scoring inputs

To measure model errors, you need a set of **same-entity/different-entity labels** verified by an independent process. Never use the score's own output as ground truth, and never use test labels to tune weights and then claim an independent test.

Create a **synthetic** label table for 12 pairs. P05/P15 lack sufficient evidence and P09 is out of scope, so they **have no labels in this example**.

~~~sql
CREATE TEMP TABLE reviewed_pair_labels (
    pair_id text PRIMARY KEY REFERENCES match_pairs(pair_id),
    same_entity boolean NOT NULL,
    review_source text NOT NULL
);

INSERT INTO reviewed_pair_labels VALUES
    ('P01', true,  'synthetic-independent-review'),
    ('P02', true,  'synthetic-independent-review'),
    ('P03', false, 'synthetic-independent-review'),
    ('P04', true,  'synthetic-independent-review'),
    ('P06', false, 'synthetic-independent-review'),
    ('P07', false, 'synthetic-independent-review'),
    ('P08', true,  'synthetic-independent-review'),
    ('P10', false, 'synthetic-independent-review'),
    ('P11', true,  'synthetic-independent-review'),
    ('P12', true,  'synthetic-independent-review'),
    ('P13', false, 'synthetic-independent-review'),
    ('P14', true,  'synthetic-independent-review');
~~~

There are **12 labeled pairs**, comprising **7 truly same-entity pairs** and **5 different-entity pairs** in the fixture. Pair P10 is a **false positive** for the automatic threshold.

### 7.2. Precision of automatic link proposals

~~~sql
WITH labeled AS (
    SELECT
        e.pair_id,
        e.match_decision,
        l.same_entity
    FROM match_evaluations e
    JOIN reviewed_pair_labels l
      ON l.pair_id = e.pair_id
)
SELECT
    COUNT(*) AS labeled_pairs,
    COUNT(*) FILTER (
        WHERE same_entity
    ) AS true_matching_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'AUTO_LINK_CANDIDATE'
    ) AS auto_link_pairs,
    COUNT(*) FILTER (
        WHERE match_decision = 'AUTO_LINK_CANDIDATE'
          AND same_entity
    ) AS auto_link_true_positives,
    COUNT(*) FILTER (
        WHERE match_decision = 'AUTO_LINK_CANDIDATE'
          AND NOT same_entity
    ) AS auto_link_false_positives,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE match_decision = 'AUTO_LINK_CANDIDATE'
              AND same_entity
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE match_decision = 'AUTO_LINK_CANDIDATE'
            ), 0
        ), 2
    ) AS auto_link_precision_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE match_decision = 'AUTO_LINK_CANDIDATE'
              AND same_entity
        ) / NULLIF(
            COUNT(*) FILTER (WHERE same_entity), 0
        ), 2
    ) AS auto_link_recall_on_labeled_pct,
    COUNT(*) FILTER (
        WHERE match_decision = 'REVIEW'
    ) AS review_queue_pairs
FROM labeled;
~~~

Results:

| Metric | Value |
| --- | ---: |
| `labeled_pairs` | **12** |
| `true_matching_pairs` | **7** |
| `auto_link_pairs` | **4** |
| `auto_link_true_positives` | **3** |
| `auto_link_false_positives` | **1** |
| `auto_link_precision_pct` | **3/4 = 75%** |
| `auto_link_recall_on_labeled_pct` | **3/7 ≈ 42.86%** |
| `review_queue_pairs` | **5** |

Notable takeaway: **4 auto-link pairs with 1 wrong** under synthetic labels yields only **75% precision**. For domains with high false-merge risk, this **fails safety for automatic merging**. Never cite "4 high-scoring pairs" as proof of system accuracy.

**Recall interpretation here is bounded:** it measures only the **share of labeled true matches among the 12 generated pairs** that received an auto-link proposal. It **does not measure** truly matching pairs dropped during candidate generation. Never call 42.86% system-wide recall.

### 7.3. Evaluating review and conflict cases

~~~sql
SELECT
    e.match_decision,
    l.same_entity,
    COUNT(*) AS labeled_pairs
FROM match_evaluations e
JOIN reviewed_pair_labels l
  ON l.pair_id = e.pair_id
GROUP BY e.match_decision, l.same_entity
ORDER BY e.match_decision, l.same_entity;
~~~

Among the 5 `REVIEW` pairs, **4 are same-entity** (P02, P04, P11, P14) and **1 is different-entity** (P06). This demonstrates why keeping a review queue matters and **not calling every REVIEW a scoring error**; review prevents blind merging when evidence is inconclusive.

P03 is `HARD_CONFLICT`: score 0.85, yet verified label is different entities. Checking thresholds before conflict checks would make P03 an additional false positive.

### 7.4. Precision, recall, and coverage are not interchangeable

| Metric | Numerator/denominator | Limitation |
| --- | --- | --- |
| **Auto-link precision** | True matches in labeled auto-links / labeled auto-links | Sensitive to representativeness and labeling selection. |
| **Auto-link recall in candidate set** | Auto-linked true matches / all labeled true matches in candidate set | Does not measure true matches never generated as candidates. |
| **Candidate recall** | Generated true pairs / all true pairs in broad benchmark | Requires ground truth prior to or independent of blocking. |
| **Review rate** | REVIEW pairs / in-scope pairs | Measures operational cost, not automation quality. |
| **Insufficient-evidence rate** | Pairs lacking coverage / in-scope pairs | Measures feature/evidence completeness. |
| **False merge count** | Merged links confirmed incorrect | Real incident metric, not just offline metric. |
| **Time-to-resolution** | From entering REVIEW/HOLD until trusted decision | Relates to timeliness/SLA. |

If the denominator is 0, the metric is **N/A/undefined**, never auto-reported as 100%. Across multiple tenants/partitions, sum **TP/FP counts** first before dividing; never average percentages across differently sized cohorts.

## 8. Threshold Dependence, Coverage, and Calibration

### 8.1. Thresholds should not be fixed defaults

In the example:

- At `0.85`: 4 pairs are proposed for auto-link (1 of which is different entities).
- Raising the threshold to `0.95`: in the fixture only P01 remains above threshold, filtering out other proposals, yet that **does not prove** every pair above 0.95 in real data is correct.
- Lowering the threshold to `0.80`: P02/P06 enter auto-link; P06 is a different-entity pair in the synthetic label set.

When picking thresholds, use a separate validation set, inspect PR curves across cohorts, and check **false positive rate at expected operational volume**. Some organizations use **two thresholds** with an abstain/review band in between; cutoffs must reflect concrete costs rather than peak F1 alone.

### 8.2. A weighted score must not be called a probability

If you need an estimate \(P(\text{same entity}\mid\text{signals})\), use a probabilistic or machine learning model and then verify:

- **Calibration:** among pairs predicted with 0.9 probability, are roughly 90% truly the same entity on a matching validation set?
- **Class imbalance:** the base rate of same-person pairs in candidates differs drastically from random all-pairs.
- **Sampling bias:** labeling only high-scoring pairs misses false negatives and candidate recall.
- **Group drift:** shifts in naming, devices, sources, countries, partners, addresses, or contact-sharing habits.
- **Concept drift:** meaning of a field or business rule changes.
- **Cost:** false merges can be far worse than missed links.

Do not display a raw `0.90` score as `90% probability` on dashboards, risk reports, or review UIs. For heuristic scores, display **score/threshold/policy version**.

### 8.3. Avoid training on the system's own decisions

Feeding auto-linked pairs back as "true" training labels reinforces existing mistakes. For independent evaluation:

1. Sample across high-, mid-, and low-score pairs plus **pairs outside blocking**.
2. Maintain an independent labeling process with trusted evidence and reviewer tie-breaking rules.
3. Split train/validation/test by time, entity, and source to prevent leakage.
4. Keep the test set untouched while tuning thresholds.
5. Version features, scores, and ground truth per evaluation run.
6. Avoid labels relying on post-decision information unless explicitly marked as retrospective evaluation.

## 9. Handling Insufficient Evidence and Veto Signals

### 9.1. NULL, disagreement, and unverified states

An anti-guessing design:

| Case | Sound handling |
| --- | --- |
| Phone missing in one source | `phone_equal=NULL`, coverage drops, not treated as disagreement evidence. |
| Phone present in both sources and differs | `phone_equal=false`, coverage still includes that weight. |
| Name matches while all other signals missing | `INSUFFICIENT_EVIDENCE`, never auto-merge. |
| Same address yet differing name/identifier | Single supporting signal; `NO_MATCH` or REVIEW per policy. |
| Two verified stable IDs belong to different entities | `HARD_CONFLICT` even when score is high; enforce must-not-link. |
| Pair spans tenants prohibited by contract | `OUT_OF_SCOPE` before scoring turns into a decision. |
| Two phone numbers match yet past reassignment window | Needs ownership/verification history; do not infer same person. |
| Signals come from mismatched snapshot times | `UNKNOWN_EVIDENCE`/HOLD if unable to align context. |

Every decision should carry **reason codes**. A pair may simultaneously lack phone, have differing email, and hold an old address; a combined score hides why without per-feature states.

### 9.2. Vetoes must come from trustworthy evidence

`verified_id_conflict` in the fixture is assumed to originate from an authoritative identity issuer. Do not raise this flag merely because:

- Two phone numbers differ.
- Two addresses differ.
- Two emails differ.
- Two names differ in diacritics.
- Two customer codes come from sources with different namespaces.

Those attributes can change or fail to disprove same-person identity. A **hard veto** requires a defined contract, `evidence_id`, effective period, provenance, and an appeal/correction process when reference sources err.

### 9.3. Do not treat missing evidence as zero and call it NO_MATCH

If using only score \(S\) with threshold 0.60 and omitting coverage, P05/P15 receive `NO_MATCH` due to low score. That turns **unknown** into a "different person" conclusion. The example uses `INSUFFICIENT_EVIDENCE` to preserve unobserved cases, surfacing **data completeness gaps** rather than mistaking them for identity truth.

## 10. Java 17+: Scoring Engine Consistent with SQL

The Java 17+ snippet below uses the **standard library** and `BigDecimal` to compute scores accurately over decimal weights. Inputs are **standardized signals** containing no raw names/phones/emails. Returned states reflect **heuristic decisions** without mutating the identity graph.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

public class MultiSignalEntityMatcher {
    enum Decision {
        AUTO_LINK_CANDIDATE,
        REVIEW,
        NO_MATCH,
        INSUFFICIENT_EVIDENCE,
        HARD_CONFLICT,
        OUT_OF_SCOPE,
        INVALID_FEATURES
    }

    record Pair(
        String pairId,
        boolean sameScope,
        BigDecimal nameSimilarity,
        Boolean phoneEqual,
        Boolean addressEqual,
        Boolean emailEqual,
        Boolean birthDateEqual,
        boolean verifiedIdConflict
    ) {}

    record Result(
        Decision decision,
        BigDecimal score,
        BigDecimal evidenceCoverage,
        String reasonCode
    ) {}

    static final BigDecimal NAME_WEIGHT = new BigDecimal("0.25");
    static final BigDecimal PHONE_WEIGHT = new BigDecimal("0.30");
    static final BigDecimal ADDRESS_WEIGHT = new BigDecimal("0.15");
    static final BigDecimal EMAIL_WEIGHT = new BigDecimal("0.15");
    static final BigDecimal DOB_WEIGHT = new BigDecimal("0.15");
    static final BigDecimal MIN_COVERAGE = new BigDecimal("0.70");
    static final BigDecimal AUTO_THRESHOLD = new BigDecimal("0.85");
    static final BigDecimal REVIEW_THRESHOLD = new BigDecimal("0.60");

    static BigDecimal binaryContribution(Boolean value, BigDecimal weight) {
        return Boolean.TRUE.equals(value) ? weight : BigDecimal.ZERO;
    }

    static BigDecimal observedWeight(Object value, BigDecimal weight) {
        return value == null ? BigDecimal.ZERO : weight;
    }

    static Result evaluate(Pair p) {
        if (p == null || p.pairId() == null || p.pairId().isBlank()
                || (p.nameSimilarity() != null
                    && (p.nameSimilarity().compareTo(BigDecimal.ZERO) < 0
                        || p.nameSimilarity().compareTo(BigDecimal.ONE) > 0))) {
            return new Result(
                Decision.INVALID_FEATURES,
                BigDecimal.ZERO, BigDecimal.ZERO,
                "INVALID_INPUT_OR_NAME_SIMILARITY"
            );
        }

        BigDecimal score =
            (p.nameSimilarity() == null ? BigDecimal.ZERO
                : p.nameSimilarity().multiply(NAME_WEIGHT))
            .add(binaryContribution(p.phoneEqual(), PHONE_WEIGHT))
            .add(binaryContribution(p.addressEqual(), ADDRESS_WEIGHT))
            .add(binaryContribution(p.emailEqual(), EMAIL_WEIGHT))
            .add(binaryContribution(p.birthDateEqual(), DOB_WEIGHT));

        BigDecimal coverage =
            observedWeight(p.nameSimilarity(), NAME_WEIGHT)
            .add(observedWeight(p.phoneEqual(), PHONE_WEIGHT))
            .add(observedWeight(p.addressEqual(), ADDRESS_WEIGHT))
            .add(observedWeight(p.emailEqual(), EMAIL_WEIGHT))
            .add(observedWeight(p.birthDateEqual(), DOB_WEIGHT));

        // Gate order mirrors CASE in PostgreSQL.
        Decision decision;
        String reason;
        if (!p.sameScope()) {
            decision = Decision.OUT_OF_SCOPE;
            reason = "SCOPE_NOT_ALLOWED";
        } else if (p.verifiedIdConflict()) {
            decision = Decision.HARD_CONFLICT;
            reason = "VERIFIED_ID_MUST_NOT_LINK";
        } else if (coverage.compareTo(MIN_COVERAGE) < 0) {
            decision = Decision.INSUFFICIENT_EVIDENCE;
            reason = "FEATURE_COVERAGE_TOO_LOW";
        } else if (score.compareTo(AUTO_THRESHOLD) >= 0) {
            decision = Decision.AUTO_LINK_CANDIDATE;
            reason = "HIGH_HEURISTIC_SCORE";
        } else if (score.compareTo(REVIEW_THRESHOLD) >= 0) {
            decision = Decision.REVIEW;
            reason = "REVIEW_BAND";
        } else {
            decision = Decision.NO_MATCH;
            reason = "BELOW_REVIEW_BAND";
        }

        return new Result(
            decision,
            score.setScale(4, RoundingMode.HALF_UP),
            coverage.setScale(4, RoundingMode.HALF_UP),
            reason
        );
    }

    public static void main(String[] args) {
        List<Pair> cases = List.of(
            // P01: all signals match
            new Pair("P01", true, new BigDecimal("1.000"),
                true, true, true, true, false),
            // P03: score 0.85, must hit hard veto
            new Pair("P03", true, new BigDecimal("1.000"),
                true, true, true, false, true),
            // P05: name match only, coverage 0.25
            new Pair("P05", true, new BigDecimal("1.000"),
                null, null, null, null, false),
            // P10: score 0.90 yet still potentially wrong
            new Pair("P10", true, new BigDecimal("0.600"),
                true, true, true, true, false)
        );

        cases.stream().map(MultiSignalEntityMatcher::evaluate)
            .forEach(System.out::println);

        // P01 = AUTO_LINK_CANDIDATE (1.0000; 1.0000)
        // P03 = HARD_CONFLICT      (0.8500; 1.0000)
        // P05 = INSUFFICIENT_EVIDENCE (0.2500; 0.2500)
        // P10 = AUTO_LINK_CANDIDATE (0.9000; 1.0000)
    }
}
~~~

### 10.1. What the sample Java code does not do yet

- Does not compute name similarity from Unicode strings; requires a dedicated versioned feature extractor with consistent normalization and tests.
- Does not query an identity source to verify `verifiedIdConflict`.
- Does not compute calibrated probabilities or resolve signal correlations.
- Does not compute pair blocking recall or govern independent labels.
- Does not execute merges or update FKs; that is a **separate process with transactions, auditing, and rollback**.
- Does not check snapshot time skew, missing evidence metadata, consent, or upstream quality; those gaps must be gated before calling the scorer.

A production API should return **feature values, missingness indicators, source reliability, score, coverage, veto reasons, policy version, and decision**, not just a boolean `same_person`.

## 11. Grouping Pairs into Entity Clusters: Not Just Pairwise

Pairwise match outputs are **edges** in a graph. Forming identities from edges requires additional rules.

Suppose:

- A scores high with B.
- B scores high with C.
- A scores low with C, or A and C have **must-not-link** evidence.

Simply running *connected components* merges all three records into **one cluster**, even when A and C conflict. Transitivity of **similarity** does not guarantee transitivity of **verified same-entity decisions**.

Before forming clusters:

1. Check that all edges are approved, not just high-scoring.
2. Detect **must-not-link** between any two nodes in the proposed cluster.
3. Verify same namespace or permitted cross-namespace rules.
4. Check **cardinality**: may there be one current profile per source or more?
5. Prevent **merge cycles**, duplicate canonical IDs, and temporal alias conflicts.
6. Retain `original_record_id`, `source_system`, `cluster_version`, and lineage to split later if wrong.
7. Run downstream reconciliation: order counts, monetary totals, customer support, access rights, and no unexpected record loss or multiplication.

**Do not rewrite raw IDs on `AUTO_LINK_CANDIDATE` alone.** Prefer a versioned identity bridge; merge decisions require approval workflows and reversal procedures when mistakes occur.

## 12. Quality Gates and Review Workflows

### 12.1. Risk-based gates

| Situation | Match status | Operational decision |
| --- | --- | --- |
| High score, sufficient coverage, yet **no independent accuracy evaluation** | AUTO_LINK_CANDIDATE | **HOLD auto-merge** until policy/validation passes. |
| Vetoing verified ID present | HARD_CONFLICT | **BLOCK** merge and record must-not-link. |
| Out-of-scope cross-tenant | OUT_OF_SCOPE | **BLOCK** linking across that scope. |
| Low coverage | INSUFFICIENT_EVIDENCE | **HOLD** and gather evidence; do not call NO_MATCH. |
| Score in REVIEW band | REVIEW | Review via evidence bundle, with reviewer and SLA. |
| Low score, sufficient coverage | NO_MATCH | Do not merge under current policy; re-evaluate if new data arrives. |
| Model false-positive rate exceeds limit | Model gate **BLOCK** | Do not enable auto-link; adjust weights, thresholds, blocking, and tests. |
| Conflict within identity cluster | Cluster **BLOCK** | Do not publish new cluster until resolved. |

In the fixture, automatic proposal precision is only **75%**. If business policy demands **at least 99.5% auto-link precision on a trusted validation set**, this example **fails**. Note: 12 synthetic labels are far too few to certify a production SLO; this solely illustrates data-driven gating rather than intuition.

### 12.2. Human review needs evidence, not just scores

Within access limits, the review UI should display:

- Record refs for both sides, source, and snapshot version.
- Individual standardized features, **not necessarily full raw PII**.
- Which signals matched/differed/were missing, their reliability, and timestamps.
- Score, coverage, policy version, hard vetoes, and must-not-link constraints.
- Authoritative identity evidence, dispute history, or collision risks.
- Options `SAME_ENTITY`, `DIFFERENT_ENTITY`, `INSUFFICIENT_EVIDENCE`, and reasons.
- Reviewer, timestamp, second-level approval for high impact, and appeal/rollback mechanism.

Never force reviewers to "pick yes/no" when evidence is lacking. **INSUFFICIENT_EVIDENCE** must remain a valid choice.

### 12.3. Audit trail for a decision

A decision record should include:

~~~json
{
  "pair_id": "P10",
  "left_ref": "CRM/A10",
  "right_ref": "SUPPORT/B10",
  "scoring_policy_version": "weighted-demo-v1",
  "feature_version": "signals-demo-v1",
  "match_score": 0.9,
  "evidence_coverage": 1.0,
  "decision": "AUTO_LINK_CANDIDATE",
  "identity_merge_executed": false,
  "verification_status": "PENDING_INDEPENDENT_REVIEW",
  "reason_codes": ["HIGH_HEURISTIC_SCORE"],
  "evaluation_as_of": "2026-12-10T10:00:00Z"
}
~~~

In the example, **P10 has different-entity ground truth**, so subsequent QA must transition the proposal to **REJECTED/MUST_NOT_LINK** via an audited decision without wiping score history. Future re-evaluations must record a **new policy version/evidence snapshot** rather than editing past evaluations to look error-free.

## 13. Monitoring Drift and Impact on Quality Dimensions

### 13.1. Metrics to collect

| Metric | Grain/definition | Meaning |
| --- | --- | --- |
| `generated_candidate_pairs` | Pairs post-blocking by source/tenant/batch | Monitor candidate volume. |
| `candidate_recall_on_benchmark` | True pairs in candidates / benchmark true pairs | Measure whether blocking drops true pairs. |
| `feature_missing_rate` | Pairs missing each signal / eligible pairs | Detect producer schema shifts and data loss. |
| `evidence_coverage_distribution` | Coverage histogram by source/cohort | Prevent high scores from missing fields. |
| `auto_link_candidate_rate` | Auto candidates / in-scope pairs | Track proposed auto-link volume. |
| `human_review_rate` | Review / in-scope pairs | Forecast review SLA cost. |
| `hard_conflict_count` | Pairs vetoed by identity sources | Investigate identity and mapping conflicts. |
| `labeled_auto_precision` | True links / labeled auto proposals | Safety gate; state sample size and sampling method. |
| `labeled_auto_recall` | Auto true links / labeled true pairs in candidates | Does not replace candidate recall. |
| `false_merge_incidents` | Executed merges confirmed wrong | Severe operational risk. |
| `review_age_p95` | Percentile age of review cases | Timeliness of verification workflow. |
| `cluster_must_not_link_violations` | Clusters containing vetoed pairs | Block publishing corrupt identity graphs. |
| `linked_identity_count_delta` | Identity count before vs. after policy change | Spot unexpected mass merges/splits. |
| `downstream_reconciliation_delta` | Fact count/sum deltas by snapshot | Prevent fanout or data loss on merge. |

On dashboards, do not average percentages across differently sized tenants. Aggregate **pair counts and label counts** properly; never treat review counts as error counts, since many pairs simply **lack sufficient evidence**.

### 13.2. Cohort-level analysis

Track cohorts with distinct conditions separately:

- Country and naming/language conventions.
- Tenant, CRM source, partner, and support system.
- Pairs with vs. without phone/email.
- Records sharing household addresses or call-center numbers.
- New records vs. late-arriving historical records.
- Pairs with truncated data, Unicode issues, missing country code, or IDs missing leading zeros.
- Old vs. new standardization/feature/scoring versions.

**Watch out for quality disparities across cohorts.** A name similarity algorithm may behave differently on accented Vietnamese names, abbreviations, or multi-part names. Evaluate on appropriate datasets rather than guessing which group is "more prone to collide" without evidence.

### 13.3. An actionable alert

~~~text
DATA_QUALITY / ENTITY_MATCHING
batch=match-20261210-v1
pair_scoring_policy=weighted-demo-v1
candidate_count=15
in_scope_count=14
auto_link_candidates=4
review_queue=5
insufficient_evidence=2
hard_conflicts=1
out_of_scope=1
labeled_auto_precision_pct=75.00
validation_labeled_auto_pairs=4
gate=BLOCK_AUTO_MERGE
reason=PRECISION_BELOW_REQUIRED_THRESHOLD
next_action=review_false_positive_and_recalibrate
~~~

**This is fixture data**, not quality metrics from a live production system. For sensitive data, logs and metrics should use `source`, `tenant`, `policy_version`, counts, and error categories; never expose raw names, phone numbers, addresses, or birth dates as metric labels.

## 14. Remediation Loop, Replay, and Policy Changes

When P10 is found to be a false positive or multiple pairs are wrongly merged:

1. **Freeze publishing or disable auto-merge** for the affected scope when risk is high.
2. **Preserve evidence:** access-controlled raw IDs, feature values/versions, scores, reasons, hard constraints, reviewer outcomes, timestamps, and issued identity mappings.
3. **Root-cause analysis:** shared phones, copied emails, shared addresses, normalization bugs, blocking bias, correlated weights, or bad labels.
4. **Update data/features or policy:** only with evidence and owner approval; never tweak thresholds arbitrarily just to pass a gate.
5. **Re-evaluate independently:** compute precision/recall/coverage on a cohort-appropriate validation set; compare score distributions.
6. **If wrongly merged already:** execute versioned, audited **unmerge/reversal**; verify access permissions, support cases, consent, and downstream reports.
7. **Idempotent replay:** reprocessing must never duplicate pairs, events, or decisions; preserve original record IDs.
8. **Postcheck:** zero must-not-link violations in clusters, no lost/multiplied facts, past decisions traceable.
9. **Post-rollout monitoring:** metrics by source/tenant/cohort, identity count deltas, and review backlog.
10. **Notify consumers if needed:** specify from when the new identity graph/snapshot is reliable and which past reports are impacted.

**Never "undo" by deleting one edge from a graph if the cluster has already propagated to multiple systems.** Consumers may have copied canonical IDs, assigned permissions, or aggregated transactions under the old mapping; a compensation/reconciliation plan is required.

## 15. Advanced Practice and Thought Questions

Using `match_pairs`, view `match_evaluations`, and `reviewed_pair_labels`:

1. **Separate stages:** how do candidate generation, feature extraction, scoring, decisioning, and merging differ? Why is a high score alone insufficient to merge?
2. **Hand-compute score:** compute P02: name 0.9, phone match, address match, email different, DOB match. Explain `0.825`.
3. **Coverage:** compute P04 and P05. Why is P05 not assigned NO_MATCH just because its score is low?
4. **Veto:** P03 scores 0.85. Why is the decision HARD_CONFLICT rather than AUTO_LINK_CANDIDATE?
5. **Namespace:** P09 scores 1.00. Why is it still OUT_OF_SCOPE? What is required to permit a special cross-tenant policy?
6. **False positive:** P10 scores 0.90 yet is labeled different people. Which correlated signals or business factors could produce this?
7. **Missing vs. false:** if `phone_equal=NULL` is changed to `false`, does the score change? How does coverage change, and why does that shift semantics?
8. **State counts:** run the profiling query and confirm **4 AUTO_LINK_CANDIDATE**, **5 REVIEW**, **2 NO_MATCH**, **2 INSUFFICIENT_EVIDENCE**, **1 HARD_CONFLICT**, **1 OUT_OF_SCOPE**.
9. **Precision:** run the evaluation query and compute auto-link precision. Why is 3/4 = 75% unsafe for a high-merge-risk system?
10. **Recall:** distinguish 3/7 on the labeled set from system-wide candidate recall. Where must labels be collected to measure pairs dropped by blocking?
11. **Threshold shift:** if the auto threshold rises from 0.85 to 0.95, which pairs remain auto candidates in the fixture? How does the review backlog change?
12. **Review sampling:** design a pair-selection strategy for labeling that avoids sampling only high-scoring pairs.
13. **Java:** run `MultiSignalEntityMatcher` with P01/P03/P05/P10. Add tests for `nameSimilarity=1.2`, `nameSimilarity=NULL`, and `sameScope=false`.
14. **Correlation:** a household shares contact phone, address, and email. Why can adding full weights overstate the score?
15. **Cluster:** A–B and B–C both score high while A–C has must-not-link. Design a rule preventing all three from merging.
16. **Temporal:** a phone number is reassigned to someone else after a transaction date. Why are `verified_at` and ownership timelines needed in comparisons?
17. **Personal data governance:** design logs and a review UI showing enough evidence without broadly leaking PII.
18. **Quality gate:** describe preflight, review, post-merge reconciliation, and rollback when upgrading a model or weights.

### Quick-Check Answers

- Formula: \(S=0.25n+0.30p+0.15a+0.15e+0.15d\); coverage sums **observed signal weights**; `false` increases coverage without raising score.
- **P02 = 0.825 / coverage 1.00 → REVIEW**; **P04 = 0.650 / 0.70 → REVIEW**; **P05 = 0.250 / 0.25 → INSUFFICIENT_EVIDENCE**.
- **P03 = 0.850 / 1.00 → HARD_CONFLICT** because vetoes are evaluated prior to thresholds.
- **P09 = 1.000 / 1.00 → OUT_OF_SCOPE**, despite identical signals.
- Sample has **15 pairs**, **14 in scope**, classified into **4 auto, 5 review, 2 no-match, 2 insufficient, 1 hard conflict, 1 out of scope**.
- Across **12 independently labeled pairs**, there are **7 true matches, 5 non-matches**; auto-link achieves **3 true positives / 4 proposals = 75% precision**, and **3/7 ≈ 42.86% recall on labeled true matches inside the candidate set**.
- **P10 is a false positive** despite scoring 0.90. A weighted heuristic score **is not a probability**, so labels, calibrated thresholds, and safety gates are needed prior to real identity merging.
- `AUTO_LINK_CANDIDATE` is a proposal only; `MERGE_EXECUTED` needs evidence/approval, graph checks, and downstream post-checks.

## Key Takeaways

**Combining multiple signals into a match score must go hand in hand with evidence coverage, veto conditions, and risk-based decision policies.** A similar name, matching phone, or high score **does not suffice to prove two records are the same entity**. Measure **score, coverage, hard conflicts, precision, recall, review backlog, and candidate recall** separately; store sources, snapshots, and rule versions; never drop the **insufficient evidence** state. Combine PostgreSQL, Java 17, independent validation, quality gates, and identity-graph governance to curb false merges, missed links, and downstream data corruption.
