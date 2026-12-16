# Entity Clustering and Handling Indirect Links That Cause False Merges

## Learning Objectives

After this lesson, learners will be able to:

1. Explain the difference between **pairwise record matching** (pairwise entity matching) and **entity clustering / entity resolution**.
2. Recognize **indirect link** errors: edge A–B scores high and edge B–C scores high, yet A–C conflicts; understand why **connected components** do not automatically prove all records belong to the same person/organization.
3. Establish **must-link, cannot-link**, strong identifier keys, tenant scope, time, source, evidence quality, and priority policies before merging two groups.
4. Select suitable clustering methods (single-link, complete-link, rule-based, constrained clustering) and design **human-review** zones rather than auto-merging ambiguous cases.
5. Practice **PostgreSQL** to construct a candidate-pair graph, compute connected components *for diagnosis only*, detect identifier conflicts and forbidden edges within groups; use **Java 17+** to build a constraint-checking Union-Find on merge.
6. Design **cluster versions, merge/split histories, evidence trails, quality metrics, and recovery workflows** when false merges are found, without losing original source data.

**Context:** This lesson belongs to the **Entity Matching** chapter of the **DATA_QUALITY** module. The module evaluates data quality across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking format alone. Learners practice profiling, building rules/metrics, detecting anomalies, handling erroneous data, monitoring pipelines, and controlling quality with SQL/Java.

**Focus:** The relation "**truly is the same entity**" is logically transitive. If A truly is B and B truly is C, then A truly is C. However, **model scores or pairwise match decisions are only evidence/estimates** and can err. Therefore, two edges A–B and B–C *predicted* by the system as matches **do not suffice to prove** A and C are the same entity. This is the source of the **chain effect**, **transitive false merge**, or **bridge error**.

## 1. Real-World Scenario: Three Profiles and One Dangerous Bridge

A CRM system receives customer profiles from multiple sources. In a finalized snapshot of **tenant T1**, there are three records:

| Record | Verified identifier | Email | Phone | Notes |
| --- | --- | --- | --- | --- |
| A | `ID-001` | `an@example.test` | `0901-111-111` | Has verified identifier |
| B | Unverified | `an@example.test` | `0902-222-222` | Email matches A, phone matches C |
| C | `ID-002` | `c@example.test` | `0902-222-222` | Has verified identifier different from A |

Suppose the identifier directory states that `ID-001` and `ID-002` are **two distinct personal IDs**, of the same ID type, same country/namespace, same effective time, and verified. Under this example's policy, those two IDs **cannot** be merged into one customer. This constitutes an evidenced **cannot-link constraint** between A and C.

The matcher returns:

| Pair | Illustrative match score | Primary evidence | Initial assessment |
| --- | ---: | --- | --- |
| A–B | 0.96 | Matching email reported verified by source | Strong match candidate |
| B–C | 0.93 | Matching phone number, similar address | Strong match candidate yet needs review |
| A–C | 0.08 | Two differing strong identifiers | Should not merge per policy |

**Two high-scoring edges do not prove all three profiles are the same person.** Email can be shared or reused; phone can belong to a family, business, former owner, or reassigned SIM. Profile B may have accidentally combined mistyped data from two different people. Even though both 0.96 and 0.93 exceed 0.90, chaining A–B–C into one group **forces incompatible identifiers into the same cluster**.

```mermaid
flowchart LR
    A["A: ID-001"] -- "score 0.96" --> B["B: no verified ID"]
    B -- "score 0.93" --> C["C: ID-002"]
    A -. "cannot-link by identifier" .- C
```

**Correct conclusion at this stage:** **prevent merging `{A,B}` with `{C}`** if A is already grouped with B. Edge B–C must **retain its evidence and enter a review workflow**, without deleting B or C. If A–B is also insufficiently confirmed, both edges may need re-examination. Never treat "whichever edge came first in the algorithm" as business truth.

### 1.1. Two error types with different costs

- **False merge:** Two truly distinct entities are merged into one, risking data exposure, mixed transactions, wrong credit limits, wrong access grants, or erroneous customer-care workflows.
- **False split:** One real entity stays stored across multiple clusters, causing overcounted customers, fragmented transaction histories, or duplicate notifications.

For finance, healthcare, and access management, **false merge** costs are typically huge; prioritize **review** zones and strong evidence. For certain search-suggestion applications, broader candidate sets may be acceptable **provided predicted results are never treated as verified identities**.

## 2. From Pair Matching to Entity Clustering

A **record** is data inside one specific source. An **entity** is the real-world object one or more records may describe. A **cluster** is a **proposed set of records** believed to represent the same entity under a model/rule at an evaluation timestamp.

Example:

```text
CRM source:        customer_ref = C-1007
E-commerce source: buyer_id     = B-887
Support source:    requester_id = R-312

Cluster proposal: {C-1007, B-887, R-312}
```

This proposal is trustworthy only if **links, counter-signals, constraints, and provenance** are all examined. Never use a **cluster ID** directly as a legal customer ID or authorization key.

### 2.1. Graph representation

- **Vertex/node:** one record version within evaluation scope, identified by `(tenant_id, source_system, record_id, record_version)` as needed.
- **Candidate edge:** a compared pair of records carrying score, evidence, and model/rule version.
- **Positive edge (proposed match):** pair predicted as likely the same entity.
- **Negative edge (cannot-link):** pair blocked from merging by justified constraints.
- **Must-link:** pair **required to share a cluster** given authoritative evidence, usually a business decision stronger than scores; never label must-link solely because score is 0.99.
- **Cluster:** vertex set after applying algorithms and constraints; production must separate **PROPOSED**, **REVIEW_REQUIRED**, **APPROVED**, and **REVOKED**.

Edges in this graph **vary widely in reliability**. A matching phone is contact evidence, not a deterministic identity key. Matching `verified_person_id` is stronger, yet still depends on ID type, country, effective dates, and verification source.

### 2.2. Graph connectivity differs from same-entity identity

In an undirected graph, a **connected component** is a set of vertices reachable from one another via **a path of edges**. Given A–B and B–C, A and C lie in **the same connected component** even **without an A–C edge**.

That accurately describes **the structure of the positive-edge graph**, not **entity equivalence**. If one bad edge bridges two large groups, connected components merge **both entire groups**—this is the **single-link chaining effect**.

Suppose:

```text
True group X: 100 profiles
True group Y: 200 profiles
One erroneous edge between x42 and y18 exceeds threshold

Connected components: 300 profiles in one cluster.
```

A single **pair-level** mistake impacts **300 rows**, causing implied same-entity pairs to surge. Never assess cluster safety solely by **average score across present edges**.

### 2.3. A score of 0.95 is not always a 95% probability

When a model returns `score=0.95`, it could be:

1. A custom similarity formula score.
2. Uncalibrated classifier output (**calibration** not performed).
3. A calibrated probability estimate on a representative sample **of one specific data distribution**.

Only the third case, properly validated, approximates a "95% match probability". Even well-calibrated pairwise probabilities **do not make connected components safe**. Errors can be correlated (shared addresses, common surnames, call-center phones); clustering lets risk cascade.

## 3. Why Do Indirect Links Cause False Merges?

### 3.1. Bridges via shared attributes

Signals that are **often non-unique per individual**:

| Signal | Why does it easily form bridges? | Additional evidence needed |
| --- | --- | --- |
| Phone number | Family, household business, switchboard, reassigned SIM | Ownership period / OTP / verification source |
| Email | Household, shared mailbox, reassigned account | Verification timestamp, login ownership, domain |
| Address | Apartment building, dorm, office building, household | Unit/room number, name, strong identifier |
| Full name | Colliding names, abbreviations, diacritic changes, aliases | Birth date, address, authoritative source |
| Device/IP | Shared devices, NAT, Internet cafes | Session, authenticated subject, time window |
| Organization code | Distinct branches/departments sharing company code | Company vs. branch grain |
| External identifier | May be unique only within one source/tenant | Namespace, source system, validity |

**Example:** A shares email with B, B shares phone with C; looking only at **two high edges**, B bridges A and C into one merge. Both attributes may genuinely match pairwise without **proving identical identity**.

### 3.2. Bridge edges and bottlenecks

In graph theory, a **bridge** is an edge whose removal increases the number of connected components. Edge B–C connecting two otherwise disjoint groups may be a bridge. Such edges are **concentrated risk points**, especially when:

- The edge relies on a commonly shared field such as phone number.
- Both sides have conflicting verified identifiers.
- Paths between the two sides pass through only one or a few edges.
- The resulting cluster grows abruptly after a merge.
- **Cluster-wide** similarity is low even though the bridge edge clears the threshold.

**Not every bridge is wrong**: a profile whose phone number changed might connect validly via a single edge. A bridge is a **review-prioritization signal**, not an unconditional deletion rule.

### 3.3. Single-link vs. complete-link

Given two groups `C_1` and `C_2`, and pairwise similarity `s(a,b)`:

\[
s_{\mathrm{single}}(C_1,C_2)
=\max_{a\in C_1,b\in C_2}s(a,b).
\]

\[
s_{\mathrm{complete}}(C_1,C_2)
=\min_{a\in C_1,b\in C_2}s(a,b).
\]

- **Single-link:** needs only **one** highly similar pair; prone to chaining and false group merges.
- **Complete-link:** requires **every cross-group pair** to meet similarity conditions per policy; curbs chaining yet can falsely split a real entity with noisy or missing source data.
- **Average-link:** averages cross-group similarity; smoother than single-link, though averages can mask one severe conflicting pair.
- **Constrained clustering:** combines scores with **cannot-link/must-link**, strong identifiers, size caps, rules, and review gates.

**Note:** Computing `min` or `average` is meaningful only when **all required pairs have been scored or covered by policy**. Never assume ungenerated pairs have score 0 or 1. On large datasets, all-pairs is costly; use **blocking/candidate generation** to trade recall against cost while measuring coverage and limitations.

## 4. Must-Link, Cannot-Link, and Scoped Rules

### 4.1. Must-link requires authoritative truth, not just scores

Examples that can support must-link:

- Two records are **two ingestions of the same `source_event_id`** from a trusted source/namespace proving replay of one event.
- A subject underwent business **identity verification** and the data owner approved merging two record versions.
- A signed, versioned master mapping declares two source codes equivalent.

Even here, verify **grain**: same event ID does not mean two distinct state versions must be deleted; it may confirm only the same **event** or same **entity**, depending on contract. Never turn high-probability matches into irreversible must-links.

### 4.2. Cannot-link also needs evidence and effective time

Examples leading to cannot-link:

| Rule | Mandatory premise | Exceptions to consider |
| --- | --- | --- |
| Two differing verified personal IDs | Same type/namespace, same target subject, concurrent validity | Reissued document numbers, input typos, multiple ID types |
| Different tenants, merging prohibited | Data isolation/consent and tenant separation contract | Approved cross-tenant use cases may use a different scope |
| Different legal entities/branches when grain is specific entity/branch | Explicit entity definition | Same corporate group yet distinct legal entities |
| Owner confirms different entities | Decision carries reviewer, evidence, timestamp | Preserve history if decision is later overturned |

**A differing value is not always a cannot-link.** Differing birth dates may be a typo on one side; differing document numbers of distinct types do not conflict; a person changing phone numbers is normal. Negative constraints require **rule ID, confidence, source, scope, and expiry**.

### 4.3. Group-level constraints beat single-edge checks

When considering merging clusters `C_1` and `C_2`, do not check **only the two endpoints of the candidate edge**. Check **all cross-cluster pairs**:

\[
\forall a\in C_1,\;\forall b\in C_2:
\quad (a,b)\notin\mathrm{CannotLink}.
\]

If groups contain distinct strong identifiers:

\[
\left|\bigcup_{r\in C_1\cup C_2}
\mathrm{VerifiedIdentityKeys}(r)\right|>1,
\]

and the contract states one cluster represents **one identifier key of that type**, the merge must be blocked or routed to review. This formula does **not** apply if sources include historical ID changes or unaligned namespaces/ID types; there, use authoritative versioned identity relations.

**Common bug:** checking `cannot-link(A,C)` on direct edge A–C, while checking only B and C when merging via B–C. Constraint A–C gets bypassed and the cluster ends up containing both conflicting vertices.

### 4.4. Conflicting must-link and cannot-link cycles

Suppose:

```text
must-link A--B
must-link B--C
cannot-link A--C
```

These decisions **cannot all be satisfied simultaneously** if must-links mean same entity in the same scope. The system must raise `CONSTRAINT_CONFLICT` and isolate the faulty decision/source—**never arbitrarily drop the negative edge or sum scores to force a merge**. Resolution requires approval authority and decision-revision history.

## 5. Clustering Contract: Define Before Running the Algorithm

| Contract field | Question to answer |
| --- | --- |
| `entity_type` / `grain` | Clustering individuals, households, legal entities, branches, or accounts? |
| `namespace` / `tenant_id` | Across which sources/tenants can IDs collide? |
| `source_snapshot_id` / `as_of` | At what point in time are records and evidence effective? |
| `blocking_rule_version` | Which pairs are generated as candidates? Which are skipped to save compute? |
| `normalization_version` | How were names, emails, phones, and addresses standardized? |
| `pair_model_version` / `calibration_version` | Which model scored and calibrated pairs? |
| `edge_decision_policy` | Which pairs are AUTO_LINK, REVIEW, REJECT, or CANDIDATE only? |
| `must_link_policy` / `cannot_link_policy` | Which constraints are hard, from which sources, and with what effective period? |
| `clustering_strategy_version` | Connected components, constrained union, complete-link, or other? |
| `cluster_publish_policy` | Under what conditions are clusters officially published? |
| `manual_review_policy` | Who reviews conflicting or abnormally growing pairs/clusters? |
| `evidence_retention_policy` | How long are raw/feature/decision/lineage stored and who has access? |

**Never blindly reuse one threshold across all sources.** In household datasets, phone numbers help *suggest* related records without proving *the same individual*. A newly onboarded source may have a completely different name-collision rate than training data. Validate by segment and false-merge cost.

### 5.1. Decision layers have distinct meanings

```text
RAW RECORDS
    -> BLOCKED CANDIDATE PAIRS
    -> SCORED PAIRS
    -> PAIR DECISIONS (PROPOSED / REVIEW / REJECT)
    -> CONSTRAINT CHECKS
    -> PROPOSED CLUSTERS
    -> REVIEWED / APPROVED CLUSTERS
    -> ENTITY ID MAPPING FOR AUTHORIZED USE
```

A high pair score **does not mean** the system may overwrite `customer_id` or merge accounts into a permission-granting entity ID. Only clusters passing **publication policy** may be used downstream for sensitive purposes; proposed clusters may support investigation dashboards or candidate lookup with clear labels.

## 6. Representing Match Results and Evidence

An edge outcome should store:

```json
{
  "run_id": "er-run-20261210-01",
  "rule_id": "ER.CRM.CUSTOMER_PAIR_MATCH",
  "model_version": "pair-v5",
  "calibration_version": "calibration-v2",
  "snapshot_id": "crm-snapshot-20261210-1200",
  "scope_type": "PAIR",
  "tenant_id": "T1",
  "left_record_version_id": "A-v1",
  "right_record_version_id": "B-v1",
  "score": "0.9600",
  "score_kind": "CALIBRATED_PROBABILITY",
  "feature_evidence_refs": [
    "restricted:email-normalized-match",
    "restricted:source-email-verification"
  ],
  "normalization_version": "contact-v3",
  "decision": "PROPOSED_LINK",
  "decision_origin": "AUTO_POLICY",
  "as_of": "2026-12-10T05:00:00Z",
  "evaluated_at": "2026-12-10T05:01:00Z"
}
```

**Never log plaintext emails, document IDs, or phone numbers** merely to explain a score. Use feature catalogs, comparison flags, access-restricted evidence references, and `record_version_ref`. When auditing a decision, inspect the **exact feature/canonicalization version** used by the model; pulling current customer data to explain a historical score leads to wrong conclusions.

### 6.1. Versioned cluster results

```json
{
  "run_id": "er-run-20261210-01",
  "cluster_version_id": "cluster-T1-001-v4",
  "cluster_id": "cluster-T1-001",
  "entity_type": "PERSON",
  "tenant_id": "T1",
  "snapshot_id": "crm-snapshot-20261210-1200",
  "member_record_version_ids": ["A-v1", "B-v1"],
  "member_count": 2,
  "status": "PROPOSED",
  "provenance_edges": ["pair-A-B-v5"],
  "blocked_external_edges": ["pair-B-C-v5"],
  "constraint_checks": {
    "cannot_link_violations": 0,
    "verified_identity_conflicts": 0
  },
  "review_status": "PENDING",
  "supersedes_cluster_version_id": "cluster-T1-001-v3",
  "as_of": "2026-12-10T05:00:00Z"
}
```

**Distinguish stable `cluster_id` from `cluster_version_id`**: after splits/merges, the same cluster can change members. Still, reusing cluster IDs requires a **historical policy**; sometimes a split must issue **two new IDs** and preserve `supersedes` mappings so downstream does not mistake an old cluster ID for the same single person.

## 7. Metrics That Detect Clustering Problems

Let `N` be the number of **eligible record versions** in the snapshot; `K` the number of proposed clusters; `n_j` the size of cluster `j`, with `N=\sum_j n_j`. Size metrics:

\[
\text{Multi-member clusters}
=\sum_{j=1}^{K}\mathbb{1}(n_j\ge2).
\]

\[
\text{Rows in multi-member clusters}
=\sum_{j:n_j\ge2}n_j.
\]

\[
\text{Predicted same-entity pairs}
=\sum_{j=1}^{K}\binom{n_j}{2}.
\]

**Note:** `\binom{n_j}{2}` counts **pairs implied as same-entity by cluster membership**, including pairs **never directly scored by the model**. A 100-row cluster implies **4,950 pairs**; one bad edge joining a 100-row and 200-row group adds **20,000 cross-group pairs** implied as same-entity from a single edge.

### 7.1. Clustering quality measurements

| Metric | Meaning | Warning |
| --- | --- | --- |
| `cluster_count` | Number of proposed/approved clusters | Shifts may reflect scope or rule changes |
| `multi_member_cluster_count` | Groups with at least 2 records | Does not indicate correctness by itself |
| `largest_cluster_size` | Largest group | Sudden spikes may signal bridge false merges |
| `p95_cluster_size` | Group-size distribution | Document whether singletons are included |
| `positive_edge_count` | Positive edges post-rules | Many edges do not guarantee accurate clusters |
| `blocked_merge_count` | Merges blocked by constraints | Inspect policy and evidence sources |
| `cannot_link_violation_count` | Cannot-link pairs sharing a cluster | Must equal 0 before publishing under hard policy |
| `strong_identity_conflict_cluster_count` | Groups holding incompatible strong identifiers | High-priority false-merge risk |
| `bridge_review_count` | Edges/groups queued for review due to bridges | Risk signal only |
| `pairwise_precision/recall` | Predicted same-cluster vs. verified truth labels | Compute only on representative labels; avoid bias |
| `review_backlog_age` | Age of unresolved review requests | Can impact timeliness SLAs |
| `cluster_churn` | Membership/ID change rate across versions | Compare across compatible scopes and snapshots |

### 7.2. Measure precision/recall at the cluster level

On an approved ground-truth pair set, define:

- `TP`: two records **in the same cluster** and truly the same entity.
- `FP`: two records **in the same cluster** yet truly different entities (**false merge pair**).
- `FN`: two records **in different clusters** yet truly the same entity (**false split pair**).

\[
\text{Pairwise Precision}=\frac{TP}{TP+FP},
\qquad
\text{Pairwise Recall}=\frac{TP}{TP+FN}.
\]

One wrongly merged large group can generate huge `FP` counts even when only one edge prediction erred. **Pair-level classifier precision** on scored edges **does not equal** **cluster-level pairwise precision** across all co-clustered pairs.

**Ground-truth warning:** if reviewers inspect only **high-scoring pairs** or flagged clusters, the evaluation sample is unrepresentative and skews precision/recall. Stratify sampling across score, segment, cluster size, source, and blocking-omitted pairs; disclose scope and uncertainty.

### 7.3. "Cohesion" metrics do not replace hard constraints

An average intra-cluster score of 0.95 sounds great, yet if a cluster contains **two incompatible authoritative identifiers**, it still must not auto-publish when prohibited by contract. Evaluate hard constraints **before** average/cohesion thresholds.

Also, **absence of edge A–C** does not mean score(A,C) equals 0: blocking might simply have omitted that pair. Distinguish `UNSCORED_PAIR`, `SCORED_NEGATIVE_PAIR`, and `CANNOT_LINK_BY_POLICY` when checking cohesion.

## 8. PostgreSQL: Modeling Records, Edges, and Constraints

PostgreSQL examples **illustrate principles**, not schemas to drop straight into production. Production clusters also need revision history, approval permissions, lineage, and partitioning.

```sql
-- Practice database test tables.
CREATE TABLE er_record_versions (
    snapshot_id       TEXT NOT NULL,
    tenant_id         TEXT NOT NULL,
    record_version_id TEXT NOT NULL,
    source_system     TEXT NOT NULL,
    verified_id_type  TEXT,
    verified_id_key   TEXT,
    verification_state TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, tenant_id, record_version_id)
);

CREATE TABLE er_pair_proposals (
    snapshot_id       TEXT NOT NULL,
    tenant_id         TEXT NOT NULL,
    left_record_version_id  TEXT NOT NULL,
    right_record_version_id TEXT NOT NULL,
    similarity_score NUMERIC(6,5) NOT NULL
        CHECK (similarity_score BETWEEN 0 AND 1),
    pair_decision     TEXT NOT NULL,
    model_version     TEXT NOT NULL,
    normalization_version TEXT NOT NULL,
    evidence_ref      TEXT,
    PRIMARY KEY (
        snapshot_id, tenant_id,
        left_record_version_id, right_record_version_id
    ),
    CHECK (left_record_version_id < right_record_version_id)
);

CREATE TABLE er_cannot_links (
    snapshot_id       TEXT NOT NULL,
    tenant_id         TEXT NOT NULL,
    left_record_version_id  TEXT NOT NULL,
    right_record_version_id TEXT NOT NULL,
    constraint_rule_id TEXT NOT NULL,
    evidence_ref      TEXT,
    constraint_state  TEXT NOT NULL,
    PRIMARY KEY (
        snapshot_id, tenant_id,
        left_record_version_id, right_record_version_id
    ),
    CHECK (left_record_version_id < right_record_version_id)
);
```

**Pair storage convention:** Enforce `left_record_version_id < right_record_version_id` in consistent comparison order so A–B and B–A are stored **once**. In production, add composite foreign keys to `er_record_versions` and tenant/snapshot constraints to prevent edges across scopes. When raw IDs are not globally unique, use a **qualified record key** carrying namespace/source/version rather than bare names `A`, `B`.

### 8.1. Load the A–B–C problem data

```sql
INSERT INTO er_record_versions (
    snapshot_id, tenant_id, record_version_id, source_system,
    verified_id_type, verified_id_key, verification_state
) VALUES
('crm-snap-v1', 'T1', 'A', 'crm',
 'PERSON_ID_VN', 'ID-001', 'VERIFIED'),
('crm-snap-v1', 'T1', 'B', 'web',
 NULL, NULL, 'UNVERIFIED'),
('crm-snap-v1', 'T1', 'C', 'support',
 'PERSON_ID_VN', 'ID-002', 'VERIFIED'),
('crm-snap-v1', 'T1', 'E', 'crm',
 NULL, NULL, 'UNVERIFIED'),
('crm-snap-v1', 'T2', 'D', 'support',
 NULL, NULL, 'UNVERIFIED');

INSERT INTO er_pair_proposals (
    snapshot_id, tenant_id,
    left_record_version_id, right_record_version_id,
    similarity_score, pair_decision, model_version,
    normalization_version, evidence_ref
) VALUES
('crm-snap-v1', 'T1', 'A', 'B',
 0.96000, 'PROPOSED_LINK', 'pair-v5', 'contact-v3',
 'restricted:edge-A-B'),
('crm-snap-v1', 'T1', 'B', 'C',
 0.93000, 'PROPOSED_LINK', 'pair-v5', 'contact-v3',
 'restricted:edge-B-C'),
('crm-snap-v1', 'T1', 'A', 'C',
 0.08000, 'SCORED_NEGATIVE', 'pair-v5', 'contact-v3',
 'restricted:edge-A-C');

INSERT INTO er_cannot_links (
    snapshot_id, tenant_id,
    left_record_version_id, right_record_version_id,
    constraint_rule_id, evidence_ref, constraint_state
) VALUES (
    'crm-snap-v1', 'T1', 'A', 'C',
    'ER.PERSON.DISTINCT_VERIFIED_ID',
    'restricted:verified-id-conflict-A-C',
    'ACTIVE'
);
```

This is **completely synthetic data**, not real IDs or customers. Never use sample ID numbers to infer Vietnamese identifier validity rules. `E` is an isolated record in T1; `D` belongs to T2 and must not link into T1 merely from matching name/phone elsewhere.

### 8.2. Profiling edge counts and scores by segment

```sql
SELECT
    tenant_id,
    pair_decision,
    COUNT(*) AS pair_count,
    MIN(similarity_score) AS min_score,
    MAX(similarity_score) AS max_score,
    ROUND(AVG(similarity_score), 4) AS avg_score
FROM er_pair_proposals
WHERE snapshot_id = 'crm-snap-v1'
GROUP BY tenant_id, pair_decision
ORDER BY tenant_id, pair_decision;
```

**Also include the candidate-generation denominator.** Scored pairs count only pairs surviving blocking. If a blocking rule drops all pairs across abbreviated names, the classifier may produce zero false negatives **among scored pairs** while the overall system still misses entities. Estimating recall requires ground truth and checking **ungenerated pairs**, not just profiling `er_pair_proposals`.

### 8.3. Do not double-count overlapping evidence sources

A pair may match both email and email domain, which are **not independent**; likewise matching phone and registered address may reflect one household. When assessing edge scores, check:

- Are features verified or user self-declared?
- Are features correlated/same-source, causing the model to "double-count" one signal?
- Have emails/phones been reassigned over time?
- Does an attribute occur at very high frequency across many records (hot key)?
- Which policy/Unicode/phone-parsing version standardized the data?

This is a **pair-evidence quality** issue and cannot be solved by a `GROUP BY` alone.

## 9. PostgreSQL: Connected Components — A Diagnostic Tool for Risk

The snippet below creates temporary table `er_naive_components` via connected components over **proposed link** edges scoring at least 0.90. This is a **baseline intentionally omitting cannot-links** to expose chaining errors. **Never publish this table as a verified entity map.**

```sql
-- PostgreSQL, run after CREATE TABLE/INSERT in Section 8.
-- Small test dataset only, one finalized snapshot.
CREATE TEMP TABLE er_naive_components AS
WITH RECURSIVE
scoped_records AS (
    SELECT snapshot_id, tenant_id, record_version_id
    FROM er_record_versions
    WHERE snapshot_id = 'crm-snap-v1'
),
selected_edges AS (
    SELECT
        p.snapshot_id, p.tenant_id,
        p.left_record_version_id,
        p.right_record_version_id
    FROM er_pair_proposals AS p
    JOIN scoped_records AS l
      ON l.snapshot_id = p.snapshot_id
     AND l.tenant_id = p.tenant_id
     AND l.record_version_id = p.left_record_version_id
    JOIN scoped_records AS r
      ON r.snapshot_id = p.snapshot_id
     AND r.tenant_id = p.tenant_id
     AND r.record_version_id = p.right_record_version_id
    WHERE p.snapshot_id = 'crm-snap-v1'
      AND p.pair_decision = 'PROPOSED_LINK'
      AND p.similarity_score >= 0.90000
),
undirected AS (
    SELECT snapshot_id, tenant_id,
           left_record_version_id AS src,
           right_record_version_id AS dst
    FROM selected_edges
    UNION
    SELECT snapshot_id, tenant_id,
           right_record_version_id AS src,
           left_record_version_id AS dst
    FROM selected_edges
),
reach (snapshot_id, tenant_id, seed, member) AS (
    SELECT snapshot_id, tenant_id,
           record_version_id, record_version_id
    FROM scoped_records
    UNION
    SELECT r.snapshot_id, r.tenant_id, r.seed, e.dst
    FROM reach AS r
    JOIN undirected AS e
      ON e.snapshot_id = r.snapshot_id
     AND e.tenant_id = r.tenant_id
     AND e.src = r.member
)
SELECT snapshot_id, tenant_id,
       member AS record_version_id,
       MIN(seed) AS proposed_component_id
FROM reach
GROUP BY snapshot_id, tenant_id, member;

SELECT *
FROM er_naive_components
ORDER BY tenant_id, proposed_component_id, record_version_id;
```

**Expected on sample data:**

| Tenant | Record | Baseline component ID | Why? |
| --- | --- | --- | --- |
| T1 | A | A | Starting vertex |
| T1 | B | A | Edge A–B |
| T1 | C | A | Path A–B–C, **despite A–C cannot-link** |
| T1 | E | E | No selected edges |
| T2 | D | D | Different tenant, no edges |

**Key query details:**

1. `scoped_records` establishes the **vertex set** first. Starting only from edge endpoints would drop singletons like E and D.
2. `selected_edges` requires both endpoints to exist **within the same tenant and snapshot**; never connect coincidental record IDs across scopes.
3. `undirected` creates both directions because candidate same-entity pairs are **undirected** (pair scores have no direction).
4. `reach` uses `UNION` (distinct), never `UNION ALL` on cyclic paths. Each `(seed, member)` pair is logically generated once.
5. `MIN(seed)` is purely a **database string-ordered** component label for display, not a durable entity ID. Adding/removing records can change the label.
6. Per-seed reachability can be **very expensive**: a component of `n` vertices generates up to `n²` `(seed,member)` rows inside the CTE. Never run this query across millions of profiles, especially with super-clusters. Production needs distributed algorithms, batch graph engines, or constraint-checked incremental union-find.

**Why not publish:** The query intentionally ignores `er_cannot_links` and verified-ID checks, so **A, B, and C wrongly collapse** into one component. It lets learners **observe transitivity fallout**, not serve as a complete entity resolution engine.

### 9.1. Detecting cannot-link violations **after** forming components

```sql
SELECT
    c.snapshot_id,
    c.tenant_id,
    l.proposed_component_id,
    c.left_record_version_id,
    c.right_record_version_id,
    c.constraint_rule_id,
    c.evidence_ref
FROM er_cannot_links AS c
JOIN er_naive_components AS l
  ON l.snapshot_id = c.snapshot_id
 AND l.tenant_id = c.tenant_id
 AND l.record_version_id = c.left_record_version_id
JOIN er_naive_components AS r
  ON r.snapshot_id = c.snapshot_id
 AND r.tenant_id = c.tenant_id
 AND r.record_version_id = c.right_record_version_id
WHERE c.snapshot_id = 'crm-snap-v1'
  AND c.constraint_state = 'ACTIVE'
  AND l.proposed_component_id = r.proposed_component_id
ORDER BY c.tenant_id, l.proposed_component_id;
```

Expected output: one row **A–C inside T1's component A**. That is a **constraint violation in the proposed cluster**, not proof that A or C is a bad record. Trace the edges forming path A–B–C, review the edges, and decide merges.

**Do not check only cannot-links that have a direct positive edge.** Here `pair_decision(A,C)='SCORED_NEGATIVE'`, so scanning only `PROPOSED_LINK` edges would never catch A–C. Check constraints across **every pair of members inside the same component**, even without a direct positive edge.

### 9.2. Detecting one component holding multiple strong identifiers

```sql
WITH verified AS (
    SELECT
        m.snapshot_id,
        m.tenant_id,
        m.proposed_component_id,
        r.verified_id_type,
        COUNT(DISTINCT r.verified_id_key)
            AS distinct_verified_ids,
        ARRAY_AGG(
            DISTINCT r.record_version_id
        ) AS evidence_record_refs
    FROM er_naive_components AS m
    JOIN er_record_versions AS r
      ON r.snapshot_id = m.snapshot_id
     AND r.tenant_id = m.tenant_id
     AND r.record_version_id = m.record_version_id
    WHERE m.snapshot_id = 'crm-snap-v1'
      AND r.verification_state = 'VERIFIED'
      AND r.verified_id_type IS NOT NULL
      AND r.verified_id_key IS NOT NULL
    GROUP BY
        m.snapshot_id, m.tenant_id,
        m.proposed_component_id, r.verified_id_type
)
SELECT *
FROM verified
WHERE distinct_verified_ids > 1
ORDER BY tenant_id, proposed_component_id, verified_id_type;
```

In the example, this returns T1 component A, `PERSON_ID_VN`, with **two verified values**. Grouping by `verified_id_type` avoids treating **two distinct ID types** as automatic conflicts. Production also needs **jurisdiction, recorded/valid time, ID reissuance rules**, and verification sources, since two different values can occasionally reflect valid history.

**Limitation of `COUNT(DISTINCT)`:** PostgreSQL ignores `NULL`. Unidentified member B does not resolve the A–C conflict; measure groups missing IDs separately so "zero conflicts" is never mistaken for full verification coverage.

### 9.3. Counting groups, sizes, and implied pairs

```sql
WITH sizes AS (
    SELECT snapshot_id, tenant_id,
           proposed_component_id,
           COUNT(*)::bigint AS member_count
    FROM er_naive_components
    WHERE snapshot_id = 'crm-snap-v1'
    GROUP BY snapshot_id, tenant_id, proposed_component_id
)
SELECT
    tenant_id,
    COUNT(*) AS component_count,
    COALESCE(SUM(member_count), 0) AS record_count,
    COUNT(*) FILTER (
        WHERE member_count >= 2
    ) AS multi_member_component_count,
    COALESCE(SUM(member_count) FILTER (
        WHERE member_count >= 2
    ), 0) AS records_in_multi_member_components,
    COALESCE(MAX(member_count), 0) AS max_component_size,
    COALESCE(
        SUM(member_count * (member_count - 1) / 2), 0
    ) AS implied_same_entity_pair_count
FROM sizes
GROUP BY tenant_id
ORDER BY tenant_id;
```

In T1, naive component `{A,B,C}` has size 3 and implies **3 same-entity pairs** (`A–B`, `B–C`, `A–C`), even though only **two positive edges were selected** and **pair A–C is prohibited by policy**. This directly illustrates why counting `positive_edge_count` understates false-merge impact.

### 9.4. Profiling potential "fragile bridge" vertices

A simple review-prioritization check counts positive edges touching each vertex:

```sql
WITH positives AS (
    SELECT snapshot_id, tenant_id,
           left_record_version_id AS left_id,
           right_record_version_id AS right_id
    FROM er_pair_proposals
    WHERE snapshot_id = 'crm-snap-v1'
      AND pair_decision = 'PROPOSED_LINK'
      AND similarity_score >= 0.90000
),
endpoints AS (
    SELECT tenant_id, left_id AS record_version_id
    FROM positives
    UNION ALL
    SELECT tenant_id, right_id AS record_version_id
    FROM positives
)
SELECT
    tenant_id, record_version_id,
    COUNT(*) AS positive_degree
FROM endpoints
GROUP BY tenant_id, record_version_id
ORDER BY tenant_id, positive_degree DESC, record_version_id;
```

Here B has degree 2 while A and C have degree 1. **High degree does not prove B is a graph-theoretic bridge or an erroneous record**. Finding true bridges requires analyzing connectivity before and after edge removal on the same snapshot, or dedicated bridge/articulation-point graph algorithms. For large clusters, combine **evidence reliability** with **number of affected members**, not degree alone.

## 10. Controlled Clustering Strategies

An entity resolution pipeline can proceed as follows:

```mermaid
flowchart TD
    A["Record versions + source snapshot"] --> B["Blocking + feature profiling"]
    B --> C["Pair score + evidence + model version"]
    C --> D["Proposed pair decisions"]
    D --> E["Must-link / cannot-link & identity constraints"]
    E --> F["Constrained clustering proposal"]
    F --> G{"Cluster validation"}
    G -->|"Contradiction / weak bridge"| H["REVIEW_REQUIRED + evidence"]
    G -->|"Satisfied constraints"| I["PROPOSED clusters"]
    I --> J{"Publish approval / purpose?"}
    J -->|"Approved"| K["Versioned entity membership"]
    J -->|"Not ready"| H
    H --> L["Reviewer decision + corrections"]
    L --> M["Recompute / split / merge with new version"]
    M --> G
    K --> N["DQ metrics + monitoring + lineage"]
```

### 10.1. Check order before a merge

Given proposed edge `(u,v)`, do not merge immediately:

1. Confirm **same snapshot, tenant, entity type, grain, and context**.
2. Verify both record versions and **score/model evidence** remain valid.
3. Locate current memberships `C_u` and `C_v`. If already in the same cluster, record the edge as appropriate without re-merging.
4. Check all **cross-cluster cannot-links**; trace evidence sources on conflict.
5. Check **strong identifiers** and policy invariants forbidding coexistence.
6. Assess **bridge risk, new cluster size, unscored-pair coverage, and weak signals**.
7. If blocked or lacking grounds: return `BLOCKED_CONSTRAINT` or `NEEDS_REVIEW`, **never** mutate membership.
8. If eligible for proposal: merge at the **proposal layer**, store decision + lineage. Publish only upon meeting **cluster approval policy**.

### 10.2. Why is sorting edges by score suboptimal?

A greedy algorithm might run:

```text
Sort edges descending by score:
  A-B = 0.96  => propose merging {A,B}
  B-C = 0.93  => try merging {A,B} and {C}
               => blocked by cannot-link A-C
Tentative outcome: {A,B}, {C}
```

If reviewers later confirm B–C is definitely right while A–B was wrong, the true partition is `{A}` and `{B,C}`. **Greedily picking A–B first does not prove A–B is right**. Outcomes vary with edge ordering and tie-breakers. For critical systems, use constrained optimization and review contested regions; never treat processing order as ground truth.

### 10.3. Approaches to ambiguous indirect links

| Strategy | Mechanism | Trade-off |
| --- | --- | --- |
| **Constrained Union-Find** | Merge pair-by-pair after cluster-wide checks, enforcing cannot-links and anchors | Easy for proposals; order-dependent |
| **Thresholded complete-link** | Do not merge if any cross-group pair lacks required similarity per policy | Curbs chaining; higher comparison cost, potential false splits |
| **Constrained graph partitioning / correlation clustering** | Optimize agreement / minimize violations over weighted positive/negative edges | Stronger globally, yet costly, approximate, needs explainability and validation |
| **Human-in-the-loop** | Hold edges/clusters in review and gather more evidence | Operational cost, yet safe when false-merge impact is high |

**No algorithm eliminates the need for policy.** When evidence is weak, a good system **admits insufficient grounds to merge** rather than forcing every record into one entity.

### 10.4. A "do not merge" constraint fails if applied too late

If thousands of records already merged and downstream uses the cluster ID as a key, discovering a cannot-link and deleting one edge from `er_pair_proposals` **does not split the cluster**. You must:

- Identify every cluster version that used that edge.
- Recompute membership under the updated constraint version.
- Issue new cluster IDs/versions when groups split.
- Audit outputs aggregated on the old cluster to see if corrections are required.
- Retain old decisions and revocation reasons; lock down access to wrongly merged data.

This is why you must never overwrite source `customer_id` directly as if clustering were immutable truth.

## 11. Java 17+: Union-Find with Cluster-Level Cannot-Link Checks

**Union-Find (Disjoint Set Union/DSU)** quickly groups vertices joined by positive edges when only connected components are desired. Yet plain DSU:

```text
union(A, B);
union(B, C);
=> A, B, C share a component.
```

does **not know** A–C is prohibited, or that the new component holds two incompatible IDs. The Java code below therefore illustrates **cluster-level constrained union**:

- Accepts record versions, scored proposed edges, and cannot-links.
- Sorts edges descending by score with a deterministic tie-breaker for reproducible trials.
- Before each union, inspects **all members of both groups**, checks **every cross-group cannot-link**, and checks verified identity keys by type.
- If a constraint fails, returns **`BLOCKED_CANNOT_LINK`** or **`BLOCKED_VERIFIED_ID`** and does **not** merge.
- Records per-edge decisions; output is **`PROPOSED` only**, **not an entity-approved official cluster**.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;
import java.util.TreeMap;
import java.util.TreeSet;

public class ConstrainedEntityClustering {
    record EntityRecord(
        String recordId,
        String tenantId,
        String verifiedIdType,
        String verifiedIdKey,
        boolean identityVerified
    ) {}

    // Regardless of A,B or B,A from caller, store canonical ordered pair.
    record Pair(String left, String right) {
        static Pair of(String a, String b) {
            Objects.requireNonNull(a);
            Objects.requireNonNull(b);
            if (a.equals(b)) {
                throw new IllegalArgumentException("Self pair");
            }
            return a.compareTo(b) < 0
                ? new Pair(a, b) : new Pair(b, a);
        }
    }

    record CandidateEdge(
        String left,
        String right,
        BigDecimal score,
        String evidenceRef
    ) {}

    record EdgeDecision(
        String left,
        String right,
        BigDecimal score,
        String outcome,
        String reason,
        String evidenceRef
    ) {}

    static final class Clusterer {
        private final Map<String, EntityRecord> records =
            new HashMap<>();
        private final Map<String, String> parent =
            new HashMap<>();
        private final Map<String, TreeSet<String>> members =
            new HashMap<>();
        private final Set<Pair> cannotLinks;

        Clusterer(
            List<EntityRecord> nodes,
            Set<Pair> cannotLinks
        ) {
            this.cannotLinks = Set.copyOf(cannotLinks);
            for (EntityRecord node : nodes) {
                Objects.requireNonNull(node);
                Objects.requireNonNull(node.recordId());
                Objects.requireNonNull(node.tenantId());
                if (records.putIfAbsent(node.recordId(), node)
                        != null) {
                    throw new IllegalArgumentException(
                        "Duplicate qualified record ID"
                    );
                }
                parent.put(node.recordId(), node.recordId());
                TreeSet<String> one = new TreeSet<>();
                one.add(node.recordId());
                members.put(node.recordId(), one);
            }
        }

        String find(String id) {
            String p = parent.get(id);
            if (p == null) {
                throw new IllegalArgumentException(
                    "Unknown record: " + id
                );
            }
            if (!p.equals(id)) {
                p = find(p);
                parent.put(id, p);
            }
            return p;
        }

        boolean hasCannotLink(
            String firstRoot, String secondRoot
        ) {
            for (String a : members.get(firstRoot)) {
                for (String b : members.get(secondRoot)) {
                    if (cannotLinks.contains(Pair.of(a, b))) {
                        return true;
                    }
                }
            }
            return false;
        }

        boolean hasVerifiedIdentityConflict(
            String firstRoot, String secondRoot
        ) {
            // One verified ID type may have at most one key
            // across the entire cluster, per problem contract.
            Map<String, Set<String>> keysByType =
                new HashMap<>();
            Set<String> both = new HashSet<>(
                members.get(firstRoot)
            );
            both.addAll(members.get(secondRoot));
            for (String id : both) {
                EntityRecord n = records.get(id);
                if (!n.identityVerified()
                        || n.verifiedIdType() == null
                        || n.verifiedIdKey() == null) {
                    continue;
                }
                keysByType.computeIfAbsent(
                    n.verifiedIdType(),
                    ignored -> new HashSet<>()
                ).add(n.verifiedIdKey());
            }
            return keysByType.values().stream()
                .anyMatch(keys -> keys.size() > 1);
        }

        void union(String firstRoot, String secondRoot) {
            // Smaller ID as root for deterministic example output;
            // NOT a durable production cluster ID.
            String keep = firstRoot.compareTo(secondRoot) <= 0
                ? firstRoot : secondRoot;
            String drop = keep.equals(firstRoot)
                ? secondRoot : firstRoot;
            parent.put(drop, keep);
            members.get(keep).addAll(members.get(drop));
            members.remove(drop);
        }

        EdgeDecision consider(
            CandidateEdge edge, BigDecimal threshold
        ) {
            EntityRecord left = records.get(edge.left());
            EntityRecord right = records.get(edge.right());
            if (left == null || right == null) {
                throw new IllegalArgumentException(
                    "Edge points outside the scoped snapshot"
                );
            }
            if (left.recordId().equals(right.recordId())) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "SKIP_SELF_EDGE", "SAME_RECORD",
                    edge.evidenceRef()
                );
            }
            if (!left.tenantId().equals(right.tenantId())) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "BLOCKED_SCOPE", "CROSS_TENANT",
                    edge.evidenceRef()
                );
            }
            if (edge.score().compareTo(threshold) < 0) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "BELOW_THRESHOLD", "LOW_PAIR_SCORE",
                    edge.evidenceRef()
                );
            }

            String ra = find(edge.left());
            String rb = find(edge.right());
            if (ra.equals(rb)) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "ALREADY_IN_PROPOSAL",
                    "SAME_TENTATIVE_COMPONENT",
                    edge.evidenceRef()
                );
            }
            if (hasCannotLink(ra, rb)) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "BLOCKED_CANNOT_LINK",
                    "CONSTRAINT_IN_COMPONENT_MEMBERS",
                    edge.evidenceRef()
                );
            }
            if (hasVerifiedIdentityConflict(ra, rb)) {
                return new EdgeDecision(
                    edge.left(), edge.right(), edge.score(),
                    "BLOCKED_VERIFIED_ID",
                    "CONFLICTING_AUTHORIZED_IDENTITIES",
                    edge.evidenceRef()
                );
            }

            union(ra, rb);
            return new EdgeDecision(
                edge.left(), edge.right(), edge.score(),
                "TENTATIVE_MERGE", "NO_CONSTRAINT_CONFLICT",
                edge.evidenceRef()
            );
        }

        List<EdgeDecision> evaluate(
            List<CandidateEdge> candidateEdges,
            BigDecimal threshold
        ) {
            Objects.requireNonNull(threshold);
            List<CandidateEdge> ordered =
                new ArrayList<>(candidateEdges);
            for (CandidateEdge e : ordered) {
                Objects.requireNonNull(e);
                Objects.requireNonNull(e.score());
            }
            ordered.sort(
                Comparator
                    .comparing(
                        CandidateEdge::score,
                        Comparator.reverseOrder()
                    )
                    .thenComparing(e ->
                        Pair.of(e.left(), e.right()).left())
                    .thenComparing(e ->
                        Pair.of(e.left(), e.right()).right())
            );
            List<EdgeDecision> results = new ArrayList<>();
            for (CandidateEdge edge : ordered) {
                results.add(consider(edge, threshold));
            }
            return List.copyOf(results);
        }

        Map<String, List<String>> proposedClusters() {
            Map<String, List<String>> groups =
                new TreeMap<>();
            for (String id : records.keySet()) {
                groups.computeIfAbsent(
                    find(id), ignored -> new ArrayList<>()
                ).add(id);
            }
            for (List<String> group : groups.values()) {
                group.sort(String::compareTo);
            }
            return groups;
        }
    }

    public static void main(String[] args) {
        List<EntityRecord> nodes = List.of(
            new EntityRecord(
                "A", "T1", "PERSON_ID_VN", "ID-001", true
            ),
            new EntityRecord(
                "B", "T1", null, null, false
            ),
            new EntityRecord(
                "C", "T1", "PERSON_ID_VN", "ID-002", true
            ),
            new EntityRecord(
                "E", "T1", null, null, false
            ),
            new EntityRecord(
                "D", "T2", null, null, false
            )
        );
        Set<Pair> cannot = Set.of(Pair.of("A", "C"));
        List<CandidateEdge> candidates = List.of(
            new CandidateEdge(
                "A", "B", new BigDecimal("0.96"), "edge-A-B"
            ),
            new CandidateEdge(
                "B", "C", new BigDecimal("0.93"), "edge-B-C"
            ),
            new CandidateEdge(
                "A", "C", new BigDecimal("0.08"), "edge-A-C"
            )
        );

        Clusterer c = new Clusterer(nodes, cannot);
        List<EdgeDecision> decisions = c.evaluate(
            candidates, new BigDecimal("0.90")
        );
        decisions.forEach(d -> System.out.println(
            d.left() + "-" + d.right()
                + ": " + d.outcome()
                + " (" + d.reason() + ")"
        ));
        System.out.println(c.proposedClusters());

        // A-B: TENTATIVE_MERGE
        // B-C: BLOCKED_CANNOT_LINK
        // A-C: BELOW_THRESHOLD
        // Proposal: {A=[A, B], C=[C], D=[D], E=[E]}
        // Not an approved identity decision.
    }
}
```

### 11.1. Reading the Java code

1. `Pair.of` canonicalizes undirected pairs so `cannot-link(A,C)` is still caught when merging clusters via edge B–C. Record IDs must be **qualified unique IDs** across inputs; A/B/C are used only because the example scope is tiny.
2. `members` tracks **all members** per root. Before merging, `hasCannotLink` checks **every cross-group pair**, not merely the two endpoints of `CandidateEdge`.
3. `hasVerifiedIdentityConflict` checks **verified IDs of the same type**. In this simulation, two differing keys of the same type are incompatible. Production also requires jurisdiction, reissuance dates, ID correction history, and authoritative sources.
4. `union` executes only after both constraint checks pass. On cannot-link, groups stay separate; the blocked edge records a decision for reviewers.
5. Descending score order with canonical-pair tie-breaking gives **deterministic reproducibility**, not global optimality. `A–B` is processed before `B–C` because 0.96 > 0.93; that **does not prove A–B is more accurate in business reality**.
6. `proposedClusters` displays tentative membership. It creates no official entity ID, alters no source records, and merges no accounts or permissions.
7. `BigDecimal` prevents `double` display drift in the example, yet model scores must still record **score kind, model version, and calibration**. `0.96` is not automatically a calibrated probability.
8. This is a **small-dataset example**. Storing member `TreeSet`s and scanning all cross-group pairs makes each merge cost `O(|C_1|\cdot|C_2|)` or more. At millions of nodes, index cannot-links by root, track aggregate constraints/inverted ID sets, or use batch/streaming/distributed graph algorithms.

### 11.2. Production checks omitted from the example

The code is intentionally simple and does not solve every concern:

- **No must-link precedence.** If a must-link conflicts with a cannot-link, return `CONSTRAINT_CONFLICT` and escalate to the owner rather than silently merging.
- **No time/source filtering on negative evidence.** `Set<Pair>` holds active snapshot cannot-links; production must filter by valid/recorded time and rule version.
- **No complete-link evaluation across all members.** High score on B–C does not rule out very low A–C; the example keeps A–B tentative while cluster-wide review belongs to a later layer.
- **No transaction/outbox persistence.** Saving results, memberships, edge evidence, and review tickets requires atomicity or idempotent recovery.
- **No incremental split.** Union-Find adds links easily yet cannot split a component upon revoking one edge; recompute the affected subgraph or use specialized dynamic graph structures.
- **No blocking quality verification.** True pairs might never have been generated, leaving false splits in the cluster output.
- **No missing-score, drift, or feature-bias handling.** The example assumes every candidate score is a valid number `0≤s≤1`.

**Critical rule:** Java output is a **controlled proposal layer**. When the objective is merging legal profiles, financial balances, or access permissions, proper verification and approval workflows are still mandatory.

## 12. Evidence Needed to Resolve a Mis-Linked Edge

When B–C is blocked in the example, reviewers must answer:

1. **Which source produced edge B–C?** Where did B's phone come from, when was it verified, and could it be reassigned?
2. **Is B truly the same person as A?** Was email ownership verified; do verification timestamps align with record timestamps?
3. **Do A/C's different IDs mean different people under the contract?** Same ID type and region; could there be an ID reissuance or correction event?
4. **Is B a "composite/corrupted" record?** One customer using A's email and C's phone; a single source row can accidentally hold attributes from two entities.
5. **Under which model version were edges scored?** Did normalization or feature-source updates shift scores?
6. **What is the impact of a false merge?** Merely skewing report precision, or exposing transactions and permissions between two distinct people?

### 12.1. Edge-level and cluster-level evidence

| Evidence | Level | Recommended content |
| --- | --- | --- |
| `PAIR_SCORE` | Pair A–B / B–C | Model/calibration, feature IDs, score, decision, timestamp |
| `NEGATIVE_CONSTRAINT` | Pair A–C | Rule, verified source, valid time, reviewer if applicable |
| `CONNECTING_PATH` | Bridge A–B–C | Sequence of edge refs placing two nodes into one component |
| `CLUSTER_CONFLICT` | Cluster {A,B,C} | Member refs, conflict type, impact severity |
| `REVIEW_DECISION` | Ticket | Reviewer, decision, reason, evidence, effective/as-of |
| `CLUSTER_REVISION` | Cluster version | Old/new membership, split/merge, correction provenance |
| `DOWNSTREAM_IMPACT` | Usage map | Datasets/reports that consumed old cluster ID and remediation |

Illustrative JSON for a cluster failure:

```json
{
  "run_id": "er-run-20261210-01",
  "rule_id": "ER.CLUSTER.INDIRECT_LINK_CONSTRAINT_CHECK",
  "rule_version": "1.0.0",
  "scope_type": "CLUSTER_PROPOSAL",
  "snapshot_id": "crm-snap-v1",
  "tenant_id": "T1",
  "proposed_members": ["A", "B", "C"],
  "connecting_path_edges": ["edge-A-B", "edge-B-C"],
  "blocked_pair": ["A", "C"],
  "negative_evidence_ref": "restricted:verified-id-conflict-A-C",
  "reason_codes": [
    "INDIRECT_LINK_BRIDGES_INCOMPATIBLE_IDENTITIES",
    "CANNOT_LINK_VIOLATION"
  ],
  "outcome": "REVIEW_REQUIRED",
  "publication_allowed": false,
  "as_of": "2026-12-10T05:00:00Z",
  "owner": "customer-identity-steward",
  "remediation_state": "OPEN"
}
```

**What must NOT go into ordinary logs:** document scans, plaintext emails, full phone numbers, detailed addresses, or personal payloads merely to "explain an edge". Keep **source refs and feature evidence** in access-controlled storage with retention and access auditing per policy.

### 12.2. When both edges were approved by reviewers

If reviewer A approved must-link A–B and reviewer B approved must-link B–C, while active rules hold cannot-link A–C, **never silently treat the later reviewer as right**. Instead:

- Check whether both decisions share **the same entity type/tenant/time scope**.
- Inspect evidence sources and strength of each constraint.
- Classify as `CONSTRAINT_CONFLICT` and pause publishing affected clusters.
- Route to an authorized adjudicator to resolve conflict and record **decision supersession**.
- Recompute the cluster at a new version; never delete old decision history.

In high-consequence systems, unresolved conflicts should stay **unmerged** and flagged for verification rather than forcing a merge just to shrink cluster counts.

## 13. Undoing False Merges: Splitting Clusters, Preserving History, and Re-evaluating

Once a cluster is consumed by data products, **splitting two entities back apart** is far harder than deleting an edge in a pair-score table. Impacts may already include:

- A consolidated profile blending name, DOB, phone, and address from two people.
- Transaction histories or support tickets merged into one timeline.
- Dashboards misreporting unique customer counts, revenue per customer, and marketing segments.
- Approval workflows or data-access permissions relying on the old entity ID.
- Search indexes, caches, and external systems storing cluster IDs without automatic split awareness.

Hence **entity clustering requires a historical map**, and cluster IDs must be treated as **versioned outputs**, not immutable lifetime identifiers of an individual.

### 13.1. Lifecycle of a wrongly merged cluster

```text
Run R1, snapshot S1, policy P1
    cluster CL-100 v1 = {A, B, C}
    decision = AUTO_PUBLISHED   [wrong because A cannot-link C]

Run R2, snapshot S1, policy P2, corrected constraint:
    CL-100 v1 -> REVOKED
    new cluster CL-201 v1 = {A, B} [PROPOSED/REVIEWED per evidence]
    new cluster CL-202 v1 = {C}    [PROPOSED/REVIEWED per evidence]

Lineage:
    CL-100 v1 --SPLIT_INTO--> CL-201 v1
    CL-100 v1 --SPLIT_INTO--> CL-202 v1

Downstream:
    snapshot S1_old => superseded, preserved for audit
    snapshot S1_corrected => new publication with impact notes
```

**Note:** `{A,B}` is not guaranteed true simply because edge A–B scored 0.96. If reviewers lack evidence, safer output may be **{A}, {B}, {C}** or keeping B unassigned. The objective **is not minimizing cluster count**, but avoiding false merges.

### 13.2. How should split/merge history be stored?

| Object | Metadata required |
| --- | --- |
| `clustering_run` | `run_id`, snapshot, `as_of`, policy/model/normalization versions, execution status |
| `cluster_version` | `cluster_version_id`, logical cluster ID, status, effective/recorded time, owner |
| `cluster_membership` | `cluster_version_id`, `record_version_id`, role, assignment status |
| `cluster_decision` | Edge/proposal/constraint, reason code, score/evidence refs, decision source |
| `cluster_transition` | `from_version_id`, `to_version_id`, `MERGED_INTO`/`SPLIT_INTO`/`REVOKED` |
| `review_case` | Reviewer, decision, reason, timestamp, approval authority |
| `downstream_impact` | Snapshots/reports/permissions that used old membership, correction status |

A membership table should enforce **at most one active cluster per record version within a run and scope** when resolving entities into a partition. However, some systems maintain **overlapping candidates** (one record holding multiple options during review); never put a one-cluster-per-record constraint on **candidate tables** when multiple options are permitted. Separate **proposal alternatives** from **published partitions**.

### 13.3. Use source record versions rather than display IDs

A customer changing email can change matching edges despite remaining the same person. When reconstructing clusters from past runs, never read the **current** email as a feature for a past snapshot; use the **record version and feature snapshot** as of `as_of`. If raw data was lawfully purged under retention, report **reproducibility limits** rather than fabricating missing evidence.

### 13.4. Why doesn't Union-Find natively support splitting?

Union-Find is optimized to answer "are two nodes in the same component?" and "merge two components". When revoking edge B–C, DSU **no longer retains full edge and path structures needed to undo one union safely**. If B–C was a bridge, the component splits; if another path exists, it stays connected.

Options:

1. **Batch recompute:** keep source edges/constraints and rebuild clusters from the chosen snapshot and policy version.
2. **Local affected-subgraph recompute:** isolate the impacted component and re-solve just that subgraph with full edges/constraints.
3. **Dynamic graph structures:** needed for large-scale streaming with frequent merges/splits, though far more complex.

For most data-quality systems, **lineage-backed batch recomputation** is safer than "in-place unmerging" on a DSU lacking merge provenance.

## 14. Quality Gates Before Publishing Clusters

A proposed cluster should pass **two validation tiers**:

**Tier 1 — hard constraints:**

- Zero active `cannot-link` violations inside the cluster.
- Zero incompatible strong identifiers within the same namespace/time scope.
- Zero members from cross-link-prohibited tenants/entity types.
- Zero unresolved self-contradicting must-link/cannot-link cycles.
- Complete provenance, record versions, and rule/model versions for auditing.

**Tier 2 — usage-specific risk checks:**

- How many intra-cluster pairs are **unscored**?
- Minimum intra-cluster score, bridge-edge score, number of independently verified features?
- How much did the cluster size jump compared to prior groups?
- Is a "hot key" like a call-center phone or shared address acting as a bridge?
- Does the cluster span many sources without a verified anchor?
- Were pairwise precision/false merges evaluated on an appropriate label set?
- Have reviewers resolved blocked edges and key conflicts?

**Never assign a single cluster `confidence=0.99` without defining how it is calculated.** You may use `min pair similarity`, `average pair similarity`, `positive edge support`, or a cluster-level model, each with distinct meanings and limits. Crucially, a cannot-link pair must never be waived because average score is high.

### 14.1. Quality gate pseudocode

```text
for each proposed_cluster:
    if source_snapshot_not_finalized:
        outcome = INDETERMINATE_REFERENCE
    else if has_scope_violation:
        outcome = BLOCKED_SCOPE
    else if has_active_cannot_link_inside_cluster:
        outcome = BLOCKED_CONSTRAINT
    else if has_conflicting_verified_identity:
        outcome = BLOCKED_VERIFIED_ID
    else if has_unresolved_must_link_conflict:
        outcome = CONSTRAINT_CONFLICT
    else if high_risk_bridge_or_low_pair_coverage:
        outcome = REVIEW_REQUIRED
    else:
        outcome = PROPOSED_FOR_APPROVAL

publish only if:
    approved_by_applicable_policy
    AND evidence_ready
    AND quality_checks_finalized
```

This pseudocode does not imply every cluster needs **direct evidence between every pair**; at scale that is impossible. Instead, define **explicit rules for pair coverage and unscored pairs**, balancing cost against risk.

## 15. SQL: Evaluating Validation Outcomes on Labeled Pairs

Suppose a clustering run saved:

```text
er_published_memberships(
    run_id,
    snapshot_id,
    tenant_id,
    record_version_id,
    cluster_version_id
)

er_pair_ground_truth(
    review_set_id,
    snapshot_id,
    tenant_id,
    left_record_version_id,
    right_record_version_id,
    gold_label   -- SAME / DIFFERENT / UNCERTAIN
)
```

**Input preconditions:** Each record belongs to exactly one chosen cluster for `run_id` and `snapshot_id`. Ground truth is approved by authorized reviewers under the same **entity type, tenant, version, and scope**, not derived from model scores. `UNCERTAIN` pairs must never become false matches or true non-matches.

```sql
WITH labeled AS (
    SELECT
        g.tenant_id,
        g.left_record_version_id,
        g.right_record_version_id,
        g.gold_label,
        (l.cluster_version_id = r.cluster_version_id)
            AS predicted_same_entity
    FROM er_pair_ground_truth AS g
    JOIN er_published_memberships AS l
      ON l.snapshot_id = g.snapshot_id
     AND l.tenant_id = g.tenant_id
     AND l.record_version_id = g.left_record_version_id
     AND l.run_id = 'er-run-20261210-01'
    JOIN er_published_memberships AS r
      ON r.snapshot_id = g.snapshot_id
     AND r.tenant_id = g.tenant_id
     AND r.record_version_id = g.right_record_version_id
     AND r.run_id = l.run_id
    WHERE g.review_set_id = 'review-set-v1'
      AND g.snapshot_id = 'crm-snap-v1'
      AND g.gold_label IN ('SAME', 'DIFFERENT')
),
metrics AS (
    SELECT
        COUNT(*) AS reviewed_pairs,
        COUNT(*) FILTER (
            WHERE gold_label = 'SAME'
              AND predicted_same_entity
        ) AS true_positive,
        COUNT(*) FILTER (
            WHERE gold_label = 'DIFFERENT'
              AND predicted_same_entity
        ) AS false_positive,
        COUNT(*) FILTER (
            WHERE gold_label = 'SAME'
              AND NOT predicted_same_entity
        ) AS false_negative,
        COUNT(*) FILTER (
            WHERE gold_label = 'DIFFERENT'
              AND NOT predicted_same_entity
        ) AS true_negative
    FROM labeled
)
SELECT *,
    ROUND(
        100.0 * true_positive
        / NULLIF(true_positive + false_positive, 0), 2
    ) AS pairwise_precision_pct_on_reviewed_pairs,
    ROUND(
        100.0 * true_positive
        / NULLIF(true_positive + false_negative, 0), 2
    ) AS pairwise_recall_pct_on_reviewed_pairs
FROM metrics;
```

**Proper interpretation:** Both rates evaluate **only pairs inside the reviewed set** whose endpoints have memberships; they do not automatically represent all pairs across the snapshot. If reviews focused on high-scoring edges, metrics suffer **selection bias**. Moreover, pairs missing memberships are dropped by `INNER JOIN` from `labeled`, so measure **label coverage** of `review_set` separately to avoid inflating numbers by dropping hard pairs.

### 15.1. False merges can far exceed the count of bad model edges

Suppose two true entities have clusters of 4 records and 6 records. Correct same-cluster pairs are:

\[
\binom42+\binom62=6+15=21.
\]

One wrong bridge edge merges them into a 10-record cluster:

\[
\binom{10}{2}=45.
\]

Pairs **across two different entities** wrongly implied together:

\[
45-21=24=4\times6.
\]

**Just one bad merge edge creates 24 fake same-entity pairs** here. Joining clusters of 100 and 200 records via one bad bridge creates **20,000 cross-group pairs**. That is why **cluster-level false merges** must be measured and prioritized, not just per-edge model accuracy.

### 15.2. Conflict-investigation metrics need clear denominators

A run dashboard should report:

```text
run_id, snapshot_id, tenant_id, entity_type,
expected_record_versions, eligible_record_versions,
candidate_pair_count, scored_pair_count,
proposed_link_count, blocked_link_count,
cannot_link_count, cannot_link_violation_count,
verified_identity_conflict_cluster_count,
proposed_cluster_count, approved_cluster_count,
largest_cluster_size, bridge_review_count,
membership_changed_count, unresolved_review_cases,
pair_model_version, clustering_policy_version,
as_of, publication_status
```

Example ratios:

\[
\text{Scored-pair coverage}=
\frac{\#\text{pairs scored}}{\#\text{candidate pairs}},
\]

\[
\text{Proposal review share}=
\frac{\#\text{proposed clusters requiring review}}
{\#\text{proposed clusters}},
\]

\[
\text{Cannot-link violation rate}=
\frac{\#\text{active cannot-link pairs within published clusters}}
{\#\text{active cannot-link pairs whose endpoints are in scope}}.
\]

These are **separate metrics**; `scored-pair coverage` does not measure blocking recall because its denominator contains only generated candidates. A new source emitting few candidates shrinks `candidate_pair_count`, yet **does not mean cleaner data**.

When denominators equal 0, report **`NULL`/undefined** alongside raw counts. Because cannot-link is a **hard constraint**, even **a single violation** inside a cluster about to publish may require blocking without waiting for an overall rate threshold.

## 16. Operating and Governing Entity Resolution

### 16.1. Structuring the review workflow

Prioritize review cases by **impact and evidence**, not score alone:

| Priority | Situation | Reason |
| --- | --- | --- |
| Urgent | Published cluster contains a cannot-link or strong ID conflict | Risks data leaks or misattributed obligations |
| High | Bridge edge joins two large clusters via phone/hot key without strong ID | One edge can affect thousands of profiles |
| High | Past and current reviewers disagree | Needs owner adjudication to resolve conflict |
| Medium | Edge joins two sparse profiles where additional evidence can be requested | Insufficient grounds to merge yet |
| Watch | Stable cluster proposal, zero conflicting constraints, low-risk data | Eligible for policy-based audit sampling |

**Reviewers must see both positive and negative edges** and record-version histories—not just a screen showing two similar names. Every decision should store **reviewer/role, evidence source, reason code, timestamp, scope, and effective period**.

### 16.2. When must downstream consumption be blocked?

- **Financial, healthcare, identity, access-control systems:** never use unapproved clusters to merge balances, medical histories, access rights, or personal profiles.
- **Analytics dashboards:** may report estimated customer counts while tagging **policy/model version, uncertainty, and cluster status**, never claiming legal exactness.
- **Candidate search:** may show staff suggested pairs labeled "possible match" with restricted evidence, without merging in master data.
- **Advertising/marketing:** enforce privacy and consent; never use unverified merges to broaden outreach audiences without basis.

Matcher outputs are **statistical or rule-based inferences**, whereas **merging master profiles** is a business/compliance decision requiring independent governance.

### 16.3. Playbook for remediating a false merge

```mermaid
flowchart TD
    A["Detect conflict / complaint / audit finding"] --> B["Freeze usage of risky cluster"]
    B --> C["Retrieve snapshot + pair evidence + constraint versions"]
    C --> D["Confirm same entity type, tenant, valid/as-of"]
    D --> E{"Constraint verified?"}
    E -->|"Not yet"| F["Owner review; do not delete data"]
    E -->|"False merge confirmed"| G["Revoke erroneous decision/edge with reason"]
    G --> H["Recompute affected subgraph from record versions"]
    H --> I["Quality gate + reviewer approval"]
    I --> J["Issue new cluster versions and mappings"]
    J --> K["Fix impacted downstream snapshots/caches/analytics"]
    K --> L["Retain incident, run, and remediation history"]
    F --> D
```

**Retain both before and after states.** If run R1 at the Dec 10 cutoff merged wrongly, do not erase R1's traces after the Dec 11 correction. Record a new `run_id`, `snapshot_id`, `supersedes`, root cause, impact scope, and verify which downstream versions updated.

### 16.4. Security and sensitive data

Entity matching routinely handles emails, phones, names, IDs, and addresses. One bad merge can let one person **see another person's data**. Enforce:

- Restrict **cluster usage purpose** per authorization and policy.
- Store raw/feature/evidence refs in access-controlled storage; never log full plaintext.
- Classify data fields and enforce retention/deletion across edges, clusters, caches, review tickets, and downstream.
- Never expose `verified_id_key` or personal profiles merely because they appeared in a matching check.
- When a false merge affects data access permissions, trigger the proper security/incident workflow rather than treating it purely as a routine DQ metric.

## 17. Common Implementation Pitfalls

| Pitfall | Consequence | Prevention |
| --- | --- | --- |
| Treating A≈B and B≈C as proof of A=C | False merge via indirect link | Check cannot-links/identifiers cluster-wide |
| Publishing connected components as official truth | One bad edge merges two large groups | Baseline only; add constrained validation/review |
| Checking constraints only at endpoints of the current edge | Prohibited A–C slips through via B–C | Check across all members of both groups |
| Treating score 0.95 as 95% true probability | Misread confidence | Track score kind/calibration and validate |
| Turning every high-score edge into must-link | Hard constraint built on shaky inference | Must-link requires authoritative source |
| Using phone/email as unique key | Merges households/shared numbers | Contextualize feature, verify effective dates |
| Omitting tenant/namespace from record key | Invalidly links profiles across tenants | Qualified record IDs and scope checks |
| Merging multiple historical versions as distinct people | False splits or false merges | Proper grain and valid/recorded time |
| Treating absent A–C edge as score 0 | Wrongly penalizes pairs skipped by blocking | Separate `UNSCORED` from `NEGATIVE` |
| Letting average score override cannot-link | Masks hard conflict pairs | Constraint gate before score aggregation |
| Treating score-sorted greedy results as ground truth | Order-dependent outcomes | Review and optimize under objectives/constraints |
| Removing one edge and assuming DSU splits | Old membership still links both groups | Recompute, versioned split |
| Treating cluster ID as an immutable legal ID | Splits/merges break downstream | Cluster version + transition lineage |
| Measuring pair precision on scored edges only | Misses FPs from transitive closure | Measure cluster pairwise precision/recall |
| Sampling reviews solely from flagged alerts | Evaluation bias | Sample across segments/scores/sizes/blocking |
| Updating source profiles directly on merge | Destroys raw, hard to roll back | Versioned master mapping; keep raw |
| Failing to govern negative evidence sources | Cannot-links grow stale or unsubstantiated | Rules, evidence, valid time, and owners |
| Reporting only declining cluster count | Quality may worsen via false merges | Report false merges, constraints, coverage |
| Skipping downstream checks after split | Reports/permissions retain stale membership | Impact mapping, corrections/invalidations |
| Forgetting singletons | Skewed coverage and cluster counts | Include all in-scope records |

## 18. Practice Exercises

### 18.1. Small dataset

In tenant T1, four records A, B, C, E are matched for **PERSON**. A has verified ID `P-001`, C has verified ID `P-002` of the same type/namespace/effective period; B/E lack verified IDs. D belongs to tenant T2.

| Pair | Score | Evidence | Status |
| --- | ---: | --- | --- |
| A–B | 0.96 | Identical email, source-verified | Positive candidate |
| B–C | 0.93 | Shared phone number and similar address | Positive candidate |
| A–C | 0.08 | Two differing verified IDs of same type | Cannot-link |
| A–E | Not generated | Excluded by blocking | UNSCORED |
| C–E | Not generated | Excluded by blocking | UNSCORED |

Assume score 0.90 is the threshold for **admitting an edge into the proposed graph**, not for publishing. Doubtful cases require review.

### 18.2. Questions

1. Draw the graph of positive and negative edges. Does a naive connected component `A,B,C` mean all three profiles are **definitely** the same person?
2. From the edge table, identify the **bridge** that can pull `P-001` and `P-002` into one cluster. Why is phone number not absolute proof of identity?
3. If `connected components` runs on edges scoring ≥ 0.90 only, list all components in T1 and T2, **including singletons**.
4. On component `{A,B,C}`, how many **pairs are implied same-entity**? How many **positive edges were scored**? Why do those counts differ?
5. Under the A–C cannot-link policy, can the system merge `{A,B}` with `{C}` via edge B–C? Why is checking B–C alone insufficient?
6. Processing edges descending by score, what is the provisional constrained-union outcome? Should B be treated as definitely the same person as A? If a reviewer proves B actually belongs with C, what must happen?
7. If A–B and B–C were both marked **must-link** by two reviewers while A–C holds a strong cannot-link, what must the system do rather than picking the higher-scoring edge?
8. Write a SQL query detecting violated cannot-links after `er_naive_components` is built, returning both endpoint IDs, component ID, and evidence ref.
9. Explain why `MIN(seed)` in SQL recursion is only a **component label**, unsuitable as an immutable production entity ID.
10. Compare single-link and complete-link for A–B=0.96, B–C=0.93, A–C=0.08. At threshold 0.90, does complete-link merge all three?
11. Candidate pair A–E was not produced by blocking. Can `similarity(A,E)=0` be assumed? How is candidate-generation recall measured?
12. Two true clusters have sizes 4 and 6. One erroneous bridge merges them; compute the **cross-group pairs** wrongly implied same-entity and explain why one edge harms more than a single pair-level false positive.
13. A new cluster holds 200 records formed by merging two 100-record groups across a shared phone. Name at least four signals/constraints to inspect before approving.
14. After uncovering a false merge in run R1, do you delete R1's historical membership? Design `cluster_version_id`, `SPLIT_INTO`, `supersedes`, and downstream remediation targets.
15. Propose a **monitoring metric suite** to assess matching quality by tenant, source, model version, policy version, and snapshot.
16. If 100 pairs picked by reviewers solely for high scores are all accurate, can you conclude cluster-wide pairwise precision is 100%? Why?
17. In healthcare data, may unapproved cluster proposals immediately display another patient's medical history? Propose a safe handling policy.
18. When sources lawfully purge data under retention, what should the lineage and replay system report when raw records are gone?

### 18.3. Guided Answers

**Exercises 1–5:**

- Positive edges: A–B, B–C. Cannot-link: A–C.
- Naive connected components in T1 are `{A,B,C}` and singleton `{E}`; T2 has `{D}` separately.
- `{A,B,C}` implies `\binom32=3` same-entity pairs while having only **two proposed positive edges**. The third pair A–C **conflicts**.
- B–C would connect C into `{A,B}`, so **cluster-wide A–C** constraints must be checked, not B–C alone.

**Exercises 6–11:**

- Greedy descending by score with the known cannot-link proposes `{A,B}`, `{C}`, `{E}` in T1 and `{D}` in T2; edge B–C is blocked. This remains a **proposal**, not truth.
- If new evidence shows B–C is true and A–B is false, revoke the prior decision and recompute to obtain e.g. `{A}`, `{B,C}`, `{E}` with revision history and owner approval.
- Must-link A–B, must-link B–C, and cannot-link A–C cannot hold simultaneously in the same scope: emit `CONSTRAINT_CONFLICT`, never delete constraints silently.
- Complete-link at 0.90 refuses merging `{A,B}` with `{C}` because A–C=0.08. `UNSCORED` does not equal 0; measure blocking coverage and recall against ground truth.

**Exercises 12–18:**

- Bridging sizes 4 and 6 creates **`4×6=24` distinct-entity pairs implied together**. Cluster sizes induce combinatorial `O(n²)` pair counts, so false merges must be evaluated at the cluster level.
- For a 200-record cluster, inspect entity uniqueness per grain, cannot-link/verified-ID constraints, phone hot keys, weak connecting edges, evidence paths, tenant/source/time scope, unscored-pair counts, and downstream impact.
- Never delete run R1; emit a new `cluster_version`/`run_id`, link `SPLIT_INTO`/`supersedes`, and fix impacted mappings, reports, caches, permissions, and indexes.
- 100% accuracy on 100 high-scoring pairs measures a **biased sample**, not all cluster-implied pairs. Use representative labels, measure FP/FN, and track coverage.
- For sensitive data, **never use cluster proposals to grant record access**; await verification/approval or keep uncertain subjects separate.
- Once raw is lawfully purged, permitted lineage metadata can remain while surfacing **evidence expired / replay limited**, never promising full reconstruction.

## Checklist Before Publishing Clustering Results

- [ ] Defined entity type, grain, namespace/tenant, record version, and source snapshot.
- [ ] Separated **pair score / proposed edge** from **verified must-link**.
- [ ] Recorded `blocking_rule_version`, `normalization_version`, `pair_model/calibration_version`, and clustering policy version.
- [ ] Retained negative/cannot-link edges with evidence, effective period, and approval authority.
- [ ] Never published naive connected components as certified identity data.
- [ ] Checked cannot-links **across all member pairs after merge**, not just the current edge.
- [ ] Checked verified identity conflicts within the same ID type, jurisdiction, and timestamp.
- [ ] Separated UNSCORED, NEGATIVE_SCORE, CANNOT_LINK, and missing data; never inferred score 0.
- [ ] Prioritized review for bridge edges, abnormally large clusters, hot keys, and conflict regions.
- [ ] On conflicting must-link/cannot-link, emitted `CONSTRAINT_CONFLICT`, never forced the algorithm to pick one.
- [ ] Monitored cluster sizes, implied pair counts, false merges, pairwise metrics, blocking coverage, and reviewer sample bias.
- [ ] Kept edge/cluster evidence refs, access controls, retention, and audits fit for personal data.
- [ ] Explicitly defined `PROPOSED/REVIEW_REQUIRED/APPROVED/REVOKED` before downstream use.
- [ ] Never updated/merged raw business IDs or granted permissions from unapproved clusters.
- [ ] Implemented **split/recompute**, versioned cluster membership, `supersedes`, and downstream correction.
- [ ] Re-evaluated using exact record/reference snapshots as of `as_of`, never substituting current data.
- [ ] Reported cluster counts, record counts, blocked edges, violated constraints, and implied same-entity pairs.
- [ ] Retained historical outcomes and remediation reasons; required QA/owner verification before sensitive operational use.

## Key Takeaways

**Entity clustering is a group-wide decision, not merely collecting high-scoring pairs.** True entity identity is transitive, yet **pairwise matching outputs can err**, so path A–B–C never proves A and C are the same object. One bridge false merge can collapse two large clusters into one and spawn massive numbers of **fake same-entity pairs**. To safeguard **DATA_QUALITY**, preserve raw records, apply **sourced and time-bounded must-link/cannot-link constraints**, validate full clusters before merging, manage **proposed–reviewed–approved** groups, and retain versioned **merge/split** history. PostgreSQL reveals risky connected components and conflicting evidence; Java demonstrates pre-union constraint checking; and **authoritative sources, sound evaluation rules, and traceable remediation** turn matching results into trustworthy data.
