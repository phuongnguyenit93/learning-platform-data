# Putting Data Quality Gates Into Risk-Based Operations

## Learning Objectives

After this lesson, learners will be able to:

1. Explain a **data quality gate** and distinguish between check outcomes, evidence status, recommended decisions, approvals, and actual publication.
2. Classify risk levels by **business impact, sensitivity, irreversibility, blast radius, and recovery time**, rather than equating risk with a single error percentage.
3. Design rule classes for **mandatory blocking (`HARD`)**, **approved error-budget allowance (`BUDGET`)**, and **observe-only (`MONITOR`)**, explicitly specifying approval authority, scope, and versioning.
4. Distinguish **`PASS`, `FAIL`, `PENDING`, `NOT_RUN`, `ERROR`, and `UNKNOWN`/`UNASSESSED`**, ensuring confirmed mandatory failures still block publication while missing evidence is never displayed as `PASS`.
5. Build a **risk-based decision table** with proper precedence across confirmed blockers, missing manifests/coverage, inconclusive rules, warnings, and approval prerequisites.
6. Write **PostgreSQL** managing source manifests, per-data-product policies, required rule sets, versioned evaluations, coverage reconciliation, and gate recommendations.
7. Write **Java 17** verifying the same policy with a standalone decision engine containing assertions that prevent "fail-open" behavior when data or source evidence is missing.
8. Apply **conditional publication, preview artifacts, quarantine, hold-last-good approved versions, rollback, and downstream restatement** according to actual risk.
9. Monitor alerts, SLOs, checker failures, policy drift, exception rates, false pass/false block rates, and remediation effectiveness across improvement cycles.
10. Design test scenarios, deployment checklists, approval permissions, and hands-on case exercises with solutions.

**Context:** This lesson belongs to the **Operations and Improvement** chapter of the **DATA_QUALITY** module. The module assesses data across **completeness, validity, accuracy, consistency, uniqueness, and timeliness** rather than looking at syntax alone, while practicing profiling, rules/metrics, anomaly detection, defective data handling, pipeline monitoring, and verification with **SQL/Java**.

> **Core Principle:** Risk level determines **what evidence is required, what pass criteria apply, who holds approval authority, and how outputs may be consumed**; risk level is **never** an excuse to flip unchecked records into `PASS`. Looking clean across 99% of observed records never proves the missing 1% is valid. A confirmed `HARD` failure must be enforced under the blocking policy even while other checks stay `PENDING`.

**Example Scope:** All data product names, error categories, thresholds, source references, approvers, and counts in this lesson are **synthetic learning data**. PostgreSQL examples and JDK 17 code illustrate mechanics—they **do not execute payments, trigger production releases, or mutate live data**. Budget thresholds are valid only when formally approved by the business owner, DQ owner, and actual risk-bearing stakeholders.

## 1. What Is a Gate in the Data Journey?

An ingestion pipeline can succeed technically while the underlying data remains **wrong or untrustworthy**. For example: a CSV file passes schema formatting and 4/4 partitions arrive, yet one partition holds only 980/1,000 rows, 2 transactions have invalid amounts, and the reference reconciliation check times out. A scheduler status of `SUCCESS` **does not mean** the data product is fit for consumers.

A DQ gate sits at the **publication/consumption boundary**:

```mermaid
flowchart LR
    A["Source + authoritative manifest"] --> B["Immutable raw capture"]
    B --> C["Rules: completeness/validity/accuracy/consistency/uniqueness/timeliness"]
    C --> D["Evidence + expected-rule coverage"]
    D --> E{"Risk-aware gate"}
    E -->|"Confirmed critical fail"| F["BLOCK / quarantine / incident"]
    E -->|"Required evidence missing"| G["UNASSESSED / hold"]
    E -->|"Allowed soft deviation"| H["REVIEW with warnings"]
    E -->|"All required checks pass"| I["REVIEW for release"]
    H --> J["Owner approval / versioned publish"]
    I --> J
    F --> K["Correct / replay / reassess"]
    G --> K
    J --> L["Downstream consumers + monitoring"]
    K --> D
```

### 1.1. Six States That Must Never Be Mixed

| Layer | Example States | Question Answered |
| --- | --- | --- |
| **Technical execution** | Job finished / timed out | Did the engine execute? |
| **Evidence coverage** | 4/4 partitions, 3,980/4,000 expected rows | Were enough subjects inspected? |
| **Rule outcome** | `PASS` / `FAIL` / `PENDING` / `ERROR` | Is there evidence of compliance or violation? |
| **Gate verdict** | `BLOCK` / `UNASSESSED` / `REVIEW_REQUIRED` | Is it eligible to move to approval? |
| **Approval** | Approved / rejected / awaiting | Has an authorized owner signed off? |
| **Publication and impact** | Published v2 / retracted / consumer pending | Which data is actually being consumed? |

`PENDING` or `ERROR` **cannot turn into `PASS` automatically**. `REVIEW_REQUIRED` does **not** mean data has been published. A source archive may be 100% complete while one critical rule still `FAIL`s; conversely, all rules may `PASS` on captured rows while incomplete source coverage still prevents **full-scope `PASS`**.

### 1.2. Common Gate Placement Points

- **Before accepting a source batch:** verify manifest, checksums, schema, row counts, source identity, and timestamps.
- **Before promoting raw → curated:** check completeness, key validity, uniqueness, and reference consistency.
- **Before reporting/billing:** reconcile amounts, accounting windows, event time, and authoritative sources.
- **Before publishing APIs/search/features:** check privacy, invalid keys, freshness, drift, and quality coverage.
- **Before promoting models/features:** check feature contracts, leakage, drift, and source provenance.
- **Before external sharing:** verify sensitive data, access controls, contractual commitments, and owner approval.

Never apply the same 2% threshold uniformly everywhere: an unaccented label display glitch is handled differently from **misrouting a beneficiary in a money transfer**.

## 2. Risk Is the Consequence of Consuming Bad Data

### 2.1. Assessing by Data Product and Consumer

| Factor | Questions to Evaluate |
| --- | --- |
| **Impact** | Does an error cause financial loss, wrong decisions, exposed PII, or merely a cosmetic label? |
| **Probability / exposure** | How many entities, time windows, and consumers could be affected? |
| **Detectability** | Would consumers notice the anomaly before acting on it? |
| **Reversibility** | Can it be rolled back cleanly, or have funds already settled or notifications been sent? |
| **Blast radius** | How many tables, caches, models, APIs, reports, or partners depend on it? |
| **Sensitivity** | Does it contain PII, financial data, or trade secrets? |
| **Allowable latency** | How long can you wait for clean data before delay itself creates another risk? |
| **Authoritative source** | Is there a trusted ledger/registry/owner to confirm ground truth? |

Dataset risk is **not merely `% invalid rows`**. One bad row out of 10 million transactions can remain high-impact if it is a large settlement or grants access rights. Conversely, an isolated anomaly in an unconsumed staging table carries lower urgency.

### 2.2. Business Tiering Examples

| Illustrative Tier | Product / Consumer | Failure Consequence | Baseline Policy |
| --- | --- | --- | --- |
| **HIGH** | Payments/settlement used for billing | Financial harm, hard to reverse | Critical identity/amount/uniqueness/reconciliation **`HARD`**, zero tolerance on confirmed failures |
| **MEDIUM** | Executive dashboards with review | Bad management decisions, version-correctable | `HARD` on core metrics and permissions; bounded `BUDGET` on non-essential labels |
| **LOW** | Content recommendations not governing access | UX degradation, fallback exists | `HARD` on security fields/minimal keys; `BUDGET` thresholds on soft attributes |

**`LOW` does not mean "skip PII checks."** Legal, security, access-control, and other mandatory obligations can be `HARD` at *every* tier. Real policies often span more dimensions than just three tiers.

### 2.3. Do Not Confuse Risk Tier With Finding Severity

**Risk tier** characterizes the product and consumption context; **rule severity** characterizes a specific rule failure inside that product. An `amount_cents < 0` failure on a `HIGH` product is a blocker; a non-standard category label on `LOW` may publish with a warning within an approved budget. Yet if that category label drives safety policies or access control, its rule must be promoted to `HARD` based on context.

## 3. Three Gate Policy Classes: HARD, BUDGET, and MONITOR

### 3.1. HARD — Mandatory Requirements

`HARD` rules encode conditions that **must never be waived simply because the failure percentage is small**, for example:

- Transaction keys exist in an authoritative source and are valid.
- Duplicate transactions cannot trigger double settlement.
- Amounts are non-negative, and currency/counterparty satisfy the contract.
- Unauthorized consumers never receive PII.
- Mandatory reconciliations balance across the approved period scope.
- Source integrity/manifests carry complete partitions, watermarks, and evidence.

Upon a **confirmed `HARD` `FAIL`**, the gate must block per policy even while other rules have not finished. When a `HARD` rule **lacks evidence** (`NOT_RUN`/`PENDING`/`ERROR`, missing source, result from another snapshot), the gate **cannot `PASS`**, typically transitioning to **`UNASSESSED`/`HOLD`** unless an even stronger blocker already fired.

### 3.2. BUDGET — Bounded Exceptions With an Accountable Risk Owner

For example, dashboard labels allow up to **1%** errors and recommendation categories allow up to **5%**. Even below threshold:

- Rule results still record `FAIL` with exact failed row counts.
- The gate interprets `TOLERATED_WITHIN_APPROVED_BUDGET` **only when coverage is complete**.
- Reports log the deviation rate, trend, downstream restrictions, and owner—never calling it `quality rule PASS`.
- Thresholds are pinned by **policy version and data product**, not hardcoded constants scattered in code.
- Attach **remediation tickets/backlogs and expiry timelines** where appropriate so tolerated deviations do not become permanent.

If failures exceed budget, the gate issues **`BLOCK_BUDGET_EXCEEDED`** or triggers the approved escalation workflow. Never bump the threshold just to "turn the pipeline green."

### 3.3. MONITOR — Observe-Only Under Explicit Scope

A `MONITOR` rule can track drift or lineage without yet serving as a release blocker. When `MONITOR` hits `ERROR`:

- Never display `PASS`.
- Tag `MONITOR_UNASSESSED`, alert operators, and record the observability gap.
- Proceed to **`REVIEW_WITH_WARNING`** only if **all `HARD` and `BUDGET` obligations have sufficient evidence**, are independent of the monitor, and real policy permits it.
- If a `MONITOR` rule is the sole evidence protecting a key legal/security obligation, **classifying it as `MONITOR` is a design bug**—promote it to `HARD`.

## 4. Evaluating Beyond Raw Error Percentages

### 4.1. Three Distinct Denominators

```text
Source expected population:       4,000 business rows
Captured source population:       3,980 rows
Rows validated by one rule:       3,980 rows
Known failed amount rows:         2
Pending independent references:  10
```

Known invalid amount rate over captured rows is \(2/3980\approx0.05025\%\); missing source rate is \(20/4000=0.5\%\). Never cite `2/3980` to claim **"99.95% of the entire source is valid"** while 20 rows never arrived. And if amount validation is `HARD`, **two failures still block** regardless of how tiny the ratio looks.

### 4.2. Absence of Evidence Is Not Absence of Error

Consider a reference check experiencing a timeout:

```text
reference lookup: ERROR_TIMEOUT
tested rows conclusively: 3,970 of 4,000 expected
unknown rows: 30 (includes missing captured and pending lookups)
reference accuracy verdict: UNASSESSED
```

Never turn `fail_count=0` into `PASS` when lookups fail. Separate `known_fail_count`, `evaluated_count`, `expected_count`, and `state=ERROR/PENDING`. If a **confirmed `HARD` failure exists on another rule**, the gate can immediately issue **`BLOCK_CONFIRMED`** while also reporting inconclusive rules—never wait for all timeouts to resolve before blocking.

### 4.3. Caution With Small Samples

A 5% budget across only 20 records allows 1 error, yet **statistical stability** and single-record blast radius differ wildly from 5% across three million records. Policies must account for minimum sample sizes, critical subgroups, amount-weighted exposure, and error concentration. Never treat `error_ratio <= 5%` as a universal law of data quality.

## 5. State Model From Observation to Publication

### 5.1. Separating Execution, Evidence, and Decision States

```text
Evaluation execution:
  QUEUED / RUNNING / SUCCEEDED / FAILED / CANCELLED

Rule outcome:
  PASS / FAIL / PENDING / ERROR / NOT_RUN

Coverage:
  COMPLETE / PARTIAL / MISSING / UNVERIFIED

Risk gate recommendation:
  BLOCK_CONFIRMED
  UNASSESSED_SOURCE_SCOPE
  UNASSESSED_REQUIRED_RULE
  REVIEW_REQUIRED_WITH_WARNINGS
  REVIEW_REQUIRED

Approval:
  NOT_REQUESTED / PENDING / APPROVED / REJECTED / EXPIRED

Publication:
  NOT_PUBLISHED / PREVIEW_ONLY / PUBLISHED_VERSIONED
  RETRACTED / SUPERSEDED
```

A single `success=true` boolean **cannot represent** a decision-grade DQ system.

### 5.2. Decision Precedence Table

| Priority | Condition | Recommendation |
| ---: | --- | --- |
| 1 | Confirmed `HARD` failure or `BUDGET` exceeded on valid evidence | **`BLOCK_CONFIRMED`** |
| 2 | Source/manifest/snapshot/finalization completeness unproven | **`UNASSESSED_SOURCE_SCOPE`** |
| 3 | Any mandatory `HARD`/`BUDGET` rule is `NOT_RUN`/`PENDING`/`ERROR`, missing result, or short on coverage | **`UNASSESSED_REQUIRED_RULE`** |
| 4 | All required evidence complete, `BUDGET` failures within allowance, or `MONITOR` finding/unassessed | **`REVIEW_REQUIRED_WITH_WARNINGS`** |
| 5 | All mandatory obligations pass; zero warnings | **`REVIEW_REQUIRED`** |

**Priority 1 never erases Priority 2/3 flags**: the gate output must carry **independent cause flags** (`confirmed_fail`, `source_gap`, `required_unknown`, `monitor_unknown`). Primary status is only for routing. When a source lacks an authoritative manifest, running evaluation code to completion cannot earn full-scope release.

### 5.3. When Zero Mandatory Rules Are Declared

A dataset with **0 obligations** does not mean all checks passed. Its state must be **`UNASSESSED_POLICY_MISSING`** or blocked by governance. Thus an **expected-rules manifest** is an essential control, never `COUNT(*)` over whichever rules happened to run.

## 6. End-to-End Example: Four Batches With Different Risk Profiles

Suppose the company operates three data products, each serving contractually defined consumers:

| Batch | Product / Tier | Expected Source Scope | What Is Happening |
| --- | --- | --- | --- |
| `PAY-BLOCK` | Payments, **HIGH** | 4 partitions × 1,000 = **4,000 rows** | Received **3,980**, 2 amount fails, 1 duplicate, and pending reference check |
| `PAY-CLEAN` | Payments, **HIGH** | 1 partition × 100 = **100 rows** | All 100 received; two `HARD` checks `PASS` |
| `OPS-DASH` | Dashboard, **MEDIUM** | 2 partitions × 500 = **1,000 rows** | All received; 8 label errors, `BUDGET` limit **1%**, lineage monitor `ERROR` |
| `RECS-LOW` | Recommendations, **LOW** | 2 partitions × 1,500 = **3,000 rows** | All received; 120 category errors, `BUDGET` limit **5%**, drift monitor `PENDING` |

**All figures are synthetic data**; expected rows originate from an independent source manifest frozen for the fixture. Snapshot points, source versions, and policy versions are pinned. Do not conclude from `PAY-CLEAN` that `HIGH` only ever needs two rules: that is an **illustrative obligation set scoped to the batch**, whereas real contracts typically enforce many more rules.

### 6.1. Expected Rule Outcomes

| Batch / Rule | Gate Class | Expected Evaluated | Evaluated | Failed | Execution Finding |
| --- | --- | ---: | ---: | ---: | --- |
| PAY-BLOCK / `PAY_ID` | `HARD` | 4,000 | 3,980 | 0 | `PASS` on 3,980 evaluated, **coverage incomplete** |
| PAY-BLOCK / `PAY_AMOUNT` | `HARD` | 4,000 | 3,980 | **2** | Known `FAIL` |
| PAY-BLOCK / `PAY_REFERENCE` | `HARD` | 4,000 | 3,970 | 0 | `PENDING`, inconclusive |
| PAY-BLOCK / `PAY_UNIQUE` | `HARD` | 4,000 | 3,980 | **1** | Known `FAIL` |
| PAY-CLEAN / `CLEAN_ID` | `HARD` | 100 | 100 | 0 | `PASS` |
| PAY-CLEAN / `CLEAN_AMOUNT` | `HARD` | 100 | 100 | 0 | `PASS` |
| OPS-DASH / `DASH_SCHEMA` | `HARD` | 1,000 | 1,000 | 0 | `PASS` |
| OPS-DASH / `DASH_KPI` | `HARD` | 1,000 | 1,000 | 0 | `PASS` |
| OPS-DASH / `DASH_LABEL` | `BUDGET` 1% | 1,000 | 1,000 | **8** | `FAIL`, **0.8%** within budget |
| OPS-DASH / `DASH_LINEAGE` | `MONITOR` | 1,000 | 0 | 0 | `ERROR`, inconclusive |
| RECS-LOW / `REC_ID` | `HARD` | 3,000 | 3,000 | 0 | `PASS` |
| RECS-LOW / `REC_CATEGORY` | `BUDGET` 5% | 3,000 | 3,000 | **120** | `FAIL`, **4%** within budget |
| RECS-LOW / `REC_DRIFT` | `MONITOR` | 3,000 | 0 | 0 | `PENDING`, inconclusive |

### 6.2. Expected Verdicts

| Batch | Confirmed Blocker | Source Coverage | Required Rules | Warnings | Gate Recommendation |
| --- | --- | --- | --- | --- | --- |
| `PAY-BLOCK` | 2 `HARD` failures | 3,980/4,000 | `PAY_ID`/`PAY_REF` lack sufficient evidence | Yes | **`BLOCK_CONFIRMED`** + flag gaps |
| `PAY-CLEAN` | 0 | Complete | Full `PASS` | 0 | **`REVIEW_REQUIRED`** |
| `OPS-DASH` | 0 | Complete | `HARD PASS`; `BUDGET <= 1%` | `BUDGET` failed, `MONITOR ERROR` | **`REVIEW_REQUIRED_WITH_WARNINGS`** |
| `RECS-LOW` | 0 | Complete | `HARD PASS`; `BUDGET <= 5%` | `BUDGET` failed, `MONITOR` pending | **`REVIEW_REQUIRED_WITH_WARNINGS`** |

**No batch automatically marks itself `PUBLISHED` solely from a favorable gate outcome.** `PAY-CLEAN` still needs separate approval, while the two warning batches must disclose restrictions and permitted consumers. `PAY-BLOCK` must be held, yet **must also report the source gap and pending references**, rather than returning a bare `BLOCK`.

### 6.3. Unit-Safe Budget Arithmetic

Thresholds are commonly stored in **basis points (bp)** to avoid arbitrary floating-point comparisons:

\[
1\%=100\ \text{bp},\qquad 5\%=500\ \text{bp}.
\]

If \(f\) is failed rows, \(n\) is the **fully evaluated population**, and \(b\) is the budget in bp, the allowance condition is:

\[
10\,000\times f\ \leq\ n\times b.
\]

In the dashboard fixture: \(8\times10\,000=80\,000\leq1000\times100=100\,000\). Recommendations: \(120\times10\,000=1\,200\,000\leq3000\times500=1\,500\,000\).

**Precondition:** input/snapshot/expected-rule coverage must be complete and the rule state conclusive. A **`PENDING`** `BUDGET` rule with `failed=0` must not slip past this check; and a `HARD` rule carries no tolerance budget.

## 7. Why a Single Overall Error Rate Is Never Enough

### 7.1. A 0.05% Error Rate Can Still Be a Blocker

Two invalid-amount transactions out of 3,980 received rows cannot be published on a payments product when amount is a `HARD` rule. The exact same percentage in UI display labels might be handled with a warning if risk permits. **Business impact** drives policy, while error percentage is quantitative evidence.

### 7.2. Failures Can Concentrate in a Critical Subgroup

A batch may show only 0.5% overall errors, yet all 0.5% belong to a flagship tenant, sensitive jurisdiction, high-value SKU, or refund transactions. Rules need **stratified thresholds and mandatory slices** where appropriate. A global 1% budget must never silently mask a 100% failure inside a critical subgroup.

### 7.3. Denominators Must Reflect Expected Source, Not Survivors

Input expects 4,000 rows, with 20 missing and 2 invalid amounts:

```text
known failed amount count:           2
known invalid rate among captured:   2/3980 ≈ 0.05025%
missing source rows:                20
source shortfall:                   20/4000 = 0.5%
total source quality pass rate:      UNKNOWN / not established
```

Never claim `3,978/4,000` passed: you do not know whether the 20 missing rows have valid amounts, and the reference rule is still `PENDING`. Keep **captured correctness** and **source completeness** separate.

### 7.4. Rules Dependent on External Reference Data

Customer, account, SKU, or currency validation often depends on reference lookups. If the reference service times out, the pipeline can:

- **Hold records** in staging or deferred validation.
- Use a pinned, approved reference snapshot if policy allows, recording freshness evidence.
- Retry with bounded backoff/jitter to avoid overwhelming upstream services.
- Restrict publication scope to authorized consumers rather than emitting a fake `PASS`.

Never adopt "lookup failed, treat as valid" for `HARD` reference checks.

## 8. PostgreSQL: Storing Policies and Evidence Independently

The SQL scripts below form a **standalone PostgreSQL fixture**, intended to run sequentially in a **dedicated sandbox database**. Field names, IDs, and references are synthetic. Production deployments must manage permissions, migrations, indexing, partitioning, retention/cleanup, backups, and transactional guarantees.

### 8.1. Batches and Evaluation Cutoffs Table

```sql
CREATE TABLE dq_gate_batches (
    batch_id              TEXT PRIMARY KEY,
    data_product          TEXT NOT NULL,
    risk_tier             TEXT NOT NULL
        CHECK (risk_tier IN ('HIGH','MEDIUM','LOW')),
    policy_version        TEXT NOT NULL,
    source_snapshot_ref   TEXT NOT NULL,
    evaluation_as_of      TIMESTAMPTZ NOT NULL,
    source_finalized      BOOLEAN NOT NULL,
    manifest_verified     BOOLEAN NOT NULL,
    owner_role            TEXT NOT NULL
);

INSERT INTO dq_gate_batches VALUES
('PAY-BLOCK','PAYMENTS','HIGH','risk-demo-v1',
 'synthetic:pay-block-snapshot',
 TIMESTAMPTZ '2026-12-10 09:00:00+00',
 TRUE,TRUE,'PAYMENTS_STEWARD'),
('PAY-CLEAN','PAYMENTS','HIGH','risk-demo-v1',
 'synthetic:pay-clean-snapshot',
 TIMESTAMPTZ '2026-12-10 09:00:00+00',
 TRUE,TRUE,'PAYMENTS_STEWARD'),
('OPS-DASH','OPERATIONS_DASHBOARD','MEDIUM',
 'risk-demo-v1','synthetic:dash-snapshot',
 TIMESTAMPTZ '2026-12-10 09:00:00+00',
 TRUE,TRUE,'ANALYTICS_OWNER'),
('RECS-LOW','RECOMMENDATIONS','LOW',
 'risk-demo-v1','synthetic:recs-snapshot',
 TIMESTAMPTZ '2026-12-10 09:00:00+00',
 TRUE,TRUE,'RECOMMENDATIONS_OWNER');
```

**Note:** `source_finalized` and `manifest_verified` are **synthetic booleans constructed for this lesson**, not real proofs. Production requires source-manifest authority/signatures, object versions, checkpoints, and a formal scope-closing workflow; consumers must never flip these to `TRUE` themselves to legitimize data.

### 8.2. Expected Manifest and Captured Inventory Tables

```sql
CREATE TABLE dq_gate_expected_partitions (
    batch_id            TEXT NOT NULL
        REFERENCES dq_gate_batches(batch_id),
    partition_id        TEXT NOT NULL,
    expected_rows       BIGINT NOT NULL
        CHECK (expected_rows>=0),
    manifest_evidence   TEXT NOT NULL,
    PRIMARY KEY (batch_id,partition_id)
);

CREATE TABLE dq_gate_captured_partitions (
    batch_id            TEXT NOT NULL,
    partition_id        TEXT NOT NULL,
    captured_rows       BIGINT NOT NULL
        CHECK (captured_rows>=0),
    source_evidence     TEXT NOT NULL,
    captured_at         TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id,partition_id),
    FOREIGN KEY (batch_id,partition_id)
        REFERENCES dq_gate_expected_partitions(
            batch_id,partition_id
        )
);
```

**Intentional DDL limitation:** The `FOREIGN KEY` on `captured_partitions` **prevents inserting partitions absent from the manifest**. Production needs a **dedicated raw capture/quarantine table** for unknown partitions so they never vanish via insert errors, plus an `unexpected → expected` query for bidirectional coverage checks. This fixture focuses solely on **whether expected partitions have full row counts**, rather than simulating rogue source partitions.

### 8.3. Loading Expected and Captured Sources

```sql
INSERT INTO dq_gate_expected_partitions
    (batch_id,partition_id,expected_rows,manifest_evidence)
VALUES
('PAY-BLOCK','p01',1000,'synthetic:manifest/PAY/p01'),
('PAY-BLOCK','p02',1000,'synthetic:manifest/PAY/p02'),
('PAY-BLOCK','p03',1000,'synthetic:manifest/PAY/p03'),
('PAY-BLOCK','p04',1000,'synthetic:manifest/PAY/p04'),
('PAY-CLEAN','p01',100,'synthetic:manifest/CLEAN/p01'),
('OPS-DASH','p01',500,'synthetic:manifest/DASH/p01'),
('OPS-DASH','p02',500,'synthetic:manifest/DASH/p02'),
('RECS-LOW','p01',1500,'synthetic:manifest/RECS/p01'),
('RECS-LOW','p02',1500,'synthetic:manifest/RECS/p02');

INSERT INTO dq_gate_captured_partitions
    (batch_id,partition_id,captured_rows,
     source_evidence,captured_at)
VALUES
('PAY-BLOCK','p01',1000,'synthetic:capture/PAY/p01',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('PAY-BLOCK','p02',1000,'synthetic:capture/PAY/p02',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('PAY-BLOCK','p03',980,'synthetic:capture/PAY/p03',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('PAY-BLOCK','p04',1000,'synthetic:capture/PAY/p04',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('PAY-CLEAN','p01',100,'synthetic:capture/CLEAN/p01',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('OPS-DASH','p01',500,'synthetic:capture/DASH/p01',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('OPS-DASH','p02',500,'synthetic:capture/DASH/p02',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('RECS-LOW','p01',1500,'synthetic:capture/RECS/p01',
 TIMESTAMPTZ '2026-12-10 08:01:00+00'),
('RECS-LOW','p02',1500,'synthetic:capture/RECS/p02',
 TIMESTAMPTZ '2026-12-10 08:01:00+00');
```

### 8.4. Verifying Sources Per Partition

```sql
SELECT
    e.batch_id,e.partition_id,e.expected_rows,
    c.captured_rows,
    e.expected_rows-COALESCE(c.captured_rows,0)
        AS missing_or_excess_rows,
    CASE
        WHEN c.partition_id IS NULL
            THEN 'MISSING_PARTITION'
        WHEN c.captured_rows<>e.expected_rows
            THEN 'ROW_COUNT_MISMATCH'
        ELSE 'MATCHED'
    END AS source_partition_state
FROM dq_gate_expected_partitions AS e
LEFT JOIN dq_gate_captured_partitions AS c
  ON c.batch_id=e.batch_id
 AND c.partition_id=e.partition_id
 AND c.captured_at<=b.evaluation_as_of
ORDER BY e.batch_id,e.partition_id;
```

**Expected:** only `PAY-BLOCK/p03` reports `ROW_COUNT_MISMATCH` (`expected 1,000, captured 980`); the remaining 8 partitions match. `missing_or_excess_rows` goes negative if captured exceeds expected; never wrap in `GREATEST(0, ...)` and lose extra rows during audits.

## 9. PostgreSQL: Versioned Expected Rule Obligations

### 9.1. Obligations Table Instead of "Count Only Rules That Ran"

```sql
CREATE TABLE dq_gate_rule_obligations (
    batch_id           TEXT NOT NULL
        REFERENCES dq_gate_batches(batch_id),
    rule_id            TEXT NOT NULL,
    rule_version       TEXT NOT NULL,
    gate_class         TEXT NOT NULL
        CHECK (gate_class IN ('HARD','BUDGET','MONITOR')),
    max_failure_bp     INTEGER NOT NULL DEFAULT 0
        CHECK (max_failure_bp BETWEEN 0 AND 10000),
    expected_eval_rows BIGINT NOT NULL
        CHECK (expected_eval_rows>0),
    owner_role         TEXT NOT NULL,
    rationale_ref      TEXT NOT NULL,
    PRIMARY KEY (batch_id,rule_id),
    CHECK (
        gate_class='BUDGET' OR max_failure_bp=0
    )
);
```

Each row represents **an obligation that must be accounted for in the batch**. For datasets legitimately expecting `0` rows, a separate policy must support **declared empty scope** instead of quietly dropping rules due to `expected_eval_rows > 0`; that constraint exists purely for non-empty fixtures. `rule_version` and `rationale_ref` enable policy reproducibility; production also requires policy signatures, effective windows, source authority, and stakeholder requirements.

### 9.2. Inserting Exactly 13 Obligations

```sql
INSERT INTO dq_gate_rule_obligations (
    batch_id,rule_id,rule_version,gate_class,
    max_failure_bp,expected_eval_rows,
    owner_role,rationale_ref
) VALUES
('PAY-BLOCK','PAY_ID','v1','HARD',0,4000,
 'PAYMENTS_STEWARD','synthetic:policy/PAY-ID'),
('PAY-BLOCK','PAY_AMOUNT','v1','HARD',0,4000,
 'PAYMENTS_STEWARD','synthetic:policy/PAY-AMOUNT'),
('PAY-BLOCK','PAY_REFERENCE','v1','HARD',0,4000,
 'PAYMENTS_STEWARD','synthetic:policy/PAY-REFERENCE'),
('PAY-BLOCK','PAY_UNIQUE','v1','HARD',0,4000,
 'PAYMENTS_STEWARD','synthetic:policy/PAY-UNIQUE'),

('PAY-CLEAN','CLEAN_ID','v1','HARD',0,100,
 'PAYMENTS_STEWARD','synthetic:policy/CLEAN-ID'),
('PAY-CLEAN','CLEAN_AMOUNT','v1','HARD',0,100,
 'PAYMENTS_STEWARD','synthetic:policy/CLEAN-AMOUNT'),

('OPS-DASH','DASH_SCHEMA','v1','HARD',0,1000,
 'ANALYTICS_OWNER','synthetic:policy/DASH-SCHEMA'),
('OPS-DASH','DASH_KPI','v1','HARD',0,1000,
 'ANALYTICS_OWNER','synthetic:policy/DASH-KPI'),
('OPS-DASH','DASH_LABEL','v1','BUDGET',100,1000,
 'ANALYTICS_OWNER','synthetic:policy/DASH-LABEL'),
('OPS-DASH','DASH_LINEAGE','v1','MONITOR',0,1000,
 'ANALYTICS_OWNER','synthetic:policy/DASH-LINEAGE'),

('RECS-LOW','REC_ID','v1','HARD',0,3000,
 'RECOMMENDATIONS_OWNER','synthetic:policy/REC-ID'),
('RECS-LOW','REC_CATEGORY','v1','BUDGET',500,3000,
 'RECOMMENDATIONS_OWNER','synthetic:policy/REC-CATEGORY'),
('RECS-LOW','REC_DRIFT','v1','MONITOR',0,3000,
 'RECOMMENDATIONS_OWNER','synthetic:policy/REC-DRIFT');
```

**Never assume an omitted rule is unimportant.** Governance requires authoritative **data contract → policy manifest reconciliation** verifying every necessary rule is registered. The fixture assumes 13 obligations are complete **within the lesson's scope**, not a standard catalog for similarly named production systems.

### 9.3. One Risk Tier Does Not Make Every Rule Equally Strict

`HIGH`, `MEDIUM`, and `LOW` products can each mix `HARD`, `BUDGET`, and `MONITOR` rules. Even in `LOW`, `REC_ID` stays `HARD` because missing IDs break joins; in `MEDIUM`, `DASH_KPI` is `HARD` because executive KPIs must be right. Classify rules **by field, consumer, and impact**, not just product label.

## 10. PostgreSQL: Recording Evaluations and Attempt Audits

### 10.1. Separating Rule Outcomes From Policy

```sql
CREATE TABLE dq_gate_rule_evaluations (
    batch_id             TEXT NOT NULL,
    rule_id              TEXT NOT NULL,
    attempt_no           INTEGER NOT NULL
        CHECK (attempt_no>0),
    source_snapshot_ref  TEXT NOT NULL,
    policy_version       TEXT NOT NULL,
    rule_version         TEXT NOT NULL,
    result_state         TEXT NOT NULL
        CHECK (result_state IN (
            'PASS','FAIL','PENDING','ERROR','NOT_RUN'
        )),
    evaluated_rows       BIGINT NOT NULL
        CHECK (evaluated_rows>=0),
    failed_rows          BIGINT NOT NULL
        CHECK (failed_rows>=0),
    evidence_ref         TEXT NOT NULL,
    recorded_at          TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (batch_id,rule_id,attempt_no),
    FOREIGN KEY (batch_id,rule_id)
        REFERENCES dq_gate_rule_obligations(batch_id,rule_id),
    CHECK (failed_rows<=evaluated_rows),
    CHECK (
        (result_state='PASS' AND failed_rows=0)
        OR (result_state='FAIL' AND failed_rows>0)
        OR result_state IN ('PENDING','ERROR','NOT_RUN')
    )
);
```

**Evidence is immutable per attempt:** reruns insert a new `attempt_no` while retaining old attempts—never `UPDATE` findings already used to reach a release decision. In production, enforce source object digests, evaluator build IDs, signed rule outcomes, authorization, and append-only controls (DDL alone does not prevent `UPDATE`).

### 10.2. Inserting 13 Synthetic Rule Evaluations

```sql
INSERT INTO dq_gate_rule_evaluations (
    batch_id,rule_id,attempt_no,source_snapshot_ref,
    policy_version,rule_version,
    result_state,evaluated_rows,failed_rows,
    evidence_ref,recorded_at
) VALUES
('PAY-BLOCK','PAY_ID',1,'synthetic:pay-block-snapshot',
 'risk-demo-v1','v1','PASS',3980,0,
 'synthetic:result/PAY-ID',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('PAY-BLOCK','PAY_AMOUNT',1,'synthetic:pay-block-snapshot',
 'risk-demo-v1','v1','FAIL',3980,2,
 'synthetic:result/PAY-AMOUNT',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('PAY-BLOCK','PAY_REFERENCE',1,'synthetic:pay-block-snapshot',
 'risk-demo-v1','v1','PENDING',3970,0,
 'synthetic:result/PAY-REFERENCE',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('PAY-BLOCK','PAY_UNIQUE',1,'synthetic:pay-block-snapshot',
 'risk-demo-v1','v1','FAIL',3980,1,
 'synthetic:result/PAY-UNIQUE',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),

('PAY-CLEAN','CLEAN_ID',1,'synthetic:pay-clean-snapshot',
 'risk-demo-v1','v1','PASS',100,0,
 'synthetic:result/CLEAN-ID',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('PAY-CLEAN','CLEAN_AMOUNT',1,'synthetic:pay-clean-snapshot',
 'risk-demo-v1','v1','PASS',100,0,
 'synthetic:result/CLEAN-AMOUNT',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),

('OPS-DASH','DASH_SCHEMA',1,'synthetic:dash-snapshot',
 'risk-demo-v1','v1','PASS',1000,0,
 'synthetic:result/DASH-SCHEMA',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('OPS-DASH','DASH_KPI',1,'synthetic:dash-snapshot',
 'risk-demo-v1','v1','PASS',1000,0,
 'synthetic:result/DASH-KPI',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('OPS-DASH','DASH_LABEL',1,'synthetic:dash-snapshot',
 'risk-demo-v1','v1','FAIL',1000,8,
 'synthetic:result/DASH-LABEL',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('OPS-DASH','DASH_LINEAGE',1,'synthetic:dash-snapshot',
 'risk-demo-v1','v1','ERROR',0,0,
 'synthetic:result/DASH-LINEAGE-ERROR',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),

('RECS-LOW','REC_ID',1,'synthetic:recs-snapshot',
 'risk-demo-v1','v1','PASS',3000,0,
 'synthetic:result/REC-ID',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('RECS-LOW','REC_CATEGORY',1,'synthetic:recs-snapshot',
 'risk-demo-v1','v1','FAIL',3000,120,
 'synthetic:result/REC-CATEGORY',
 TIMESTAMPTZ '2026-12-10 08:20:00+00'),
('RECS-LOW','REC_DRIFT',1,'synthetic:recs-snapshot',
 'risk-demo-v1','v1','PENDING',0,0,
 'synthetic:result/REC-DRIFT-PENDING',
 TIMESTAMPTZ '2026-12-10 08:20:00+00');
```

### 10.3. Observed Outcome Differs From Gate Verdict

`DASH_LABEL` holds `result_state='FAIL'` and `failed_rows=8`—**never `PASS`**. The gate may tolerate `8/1,000` under an **approved budget**. If downstream dashboards later use that label to drive permissions or critical choices, the rule **is no longer fit for `BUDGET`** and demands a policy review.

`DASH_LINEAGE` holds `ERROR, evaluated_rows=0` with zero detected fails; that remains **unknown**, not `"0 violations, all good"`. Keep execution health/observability distinct from business check outcomes.

## 11. PostgreSQL: Re-Computing Source Completeness From the Manifest

### 11.1. View Checking Complete Partitions and Row Counts

```sql
CREATE VIEW dq_gate_source_assessments AS
SELECT
    b.batch_id,b.data_product,b.risk_tier,
    b.policy_version,b.source_snapshot_ref,
    b.source_finalized,b.manifest_verified,
    COUNT(e.partition_id) AS expected_partition_n,
    COUNT(c.partition_id) AS captured_partition_n,
    COALESCE(SUM(e.expected_rows),0) AS expected_rows,
    COALESCE(SUM(c.captured_rows),0) AS captured_rows,
    COUNT(e.partition_id) FILTER (
        WHERE c.partition_id IS NULL
    ) AS missing_partition_n,
    COUNT(e.partition_id) FILTER (
        WHERE c.partition_id IS NOT NULL
          AND c.captured_rows<>e.expected_rows
    ) AS mismatched_partition_n
FROM dq_gate_batches AS b
LEFT JOIN dq_gate_expected_partitions AS e
  ON e.batch_id=b.batch_id
LEFT JOIN dq_gate_captured_partitions AS c
  ON c.batch_id=e.batch_id
 AND c.partition_id=e.partition_id
GROUP BY
    b.batch_id,b.data_product,b.risk_tier,
    b.policy_version,b.source_snapshot_ref,
    b.source_finalized,b.manifest_verified;
```

Queries **start from `dq_gate_batches`** so batches lacking manifests or captures still appear. `COUNT(e.partition_id)=0` signifies **manifest missing/unverified**, not a valid expected-empty batch. `COALESCE` here serves only for **count display**; decision branches still inspect expected partition counts and flags before allowing `PASS`.

### 11.2. Inspecting Sources Before Evaluating Rules

```sql
SELECT
    batch_id,expected_partition_n,
    captured_partition_n,expected_rows,captured_rows,
    missing_partition_n,mismatched_partition_n,
    CASE
        WHEN NOT manifest_verified
          OR NOT source_finalized
          OR expected_partition_n=0
            THEN 'UNVERIFIED_SOURCE_FRAME'
        WHEN missing_partition_n>0
          OR mismatched_partition_n>0
          OR expected_rows<>captured_rows
            THEN 'SOURCE_INCOMPLETE_OR_MISMATCH'
        ELSE 'SOURCE_COUNTS_MATCHED'
    END AS source_gate_state
FROM dq_gate_source_assessments
ORDER BY batch_id;
```

**Expected:**

| Batch | Expected rows | Captured rows | Source gate |
| --- | ---: | ---: | --- |
| `PAY-BLOCK` | 4,000 | 3,980 | `SOURCE_INCOMPLETE_OR_MISMATCH` |
| `PAY-CLEAN` | 100 | 100 | `SOURCE_COUNTS_MATCHED` |
| `OPS-DASH` | 1,000 | 1,000 | `SOURCE_COUNTS_MATCHED` |
| `RECS-LOW` | 3,000 | 3,000 | `SOURCE_COUNTS_MATCHED` |

**Not sufficient to claim full source `PASS`:** Matching counts cannot stop **one missing expected event from being offset by one unexpected event**. Production must reconcile **expected → actual and actual → expected source identities**, object hashes/sequence bounds, partition manifests, cutoffs, and stale watermarks. This fixture limits scope to partition/row-count verification.

## 12. PostgreSQL: Assessing Rules From Obligations Rather Than Raw Results

### 12.1. Attempts Must Match Snapshot and Policy

Suppose an evaluator logs:

```text
PAY_AMOUNT attempt 1: FAIL, source snapshot A
PAY_AMOUNT attempt 2: PASS, source snapshot B
```

You cannot pair `attempt 2 PASS` with **snapshot A's** manifest and claim batch A passed. **Matching batch and rule ID is insufficient**: scope, source version, policy version, rule version, and cutoff must align.

### 12.2. Rule Assessment View With Explicit States

```sql
CREATE VIEW dq_gate_rule_assessments AS
WITH ranked_evaluations AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY r.batch_id,r.rule_id
            ORDER BY r.attempt_no DESC
        ) AS attempt_rank
    FROM dq_gate_rule_evaluations AS r
    JOIN dq_gate_batches AS b
      ON b.batch_id=r.batch_id
    WHERE r.recorded_at<=b.evaluation_as_of
),
latest AS (
    SELECT *
    FROM ranked_evaluations
    WHERE attempt_rank=1
)
SELECT
    b.batch_id,b.data_product,b.risk_tier,
    o.rule_id,o.rule_version,o.gate_class,
    o.expected_eval_rows,o.max_failure_bp,
    r.attempt_no,r.result_state,
    r.evaluated_rows,r.failed_rows,
    r.evidence_ref,
    CASE
        WHEN r.attempt_no IS NULL
            THEN CASE
                WHEN o.gate_class='MONITOR'
                    THEN 'MONITOR_UNKNOWN'
                ELSE 'REQUIRED_UNKNOWN'
            END
        WHEN r.source_snapshot_ref<>b.source_snapshot_ref
          OR r.policy_version<>b.policy_version
          OR r.rule_version<>o.rule_version
            THEN CASE
                WHEN o.gate_class='MONITOR'
                    THEN 'MONITOR_UNKNOWN'
                ELSE 'REQUIRED_UNKNOWN'
            END

        -- Evaluating more than the approved unit frame
        -- is inconsistent evidence, not a reliable pass.
        WHEN r.evaluated_rows>o.expected_eval_rows
            THEN CASE
                WHEN o.gate_class='MONITOR'
                    THEN 'MONITOR_UNKNOWN'
                ELSE 'REQUIRED_UNKNOWN'
            END

        -- Confirmed failures from the correct scope
        -- can block before all other checks finish.
        WHEN o.gate_class='HARD'
         AND r.result_state='FAIL'
         AND r.failed_rows>0
            THEN 'HARD_FAIL_CONFIRMED'
        WHEN o.gate_class='BUDGET'
         AND r.result_state='FAIL'
         AND r.failed_rows::numeric*10000
             >o.expected_eval_rows::numeric*o.max_failure_bp
            THEN 'BUDGET_EXCEEDED'

        -- Missing/partial required evidence is not PASS.
        WHEN r.result_state IN (
            'PENDING','ERROR','NOT_RUN'
        )
            THEN CASE
                WHEN o.gate_class='MONITOR'
                    THEN 'MONITOR_UNKNOWN'
                ELSE 'REQUIRED_UNKNOWN'
            END
        WHEN r.evaluated_rows<>o.expected_eval_rows
            THEN CASE
                WHEN o.gate_class='MONITOR'
                    THEN 'MONITOR_UNKNOWN'
                ELSE 'REQUIRED_UNKNOWN'
            END

        WHEN o.gate_class='HARD'
         AND r.result_state='PASS'
            THEN 'HARD_PASS'
        WHEN o.gate_class='BUDGET'
         AND r.result_state='PASS'
            THEN 'BUDGET_PASS'
        WHEN o.gate_class='BUDGET'
         AND r.result_state='FAIL'
            THEN 'BUDGET_TOLERATED'
        WHEN o.gate_class='MONITOR'
         AND r.result_state='PASS'
            THEN 'MONITOR_PASS'
        WHEN o.gate_class='MONITOR'
         AND r.result_state='FAIL'
            THEN 'MONITOR_FINDING'

        ELSE CASE
            WHEN o.gate_class='MONITOR'
                THEN 'MONITOR_UNKNOWN'
            ELSE 'REQUIRED_UNKNOWN'
        END
    END AS assessed_state
FROM dq_gate_batches AS b
JOIN dq_gate_rule_obligations AS o
  ON o.batch_id=b.batch_id
LEFT JOIN latest AS r
  ON r.batch_id=o.batch_id
 AND r.rule_id=o.rule_id;
```

**Inspect the branch order carefully:**

- `r.attempt_no IS NULL` indicates **missing result**, never `PASS`.
- Results tied to a different snapshot, policy, or rule version cannot serve as evidence for this run.
- `HARD` `FAIL` with valid scope and `failed_rows > 0` → **confirmed blocker** even if 20 rows remain uninspected.
- `BUDGET` `FAIL` whose **known failures already exceed allowed errors over the expected population** → confirmed exceeded; no need to wait for missing rows to know the cap was broken.
- If below budget while coverage stays incomplete, state remains `REQUIRED_UNKNOWN`, **not `BUDGET_TOLERATED`**.
- `MONITOR` `ERROR`/`PENDING` → `MONITOR_UNKNOWN`; retained visibly, though illustrative policy does not treat it as a mandatory blocker.

**Production limitation note:** This DDL picks only the **latest attempt** ordered by `attempt_no` before cutoff. In real systems, a newer attempt might be stale, superseded, or retracted; implement an **append-only revision log, authority/fencing, and conflict-on-retry checks**, defining authoritative valid evaluation rather than taking `MAX(attempt_no)` blindly as an immutable oracle.

### 12.3. Inspecting Per-Rule Assessed Statuses

```sql
SELECT
    batch_id,rule_id,gate_class,
    result_state,evaluated_rows,failed_rows,
    max_failure_bp,assessed_state
FROM dq_gate_rule_assessments
ORDER BY batch_id,rule_id;
```

**Notable expectations:**

| Batch / Rule | `assessed_state` | Reason |
| --- | --- | --- |
| `PAY-BLOCK`/`PAY_AMOUNT` | `HARD_FAIL_CONFIRMED` | Two amount failures |
| `PAY-BLOCK`/`PAY_UNIQUE` | `HARD_FAIL_CONFIRMED` | One observed duplicate |
| `PAY-BLOCK`/`PAY_ID` | `REQUIRED_UNKNOWN` | 3,980/4,000, cannot declare full `PASS` |
| `PAY-BLOCK`/`PAY_REFERENCE` | `REQUIRED_UNKNOWN` | `PENDING`; only 3,970 evaluated |
| `PAY-CLEAN`/`CLEAN_ID`, `CLEAN_AMOUNT` | `HARD_PASS` | Full 100/100 and `fail=0` |
| `OPS-DASH`/`DASH_LABEL` | `BUDGET_TOLERATED` | `8/1,000 = 0.8% <= 1%` |
| `OPS-DASH`/`DASH_LINEAGE` | `MONITOR_UNKNOWN` | `ERROR`, insufficient evidence |
| `RECS-LOW`/`REC_CATEGORY` | `BUDGET_TOLERATED` | `120/3,000 = 4% <= 5%` |
| `RECS-LOW`/`REC_DRIFT` | `MONITOR_UNKNOWN` | `PENDING` |

### 12.4. Do Not Alter Rule Outcome Semantics

`BUDGET_TOLERATED` is a **policy-layer interpretation**. Raw rule `result_state` stays `FAIL`. If a dashboard paints tolerated failures green without exposing `failed_rows`, `budget`, `owner`, and `profile_version`, viewers may wrongly believe data quality improved when real defects remain unfixed.

## 13. PostgreSQL: Aggregating Gate Outcomes Across All Batches

### 13.1. Aggregating Flags While Preserving Per-State Counts

```sql
CREATE VIEW dq_gate_rule_summaries AS
SELECT
    batch_id,
    COUNT(*) AS obligation_n,
    COUNT(*) FILTER (
        WHERE gate_class='HARD'
    ) AS hard_obligation_n,
    COUNT(*) FILTER (
        WHERE assessed_state IN (
            'HARD_FAIL_CONFIRMED','BUDGET_EXCEEDED'
        )
    ) AS confirmed_blocker_n,
    COUNT(*) FILTER (
        WHERE assessed_state='REQUIRED_UNKNOWN'
    ) AS required_unknown_n,
    COUNT(*) FILTER (
        WHERE assessed_state='BUDGET_TOLERATED'
    ) AS tolerated_budget_n,
    COUNT(*) FILTER (
        WHERE assessed_state IN (
            'MONITOR_UNKNOWN','MONITOR_FINDING'
        )
    ) AS monitor_warning_n,
    COUNT(*) FILTER (
        WHERE assessed_state IN (
            'HARD_PASS','BUDGET_PASS','MONITOR_PASS'
        )
    ) AS fully_passing_rule_n
FROM dq_gate_rule_assessments
GROUP BY batch_id;
```

`obligation_n` derives from **declared policy**, not `COUNT(*)` over passing rules. `MONITOR_UNKNOWN` remains in the denominator and visible; illustrative policy simply does not treat it as a hard blocker.

### 13.2. Gate Recommendation View

```sql
CREATE VIEW dq_gate_recommendations AS
SELECT
    s.batch_id,s.data_product,s.risk_tier,
    s.expected_partition_n,
    s.captured_partition_n,
    s.expected_rows,s.captured_rows,
    s.missing_partition_n,s.mismatched_partition_n,
    s.source_finalized,s.manifest_verified,
    COALESCE(r.obligation_n,0) AS obligation_n,
    COALESCE(r.confirmed_blocker_n,0)
        AS confirmed_blocker_n,
    COALESCE(r.required_unknown_n,0)
        AS required_unknown_n,
    COALESCE(r.tolerated_budget_n,0)
        AS tolerated_budget_n,
    COALESCE(r.monitor_warning_n,0)
        AS monitor_warning_n,
    CASE
        WHEN COALESCE(r.confirmed_blocker_n,0)>0
            THEN 'BLOCK_CONFIRMED'
        WHEN COALESCE(r.obligation_n,0)=0
            THEN 'UNASSESSED_POLICY_MISSING'
        WHEN NOT s.source_finalized
          OR NOT s.manifest_verified
          OR s.expected_partition_n=0
          OR s.missing_partition_n>0
          OR s.mismatched_partition_n>0
          OR s.captured_rows<>s.expected_rows
            THEN 'UNASSESSED_SOURCE_SCOPE'
        WHEN COALESCE(r.required_unknown_n,0)>0
            THEN 'UNASSESSED_REQUIRED_RULE'
        WHEN COALESCE(r.tolerated_budget_n,0)>0
          OR COALESCE(r.monitor_warning_n,0)>0
            THEN 'REVIEW_REQUIRED_WITH_WARNINGS'
        ELSE 'REVIEW_REQUIRED'
    END AS gate_recommendation
FROM dq_gate_source_assessments AS s
LEFT JOIN dq_gate_rule_summaries AS r
  ON r.batch_id=s.batch_id;
```

**Design highlight:** Starting from `source_assessments` ensures **every batch** remains visible, even one with zero declared rules. `BLOCK_CONFIRMED` takes precedence ahead of missing sources so **known defects are never hidden**, while `missing_partition_n`/`mismatched_partition_n`/`required_unknown_n` keep reporting missing evidence.

### 13.3. Querying Outcomes Across All Four Batches

```sql
SELECT
    batch_id,risk_tier,
    expected_rows,captured_rows,
    confirmed_blocker_n,required_unknown_n,
    tolerated_budget_n,monitor_warning_n,
    gate_recommendation
FROM dq_gate_recommendations
ORDER BY batch_id;
```

Expected output:

| Batch | Confirmed | Required Unknown | Tolerated | Monitor Warning | Gate |
| --- | ---: | ---: | ---: | ---: | --- |
| `PAY-BLOCK` | 2 | 2 | 0 | 0 | **`BLOCK_CONFIRMED`** |
| `PAY-CLEAN` | 0 | 0 | 0 | 0 | **`REVIEW_REQUIRED`** |
| `OPS-DASH` | 0 | 0 | 1 | 1 | **`REVIEW_REQUIRED_WITH_WARNINGS`** |
| `RECS-LOW` | 0 | 0 | 1 | 1 | **`REVIEW_REQUIRED_WITH_WARNINGS`** |

**There is no `AUTO_PUBLISH` state here.** A DQ gate yields only a *next-step recommendation* grounded in evidence; even when automation deploys pre-approved use cases, **policy-as-code versioning, contract scoping, principal authorization, and a separate publication transaction** are still required.

### 13.4. Observing the Difference Between "Blocked" and "Unknown"

Inside `PAY-BLOCK`:

```text
HARD_FAIL_CONFIRMED: PAY_AMOUNT, PAY_UNIQUE
REQUIRED_UNKNOWN:    PAY_ID, PAY_REFERENCE
SOURCE_GAP:          PAY p03 has 980 of 1000
GATE:                BLOCK_CONFIRMED
PUBLISHED:           NO
```

Operators must not strip `REQUIRED_UNKNOWN` from the ticket simply because the gate issued `BLOCK`: clearing amount and uniqueness issues still leaves **20 missing rows and reference verification** unresolved. Fixing known errors without closing evidence gaps moves the batch from `BLOCK` to **`UNASSESSED`**, never straight to `PASS`.

## 14. Verifying Sources by Identity, Not Just Row Counts

### 14.1. Count Matching Is Insufficient

A partition expecting 1,000 source event IDs with 1,000 captured rows can still **miss `E-555`** while **duplicating `E-444`**. Counting 1,000 does not prove completeness. With an authoritative source identity list, run two reconciliation queries:

```sql
-- Template only; authoritative tables below are
-- conceptual and are NOT part of the executable fixture.
-- Expected minus observed source-event identities:
SELECT e.batch_id,e.source_event_id
FROM expected_source_ids AS e
LEFT JOIN observed_source_ids AS o
  ON o.batch_id=e.batch_id
 AND o.source_event_id=e.source_event_id
WHERE e.batch_id='PAY-BLOCK'
  AND o.source_event_id IS NULL;
```

```sql
-- Unexpected observed source IDs:
SELECT o.batch_id,o.source_event_id
FROM observed_source_ids AS o
LEFT JOIN expected_source_ids AS e
  ON e.batch_id=o.batch_id
 AND e.source_event_id=o.source_event_id
WHERE o.batch_id='PAY-BLOCK'
  AND e.source_event_id IS NULL;
```

**`expected_source_ids` and `observed_source_ids` illustrate SQL anti-join patterns only** and are not instantiated in the fixture. Production must rely on **authentic producer/source manifest evidence**—never derive the expected set from the observed table itself and proclaim a match.

### 14.2. Never Substitute Summed Amounts for Key Identity Reconciliation

Duplicating a zero-value transaction leaves sum of amounts unchanged. One missing `50,000` row plus one spurious `+50,000` row also leaves totals balanced. Verify **per-key counts, event source identities, unique/replay semantics, and amount fidelity** at grain.

### 14.3. Coverage Rules Require Explicit Expected Populations

`PAY_REFERENCE` only evaluated `3,970/4,000` rows, reporting `failed_rows=0`. A dashboard computing `1 - 0/3970 = 100%` creates a **false pass**. Correct reporting states:

```text
known reference rejects:          0
conclusively evaluated rows:     3,970
expected source rows:            4,000
unresolved:                         30
release-grade reference verdict: UNASSESSED
```

For group-level rules (uniqueness/joins/reconciliation), `expected_eval_rows` may **not equal raw source row counts**. Production systems track **unit/grain and expected checks** (keys, groups, partitions, pairs) per rule; this fixture simplifies using row-based counts without claiming identical semantics for every rule type.

## 15. Approval Mechanisms and Versioned Publication

### 15.1. Gate Recommendations Do Not Self-Authorize

A complete release decision requires at minimum:

```text
batch_id + data product + expected consumer scope
source snapshot, manifest and watermarks
policy/rule/evaluator versions
all required rule results and evidence refs
gate recommendation and unresolved findings
risk owner + DQ owner approvals
valid_from/expiry/conditions
publication version and rollback reference
downstream consumer acknowledgement where necessary
```

Under `REVIEW_REQUIRED`, the engine states only that declared obligations passed within the evidenced scope; the **business owner must still approve**, and release authority resides in an authorized principal/service. When warnings exist, approvals must document residual risk, exposure, and remediation plans.

### 15.2. Illustrative Time-Bounded Approval Tables

```sql
CREATE TABLE dq_gate_approvals (
    batch_id              TEXT NOT NULL
        REFERENCES dq_gate_batches(batch_id),
    approval_id            TEXT NOT NULL,
    gate_recommendation    TEXT NOT NULL
        CHECK (gate_recommendation IN (
            'REVIEW_REQUIRED',
            'REVIEW_REQUIRED_WITH_WARNINGS'
        )),
    decision_evidence_ref TEXT NOT NULL,
    approved_by_role      TEXT NOT NULL,
    approved_at           TIMESTAMPTZ NOT NULL,
    expires_at            TIMESTAMPTZ NOT NULL,
    approved_scope_ref    TEXT NOT NULL,
    residual_risk_ref     TEXT NOT NULL,
    approval_state        TEXT NOT NULL
        CHECK (approval_state IN (
            'PENDING','APPROVED','REJECTED','REVOKED'
        )),
    PRIMARY KEY (batch_id,approval_id),
    CHECK (expires_at>approved_at)
);

CREATE TABLE dq_gate_publications (
    publication_id       TEXT PRIMARY KEY,
    batch_id             TEXT NOT NULL,
    approval_id          TEXT NOT NULL,
    publication_version  TEXT NOT NULL,
    source_snapshot_ref  TEXT NOT NULL,
    evidence_ref         TEXT NOT NULL,
    published_at         TIMESTAMPTZ NOT NULL,
    publication_state    TEXT NOT NULL
        CHECK (publication_state IN (
            'PUBLISHED','RETRACTED','SUPERSEDED'
        )),
    UNIQUE (batch_id,publication_version),
    FOREIGN KEY (batch_id,approval_id)
        REFERENCES dq_gate_approvals(
            batch_id,approval_id
        )
);
```

**No `INSERT`s into these two tables exist in the fixture by design.** Running the SQL publishes no batch. These constraints guard **schema shape only**; **they do not enforce** that an approval is genuinely `APPROVED`, unexpired, matching the exact evidence digest, and aligned with an unchanged gate recommendation. Production needs an **authorization boundary and transactional release service** that re-validates policy/state right before publication, defeats TOCTOU races, and audits approvers.

### 15.3. Never Issue Perpetual Approvals

A waiver "approved last year" does not authorize today's source snapshot. Approvals need **scope, expiry, owner, evidence version, and revocation paths**, especially as business risk rises or new consumers subscribe. Re-evaluate whenever sources, schemas, or rule versions change.

### 15.4. Four Distinct Post-Gate Actions

| Outcome | Typical Action | Must Never Do |
| --- | --- | --- |
| `BLOCK_CONFIRMED` | Quarantine, incident, fix/replay, hold previous approved version | Auto-override critical violation |
| `UNASSESSED_*` | Gather missing source/evidence, retry checks, hold release | Report `PASS` because `fail=0` |
| `REVIEW_REQUIRED_WITH_WARNINGS` | Review residual risk, consumer limits, expiry, remediation | Hide warnings from dashboards |
| `REVIEW_REQUIRED` | Standard approval or policy-approved automation | Treat a preview build as published |

## 16. Exceptions, Waivers, and Conditional Publication

### 16.1. Exceptions Are Not Rule Kill Switches

Every valid exception must answer:

- **What failed?** Rule ID/version, finding count, source scope.
- **Why is usage acceptable?** Actual impact evaluated by the risk-bearing owner.
- **Who has authority to sign off?** Risk owner, DQ owner, compliance/security when warranted.
- **Who, where, and until when?** Consumer scope, region, temporal cutoff, expiry.
- **What safeguards stay active?** Fallbacks, controlled row suppression, no-writeback, read-only labels, monitoring, manual checks.
- **How will it be fixed permanently?** Ticket, owner, SLO, rollback/revoke plan.

**Never downgrade a `HARD` rule into `BUDGET`** after defects appear. If an extraordinary legal/executive exception to a critical obligation is warranted, handle it through a **separate authorized governance process with full audit**, never a code flag that flips `FAIL` to `PASS`.

### 16.2. Partial Publication Along Authoritative Boundaries

Suppose a batch contains 100 partitions: 99 are complete and 1 is missing. May you release the 99? **A bare `99%` cannot answer that.** Check:

- Can business keys, uniqueness, or reconciliation rules **cross partition boundaries**?
- Can consumers handle **partial completeness** without making wrong financial decisions?
- Does output attach `PARTIAL_SCOPE`, included/excluded partitions, expected coverage, expiry, and usage restrictions?
- Can an authoritative source attest that **those 99 partitions are finalized**?
- Can downstream users **detect missing data** instead of consuming it as a full dataset?
- Are rollback and replay defined for when the missing partition arrives?

In payments, **cross-partition uniqueness** and reconciliation mean missing partition 100 can invalidate the "99 clean partitions." Never split batches simply to bypass critical gates. For non-critical content products, partial previews may be permitted **inside isolated consumer scopes**, clearly labeled and separate from approved production releases.

### 16.3. Hold-Last-Good Does Not Mean Stale Data Stays Valid Forever

When a new batch hits `BLOCK`, consumers may retain the **previous approved version** if policy permits. Still evaluate:

- Freshness bounds and business event-time windows.
- Which rule broke, and whether it proves the prior version was already flawed.
- Whether consumers are alerted they are reading **stale-but-approved** data.
- Whether regulatory/settlement deadlines require halting consumption rather than serving stale artifacts.

Never display `"service healthy"` merely because APIs keep serving old versions. Surface `last_approved_version`, `staleness`, and `current_batch_blocked`.

## 17. Before Moving Gates to Production

### 17.1. Cross-Team Contract Alignment

| Responsible Role | What Must Be Approved |
| --- | --- |
| Source/producer owner | Manifest, version/cutoff, expected IDs, and correction workflow |
| Data product owner | Grain, consumer use cases, harm severity, and quality SLO |
| DQ rule owner | Expected rules, logic, versions, evidence, and false positive/negative rates |
| Data platform owner | Scheduler, retries, checkpoints, idempotency, rollback, and telemetry |
| Risk/compliance/security | `HARD` obligations, exceptions, protected data, approvals |
| Consumer owner | Fallback behavior on `BLOCK`/`UNASSESSED`/`PARTIAL`/stale and alerts |

If a rule is `HARD` yet downstream consumers **have no fallback on `BLOCK`**, that is a **design risk to resolve before launch**, not a reason to drop the rule.

### 17.2. Four Rollout Modes by Confidence Level

```text
SHADOW_ONLY:
  compute gate, never block / never publish by itself

CANARY:
  limited approved scope, compare with baseline controls

ENFORCED:
  policy-aware hold/approval/release; evidence and rollback

EMERGENCY_RECOVERY:
  predefined incident plan, human roles,
  no silent bypass of critical requirements
```

Moving `SHADOW_ONLY → ENFORCED` requires tracking **false blocks, false passes, decision stability, source completeness, and consumer impact**, not merely rule counts. A shadow gate passing 99% of runs can still be unacceptable if the remaining 1% holds critical transactions.

### 17.3. Publication Must Bind to the Exact Evaluation

When the same batch ID replays, the source snapshot or rule version may change. Prior approval **never transfers automatically** across runs. Require a **`decision_evidence_ref`/digest** and transactional verification that publication matches the approved snapshot and policy. A `batch_id` key alone cannot enforce this.

## 18. Gate Failure and Recovery Runbooks

### 18.1. Confirmed HARD FAIL

1. Record `incident_id, batch_id, policy/rule version, source snapshot, failure evidence`.
2. **Prevent new publication** within scope; decide whether prior approved artifacts remain valid or require retraction.
3. Verify source completeness, evaluator correctness, and authoritative source records.
4. Separate **source data bugs** from **false-positive rule bugs** using concrete evidence.
5. Quarantine faulty rows/groups rather than hacking curated tables directly.
6. Have the source owner fix upstream via a **new source version/correction event** or deterministic approved mapping.
7. Re-evaluate expected rules over the new pinned snapshot, preserving prior attempts.
8. Obtain fresh approval; publish a **versioned artifact** and audit downstream systems.
9. Add regression tests to prevent recurrence.

### 18.2. Rule PENDING or ERROR

1. Diagnose timeout, missing source reference, parser crash, permissions, or compute contention.
2. Keep `UNASSESSED_REQUIRED_RULE` whenever a mandatory rule is affected and no confirmed blocker exists yet.
3. Retry with **bounded exponential backoff and jitter** to prevent retry storms on struggling reference services.
4. Use snapshot fallbacks only when **explicitly approved with freshness/scope limits**.
5. Never flip to `PASS` simply because `failed_rows=0` during an error.
6. Inspect `attempt_no`, source snapshot, rule version, and compare-on-retry checks.
7. Past deadlines, escalate per risk tier and consumer impact—never force-pass.

### 18.3. SOURCE_INCOMPLETE

1. Reconcile expected manifests against captured partitions, hashes, and offsets.
2. Separate missing event IDs, row count mismatches, and delayed partitions.
3. Check ingestion lag, DLQs, retention horizons, producer outages, and backfills.
4. Replay sources **idempotently** so duplicates are not created.
5. Keep completeness gates computed against **source authority**, not observed totals.
6. Once sources arrive, re-evaluate critical rules across the **same finalized scope**.

### 18.4. Rising BUDGET Failures

Suppose `RECS-LOW`/`REC_CATEGORY` rises from `120/3000` to `180/3000 = 6%`, breaching the `5%` allowance:

```text
old: 120/3000 = 4% -> BUDGET_TOLERATED
new: 180/3000 = 6% -> BUDGET_EXCEEDED
gate: BLOCK_CONFIRMED (unless separate authorized policy)
```

Never fix this by hot-bumping the budget `5% → 7%` at runtime without a **policy version, source-owner risk review, and controlled rollout**. Investigate distribution shifts, producer mappings, reference sets, and consumer impact first. Tolerance caps manage bounded risk—they do not exist to rubber-stamp ongoing drift.

## 19. Java 17: Independent Risk Gate Decision Engine

The example below uses plain JDK 17, modeling the **exact same four batches, 9 expected partitions, 13 obligations, and 13 results** as the PostgreSQL fixture. The program:

- Reads no real database or source, makes zero network calls, and triggers no publish.
- Separates `HARD`/`BUDGET`/`MONITOR` and `PASS`/`FAIL`/`PENDING`/`ERROR`/`NOT_RUN` enums.
- Computes completeness from the expected partition inventory, **not** from existing results.
- Binds results against **snapshot/policy/rule versions** before evaluating.
- Prioritizes **confirmed failures** ahead of unresolved or missing evidence.
- Tracks source gap, required unknown, budget tolerated, and monitor warning flags independently.
- Verifies that `REVIEW_REQUIRED` remains purely a **recommendation**, never an approval.
- Runs several negative mutation tests without modifying production data.

### 19.1. Java 17 — Data and Policy Definitions

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class RiskBasedDqGateDemo {
    enum Mode { HARD, BUDGET, MONITOR }
    enum State { PASS, FAIL, PENDING, ERROR, NOT_RUN }

    enum RuleDecision {
        HARD_PASS,
        HARD_FAIL_CONFIRMED,
        BUDGET_PASS,
        BUDGET_TOLERATED,
        BUDGET_EXCEEDED,
        MONITOR_PASS,
        MONITOR_FINDING,
        MONITOR_UNKNOWN,
        REQUIRED_UNKNOWN
    }

    enum GateDecision {
        BLOCK_CONFIRMED,
        UNASSESSED_POLICY_MISSING,
        UNASSESSED_SOURCE_SCOPE,
        UNASSESSED_REQUIRED_RULE,
        REVIEW_REQUIRED_WITH_WARNINGS,
        REVIEW_REQUIRED
    }

    record Batch(
        String id,
        String product,
        String tier,
        String policyVersion,
        String sourceSnapshot,
        boolean sourceFinalized,
        boolean manifestVerified
    ) {}

    record ExpectedPartition(
        String batchId,
        String partitionId,
        long expectedRows
    ) {}

    record CapturedPartition(
        String batchId,
        String partitionId,
        long capturedRows
    ) {}

    record Obligation(
        String batchId,
        String ruleId,
        String ruleVersion,
        Mode mode,
        long expectedEvaluationRows,
        int maxFailureBasisPoints
    ) {}

    record Evaluation(
        String batchId,
        String ruleId,
        int attempt,
        String sourceSnapshot,
        String policyVersion,
        String ruleVersion,
        State state,
        long evaluatedRows,
        long failedRows
    ) {}

    record SourceAudit(
        int expectedPartitions,
        int capturedPartitions,
        long expectedRows,
        long capturedRows,
        int missingPartitions,
        int mismatchPartitions,
        int unexpectedPartitions,
        boolean complete
    ) {}

    record GateResult(
        String batchId,
        GateDecision decision,
        SourceAudit source,
        int obligations,
        int confirmedBlockers,
        int requiredUnknown,
        int budgetTolerated,
        int monitorWarnings
    ) {}

    static final String POLICY="risk-demo-v1";

    static List<Batch> fixtureBatches() {
        return List.of(
            new Batch(
                "PAY-BLOCK","PAYMENTS","HIGH",POLICY,
                "synthetic:pay-block-snapshot",true,true
            ),
            new Batch(
                "PAY-CLEAN","PAYMENTS","HIGH",POLICY,
                "synthetic:pay-clean-snapshot",true,true
            ),
            new Batch(
                "OPS-DASH","OPERATIONS_DASHBOARD","MEDIUM",
                POLICY,"synthetic:dash-snapshot",true,true
            ),
            new Batch(
                "RECS-LOW","RECOMMENDATIONS","LOW",
                POLICY,"synthetic:recs-snapshot",true,true
            )
        );
    }

    static List<ExpectedPartition> expectedPartitions() {
        return List.of(
            new ExpectedPartition("PAY-BLOCK","p01",1000),
            new ExpectedPartition("PAY-BLOCK","p02",1000),
            new ExpectedPartition("PAY-BLOCK","p03",1000),
            new ExpectedPartition("PAY-BLOCK","p04",1000),
            new ExpectedPartition("PAY-CLEAN","p01",100),
            new ExpectedPartition("OPS-DASH","p01",500),
            new ExpectedPartition("OPS-DASH","p02",500),
            new ExpectedPartition("RECS-LOW","p01",1500),
            new ExpectedPartition("RECS-LOW","p02",1500)
        );
    }

    static List<CapturedPartition> capturedPartitions() {
        return List.of(
            new CapturedPartition("PAY-BLOCK","p01",1000),
            new CapturedPartition("PAY-BLOCK","p02",1000),
            new CapturedPartition("PAY-BLOCK","p03",980),
            new CapturedPartition("PAY-BLOCK","p04",1000),
            new CapturedPartition("PAY-CLEAN","p01",100),
            new CapturedPartition("OPS-DASH","p01",500),
            new CapturedPartition("OPS-DASH","p02",500),
            new CapturedPartition("RECS-LOW","p01",1500),
            new CapturedPartition("RECS-LOW","p02",1500)
        );
    }

    static List<Obligation> obligations() {
        return List.of(
            new Obligation(
                "PAY-BLOCK","PAY_ID","v1",
                Mode.HARD,4000,0
            ),
            new Obligation(
                "PAY-BLOCK","PAY_AMOUNT","v1",
                Mode.HARD,4000,0
            ),
            new Obligation(
                "PAY-BLOCK","PAY_REFERENCE","v1",
                Mode.HARD,4000,0
            ),
            new Obligation(
                "PAY-BLOCK","PAY_UNIQUE","v1",
                Mode.HARD,4000,0
            ),
            new Obligation(
                "PAY-CLEAN","CLEAN_ID","v1",
                Mode.HARD,100,0
            ),
            new Obligation(
                "PAY-CLEAN","CLEAN_AMOUNT","v1",
                Mode.HARD,100,0
            ),
            new Obligation(
                "OPS-DASH","DASH_SCHEMA","v1",
                Mode.HARD,1000,0
            ),
            new Obligation(
                "OPS-DASH","DASH_KPI","v1",
                Mode.HARD,1000,0
            ),
            new Obligation(
                "OPS-DASH","DASH_LABEL","v1",
                Mode.BUDGET,1000,100
            ),
            new Obligation(
                "OPS-DASH","DASH_LINEAGE","v1",
                Mode.MONITOR,1000,0
            ),
            new Obligation(
                "RECS-LOW","REC_ID","v1",
                Mode.HARD,3000,0
            ),
            new Obligation(
                "RECS-LOW","REC_CATEGORY","v1",
                Mode.BUDGET,3000,500
            ),
            new Obligation(
                "RECS-LOW","REC_DRIFT","v1",
                Mode.MONITOR,3000,0
            )
        );
    }

    static String snapshot(String batchId) {
        return switch (batchId) {
            case "PAY-BLOCK" ->
                "synthetic:pay-block-snapshot";
            case "PAY-CLEAN" ->
                "synthetic:pay-clean-snapshot";
            case "OPS-DASH" ->
                "synthetic:dash-snapshot";
            case "RECS-LOW" ->
                "synthetic:recs-snapshot";
            default -> throw new IllegalArgumentException(
                "Unknown fixture batch "+batchId
            );
        };
    }

    static Evaluation eval(
        String batchId,String ruleId,State state,
        long evaluated,long failed
    ) {
        return new Evaluation(
            batchId,ruleId,1,snapshot(batchId),
            POLICY,"v1",state,evaluated,failed
        );
    }

    static List<Evaluation> evaluations() {
        return List.of(
            eval("PAY-BLOCK","PAY_ID",State.PASS,3980,0),
            eval("PAY-BLOCK","PAY_AMOUNT",State.FAIL,3980,2),
            eval("PAY-BLOCK","PAY_REFERENCE",State.PENDING,3970,0),
            eval("PAY-BLOCK","PAY_UNIQUE",State.FAIL,3980,1),
            eval("PAY-CLEAN","CLEAN_ID",State.PASS,100,0),
            eval("PAY-CLEAN","CLEAN_AMOUNT",State.PASS,100,0),
            eval("OPS-DASH","DASH_SCHEMA",State.PASS,1000,0),
            eval("OPS-DASH","DASH_KPI",State.PASS,1000,0),
            eval("OPS-DASH","DASH_LABEL",State.FAIL,1000,8),
            eval("OPS-DASH","DASH_LINEAGE",State.ERROR,0,0),
            eval("RECS-LOW","REC_ID",State.PASS,3000,0),
            eval("RECS-LOW","REC_CATEGORY",State.FAIL,3000,120),
            eval("RECS-LOW","REC_DRIFT",State.PENDING,0,0)
        );
    }

    static String partitionKey(
        String batchId,String partitionId
    ) {
        return batchId+"::"+partitionId;
    }

    static String ruleKey(
        String batchId,String ruleId
    ) {
        return batchId+"::"+ruleId;
    }

    static SourceAudit auditSource(
        Batch batch,
        List<ExpectedPartition> expected,
        List<CapturedPartition> captured
    ) {
        Map<String,Long> expectedMap=new HashMap<>();
        Map<String,Long> capturedMap=new HashMap<>();
        long totalExpected=0;
        long totalCaptured=0;

        for (ExpectedPartition p:expected) {
            if (!p.batchId().equals(batch.id())) continue;
            String k=partitionKey(
                p.batchId(),p.partitionId()
            );
            if (p.expectedRows()<0
                || expectedMap.putIfAbsent(
                    k,p.expectedRows()
                )!=null) {
                throw new IllegalArgumentException(
                    "Invalid/duplicate expected partition: "+k
                );
            }
            totalExpected+=p.expectedRows();
        }

        for (CapturedPartition p:captured) {
            if (!p.batchId().equals(batch.id())) continue;
            String k=partitionKey(
                p.batchId(),p.partitionId()
            );
            if (p.capturedRows()<0
                || capturedMap.putIfAbsent(
                    k,p.capturedRows()
                )!=null) {
                throw new IllegalArgumentException(
                    "Invalid/duplicate captured partition: "+k
                );
            }
            totalCaptured+=p.capturedRows();
        }

        int missing=0;
        int mismatched=0;
        int unexpected=0;
        for (var entry:expectedMap.entrySet()) {
            Long got=capturedMap.get(entry.getKey());
            if (got==null) {
                missing++;
            } else if (!got.equals(entry.getValue())) {
                mismatched++;
            }
        }
        for (String key:capturedMap.keySet()) {
            if (!expectedMap.containsKey(key)) {
                unexpected++;
            }
        }

        boolean complete =
            batch.sourceFinalized()
            && batch.manifestVerified()
            && !expectedMap.isEmpty()
            && missing==0
            && mismatched==0
            && unexpected==0
            && totalExpected==totalCaptured;

        return new SourceAudit(
            expectedMap.size(),capturedMap.size(),
            totalExpected,totalCaptured,
            missing,mismatched,unexpected,complete
        );
    }

    static RuleDecision unknownFor(Mode mode) {
        return mode==Mode.MONITOR
            ? RuleDecision.MONITOR_UNKNOWN
            : RuleDecision.REQUIRED_UNKNOWN;
    }

    static boolean exceedsBudget(
        long failed,long expected,int maxBp
    ) {
        // Avoid long overflow in general-purpose code.
        java.math.BigInteger left =
            java.math.BigInteger.valueOf(failed)
                .multiply(
                    java.math.BigInteger.valueOf(10000)
                );
        java.math.BigInteger right =
            java.math.BigInteger.valueOf(expected)
                .multiply(
                    java.math.BigInteger.valueOf(maxBp)
                );
        return left.compareTo(right)>0;
    }

    static RuleDecision assessRule(
        Batch batch,Obligation o,Evaluation e
    ) {
        if (e==null) {
            return unknownFor(o.mode());
        }
        if (!e.sourceSnapshot().equals(
                batch.sourceSnapshot()
            )
            || !e.policyVersion().equals(
                batch.policyVersion()
            )
            || !e.ruleVersion().equals(
                o.ruleVersion()
            )
            || e.evaluatedRows()<0
            || e.failedRows()<0
            || e.failedRows()>e.evaluatedRows()
            || e.evaluatedRows()
                >o.expectedEvaluationRows()
            || (e.state()==State.PASS
                && e.failedRows()!=0)
            || (e.state()==State.FAIL
                && e.failedRows()==0)) {
            return unknownFor(o.mode());
        }

        // Known HARD failures block regardless of
        // whether remaining rows/rules were evaluated.
        if (o.mode()==Mode.HARD
            && e.state()==State.FAIL
            && e.failedRows()>0) {
            return RuleDecision.HARD_FAIL_CONFIRMED;
        }
        // More confirmed failures than allowed budget
        // is already a sufficient blocker.
        if (o.mode()==Mode.BUDGET
            && e.state()==State.FAIL
            && exceedsBudget(
                e.failedRows(),
                o.expectedEvaluationRows(),
                o.maxFailureBasisPoints()
            )) {
            return RuleDecision.BUDGET_EXCEEDED;
        }

        if (e.state()==State.ERROR
            || e.state()==State.PENDING
            || e.state()==State.NOT_RUN
            || e.evaluatedRows()
                !=o.expectedEvaluationRows()) {
            return unknownFor(o.mode());
        }

        if (o.mode()==Mode.HARD) {
            return e.state()==State.PASS
                ? RuleDecision.HARD_PASS
                : RuleDecision.REQUIRED_UNKNOWN;
        }
        if (o.mode()==Mode.BUDGET) {
            return e.state()==State.PASS
                ? RuleDecision.BUDGET_PASS
                : RuleDecision.BUDGET_TOLERATED;
        }
        return e.state()==State.PASS
            ? RuleDecision.MONITOR_PASS
            : e.state()==State.FAIL
                ? RuleDecision.MONITOR_FINDING
                : RuleDecision.MONITOR_UNKNOWN;
    }

    static Map<String,Evaluation> latest(
        List<Evaluation> evaluations
    ) {
        Map<String,Evaluation> byRule=new HashMap<>();
        for (Evaluation e:evaluations) {
            String k=ruleKey(e.batchId(),e.ruleId());
            if (e.attempt()<=0) {
                throw new IllegalArgumentException(
                    "Invalid attempt "+k
                );
            }
            Evaluation old=byRule.get(k);
            if (old==null || e.attempt()>old.attempt()) {
                byRule.put(k,e);
            } else if (e.attempt()==old.attempt()) {
                throw new IllegalArgumentException(
                    "Conflicting same-attempt evaluation "+k
                );
            }
        }
        return byRule;
    }

    static GateResult decide(
        Batch batch,
        List<ExpectedPartition> expected,
        List<CapturedPartition> captured,
        List<Obligation> obligations,
        List<Evaluation> evaluations
    ) {
        SourceAudit src=auditSource(
            batch,expected,captured
        );
        Map<String,Evaluation> results=latest(evaluations);

        int n=0;
        int blockers=0;
        int requiredUnknown=0;
        int tolerated=0;
        int monitorWarnings=0;
        Set<String> obligationsSeen=new HashSet<>();

        for (Obligation o:obligations) {
            if (!o.batchId().equals(batch.id())) continue;
            String k=ruleKey(o.batchId(),o.ruleId());
            if (!obligationsSeen.add(k)) {
                throw new IllegalArgumentException(
                    "Duplicate rule obligation "+k
                );
            }
            n++;
            if (o.expectedEvaluationRows()<=0
                || o.maxFailureBasisPoints()<0
                || o.maxFailureBasisPoints()>10000
                || (o.mode()!=Mode.BUDGET
                    && o.maxFailureBasisPoints()!=0)) {
                throw new IllegalArgumentException(
                    "Invalid rule policy "+k
                );
            }
            RuleDecision rd=assessRule(
                batch,o,results.get(k)
            );
            switch (rd) {
                case HARD_FAIL_CONFIRMED,
                     BUDGET_EXCEEDED -> blockers++;
                case REQUIRED_UNKNOWN -> requiredUnknown++;
                case BUDGET_TOLERATED -> tolerated++;
                case MONITOR_UNKNOWN,
                     MONITOR_FINDING -> monitorWarnings++;
                default -> { }
            }
        }

        GateDecision decision;
        if (blockers>0) {
            decision=GateDecision.BLOCK_CONFIRMED;
        } else if (n==0) {
            decision=GateDecision.UNASSESSED_POLICY_MISSING;
        } else if (!src.complete()) {
            decision=GateDecision.UNASSESSED_SOURCE_SCOPE;
        } else if (requiredUnknown>0) {
            decision=GateDecision.UNASSESSED_REQUIRED_RULE;
        } else if (tolerated>0 || monitorWarnings>0) {
            decision=GateDecision.REVIEW_REQUIRED_WITH_WARNINGS;
        } else {
            decision=GateDecision.REVIEW_REQUIRED;
        }
        return new GateResult(
            batch.id(),decision,src,n,
            blockers,requiredUnknown,
            tolerated,monitorWarnings
        );
    }

    static void expect(
        String label,Object actual,Object expected
    ) {
        if (!Objects.equals(actual,expected)) {
            throw new AssertionError(
                label+": expected="+expected
                +" actual="+actual
            );
        }
    }

    static Batch getBatch(
        List<Batch> batches,String id
    ) {
        return batches.stream()
            .filter(b -> b.id().equals(id))
            .findFirst()
            .orElseThrow();
    }

    public static void main(String[] args) {
        List<Batch> batches=fixtureBatches();
        List<ExpectedPartition> expected=
            expectedPartitions();
        List<CapturedPartition> captured=
            capturedPartitions();
        List<Obligation> rules=obligations();
        List<Evaluation> results=evaluations();

        Map<String,GateResult> decisions=new HashMap<>();
        for (Batch b:batches) {
            GateResult g=decide(
                b,expected,captured,rules,results
            );
            decisions.put(b.id(),g);
            System.out.printf(
                "%s [%s] source=%d/%d "
                +"parts=%d/%d blockers=%d unknown=%d "
                +"tolerated=%d monitor=%d -> %s%n",
                b.id(),b.tier(),
                g.source().capturedRows(),
                g.source().expectedRows(),
                g.source().capturedPartitions(),
                g.source().expectedPartitions(),
                g.confirmedBlockers(),
                g.requiredUnknown(),
                g.budgetTolerated(),
                g.monitorWarnings(),
                g.decision()
            );
        }

        GateResult blocked=decisions.get("PAY-BLOCK");
        expect(
            "PAY-BLOCK gate",blocked.decision(),
            GateDecision.BLOCK_CONFIRMED
        );
        expect(
            "PAY-BLOCK known HARD failures",
            blocked.confirmedBlockers(),2
        );
        expect(
            "PAY-BLOCK required unresolved",
            blocked.requiredUnknown(),2
        );
        expect(
            "PAY-BLOCK expected source",
            blocked.source().expectedRows(),4000L
        );
        expect(
            "PAY-BLOCK captured source",
            blocked.source().capturedRows(),3980L
        );
        expect(
            "PAY-BLOCK mismatched partitions",
            blocked.source().mismatchPartitions(),1
        );
        expect(
            "PAY-CLEAN recommendation",
            decisions.get("PAY-CLEAN").decision(),
            GateDecision.REVIEW_REQUIRED
        );
        expect(
            "DASH recommendation",
            decisions.get("OPS-DASH").decision(),
            GateDecision.REVIEW_REQUIRED_WITH_WARNINGS
        );
        expect(
            "RECS recommendation",
            decisions.get("RECS-LOW").decision(),
            GateDecision.REVIEW_REQUIRED_WITH_WARNINGS
        );
        expect(
            "DASH tolerated budget count",
            decisions.get("OPS-DASH").budgetTolerated(),1
        );
        expect(
            "RECS tolerated budget count",
            decisions.get("RECS-LOW").budgetTolerated(),1
        );

        // Mutation 1: remove mandatory result.
        List<Evaluation> absentClean=new ArrayList<>(results);
        absentClean.removeIf(
            e -> e.batchId().equals("PAY-CLEAN")
                && e.ruleId().equals("CLEAN_AMOUNT")
        );
        expect(
            "Missing mandatory result cannot PASS",
            decide(
                getBatch(batches,"PAY-CLEAN"),
                expected,captured,rules,absentClean
            ).decision(),
            GateDecision.UNASSESSED_REQUIRED_RULE
        );

        // Mutation 2: exceed REC_CATEGORY's 5% budget.
        List<Evaluation> overBudget=new ArrayList<>(results);
        overBudget.removeIf(
            e -> e.batchId().equals("RECS-LOW")
                && e.ruleId().equals("REC_CATEGORY")
        );
        overBudget.add(
            eval(
                "RECS-LOW","REC_CATEGORY",
                State.FAIL,3000,180
            )
        );
        expect(
            "6% category failure blocks",
            decide(
                getBatch(batches,"RECS-LOW"),
                expected,captured,rules,overBudget
            ).decision(),
            GateDecision.BLOCK_CONFIRMED
        );

        // Mutation 3: result belongs to another snapshot.
        List<Evaluation> wrongSnapshot=new ArrayList<>(results);
        wrongSnapshot.removeIf(
            e -> e.batchId().equals("OPS-DASH")
                && e.ruleId().equals("DASH_SCHEMA")
        );
        wrongSnapshot.add(
            new Evaluation(
                "OPS-DASH","DASH_SCHEMA",1,
                "synthetic:WRONG-snapshot",
                POLICY,"v1",State.PASS,1000,0
            )
        );
        expect(
            "Cross-snapshot result not accepted",
            decide(
                getBatch(batches,"OPS-DASH"),
                expected,captured,rules,wrongSnapshot
            ).decision(),
            GateDecision.UNASSESSED_REQUIRED_RULE
        );

        // Mutation 4: captured partition not in manifest.
        List<CapturedPartition> unexpected=new ArrayList<>(captured);
        unexpected.add(
            new CapturedPartition("PAY-CLEAN","p99",10)
        );
        expect(
            "Unknown source partition not ignored",
            decide(
                getBatch(batches,"PAY-CLEAN"),
                expected,unexpected,rules,results
            ).decision(),
            GateDecision.UNASSESSED_SOURCE_SCOPE
        );

        // Mutation 5: no declared policy obligations.
        List<Obligation> missingPolicy=new ArrayList<>(rules);
        missingPolicy.removeIf(
            o -> o.batchId().equals("PAY-CLEAN")
        );
        expect(
            "Zero obligations not treated as PASS",
            decide(
                getBatch(batches,"PAY-CLEAN"),
                expected,captured,missingPolicy,results
            ).decision(),
            GateDecision.UNASSESSED_POLICY_MISSING
        );

        System.out.println(
            "Gate logic verified on the synthetic fixture. "
            +"No batch was approved or published."
        );
    }
}
```

### 19.2. Illustrative Program Output

```text
PAY-BLOCK [HIGH] source=3980/4000 parts=4/4
  blockers=2 unknown=2 tolerated=0 monitor=0
  -> BLOCK_CONFIRMED

PAY-CLEAN [HIGH] source=100/100 parts=1/1
  blockers=0 unknown=0 tolerated=0 monitor=0
  -> REVIEW_REQUIRED

OPS-DASH [MEDIUM] source=1000/1000 parts=2/2
  blockers=0 unknown=0 tolerated=1 monitor=1
  -> REVIEW_REQUIRED_WITH_WARNINGS

RECS-LOW [LOW] source=3000/3000 parts=2/2
  blockers=0 unknown=0 tolerated=1 monitor=1
  -> REVIEW_REQUIRED_WITH_WARNINGS

Gate logic verified on the synthetic fixture.
No batch was approved or published.
```

The program actually prints each summary on **one single line**, wrapped above for readability. It exercises three critical branches—**missing mandatory result**, **soft failure exceeding budget**, and **wrong-snapshot result**—alongside two mutations for **unexpected partition** and **empty policy obligations**.

### 19.3. Limitations of the Java Demo

- Counts, policies, and source references are hardcoded; there is no live producer signature or manifest authority.
- Java selects the highest attempt number and **does not model advanced cutoffs or immutable revisions** as SQL does; real systems need source snapshot fencing and audit trails.
- `expectedEvaluationRows` uses **rows** as its unit in this example; large-scale uniqueness or reconciliation rules may require **keys, groups, or partitions**.
- Durable storage, offset checkpoints, concurrent workers, publisher transactions, approval authentication, incident tickets, and downstream consumers are omitted.
- `BigInteger` prevents `long` overflow in budget comparisons, though accumulating source totals still uses `long` and needs overflow guards in production.
- **Risk tier does not dynamically generate thresholds at runtime**: obligations encode policies pre-selected by owners. If an important obligation is missing relative to the real contract, the engine **cannot detect that omission on its own**—authoritative policy-manifest reconciliation is required.

**Specifically:** This is a **decision simulator**, not a certification of business correctness for real policies or production execution. Per curriculum standards, subject-matter QA and live runtime testing are evaluated separately; the output above is **expected from the fixture**, not a live production run log.

## 20. Error Budgets Require Sub-Caps and Risk Segmentation

### 20.1. One Aggregate Cap Fails to Protect Every Cohort

Suppose `REC_CATEGORY` permits 5% over 3,000 rows. If all 120 errors belong to **one sensitive product category** or **a small tenant with only 120 rows**, a 4% global rate masks a 100% failure in that subgroup.

A tighter policy adds:

```text
global category invalid share <= 5%
AND per-tenant invalid share <= approved per-tenant budget
AND regulated category invalid share == 0
AND source completeness == 100%
AND all mandatory IDs/privacy rules PASS
AND monitor-only deviations disclosed
```

Every clause carries its own **unit, slice, authoritative denominator, owner, and revision**. Never extend an error budget to security or billing correctness simply because a pipeline is labeled `LOW` on another axis.

### 20.2. Remaining Data Budget Differs From Uptime SLO Error Budgets

A DQ budget typically caps **acceptable defective rows/values inside a scope**. A reliability SLO error budget tracks **SLI misses over service time/requests**. Both can coexist, yet **their denominators, units, and recovery triggers differ**. Never cite `99.9%` API uptime to claim `99.9%` of source rows are accurate.

### 20.3. Having a Budget Does Not Mean Errors Stay Unfixed Forever

`RECS-LOW`'s 120 errors may route to a **manual correction backlog** or an `"unknown category"` fallback with consumer restrictions and expiry. The DQ owner must track **resolution rate, backlog age, and UX impact**; if errors trend upward persistently, review the tier/policy instead of letting a fixed cap keep dashboards green.

## 21. Monitoring Gates From an Operational Service Perspective

### 21.1. Minimal Required Metrics

| Metric | Grain | Purpose |
| --- | --- | --- |
| `dq_gate_run_total` | Batch / risk tier / product | Total gate evaluations executed |
| `dq_gate_decisions_total` | Gate recommendation | Separate `BLOCK` / `UNASSESSED` / `REVIEW` |
| `dq_gate_confirmed_blockers_n` | Batch / rule severity | Confirmed blocking defects |
| `dq_gate_required_unknown_n` | Batch / required rule | Mandatory rules lacking sufficient evidence |
| `dq_gate_source_missing_rows_n` | Expected source frame | Missing source rows |
| `dq_gate_missing_partitions_n` | Expected manifest | Missing partitions |
| `dq_gate_unexpected_source_ids_n` | Source identity set | Unmanifested source records |
| `dq_gate_rule_coverage_pct` | Expected checks / units | Rule coverage fraction |
| `dq_gate_budget_used_bp` | Rule / scope | Deviation vs approved budget |
| `dq_gate_monitor_unknown_n` | Monitor rules | Observability gaps |
| `dq_gate_decision_latency_p95` | End-to-end batch decisions | Did the gate finish on time? |
| `dq_gate_approval_pending_seconds` | Approval requests | Human sign-off bottleneck |
| `dq_gate_waiver_active_n` | Approved exception scope | Active exception footprint |
| `dq_gate_waiver_expired_n` | Exceptions | Expired waiver alerts |
| `dq_gate_publication_staleness_seconds` | Published products | Age of latest approved version |
| `dq_gate_replay_backlog_n` | Source partitions / failed batches | Recovery backlog |
| `dq_gate_evidence_ref_inaccessible_n` | Auditable evidence refs | Written evidence unreadable |
| `dq_gate_collector_heartbeat_age` | Telemetry subsystem | Distinguish zero errors from dead monitor |

**Never place raw source IDs, user IDs, phone numbers, emails, or account numbers inside metric labels**—doing so leaks PII and causes cardinality explosions. Store detailed audits in access-controlled stores while metrics stay aggregated by scope and privacy rules.

### 21.2. Separating Rule Outcomes, Coverage, and Decisions on Dashboards

```sql
SELECT
    risk_tier,
    gate_recommendation,
    COUNT(*) AS batches,
    SUM(expected_rows) AS expected_rows,
    SUM(captured_rows) AS captured_rows,
    SUM(confirmed_blocker_n) AS confirmed_blockers,
    SUM(required_unknown_n) AS required_unknown_rules,
    SUM(tolerated_budget_n) AS tolerated_rules,
    SUM(monitor_warning_n) AS monitor_warnings
FROM dq_gate_recommendations
GROUP BY risk_tier,gate_recommendation
ORDER BY risk_tier,gate_recommendation;
```

This query gives an **overview**. Never rename `REVIEW_REQUIRED_WITH_WARNINGS` to `PASS_ALL_RULES`: in the fixture, both `BUDGET` rules still hold **raw `result = FAIL`**, and `MONITOR ERROR`/`PENDING` must remain visible.

### 21.3. Measuring Budget Consumed Using the Exact Denominator

```sql
SELECT
    batch_id,rule_id,
    evaluated_rows,failed_rows,
    expected_eval_rows,max_failure_bp,
    ROUND(
        10000.0*failed_rows
        /NULLIF(expected_eval_rows,0),2
    ) AS observed_failed_bp,
    assessed_state
FROM dq_gate_rule_assessments
WHERE gate_class='BUDGET'
ORDER BY batch_id,rule_id;
```

**Expected:** `DASH_LABEL = 80 bp` vs `100 bp` cap; `REC_CATEGORY = 400 bp` vs `500 bp` cap. Only interpret a rule as within budget **when `evaluated = expected`, `result_state` is valid, and source coverage is full**. If the rule only evaluated `10/1,000` rows, `0/1000 = 0` is **insufficient to release**.

### 21.4. Mandatory Liveness Signals to Prove Monitoring Is Alive

```text
last_expected_evaluation_run
last_successful_collector_heartbeat
last_source_manifest_seen
expected_partitions_per_run
last_rule_evidence_at
last_publication_approval_at
pipeline_queue_depth and lag
```

A dashboard reading **`0 confirmed blockers` while the evaluator is dead** is not a healthy DQ signal. Emit **`STALE_MONITOR`/`UNASSESSED`** whenever expected evaluations fail to run.

## 22. Routing Alerts by Risk Level

### 22.1. Never Send All Findings Through One Alert Channel

| Situation | Illustrative Alert Route | Action |
| --- | --- | --- |
| `HARD FAIL` on `HIGH` financial product | Critical incident, on-call + source owner | `BLOCK`, preserve evidence, verify published version |
| Missing source partition, no confirmed fail | Ingestion/data platform on-call | `HOLD`, check source, deadlines, and replay |
| `HARD` reference evaluator `ERROR` | DQ platform + reference owner | `UNASSESSED`, bounded retry, escalation |
| `BUDGET` nearing cap | Data steward/owner trend alert | Fix producer, watch threshold |
| `BUDGET` exceeded | Consumer/product incident per tier | `BLOCK`, investigate and assess risk |
| `MONITOR ERROR`, non-blocking per approved policy | Monitoring alert | Restore observability, completion SLA |
| Approved waiver nearing expiry | Risk owner + reviewer | Renew or revoke with evidence |
| Last-good version breaches freshness SLO | Consumer/data product on-call | Stale alert, consider halting service |

Avoid paging on every minor warning, yet never bury **`HARD` financial violations** inside weekly email digests. Route by impact tier and urgency with primary/backup owners, not naive keyword filters.

### 22.2. Hysteresis and Anti-Flapping

If an invalid-label ratio oscillates between `0.99%` and `1.01%` around a `1%` threshold, dashboards and alerts flap continuously. **Never use hysteresis to alter a defined release-blocking verdict**, because `>1%` still breaches the budget. Apply hysteresis/aggregation only to **non-critical notifications**, while computing the gate strictly over fixed snapshots and contracts with an explicit `policy_version`.

### 22.3. Never Silence Alerts by Disabling Gates

A persistent upstream defect can emit repeated alerts. Fix alert noise via **incident deduplication, root-cause grouping, governed quiet periods, and ownership**—never delete mandatory rules or flip statuses to `PASS`.

## 23. State Transitions and Incident Lifecycle

### 23.1. Every Transition Carries Evidence

```text
NEW_BATCH
  -> RAW_CAPTURED
  -> SOURCE_MANIFEST_RECONCILED
  -> REQUIRED_RULES_EVALUATED
  -> GATE_RECOMMENDATION
  -> APPROVAL_PENDING/APPROVED
  -> PUBLISHED_VERSIONED
  -> CONSUMER_VERIFIED
```

Failure path:

```text
SOURCE_GAP / RULE_ERROR / HARD_FAIL / BUDGET_EXCEEDED
  -> HOLD or BLOCK
  -> INCIDENT or remediation ticket
  -> SOURCE_CORRECTION / RULE_FIX / REPLAY
  -> NEW EVALUATION RUN (retain old)
  -> NEW APPROVAL (if eligible)
  -> NEW PUBLICATION VERSION + downstream comparison
```

Forbid transitioning **`BLOCK → PUBLISHED`** via a manual single-column edit bypassing re-evaluation and policy approval.

### 23.2. Repeated Retries Must Not Multiply Failures

Gates retry after transient outages. **Idempotency keys** must match the exact grain:

```text
evaluation_run_id
batch/source snapshot
rule_id/rule_version
attempt identity
finding identity = rule + source key + source version
publication decision version
```

If the same source defect replays three times, never count it as **three distinct business defects** in KPIs merely because three processing attempts occurred. Track retry/attempt load separately and retain forensic traces. If a retry delivers the same event ID with a *different* payload, raise a **source integrity conflict** rather than silently ignoring it with `ON CONFLICT DO NOTHING`.

### 23.3. Fixing Data vs Fixing Rules

- **Data correction:** producer emits a new source version correcting invalid amounts/IDs under the approved rule.
- **Rule correction:** SQL/Java check contained a bug, requiring a new evaluator version re-run over the exact snapshot.
- **Policy correction:** thresholds or `HARD`/`BUDGET` tiers changed under fresh approval, requiring a new policy version and impact diff.
- **Source inventory correction:** manifest itself was wrong, demanding an authoritative new manifest version and reconciliation.

Never collapse all four into `set flag pass`. Whenever a rule bug causes a false block, the fix still requires **evidence and tests** so it does not swing into a false pass.

## 24. Streaming and Continuous Control Gates

### 24.1. Batch Gates Cannot Be Copied Verbatim Per Single Event

In streaming, quality checks operate across four scopes:

- **Single event:** keys, formats, field checks.
- **Time windows:** completeness, timeliness, drift, business aggregates.
- **Multi-event state:** uniqueness, referential integrity, source revisions.
- **Publication boundary:** windows/partitions finalized per watermark and manifest.

An event passing syntax checks **proves neither** window-wide uniqueness nor balanced totals. Event-time watermarks are **estimates of completeness under lateness policy**—never authoritative source counts on their own.

### 24.2. While a Window Remains Open

```text
window: 09:00–09:05 UTC
event-time watermark: 09:04 UTC
allowed lateness: 2 minutes
expected upstream partitions: 4
observed partitions: 3
```

Never emit a full-window `PASS`. Use `WINDOW_OPEN`/`UNASSESSED_SOURCE_SCOPE`, persisting events and evidence. Past deadlines, escalate according to risk tier; never push critical downstream actions on provisional counts.

### 24.3. Late Data Arriving After Publication

If a valid late event arrives after report `v1` was approved:

1. Record the late event and its source version.
2. Recompute completeness, uniqueness, amounts, and affected windows.
3. Derive a **new DQ verdict** per source cutoff/correction rules.
4. Publish report `v2`, retraction, or compensating adjustment once approved.
5. Notify consumers who read `v1` and audit downstream state.

Never overwrite historical reports silently without exposing the version change, particularly in financial or compliance domains.

### 24.4. Backpressure Never Converts Pending Checks Into PASS

When validators lag ingress, queues grow. Apply source pauses, bounded queues, admission control, bottleneck scaling, circuit breakers, or deferred validation. **Never turn off `HARD` rules or commit final releases before durable evidence** just to preserve throughput. Any provisional output must follow an explicit consumer contract forbidding **critical decisions** and carry a `NOT_VERIFIED` label.

## 25. Security and Governance of Quality Gates

### 25.1. Separating Policy Edits From Publication Approvals

Whoever can edit `max_failure_bp` in a database **must not automatically hold release authority**. Enforce:

- Role-based access control / separation of duties.
- Pull-request/code reviews for policy-as-code and rule versions.
- Product/risk-tier approvals by authorized owners.
- Restricted raw evidence refs so PII/ledger secrets stay protected.
- Audit trails for every threshold edit or `HARD → BUDGET` shift (who, when, why).
- Signed/versioned snapshots or content hashes where mandated.
- Approval revocation/expiry and controlled restoration of prior approved artifacts.

### 25.2. Overrides Must Not Leak Sensitive Data Into Less-Protected Channels

Quarantining never means "dump failed records into public logs." Rejected records can contain account numbers, phones, and addresses requiring encryption, retention bounds, purpose limitation, tenant isolation, and access logs. Aggregate DQ metrics by scope without raw IDs in labels.

### 25.3. Gates Themselves Are High-Value Targets to Bypass

Misconfiguration or malice could:

- Set expected population to `0` to skip checks.
- Drop mandatory rules from obligations.
- Downgrade `HARD` to `MONITOR`.
- Inflate a budget from `1%` to `100%`.
- Reuse results from an outdated snapshot.
- Forge approvals or set infinite expiries.
- Crash evaluators into `ERROR` while enabling fail-open mode.

Protect **policy provenance, manifest authority, decision engines, evaluator identities, approval credentials, and publication boundaries**. Perfect validation code is useless if anyone can edit rule scope or thresholds freely.

## 26. Evaluating False Passes, False Blocks, and System Improvement

### 26.1. Two Asymmetric Error Modes

| Error Mode | Example | Impact |
| --- | --- | --- |
| **False pass** | Rule `FAIL` miscounted as `PASS` due to missing scope; bad payment ships | Business harm, potentially irreversible |
| **False block** | Query bug wrongly flags clean data as duplicates, halting settlements | Availability loss, manual triage cost |

Costs of false passes and false blocks are **asymmetric across products**. On critical payments, false passes dominate; on real-time products with fallbacks, false blocks also hurt severely. The right answer is **higher accuracy in rules and evidence**, not blind gate relaxation.

### 26.2. Quantitative Improvement Loop

```mermaid
flowchart TD
    A["Observe gate findings & incident outcomes"] --> B["Root cause by producer/rule/contract"]
    B --> C["Estimate business exposure + false pass/block"]
    C --> D["Propose rule/policy/engineering changes"]
    D --> E["Shadow replay on pinned source snapshots"]
    E --> F["Compare exact decisions + coverage"]
    F --> G{"Approved by owners?"}
    G -->|"No"| D
    G -->|"Yes"| H["Canary + monitored rollout"]
    H --> I["Reconcile consumer outcomes"]
    I --> A
```

Track **mean time to detect**, **time to restore trusted data**, wrongly blocked batches, confirmed defects caught early, exception debt, and consumer incidents. A sound gate lowers **real harm**, not just bumping rule counts or `% PASS`.

### 26.3. Analyzing Persistent Source Issues

If Recommendations consistently exhibits `4%` invalid categories, ask:

1. Which producer, release, or tenant accounts for the defects?
2. Is there stale mapping, schema drift, or an out-of-sync reference catalog?
3. What fallback does the consumer apply on invalid categories?
4. Is the trend creeping `4% → 4.5% → 4.9%` across runs?
5. How does upstream fix cost compare with manual repair and UX harm?
6. Does a `5%` budget still fit today's business use case?

**Staying inside budget does not excuse skipping root-cause analysis.** Never wait for `5.01%` to inspect upward drift.

## 27. Phased Rollout Planning for Risk Gates

### 27.1. Lock Contracts Before Writing `if (errorRate > threshold)`

A risk gate **cannot deduce mandatory obligations solely from the word `"HIGH"`**. Business owners must first confirm:

```text
data product and intended consumer decisions
logical grain and source identity
authoritative source manifest / partition inventory
business impact and risk tier
hard obligations (non-waivable in ordinary path)
budgeted rules + denominator + subgroups + max bp
monitor-only rules with reason and review date
evidence completeness rules and snapshot semantics
approval roles / separation of duties
previous-approved-version fallback policy
publication scope and versioning
recovery deadlines and downstream communication
```

Without a clear statement of **what harm a `FAIL` inflicts**, it is hard to defend `HARD` vs `BUDGET`. Without an explicit **budget owner**, `1%` soon becomes a number engineering tweaks silently.

### 27.2. Shadow Evaluation Over Real Historical Periods

Before turning on blocking, replay snapshots with known business outcomes and verify:

- Did batches tied to real past incidents block at the right time?
- Were clean batches falsely blocked due to missing metadata or false positives?
- Were **weekends, month-ends, late data, multi-tenant skew, and empty batches** tested?
- Did source-authority checks go stale when references updated?
- Did `PENDING` rules cross deadlines and fail open?
- Were any DQ decisions stitched across **two mismatched snapshots**?

Never use shadow pass rates to certify production readiness unless **historical expected manifests and incident labels are truly independent**.

### 27.3. Targeted Canary With Explicit Rollback

During canary, select authorized products/tenants/consumers restricted to **preview/isolated outputs**—never canary by pushing unverified payment events straight into live settlement. Track exact decision parity, source coverage, unknowns, on-call effort, consumer validation, false pass/block evidence, and fallback staleness. Rollback plans must identify **which published version is currently live** and how to pull faulty artifacts cleanly.

### 27.4. Defining "In Production" Properly

A gate is not live simply because code merged:

| Criterion | Required Evidence |
| --- | --- |
| Expected contract | Source manifest, rule obligation manifest, owner |
| Enforcement | Tests proving blocks on confirmed `HARD` fails, pending required rules, scope gaps |
| Authorization | Scoped/expiring approvals, zero direct edits to `PASS` |
| Recovery | Runbooks, governed replay/correction, idempotency |
| Observability | Dashboards + collector heartbeats + alert routing |
| Consumer controls | Restricted preview reads, fallback, versioning, revocation |
| Improvement | Feedback loops, QA incidents, drift/regression tests |

"The dashboard is green" sits miles away from **genuinely operating effectively**.

## 28. Explainable Decision Records

### 28.1. Decision Envelope for Audits and Consumers

```text
decision_id: synthetic:GATE-PAY-BLOCK-001
data_product: PAYMENTS
batch_id: PAY-BLOCK
risk_tier: HIGH
source_snapshot: synthetic:pay-block-snapshot
policy_version: risk-demo-v1
source_expected_partitions: 4
source_captured_partitions: 4
source_expected_rows: 4000
source_captured_rows: 3980
source_mismatched_partitions: 1 (p03)
confirmed_hard_fails: 2 (amount, uniqueness)
required_unknown: 2 (ID coverage, reference pending)
gate_recommendation: BLOCK_CONFIRMED
approved_to_publish: false
published_new_version: false
owners: PAYMENTS_STEWARD + platform on-call
next_action: preserve evidence; source correction;
             replay; rerun all required checks;
             reapprove a new version only when eligible
```

A decision record must tell consumers **why data cannot be used** and what remains missing before re-evaluation. Returning a bare `isQualityPass=false` without origin, rule ID/evidence, and owner forces ops teams to guess blindly.

### 28.2. Budget Record With Warnings

```text
decision_id: synthetic:GATE-OPS-DASH-001
batch_id: OPS-DASH
source_expected/captured: 1000/1000
critical rules: DASH_SCHEMA PASS, DASH_KPI PASS
budgeted rule: DASH_LABEL FAIL, 8/1000=0.8%
approved budget: 1.0% (100 bp), policy risk-demo-v1
monitoring: DASH_LINEAGE ERROR, no conclusion
gate_recommendation: REVIEW_REQUIRED_WITH_WARNINGS
business_approval: NOT_GRANTED_IN_FIXTURE
publication: NOT_PUBLISHED
residual risk: label quality and missing monitor evidence
consumer limitation: must be approved if published
remediation: fix labels, restore lineage monitor
```

Never call this **"all checks passed."** Only **2/2 `HARD` rules passed completely**, one `BUDGET` rule `FAIL`ed within cap, and one `MONITOR` rule hit `ERROR` inconclusively. Transparent reporting is itself a core quality control.

### 28.3. Avoid Sensitive Data Leakage in Public Audits

Evidence envelopes should reference `source_record_ref` pointers with access control rather than embedding raw account or customer values. Raw payment amounts and error payloads demand dedicated access restrictions. Reviewers receive **bounded redacted samples** plus authorized links to restricted evidence, rather than blasting full defect dumps over Slack or email.

## 29. Anti-Patterns That Reduce DQ Gates to Theater

| Anti-Pattern | Why It Is Dangerous | Better Design |
| --- | --- | --- |
| `job.exit_code=0` ⇒ data `PASS` | Engine completion proves no business validity | Rule evidence + coverage + gate |
| Count only `PASS`ing rules | Unrun rules vanish silently | Expected obligations `LEFT JOIN` |
| `failed=0` on `ERROR` | No output mistaken for zero errors | Explicit `UNKNOWN`/`ERROR` |
| Compute error rate on captured rows dropping missing | False full-scope `PASS` | Manifest/identity reconciliation |
| Use `1%` universally everywhere | Ignores risk impact | Product/rule-specific policy |
| Downgrade `HIGH` `HARD` to `SOFT` for deadlines | Masks critical risk | Dedicated incident escalation/governance |
| Relabel `BUDGET` rule `FAIL` as `PASS` | Hides real violations | Keep `FAIL` + `TOLERATED` interpretation |
| Treat `PENDING` `BUDGET` rule as `0%` | Artificially clean rate | `REQUIRED_UNKNOWN` |
| Delete `MONITOR ERROR` from tables | Blindness to broken checks | `MONITOR_UNKNOWN` warning |
| Pick latest attempt across different snapshots | Mixes incompatible evidence | Snapshot/policy/rule version fencing |
| Matching counts with wrong IDs | Missing one ID + duplicating another | Two-way source identity anti-joins |
| Skip checking empty batches | Zero rows ⇒ zero findings ⇒ `PASS` | Explicit expected-empty contract |
| Zero declared obligations | `0/0` computes as `100%` | `UNASSESSED_POLICY_MISSING` |
| Global percentage only | Errors cluster in critical tenant | Subgroup/amount exposure gates |
| Raise threshold when production turns red | Normalizes data drift | Approved versioned policy change |
| Perpetual, unscoped waivers | Overrides never expire | Bounded waiver with risk owner |
| Treating `REVIEW` recommendation as `PUBLISHED` | Bypasses sign-off | Separate approval and publisher |
| Manual DB edit `is_pass=true` | Bypasses source controls | Append-only decisions + auth |
| Hold-last-good without staleness flag | Consumers mistake stale for fresh | Staleness labels and SLO |
| Dumping raw PII into quarantine logs | Leaks sensitive fields | Restricted evidence refs |
| Non-idempotent retries | Multiplies findings/side effects | Exact identity and attempts |
| Overwriting raw on source fixes | Destroys lineage | Versioned source corrections |
| Float thresholds with unclear denominators | Rounding/boundary bugs | Integer bp, exact population |
| Missing overflow checks on budget math | Wrong comparison at scale | `NUMERIC`/`BigInteger` + tests |
| Local partition pass ⇒ global uniqueness pass | Cross-partition duplicates escape | Global identity reconciliation |
| Watermark ⇒ source complete | Watermark is not a manifest | Manifest and lateness policy |
| Measuring only `BLOCK` rate | Gate might block everything blindly | False-pass/false-block tracking |
| Muting alerts under high error volume | Hides root causes | Deduplicate incidents, fix producer |
| Omitting policy/rule/evaluator versions | Irreproducible verdicts | Versioned evidence envelopes |
| API serving preview as production | Consumers trust unverified data | Access isolation + restrictions |

### 29.1. Five Questions for Every Code Review

1. When a **`HARD` rule `FAIL`s** on one confirmed row, can the system ever publish just because the error percentage is tiny?
2. When **source, manifest, or a mandatory rule is missing**, does the system return `UNKNOWN` or accidentally `PASS`?
3. When a **`MONITOR` hits `ERROR`**, can operators and approvers still see it clearly?
4. When sources arrive past cutoff or results come from another policy version, does the gate reject stitching incompatible evidence?
5. When a review policy allows warnings, **who signed off**, are consumer limits and expiry attached, and can it roll back?

## 30. 90-Test Verification Matrix for Risk-Based DQ Gates

Every test records **input fixture/snapshot, manifest/policy/rule versions, expected gate recommendation, source/rule flags, failure evidence, owner, and run ID**. Against real systems, always distinguish **simulated logic tests** from authoritative business truth.

| ID | Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | `PAY-BLOCK` has 4 expected partitions | `expected_partition_n=4` |
| T02 | `PAY-BLOCK`/`p03` expected 1,000, captured 980 | `ROW_COUNT_MISMATCH`, 20 missing |
| T03 | `PAY-BLOCK` total expected 4,000 | Expected source `4,000` |
| T04 | `PAY-BLOCK` total captured 3,980 | Captured source `3,980`, never call complete |
| T05 | All four partition names present | `4/4` presence does **not** override `p03` mismatch |
| T06 | `PAY-CLEAN` expected and captured 100 | Source counts matched |
| T07 | `OPS-DASH` `2 × 500` | `1,000` expected/captured |
| T08 | `RECS-LOW` `2 × 1,500` | `3,000` expected/captured |
| T09 | Total expected fixture partitions | `9` partitions |
| T10 | Source capture timestamp after `evaluation_as_of` | Excluded from evidence at cutoff |
| T11 | `PAY_ID` `PASS` on `3,980/4,000` | `REQUIRED_UNKNOWN`, not full `PASS` |
| T12 | `PAY_AMOUNT` `FAIL` `2/3,980` | `HARD_FAIL_CONFIRMED` |
| T13 | `PAY_UNIQUE` `FAIL` `1/3,980` | `HARD_FAIL_CONFIRMED` |
| T14 | `PAY_REFERENCE` `PENDING` `3,970/4,000` | `REQUIRED_UNKNOWN` |
| T15 | `PAY_REFERENCE` `failed=0` while `PENDING` | Never converts to `PASS` |
| T16 | `PAY` batch has 2 `HARD FAIL`s and 2 unknowns | `BLOCK_CONFIRMED`, unknowns still recorded |
| T17 | `PAY-CLEAN`/`CLEAN_ID` `PASS` `100/100` | `HARD_PASS` |
| T18 | `PAY-CLEAN`/`CLEAN_AMOUNT` `PASS` `100/100` | `HARD_PASS` |
| T19 | `PAY-CLEAN` two `HARD PASS` + full source | `REVIEW_REQUIRED`, not yet published |
| T20 | `PAY-CLEAN` flips one rule from `PASS` to 1-row `FAIL` | `BLOCK_CONFIRMED` even at `1%` |
| T21 | `DASH_SCHEMA` `PASS` `1000/1000` | `HARD_PASS` |
| T22 | `DASH_KPI` `PASS` `1000/1000` | `HARD_PASS` |
| T23 | `DASH_LABEL` `FAIL` `8/1000`, `1%` budget | Raw `FAIL`; `BUDGET_TOLERATED` |
| T24 | `DASH_LABEL` exactly `10/1000` | `1%` at limit, tolerated if all evidence complete |
| T25 | `DASH_LABEL` `11/1000` | `1.1% > 1%`, `BUDGET_EXCEEDED` |
| T26 | `DASH_LINEAGE` `ERROR` `0` eval | `MONITOR_UNKNOWN`, warning emitted |
| T27 | `OPS-DASH` hard passes + tolerated + monitor unknown | `REVIEW_REQUIRED_WITH_WARNINGS` |
| T28 | `REC_ID` `PASS` `3000/3000` | `HARD_PASS` |
| T29 | `REC_CATEGORY` `FAIL` `120/3000`, `5%` budget | `4%` ⇒ `BUDGET_TOLERATED` |
| T30 | `REC_DRIFT` `PENDING` | `MONITOR_UNKNOWN` |
| T31 | `REC_CATEGORY` exactly `150/3000` | `5%` at budget, tolerated |
| T32 | `REC_CATEGORY` `151/3000` | `>5%`, `BUDGET_EXCEEDED` |
| T33 | `REC_CATEGORY` `180/3000` | `6%`, `BLOCK_CONFIRMED` |
| T34 | `BUDGET` `0` fails yet result `PENDING` | `REQUIRED_UNKNOWN`, not budget `PASS` |
| T35 | `BUDGET` `8` fails/`1000` yet only `500/1000` eval | `REQUIRED_UNKNOWN` due to coverage gap |
| T36 | 1-row `HARD FAIL`, another rule `ERROR` | Confirmed blocker wins, `ERROR` still logged |
| T37 | Required rule `ERROR` with no known fail | `UNASSESSED_REQUIRED_RULE` |
| T38 | Required rule `NOT_RUN` | `UNASSESSED_REQUIRED_RULE` |
| T39 | Required result completely missing | `UNASSESSED_REQUIRED_RULE` |
| T40 | Monitor completely missing, required rules intact | Warning if `MONITOR` class approved |
| T41 | Expected partition missing entirely | `UNASSESSED_SOURCE_SCOPE` absent known blocker |
| T42 | Source `1000` rows, `999` captured | `UNASSESSED_SOURCE_SCOPE` |
| T43 | Count `1000` yet missing one ID and adding stray ID | Identity anti-joins catch; count-only fails |
| T44 | Source manifest contains zero partitions | `UNASSESSED_SOURCE_SCOPE`/missing policy, not `PASS` |
| T45 | Zero expected rules declared | `UNASSESSED_POLICY_MISSING` |
| T46 | Zero evaluations yet obligations exist | Required unknown, never empty-row `PASS` |
| T47 | Valid batch declaring zero expected rows | Needs explicit approved empty-scope contract |
| T48 | Captured partition absent from manifest | Unexpected source finding/hold |
| T49 | Expected manifest unverified | `UNASSESSED_SOURCE_SCOPE` |
| T50 | Source unfinalized | `UNASSESSED_SOURCE_SCOPE` |
| T51 | Hard result from another source snapshot | `REQUIRED_UNKNOWN` |
| T52 | Result policy version differs from batch | `REQUIRED_UNKNOWN` |
| T53 | Result rule version differs from obligation | `REQUIRED_UNKNOWN` |
| T54 | Result recorded after cutoff | Excluded as prior-cutoff evidence |
| T55 | Multiple attempts: older `PASS`/newer `FAIL` in scope | Latest authorized attempt chosen; history preserved |
| T56 | Two conflicting results on same attempt | Reject/flag evaluator integrity, never pick randomly |
| T57 | `PASS` with `failed_rows > 0` | Invalid contract; reject `PASS` |
| T58 | `FAIL` with `failed_rows = 0` | Inconsistent result; investigate |
| T59 | `failed_rows > evaluated_rows` | Reject invalid evaluation |
| T60 | `evaluated_rows > expected_rows` | Evidence scope mismatch/unknown, hold release |
| T61 | Flip `PAY_AMOUNT` `HARD → BUDGET` unapproved | Unauthorized policy drift; reject |
| T62 | Raise `REC_CATEGORY` `5% → 7%` at runtime | Policy version/owner sign-off required |
| T63 | Expired waiver | Cannot authorize release |
| T64 | `DASH_LABEL` waiver applied to `PAY_AMOUNT` `HARD` | Forbidden cross-product/cross-rule reuse |
| T65 | `REVIEW_REQUIRED` lacking business approval | Release forbidden |
| T66 | `REVIEW_WITH_WARNINGS` reviewed on wrong scope | Inapplicable to this scope |
| T67 | Approval `REVOKED` | Publisher must reject |
| T68 | Publish reads newer snapshot than approval | Reject TOCTOU/stale approval |
| T69 | `PAY-BLOCK` `BLOCK`, prior approved version active | Display stale/freshness; never call new batch `PASS` |
| T70 | Prior approved version breaches freshness SLO | Escalate/stop per consumer contract |
| T71 | `99/100` partitions clean, global unique key | Block automatic partial release on cross-partition risk |
| T72 | Approved partial preview for low-risk consumer | Tag scope/unknown/limits, never call full source |
| T73 | Source retry same identity and payload | Idempotent final effect, audited attempts |
| T74 | Same event ID, different payload on replay | Integrity conflict, never silently ignore |
| T75 | Crash after checkpoint before durable evidence/sink | Test catches data/evidence loss |
| T76 | Sink commits before checkpoint, then retries | Idempotency blocks double publish |
| T77 | Stream watermark before window cutoff | Window unassessed/open |
| T78 | Window finalized yet missing expected partition | Not full `PASS` |
| T79 | Late correction after report `v1` | Versioned restatement + consumer alert |
| T80 | Validator backpressure delays `HARD` rule | Authorized hold/deferral, never force-pass |
| T81 | Errors concentrated on one critical tenant | Subgroup/amount risk gate must catch |
| T82 | Error rate drops by pre-filtering invalid rows | Benchmark/correctness fails |
| T83 | Gate shows 0 blockers while collector is dead | `MONITOR_STALE` or `UNASSESSED` |
| T84 | Repeated incident alerts from same root cause | Deduplicate notifications without disabling gate |
| T85 | False-positive `HARD` rule blocks clean data repeatedly | Review rule/evidence, never silent bypass |
| T86 | Policy updated while consumers read cached artifacts | Versioned diffs/canary/rebuild controls |
| T87 | User directly updates gate recommendation in DB | Separation of duties/auth audit failure |
| T88 | Raw payment account inside metric labels | Privacy/security check `FAIL`s |
| T89 | Throughput improves by dropping a partition check | Reject optimization; preserve coverage |
| T90 | Gate succeeds while downstream cache serves retracted v1 | Incident stays open until consumer remediation completes |

### 30.1. Four Mandatory Mutation Tests in Code Review

**Mutation A — Missing evidence with zero seen errors:** Delete `CLEAN_AMOUNT`'s evaluation on `PAY-CLEAN`. Previously `REVIEW_REQUIRED`, losing evidence must yield **`UNASSESSED_REQUIRED_RULE`**, never retaining the prior verdict.

**Mutation B — Exact budget boundary exceeded:** Change `DASH_LABEL` failed rows from `10 → 11` out of `1,000`. Exactly `10` (`=1%`) stays tolerated under complete evidence; `11` must yield **`BLOCK_CONFIRMED`**. Verify code uses **`>` rather than `>=`** when contracts specify "no more than 1%."

**Mutation C — Stale result from another snapshot:** Keep `PASS 1000/1000` on `DASH_SCHEMA` yet alter `source_snapshot_ref`. Gate must return **`UNASSESSED_REQUIRED_RULE`**, refusing to mix a clean evaluation from another snapshot.

**Mutation D — Missing source while remaining checks pass:** Suppose `PAY-BLOCK` repairs its 2 amount failures and duplicate, yet `p03` still lacks 20 rows and `PAY_ID`/`PAY_REFERENCE` remain incomplete. The verdict leaves `BLOCK_CONFIRMED` yet must become **`UNASSESSED_SOURCE_SCOPE`**, never jumping straight to `REVIEW`.

### 30.2. Positive Controls to Prevent Always-BLOCK Engines

Retain **`PAY-CLEAN`** (complete sources/obligations/`HARD PASS`) expecting `REVIEW_REQUIRED`, plus **`OPS-DASH`** and **`RECS-LOW`** expecting `REVIEW_REQUIRED_WITH_WARNINGS` when `BUDGET` fails within cap and `MONITOR` stays inconclusive. An engine hardcoded to always `BLOCK` passes negative checks yet breaks availability and business utility—never test only failures.

## 31. Hands-On Practice Exercises

### 31.1. Part A — Risk Classification and Policy Design

1. Explain why a data quality gate cannot rely solely on scheduler success or overall error percentage.
2. Distinguish product risk tier, rule severity/class, rule execution state, and gate recommendation.
3. Name at least five factors to consider when assigning risk to a data product consumed for decisions.
4. Why can an identical `0.05%` defect rate be treated differently across payments data vs product display labels?
5. Contrast `HARD`, `BUDGET`, and `MONITOR`, giving one example and blocking condition for each.
6. Why is `MONITOR ERROR` never `PASS`? Under what conditions may `MONITOR` allow review to proceed?
7. Must a `"product_code"` rule on a `LOW`-risk recommendation system always be `BUDGET`? State when it must be `HARD`.
8. Why does a `5%` error budget still require an owner, time window, denominator, subgroups, and expiry?

### 31.2. Part B — Fixture and PostgreSQL Queries

9. Sum expected and captured rows across all four batches and identify the problematic partition.
10. Write SQL listing expected partitions with missing captures or mismatched row counts.
11. Even though all four `PAY-BLOCK` partition names appear, why is source coverage still incomplete?
12. Write SQL aggregating expected, captured, and missing counts per batch from `dq_gate_expected_partitions` and `dq_gate_captured_partitions`.
13. Why create `dq_gate_rule_obligations` independently of `dq_gate_rule_evaluations`?
14. Write SQL selecting the latest attempt per `(batch_id, rule_id)` with `ROW_NUMBER`, and identify the risk if an attempt belongs to another snapshot.
15. Determine assessed states for `PAY_ID`, `PAY_AMOUNT`, `PAY_REFERENCE`, and `PAY_UNIQUE` in `PAY-BLOCK`.
16. Write SQL counting `confirmed_blocker_n`, `required_unknown_n`, `tolerated_budget_n`, and `monitor_warning_n` from `dq_gate_rule_assessments`.

### 31.3. Part C — Budgets, Uncertainty, and Gate Precedence

17. Convert `1%` and `5%` into basis points and give the integer inequality avoiding rounding issues.
18. Out of `1,000` rows under a `1%` cap, what state results from `8`, `10`, and `11` failures with full evidence?
19. Out of `3,000` rows under a `5%` cap, what state results from `120`, `150`, `151`, and `180` failures?
20. Why does `2/3980` failing on `HIGH` still trigger `BLOCK`, even though `2/3980` is tiny?
21. Why does `PAY_ID` hold raw `PASS` yet assess as `REQUIRED_UNKNOWN`?
22. If `PAY_AMOUNT` and `PAY_UNIQUE` are fixed properly while `p03` still lacks 20 rows, what does the gate transition to?
23. When `DASH_LINEAGE` `MONITOR` hits `ERROR`, why must it not be deleted from dashboards? Can the gate still reach review?
24. If a single `HARD` rule stays `PENDING`, known failures = 0, and sources are full, what should the gate return? Why neither `BLOCK_CONFIRMED` nor `REVIEW_REQUIRED`?

### 31.4. Part D — Java, Approvals, and Operations

25. Explain why the Java demo uses `BigInteger` when comparing `failed × 10000` against `expected × budget_bp`.
26. Write a Java mutation removing `CLEAN_AMOUNT` from `PAY-CLEAN` and state the resulting recommendation.
27. Write a Java mutation raising `RECS-LOW` category failures to `180` and explain why it triggers `BLOCK`.
28. If `DASH_SCHEMA` returns `PASS` on a different `source_snapshot_ref`, why must it be rejected?
29. Why does `REVIEW_REQUIRED` alone not authorize publishers to insert into `dq_gate_publications`?
30. List required fields on an approval for a warning batch, and explain how an expired waiver must be handled.
31. Explain conditional `"hold-last-good"` and why freshness SLOs matter whenever a new batch blocks.
32. In streaming, while a window stays open or watermarks remain behind cutoff, may you declare window-wide uniqueness `PASS`?

### 31.5. Part E — Incidents, Improvement, and Reporting

33. A source batch has `1,000` expected IDs and `1,000` captured rows, yet misses one ID and duplicates another. What checks beyond row count are required?
34. Categories show `4%` errors batch-wide yet `100%` errors inside a small tenant. Which gate must be added?
35. Reference outages leave the DQ evaluator `PENDING` right before a consumer SLA deadline. Outline the safe operational response.
36. Why is loosening a budget `5% → 7%` to quiet alerts not treated like an ordinary bug fix?
37. Contrast false passes vs false blocks and how to reduce both without disabling critical gates.
38. Draft an incident ticket for `PAY-BLOCK` covering sources, confirmed failures, unknowns, owners, next steps, and publish state.
39. Propose at least six operational gate metrics/alerts, including one detecting **dead monitoring**.
40. Compose a **risk-based DQ gate report** across all four batches detailing tier, coverage, rule verdicts, gate recommendation, approval/publication status, and required actions.

## 32. Solutions and Explanations

### 32.1. Part A — Questions 1–8

1. Scheduler success indicates only that **the execution engine exited cleanly**, without proving complete sources, valid rule evidence, or accurate business content. Observed-only defect ratios hide missing rows and can mask `HARD` violations. A gate must integrate **risk impact, expected source/rule coverage, outcome states, and approvals**.
2. **Risk tier:** product/consumer consequence severity (`HIGH`/`MEDIUM`/`LOW`). **Rule severity/class:** per-condition enforcement class (`HARD`/`BUDGET`/`MONITOR`). **Execution state:** `PASS`/`FAIL`/`PENDING`/`ERROR`/`NOT_RUN`. **Gate recommendation:** `BLOCK`/`UNASSESSED`/`REVIEW`. Even a `MEDIUM` dataset contains `HARD` KPI/privacy rules; raw `FAIL` may map to `BUDGET_TOLERATED` under policy.
3. Financial/human/safety harm, blast radius/exposure scale, data sensitivity, irreversibility, downstream propagation, consumer detectability, latency/freshness constraints, authoritative source reliability, and intended usage. Never classify tiers from field-failure percentages alone.
4. `0.05%` wrong amounts in payments can misroute funds or corrupt ledgers, demanding a **`HARD` block**. `0.05%` cosmetic UI label glitches may be tolerated with warnings if downstream systems cope and an owner approves. **Consequence** determines risk policy, not raw percentages.
5. **`HARD`:** `PAY_AMOUNT`; confirmed failure triggers `BLOCK`, unknowns never `PASS`. **`BUDGET`:** `DASH_LABEL`, `1%` cap under full coverage, `BLOCK` if exceeded, raw `FAIL` + warning when tolerated. **`MONITOR`:** `DASH_LINEAGE`, `ERROR` yields `MONITOR_UNKNOWN` and alerts without blocking review when all required obligations pass.
6. `MONITOR ERROR` signifies **unassessed status**, never zero defects. Under demo policy, if an owner confirms the monitor is not the sole control over a critical obligation, all `HARD`/`BUDGET` checks are complete, and warnings stay visible, the gate yields `REVIEW_REQUIRED_WITH_WARNINGS`. If that monitor actually guards privacy/critical obligations, it must be promoted to `HARD`.
7. **No.** A product code must be `HARD` whenever it governs pricing, entitlements, restricted content, or critical identity joins. A `LOW` recommendation tier does not downgrade every rule to soft; classify by **rule impact and source contract**.
8. Without a denominator/scope, `5%` is undefined; without an owner, nobody holds residual risk; without time bounds/expiry, errors linger indefinitely; without subgroup checks, critical slices get masked. Budgets demand **versioning, approval, monitoring, and remediation**.

### 32.2. Part B — Questions 9–16

9. `PAY-BLOCK`: `4,000` expected / `3,980` captured (`p03` short 20); `PAY-CLEAN`: `100/100`; `OPS-DASH`: `1,000/1,000`; `RECS-LOW`: `3,000/3,000`. Total **`8,100` expected, `8,080` captured**, `9` expected partitions (`8` matched, `1` mismatched).
10. Query:

```sql
SELECT
    e.batch_id,e.partition_id,
    e.expected_rows,c.captured_rows
FROM dq_gate_expected_partitions AS e
LEFT JOIN dq_gate_captured_partitions AS c
  ON c.batch_id=e.batch_id
 AND c.partition_id=e.partition_id
WHERE c.partition_id IS NULL
   OR c.captured_rows<>e.expected_rows
ORDER BY e.batch_id,e.partition_id;
```

**Expected:** one row `PAY-BLOCK/p03 (1000 vs 980)`. Production queries must also check capture cutoffs and unmanifested capture partitions as noted in sections 8 and 14.
11. **`4/4` partition names is not `4/4` complete contents**; `p03` has `980` instead of `1,000`. Source coverage is `3,980/4,000 = 99.5%`, leaving uniqueness/accuracy unproven across the 20 missing rows. Identity manifests are also needed if swapped IDs might offset counts.
12. SQL:

```sql
SELECT
    e.batch_id,
    COUNT(*) AS expected_parts,
    COUNT(c.partition_id) AS captured_parts,
    SUM(e.expected_rows) AS expected_rows,
    COALESCE(SUM(c.captured_rows),0) AS captured_rows,
    COUNT(*) FILTER (
        WHERE c.partition_id IS NULL
    ) AS missing_parts,
    COUNT(*) FILTER (
        WHERE c.partition_id IS NOT NULL
          AND c.captured_rows<>e.expected_rows
    ) AS mismatched_parts
FROM dq_gate_expected_partitions AS e
LEFT JOIN dq_gate_captured_partitions AS c
  ON c.batch_id=e.batch_id
 AND c.partition_id=e.partition_id
GROUP BY e.batch_id
ORDER BY e.batch_id;
```

Covers batches present in expected manifests. **To catch batches missing manifests entirely**, left-join starting from `dq_gate_batches` as done in `dq_gate_source_assessments`.
13. Storing only evaluations causes **unrun rules to vanish silently**, tricking the gate into seeing zero obligations. Obligations act as the **approved manifest** per batch/product/policy; `LEFT JOIN`ing obligations to latest results surfaces `REQUIRED_UNKNOWN` for missing runs and preserves denominators.
14. SQL:

```sql
WITH ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY batch_id,rule_id
            ORDER BY attempt_no DESC
        ) AS rn
    FROM dq_gate_rule_evaluations AS r
)
SELECT *
FROM ranked
WHERE rn=1;
```

This handles technical ranking only. Production must also validate **provenance, snapshot/policy/rule versions, as-of cutoffs, and supersession authority**; an attempt from another snapshot cannot certify the current manifest.
15. `PAY_ID` raw `PASS 3,980/4,000` ⇒ **`REQUIRED_UNKNOWN`**; `PAY_AMOUNT` `FAIL 2` ⇒ **`HARD_FAIL_CONFIRMED`**; `PAY_REFERENCE` `PENDING 3,970/4,000` ⇒ **`REQUIRED_UNKNOWN`**; `PAY_UNIQUE` `FAIL 1` ⇒ **`HARD_FAIL_CONFIRMED`**. Batch has **2 blockers and 2 unknowns**, source gap 20, verdict **`BLOCK_CONFIRMED`**.
16. SQL:

```sql
SELECT
    batch_id,
    COUNT(*) FILTER (
        WHERE assessed_state IN (
            'HARD_FAIL_CONFIRMED','BUDGET_EXCEEDED'
        )
    ) AS confirmed_blocker_n,
    COUNT(*) FILTER (
        WHERE assessed_state='REQUIRED_UNKNOWN'
    ) AS required_unknown_n,
    COUNT(*) FILTER (
        WHERE assessed_state='BUDGET_TOLERATED'
    ) AS tolerated_budget_n,
    COUNT(*) FILTER (
        WHERE assessed_state IN (
            'MONITOR_UNKNOWN','MONITOR_FINDING'
        )
    ) AS monitor_warning_n
FROM dq_gate_rule_assessments
GROUP BY batch_id
ORDER BY batch_id;
```

Expected: `PAY-BLOCK (2,2,0,0)`, `PAY-CLEAN (0,0,0,0)`, `OPS-DASH (0,0,1,1)`, `RECS-LOW (0,0,1,1)`.

### 32.3. Part C — Questions 17–24

17. One percent is **100 bp**, five percent is **500 bp** (`10,000 bp = 100%`). Compare via `failed_rows::numeric * 10000 <= expected_rows::numeric * max_failure_bp` in PostgreSQL or `BigInteger` in Java to prevent rounding and overflow. **Apply only when result and coverage are complete**—never validate `PENDING` with this check.
18. Across `1,000` rows, `1%` allows at most **10 failures**. `8/1000 = 0.8%` ⇒ `BUDGET_TOLERATED`; `10/1000 = 1.0%` ⇒ tolerated under "no more than 1%"; `11/1000 = 1.1%` ⇒ `BUDGET_EXCEEDED`. Raw rule `result_state` stays **`FAIL`** whenever failures > 0.
19. Across `3,000` rows, `5%` allows up to **150 failures**. `120/3000 = 4%` ⇒ tolerated; `150/3000 = 5%` ⇒ tolerated; `151/3000 ≈ 5.0333%` ⇒ exceeded; `180/3000 = 6%` ⇒ exceeded (`BLOCK`). High error concentration in a critical subgroup can still require blocking below 5%.
20. `PAY_AMOUNT` is a **`HARD` rule** on a `HIGH`-risk financial product; **two confirmed violations suffice to block**, regardless of `2/3980` looking small. Moreover, 20 source rows remain missing.
21. Raw `PASS` only certifies the `3,980` checked rows passed ID validation, while the obligation requires `4,000` expected rows. Missing 20 rows forces **`REQUIRED_UNKNOWN`**. Treating raw `result_state='PASS'` as releasable causes a **fail-open bug on incomplete evidence**.
22. Once both `HARD` failures are **fixed with evidence and re-evaluated**, if `p03` still lacks `20` rows and reference/ID stay unfinished, the gate shifts to **`UNASSESSED_SOURCE_SCOPE`** (absent new blockers) because source completeness takes precedence over required unknowns, while both unknown flags stay visible.
23. `DASH_LINEAGE ERROR` exposes broken monitoring; hiding it conceals system faults and inflates pass rates. Under demo policy, since all `HARD` and `BUDGET` obligations resolved, the gate may return **`REVIEW_REQUIRED_WITH_WARNINGS`**, keeping warnings exposed to owners with remediation tracking.
24. **`UNASSESSED_REQUIRED_RULE`**: missing evidence prevents knowing whether the mandatory rule passes or fails, yet zero confirmed violations exist so `BLOCK_CONFIRMED` does not apply—nor can `REVIEW_REQUIRED` apply while policy criteria remain unmet. Hold, retry, and escalate based on risk.

### 32.4. Part D — Questions 25–32

25. On massive datasets, `failed * 10000` or `expected * budgetBp` can overflow 64-bit `long`, flipping signs during comparisons. `BigInteger` prevents overflow in Java; SQL avoids it via `numeric` casts. Always check population authority and rule coverage alongside arithmetic.
26. Build a copy of `evaluations` removing `batchId="PAY-CLEAN", ruleId="CLEAN_AMOUNT"` and pass to `decide(...)`. The obligation lacks an evaluation ⇒ `REQUIRED_UNKNOWN`; since sources are clean, the gate returns **`UNASSESSED_REQUIRED_RULE`**, never retaining the prior `REVIEW_REQUIRED`.
27. Replace `REC_CATEGORY` with `State.FAIL, evaluated=3000, failed=180`; 5% of `3,000` allows `150`, so **`180 > 150` ⇒ `BUDGET_EXCEEDED`** and gate **`BLOCK_CONFIRMED`** despite passing `HARD` rules.
28. A `PASS` tied to a different snapshot **proves nothing** about the current batch's data; stale runs could mask defective incoming inputs. Enforce matching source snapshot, policy/rule versions, cutoff, evaluator identity, and supersession—returning **`REQUIRED_UNKNOWN`** on mismatch in the demo.
29. `REVIEW_REQUIRED` merely states **eligibility for human/governed review**. Publishers still require principal authorization, matching scope, unexpired `APPROVED` status, evidence digests tied to exact snapshot/policy, idempotent transactions, and assurance that no gate switched to `BLOCK`. Approval/publication table DDLs alone do not enforce those runtime checks.
30. Required fields: `batch_id, source_snapshot, policy/rule versions, gate recommendation, risk owner, approver role, approved_scope_ref, residual_risk_ref, approved_at, expires_at, conditions, decision_evidence_ref`. Expired waivers must **cease taking effect immediately**—review/renew with fresh evidence or `HOLD`, never auto-extend.
31. `Hold-last-good` serves the **previous approved version** while a new batch hits `BLOCK`/`UNASSESSED`, strictly if consumer contracts permit. It can turn **stale** past freshness limits, requiring explicit `last_approved_version`, `staleness`, and `batch_blocked` flags plus SLO alerts. Compliance/financial feeds may forbid stale serving outright.
32. **No.** An open window or incomplete upstream partitions cannot prove window-wide uniqueness or reconciliation. Require watermarks/lateness policy, source manifests/expected IDs, complete state, and finalization. Any preview must remain isolated, labeled `NOT_VERIFIED`/`PARTIAL`, and barred from critical decisions.

### 32.5. Part E — Questions 33–40

33. Run **expected → actual and actual → expected identity anti-joins**, per-ID multiplicity checks, source payload/version integrity, and partition manifests. One dropped ID plus one duplicate yields `1,000` rows while breaking completeness and uniqueness.
34. Add **subgroup/tenant-specific `HARD` gates or dedicated budgets** specifying expected denominators, severity, and consumer impact. A 4% global rate cannot protect small tenants suffering 100% errors. Every subgroup policy requires owner approval.
35. Hold as `UNASSESSED_REQUIRED_RULE` (absent confirmed blockers); retry with backoff/jitter, bounded concurrency, and circuit breakers; fall back to an approved reference snapshot only if policy allows; notify owners/consumers of freshness/deadline risks and hold-last-good conditionally; never fake `failed=0 ⇒ PASS` or disable `HARD` gates to hit deadlines.
36. Increasing budgets expands **accepted risk exposure**, not mere code maintenance. Require business impact assessment, owner approval, new policy version, snapshot replay/dual-runs, consumer notifications, expiry, and rollback. When producers emit defects, fix producers upstream instead of relaxing thresholds.
37. **False pass:** shipping defective or under-verified data. **False block:** halting clean data due to rule/evidence defects. Reduce both using independent source oracles, positive/negative control fixtures, incident feedback loops, versioned rules, shadow/canary runs, exact coverage comparisons, and root-cause fixes—never mute `HARD` gates or bump budgets silently.
38. Sample ticket:

```text
INCIDENT: DQ-PAY-BLOCK-SYNTHETIC
Product/tier: PAYMENTS / HIGH
Batch/snapshot: PAY-BLOCK / synthetic:pay-block-snapshot
Policy: risk-demo-v1
Expected/captured: 4000/3980
Source gap: p03 = 980/1000, missing 20
Confirmed HARD FAIL: PAY_AMOUNT (2), PAY_UNIQUE (1)
Required unknown: PAY_ID (3980/4000)
                  PAY_REFERENCE (PENDING,3970/4000)
Gate: BLOCK_CONFIRMED
New publication: NOT AUTHORIZED / NOT PUBLISHED
Owner: PAYMENTS_STEWARD + on-call/platform
Next: preserve error evidence; inspect source and
      ledger; correct/replay; rerun required checks;
      request fresh approval; rebuild downstream if needed
```

**Never include raw account IDs in public tickets.**
39. At least six: `confirmed_blockers_n`, `required_unknown_n`, `source_missing_rows_n`, `missing_partitions_n`, `budget_used_bp`, `waiver_expired_n`, `approval_pending_seconds`, `publication_staleness_seconds`, `decision_latency_p95`, and **`collector_heartbeat_age`**. Zero blockers paired with stale `collector_heartbeat_age` means **`MONITOR_STALE`**, not green.
40. Reference report:

```text
DATA_QUALITY / risk-based DQ gates
Fixture date/as-of: 2026-12-10 09:00 UTC
Policy: risk-demo-v1
Scope: 4 synthetic batches, 9 expected partitions
Input expected: 8100 rows; captured: 8080 rows
Rule obligations: 13; evidence results: 13
Independent production source authority: NOT VERIFIED

PAY-BLOCK — PAYMENTS / HIGH
  expected/captured: 4000/3980
  source: p03 short 20 rows
  HARD FAIL: PAY_AMOUNT=2; PAY_UNIQUE=1
  required unknown: PAY_ID, PAY_REFERENCE
  gate: BLOCK_CONFIRMED
  next: quarantine, fix, replay, rerun, approve new version

PAY-CLEAN — PAYMENTS / HIGH
  expected/captured: 100/100
  HARD: CLEAN_ID PASS, CLEAN_AMOUNT PASS
  gate: REVIEW_REQUIRED
  approval: NOT RECORDED; publication: NOT PUBLISHED

OPS-DASH — OPERATIONS_DASHBOARD / MEDIUM
  expected/captured: 1000/1000
  HARD: DASH_SCHEMA PASS; DASH_KPI PASS
  BUDGET: DASH_LABEL FAIL 8/1000 = 0.8% <= 1%
  MONITOR: DASH_LINEAGE ERROR
  gate: REVIEW_REQUIRED_WITH_WARNINGS
  next: owner review; fix labels and monitor; restrict use

RECS-LOW — RECOMMENDATIONS / LOW
  expected/captured: 3000/3000
  HARD: REC_ID PASS
  BUDGET: REC_CATEGORY FAIL 120/3000 = 4% <= 5%
  MONITOR: REC_DRIFT PENDING
  gate: REVIEW_REQUIRED_WITH_WARNINGS
  next: review residual risk and category remediation

Published new version in this fixture: NONE
Actual gate P95/CPU/memory/SLA: NOT MEASURED
Required before production:
  authoritative manifests + identity anti-joins
  signed/approved rule policy and source snapshot
  exact evaluation/producer evidence and owners
  authorization/expiry/transactional publisher
  shadow+canary, independent regression corpus,
  observability, rollback and consumer verification
```

This is a **synthetic instructional report**; never swap `NOT MEASURED`/`NOT VERIFIED` for guessed numbers, nor equate `REVIEW_REQUIRED` with `PUBLISHED`.

## 33. Checklist for Deploying Risk-Based Data Quality Gates

### 33.1. Purpose, Scope, and Ownership

- [ ] Data products, downstream consumers, and protected business decisions are explicitly declared.
- [ ] Each product has an **impact-based risk tier and rationale**, not just raw error percentages.
- [ ] Risk-bearing stakeholders, DQ rule owners, source owners, and publisher owners are named.
- [ ] Critical financial, privacy, security, and compliance rules are marked **`HARD`** accurately.
- [ ] Every `BUDGET` rule defines scope, denominator, subgroup caps, max basis points, and owner approval.
- [ ] `MONITOR` rules specify rationale, expiry/review date, and never substitute for mandatory checks.
- [ ] Data contracts specify source identities, logical grain, valid versions, and cutoffs.
- [ ] Consumers hold clear contracts covering `BLOCK`/`UNASSESSED`/`PARTIAL`/stale fallback behavior.
- [ ] Risk acceptances rest on governance records rather than developer intuition or anonymous configs.

### 33.2. Sources, Completeness, and Evidence

- [ ] Source manifests/expected IDs/files/partitions carry **authority independent** of captured ingestion.
- [ ] Capture pipelines detect **missing, unexpected, duplicated, and conflicting identities**.
- [ ] Count equality never substitutes for exact expected-vs-actual key reconciliation.
- [ ] `source_finalized`/`manifest_verified` come from authoritative attestation rather than consumer self-setting.
- [ ] Batch, window, as-of timestamp, source snapshot, and rule versions remain pinned and reproducible.
- [ ] Late arrivals, CDC replays, tombstones, and out-of-order events follow explicit source semantics.
- [ ] Required evaluated populations/grains are declared **individually per rule**.
- [ ] Rule outputs track `evaluated_n`/`failed_n`/`unknown_n` and execution states rather than bare fail counts.
- [ ] Unrun rules stay visible via **expected obligations**.
- [ ] Missing obligations or missing source manifests never pass as empty `PASS`.
- [ ] Legitimately empty batches rely on an independent declared zero-count and empty-scope policy.
- [ ] Evidence references carry origin, timestamps, access controls, and retention for investigations.
- [ ] Raw sources remain immutable despite curated defects; fixes emit versioned revisions.
- [ ] Cross-snapshot, stale rule version, and mismatched policy results are rejected as evidence.

### 33.3. Gate Logic and Decision Engine Correctness

- [ ] Confirmed `HARD` failures always **`BLOCK`**, even on tiny rates or while peer checks remain pending.
- [ ] Proven budget breaches **`BLOCK`** per approved policy.
- [ ] `PASS` over less than expected population yields **`REQUIRED_UNKNOWN`**.
- [ ] `PENDING`/`ERROR`/`NOT_RUN` never flip to `PASS` on zero observed failures.
- [ ] Incomplete sources without confirmed blockers yield **`UNASSESSED_SOURCE_SCOPE`**.
- [ ] Incomplete required rules over full sources yield **`UNASSESSED_REQUIRED_RULE`**.
- [ ] Tolerated `BUDGET` deviations preserve raw `FAIL` alongside warnings.
- [ ] `MONITOR` errors/findings trigger alerts rather than disappearing silently.
- [ ] Thresholds evaluate with integer basis points/numeric exactness, tested at `=budget` and `>budget`.
- [ ] Budgets measure over authoritative expected units with coverage and subgroup guards.
- [ ] Precedence rules preserve source gap and required-unknown flags alongside `BLOCK`.
- [ ] Total source rows and partitions reconcile by both counts and key identities where required.
- [ ] Java and SQL pass parity tests over **identical snapshots/policies**, not separate pass rates.
- [ ] Retry/attempt selection enforces fencing and append-only audits, rejecting stale results as oracles.

### 33.4. Authorization, Approval, and Publication

- [ ] `REVIEW_REQUIRED` and `REVIEW_REQUIRED_WITH_WARNINGS` never auto-promote to `PUBLISHED`.
- [ ] Approvals match risk owner role, scope, source snapshot, rule/policy versions, and consumer limits.
- [ ] Approvals record `approved_at`, `expires_at`, and revocation—forbidding infinite waivers.
- [ ] Policy-as-code edits undergo code review, authorized sign-off, versioning, and impact diffs.
- [ ] Downgrades (`HARD → BUDGET`/`MONITOR`) and budget hikes go through governance, never silent hotfixes.
- [ ] Publishers re-verify gates, evidence, and approvals **at the transaction boundary** to prevent TOCTOU.
- [ ] Publication IDs/versions are unique with immutable, reproducible lineage.
- [ ] Hold-last-good versions carry staleness limits, consumer labels, and rollback policies.
- [ ] Partial previews stay isolated, marked **`NOT_VERIFIED`/`PARTIAL_SCOPE`**, and access-restricted.
- [ ] Quarantines and incidents never expose raw PII/ledger secrets to public logs or metrics.
- [ ] Separation of duties keeps rule authors, operators, risk approvers, and publishers distinct.
- [ ] Retractions/rollbacks trigger verification across all affected consumers, caches, and reports.

### 33.5. Monitoring, Recovery, and Continuous Improvement

- [ ] Dashboards surface `BLOCK`, `UNASSESSED`, `WARNINGS`, and `REVIEW` separately.
- [ ] Product/tier metrics display expected vs captured counts and rule coverage.
- [ ] Collector heartbeats and **`data-monitoring stale`** alerts prevent silent false-zero reporting.
- [ ] Alert routing aligns with impact, primary/backup owners, and escalation deadlines.
- [ ] Bounded retries/backpressure, checkpoints, and idempotency survive crashes and replays.
- [ ] Shadow and canary trials run against **independent business cases** prior to enforcement.
- [ ] Positive control tests confirm valid batches reach `REVIEW` rather than blocking needlessly.
- [ ] Negative tests cover `HARD` fails, missing sources, pending rules, wrong snapshots, and budget breaches.
- [ ] Mutation tests cover vanished required results, altered caps, stale approvals, and rogue partitions.
- [ ] Benchmarks bind to input frames and risk policies, preserving correctness coverage during optimization.
- [ ] SLOs/SLAs track time-to-detect, time-to-restore, staleness, and consumer notifications.
- [ ] Root-cause workflows distinguish producer, rule, policy, and manifest failures.
- [ ] False passes, false blocks, repeat incidents, exception debt, and residual risk are tracked over time.
- [ ] Throughput/latency/cost claims remain unstated unless measured via real benchmarks.
- [ ] Every critical incident keeps an owner, evidence, correction/replay, fresh evaluation, and downstream verification.

## 34. Takeaways

Operating risk-based data quality gates is **not simply bolting `error_rate <= threshold` onto the end of a pipeline**. A gate codifies a contract binding **data product, risk level, authoritative sources, mandatory rule obligations, evidence boundaries, impact tolerances, and approval authority**. Confirmed `HARD` failures must block; `BUDGET` rules permit approved deviations while retaining raw `FAIL` plus tolerance flags; `MONITOR` rules observe without turning errors or timeouts into `PASS`.

Across the **`DATA_QUALITY`** fixture, the four batches cover **`8,100` expected rows and `8,080` captured rows** across **`9` expected partitions**. `PAY-BLOCK` misses 20 rows, hits **2 confirmed `HARD` failures and 2 under-evidenced required rules**, returning `BLOCK_CONFIRMED`. `PAY-CLEAN` passes complete sources and `HARD` rules for `REVIEW_REQUIRED`. `OPS-DASH` has `8/1,000` label errors under its 1% cap and `RECS-LOW` has `120/3,000` category errors under 5%; both return `REVIEW_REQUIRED_WITH_WARNINGS` due to raw `BUDGET FAIL`s and inconclusive `MONITOR` checks. **Zero batches are marked `APPROVED` or `PUBLISHED` in this exercise.**

A trustworthy operating gate executes the chain: **define risk/consumer impact → verify expected source manifest → declare expected rule obligations → record immutable evaluations → assess `HARD`/`BUDGET`/`MONITOR` and coverage → issue gate recommendation → obtain authorized approval → publish versioned artifact → monitor/fix/roll back downstream**. Both **confirmed defects, unverified unknowns, and accepted residual risks** must remain visible—never let technical job success or a pretty error rate conceal what remains unproven.
