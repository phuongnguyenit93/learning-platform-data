# Setting Thresholds for Auto-Merge, Auto-Split, and Human Review

A customer management system receives two profiles from CRM and the mobile app. The matching model gives this pair a score of `0.998`: should they be **automatically merged** into the same entity? For another pair scoring `0.015`, can it **automatically determine they are not the same entity**? And if a pair **already inside the same customer group** suddenly drops to `0.015` after a data update, should the system **automatically split the active group**?

These three questions look alike, yet carry **very different risk levels and data consequences**. A wrong merge can mix transactions, personal data, or access permissions. A missed link can overcount customers. Splitting a group already used by other systems can break foreign-key references, history, and published reports. Hence **match-score thresholds are only one part of a decision policy**, never an automatic command to mutate data.

This lesson belongs to the **Entity Matching** chapter of the **DATA_QUALITY** module. Within the module, learners evaluate data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, while practicing data profiling, rules/metrics, anomaly detection, erroneous record handling, pipeline monitoring, and quality control with SQL/Java. This lesson focuses on designing **auto-link, auto-no-link, and review zones**, calibrating thresholds on evidence, and safeguarding auditable merge/split workflows.

> **Key takeaway:** A high `match_score` **is not enough to allow a merge**, a low score **is not enough to automatically split an existing cluster**, and "no candidate" **does not guarantee two entities are different**. Combine thresholds with hard constraints, evidence quality, usage purpose, and decision history.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **auto-link/auto-merge**, **auto-no-link (not linking a pair)**, **review**, and **splitting/unmerging an existing link**.
2. Design a **two-threshold, three-zone** rule for candidate pairs, backed by evidence gates and non-violable constraints.
3. Explain the difference between **similarity scores**, **calibrated probabilities**, **deterministic rules**, and **authoritative judgments**.
4. Choose thresholds based on **false merges, missed links, error costs, review capacity, precision/recall**, and consumer risk levels.
5. Distinguish **candidate generation (blocking)**, **pair classification**, **cluster construction**, and **survivorship**; avoid conflating metrics across stages.
6. Write PostgreSQL SQL to classify pairs by policy version, count decision outcomes, and reconcile results against validation labels.
7. Use Java 17+ to implement decision-zone logic consistent with SQL so scores never bypass safety gates.
8. Design **review workflows, decision reversal, auditing, shadow runs, replay**, and downstream impact monitoring.

## 2. Clarifying "Merge", "Split", and "Review"

### 2.1. Classifying unlinked candidate pairs

Suppose profiles `A` and `B` are already identified as an eligible **candidate pair** within permitted comparison scope.

| Decision | Meaning | Does it change global entity ID immediately? |
|---|---|---|
| **AUTO_LINK_CANDIDATE** | Score and evidence are strong enough to propose automatic linking | **Not yet**. Must still pass cluster-level safety checks and publication transactions. |
| **AUTO_NO_LINK** | Evidence suffices not to link this pair in the **current evaluation version** | Creates no link; **does not delete** any existing links. |
| **REVIEW** | Cannot decide safely from available data | Queued for review, retaining both sources and evidence. |
| **UNKNOWN/NOT_EVALUATED** | Missing data, ungenerated candidate, or failed check | Never auto-label as `NON_MATCH`. |

In many references, `AUTO_NO_LINK` is called **auto-reject**, **auto-nonmatch**, or loosely **"auto-split" at the pair-matching step**. That phrasing **does not mean** splitting an already-merged entity cluster.

### 2.2. Splitting an existing link is a different business operation

If profiles A and B **already share `global_entity_id`**, concluding "no new link should be added" is not enough to modify data. The system may need to:

- Inspect other edges in the cluster: are A–C and C–B still valid?
- Check **cannot-link** constraints or conflicting verified IDs.
- Identify affected people, revenue, accounts, permissions, and downstream facts.
- Emit a **SPLIT_REVIEW** decision or dedicated approved split workflow.
- Recompute source→entity maps, alias keys, effective history, and published datasets.

**Core rule of this lesson:** a low `score` automatically **refrains from creating a new link** for unlinked pairs, yet a low `score` on a pair **already in the same cluster** triggers only a **split review signal**. Automatic unmerging is appropriate only with **conclusive evidence, a dedicated approved policy, and full recovery mechanisms**; it is never the default of a two-threshold model.

## 3. Crucial Premise: What Does a Score Mean?

A model can return:

- **Similarity score:** textual/embedding closeness by formula, e.g., `0.98`. Not necessarily a probability.
- **Rule score:** weighted sum, e.g., matching phone +60, matching DOB +20, similar name +15. This is a **designer-defined scale**, not a probability.
- **Calibrated match probability:** estimate `P(same entity | evidence, population, model)` validated for calibration on matching evaluation data.
- **Authoritative evidence:** authoritative proof, such as a validly verified cannot-link constraint. This can veto any score.

A score of `0.99` **does not automatically mean "99% sure it is the same person"** unless the model is calibrated. Moreover, probability is valid only within the **tested source/cohort/context**: shifted distributions, different missingness, or altered label quality can invalidate calibration.

### 3.1. Do not turn missing metadata into negative evidence

Suppose a pair has:

| Feature | Profile A | Profile B | Interpretation |
|---|---|---|---|
| Name | Nguyễn Văn An | Nguyễn V. An | Similarity signal; insufficient to conclude |
| Phone | `+84901234567` | `NULL` | **Missing evidence**, not different number |
| DOB | `1990-05-12` | `NULL` | Unknown, not different DOB |
| Tenant | T1 | T1 | Comparable if policy permits |
| Source | CRM | APP | Two independent namespaces |

If a scorer treats missing fields as `0` points and pushes the pair into `AUTO_NO_LINK`, the system will **wrongly split sparse pairs**, especially from sources with many `NULL`s. Check `evidence_ready`, feature coverage, and per-source missingness patterns before deciding.

### 3.2. Hard constraints take precedence over scores

Examples:

- **Prohibit cross-tenant comparison/linking** without explicit policy and processing authorization.
- An approved **verified cannot-link** forbids merging two IDs despite highly similar names/phones.
- When authoritative sources confirm two identifiers belong to **two different entities**, never let a `0.9999` model score auto-merge them.
- A pair where `cannot-link` conflicts with `strong positive evidence` requires **CONFLICT_REVIEW**, never picking whichever score looks larger.
- Policy can require **at least one independent, verified positive signal** before auto-merging, preventing merges based solely on common names.

Hard constraints must specify **source, effective period, access rights, approver, and version**, rather than guesses or untrusted fields.

## 4. Two-Threshold, Three-Zone Policy

For an **unlinked** pair passing eligibility and evidence checks, let `p` be the calibrated match probability:

\[
0 \le p \le 1
\]

Choose two thresholds:

\[
T_{\text{no-link}} < T_{\text{auto-link}}
\]

Illustrative rule:

\[
\operatorname{decision}(p)=
\begin{cases}
\text{AUTO\_NO\_LINK}, & p\le T_{\text{no-link}}\\
\text{REVIEW}, & T_{\text{no-link}}<p<T_{\text{auto-link}}\\
\text{AUTO\_LINK\_CANDIDATE}, & p\ge T_{\text{auto-link}}
\end{cases}
\]

**Apply this formula only after passing safety gates.** Verified/cannot-link conflicts, missing metadata, or unsafe clusters route the decision to **REVIEW/BLOCK** regardless of `p`.

In this lesson, use **illustrative** thresholds:

```text
T_no_link   = 0.020000
T_auto_link = 0.995000

0.000000 ─── 0.020000 ─────────────── 0.995000 ───── 1.000000
        AUTO_NO_LINK           REVIEW              AUTO_LINK_CANDIDATE
       (create no link)    (needs evidence)      (pending cluster gate)
```

These thresholds intentionally leave a wide review zone because **false merges carry high risk**. Another source may require different calibrated thresholds; never copy `0.995/0.02` as an "industry standard".

### 4.1. Concrete decision table

| Pair | `p` | Evidence | Already same entity? | Outcome |
|---|---:|---|---|---|
| A–B | 0.998 | Sufficient, strong positive evidence, cluster safe | No | **AUTO_LINK_CANDIDATE** |
| A–C | 0.800 | Sufficient, yet inconclusive | No | **REVIEW** |
| A–D | 0.010 | Sufficient, no conflict between score and evidence | No | **AUTO_NO_LINK** |
| A–E | 0.999 | Has `verified cannot-link` | No | **AUTO_NO_LINK_BY_RULE / BLOCK** |
| A–F | 0.999 | Missing a mandatory signal for auto-merge | No | **REVIEW** |
| A–G | 0.010 | Sufficient | **Yes** | **SPLIT_REVIEW**, no auto-unmerge |
| A–H | 0.999 | Verified `cannot-link` | **Yes** | **SPLIT_REVIEW / INCIDENT** |
| A–I | `NULL` | Uncomputable due to missing source | No | **UNKNOWN/REVIEW**, not auto no-link |

**Explanation:** `AUTO_LINK_CANDIDATE` means the pair clears the **entry threshold** to attempt merging; **cluster transitivity, cluster-wide cannot-link constraints, history, and publication permissions** must still be checked before committing. A pair with `p=0.998` must not be linked if it puts two verified distinct entities into the same cluster.

### 4.2. No candidate ≠ automatic no-link

A pair not produced by blocking **has no `p`**. If the pipeline marks every pair outside the candidate set as `NON_MATCH`, it misses:

- Someone who changed phone numbers.
- Two sources missing matching fields.
- Differently spelled names or mismatched timestamps.
- Overly narrow blocking rules missing minority cohorts or new sources.

Measure **blocking recall**, `no_candidate_record_pct`, and keep dedicated review/handling paths for sparse sources. Auto-no-link applies only when a **pair has been evaluated** under contract with reliable probability/conditions.

## 5. Choosing Thresholds by Error Consequence Instead of Intuition

### 5.1. Two error types with asymmetric costs

- **False merge (FP):** two distinct entities receive a shared global ID. Can mix permissions, personal data, transactions, or credit limits.
- **Missed link (FN):** two profiles of the same entity remain unlinked. Can overcount customers, degrade UX, or fragment behavioral totals.
- **Review cost:** reviewer time and cost, decision latency, risk of human error.
- **Split/restatement cost:** updating consumers, fixing key maps, restating reports, and managing incidents when a false merge is uncovered.

When false merges are far costlier, `T_auto_link` generally needs to be **higher**; yet raising it pushes more pairs to **REVIEW** and lowers automated recall. No single metric can be optimized in isolation.

### 5.2. Decision cost model

If `p` is a **calibrated probability**, temporarily assume:

- `C_FP`: cost of wrongly merging two different entities.
- `C_FN`: cost of failing to link two profiles of the same entity.
- `C_review`: cost of sending a pair for adjudication (ignoring reviewer errors).

Illustrative expected cost per action:

\[
E[\text{merge}] = (1-p)\,C_{FP}
\]

\[
E[\text{no-link}] = p\,C_{FN}
\]

\[
E[\text{review}] \approx C_{\text{review}}
\]

Assume **conventional cost units**, not market currency:

```text
C_FP     = 1000
C_FN     = 100
C_review = 6
```

| `p` | `E[merge]` | `E[no-link]` | `E[review]` | Interpretation |
|---:|---:|---:|---:|---|
| 0.998 | 2 | 99.8 | 6 | Merging has lowest cost **if all gates pass** |
| 0.990 | 10 | 99 | 6 | Review is cheaper than auto-merging |
| 0.020 | 980 | 2 | 6 | Not linking unlinked pair has lowest cost |

This **explains the rationale** of two thresholds. Real thresholds also depend on **clustering costs, review error, compliance, cluster risk, and operational capacity**; minimizing expected cost in a toy model never replaces business-owner sign-off.

### 5.3. Do not mechanically extrapolate pair costs to clusters

If A links B, B links C, yet A and C are verified **unable to be the same person**, adding edge B–C can cause a **cluster-wide false merge**. The expected cost of an edge depends on **cluster size, consumer count, and published data**, not merely pair probability.

Therefore, at **auto-link execution**, check constraints across the **union of both clusters**, not just `p(A,B)`. Large clusters, sensitive transactions, or conflicting identifiers favor **review/access protection**.

## 6. Calibrate Scores Before Trusting Thresholds

### 6.1. Calibrated probability is not just a nice column name

To verify whether a model's `p=0.90` makes sense, take independently evaluated pairs around score 0.90 and inspect whether the **true MATCH** rate is near 90%. Use:

- Reliability diagrams across probability bins.
- Brier score or log loss on verified labels.
- Calibration across sources, tenants/segments, missingness bands, and time.
- Calibration comparisons between training, validation, and post-deployment data.

Artificially balancing classes or sampling labels mostly from `REVIEW` causes predicted probabilities **not to reflect production MATCH base rates**. Calibration must account for **base rate** and sampling design; never assume raw model outputs are calibrated probabilities.

### 6.2. Train/validation/test splits must prevent entity leakage

Having `(A,B)` in train and `(A,C)` in test leaks data if A is the same entity with similar linking data. For entity matching:

1. Split by **global entity / connected components / time or source** depending on test goal, rather than randomly splitting pairs.
2. Define gold labels with evidence and an adjudication workflow.
3. Keep **REVIEW**, `UNDECIDABLE`, and unlabeled pairs separate from confirmed `NON_MATCH`.
4. Evaluate cohorts with missing fields, new sources, phone changes, common names, and shared addresses.
5. Hold out a test set untouched during threshold tuning; tune on validation, report on holdout.
6. Monitor post-deployment via shadow scoring and stratified/random sampling across **all three zones**, not just human-reviewed cases.

Tuning thresholds on the exact dataset used for reporting causes **overfitting**. Report confidence intervals and sample sizes, especially when false merges are rare yet severe.

## 7. Quantitative Example: Automation Rates and Residual Errors

Suppose **10,000 candidate pairs** are independently labeled to evaluate **all three decision zones**. Pairs outside the candidate set are excluded here.

| Decision zone | Pair count | True MATCH | True NON_MATCH |
|---|---:|---:|---:|
| **AUTO_LINK_CANDIDATE** after pair gates | 450 | 448 | 2 |
| **AUTO_NO_LINK** | 6,500 | 5 | 6,495 |
| **REVIEW** | 3,050 | 100 | 2,950 |
| **Total** | **10,000** | **553** | **9,447** |

From the table:

```text
Auto-decision coverage
  = (450 + 6500) / 10000 = 69.50%

Review rate
  = 3050 / 10000 = 30.50%

Precision of auto-link proposals
  = 448 / 450 ≈ 99.5556%

False merge pair rate (if all auto links are committed)
  = 2 / 450 = 0.4444% among proposed links

Negative predictive value of auto-no-link
  = 6495 / 6500 ≈ 99.9231%

Missed matches in auto-no-link zone
  = 5 / 6500 ≈ 0.0769% among auto-no-links

Current confirmed-link recall on candidate pool
  = 448 / 553 ≈ 81.01%

If all 100 MATCH pairs in REVIEW are verified and linked properly,
maximum candidate-pool recall then
  = (448 + 100) / 553 ≈ 99.10%
```

**Lesson:** 99.56% precision still leaks **2 false merges** if all auto-link pairs are committed. For access-control data, that may be **unacceptable risk**, requiring cluster/verified-evidence gates, higher thresholds, or human approval. Likewise, auto-no-link misses **5 true MATCH pairs**, and the review backlog holds **100 unresolved MATCH pairs**.

These rates **are not system-wide end-to-end recall** because true matches dropped during blocking are not counted. Nor does the **cluster-level** false-merge rate mechanically equal `2/450`: one bad edge can merge multiple profiles.

### 7.1. When labels are incomplete

In practice, gold labels rarely cover every pair. Labeling only the **3,050 REVIEW pairs** without auditing auto-link and auto-no-link zones **cannot** justify assuming zero errors in both automated zones.

Evaluation sampling design:

- Sample randomly or via **stratified sampling with known inclusion probabilities** from auto-link, auto-no-link, and review zones.
- Oversample high-risk cohorts, reporting separately or using **appropriate sampling weights** for population estimates.
- Inspect multiple sources, common-name groups, missing DOB/phone, and version transitions.
- Ensure human labelers **do not rely solely on model outputs**; adjudicate disagreements.
- Report `labeled_count`, `unlabeled_count`, coverage, error bars/CIs, and review breakdown by source.

Never report "99.9% precision" without stating **sample, scope, and labeling methodology**.

## 8. Pair Thresholds Differ from Cluster Split Thresholds

### 8.1. Why is a low score insufficient to split?

Suppose a current cluster holds A, B, C:

```text
A ── verified MATCH ── B
                       │
                       └── evidenced MATCH ── C

New model scores p(A,C) = 0.01.
```

`p(A,C)=0.01` does not prove A–B or B–C is wrong: A and C might lack overlapping features or the model ignores historical states. Pairwise models **do not guarantee prediction transitivity**. Never drop C or reassign entity IDs purely from one pair's low score.

### 8.2. Policy for handling existing links

Separate three actions:

1. **KEEP_EXISTING_LINK:** insufficient evidence to alter published relationships.
2. **SPLIT_REVIEW:** very low score, verified cannot-link, or serious conflict detected; freeze new merges and investigate cluster.
3. **APPROVED_SPLIT:** after adjudication, recompute the link graph and execute the split with version, lineage, and transaction/restatement.

If an organization truly wants **automatic splitting**, it needs a **separate, stricter policy** usually requiring:

- **Conclusive, trusted, currently effective evidence** that part of the link is wrong, not merely a low score.
- Clear identification of **which edges to revoke** without breaking other verified links.
- Simulated **post-split cluster partitioning** free of cannot-links/conflicts.
- Old/new **source record → global entity ID** map and fact migration plan.
- **Two-phase/transactional publication**, permission and consumer checks, and rollback/split reversal.
- Data-owner approval for cases **exempt from human review**, with documented risk and auditing.

In this lab, **automatic splitting is prohibited**: score-based detections always emit `SPLIT_REVIEW`. This protects downstream data and makes clear that auto **no-link** on a candidate **is not** auto **unmerge**.

### 8.3. Review thresholds for existing links may differ from no-link thresholds

Illustrative choices:

```text
T_no_link = 0.020000      -- UNLINKED pair
T_link    = 0.995000      -- UNLINKED pair
T_split_review = 0.050000 -- LINKED pair; route to review, DO NOT split
```

Threshold `0.05` only **flags existing links worth inspecting**, never authorizing automatic splits. It may vary with effective age, new-data reliability, and review cost.

## 9. PostgreSQL: Storing Pair Scores and Versioned Policies

Examples use **PostgreSQL 15+** and assume a **canonically ordered candidate-pair set** with one row per pair per evaluation. Source identifiers are synthetic; never store PII such as names or phones directly in high-cardinality metric labels.

### 9.1. Policy table

```sql
CREATE TABLE dq_match_policy (
    policy_version TEXT PRIMARY KEY,
    auto_no_link_max NUMERIC(7,6) NOT NULL,
    auto_link_min NUMERIC(7,6) NOT NULL,
    existing_link_review_max NUMERIC(7,6) NOT NULL,
    policy_owner TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    CHECK (
        auto_no_link_max >= 0
        AND auto_no_link_max < auto_link_min
        AND auto_link_min <= 1
    ),
    CHECK (
        existing_link_review_max >= 0
        AND existing_link_review_max <= 1
    )
);

-- Values are for illustration only, not industry standards.
INSERT INTO dq_match_policy (
    policy_version, auto_no_link_max, auto_link_min,
    existing_link_review_max, policy_owner, approved_at
)
VALUES (
    'demo-v1', 0.020000, 0.995000,
    0.050000, 'DATA_STEWARD',
    '2026-12-01T00:00:00Z'::TIMESTAMPTZ
);
```

In production add `valid_from/valid_to`, tenant/segment/consumer scope, reviewer/approval ID, model compatibility, and override policies. **Never overwrite `demo-v1` values once used in decisions**; create a new version for reproducibility.

### 9.2. Candidate score table

```sql
CREATE TABLE dq_pair_score (
    evaluation_id TEXT NOT NULL,
    pair_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    left_source TEXT NOT NULL,
    left_source_id TEXT NOT NULL,
    right_source TEXT NOT NULL,
    right_source_id TEXT NOT NULL,
    calibrated_match_probability NUMERIC(7,6),
    evidence_ready BOOLEAN NOT NULL,
    strong_positive_evidence BOOLEAN NOT NULL,
    hard_cannot_link BOOLEAN NOT NULL,
    currently_linked BOOLEAN NOT NULL,
    cluster_safe BOOLEAN NOT NULL,
    policy_version TEXT NOT NULL
        REFERENCES dq_match_policy(policy_version),
    model_version TEXT NOT NULL,
    blocking_version TEXT NOT NULL,
    PRIMARY KEY (evaluation_id, pair_id),
    CHECK (
        calibrated_match_probability IS NULL
        OR calibrated_match_probability BETWEEN 0 AND 1
    )
);
```

**Preconditions before using the table:**

1. `pair_id` must be an **A/B-order-independent** pair key built from namespaced IDs, with a unique constraint and zero multiplication from multiple blocking passes.
2. Both records belong to the **same permitted linking scope**. Cross-tenant pairs or restricted attributes must be blocked **before** scoring; `hard_cannot_link` holds approved veto evidence.
3. `calibrated_match_probability` is valid only with a `model_version` verified for calibration in the matching segment.
4. `evidence_ready` indicates **sufficient information and passing source checks**; `strong_positive_evidence` is determined by a versioned rule.
5. `currently_linked` and `cluster_safe` must be computed against an **entity map snapshot aligned with evaluation time**. `cluster_safe` here is a **precheck** only and must be re-verified transactionally when committing merges.
6. `evaluation_id` binds to `as_of`, data snapshots, gold label version when present, and owner/app. Never reuse the same `pair_id` across distinct evaluations without `evaluation_id`.

## 10. SQL: Classifying Pairs with Gates First, Thresholds Second

This query returns **proposed actions** without directly modifying global entity IDs.

```sql
-- $1: finalized evaluation_id.
WITH classified AS (
    SELECT
        s.evaluation_id,
        s.pair_id,
        s.tenant_id,
        s.policy_version,
        s.model_version,
        s.calibrated_match_probability,
        CASE
            -- Existing link with veto evidence:
            WHEN s.hard_cannot_link AND s.currently_linked
                THEN 'SPLIT_REVIEW'
            -- Unlinked pair with verified veto:
            WHEN s.hard_cannot_link
                THEN 'AUTO_NO_LINK_RULE'
            -- Do not drop existing link just due to missing/low score:
            WHEN s.currently_linked
             AND (
                NOT s.evidence_ready
                OR s.calibrated_match_probability IS NULL
                OR s.calibrated_match_probability
                    <= p.existing_link_review_max
             )
                THEN 'SPLIT_REVIEW'
            WHEN s.currently_linked
                THEN 'KEEP_EXISTING_LINK'
            -- Unlinked pair lacking sufficient evidence:
            WHEN NOT s.evidence_ready
              OR s.calibrated_match_probability IS NULL
                THEN 'REVIEW'
            -- Strong positive signal contradicts low score:
            WHEN s.strong_positive_evidence
             AND s.calibrated_match_probability
                    <= p.auto_no_link_max
                THEN 'REVIEW_CONFLICT'
            -- Auto-merge threshold emits candidate for commit only:
            WHEN s.calibrated_match_probability
                    >= p.auto_link_min
             AND s.strong_positive_evidence
             AND s.cluster_safe
                THEN 'AUTO_LINK_CANDIDATE'
            -- Auto no-link for UNLINKED pair:
            WHEN s.calibrated_match_probability
                    <= p.auto_no_link_max
                THEN 'AUTO_NO_LINK_SCORE'
            ELSE 'REVIEW'
        END AS proposed_action
    FROM dq_pair_score AS s
    JOIN dq_match_policy AS p
      ON p.policy_version = s.policy_version
    WHERE s.evaluation_id = $1
)
SELECT *
FROM classified
ORDER BY tenant_id, pair_id;
```

### 10.1. Condition ordering is part of the contract

- `hard_cannot_link` runs **before** score: high `p` cannot bypass veto rules.
- `currently_linked` runs **before** new-pair thresholds: never run `AUTO_NO_LINK_SCORE` on pairs already sharing a global ID.
- `evidence_ready=FALSE` or `NULL` score never falls into no-link solely due to missing attributes.
- `strong_positive_evidence=TRUE` paired with an ultra-low score produces **REVIEW_CONFLICT**, avoiding blind auto-decisions when evidence and model disagree.
- `cluster_safe=FALSE` blocks auto-link and routes to review.
- `AUTO_LINK_CANDIDATE` does not update `entity_link_history`; the **execution layer** must re-check cluster consistency and idempotency inside the transaction.

When a pair has a high score yet lacks `strong_positive_evidence`, the query returns **REVIEW**. This may lower automation rates while guarding against auto-merging purely on common names/addresses.

### 10.2. Do not use `COALESCE` to hide `NULL` scores

`COALESCE(calibrated_match_probability, 0)` turns **unmeasurable** into `0`, pushing pairs into `AUTO_NO_LINK_SCORE`. That is a DQ bug: missing evidence is not evidence of non-match.

When the model fails to score or misses an attribute source, record **`UNKNOWN_SCORE`, `MISSING_FEATURE`, or `REVIEW`** with a specific reason code and track it separately.

## 11. SQL: Decision Counts, Review Backlog, and Label Evaluation

### 11.1. Persist traceable outcomes

An illustrative operational result table:

```sql
CREATE TABLE dq_pair_decision (
    evaluation_id TEXT NOT NULL,
    pair_id TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    proposed_action TEXT NOT NULL,
    decided_at TIMESTAMPTZ NOT NULL,
    evidence_ref TEXT,
    PRIMARY KEY (evaluation_id, pair_id),
    CHECK (proposed_action IN (
        'AUTO_LINK_CANDIDATE', 'AUTO_NO_LINK_RULE',
        'AUTO_NO_LINK_SCORE', 'REVIEW', 'REVIEW_CONFLICT',
        'SPLIT_REVIEW', 'KEEP_EXISTING_LINK'
    ))
);
```

In real systems, **proposed** decisions and **executor/human-approved** decisions are two layers: also store `execution_status`, `actor`, `reviewer_id`, `override_reason`, `source_snapshot_id`, and `supersedes_decision_id`. The table above holds proposed decisions for one evaluation. Reruns under the same version use an idempotency key; policy changes write a new run/evaluation rather than overwriting audit logs.

### 11.2. Count by action type

```sql
SELECT
    proposed_action,
    COUNT(*) AS pair_count
FROM dq_pair_decision
WHERE evaluation_id = $1
GROUP BY proposed_action
ORDER BY pair_count DESC;
```

Combine with the finalized candidate pool size to compute:

```text
auto_link_candidate_pct =
    100 × count(AUTO_LINK_CANDIDATE) / assessed_candidate_pairs

auto_no_link_pct =
    100 × count(AUTO_NO_LINK_RULE or AUTO_NO_LINK_SCORE)
        / assessed_candidate_pairs

review_backlog_pct =
    100 × count(REVIEW, REVIEW_CONFLICT, SPLIT_REVIEW)
        / assessed_candidate_pairs
```

In product reporting, separate **new pairs** from **already-linked pairs** rather than mixing them into one denominator. `KEEP_EXISTING_LINK` is not a new merge decision; `SPLIT_REVIEW` carries different costs and consequences from `REVIEW` on unlinked pairs.

### 11.3. Reconciling against gold labels

Suppose `dq_pair_gold_label(evaluation_id,pair_id,gold_label,adjudicated_at)` holds `MATCH` or `NON_MATCH` labels produced by independent adjudication. The query below **measures only pairs with gold labels**, never extrapolating to unassessed pairs.

```sql
SELECT
    d.proposed_action,
    COUNT(*) AS labeled_pairs,
    COUNT(*) FILTER (
        WHERE g.gold_label = 'MATCH'
    ) AS gold_matches,
    COUNT(*) FILTER (
        WHERE g.gold_label = 'NON_MATCH'
    ) AS gold_nonmatches
FROM dq_pair_decision AS d
JOIN dq_pair_gold_label AS g
  ON g.evaluation_id = d.evaluation_id
 AND g.pair_id = d.pair_id
WHERE d.evaluation_id = $1
  AND g.gold_label IN ('MATCH', 'NON_MATCH')
GROUP BY d.proposed_action
ORDER BY d.proposed_action;
```

For `AUTO_LINK_CANDIDATE`, `gold_nonmatches` are **false-link candidates**; for `AUTO_NO_LINK_SCORE` or `AUTO_NO_LINK_RULE`, `gold_matches` are **missed matches** if the system truly refrains from linking. `REVIEW` should not be counted as NON_MATCH before reviewers decide.

To evaluate production-wide when gold labels are a sample, store **sampling method, inclusion probability, and weights**. Never report rates from a suspicious-only sample as system-wide error rates. Unlabeled data must appear in `unlabeled_pairs` reports and verification status dashboards.

### 11.4. Slice by source, segment, and time

Beyond totals, break down by:

- `source_pair`: CRM↔APP, ERP↔CRM, etc.
- `tenant` and permitted segments, avoiding mixing incomparable cohorts.
- `blocking_version`, `model_version`, `policy_version`, `run_mode`.
- Presence/absence of email, phone, DOB; data age and source confidence.
- Score bands near `T_no_link` or `T_auto_link`.
- Cluster size, count of strong cannot-link conflicts, impacted consumers.
- `review_queue_age_p95`, `adjudication_agreement`, and `UNDECIDABLE` rate.

A threshold working well for cohorts with strong identifiers may fail cohorts having only names/addresses. If applying segment-specific policies, ensure each segment has **adequate validation data, usage authorization, and versioning**; avoid proliferating arbitrary thresholds just to boost automation rates.

## 12. Java 17+: Enforcing the Same Policy Logic Without Scores Bypassing Gates

The Java example below separates **eligibility**, **existing links**, **veto constraints**, **evidence**, and **score thresholds**. It uses `BigDecimal` to compare configured thresholds accurately; storing scores as decimals **does not itself prove scores are calibrated**.

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class EntityMatchDecisionGate {
    public enum Action {
        AUTO_LINK_CANDIDATE,
        AUTO_NO_LINK_RULE,
        AUTO_NO_LINK_SCORE,
        REVIEW,
        REVIEW_CONFLICT,
        SPLIT_REVIEW,
        KEEP_EXISTING_LINK
    }

    public record Policy(
        BigDecimal noLinkMax,
        BigDecimal autoLinkMin,
        BigDecimal existingLinkReviewMax
    ) {
        public Policy {
            Objects.requireNonNull(noLinkMax);
            Objects.requireNonNull(autoLinkMin);
            Objects.requireNonNull(existingLinkReviewMax);

            BigDecimal zero = BigDecimal.ZERO;
            BigDecimal one = BigDecimal.ONE;
            if (noLinkMax.compareTo(zero) < 0
                    || noLinkMax.compareTo(autoLinkMin) >= 0
                    || autoLinkMin.compareTo(one) > 0
                    || existingLinkReviewMax.compareTo(zero) < 0
                    || existingLinkReviewMax.compareTo(one) > 0) {
                throw new IllegalArgumentException(
                    "Invalid matching policy thresholds"
                );
            }
        }
    }

    public record Pair(
        String pairId,
        BigDecimal probability,
        boolean evidenceReady,
        boolean strongPositiveEvidence,
        boolean hardCannotLink,
        boolean currentlyLinked,
        boolean clusterSafe
    ) {}

    public record Decision(Action action, String reasonCode) {}

    public static Decision evaluate(Pair p, Policy policy) {
        Objects.requireNonNull(p);
        Objects.requireNonNull(policy);

        // Pair must originate from a permitted namespace/tenant.
        // Otherwise, upstream returns NOT_ELIGIBLE; do not run
        // the model or pass PII out of scope.
        if (p.pairId() == null || p.pairId().isBlank())
            throw new IllegalArgumentException("Missing pair key");

        BigDecimal score = p.probability();
        if (score != null &&
                (score.compareTo(BigDecimal.ZERO) < 0
                 || score.compareTo(BigDecimal.ONE) > 0)) {
            throw new IllegalArgumentException("Score out of range");
        }

        if (p.hardCannotLink()) {
            return new Decision(
                p.currentlyLinked()
                    ? Action.SPLIT_REVIEW
                    : Action.AUTO_NO_LINK_RULE,
                "VERIFIED_CANNOT_LINK"
            );
        }

        if (p.currentlyLinked()) {
            if (!p.evidenceReady() || score == null
                    || score.compareTo(
                        policy.existingLinkReviewMax()) <= 0) {
                return new Decision(
                    Action.SPLIT_REVIEW,
                    "EXISTING_LINK_NEEDS_REVIEW"
                );
            }
            return new Decision(
                Action.KEEP_EXISTING_LINK, "NO_CHANGE"
            );
        }

        if (!p.evidenceReady() || score == null)
            return new Decision(
                Action.REVIEW, "INSUFFICIENT_EVIDENCE"
            );

        if (p.strongPositiveEvidence()
                && score.compareTo(policy.noLinkMax()) <= 0) {
            return new Decision(
                Action.REVIEW_CONFLICT,
                "POSITIVE_EVIDENCE_VS_LOW_SCORE"
            );
        }

        if (score.compareTo(policy.autoLinkMin()) >= 0
                && p.strongPositiveEvidence()
                && p.clusterSafe()) {
            return new Decision(
                Action.AUTO_LINK_CANDIDATE, "HIGH_CONFIDENCE"
            );
        }

        if (score.compareTo(policy.noLinkMax()) <= 0)
            return new Decision(
                Action.AUTO_NO_LINK_SCORE, "LOW_CONFIDENCE"
            );

        return new Decision(
            Action.REVIEW, "GRAY_ZONE_OR_CLUSTER_RISK"
        );
    }

    public static void main(String[] args) {
        Policy policy = new Policy(
            new BigDecimal("0.020000"),
            new BigDecimal("0.995000"),
            new BigDecimal("0.050000")
        );

        Pair newCandidate = new Pair(
            "T1:CRM-1|APP-9",
            new BigDecimal("0.998000"),
            true, true, false, false, true
        );
        System.out.println(
            evaluate(newCandidate, policy).action()
        ); // AUTO_LINK_CANDIDATE

        Pair lowScoringExisting = new Pair(
            "T1:CRM-2|APP-7",
            new BigDecimal("0.010000"),
            true, false, false, true, true
        );
        System.out.println(
            evaluate(lowScoringExisting, policy).action()
        ); // SPLIT_REVIEW, does NOT auto-split

        Pair cannotLink = new Pair(
            "T1:CRM-3|APP-8",
            new BigDecimal("0.999000"),
            true, true, true, false, true
        );
        System.out.println(
            evaluate(cannotLink, policy).action()
        ); // AUTO_NO_LINK_RULE
    }
}
```

**Limitations to understand:**

- Java accepts a `Pair` already checked upstream for **matching permission, tenant, source keys, and candidate dedup**; it does not retrieve candidates or enforce PII access control.
- `probability` must come from a calibration-verified model. The code does not train, calibrate, or check model drift.
- `AUTO_LINK_CANDIDATE` does not update global entity tables; the executor must **re-check cluster safety at commit time** and persist idempotent audit/transactions.
- `SPLIT_REVIEW` opens an investigation only: **it does not revoke existing edges** inside this method.
- `hardCannotLink` is evidenced/verified data, not an arbitrary model-inferred flag.
- For `UNKNOWN` caused by unready reference sources or permission check errors, orchestration should **halt and log a distinct error state**, rather than passing a fake `evidenceReady=true`.

## 13. Designing Review Queues and Human Adjudication

You cannot simply emit `REVIEW` and forget it. A queue needs:

```text
review_case_id
evaluation_id, pair_id, tenant_id
source_keys, pair_type, current_link_status
proposed_action, reason_codes
score, score_band, model_version, policy_version
blocking_version, normalizer_version
safe_evidence_refs, source_snapshot_id
created_at, due_at, priority, reviewer_id
review_status, adjudicated_label, reviewed_at
second_reviewer_id, disagreement_resolution
supersedes_decision_id, downstream_impact_ref
```

### 13.1. Prioritize by risk, not merely proximity to threshold

Pairs should be prioritized when:

- A **cannot-link conflict** or false-merge signal affects a published cluster.
- Financial, access-control, compliance, or privacy data is involved.
- A new edge would join **two large clusters** with many sources and consumers.
- Score is near `T_auto_link` yet lacks sufficient strong evidence.
- A new model alters a previously approved decision.
- Review SLAs or dashboard publication deadlines are approaching.

Pairs "near 0.5" are not necessarily highest priority. Queues need **owners, SLA targets, backlog caps, escalation, and periodic audits**.

### 13.2. Do not label based on model score

Reviewers must inspect **appropriate source evidence, verification status, and effective dates**, not rubber-stamp `p=0.998`. Some cases require **two independent reviewers** or an adjudicator.

Labels should include:

- `MATCH`: sufficient evidence confirming the same entity within scope.
- `NON_MATCH`: sufficient evidence confirming different entities.
- `UNDECIDABLE`: lacking conclusive evidence.
- `NEEDS_SOURCE_CORRECTION`: missing/erroneous data requiring source remediation.
- `SPLIT_APPROVED` or `SPLIT_REJECTED`: specifically for existing links per workflow.

Never coerce `UNDECIDABLE` to `NON_MATCH` for training; that distorts calibration and increases missed links.

## 14. From Auto-Link Proposals to Safe Cluster Merges

Executing an `AUTO_LINK_CANDIDATE` requires at minimum:

1. **Idempotency check:** has this pair already been decided/transitioned? Never double-apply on retry.
2. **Lock/snapshot current map:** read both global entity IDs at a stable version; avoid deciding on clusters mutated concurrently.
3. **Scope and permission check:** are tenant/sources authorized to merge?
4. **Cluster-wide cannot-link check:** if merging two groups violates a constraint, halt and route to `REVIEW_CONFLICT`.
5. **Verified positive evidence check:** not just score; inspect authoritative fields and effective periods.
6. **Cluster size and structure controls:** abnormal clusters need review; do not assume all internal pairs are exact matches.
7. **Versioned link/merge write:** actor, decision ID, old/new entity IDs, effective time, raw lineage.
8. **Controlled publication:** via transaction/outbox or equivalent across distributed systems; verify consumers receive the right map.
9. **Post-merge reconciliation:** raw record counts unchanged, source keys intact, global entities decrease sensibly, monetary totals never duplicate or vanish.
10. **Preserve rollback/split path:** enable reverting decisions if new evidence reveals a false merge.

### 14.1. Do not force connected components over veto evidence

Example:

```text
A ── high-score ── B ── high-score ── C
 \_________________________________/
        verified CANNOT-LINK A-C
```

Two high-scoring edges do not suffice to merge A, B, C into one person. Apply **cluster-level constraints** and halt on conflicts, never using "majority vote" to override strong negative evidence.

### 14.2. When splitting, preserve both original and new history

If B–C is confirmed erroneous:

- Close decision/edge B–C using **valid_to** or status `REVOKED`, **never deleting audit logs**.
- Recompute connected components across remaining valid edges and hard constraints.
- Determine which source records move to which entity IDs; avoid arbitrarily issuing fresh IDs if downstream holds references.
- Record old/new ID mappings, `split_decision_id`, reason, evidence, and approver.
- Restate impacted facts/reports/permissions by effective time.
- Re-check row counts, revenue reconciliation, permissions, and uniqueness of link history.

A technically successful `split` **does not mean previously consumed data is fixed**. Track consumer confirmations and remediation completion times.

## 15. Monitoring Thresholds, Quality, and Drift

| Metric | Definition | Risk detected |
|---|---|---|
| `eligible_candidate_pairs` | Pairs eligible within locked scope | Matching activity denominator |
| `score_unknown_pairs` | Pairs lacking valid score/evidence | Prevents forcing missing scores into no-link |
| `auto_link_candidate_pairs` | Pairs passing threshold and pair gates | Load on executor/cluster gate |
| `auto_link_committed_pairs` | Pairs linked after cluster/transaction gates | Actual released merges |
| `auto_no_link_pairs` | Pairs determined not to link | Tracks missed-link exposure |
| `review_pairs` | Undecided pairs | Backlog and staffing capacity |
| `split_review_pairs` | Existing links needing evaluation | Early detection of false merges |
| `confirmed_false_merge_pairs` | Verified wrong merges | Safety indicator |
| `confirmed_missed_links` | True MATCH pairs dropped by auto-no-link or unretrieved | Miss indicator |
| `blocking_recall` | True matches entering candidate pool / gold-set true matches | Pre-scoring gap |
| `link_precision` | TP/(TP+FP) on evaluated auto-links | Merge safety |
| `auto_no_link_npv` | TN/(TN+FN) on evaluated auto-no-links | Confidence in not linking |
| `end_to_end_recall` | Detected matches / all true matches in verification scope | End-to-end pipeline quality |
| `review_sla_breach` | Cases past review deadline | Delayed-handling risk |
| `cluster_conflicts` | Clusters violating cannot-link/verified ID | Propagating false merges |
| `merge_reversal_count` | Published merges reverted | Decision stability and impact |
| `calibration_error` | Gap between predicted `p` and labeled MATCH frequency | Threshold invalidation |

Count **pairs, source records, and clusters** separately. One source record enters many pairs; one false-merge pair can affect an entire cluster. Never sum those three counts into "error records".

### 15.1. Thresholds drift over time

When sources add fields, change name/phone formatting, or alter verification policies, score distributions shift. Dashboards should segment by:

- Source, tenant, entity type, and policy group.
- `blocking_version`, `normalizer_version`, `model_version`, `policy_version`.
- Missing phone/DOB rates, sources lacking candidates, data age.
- Score histograms, counts near both thresholds, auto/review rates.
- Precision/recall on representative validation samples, CIs, split rates.
- Downstream systems affected by merges/splits.

Caution: a deployment that **doubles** auto-links does not prove a better algorithm—it could be mass false-merging. Run **shadow evaluation** and inspect false merges, cannot-link conflicts, cluster sizes, and source records changing entity IDs.

## 16. Safe Threshold-Change Procedure

A `policy_v2` must be validated before replacing `policy_v1`:

1. **Freeze evaluation snapshot:** lock pairs, sources, attributes, and aligned model/calibration versions.
2. **Run in parallel:** compute decisions under both policies on **identical inputs**.
3. **Count state transitions:** `REVIEW → AUTO_LINK`, `AUTO_NO_LINK → REVIEW`, `AUTO_LINK → REVIEW`, and existing links routed to `SPLIT_REVIEW`.
4. **Estimate false merges/missed links:** using independent validation labels, sample weights, and CIs; inspect by source cohort.
5. **Run cluster-level dry run:** simulate proposed merges, measuring cannot-link/ID conflicts, global ID churn, and consumer impact.
6. **Assess review cost:** daily incoming cases, staffing, SLA, backlog, and golden-dataset freshness impact.
7. **Approve:** data owners, model owners, and key consumers sign off on thresholds/scope/exceptions.
8. **Phased rollout:** shadow → controlled canary → rollout; provide a kill-switch for auto-link on anomalies.
9. **Keep audit and rollback plan:** never overwrite `v1` decisions to look like `v2`; if false merges arise, freeze and execute evidenced splits/restatements.
10. **Post-release monitoring:** watch drift, precision samples, review backlog, and cluster risk; roll back on incident breach.

Never optimize thresholds merely to raise automation rate. The goal is **decision quality within acceptable risk, latency, and cost**, not the highest merge count.

## 17. Practice Exercises with Answers

### 17.1. Exercise A — Applying thresholds and hard gates

Suppose:

```text
T_no_link           = 0.020
T_auto_link         = 0.995
T_split_review      = 0.050

For AUTO_LINK_CANDIDATE:
  evidence_ready = true
  strong_positive_evidence = true
  cluster_safe = true
  hard_cannot_link = false
```

The following pairs are all within permitted tenant scope:

| Pair | `p` | Strong evidence? | `hard_cannot_link` | Already linked? | Cluster safe? |
|---|---:|---|---|---|---|
| P1 | 0.998 | Yes | No | No | Yes |
| P2 | 0.999 | No | No | No | Yes |
| P3 | 0.010 | No | No | No | Yes |
| P4 | 0.999 | Yes | Yes | No | Yes |
| P5 | 0.010 | No | No | Yes | Yes |
| P6 | 0.998 | Yes | No | No | No |
| P7 | `NULL` | Insufficient | No | No | Yes |
| P8 | 0.005 | Yes | No | No | Yes |

**Task:** Apply the SQL condition order from Section 10. Which pairs may auto-link immediately? Which require review, and why cannot `P5` auto-split?

**Answer A:**

| Pair | Proposal | Explanation |
|---|---|---|
| P1 | **AUTO_LINK_CANDIDATE** | Clears high score and all pair gates; still needs executor cluster check at commit. |
| P2 | **REVIEW** | High score yet lacks strong positive evidence to auto-merge. |
| P3 | **AUTO_NO_LINK_SCORE** | Unlinked pair, low score, sufficient data. |
| P4 | **AUTO_NO_LINK_RULE** | Cannot-link constraint vetoes high score. |
| P5 | **SPLIT_REVIEW** | Already same entity; low score triggers audited investigation/recovery only. |
| P6 | **REVIEW** | Cluster unsafe; cannot auto-merge. |
| P7 | **REVIEW/UNKNOWN** | Missing score/evidence; never auto-assign non-match. |
| P8 | **REVIEW_CONFLICT** | Strong positive evidence yet very low score; adjudicate conflict. |

**No pair in the table is "immediately merged by score alone"**: P1 is only a *candidate cleared to enter the executor*, where historical/transactional conditions and cluster constraints remain.

### 17.2. Exercise B — Computing zone metrics

Out of 10,000 labeled candidate pairs:

| Decision | True MATCH | True NON_MATCH |
|---|---:|---:|
| Auto-link candidate | 448 | 2 |
| Auto-no-link | 5 | 6,495 |
| Review | 100 | 2,950 |

**Tasks:**

1. Compute the automated decision rate and pending review rate.
2. Compute auto-link precision and auto-no-link NPV.
3. How many true MATCH pairs were not auto-merged? How many NON_MATCH pairs were proposed for merging?
4. Can you report `end-to-end recall = 448/553` across **all profiles in the enterprise**?
5. If false merges are severe, what would you change besides raising `T_auto_link`?

**Answer B:**

1. Auto-decision = `(450+6500)/10000 = 69.5%`; review = `3050/10000 = 30.5%`.
2. Auto-link precision = `448/450 ≈ 99.56%`; auto-no-link NPV = `6495/6500 ≈ 99.923%`.
3. Unmerged true MATCH = `5 + 100 = 105`, comprising **5 in auto-no-link** and **100 in review**. NON_MATCH proposed for auto-link = **2**.
4. **No.** `448/553≈81.01%` is only **candidate-pool confirmed-link recall at this stage**; **blocking recall**, resolved reviews, and representative labels are required before assessing the full enterprise.
5. Add verified-positive evidence gates, cluster-wide cannot-link checks, mandatory review for large/risky clusters, improve label/calibration quality, sample auto-links for verification, and use canary/rollback. Higher thresholds alone do not fix false merges caused by bad source data or uncalibrated models.

### 17.3. Exercise C — Adjudicating a split after three profiles were merged

A, B, and C share `global_entity_id=G1`. A–B is strongly evidenced, B–C came from an old rule, and authoritative evidence confirms A and C **cannot** be the same person.

**Task:** Outline a safe handling workflow with at least six steps. May `p(A,C)=0.01` automatically split G1 in two?

**Answer C:**

1. Flag **SPLIT_REVIEW/INCIDENT**, pause new merges into G1, and alert sensitive consumers per policy.
2. Preserve full graph/edges, source IDs, versions, evidence, and current source→G1 mappings.
3. Verify the authoritative cannot-link, effective timestamps, and B–C details; never deduce which edge is wrong from `p(A,C)` alone.
4. Identify edges to revoke via adjudication, potentially requiring two reviewers or owner sign-off.
5. Simulate the post-revocation cluster, verifying remaining verified matches and cannot-links.
6. Write `split_decision_id`, old edge status, and versioned effective source→entity mappings.
7. Publish changes safely; restate impacted facts, permissions, reports, and notify required consumers.
8. Reconcile uniqueness, source record counts, historical mappings, monetary totals, and access logs; retain rollback.
9. Track impact and root cause in the old rule to improve models and policies.

**Do not auto-split G1 merely because `p(A,C)=0.01`.** That is a **single-pair** score, whereas splitting is a **cluster-structure and downstream-data decision**.

## 18. Key Takeaways

**Setting thresholds for auto-merge, auto-split, and review** requires strict separation: for **unlinked pairs**, use **a low threshold for auto-no-link, a high threshold for auto-link candidates, and a middle review zone**; for **existing links**, a low score or cannot-link triggers **split review**, never silent destruction of global entity IDs. Thresholds are meaningful only with calibrated/reliable scores, sufficient evidence, measured blocking recall, hard constraints, and safe clusters. Always monitor **precision, missed links, false merges, review backlog, calibration, blocking recall, and downstream impact** by policy version; retain raw data, verified labels, lineage, decisions, and merge/split history for investigation, correction, and recovery. The goal is **accurately matching entities within approved risk bounds**, not maximizing automated merges.
