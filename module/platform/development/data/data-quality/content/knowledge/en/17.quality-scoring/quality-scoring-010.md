# Assessing Fitness for Use Instead of Only Optimizing Scores

An orders table has a **composite quality score of 98.6/100**. Is that enough grounds to let the settlement team use it immediately? If the source system confirmed **50,000 orders** yet the table has received only **49,950**, those 50 missing orders can distort payment obligations even when every other dimension scores very high. Conversely, an operational dashboard used only for trend observation may be allowed to display **preliminary numbers**, provided the shortfall is clearly measured, falls within approved limits, and includes a notice stating when it will be updated.

The topic **"Assessing Fitness for Use Instead of Only Optimizing Scores"** belongs to the **Quality Scoring** chapter of the **DATA_QUALITY** module. The module evaluates data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than checking formatting alone; learners practice data profiling, building rules/metrics, anomaly detection, handling bad records, and pipeline monitoring with SQL/Java. This lesson shifts the focus from **"what score did the dataset get?"** to **"does the dataset have the right eligibility, evidence, and permissions for a specific decision at this moment?"**.

> **Principle:** **Fitness for use (*readiness*) is a conditional conclusion tied to purpose, point in time, scope, risk, and consumer.** A high average score cannot compensate for a mandatory violation, a missing source, monetary errors, insufficient access rights, or unverifiable results.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **health score**, **normalized quality score**, **readiness decision**, and **business acceptance**.
2. Author fitness-for-use contracts per **consumer/use case**, rather than a single score threshold applied uniformly across all systems.
3. Design **hard gates**, **soft thresholds**, **evidence gates**, and conditional-use policies.
4. Explicitly handle **READY**, **READY_WITH_LIMITATIONS**, **NOT_READY**, **UNKNOWN/NOT_ASSESSED**, and **NOT_APPLICABLE** states.
5. Reconcile source volume, accepted/quarantine/fact counts, keys, and money; never confuse **job succeeded** with **complete data**.
6. Evaluate the six quality dimensions alongside **lineage, access permissions, SLAs, uncertainty, and impact of errors**.
7. Use PostgreSQL to store versioned policies, observations, evidence flags, and per-consumer readiness decisions.
8. Use Java 17+ to enforce multiple pre-publication gates and avoid auto-approving when metrics are missing.
9. Propose mechanisms for **disclosing limitations, provisional labeling, expiration tracking, rollback, and restatement**.
10. Analyze scenarios of **high score yet blocked** and **imperfect score yet conditionally accepted** through worked exercises.

## 2. Why Doesn't a Composite Score Answer "Is It Usable Yet?"

A **data quality score** typically aggregates multiple metrics normalized to a common scale. For example:

\[
S=\sum_{i=1}^{k}w_i s_i,\qquad \sum_iw_i=1
\]

With `S=0.986`, a dashboard displays **98.6/100**. Yet the formula does not answer:

- Which metrics are **unmeasured** or have a denominator not confirmed by the source?
- Is a critical error being **masked/compensated by other metrics**?
- Were all inputs taken from the same **snapshot, `as_of` point, and rule version**?
- Did the data arrive **before the consumer's deadline**?
- Does a discrepancy affect **internal estimates** or **statutory/financial settlement**?
- Does the consumer already know about the **50 missing rows** and approve how they are presented?
- Do the users, applications, and tenants have **authorization** to process that dataset?
- If data is corrected late, can we **identify who used the wrong version** and issue a restatement?

Therefore, a **score** is a monitoring/communication signal; **readiness** is a **policy-backed decision** encompassing measurement conditions, auditability, and consequences.

### 2.1. Four Concepts to Separate

| Concept | Question | Example Outcome |
|---|---|---|
| **Dataset health** | Are indicators rising/falling or beating baseline? | Score 98.6/100; NULLs decreased |
| **Rule compliance** | Did specific conditions pass? | Event IDs unique; amounts match; p95 ≤5 min |
| **Use-case readiness** | Is this consumer permitted to use this data **right now**? | Finance: `NOT_READY`; Operations: `READY_WITH_LIMITATIONS` |
| **Business acceptance** | Who approves use and understands the risks? | Owner approves provisional dashboard until 10:00, must refresh |

A dataset can show good health yet still not be ready due to missing evidence. Conversely, less-than-perfect health may suffice for **exploratory analysis** with explicit bounds, yet **cannot automatically imply** readiness for settlement.

### 2.2. A Good Score Does Not Erase Critical Defects

With a 10% timeliness weight, a p95 delay of several hours might pull the composite score down by only a couple of points. If transactions must be available before `09:00` to execute payment runs, being late is a **hard gate**, not a minor blemish eligible for trade-offs.

You must distinguish:

```text
quality_score = 98.6/100
known_hard_failures = [SOURCE_COVERAGE_GAP]
readiness(finance) = NOT_READY
readiness(operations_dashboard) = READY_WITH_LIMITATIONS
```

Each decision must carry its own **policy version and evidence**, not merely two words `PASS/FAIL`.

## 3. Readiness Is Always Bound to Intended Use

Suppose table `order_settlement_fact` is read by three consumers:

| Consumer / Use Case | Purpose | Consequence of Error | Example Policy |
|---|---|---|---|
| **FINANCE_SETTLEMENT** | Settle the exact orders, exact amounts, and exact period | Monetary loss, mispayment, audit exposure | 100% source per manifest, money reconciliation, no duplicate keys, p95 ≤5 min |
| **OPS_DASHBOARD** | Observe near-real-time order trends | Temporarily incomplete charts; requires notice | Coverage ≥99.5%, no duplicates/access violations, p95 ≤15 min; annotated provisional data allowed |
| **EXPLORATORY_ANALYSIS** | Authorized internal research | May tolerate sampling or higher latency | Must document population, sampling, and bias; do not publish official numbers |

These are **illustrative policies for learning**, not universal enterprise defaults.

### 3.1. One Dataset, Multiple Valid Answers

Snapshot D:

```text
Expected source rows:           50,000
Observed source rows:           49,950
Accepted source rows:           49,950
Quarantined source rows:             0
Published fact rows:            49,950
Duplicate-excess rows:               0
Invalid business-key rows:           0
Source amount (observed):       = Published amount
Publication latency p95:        8 minutes
Source window closed:           TRUE
Manifest/evidence verified:     TRUE
Schema/lineage/access checked:  TRUE
```

Note the **50 unarrived rows**: a **closed** source window does not guarantee completeness; the manifest shows **0.1%** is still missing. Accepted→published reconciliation may **pass**, while **expected source→observed** still fails 100%.

- **FINANCE_SETTLEMENT:** `NOT_READY` because coverage is **99.9% <100%** and p95 is **8 min >5 min**.
- **OPS_DASHBOARD:** can be `READY_WITH_LIMITATIONS` because coverage **99.9% ≥99.5%**, p95 **8≤15 min**, and other safety gates pass. It must **explicitly disclose provisional status, the 50 missing rows, refresh expiry, and accountable owner**.
- **No access permission:** any consumer is **`NOT_READY`**, even if all DQ metrics pass.

**Never use OPS's assessment to legitimize a FINANCE report.** A readiness key needs at least `(dataset, snapshot, consumer/use_case, policy_version, assessed_at)`.

## 4. Defining Operationally Meaningful Readiness States

| State | Meaning | Permitted Action |
|---|---|---|
| **READY** | Mandatory conditions measured and passed; no material limitations under policy | Publish within approved scope/consumer |
| **READY_WITH_LIMITATIONS** | Meets minimum floors; has limitations **permitted by policy**, disclosed and owned | Publish only with banner, scope, expiry, and remediation plan |
| **NOT_READY** | **Clear evidence** of a mandatory violation (e.g., duplicate keys, money mismatch, coverage below minimum, access denied) | Block affected use cases; quarantine/remediate |
| **UNKNOWN / NOT_ASSESSED** | Insufficient evidence for a reliable conclusion, pipeline not finalized, or critical metric unmeasured | **Do not release officially**, gather missing measurements |
| **NOT_APPLICABLE** | Approved determination that the policy/check does not apply to this scope | Record rationale, apply appropriate policy; never default to READY |

**UNKNOWN differs from NOT_READY** in root cause, yet **both forbid official publication** without an approved exception policy. `NOT_READY` means *we know a condition failed*; `UNKNOWN` means *we lack sufficient evidence to know whether it passed or failed*.

### 4.1. When Both a Known Error and Missing Evidence Exist

A snapshot has **confirmed duplicate keys** and **an incomplete manifest**: never return only an `UNKNOWN` reason that hides the known duplicate.

Safe precedence rule:

1. Collect **all failure flags** and **unknown flags** independently.
2. If any hard-gate violation is confirmed, conclude **NOT_READY**.
3. If no hard failure is confirmed yet critical evidence is missing, conclude **UNKNOWN**.
4. If measured and eligible yet subject to permitted limitations, conclude **READY_WITH_LIMITATIONS**.
5. Only otherwise conclude **READY**.

This lets dashboards surface **one top-level status** without losing **multiple reason codes**. Never declare `READY` while any mandatory gate remains `UNKNOWN`.

## 5. Fitness-for-Use Contract: What Must Be Recorded?

Example readiness contract:

```text
dataset_id          = order_settlement_fact
consumer_use_case   = FINANCE_SETTLEMENT
scope               = tenant T1; source WEB + APP
business_grain      = (tenant_id, order_id)
time_window         = day D, agreed UTC timezone
source_snapshot_id  = snap-D-v3
as_of               = 2026-12-10T09:00:00Z
policy_version      = finance-v1
schema_version      = orders-v7
data_rule_versions  = orders-quality-v5
source_manifest_ref = manifest-D-hash
data_lineage_ref    = lineage-run-001
approver            = finance-data-owner
expected_rows       = 50000
min_coverage        = 100%
max_p95_latency     = 300000 ms (5 minutes)
duplicate_excess    = 0 mandatory
invalid_business_key= 0 mandatory
money_reconciliation= 0 minor-unit discrepancy
allowed_access      = approved role / purpose
provisional_allowed = false
```

A contract must settle:

- **Which data?** Dataset, source, partition, schema, grain, units/amounts, currency.
- **For whom?** Consumer, purpose, tenant, access rights, and permitted transformations.
- **For what decision?** Settlement, reporting, ML features, dashboards, internal research, etc.
- **By when?** Cutoff, `as_of`, watermark, freshness, and validity expiry.
- **How is it proven?** Manifest, audit, count/key/money reconciliation, sampling, or golden source.
- **What risk is accepted?** Mandatory thresholds, conditional limits, and exception handling.
- **Who decides?** Data owner, consumer owner, reviewer, and approval version.
- **What if it changes?** Replay, restatement, notification, and rollback mechanisms.

Never pick thresholds **after seeing the score** just to "pass." Data owners and consumers must approve the policy before using it for release decisions.

## 6. Six Quality Dimensions: From Metric to Usability

| Dimension | Concrete Readiness Question | Risk of Looking Only at Score |
|---|---|---|
| **Completeness** | Did all **mandatory source records/fields** arrive per the manifest? | High non-null rate on *received* rows misses completely missing records |
| **Validity** | Do domain rules, codes, formats, and cross-field constraints pass? | Formats look valid yet `refund>payment` is still wrong |
| **Accuracy** | Were values reconciled against authoritative vouchers/gold truth on a reliable sample? | 99% accuracy on a biased sample does not prove the full population is right |
| **Consistency** | Do customer/amount/unit/currency values match across systems? | Two systems may both be wrong or disagree without arbitration evidence |
| **Uniqueness** | Are grain and business keys truly duplicate-free, including across retries/CDC? | Surrogate key is unique while the same transaction was ingested twice |
| **Timeliness** | Is data ready **before the deadline**, not overly stale, with a valid cutoff? | A good average freshness score cannot rescue a late settlement cycle |

Beyond the six dimensions, readiness assessments typically require inspecting **lineage, security/access controls, schema state, check coverage, source reliability, and cost of errors**. These are not necessarily a seventh DQ dimension; they act as **pre-use gates**.

### 6.1. Metrics Require Clear Denominators and Grain

For example:

\[
\text{source coverage}=\frac{\text{observed unique source rows}}{\text{expected source rows}}
\]

You cannot substitute `present fields / observed fields` for source coverage. If 50 orders **never arrive**, every field of the remaining 49,950 orders may be 100% populated, yet coverage is still **99.9%**.

Also distinguish:

- **Duplicate group count**: number of business keys with duplicates.
- **Duplicate excess rows**: total extra rows beyond one row per business key.
- **Rows affected by duplicates**: all rows belonging to duplicate groups.
- **Invalid business keys**: missing/malformed keys where uniqueness cannot yet be reliably measured.

These metrics answer **different questions** and must never be collapsed into an undefined "row error."

### 6.2. Some Errors Are Hard Gates Even at Tiny Rates

A **1-unit** discrepancy on an audited account can require investigation if the contract mandates **exact balance**. A single PII row exposed without authorization can be more severe than 100 format errors in staging data.

Never equate `100−weighted_quality_score` with risk, because **error costs are nonlinear and non-equivalent across use cases**.

## 7. Independent Gate Layers Instead of a Single Score Threshold

A readiness pipeline can be structured into layers:

```text
             Use-case contract + approved scope
                            │
                            ▼
L0  Permission / purpose / tenant / schema / lineage
                            │
                            ▼
L1  Readiness of evidence: manifest, as_of, finality
                            │
                            ▼
L2  Data integrity: keys, completeness, reconciliation
                            │
                            ▼
L3  Consumer SLA: timeliness / accuracy / thresholds
                            │
                            ▼
L4  Limitations allowed? disclosure, owner, expiry
                            │
                            ▼
      READY | READY_WITH_LIMITATIONS
           | NOT_READY | UNKNOWN
                            │
                            ▼
             Publication + audit + monitoring
```

### 7.1. Gate L0 — Permissions, Purpose, and Compatibility

- Is there **authorization to use this data for this purpose**?
- Have tenant, access role, classification, and PII requirements been verified?
- Does the schema/API contract match the version understood by the consumer?
- Do units/currencies and timestamps conform to the contract?
- Can records be traced back through source/transform/decision lineage?

**Unauthorized access** is `NOT_READY` and cannot be offset by any score. If permissions have not been verified, return `UNKNOWN` and do not publish.

### 7.2. Gate L1 — Evidence Readiness

Requires:

- The snapshot/window is **finalized** per watermark and allowed lateness.
- An authoritative **source manifest** exists for expected row counts or completeness criteria.
- All reported rules ran on the exact same `run/snapshot/as_of`.
- Sample checks store sampling methodology, size, and verification source.
- Evidence has not been overwritten or stripped of timestamps.

**A succeeded job does not mean a finalized snapshot.** An ETL job succeeding on 49,950 rows still misses 50 rows against the source manifest.

### 7.3. Gate L2 — Conservation and Semantic Integrity

Minimal reconciliations:

```text
expected_source_rows ? observed_source_rows
observed_source_rows = accepted_rows + quarantined_rows
accepted_rows        = published_rows  (when 1:1 by grain)
source_amount_observed = fact_amount_published
duplicate_excess_rows = 0
invalid_business_key_rows = 0
```

The question mark between `expected` and `observed` highlights that **acceptance thresholds depend on the use case**, though any shortfall must be disclosed and tracked for remediation. The other two count equalities **hold only under an illustrative 1:1 fact/accepted event contract**; if a pipeline aggregates, uses SCDs, handles cancellations, or spans multiple currencies, different reconciliation rules are required instead of mechanical 1:1 count checks.

**Amount reconciliation:** compare only **within the same currency, same minor unit, and same key set**. For example, matching total `amount_minor` across the 49,950 **observed** source rows against the published fact rows proves the transform did not drop or duplicate money on the **observed portion**; it **does not prove** the 50 unarrived rows have zero value.

### 7.4. Gate L3 — Consumer SLAs

- `p95 publication latency≤5 minutes` for illustrative settlement.
- `p95≤15 minutes` for operations dashboards.
- Accuracy from verification samples **must have sufficient sample size and confidence**.
- Limits on `NULL`, duplicates, and mapping errors must reflect real risk.
- An absolute deadline like `dataset available by 09:00` can matter more than p95; enforce separate rules for both when required by consumers.

**Never average p95 across multiple batches** to infer period-wide p95; compute from event-level latency or valid distribution summaries using a consistent deadline definition.

### 7.5. Gate L4 — Conditions for Limited Release

A policy permitting publication with partial data must specify:

1. Exact **affected cohort**, share/impact, and measuring metric.
2. Designated **owner** of the limitation and **approver** of the exception.
3. Which **consumers/scopes** are allowed to consume it.
4. Clear **`PROVISIONAL / PARTIAL`** banner/metadata.
5. **Expiry time** and expected refresh timestamp.
6. **Backfill plan**, replay, and restatement path.
7. Decisions **prohibited** on provisional figures (e.g., actual payouts).
8. Links to evidence and incident tickets for users/auditors.

Disallow `READY_WITH_LIMITATIONS` if there is no mechanism to display limitations or recall/update published outputs.

## 8. Side-by-Side Decision Example Across Two Consumers

Using the same hypothetical snapshot:

| Check | Observed | FINANCE_SETTLEMENT | OPS_DASHBOARD |
|---|---:|---|---|
| Source coverage | `49950/50000=99.9%` | Requires **100%** → **FAIL** | Requires ≥99.5% → **PASS_WITH_GAP** |
| Duplicate excess | 0 | 0 → PASS | 0 → PASS |
| Invalid business key | 0 | 0 → PASS | 0 → PASS |
| Accepted + quarantined = observed | `49950+0=49950` | PASS | PASS |
| Published = accepted | `49950=49950` | PASS | PASS |
| Observed source amount = fact amount | Equal | PASS | PASS |
| p95 end-to-end latency | 8 minutes | ≤5 min → **FAIL** | ≤15 min → PASS |
| Manifest/cutoff | Present, verified | PASS | PASS |
| Schema/lineage/access | Verified | PASS | PASS |
| Allow release with source gap | No | No | Yes, **requires disclosure** |
| **Readiness** | | **NOT_READY** | **READY_WITH_LIMITATIONS** |

This is not turning "bad data into good data"; it is **bounding permitted uses** alongside transparent disclosure of known gaps.

**If the 50 missing rows belong to a key high-value merchant, account for most revenue, or affect statutory decisions**, a 99.5% row threshold may still be unsafe even for OPS. Add **coverage by amount, customer segment, partition, impact exposure, or sampling bias** as required by the use case.

### 8.1. Why Doesn't 99.9% Prove "Good Enough"?

Missing share by row count:

\[
\text{missing-row-share}=\frac{50000-49950}{50000}=0.001=0.1\%
\]

Yet whether the 50 lost orders are zero-value cancellations or high-value orders produces **very different impacts**. Never assume missing rows carry zero monetary value just to make reconciliations balance. You may need **per-segment manifests**, authoritative source amount totals, or expected-key diffs to assess exposure.

## 9. A Decision Right Today Can Be Wrong Tomorrow

Readiness must be time-bound:

- **Snapshot ID**: exact data slice evaluated.
- **`as_of`**: cutoff timestamp for source and metrics.
- **Policy version**: contract and thresholds effective at that time.
- **`valid_until`**: expiration of the assessment; a near-real-time dashboard cannot rely indefinitely on yesterday's decision.
- **Source/watermark**: how late-arriving events are tracked.
- **Publication version**: which edition consumers actually read.

A `READY` decision at 09:00 for snapshot D does not authorize snapshot D+1 at 09:00 the next day. Mutating data inside an old `snapshot_id` without versioning breaks decision reproducibility.

### 9.1. Commonly Confused Situations

| Situation | Appropriate Conclusion |
|---|---|
| Job succeeded yet source window is still open | `UNKNOWN / NOT_FINAL` |
| Source window closed yet 50/50,000 rows missing | Per use case: `NOT_READY` or `READY_WITH_LIMITATIONS` |
| No manifest; counts derived from output table itself | `UNKNOWN`, does not prove coverage |
| High score yet one source partition never arrived | `NOT_READY` if shortfall is known; `UNKNOWN` if evidence is missing |
| Consumer lacks access permission | `NOT_READY` |
| Rule genuinely does not apply to this dataset type | `NOT_APPLICABLE` per approved policy version |
| Hard rule failure discovered after publication | Recall/mark untrusted, set `NOT_READY`, trigger incident |

Define **reassessment triggers** for source backfills, schema changes, newly detected duplicates, security incidents, or policy updates.

## 10. Data Contract for a Reproducible Readiness Evaluator

Each evaluation should persist:

```text
evaluation_id, run_id
dataset_id, source_snapshot_id
consumer_use_case, consumer_owner
policy_version, rule_versions
as_of, evaluated_at, valid_until
source_manifest_id, source_watermark
expected_rows, observed_rows
accepted_rows, quarantined_rows, published_rows
duplicate_excess_rows, invalid_key_rows
p95_publication_latency_ms
observed_source_amount_minor, published_amount_minor
window_closed, manifest_verified, evidence_verified
schema_compatible, lineage_verified, access_approved
readiness_status, failure_reasons, unknown_reasons
limitations, limitation_owner, approval_ref, expiry_at
publication_version, incident_id, supersedes_evaluation_id
```

**Not every consumer needs every single field**, yet any omitted field must be justified in the contract. For example, ML feature services also track feature leakage, train/serve consistency, and point-in-time validity; financial reports require currency, rounding rules, balance reconciliation, and vouchers.

### 10.1. Readiness Reporting Key

Never store a single `dataset.ready=true` column for all systems to consume indiscriminately. At minimum, an evaluation identifier must distinguish:

\[
(\text{dataset},\text{snapshot},\text{consumer},
 \text{policy version},\text{evaluation run})
\]

If a consumer operates across multiple regions or security tiers, **scope** must also belong to the key. Decisions can change under a new policy; preserve both **old and new records** without overwriting the audit trail.

## 11. PostgreSQL: Readiness Observation and Policy Tables

Examples use **PostgreSQL 15+**. Thresholds are **illustrative for this lesson**, not a substitute for organizational risk validation and sign-off. Store monetary amounts as integer **minor units** only when source and fact share the same currency, key set, and semantic definition; multiple currencies must be grouped by currency or use an approved conversion rule.

### 11.1. Policy per Dataset and Purpose

```sql
CREATE TABLE dq_readiness_policy (
    dataset_id TEXT NOT NULL,
    use_case TEXT NOT NULL,
    policy_version TEXT NOT NULL,
    min_source_coverage NUMERIC(8,6) NOT NULL,
    max_p95_latency_ms BIGINT NOT NULL,
    require_amount_reconciliation BOOLEAN NOT NULL,
    allow_incomplete_with_disclosure BOOLEAN NOT NULL,
    approved_by TEXT NOT NULL,
    approved_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (dataset_id, use_case, policy_version),
    CHECK (min_source_coverage > 0
           AND min_source_coverage <= 1),
    CHECK (max_p95_latency_ms >= 0),
    CHECK (BTRIM(approved_by) <> '')
);

INSERT INTO dq_readiness_policy (
    dataset_id, use_case, policy_version,
    min_source_coverage, max_p95_latency_ms,
    require_amount_reconciliation,
    allow_incomplete_with_disclosure,
    approved_by, approved_at
)
VALUES
    ('order_settlement_fact', 'FINANCE_SETTLEMENT', 'fin-v1',
     1.000000, 300000, TRUE, FALSE,
     'finance-data-owner', '2026-12-01T00:00:00Z'),
    ('order_settlement_fact', 'OPS_DASHBOARD', 'ops-v1',
     0.995000, 900000, TRUE, TRUE,
     'operations-data-owner', '2026-12-01T00:00:00Z');
```

This policy **does not yet model every constraint** such as allowed roles, privacy classification, minimum accuracy sample sizes, or absolute settlement deadlines. Those gates can reside in auxiliary rule/policy tables and must be checked before publication. For focus, the example retains several pre-verified boolean fields.

### 11.2. Snapshot Observation

```sql
CREATE TABLE dq_readiness_observation (
    run_id TEXT NOT NULL PRIMARY KEY,
    dataset_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    assessed_as_of TIMESTAMPTZ NOT NULL,
    expected_source_rows BIGINT,
    observed_source_rows BIGINT,
    accepted_rows BIGINT,
    quarantined_rows BIGINT,
    published_rows BIGINT,
    duplicate_excess_rows BIGINT,
    invalid_business_key_rows BIGINT,
    p95_publication_latency_ms BIGINT,
    observed_source_amount_minor BIGINT,
    published_amount_minor BIGINT,
    window_closed BOOLEAN,
    source_manifest_verified BOOLEAN,
    evidence_verified BOOLEAN,
    schema_compatible BOOLEAN,
    lineage_verified BOOLEAN,
    access_approved BOOLEAN,
    evidence_ref TEXT,
    CHECK (expected_source_rows IS NULL
           OR expected_source_rows >= 0),
    CHECK (observed_source_rows IS NULL
           OR observed_source_rows >= 0),
    CHECK (accepted_rows IS NULL OR accepted_rows >= 0),
    CHECK (quarantined_rows IS NULL
           OR quarantined_rows >= 0),
    CHECK (published_rows IS NULL OR published_rows >= 0),
    CHECK (duplicate_excess_rows IS NULL
           OR duplicate_excess_rows >= 0),
    CHECK (invalid_business_key_rows IS NULL
           OR invalid_business_key_rows >= 0),
    CHECK (p95_publication_latency_ms IS NULL
           OR p95_publication_latency_ms >= 0)
);
```

Observation fields **permit `NULL`** to represent missing evidence. They must **never be coerced with `COALESCE(...,0)`** when deciding readiness: "duplicates not checked yet" differs from "checked and zero duplicates found."

In production, add `source_manifest_id`, currency, `policy approvals`, partition checks, raw/accepted/fact lineage, event timestamps, and per-consumer permissions. Never let an ETL job set `BOOLEAN access_approved=TRUE` without **real scope-verified authorization evidence**.

### 11.3. Sample Input Data

```sql
INSERT INTO dq_readiness_observation (
    run_id, dataset_id, source_snapshot_id,
    assessed_as_of,
    expected_source_rows, observed_source_rows,
    accepted_rows, quarantined_rows, published_rows,
    duplicate_excess_rows, invalid_business_key_rows,
    p95_publication_latency_ms,
    observed_source_amount_minor, published_amount_minor,
    window_closed, source_manifest_verified,
    evidence_verified, schema_compatible,
    lineage_verified, access_approved, evidence_ref
)
VALUES (
    'run-demo-D',
    'order_settlement_fact', 'snap-D-v3',
    '2026-12-10T09:00:00Z',
    50000, 49950,
    49950, 0, 49950,
    0, 0,
    480000,
    1250000000, 1250000000,
    TRUE, TRUE, TRUE, TRUE, TRUE, TRUE,
    'manifest-and-reconciliation-demo'
);
```

**The 1,250,000,000 minor units total covers only the 49,950 observed and published rows.** Do not infer the total amount of the 50 unarrived rows; the source may need an **expected total amount table** for additional settlement reconciliation.

## 12. SQL: Separating Passed Checks, Known Failures, and Unknowns

Before collapsing into a single status, compute each condition independently. `$1` is `run_id`.

```sql
SELECT
    run_id,
    dataset_id,
    source_snapshot_id,
    expected_source_rows,
    observed_source_rows,
    CASE
        WHEN expected_source_rows > 0
         AND observed_source_rows IS NOT NULL
        THEN observed_source_rows::NUMERIC
             / expected_source_rows
        ELSE NULL
    END AS source_coverage_ratio,

    CASE
        WHEN observed_source_rows IS NULL
          OR accepted_rows IS NULL
          OR quarantined_rows IS NULL THEN NULL
        ELSE observed_source_rows
             = accepted_rows + quarantined_rows
    END AS source_to_classified_reconciled,

    CASE
        WHEN accepted_rows IS NULL
          OR published_rows IS NULL THEN NULL
        ELSE accepted_rows = published_rows
    END AS accepted_to_fact_reconciled,

    CASE
        WHEN observed_source_amount_minor IS NULL
          OR published_amount_minor IS NULL THEN NULL
        ELSE observed_source_amount_minor
             = published_amount_minor
    END AS observed_amount_reconciled,

    window_closed, source_manifest_verified,
    evidence_verified, schema_compatible,
    lineage_verified, access_approved
FROM dq_readiness_observation
WHERE run_id = $1;
```

A `NULL` reconciliation flag means **inconclusive**, not false or true. Take counts from the exact same snapshot and **enforce unit consistency**; never compare order counts against line-item counts. Equal aggregate amounts can also hide one order over-stated and another under-stated by the same amount: for payments, perform **per-key and per-balance reconciliation**, not just grand totals.

### 12.1. Reconcile Both Directions and Key Sets

For example, accepted and fact may both have 49,950 rows while **one order key was dropped and another was duplicated**, leaving the counts equal. Alongside counts, check:

- `accepted EXCEPT fact` (dropped keys).
- `fact EXCEPT accepted` (extra keys).
- Key uniqueness in both tables.
- Monetary values/currency/units for the **same key**, preventing offsetting errors.
- Whether quarantined rows have valid reasons and are reconciled against the manifest.

The SQL below illustrates **readiness logic**, assuming those key/payload checks have already surfaced into `duplicate_excess_rows` and `invalid_business_key_rows` with genuinely verified evidence. Without those prerequisites, never emit `READY`.

## 13. SQL: Controlled Readiness Evaluation per Consumer

This query **does not rely on a quality score alone**. It separates **known violations**, **missing evidence**, and **permitted limitations**. `$1 = run_id`.

```sql
WITH measured AS (
    SELECT
        r.run_id,
        r.dataset_id,
        r.source_snapshot_id,
        r.assessed_as_of,
        p.use_case,
        p.policy_version,
        p.min_source_coverage,
        p.max_p95_latency_ms,
        p.require_amount_reconciliation,
        p.allow_incomplete_with_disclosure,
        r.expected_source_rows,
        r.observed_source_rows,
        r.accepted_rows,
        r.quarantined_rows,
        r.published_rows,
        r.duplicate_excess_rows,
        r.invalid_business_key_rows,
        r.p95_publication_latency_ms,
        r.observed_source_amount_minor,
        r.published_amount_minor,
        r.window_closed,
        r.source_manifest_verified,
        r.evidence_verified,
        r.schema_compatible,
        r.lineage_verified,
        r.access_approved,
        r.evidence_ref,
        CASE
            WHEN r.expected_source_rows > 0
             AND r.observed_source_rows IS NOT NULL
            THEN r.observed_source_rows::NUMERIC
                 / r.expected_source_rows
            ELSE NULL
        END AS coverage_ratio
    FROM dq_readiness_observation AS r
    JOIN dq_readiness_policy AS p
      ON p.dataset_id = r.dataset_id
    WHERE r.run_id = $1
),
checks AS (
    SELECT
        m.*,
        -- Known VIOLATIONS: sufficient grounds to block usage.
        (
            access_approved IS FALSE
            OR schema_compatible IS FALSE
            OR lineage_verified IS FALSE
            OR duplicate_excess_rows > 0
            OR invalid_business_key_rows > 0
            OR (
                observed_source_rows IS NOT NULL
                AND expected_source_rows IS NOT NULL
                AND observed_source_rows > expected_source_rows
            )
            OR (
                observed_source_rows IS NOT NULL
                AND accepted_rows IS NOT NULL
                AND quarantined_rows IS NOT NULL
                AND observed_source_rows
                    <> accepted_rows + quarantined_rows
            )
            OR (
                accepted_rows IS NOT NULL
                AND published_rows IS NOT NULL
                AND accepted_rows <> published_rows
            )
            OR (
                require_amount_reconciliation
                AND observed_source_amount_minor IS NOT NULL
                AND published_amount_minor IS NOT NULL
                AND observed_source_amount_minor
                    <> published_amount_minor
            )
            OR (
                coverage_ratio IS NOT NULL
                AND coverage_ratio < min_source_coverage
            )
            OR (
                p95_publication_latency_ms IS NOT NULL
                AND p95_publication_latency_ms > max_p95_latency_ms
            )
        ) IS TRUE AS known_failure,

        -- UNKNOWN: missing evidence or unfinalized window;
        -- never treat NULL as 0 errors.
        (
            window_closed IS DISTINCT FROM TRUE
            OR source_manifest_verified IS DISTINCT FROM TRUE
            OR evidence_verified IS DISTINCT FROM TRUE
            OR schema_compatible IS NULL
            OR lineage_verified IS NULL
            OR access_approved IS NULL
            OR evidence_ref IS NULL
            OR BTRIM(evidence_ref) = ''
            OR expected_source_rows IS NULL
            OR expected_source_rows <= 0
            OR observed_source_rows IS NULL
            OR accepted_rows IS NULL
            OR quarantined_rows IS NULL
            OR published_rows IS NULL
            OR duplicate_excess_rows IS NULL
            OR invalid_business_key_rows IS NULL
            OR p95_publication_latency_ms IS NULL
            OR (
                require_amount_reconciliation
                AND (
                    observed_source_amount_minor IS NULL
                    OR published_amount_minor IS NULL
                )
            )
        ) IS TRUE AS missing_evidence
    FROM measured AS m
),
classified AS (
    SELECT
        *,
        CASE
            WHEN known_failure THEN 'NOT_READY'
            WHEN missing_evidence THEN 'UNKNOWN'
            WHEN coverage_ratio < 1
             AND allow_incomplete_with_disclosure
                THEN 'READY_WITH_LIMITATIONS'
            WHEN coverage_ratio < 1
                THEN 'NOT_READY'
            ELSE 'READY'
        END AS readiness_status
    FROM checks
)
SELECT
    run_id, dataset_id, source_snapshot_id,
    use_case, policy_version,
    ROUND(coverage_ratio, 6) AS source_coverage_ratio,
    p95_publication_latency_ms,
    known_failure, missing_evidence,
    readiness_status,
    CASE
        WHEN readiness_status = 'READY_WITH_LIMITATIONS'
        THEN expected_source_rows - observed_source_rows
        ELSE 0
    END AS disclosed_missing_source_rows
FROM classified
ORDER BY use_case, policy_version;
```

**Expected output for `run-demo-D`:**

| `use_case` | `source_coverage_ratio` | p95 (ms) | `readiness_status` |
|---|---:|---:|---|
| `FINANCE_SETTLEMENT` | 0.999000 | 480000 | **NOT_READY** |
| `OPS_DASHBOARD` | 0.999000 | 480000 | **READY_WITH_LIMITATIONS** |

Rationale:

- Finance: coverage is below `1.000000` and p95 exceeds `300000 ms`.
- Operations: coverage `0.999≥0.995`, p95 `480000≤900000`, no other hard failures, and policy has `allow_incomplete_with_disclosure=TRUE`; **50 missing rows** must be disclosed.

### 13.1. Why Does the SQL Use `IS TRUE`?

In SQL three-valued logic, comparisons with `NULL` can yield **UNKNOWN**. `(dup_count > 0 OR bad_key > 0)` when one side is NULL may not evaluate to `FALSE`. Wrapping with `(...) IS TRUE` ensures `known_failure` captures only **confirmed violations**, while `missing_evidence` checks **`NULL`s separately**, preventing missing data from slipping through.

**Do not stop at two final booleans.** Production must record **each failure reason** (`COVERAGE_BELOW_POLICY`, `LATENCY_EXCEEDED`, `DUPLICATE_KEY`...) and each unknown reason so operators can fix the exact issue. A single status orchestrates gates but **does not provide enough explanation**.

### 13.2. This Is Assessment, Not Publication Execution

The query returns a readiness recommendation at `as_of`. By itself, it does not:

- Grant or revoke user permissions.
- Verify that a banner/expiry/owner is attached for `READY_WITH_LIMITATIONS`.
- Ensure a commit does not consume a snapshot mutated concurrently.
- Compute accuracy across a verified validation sample.
- Publish the fact table or send notifications.

An **execution gate** is required to verify the signed decision, evidence, and policy version, re-check before publish, write an audit record, and release only permitted data versions.

### 13.3. Avoiding Joining the Wrong Policy Version

The SQL example `JOIN`s all policies for a dataset to **illustrate multiple consumers**. In production, a policy may have multiple versions. The executor must select **only the approved policy effective for that exact consumer/use case at `as_of`**, never choosing the most lenient threshold or picking an arbitrary version from the result set.

## 14. Quality Gates and "Conditional Use" Must Have Expiration

### 14.1. When Is Provisional Release Allowed?

A dataset below 100% coverage is **not automatically cleared for release** merely because a min-coverage threshold is lower. Both a **purpose contract** and disclosure controls are required:

```text
readiness = READY_WITH_LIMITATIONS
dataset = order_settlement_fact
snapshot = snap-D-v3
consumer = OPS_DASHBOARD
source_coverage = 99.9%
known_missing_rows = 50
valid_from = 2026-12-10T09:00:00Z
valid_until = 2026-12-10T10:00:00Z
limitation_owner = operations-data-owner
display_notice = "Provisional figures, 50 orders missing per manifest."
forbidden_use = "Settlement, payouts, statutory reporting."
reassessment_trigger = "All 50 orders backfilled or 10:00 expiry reached."
```

Timestamps here are illustrative. If expiration is reached while data is still missing, **downgrade to UNKNOWN/EXPIRED or NOT_READY per policy** rather than leaving `READY_WITH_LIMITATIONS` active indefinitely.

### 14.2. Never Publish in Unverifiable Zones

A snapshot with `expected_rows=NULL` cannot report source coverage. Never compute `observed/observed=100%` and mark it READY. The right outcome is **UNKNOWN / EVIDENCE_MISSING**, requiring the source to supply a manifest or an approved alternative completeness criterion.

If a dataset has zero records due to **genuinely zero business activity**, that differs from a **missing partition**. It requires *expected zero* evidence and an appropriate `NOT_APPLICABLE/EMPTY_VALID` policy; the SQL in Section 13 intentionally requires `expected_source_rows>0` because it does not automatically handle legitimate empty snapshots.

## 15. Java 17+: Readiness Evaluator Without Relying on a Composite Score

The Java example uses `record` and `BigDecimal` to compute coverage, inspect each violation, and separate **failure** from **unknown**. Source/manifest systems must already have independently verified the flags; this code does not replace evidence verification.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class DatasetReadinessGate {
    public enum State {
        READY, READY_WITH_LIMITATIONS, NOT_READY, UNKNOWN
    }

    public record Policy(
        String useCase,
        BigDecimal minCoverage,
        long maxP95LatencyMs,
        boolean requireAmountReconciliation,
        boolean allowIncompleteWithDisclosure
    ) {
        public Policy {
            Objects.requireNonNull(useCase);
            Objects.requireNonNull(minCoverage);
            if (useCase.isBlank()
                    || minCoverage.compareTo(BigDecimal.ZERO) <= 0
                    || minCoverage.compareTo(BigDecimal.ONE) > 0
                    || maxP95LatencyMs < 0)
                throw new IllegalArgumentException("Invalid policy");
        }
    }

    public record Snapshot(
        String snapshotId,
        Long expectedRows,
        Long observedRows,
        Long acceptedRows,
        Long quarantinedRows,
        Long publishedRows,
        Long duplicateExcessRows,
        Long invalidBusinessKeyRows,
        Long p95LatencyMs,
        Long observedAmountMinor,
        Long publishedAmountMinor,
        Boolean windowClosed,
        Boolean manifestVerified,
        Boolean evidenceVerified,
        Boolean schemaCompatible,
        Boolean lineageVerified,
        Boolean accessApproved,
        String evidenceRef
    ) {}

    public record Decision(
        State state,
        BigDecimal coverage,
        List<String> failures,
        List<String> unknowns,
        List<String> limitations
    ) {}

    private static void unknownIfMissing(
            String name, Object x, List<String> unknowns) {
        if (x == null) unknowns.add(name + "_UNKNOWN");
    }

    private static boolean isFalse(Boolean x) {
        return Boolean.FALSE.equals(x);
    }

    private static boolean isNotTrue(Boolean x) {
        return !Boolean.TRUE.equals(x);
    }

    private static void nonNegative(
            String name, Long x, List<String> failures) {
        if (x != null && x < 0)
            failures.add(name + "_NEGATIVE");
    }

    public static Decision assess(Policy policy, Snapshot s) {
        Objects.requireNonNull(policy);
        Objects.requireNonNull(s);

        List<String> failures = new ArrayList<>();
        List<String> unknowns = new ArrayList<>();
        List<String> limitations = new ArrayList<>();

        unknownIfMissing("SNAPSHOT", s.snapshotId(), unknowns);
        unknownIfMissing("EXPECTED", s.expectedRows(), unknowns);
        unknownIfMissing("OBSERVED", s.observedRows(), unknowns);
        unknownIfMissing("ACCEPTED", s.acceptedRows(), unknowns);
        unknownIfMissing("QUARANTINE", s.quarantinedRows(), unknowns);
        unknownIfMissing("PUBLISHED", s.publishedRows(), unknowns);
        unknownIfMissing("DUPLICATES", s.duplicateExcessRows(), unknowns);
        unknownIfMissing("BAD_KEYS", s.invalidBusinessKeyRows(), unknowns);
        unknownIfMissing("LATENCY", s.p95LatencyMs(), unknowns);
        unknownIfMissing("SCHEMA", s.schemaCompatible(), unknowns);
        unknownIfMissing("LINEAGE", s.lineageVerified(), unknowns);
        unknownIfMissing("ACCESS", s.accessApproved(), unknowns);

        if (s.snapshotId() != null && s.snapshotId().isBlank())
            unknowns.add("SNAPSHOT_EMPTY");
        if (isNotTrue(s.windowClosed()))
            unknowns.add("WINDOW_NOT_FINAL");
        if (isNotTrue(s.manifestVerified()))
            unknowns.add("MANIFEST_NOT_VERIFIED");
        if (isNotTrue(s.evidenceVerified()))
            unknowns.add("EVIDENCE_NOT_VERIFIED");
        if (s.evidenceRef() == null || s.evidenceRef().isBlank())
            unknowns.add("EVIDENCE_REF_MISSING");

        if (isFalse(s.accessApproved()))
            failures.add("ACCESS_DENIED");
        if (isFalse(s.schemaCompatible()))
            failures.add("SCHEMA_INCOMPATIBLE");
        if (isFalse(s.lineageVerified()))
            failures.add("LINEAGE_FAILED");

        nonNegative("EXPECTED", s.expectedRows(), failures);
        nonNegative("OBSERVED", s.observedRows(), failures);
        nonNegative("ACCEPTED", s.acceptedRows(), failures);
        nonNegative("QUARANTINE", s.quarantinedRows(), failures);
        nonNegative("PUBLISHED", s.publishedRows(), failures);
        nonNegative("DUPLICATES", s.duplicateExcessRows(), failures);
        nonNegative("BAD_KEYS", s.invalidBusinessKeyRows(), failures);
        nonNegative("LATENCY", s.p95LatencyMs(), failures);

        if (s.duplicateExcessRows() != null
                && s.duplicateExcessRows() > 0)
            failures.add("DUPLICATE_SOURCE_KEY");
        if (s.invalidBusinessKeyRows() != null
                && s.invalidBusinessKeyRows() > 0)
            failures.add("INVALID_BUSINESS_KEY");

        BigDecimal coverage = null;
        if (s.expectedRows() != null && s.expectedRows() == 0) {
            unknowns.add("EXPECTED_ZERO_NEEDS_SPECIAL_POLICY");
        }
        if (s.expectedRows() != null && s.expectedRows() > 0
                && s.observedRows() != null
                && s.observedRows() >= 0) {
            coverage = BigDecimal.valueOf(s.observedRows())
                .divide(
                    BigDecimal.valueOf(s.expectedRows()),
                    12, RoundingMode.HALF_UP
                );
            if (coverage.compareTo(BigDecimal.ONE) > 0)
                failures.add("OBSERVED_EXCEEDS_EXPECTED");
            if (coverage.compareTo(policy.minCoverage()) < 0)
                failures.add("SOURCE_COVERAGE_BELOW_POLICY");
        }

        if (s.observedRows() != null
                && s.acceptedRows() != null
                && s.quarantinedRows() != null
                && s.observedRows() >= 0
                && s.acceptedRows() >= 0
                && s.quarantinedRows() >= 0) {
            // Use BigDecimal to avoid overflow on long addition.
            BigDecimal classified =
                BigDecimal.valueOf(s.acceptedRows())
                .add(BigDecimal.valueOf(s.quarantinedRows()));
            if (classified.compareTo(
                    BigDecimal.valueOf(s.observedRows())) != 0)
                failures.add("SOURCE_TO_CLASSIFIED_MISMATCH");
        }

        if (s.acceptedRows() != null
                && s.publishedRows() != null
                && !s.acceptedRows().equals(s.publishedRows()))
            failures.add("ACCEPTED_TO_FACT_MISMATCH");

        if (policy.requireAmountReconciliation()) {
            unknownIfMissing(
                "SOURCE_AMOUNT", s.observedAmountMinor(), unknowns
            );
            unknownIfMissing(
                "FACT_AMOUNT", s.publishedAmountMinor(), unknowns
            );
            if (s.observedAmountMinor() != null
                    && s.publishedAmountMinor() != null
                    && !s.observedAmountMinor().equals(
                        s.publishedAmountMinor()))
                failures.add("AMOUNT_RECONCILIATION_MISMATCH");
        }

        if (s.p95LatencyMs() != null
                && s.p95LatencyMs() > policy.maxP95LatencyMs())
            failures.add("LATENCY_EXCEEDED");

        if (coverage != null && coverage.compareTo(BigDecimal.ONE) < 0) {
            if (policy.allowIncompleteWithDisclosure())
                limitations.add(
                    "PARTIAL_SOURCE_COVERAGE_REQUIRES_DISCLOSURE"
                );
            else
                failures.add("INCOMPLETE_SOURCE_NOT_PERMITTED");
        }

        // Known violations take precedence over missing evidence,
        // while keeping both reason sets for operations to resolve.
        State state;
        if (!failures.isEmpty())
            state = State.NOT_READY;
        else if (!unknowns.isEmpty())
            state = State.UNKNOWN;
        else if (!limitations.isEmpty())
            state = State.READY_WITH_LIMITATIONS;
        else
            state = State.READY;

        return new Decision(
            state, coverage,
            List.copyOf(failures),
            List.copyOf(unknowns),
            List.copyOf(limitations)
        );
    }

    public static void main(String[] args) {
        Snapshot data = new Snapshot(
            "snap-D-v3",
            50000L, 49950L,
            49950L, 0L, 49950L,
            0L, 0L,
            480000L,
            1250000000L, 1250000000L,
            true, true, true, true, true, true,
            "manifest-and-reconciliation-demo"
        );

        Policy finance = new Policy(
            "FINANCE_SETTLEMENT",
            new BigDecimal("1.000000"),
            300000L, true, false
        );
        Policy ops = new Policy(
            "OPS_DASHBOARD",
            new BigDecimal("0.995000"),
            900000L, true, true
        );

        System.out.println(assess(finance, data).state());
        // NOT_READY
        System.out.println(assess(ops, data).state());
        // READY_WITH_LIMITATIONS

        Decision opsDecision = assess(ops, data);
        System.out.println(opsDecision.coverage());
        // 0.999000000000
        System.out.println(opsDecision.limitations());
        // [PARTIAL_SOURCE_COVERAGE_REQUIRES_DISCLOSURE]
    }
}
```

### 15.1. What This Code Deliberately Does Not Do

- **Does not self-certify metadata:** `Boolean.TRUE` for `manifestVerified`, `accessApproved`, or `lineageVerified` must come from real verification services scoped accurately.
- **Does not confirm conditional release execution:** `READY_WITH_LIMITATIONS` is an **evaluator recommendation**; the executor still needs to verify banners, owners, expiration, approvals, and consumer contracts.
- **Does not fabricate p95:** the p95 input is assumed to be correctly computed over the event set; never average batch p95s.
- **Does not compare money across currencies:** the two minor-unit totals are assumed to share currency, grain, and key sets.
- **Does not mutate facts or permissions:** output is solely an assessment; updates require transactions, auditing, idempotency, and policy re-evaluation.
- **Does not use a health score:** because a composite score cannot replace mandatory use-case requirements.

### 15.2. Testing Failure and Unknown Behavior

Include these test vectors during implementation:

| Input Variation | Expected Result |
|---|---|
| `observedRows=NULL`, all other gates pass | `UNKNOWN`, never assume 0 missing rows |
| `windowClosed=false`, no hard failure | `UNKNOWN`, snapshot not final |
| `duplicateExcessRows=1` | `NOT_READY` for both use cases |
| `accessApproved=false` | `NOT_READY` regardless of score/snapshot |
| `p95LatencyMs=960000` | `NOT_READY` for Finance and Operations (exceeds both SLAs) |
| `expectedRows=0` | `UNKNOWN`, requires a policy for legitimate empty snapshots |
| `acceptedRows=49949`, observed=49950, quarantine=0 | `NOT_READY`, row loss during classification |
| `publishedAmountMinor≠observedAmountMinor` | `NOT_READY` when reconciliation is required |
| `observedRows=50000`, all other gates pass | Finance remains `NOT_READY` if p95 is 8 min; Ops can be `READY` |

These tests verify **decision logic only**, not source data correctness. Academic STEP 6 performs broader checks; this implementation step has not yet executed that Content QA cycle.

## 16. Assessing Readiness Across a Multi-Stage Pipeline

A pipeline from source to consumer may contain:

```text
SOURCE
  ├─ source event IDs / expected manifest
  ▼
INGESTION
  ├─ unique + schema + watermark
  ▼
RAW
  ├─ profiling + completeness / validity
  ▼
ACCEPTED ─── quarantine (with owner and replay plan)
  ├─ key/value reconciliation
  ▼
CURATED FACT
  ├─ consistency / accuracy / semantic checks
  ▼
PUBLISHED SNAPSHOT
  ├─ rights, lineage, deadline, approval, expiry
  ▼
CONSUMER DECISION
  └─ READY / WITH_LIMITATIONS / NOT_READY / UNKNOWN
```

**Never treat `PASS` at one layer as `PASS` for the entire chain.** For example:

- Raw parsing succeeds, yet accepted→fact introduces duplicate transactions via a JOIN.
- Fact is duplicate-free, yet a source partition is missing.
- Table has all rows, yet currency conversion is wrong or vouchers are unverified.
- Data is clean, yet the consumer lacks access rights or receives it past the deadline.

### 16.1. DQ Readiness and ML Feature Readiness

In ML systems, gates may additionally include:

- Train/serve schema consistency.
- Feature freshness relative to decision time.
- Future data leakage and incorrect ID mapping.
- Distribution drift per segment and fairness/bias within approved bounds.
- Label leakage and reproducibility of training/evaluation sets.

Not every feature drift makes **data unready**; distinguish drift requiring monitoring from mandatory violations, and evaluate against **intended use**.

### 16.2. Dashboards Are Not Unlimited Exceptions

Even exploratory dashboards require:

- Minimum count/source evidence.
- No unauthorized data or known identity corruption.
- Clearly displayed limitations and provisional status.
- Controls preventing export of "official settlement" reports from provisional views.
- Updating or taking down stale snapshots when backfills arrive or errors are detected.

`READY_WITH_LIMITATIONS` **is not a shortcut to bypass all DQ gates**.

## 17. Denominators, Uncertainty, and Accepted Risk

### 17.1. Row-Count Coverage May Not Be Enough

For instance, 50/50,000 missing rows is only 0.1%, yet:

- All 50 rows might belong to **one critical merchant**.
- The highest-value orders might be the ones missing.
- A legally significant refund category might be absent.
- One tenant/region might vanish completely while aggregate coverage stays high.

Measure **segment coverage**, currency/account completeness, business-key set differences, and monetary exposure via authoritative sources. When expected key lists exist, **key-level reconciliation** is stronger than count ratios.

### 17.2. Sample-Based Accuracy Must Carry Confidence Info

If a manual sample shows `98/100` correct values, 98% normalized accuracy does not prove the entire population is 98% accurate. A convenience sample of easy-to-verify rows can produce an **artificially high accuracy score**; record:

- Sampling methodology and full scope.
- Sample size and coverage across transaction types.
- Authoritative "golden truth" source and independent verifier.
- Uncertainty intervals matching the sampling design, when applicable.
- Verification timestamp and applicability to the current snapshot.

Without labels/validation, the state should be **UNVERIFIED_EVIDENCE/UNKNOWN**, never `accuracy=1`.

### 17.3. Latency Covers Distinct Metrics

- `publication_latency`: from source event validity until consumer visibility.
- `ingestion_lag`: from source event creation until raw landing.
- `data_age`: at decision time, how old the freshest record is.
- `deadline_miss`: whether an absolute cutoff was missed.
- `allowed_lateness`: grace window for late arrivals in a period.

Never substitute `p95 ingestion_lag` for `p95 publication_latency` when consumers depend on the end of the pipeline. Normalize all timestamps/clocks and define rules for missing timestamps.

## 18. Monitoring Readiness and Managing Policy Changes

### 18.1. Metrics to Track

| Metric | Meaning | Investigation Signal |
|---|---|---|
| `ready_count` | Number of READY evaluations | Aggregate only within matching scope and version |
| `conditional_count` | Number of READY_WITH_LIMITATIONS | Limitations should not persist indefinitely |
| `not_ready_count` | Number of evaluations with hard failures | Pinpoint source/rule/consumer |
| `unknown_count` | Number missing evidence or unmeasured | Must never drop out of the denominator |
| `readiness_coverage` | Evaluations with complete evidence / expected evaluations | Detects missing checks |
| `source_coverage_ratio` | Observed unique / expected | Detects missing source rows |
| `reconciliation_mismatch_rows` | Cross-layer mismatched keys/rows | Catches equal counts with wrong keys |
| `amount_mismatch_minor` | Monetary delta within same currency/set | Assesses financial impact |
| `duplicate_excess_rows` | Excess rows from duplicate keys | Must not be masked by health scores |
| `critical_gate_failure_count` | Number of violated mandatory gates | Track per policy |
| `expired_conditional_count` | Expired provisional releases | Enforces restatement |
| `rollback/restate_count` | Recalls/restatements triggered | Process stability indicator |
| `approval_latency` | Time waiting for human approval | Ability to meet deadlines |
| `consumer_incident_count` | Incidents after consuming released data | Evaluates real-world gate effectiveness |

Never report only `READY/(READY+NOT_READY)` by excluding `UNKNOWN`: the system would appear healthier whenever **checks fail to run**. The denominator must be **expected evaluations per schedule/manifest**.

### 18.2. When Policies Change

Suppose Finance relaxes coverage from 100% to 99.9% after an incident. Never mutate the old policy in the database and claim historical snapshots "were READY all along."

Proper steps:

1. Freeze the snapshot/evidence.
2. Approve a **new `policy_version`**, effective time, and scope.
3. Run **shadow evaluations** for both policies on the same data.
4. Compare `READY/NOT_READY/UNKNOWN`, reason codes, and consumer impact.
5. Inspect high-risk scenarios (missing amounts, tenants, merchants, deadlines).
6. Run canary/limited trials where appropriate.
7. Switch policies with an audit trail rather than overwriting historical decisions.
8. Monitor incidents and rollback capability.
9. Restate historical reports only with owner approval.
10. Preserve evidence for both the original and superseding decisions.

**The goal is not to inflate `ready_count` by relaxing thresholds**; it is to reduce the risk of unfit data being misused.

## 19. Incident Handling and Recovery After a Block

When a snapshot is `NOT_READY`:

1. **Identify impacted consumers:** Finance, Ops, or both? Has anyone consumed the data yet?
2. **Freeze evidence:** run ID, snapshot, manifest, as-of, policy, reasons, and affected row/money counts.
3. **Block high-risk consumers** or recall published editions per policy.
4. **Isolate root cause:** late source, duplicate, invalid key, faulty JOIN, schema, currency, access, or lineage.
5. **Fix at the authoritative layer:** never doctor raw rows or treat missing rows as zero.
6. **Idempotent replay:** backfills must not create duplicate events for the same key; resolve quarantine cleanly.
7. **Re-reconcile:** expected→observed→accepted/quarantine→fact, per key/amount/currency and deadline.
8. **Reassess readiness** on the new snapshot/version without overwriting old reports.
9. **Notify consumers** regarding previously consumed versions, report handling, and effective time of the new release.
10. **Add a regression rule** for the root cause and track incident closure.

If a prior edition was `READY_WITH_LIMITATIONS`, once backfilled completely it must mark the provisional edition **`SUPERSEDED`** and publish a **complete versioned edition**. Never let user charts change silently with no audit trail.

## 20. Common Pitfalls and How to Prevent Them

| Mistake | Consequence | Prevention |
|---|---|---|
| One quality score threshold for all consumers | Settlement equated with exploratory dashboards | Contracts/gates per use case |
| Using composite score to offset money/key bugs | Releases data causing financial loss or duplication | Independent hard gates |
| Treating job success as finalized data | Incomplete source batches get published | Manifests, watermarks, reconciliation |
| Equal source→fact counts deemed sufficient | Missing and extra keys can cancel out | Compare key sets and per-key values |
| Equal total amounts deemed certainly right | Offsetting discrepancies across different orders | Per-key/currency amount reconciliation |
| `NULL metric → 0` called a measured FAIL | Conflates missing evidence with real defects | Dedicated UNKNOWN and reason codes |
| `NULL metric → PASS` because "no error seen" | False confidence and mis-authorization | Mandatory evidence gate |
| Loosening policy right after seeing numbers | Goodhart's law: optimizing status over quality | Governance + versioning + approvals |
| Using unauthorized data with a high score | Rights/compliance breach | Access/purpose gate at L0 |
| Indefinite provisional usage | Flawed numbers keep propagating | TTL, banner, owner, reassessment |
| Looking at aggregate coverage, skipping partitions | Critical cohorts vanish undetected | Per-segment/key/amount coverage |
| Good p95 yet missing absolute deadline | Consumers miss operational cutoffs | Absolute deadline gate |
| 100% accuracy from a convenience sample | Misses errors in hard-to-check populations | Sound sampling, confidence, gold truth |
| Overwriting old run readiness after replay | Loses audit trail and hampers restatements | Snapshots/versions, supersede, restatement |
| Measuring only READY and forgetting UNKNOWN | Skipped checks make KPIs look better | Monitor assessment coverage itself |
| "Ready" without specifying which consumer | Uncontrolled usage scope | Key readiness by consumer/use case |

## 21. Worked Practice Exercises

### 21.1. Exercise A — One Snapshot, Two Decisions

Snapshot state:

```text
expected_source_rows  = 50000
observed_source_rows  = 49950
accepted_rows         = 49950
quarantined_rows      = 0
published_rows        = 49950
duplicate_excess      = 0
invalid_business_key  = 0
observed_amount_minor = published_amount_minor
p95_latency           = 8 minutes
manifest/final/schema/lineage/access = PASS
```

Policies:

- Finance: coverage=100%, p95≤5 minutes, provisional data disallowed.
- Ops: coverage≥99.5%, p95≤15 minutes, provisional data permitted with disclosure/owner/expiry.

**Tasks:**

1. Compute coverage and missing source rows.
2. Determine readiness for Finance and Ops.
3. Why do matching accepted→fact counts and money **not prove** Finance is ready?
4. What limitations must Ops display?
5. If all 50 missing rows belong to one critical merchant, what else must be checked?

**Answer A:**

1. `49950/50000=0.999=99.9%`; missing `50000−49950=50` rows.
2. Finance **NOT_READY**: coverage is under 100% and p95 8>5 minutes. Ops **READY_WITH_LIMITATIONS**, if the full disclosure process is followed.
3. Accepted→fact reconciles only the **49,950 observed rows**, giving no guarantee about the values or keys of the 50 missing rows.
4. Show snapshot/as-of, 99.9% coverage, 50 missing rows, provisional banner, owner, expiry, refresh plan, and prohibition on settlement use.
5. Per-merchant/segment coverage, expected keys, monetary exposure from an authoritative source, dashboard representativeness/bias, and whether affected cohorts should be BLOCKED.

### 21.2. Exercise B — Score 99.4 Yet One Hard Violation

Table `payment_fact` has health score **99.4/100**, matching source→fact counts, and good p95. Key-level checks uncover a source payment of **1,000,000 VND** recorded in fact as **100,000 VND**, while another payment is overstated by **900,000 VND**, making **grand totals still match**.

**Tasks:**

1. Can settlement proceed because both score and total amount look fine?
2. Which check must be added?
3. If the dataset was already published, how should you respond?

**Answer B:** **No.** Grand totals balance, yet **two per-key amounts are wrong**. Compare `(tenant, payment_id, currency, amount_minor)` by key set, checking uniqueness, temporal validity, and vouchers. Mark **NOT_READY**, block/recall impacted settlement consumers, investigate source and transform, run idempotent replay, restate with versioning, and notify consumers who used the wrong report.

### 21.3. Exercise C — Missing Metric Evidence and Denied Access

A dataset passes every threshold except `source_manifest_verified=NULL`; simultaneously, the consuming application has `access_approved=FALSE`.

**Tasks:**

1. What is the final status under `NOT_READY > UNKNOWN > READY`?
2. Which reasons must be retained?
3. Can dashboard access be granted temporarily because the score is very high?

**Answer C:** **NOT_READY** because **ACCESS_DENIED** is a confirmed hard failure. Also retain **MANIFEST_NOT_VERIFIED** as an independent unknown reason. Do not release to an unauthorized application; review and approve access first, then complete manifest/evidence verification before reassessing. **Never trade scores for permissions**.

### 21.4. Exercise D — Pipeline Closed Yet Missing Data

A batch has `expected=10,000`, `observed=9,900`, `window_closed=TRUE`. Someone proposes computing `nonnull_rate=100%` over received records and concluding completeness is 100%.

**Tasks:**

1. Which metric flaw occurred?
2. What is the source coverage?
3. Why is `window_closed=TRUE` insufficient?
4. If `expected_rows=NULL`, what should the status be without an approved alternative evidence source?

**Answer D:** Non-null rate on **received records** fails to measure missing records. Source coverage is `9900/10000=99%`. Window closed only indicates the processing window ended; the manifest still shows 100 missing records. If `expected_rows` is absent with no approved alternative contract, conclude **UNKNOWN/EVIDENCE_MISSING** rather than substituting observed counts for expected counts.

### 21.5. Exercise E — Designing the Provisional State

Ops is permitted to publish day D provisionally when source coverage ≥99.5%; the current snapshot is at 99.8% and all other hard gates pass. However, the system lacks a banner, `valid_until`, or assigned owner.

**Task:** Can consumers be shown `READY_WITH_LIMITATIONS` and treat it like READY? Design at least 6 missing fields/controls.

**Answer E:** **Conditional publication must not execute yet** even though the evaluator passes the numeric threshold. Require at least `consumer/use_case`, `snapshot/as_of`, limitation reason, missing count/share, provisional banner, owner, `approval_ref`, `valid_until`, excluded uses, reassessment trigger, recovery plan, audit/version, and consumer notification mechanism. Until those exist, the executor returns **BLOCK/UNKNOWN_PUBLICATION_GUARD** rather than treating it as READY.

### 21.6. Exercise F — Policy Change and Historical Traceability

Policy `finance-v1` mandates 100% coverage. After an incident, a team wants to lower it to 99.5% and relax latency from 5 to 15 minutes.

**Tasks:**

1. Can `finance-v1` be updated via direct `UPDATE` and applied to past reports?
2. Which risks must be evaluated beyond row missingness?
3. If the new policy is approved, how do you reproduce past decisions run under the old policy?

**Answer F:** Never overwrite the old version. Create `finance-v2` with clear owner/approver, scope, and effective time; run shadow evaluation on the same snapshots, comparing state transitions, per-source/merchant/currency coverage, monetary exposure, and statutory obligations. Retain all `finance-v1` observations and decisions, publish `v2` evaluations as new records carrying `supersedes` and approval metadata, and restate past data/reports only when authorized.

### 21.7. Exercise G — Data Backfilled Right After Publication

At 09:00, Ops published `READY_WITH_LIMITATIONS` with 49,950/50,000 rows. At 09:20, the source supplies the exact 50 missing rows; the pipeline ingests cleanly without duplicates, accepted=published=50,000, and amounts reconcile per key and currency. Recomputed period p95 remains 8 minutes.

**Tasks:**

1. Is Finance `READY` now?
2. Can Ops upgrade to `READY`?
3. What must happen to the 09:00 provisional release?

**Answer G:** Finance **remains NOT_READY** if its policy requires p95≤5 minutes for the same period and observed p95 is still 8 minutes (unless a different deadline/recomputation rule is approved). Ops **can become READY** once all other gates pass and data is finalized/reconciled. The 09:00 release must be marked **SUPERSEDED**, with a new publication version, restatement/notification, and audit entry; never erase the record that the 09:00 edition missed 50 rows.

## 22. Key Takeaways

**Assessing fitness for use instead of only optimizing scores** means moving from **a single average metric** to a **release decision grounded in purpose and evidence**. Always define **consumer/use case, source snapshot, grain, as_of, SLA, coverage requirements, key/money reconciliation, access permissions, risk thresholds, and policy version** before inspecting any score. Separate **NOT_READY from known violations**, **UNKNOWN from insufficient evidence**, **READY when every mandatory gate passes**, and **READY_WITH_LIMITATIONS when limits are approved, clearly disclosed, and time-bounded**. Never let high scores hide missing transactions, wrong amounts, duplicate keys, stale data, or unauthorized access; equally, never treat every minor gap as unacceptable across all consumers. Only a workflow backed by **manifests, lineage, auditing, ownership, expiration, monitoring, and replay/restatement** enables data to be used **for the right purpose, at the right time, and within accepted risk bounds**.
