# Evaluating Precision and Coverage of Matching Results

## Learning Objectives

In the **Entity Matching** chapter of the **DATA_QUALITY** module, the goal is not merely finding similar-looking strings. The system must determine whether records from CRM, website, mobile app, partners, or data warehouses refer to **the same customer, product, business, or transaction**. A wrong merge can combine two different people, whereas a missed pair can leave two profiles for one person.

Once entity matching produces results, the critical questions are: **How many linked pairs are right? How many true relationships were missed? How many expected records and entities were actually evaluated?** A high accuracy rate on linked pairs alone **does not prove** the system found all entities or avoided cluster-merging errors.

This lesson situates entity matching evaluation within **DATA_QUALITY**: controlling **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than checking format alone; using data profiling, reference label sets, rule/metric design, anomaly detection, error-record handling, and pipeline monitoring with **PostgreSQL and Java 17**.

After this lesson, learners will be able to:

1. Distinguish **precision of linked pairs**, **recall of true pairs**, and **F1**, avoiding conflating them with accuracy across all possible pairs.
2. Distinguish **blocking candidate recall**, **post-scoring recall**, **decision coverage**, **record participation**, and **entity coverage**.
3. Explain **false positives / false merges**, **false negatives / false splits**, **REVIEW/UNKNOWN** zones, and the consequences of transitively closing pairs into clusters.
4. Design reference label sets (gold labels), eligible sets, numerators/denominators, and version-pinning rules for fair evaluation.
5. Use **PostgreSQL** to compute metrics on a 12-record, 8-candidate-pair simulated dataset across two output modes: **direct MATCH pairs** and **merged clusters**.
6. Use **Java 17** to reproduce the same measurements, calculate percentages safely, and assert count invariants.
7. Propose match thresholds, manual review processes, drift alerts, sensitive-data protections, and auditable remediation workflows.

> **Core principle:** **Precision answers "are the links we made correct?", recall answers "how many of the links we should have made did we find?", and coverage answers "how much of the expected population did we examine and decide?".** These are distinct measurements.

## 1. Choose the Right Unit of Evaluation

### 1.1. Record, pair, and cluster

Three common units:

| Unit | Example | Question to answer |
|---|---|---|
| **Record** | R01 is a CRM customer profile | Does this profile belong to the expected set and was it evaluated? |
| **Pair** | (R01, R02) | Do two records represent the same real entity? |
| **Entity cluster** | {R01, R02, R03} | Is the merged group genuinely the same single entity? |

One entity may have representations across multiple sources. If three rows R01, R02, R03 describe the same customer, the number of **true pairs** is:

~~~text
(R01,R02), (R01,R03), (R02,R03)

True pair count = C(3,2) = 3
~~~

When evaluating **pairs**, a single entity with 20 records contributes 190 positive pairs. When evaluating **entities**, it is **one** entity. Never take a pairwise rate and rename it "rate of customers matched correctly".

### 1.2. Keys and scope

Before measuring, confirm:

- **record_id** uniquely identifies one **source record** within the evaluated scope and snapshot.
- **gold_entity_id** is an **authoritative evaluation ID**; it must never be produced by the algorithm under test.
- Both ends of a pair belong to the same valid scope: tenant, region, entity type, effective time, permissions, and matching policy.
- If entities change over time (renames, company splits, ID reassignment), the "same entity" relation must carry **time semantics**.
- Never treat `(A, B)` and `(B, A)` as two distinct observations. For symmetric matching, enforce **canonical key ordering** and prevent duplicate pairs.
- A pair assigned MATCH must carry **traceable evidence**, such as score, rule_id, model_version, and related data sources.

This lesson uses **record_ids `R01 … R12`**, keeping **`left_id` lexicographically smaller than `right_id`** so each pair has one row.

### 1.3. Not all matching strings are one entity

For example, two customers share the name **Nguyễn Văn An** yet hold different verified identifiers. Folding diacritics, lowercasing, and measuring name similarity can place both into the same **candidate** group. Yet sharing a name does not mean they are the same person.

Conversely, one customer may use an abbreviated name, a new address, or two different phone numbers. Requiring exact name matches misses true links.

Therefore, **accuracy of matching results** must rest on **independent identity evidence**, not merely string similarity or attribute format validity.

## 2. Confusion Matrix for Pairwise Matching

A pair is called **truly same-entity** only when the reference set confirms both `record_id`s share the same `gold_entity_id`.

| Reference truth | Predicted MATCH | Predicted NON_MATCH |
|---|---|---|
| **Same entity** | **TP** – correctly linked | **FN** – missed true pair |
| **Different entities** | **FP** – wrongly merged | **TN** – correctly left unlinked |

In systems with a **REVIEW** label, the outcome is not yet automatically decided. REVIEW must be **counted separately**, never silently treated as TN or dropped from all metrics.

When evaluating active MATCH outputs at a cutoff, true positive pairs **not yet MATCHed** (dropped by blocking, rejected, or in REVIEW) remain **unrecovered** in **end-to-end recall**. However, FN causes must be broken down so the right stage is fixed.

### 2.1. Key pairwise metrics

\[
\text{Precision} = \frac{TP}{TP+FP}
\]

\[
\text{Recall} = \frac{TP}{TP+FN}
\]

\[
F_1 = \frac{2TP}{2TP+FP+FN}
    = \frac{2\cdot\text{Precision}\cdot\text{Recall}}
           {\text{Precision}+\text{Recall}}
\]

- **High precision**: most linked pairs are right, though many records may be missed.
- **High recall**: most true pairs are found, though many distinct-entity pairs may be wrongly linked.
- **F1** balances precision and recall into one number, yet **cannot replace** observing that FP and FN carry asymmetric impacts.

If **TP+FP = 0**, precision is **undefined (N/A)**; never assume 100% just because zero pairs were linked. If the gold set **has zero positive pairs**, recall is **N/A**, never defaulted to 100%.

### 2.2. Why is accuracy across all pairs misleading?

With 10,000 records, there are nearly **50 million possible pairs**. Same-entity pairs are tiny compared to different-entity pairs. A system always returning **NON_MATCH** piles up massive TNs and achieves near-perfect pairwise accuracy while **recall = 0**.

Thus, in rare-positive entity matching:

- Never rely on **(TP + TN) / all pairs** as the sole metric.
- Prioritize **precision, recall, F1**, and actual FP/FN counts.
- When evaluating across the full pair universe, define the negative set and a sufficiently representative sampling mechanism.
- For account merging, one **FP can far outweigh many FNs**; report **false merge cost** separately and apply tailored threshold policies.

### 2.3. Distinguishing false merges from false splits

- **False merge:** merging two different entities into one. For instance, two people's orders merge under one profile, risking data exposure or misattributed transactions.
- **False split:** one entity remains divided into multiple profiles. For example, one customer receives duplicate emails or has purchase history split across two systems.

At the pair level, false merge corresponds to **FP** and false split to **FN**. After clustering, however, **one FP edge** can generate **many implied FPs** via transitivity. Never substitute direct MATCH pair counts directly for final cluster quality.

## 3. Every Stage Has Its Own "Coverage"

A typical workflow:

~~~mermaid
flowchart LR
    A["Expected record set<br/>from registry/manifest"] --> B["Source check & standardization"]
    B --> C["Blocking / candidate pairs"]
    C --> D["Scoring + decision thresholds"]
    D --> E["MATCH / NON_MATCH / REVIEW"]
    E --> F["Clustering / entity consolidation"]
    F --> G["Validation & publication"]
    A -. "Source coverage" .-> C
    C -. "Candidate recall" .-> D
    E -. "Pairwise precision/recall" .-> G
    F -. "Cluster precision/recall" .-> G
~~~

### 3.1. Candidate recall: did blocking pass enough true pairs to evaluation?

If the gold set contains **G** same-entity pairs, and blocking puts **C_true** of them into the candidate set:

\[
\text{Candidate recall} = \frac{C_{\text{true}}}{G}
\]

This measures **candidate-generation** quality, not model precision. A true pair absent from the candidate set gives the **direct-pair scorer** zero chance to MATCH it. However, **transitive clustering** can infer relationships across other edges, so candidate recall is not an absolute ceiling on every cluster metric.

### 3.2. Within-candidate recall vs. end-to-end recall

\[
\text{Candidate-stage recovery} =
  \frac{\text{Direct TP in candidates}}
       {\text{True pairs in candidates}}
\]

\[
\text{End-to-end direct-pair recall} =
  \frac{\text{Direct TP}}
       {\text{All true pairs in scope}}
\]

These two rates answer different questions. Measuring recall solely on candidates produced by blocking **hides FNs dropped by blocking**.

### 3.3. Decision coverage: how many candidates received a decision?

\[
\text{Decision coverage} =
\frac{\#MATCH+\#NON\_MATCH}
     {\#MATCH+\#NON\_MATCH+\#REVIEW}
\]

REVIEW holds pairs requiring human inspection or supplementary system evidence. **Boosting decision coverage by auto-MATCHing everything** raises FPs; high decision coverage **does not prove** accurate linking.

When data is insufficient to score, include **UNKNOWN_INPUT/UNSCORED** in the expected candidate denominator instead of counting only scored pairs.

### 3.4. Record participation and entity coverage

Other helpful rates:

| Metric | Numerator | Denominator | What must not be concluded |
|---|---|---|---|
| **Candidate record participation** | Records appearing in ≥1 candidate pair | All expected records | Having no candidate does not mean error if the record is a singleton |
| **Matched record participation** | Records at an endpoint of ≥1 MATCH pair | All expected records | A record participating in MATCH can still be wrongly merged |
| **Gold-matchable entity coverage** | Entity groups with ≥2 records where ≥1 direct pair is correctly MATCHed | Gold entities with ≥2 records | Touching one true pair does not prove the whole cluster is right |
| **Source/scope coverage** | Records observed from expected sources/partitions | Expected registry/manifest | Does not verify matching accuracy |
| **Resolved review coverage** | REVIEW pairs with an adjudicated decision | REVIEW pairs requiring handling | Does not prove all MATCH results are accurate |

**Do not put singletons into the "has true pairs to find" denominator** and treat unlinked singletons as FNs. Singletons **genuinely need no link**. Keep singletons in **source/record coverage**, though, to confirm the entire source traversed the pipeline.

### 3.5. Evaluation itself has coverage

In production, not every record carries a verified **gold_entity_id**. Track separately:

~~~text
Label coverage =
  records/pairs with trusted reference labels
  / records/pairs in the set to evaluate

Unresolved label rate =
  pairs lacking evidence or in dispute
  / pairs in the validation set
~~~

When labels are missing, the status is **UNKNOWN_GROUND_TRUTH**—never assume the prediction is right. A system achieving 98% precision on **easy-to-label pairs** may fail on difficult, unvalidated regions.

## 4. Building a Trustworthy Gold Standard

### 4.1. Labels must be independent of the tested algorithm

Gold standards can come from:

- Identifiers verified by an **authoritative identity registry**.
- Pairs labeled by **domain experts** under clear guidelines with disagreement resolution.
- Identity links reconciled using properly authorized evidence.
- Historical snapshots with explicit **effective dates**, owners, and confidence levels.

Never use the matching algorithm's own output as "gold". Doing so lets wrong predictions confirm themselves, especially when using **normalized name** as both prediction key and truth reference.

### 4.2. Designing an unbiased evaluation set

Sampling only high-scoring pairs inflates precision; sampling only near thresholds fails to represent full traffic.

A controlled design:

1. Stratify across **source pair, market, language, entity type, date, score band, and MATCH/NON_MATCH/REVIEW**.
2. Include **hard negatives** (similar names, distinct entities) and **hard positives** (same person with name/address/secondary-ID changes).
3. Sample across the **full source/pair space** or use an independent reconciliation process to estimate **FNs missed by blocking**.
4. When oversampling rare bands, record **sampling probabilities / weights** to extrapolate production-representative metrics.
5. Keep **train/validation/test** isolated by entity, time, or source to prevent leakage across near-duplicate records.
6. Label blind to model scores/decisions when feasible; provide **guidelines, double review, adjudication, and disagreement rates**.
7. Record **label_version, reviewer, evidence reference, effective_at**, and revisions.

The simulated dataset below is **fully labeled** for hand calculation. Never assume real systems always know the gold entity for every row.

### 4.3. Changes over time

Some relationships require **as-of** evaluation: companies merge, accounts consolidate, organizations split, phone numbers are reassigned. Using current labels to judge historical matching without accounting for label effective time causes errors.

Persist **scope, snapshot, model_version, blocking_version, threshold_version, gold_version, evaluated_at, and effective_at**. When labels are amended, create a metric **revision** rather than silently erasing published results.

## 5. Running Dataset: 12 Records, 7 True Entities

Suppose a system matches customer profiles from CRM, WEB, APP, and POS. The sample dataset has **12 records**, reconciled by identity owners into **7 true entities**. Gold IDs are for offline evaluation only and **must never enter model features**.

### 5.1. Record ledger and gold entities

| Record | Source | Gold entity | Notes |
|---|---|---|---|
| R01 | CRM | C01 | Customer C01 in CRM |
| R02 | WEB | C01 | Same C01 |
| R03 | APP | C01 | Same C01 |
| R04 | CRM | C02 | Customer C02 |
| R05 | WEB | C02 | Same C02 |
| R06 | CRM | C03 | Customer C03 |
| R07 | POS | C03 | Same C03 |
| R08 | APP | C04 | **Different from C02** despite similar info |
| R09 | APP | C05 | Customer C05 |
| R10 | POS | C05 | Same C05 with different spelling |
| R11 | CRM | C06 | Standalone customer |
| R12 | WEB | C07 | Standalone customer, no candidates in example |

**Gold clusters**:

~~~text
C01 = {R01, R02, R03}  => 3 true pairs
C02 = {R04, R05}       => 1 true pair
C03 = {R06, R07}       => 1 true pair
C04 = {R08}            => 0 true pairs (singleton)
C05 = {R09, R10}       => 1 true pair
C06 = {R11}            => 0 true pairs (singleton)
C07 = {R12}            => 0 true pairs (singleton)

Total records = 12
Gold entities = 7
Gold-positive pairs = 3+1+1+1 = 6
All unordered distinct pairs = 12*11/2 = 66
Gold-negative pairs = 66-6 = 60
~~~

**66 pairs** is the complete unordered pair universe of 12 records. It is small enough to verify by hand; production cannot usually score all pairs due to roughly \(O(n^2)\) complexity.

### 5.2. Eight pairs emitted by blocking

The model outputs a **score** from 0 to 1 as a ranking signal. In this lesson, the score is **not proven to be a calibrated probability**. Illustrative decision rule: **MATCH if score ≥ 0.85; NON_MATCH if score < 0.75; REVIEW if 0.75 ≤ score < 0.85**.

| Pair | Score | Ground truth | Decision | Assessment |
|---|---:|---|---|---|
| R01–R02 | 0.98 | Same C01 | MATCH | **TP** |
| R01–R03 | 0.91 | Same C01 | MATCH | **TP** |
| R04–R05 | 0.94 | Same C02 | MATCH | **TP** |
| R06–R07 | 0.89 | Same C03 | MATCH | **TP** |
| R09–R10 | 0.72 | Same C05 | NON_MATCH | **FN at scoring stage** |
| R05–R08 | 0.93 | Different C02/C04 | MATCH | **FP – false merge** |
| R10–R11 | 0.15 | Different C05/C06 | NON_MATCH | **TN within candidates** |
| R03–R04 | 0.79 | Different C01/C02 | REVIEW | **Not auto-decided** |

Another true pair, **R02–R03**, is **absent from the candidate set**, so it cannot be directly MATCHed during scoring. That pair is a **blocking FN for direct-pair metrics**.

In this exercise, truth for all eight candidates is known for evaluation. In live deployments, REVIEW may hold **unverified** labels requiring expert sources rather than assuming "REVIEW = negative".

### 5.3. Error decomposition by stage

~~~text
Gold-positive pairs in scope: 6

In candidates: 5
  R01-R02, R01-R03, R04-R05, R06-R07, R09-R10

Not in candidates: 1
  R02-R03                   -> missed at blocking

Among 5 candidate true positives:
  Correctly MATCHed: 4
  Wrongly NON_MATCH: 1 (R09-R10)

Among direct MATCH pairs:
  Correct MATCH: 4
  Wrong MATCH:   1 (R05-R08)

Among 8 candidates:
  MATCH: 5
  NON_MATCH: 2
  REVIEW: 1
~~~

This breakdown tells operations to fix **blocking** to bring R02–R03 into comparison and revisit **scoring/threshold** so R09–R10 is not dropped. FP pair R05–R08 needs investigation of features, source data, and false-merge safeguards.

## 6. Computing Precision, Recall, and Coverage by Hand

### 6.1. Quality of direct MATCH links

From Section 5:

- **TP = 4**.
- **FP = 1**.
- **End-to-end FN = 6 − 4 = 2**: one blocking FN and one scoring FN.

\[
\text{Precision}=\frac{4}{4+1}=\frac45=\mathbf{80.00\%}
\]

\[
\text{End-to-end direct recall}=\frac{4}{6}=\mathbf{66.67\%}
\]

\[
F_1=\frac{2\times4}{2\times4+1+2}
=\frac8{11}\approx\mathbf{72.73\%}
\]

Reporting only **80% precision** hides that two of six true relationships failed to receive direct MATCH links.

### 6.2. Measuring blocking and scoring separately

\[
\text{Candidate recall}=\frac{5}{6}=\mathbf{83.33\%}
\]

\[
\text{Within-candidate recovery}=\frac45=\mathbf{80.00\%}
\]

Here **80% within-candidate recovery** differs conceptually from **80% MATCH precision**, even though the numbers happen to match:

- Recovery denominator = **5 true pairs admitted by blocking**.
- Precision denominator = **5 pairs predicted MATCH by the model**.

In other datasets, those two percentages can diverge sharply.

### 6.3. Decision coverage and record participation

| Measurement | Result | Explanation |
|---|---|---|
| **Decision coverage** | (5 MATCH + 2 NON_MATCH) / 8 = **87.50%** | One candidate awaits manual decision |
| **REVIEW rate** | 1/8 = **12.50%** | Needs further inspection per policy |
| **Candidate record participation** | 11/12 = **91.67%** | R12 appears in no candidate |
| **Matched record participation** | 8/12 = **66.67%** | Eight records appear as endpoints of at least one MATCH pair |
| **Gold-matchable entity coverage** | 3/4 = **75.00%** | TP links exist in C01, C02, C03; C05 has none yet |
| **Correct-link participation on multi-record entities** | 7/9 = **77.78%** | Seven of nine records in multi-member gold clusters have ≥1 direct TP |

**Crucial distinction:** R08 is among the eight records in MATCH pairs, yet its link is **wrong**. Thus 8/12 is **match participation rate**, not 8/12 "accurately matched".

The three singletons C04, C06, C07 **have no true pairs to find**. Do not treat them as FNs just because they remain unlinked; R08 specifically illustrates a **singleton wrongly merged into another entity**.

## 7. Clustering Outputs Can Differ from Direct Pair Metrics

Most entity resolution systems ultimately emit **record groups** or **canonical entity IDs**, not just MATCH edge lists. When clustering treats MATCH as transitive:

~~~text
MATCH(R01,R02) + MATCH(R01,R03)
    => cluster {R01,R02,R03}
    => infers R02 and R03 belong together
       even though that pair was absent from candidates.

MATCH(R04,R05) + MATCH(R05,R08)
    => cluster {R04,R05,R08}
    => infers both R04-R08 and R05-R08 are the same entity.
~~~

In the second cluster, R08 belongs to **C04**, while R04/R05 belong to **C02**. One bad MATCH edge creates **two wrong implied pairs** inside the cluster despite only **one direct FP**.

### 7.1. Comparing predicted clusters to reference clusters

| Predicted cluster | Status |
|---|---|
| {R01,R02,R03} | Correct; recovers all three C01 pairs |
| {R04,R05,R08} | Wrong because R08 is another entity; two relations inside cluster are FPs |
| {R06,R07} | Correct C03 |
| {R09} | Unlinked C05 |
| {R10} | Unlinked C05; false split |
| {R11} | Correct singleton |
| {R12} | Correct singleton |

Predicted cluster count happens to be **7**, matching the **7** gold entities, yet the output still contains **a false merge and a false split**. **Matching cluster counts do not prove clustering is right.**

### 7.2. Pairwise metrics after expanding cluster closure

Treating **every pair in the same predicted cluster as same-entity**:

~~~text
Cluster C01: 3 true pairs
Cluster {R04,R05,R08}: 1 true pair + 2 false pairs
Cluster C03: 1 true pair

TP_closure = 5
FP_closure = 2
FN_closure = 6 - 5 = 1    (R09-R10)
Predicted same-cluster pairs = 7
~~~

\[
\text{Cluster-induced pair precision}=\frac57=\mathbf{71.43\%}
\]

\[
\text{Cluster-induced pair recall}=\frac56=\mathbf{83.33\%}
\]

\[
F_{1,\text{closure}}=\frac{10}{10+2+1}
=\frac{10}{13}=\mathbf{76.92\%}
\]

Notice: precision **drops** from 80% to 71.43% due to transitivity error, while recall **rises** from 66.67% to 83.33% because cluster C01 infers R02–R03. **Higher F1 does not mean the cluster is safer**: the harm of wrongly merging R08 can be severe.

### 7.3. Other cluster metrics

Beyond closure-induced pairwise precision/recall, a data product can measure:

- **Exact cluster match rate**: share of predicted clusters matching gold clusters identically on a fully labeled set.
- **B-cubed precision/recall**: measures per-record cluster purity and completeness before averaging.
- **Cluster purity / inverse purity**, **ARI**, **variation of information**: suited for certain clustering tasks under differing assumptions and weightings.
- **False merge severity**: number of individuals/entities wrongly joined, exposed data scope, or impacted transactions.
- **False split cost**: fragmented profiles, duplicate customer outreach rates, skewed aggregate reports.

Never mix **pairwise edge precision** with **pairwise cluster precision** in the same metric series; explicitly label the **output stage** measured.

## 8. PostgreSQL Practice: Reproducing All Results

Examples use **PostgreSQL** and **temporary tables**, leaving production data untouched. The gold labels here are verified synthetic data belonging strictly to the **evaluation environment**, never used as model features.

### 8.1. Create reference record table

~~~sql
CREATE TEMP TABLE match_gold_records (
    record_id      text PRIMARY KEY,
    source_system  text NOT NULL,
    gold_entity_id text NOT NULL
);

INSERT INTO match_gold_records
    (record_id, source_system, gold_entity_id)
VALUES
    ('R01', 'CRM', 'C01'),
    ('R02', 'WEB', 'C01'),
    ('R03', 'APP', 'C01'),
    ('R04', 'CRM', 'C02'),
    ('R05', 'WEB', 'C02'),
    ('R06', 'CRM', 'C03'),
    ('R07', 'POS', 'C03'),
    ('R08', 'APP', 'C04'),
    ('R09', 'APP', 'C05'),
    ('R10', 'POS', 'C05'),
    ('R11', 'CRM', 'C06'),
    ('R12', 'WEB', 'C07');
~~~

Never read `gold_entity_id` from this table for training or inference in the same evaluation. In real operations, isolate the **label store** from feature tables and enforce access control.

### 8.2. Create candidate set and model decisions

~~~sql
CREATE TEMP TABLE match_candidates (
    left_id   text NOT NULL REFERENCES match_gold_records(record_id),
    right_id  text NOT NULL REFERENCES match_gold_records(record_id),
    score     numeric(4,3) NOT NULL CHECK (score BETWEEN 0 AND 1),
    decision  text NOT NULL CHECK (
        decision IN ('MATCH', 'NON_MATCH', 'REVIEW')
    ),
    CHECK (left_id < right_id),
    PRIMARY KEY (left_id, right_id)
);

INSERT INTO match_candidates
    (left_id, right_id, score, decision)
VALUES
    ('R01', 'R02', 0.98, 'MATCH'),
    ('R01', 'R03', 0.91, 'MATCH'),
    ('R04', 'R05', 0.94, 'MATCH'),
    ('R06', 'R07', 0.89, 'MATCH'),
    ('R09', 'R10', 0.72, 'NON_MATCH'),
    ('R05', 'R08', 0.93, 'MATCH'),
    ('R10', 'R11', 0.15, 'NON_MATCH'),
    ('R03', 'R04', 0.79, 'REVIEW');
~~~

**Omit R02–R03** to simulate a true pair missed by blocking. Every pair has one row, preventing JOINs and COUNTs from doubling via flipped left/right order.

If a real pipeline matches **directed relationships** (e.g., parent–child), do not mechanically apply pair ordering; define grain and labels suited to that relationship. This lesson covers **same-entity symmetric matching** only.

### 8.3. Create candidate evaluation view

~~~sql
CREATE TEMP VIEW evaluated_candidates AS
SELECT
    c.left_id,
    c.right_id,
    c.score,
    c.decision,
    left_gold.gold_entity_id AS left_gold_entity,
    right_gold.gold_entity_id AS right_gold_entity,
    (left_gold.gold_entity_id = right_gold.gold_entity_id)
        AS is_true_match,
    CASE
        WHEN c.decision = 'MATCH'
          AND left_gold.gold_entity_id = right_gold.gold_entity_id
            THEN 'TP'
        WHEN c.decision = 'MATCH'
            THEN 'FP'
        WHEN c.decision = 'NON_MATCH'
          AND left_gold.gold_entity_id = right_gold.gold_entity_id
            THEN 'FN_WITHIN_CANDIDATES'
        WHEN c.decision = 'NON_MATCH'
            THEN 'TN_WITHIN_CANDIDATES'
        ELSE 'REVIEW_NOT_DECIDED'
    END AS pair_audit
FROM match_candidates AS c
JOIN match_gold_records AS left_gold
  ON left_gold.record_id = c.left_id
JOIN match_gold_records AS right_gold
  ON right_gold.record_id = c.right_id;
~~~

~~~sql
SELECT
    left_id, right_id, score, decision,
    is_true_match, pair_audit
FROM evaluated_candidates
ORDER BY left_id, right_id;
~~~

Expected: **4 TP, 1 FP, 1 FN within candidates, 1 TN within candidates, 1 REVIEW**. Do not confuse within-candidate FN (**1**) with end-to-end FN (**2**).

### 8.4. Enumerate all gold-positive pairs

Given each record's gold cluster, a **self-join** enumerates all true pairs:

~~~sql
SELECT
    a.record_id AS left_id,
    b.record_id AS right_id,
    a.gold_entity_id
FROM match_gold_records AS a
JOIN match_gold_records AS b
  ON a.gold_entity_id = b.gold_entity_id
 AND a.record_id < b.record_id
ORDER BY left_id, right_id;
~~~

Expected six pairs:

~~~text
R01-R02
R01-R03
R02-R03
R04-R05
R06-R07
R09-R10
~~~

**Never restrict the gold-positive list to pairs appearing in candidates** when measuring end-to-end recall. Doing so drops R02–R03 from the denominator and produces falsely high recall.

### 8.5. Summarize precision, recall, blocking recall, and F1

~~~sql
WITH gold_pairs AS (
    SELECT
        a.record_id AS left_id,
        b.record_id AS right_id
    FROM match_gold_records AS a
    JOIN match_gold_records AS b
      ON a.gold_entity_id = b.gold_entity_id
     AND a.record_id < b.record_id
),
counts AS (
    SELECT
        count(*) AS candidate_count,
        count(*) FILTER (
            WHERE is_true_match
        ) AS candidate_true_count,
        count(*) FILTER (
            WHERE decision = 'MATCH'
        ) AS predicted_positive_count,
        count(*) FILTER (
            WHERE decision = 'MATCH' AND is_true_match
        ) AS tp,
        count(*) FILTER (
            WHERE decision = 'MATCH' AND NOT is_true_match
        ) AS fp,
        count(*) FILTER (
            WHERE decision = 'NON_MATCH' AND is_true_match
        ) AS fn_within_candidates,
        count(*) FILTER (
            WHERE decision = 'REVIEW'
        ) AS review_count,
        count(*) FILTER (
            WHERE decision <> 'REVIEW'
        ) AS decided_count
    FROM evaluated_candidates
),
totals AS (
    SELECT
        c.*,
        (SELECT count(*) FROM gold_pairs) AS gold_true_count
    FROM counts AS c
)
SELECT
    candidate_count,
    gold_true_count,
    candidate_true_count,
    tp, fp,
    gold_true_count - tp AS fn_end_to_end,
    fn_within_candidates,
    review_count, decided_count,
    round(
        100.0 * tp / nullif(tp + fp, 0), 2
    ) AS pair_precision_pct,
    round(
        100.0 * tp / nullif(gold_true_count, 0), 2
    ) AS end_to_end_direct_recall_pct,
    round(
        100.0 * candidate_true_count /
          nullif(gold_true_count, 0), 2
    ) AS candidate_recall_pct,
    round(
        100.0 * tp / nullif(candidate_true_count, 0), 2
    ) AS candidate_stage_recovery_pct,
    round(
        100.0 * decided_count / nullif(candidate_count, 0), 2
    ) AS decision_coverage_pct,
    round(
        100.0 * (2 * tp) /
        nullif(2 * tp + fp + (gold_true_count - tp), 0), 2
    ) AS pair_f1_pct
FROM totals;
~~~

Expected results:

| Candidate pairs | Gold true | Gold in candidates | TP | FP | Total FN | Review |
|---:|---:|---:|---:|---:|---:|---:|
| **8** | **6** | **5** | **4** | **1** | **2** | **1** |

| Precision | Direct recall | Candidate recall | Candidate-stage recovery | Decision coverage | F1 |
|---:|---:|---:|---:|---:|---:|
| **80.00%** | **66.67%** | **83.33%** | **80.00%** | **87.50%** | **72.73%** |

**NULLIF** makes zero-denominator divisions return NULL/**N/A**, never turning zero denominators into 100%.

### 8.6. Record coverage

Count records appearing in the candidate set:

~~~sql
WITH participants AS (
    SELECT left_id AS record_id FROM match_candidates
    UNION
    SELECT right_id FROM match_candidates
)
SELECT
    count(*) AS participating_records,
    (SELECT count(*) FROM match_gold_records) AS expected_records,
    round(
        100.0 * count(*) /
        nullif((SELECT count(*) FROM match_gold_records), 0),
        2
    ) AS candidate_record_coverage_pct
FROM participants;
~~~

Result **11/12 = 91.67%**. R12 has no candidate, yet because R12 is a true singleton, **there is no true positive pair to find for R12**.

Count records participating in MATCH pairs:

~~~sql
WITH matched_record_ids AS (
    SELECT left_id AS record_id
    FROM match_candidates WHERE decision = 'MATCH'
    UNION
    SELECT right_id
    FROM match_candidates WHERE decision = 'MATCH'
)
SELECT
    count(*) AS matched_record_count,
    round(
        100.0 * count(*) /
        nullif((SELECT count(*) FROM match_gold_records), 0),
        2
    ) AS matched_record_participation_pct
FROM matched_record_ids;
~~~

Result **8/12 = 66.67%**. This measures **participation in MATCH links**, not eight accurately matched records; R08 is among those eight yet was wrongly linked.

### 8.7. Gold-matchable entity coverage

Only gold entities with at least **two source records** have a true pair to find. Count how many of those entities have at least one **true MATCH pair**:

~~~sql
WITH gold_entity_sizes AS (
    SELECT gold_entity_id, count(*) AS record_count
    FROM match_gold_records
    GROUP BY gold_entity_id
),
matchable AS (
    SELECT gold_entity_id
    FROM gold_entity_sizes
    WHERE record_count >= 2
),
touched_correctly AS (
    SELECT DISTINCT left_gold_entity AS gold_entity_id
    FROM evaluated_candidates
    WHERE decision = 'MATCH' AND is_true_match
)
SELECT
    count(*) AS matchable_entities,
    count(t.gold_entity_id) AS entities_with_true_link,
    round(
        100.0 * count(t.gold_entity_id) /
        nullif(count(*), 0), 2
    ) AS matchable_entity_coverage_pct
FROM matchable AS m
LEFT JOIN touched_correctly AS t
  ON t.gold_entity_id = m.gold_entity_id;
~~~

Result **3/4 = 75%**: C01, C02, and C03 each have at least one TP link, while C05 has none. **This is not exact-cluster accuracy**, as C02 is simultaneously wrongly merged with C04.

### 8.8. Testing MATCH threshold sensitivity

Suppose the review zone is removed and every candidate with **score ≥ threshold** is marked MATCH. This is **threshold sensitivity analysis on the test label set**, not changing a live pipeline directly.

~~~sql
WITH thresholds(threshold) AS (
    VALUES (0.95::numeric),
           (0.85::numeric),
           (0.70::numeric)
),
counts AS (
    SELECT
        t.threshold,
        count(*) FILTER (
            WHERE c.score >= t.threshold
              AND c.is_true_match
        ) AS tp,
        count(*) FILTER (
            WHERE c.score >= t.threshold
              AND NOT c.is_true_match
        ) AS fp
    FROM thresholds AS t
    CROSS JOIN evaluated_candidates AS c
    GROUP BY t.threshold
)
SELECT
    threshold, tp, fp,
    round(100.0 * tp / nullif(tp + fp, 0), 2)
        AS precision_pct,
    round(100.0 * tp / 6, 2)
        AS direct_recall_pct
FROM counts
ORDER BY threshold DESC;
~~~

| MATCH threshold | TP | FP | Precision | Direct recall |
|---:|---:|---:|---:|---:|
| **0.95** | 1 | 0 | **100.00%** | **16.67%** |
| **0.85** | 4 | 1 | **80.00%** | **66.67%** |
| **0.70** | 5 | 2 | **71.43%** | **83.33%** |

Threshold **0.95** yields 100% precision **on just one linked pair**, while recall is only 16.67%. Never claim a model is best just because precision hits 100%.

Threshold 0.70 brings R09–R10 into MATCH, yet also wrongly pulls R03–R04 (originally REVIEW) into MATCH. Weigh **FP/FN costs**, data sources, and review capacity rather than tuning a threshold for one metric alone.

### 8.9. Evaluating clusters after closing MATCH edges

The recursive query below treats MATCH edges as an **undirected graph**, finds connected components, and evaluates every pair within each cluster. With 12 records this is straightforward; large production graphs typically require dedicated connected-components processing and resource bounds.

~~~sql
WITH RECURSIVE
edges AS (
    SELECT left_id AS src, right_id AS dst
    FROM match_candidates WHERE decision = 'MATCH'
    UNION ALL
    SELECT right_id AS src, left_id AS dst
    FROM match_candidates WHERE decision = 'MATCH'
),
reach(seed, node) AS (
    SELECT record_id, record_id
    FROM match_gold_records
    UNION
    SELECT r.seed, e.dst
    FROM reach AS r
    JOIN edges AS e ON e.src = r.node
),
clusters AS (
    SELECT node AS record_id, min(seed) AS cluster_id
    FROM reach
    GROUP BY node
),
closure_pairs AS (
    SELECT
        a.record_id AS left_id,
        b.record_id AS right_id,
        (ga.gold_entity_id = gb.gold_entity_id) AS actual_same
    FROM clusters AS a
    JOIN clusters AS b
      ON a.cluster_id = b.cluster_id
     AND a.record_id < b.record_id
    JOIN match_gold_records AS ga
      ON ga.record_id = a.record_id
    JOIN match_gold_records AS gb
      ON gb.record_id = b.record_id
)
SELECT
    count(*) AS predicted_same_cluster_pairs,
    count(*) FILTER (WHERE actual_same) AS cluster_tp,
    count(*) FILTER (WHERE NOT actual_same) AS cluster_fp,
    6 - count(*) FILTER (WHERE actual_same) AS cluster_fn,
    round(
        100.0 * count(*) FILTER (WHERE actual_same) /
        nullif(count(*), 0), 2
    ) AS cluster_pair_precision_pct,
    round(
        100.0 * count(*) FILTER (WHERE actual_same) / 6, 2
    ) AS cluster_pair_recall_pct
FROM closure_pairs;
~~~

Expected: **7 predicted same-cluster pairs, 5 TP, 2 FP, 1 FN, precision 71.43%, recall 83.33%**.

**Production warning:** connected-components clustering can amplify one false edge into a massive bad cluster. When matching models do not guarantee an equivalence relation, enforce cluster rules, cannot-link constraints, review on edges bridging large clusters, and lineage controls before updating canonical IDs.

## 9. Java 17 Practice: Computing Metrics and Inspecting Cluster Impact

The Java example below reproduces the 12-record, 8-candidate dataset. In code, **`gold_entity_id` is for evaluation only** and must never be passed into production scoring algorithms.

### 9.1. Inspection program

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.stream.Collectors;

public final class EntityMatchQualityInspector {
    enum Decision { MATCH, NON_MATCH, REVIEW }

    record SourceRecord(String recordId, String goldId, String source) {}

    record Candidate(
        String left, String right, double score, Decision decision
    ) {}

    static Optional<BigDecimal> pct(long numerator, long denominator) {
        if (denominator == 0) return Optional.empty();
        return Optional.of(
            BigDecimal.valueOf(numerator)
                .multiply(BigDecimal.valueOf(100))
                .divide(BigDecimal.valueOf(denominator),
                        2, RoundingMode.HALF_UP)
        );
    }

    static String key(String a, String b) {
        if (a.equals(b)) throw new IllegalArgumentException("Self pair");
        return a.compareTo(b) < 0 ? a + "|" + b : b + "|" + a;
    }

    static final class UnionFind {
        private final Map<String, String> parent = new HashMap<>();

        void add(String id) {
            parent.putIfAbsent(id, id);
        }

        String find(String id) {
            String p = parent.get(id);
            if (p == null) throw new IllegalArgumentException(id);
            if (!p.equals(id)) parent.put(id, find(p));
            return parent.get(id);
        }

        void union(String a, String b) {
            String ra = find(a);
            String rb = find(b);
            if (!ra.equals(rb)) {
                if (ra.compareTo(rb) < 0) parent.put(rb, ra);
                else parent.put(ra, rb);
            }
        }
    }

    public static void main(String[] args) {
        List<SourceRecord> rows = List.of(
            new SourceRecord("R01", "C01", "CRM"),
            new SourceRecord("R02", "C01", "WEB"),
            new SourceRecord("R03", "C01", "APP"),
            new SourceRecord("R04", "C02", "CRM"),
            new SourceRecord("R05", "C02", "WEB"),
            new SourceRecord("R06", "C03", "CRM"),
            new SourceRecord("R07", "C03", "POS"),
            new SourceRecord("R08", "C04", "APP"),
            new SourceRecord("R09", "C05", "APP"),
            new SourceRecord("R10", "C05", "POS"),
            new SourceRecord("R11", "C06", "CRM"),
            new SourceRecord("R12", "C07", "WEB")
        );

        List<Candidate> candidates = List.of(
            new Candidate("R01", "R02", .98, Decision.MATCH),
            new Candidate("R01", "R03", .91, Decision.MATCH),
            new Candidate("R04", "R05", .94, Decision.MATCH),
            new Candidate("R06", "R07", .89, Decision.MATCH),
            new Candidate("R09", "R10", .72, Decision.NON_MATCH),
            new Candidate("R05", "R08", .93, Decision.MATCH),
            new Candidate("R10", "R11", .15, Decision.NON_MATCH),
            new Candidate("R03", "R04", .79, Decision.REVIEW)
        );

        Map<String, SourceRecord> byId = rows.stream().collect(
            Collectors.toMap(SourceRecord::recordId, r -> r)
        );

        // Build all true pairs from gold; never restrict to candidates.
        Set<String> goldPairs = new HashSet<>();
        Map<String, Integer> goldSizes = new HashMap<>();
        for (SourceRecord r : rows) {
            goldSizes.merge(r.goldId(), 1, Integer::sum);
        }
        for (int i = 0; i < rows.size(); i++) {
            for (int j = i + 1; j < rows.size(); j++) {
                if (rows.get(i).goldId().equals(rows.get(j).goldId())) {
                    goldPairs.add(key(
                        rows.get(i).recordId(), rows.get(j).recordId()));
                }
            }
        }

        int trueCandidates = 0, tp = 0, fp = 0;
        int reviews = 0, decided = 0;
        Set<String> seenPairs = new HashSet<>();
        Set<String> candidateEndpoints = new HashSet<>();
        Set<String> matchedEndpoints = new HashSet<>();
        Set<String> trueLinkedEntities = new HashSet<>();

        UnionFind clusters = new UnionFind();
        for (SourceRecord r : rows) clusters.add(r.recordId());

        for (Candidate c : candidates) {
            if (!byId.containsKey(c.left()) || !byId.containsKey(c.right())) {
                throw new IllegalArgumentException("Missing record");
            }
            if (!seenPairs.add(key(c.left(), c.right()))) {
                throw new IllegalArgumentException("Duplicate pair");
            }

            candidateEndpoints.add(c.left());
            candidateEndpoints.add(c.right());
            boolean truth = goldPairs.contains(key(c.left(), c.right()));
            if (truth) trueCandidates++;

            if (c.decision() == Decision.REVIEW) {
                reviews++;
            } else {
                decided++;
                if (c.decision() == Decision.MATCH) {
                    matchedEndpoints.add(c.left());
                    matchedEndpoints.add(c.right());
                    clusters.union(c.left(), c.right());
                    if (truth) {
                        tp++;
                        trueLinkedEntities.add(byId.get(c.left()).goldId());
                    } else {
                        fp++;
                    }
                }
            }
        }

        // Only gold clusters with >=2 records have true links to find.
        long matchableEntities = goldSizes.values().stream()
            .filter(n -> n >= 2).count();

        // Count all same-cluster pairs after transitivity, not just direct edges.
        int closurePairs = 0, clusterTp = 0, clusterFp = 0;
        for (int i = 0; i < rows.size(); i++) {
            for (int j = i + 1; j < rows.size(); j++) {
                SourceRecord a = rows.get(i), b = rows.get(j);
                if (clusters.find(a.recordId())
                        .equals(clusters.find(b.recordId()))) {
                    closurePairs++;
                    if (a.goldId().equals(b.goldId())) clusterTp++;
                    else clusterFp++;
                }
            }
        }

        int goldPositive = goldPairs.size();
        int directFn = goldPositive - tp;
        int clusterFn = goldPositive - clusterTp;

        if (rows.size() != 12 || goldPositive != 6
                || candidates.size() != 8 || trueCandidates != 5
                || tp != 4 || fp != 1 || directFn != 2
                || reviews != 1 || decided != 7
                || candidateEndpoints.size() != 11
                || matchedEndpoints.size() != 8
                || matchableEntities != 4
                || trueLinkedEntities.size() != 3
                || closurePairs != 7 || clusterTp != 5
                || clusterFp != 2 || clusterFn != 1) {
            throw new AssertionError("Entity matching metric mismatch");
        }

        System.out.println(
            "Direct precision=" + pct(tp, tp + fp));
        System.out.println(
            "Direct recall=" + pct(tp, goldPositive));
        System.out.println(
            "Candidate recall=" + pct(trueCandidates, goldPositive));
        System.out.println(
            "Decision coverage=" + pct(decided, candidates.size()));
        System.out.println(
            "Matched record participation="
            + pct(matchedEndpoints.size(), rows.size()));
        System.out.println(
            "Matchable entity coverage="
            + pct(trueLinkedEntities.size(), matchableEntities));
        System.out.println(
            "Closure precision=" + pct(clusterTp, closurePairs));
        System.out.println(
            "Closure recall=" + pct(clusterTp, goldPositive));
    }
}
~~~

Expected output:

~~~text
Direct precision=Optional[80.00]
Direct recall=Optional[66.67]
Candidate recall=Optional[83.33]
Decision coverage=Optional[87.50]
Matched record participation=Optional[66.67]
Matchable entity coverage=Optional[75.00]
Closure precision=Optional[71.43]
Closure recall=Optional[83.33]
~~~

### 9.2. Limitations and practical extensions

- **goldId map** in the program is strictly for offline evaluation. Never feed it into model features or scoring.
- **Double score** represents a precomputed ranking score. If scores are interpreted as probabilities, **calibration** and periodic validation are required; never assume 0.93 means exactly 93% probability of being the same person.
- **UnionFind** simulates connected components and does not replace production clustering policies with constraints, cannot-link rules, or source precedence.
- Enumerating gold pairs via nested loops suits 12 records; at scale use **blocking, distributed evaluation, or controlled sampling**.
- When gold labels are missing/uncertain, add **UNKNOWN_GOLD**, never collapsing blank gold IDs into a shared cluster.
- Records may come from the same source; whether an entity can have multiple rows per source must be defined before clustering.
- Percentages return **Optional.empty()** when denominators are 0 to represent **N/A**, never 100%.
- Production evaluators should load **source snapshot, model_version, threshold_version, blocking_version, cluster_version** from contracts rather than hardcoding them.

## 10. Designing Match Thresholds and REVIEW Queues

A system can use three zones:

~~~text
score >= T_match:
    Automatically MATCH if safety constraints also pass.

score < T_nonmatch:
    NON_MATCH (do not link).

T_nonmatch <= score < T_match:
    REVIEW / UNKNOWN if lacking evidence.
~~~

In the example: **T_nonmatch = 0.75** and **T_match = 0.85**.

### 10.1. Choosing thresholds by business impact

| Scenario | Primary risk | Control approach |
|---|---|---|
| Merging customer profiles with sensitive data | **FP/false merge** is very severe | High MATCH threshold, hard constraints, review and audit |
| Finding duplicate customer candidates for staff review | FN misses opportunities to check | High blocking recall, broader candidates, human review |
| Finding similar products for recommendations | Minor near-match mistakes acceptable | Evaluate impact alongside offline metrics |
| Reconciling invoices with standard business IDs | Mis-matching amounts/payers | Prioritize reference IDs, enforce 1:1 controls |
| Matching addresses across sources | Many people share an address | Never treat matching address as proof of same person |

A single fixed threshold is insufficient: a pair can score high yet have **conflicting ID documents**, or share a confirmed ID while names differ. Use **hard constraints** and exception workflows.

### 10.2. REVIEW must be measurable and time-bounded

For the REVIEW zone, track:

- Pending pair count, share, and queue age.
- Share confirmed MATCH/NON_MATCH by reviewers.
- Inter-reviewer disagreement rate and adjudication rate.
- Rate of decisions reversed after new evidence arrives.
- Review SLAs by risk tier and source priority.
- Impact of review delays on data product completeness and timeliness.

Never silently turn REVIEW into NON_MATCH just to lower FPs on dashboards. If a product releases only **approved** MATCH links, explicitly state that REVIEW pairs are **not yet recovered**, while reporting the **abstention rate** separately.

### 10.3. Do not optimize on the final test set

Try candidate thresholds on a **validation** set and choose based on cost, minimum precision requirements, or review capacity. Once chosen, evaluate once on an independent **hold-out test** set.

Repeatedly tuning thresholds to maximize F1 on the test set and then publishing that F1 as future performance yields optimistic bias. In particular, if records of the same entity appear across both train and test, models memorize names/IDs and leak labels.

## 11. Designing Metric Contracts and Eligible Populations

A matching metric in DATA_QUALITY needs more than a name and a percentage.

### 11.1. Sample measurement contract

~~~yaml
metric_id: ENTITY_MATCH_DIRECT_PAIR_PRECISION
metric_version: 1
scope:
  entity_type: customer
  sources: [CRM, WEB, APP, POS]
  snapshot_id: sample-2026-11-05
  decision_stage: direct_pair_match
grain: unordered_record_pair
truth_source: adjudicated_gold_entity_id
truth_version: gold-v1
model_version: matcher-v1
blocking_version: block-v1
threshold_version: threshold-v1
numerator: MATCH pairs with same authoritative gold entity
denominator: all released MATCH pairs with known gold truth
unknown_handling: separately_report_unlabeled_pairs
zero_denominator: NA
owner: data-quality-owner
~~~

This is a **contract example**, not metadata from the lesson YAML file. Each distinct metric requires its own definition: **end-to-end recall**, **candidate recall**, **decision coverage**, **record participation**, and **cluster precision** cannot be derived from precision percentages alone.

### 11.2. Always publish raw counts

A dashboard can include:

| Group | Metrics to publish |
|---|---|
| **Population** | Expected records, observed records, source coverage, gold entity count |
| **Blocking** | Candidate count, candidate record coverage, candidate recall on gold positives |
| **Scoring** | MATCH/NON_MATCH/REVIEW counts, score distribution, decision coverage |
| **Direct pair quality** | TP, FP, scope-wide FN, precision, recall, F1 |
| **Cluster quality** | Cluster count, singletons, false merges/splits, cluster-induced pair metrics |
| **Label quality** | Gold coverage, unresolved labels, disagreement, label version |
| **Operations** | Review backlog, time-to-adjudicate, pipeline freshness, rejected records |
| **Change control** | Model/blocking/threshold versions, evaluation run, publication revision |

Attractive percentages **without TP/FP/FN, denominators, and coverage** are nearly impossible to audit. If a source stops sending data, precision on the remaining data may stay unchanged while entity coverage plummets.

### 11.3. PASS/FAIL/UNKNOWN is not one-dimensional

A pair can simultaneously be:

- **PASS on format rule**: data has valid IDs.
- **FAIL on matching accuracy rule**: wrongly MATCHed across differing gold IDs.
- **UNKNOWN on label rule**: insufficient gold evidence.
- **PENDING on review rule**: human has not decided yet.

If a dashboard needs an overall rollup status, define explicit **priority ordering, reason, and policy**, while still storing **all component verdicts**. Never lump all UNKNOWNs into TN.

## 12. Detecting Anomalies and Remediating Bad Merges

### 12.1. Common failures

| Situation | Symptom | Investigation direction |
|---|---|---|
| **Candidate recall drops** | Gold positives stop entering blocking | Check blocking keys, locale, standardization, missing data |
| **Precision drops, FPs rise** | Many high-scoring pairs are different entities | Check features, labels, thresholds, shared identifiers |
| **Recall drops while precision stays high** | Model overly conservative, heavy review | Check thresholds, candidate generation, review capacity |
| **False merge in large cluster** | One edge joins two distinct clusters | Inspect edge lineage, cannot-link constraints, transitivity impact |
| **False splits rise** | One real entity fragments across clusters | Check changing attributes, new sources, blocking gaps |
| **A channel disappears** | Precision stays high yet source coverage drops | Reconcile manifest/registry, connector, partition |
| **MATCH count spikes unusually** | Threshold/mapping shift, duplicates/replays | Check versions, candidate counts, idempotency |
| **Gold coverage drops** | Labels fall behind incoming data | Plan adjudication, sampling, and authoritative sources |
| **Review backlog grows** | Uncertainty band widens | Prioritize by risk, monitor review SLAs |
| **Latency rises after new blocking** | Too many candidate pairs | Measure pair explosion, CPU/IO, queue, and freshness |

### 12.2. Quarantine and recovery

When a **business-impacting FP** is discovered, never merely delete the MATCH edge from a report and recompute precision. A safe workflow:

1. **Preserve raw and evidence:** record IDs, sources, snapshots, candidate pair, score, permitted features, rule/model versions.
2. **Assess impact:** which canonical IDs merged, which consumers received merged data, which records were inferred via transitive closure.
3. **Freeze risky impacts** when needed: halt publishing the suspect cluster or sharing sensitive data via the disputed link.
4. **Adjudicate via authoritative sources**; distinguish model bugs, label errors, bad source data, or entity changes over time.
5. **Fix edges and rebuild clusters** from versioned logs; never patch a single column in the final table since transitive links remain.
6. **Idempotent replay/backfill** and re-verify record counts, canonical IDs, FP/FN, and consumer impacts.
7. **Create a new evaluation run** with provenance, revision links, and keep prior published results for auditability.

When addressing **FN**, determine whether it occurred in **blocking**, **scoring**, or **pending review**. If dropped during blocking, changing scorer thresholds does nothing because the pair was never scored.

### 12.3. Protecting personal data

Entity matching often combines names, phones, emails, addresses, or sensitive identifiers. Restrict **access permissions**, store authorized test data only, use reference IDs rather than leaking PII into logs/alerts, and enforce retention limits.

**Hashing a single field does not guarantee anonymization** if inputs belong to a guessable domain; tokenization and pseudonymization need dedicated security policies. Reviewers should see only fields strictly necessary to decide, with access audited.

## 13. Evaluating Across Operational History and Versioning

An evaluation run must capture at minimum:

~~~text
evaluation_run_id
population_snapshot_id
scope / entity_type / source_pair
gold_label_version
blocking_version
model_version
threshold_version
cluster_policy_version
evaluated_at / as_of
TP, FP, FN, REVIEW, UNKNOWN
record_count / candidate_count / matched_record_count
metric_id / metric_version
publication_state / revision / supersedes_run_id
~~~

### 13.1. Fair model-to-model comparison

To know whether `model-v2` improves on `model-v1`, compare on **the same snapshot and gold labels**, or explicitly explain differences when datasets change. Ensure:

- Same **population, grain, scope, and label conditions**.
- Same **MATCH definition and cluster policy**, or split metrics into separate series.
- Report **precision/recall/coverage**, not F1 alone.
- Monitor **impacts by source, language, market, and hard cohorts**.
- Check **new sources, feature shifts, blocking recall, score calibration, and review backlog**.

A model raising precision from 80% to 90% while dropping matched record participation from 66% to 10% may be unfit for finding all profiles needing reconciliation.

### 13.2. Separate matching accuracy from pipeline timeliness

A matching system can be accurate on processed records yet take hours to reach data products. Timeliness requires tracking **event_at, received_at, matched_at, published_at**, deadlines, and watermarks separately.

Conversely, a fast job producing high false merges is not high quality. Monitor all DQ dimensions together and retain history to explain shifts after model updates.

## 14. Case-Study Exercises

### Exercise 1 — Computing precision, recall, and F1

Across the 12 example records, there are 6 gold-positive pairs. The model MATCHes 5 pairs, 4 of which are correct. Compute TP, FP, FN, precision, recall, and F1. Why is accuracy across all 66 pairs unsuitable as the sole metric?

### Exercise 2 — Distinguishing blocking and scoring

Blocking puts 5 of 6 true pairs into candidates. The scorer accurately MATCHes 4 of those 5. Compute **candidate recall**, **within-candidate recovery**, and **end-to-end direct recall**. Which stage should be inspected to fix FN R02–R03?

### Exercise 3 — Record coverage

Among 12 records, 11 participate in at least one candidate, 8 participate in at least one MATCH, and 3 of 4 multi-record gold entities have a TP link. Compute all three percentages and explain why they differ.

### Exercise 4 — Decision coverage

Out of eight candidates: 5 MATCH, 2 NON_MATCH, 1 REVIEW. Compute decision coverage and REVIEW rate. Can we claim the system "correctly processed 87.5% of pairs"?

### Exercise 5 — Cluster transitivity

Based on MATCH edges, list the cluster containing R04, R05, and R08. Count true/false pairs in that cluster. Why does direct FP R05–R08 create additional fallout on pair R04–R08?

### Exercise 6 — Threshold selection

Compare thresholds 0.95, 0.85, and 0.70 on the dataset, computing precision/recall. What else beyond F1 must a sensitive-profile consolidation system weigh?

### Exercise 7 — Incomplete gold labels

Only 60% of candidates have trusted labels, with the remainder mostly from a new market. Can precision on the 60% be published as full production precision? Design a sampling/reconciliation strategy to reduce bias.

### Exercise 8 — Hidden coverage failure

The POS connector stops ingesting data at 08:00, yet MATCH pairs from CRM/WEB retain high precision. Which metrics must be reported to catch the missing data that precision cannot reveal?

### Exercise 9 — Distinguishing false merges from false splits

A clerk wrongly merges two different people sharing a full name; meanwhile, the system leaves one customer with two profiles due to differing phone numbers. Name both error types and how their consequences and fixes differ.

### Exercise 10 — Comparing two model releases

Model A: precision 95%, recall 40%. Model B: precision 85%, recall 80%. Without FP/FN costs, label coverage, or source participation, can you declare one model universally better across all data products? What additional information do you need?

### Exercise 11 — SQL to find missing gold pairs

Write a query finding pairs sharing `gold_entity_id` that **are absent from `match_candidates`**. In the example, which pair appears? If a true pair receives REVIEW, how should it be treated in direct-pair recall reporting?

### Exercise 12 — Temporal rules

A business splits into two legal entities after Dec 01. Gold snapshots on Nov 20 and Dec 10 may define entity relationships differently. What metadata must be stored so current labels do not misgrade historical models?

### Answers and Hints

1. **TP=4, FP=1, FN=2**; precision **80%**, direct recall **66.67%**, F1 **72.73%**. Out of 66 pairs, 60 are negative, so TN inflates accuracy.
2. Candidate recall **5/6=83.33%**, recovery **4/5=80%**, direct recall **4/6=66.67%**. R02–R03 was **missed by blocking**; threshold scorers cannot directly MATCH a pair absent from candidates.
3. Candidate participation **11/12=91.67%**, matched participation **8/12=66.67%**, matchable entity coverage **3/4=75%**. Each measures a different subject and denominator; R08 was wrongly MATCHed yet still counts toward matched participation.
4. Decision coverage **7/8=87.5%**, REVIEW rate **1/8=12.5%**. These measure **decision progress**, not correctness.
5. Cluster **{R04,R05,R08}**; among three induced pairs, only **R04–R05** is true, while both **R04–R08** and **R05–R08** are false. One FP edge multiplies errors via transitive closure.
6. 0.95: **100%/16.67%**; 0.85: **80%/66.67%**; 0.70: **71.43%/83.33%** (precision/recall). Also weigh false-merge risk, hard constraints, review capacity, label quality, and timeliness.
7. **No**. Report label coverage/unknowns, stratify sampling across easy/hard regions, new markets, negatives, and pairs outside blocking; verify via authoritative sources, and weight estimates if sampling is non-uniform.
8. Monitor **expected vs. observed records** from registry/manifest, per-channel source participation, freshness/watermarks, candidate counts per source pair, review backlog, and missing-source rates.
9. Merging two distinct people is a **false merge / FP**; leaving one person as two profiles is a **false split / FN**. Fixing false merges requires auditing merged data impact; fixing false splits requires gathering linking evidence while ensuring no new FP is introduced.
10. **No**. You need intended usage, FP/FN costs, coverage, raw counts, label reliability, segment results, review SLA, and cluster quality.
11. Self-join the gold table by smaller `record_id`, **LEFT JOIN** candidates on both endpoints, and filter where candidate is NULL. Result is missing **R02–R03**. A REVIEW on a true pair counts as **not yet MATCHed in direct-pair recall**, while reporting REVIEW/UNKNOWN separately rather than defaulting to TN.
12. Store **gold_version, valid_from/valid_to, evaluated_at, as_of, identity policy version, source snapshot**, and change audit logs; never grade models with labels from the wrong effective period.

## 15. Checklist Before Publishing Matching Quality

- [ ] Defined **entity type, record grain, pair grain, and cluster policy**.
- [ ] Established an **expected record set independent** of the MATCH output table.
- [ ] Obtained **verified gold labels** with source, reliability, and version.
- [ ] Removed flipped duplicate pairs and checked for **self-pairs, orphan IDs, duplicate candidates**.
- [ ] Separated **TP, FP, FN, TN, and REVIEW/UNKNOWN**, never turning missing labels into negatives.
- [ ] Computed **pairwise precision, end-to-end recall, F1** using proper denominators.
- [ ] Measured **candidate recall** to detect FNs in blocking.
- [ ] Measured **decision coverage and REVIEW backlog**, never calling coverage accuracy.
- [ ] Measured **record participation, matchable entity coverage, and source coverage**.
- [ ] Evaluated **false merges / false splits and transitivity impact** in cluster outputs.
- [ ] Avoided relying on **all-pairs accuracy** as sole metric when positives are rare.
- [ ] Maintained **hold-out labels, hard positives/negatives, and segment-stratified sampling**.
- [ ] Tuned thresholds by **FP/FN costs and consumer needs**, not just peak F1.
- [ ] Established **manual adjudication, quarantine, provenance, and cluster-remediation audits**.
- [ ] Tracked **model/blocking/threshold/label/cluster versions**, source snapshots, and evaluation run history.
- [ ] Monitored **PII access, source completeness, pipeline freshness, drift, and review SLA**.
- [ ] Never treated strong matching metrics as proof that data is **complete, valid, accurate across all attributes, consistent, unique, or timely**.

**Conclusion:** Evaluating matching outcomes requires measuring **correctness among linked pairs**, **misses across all true relationships**, and **what portion of the expected data was actually inspected and decided**. Precision, recall, F1, blocking recall, decision/record/entity coverage, and cluster quality answer distinct questions. Using authoritative labels, PostgreSQL/Java checks, false-merge/false-split monitoring, and versioned model/review history, **DATA_QUALITY** teams can build trustworthy entity records without hiding gaps behind flattering numbers on an under-covered dataset.
