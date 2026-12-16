# Persisting Quality Evidence for Each Execution Run

## Learning Objectives

After completing this lesson, learners will be able to:

1. Explain why **a PASS/FAIL status or dashboard quality score is insufficient** to prove data was checked accurately, completely, and traceably.
2. Distinguish **business batch**, **data snapshot**, **logical evaluation run**, **execution attempt**, **rule result**, **evidence**, **release decision**, and **actual publication**.
3. Design a **run evidence envelope** holding identities, timestamps, sources, policy/rule/parser/SQL/Java/reference versions, data scope, results, and check status.
4. Persist an **expected checks manifest independently of executed checks**; detect missing rule results, execution errors, unfinalized references, incomplete scan counts, and unretrievable evidence.
5. Compute and interpret metrics across all six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—including denominators, grain, scope, rule versions, sampling methods, and uncertainty where required.
6. Separate **run-level, file/partition-level, rule-level, record/group-level, and decision-level evidence**, preserving raw inputs and lineage across fixes, retries, backfills, or policy upgrades.
7. Practice **PostgreSQL** table design and queries tracing source → rule → artifact, verifying coverage, aggregating states, comparing two runs, and computing publication blockers.
8. Practice **Java 17+** building and verifying structured check results, run/attempt traces, artifact digests, and decision evaluators that never turn missing checks into PASS.
9. Establish **run finalization workflows, append-only audits, access controls, retention, replay, monitoring, and testing** so evidence remains actionable during incident investigations.

**Context:** This is a self-contained lesson in the **Batch Controls** chapter of the **DATA_QUALITY** module. The module evaluates data quality across completeness, validity, accuracy, consistency, uniqueness, and timeliness—beyond format checking alone. Learners practice data profiling, rules and metrics, anomaly detection, error-record handling, pipeline monitoring, and controls in **SQL/Java**. The focus here is **persisting quality evidence for each execution run** so consumers can verify a pipeline's decisions rather than trusting a lone `quality_score=98`.

> **Core principle:** A quality conclusion is trustworthy only when you can identify **which data was checked, when, under which rules and policy version, by which method, across how many data units, what was observed, and where the evidence resides**. Whenever any critical link is missing, the verdict must report **insufficient evidence**, never defaulting to PASS.

## 1. Scenario: The Batch Finished—Where Is the Evidence?

A pipeline ingests orders from three sources for business date `2026-12-09`:

| Source | Expected File / Partition | Expected Logical Records |
| --- | --- | ---: |
| WEB | `orders-web-20261209` | 6,000 |
| POS | `orders-pos-20261209` | 4,000 |
| PARTNER | `orders-partner-20261209` | 2,000 |
| **Total** | **3 sources** | **12,000** |

The source manifest closed at cutoff `2026-12-10T00:00:00Z` (07:00 in Vietnam). The engine reports:

```text
pipeline_job_status = SUCCESS
records_processed   = 12000
quality_score       = 99.7
```

Auditors or data owners ask:

- Does `SUCCESS` mean the job did not crash, or that **every mandatory check produced a result**?
- Does `12,000` count manifest records, staging rows, parser-read lines, or total processing attempts?
- Which fields' PASS rate is `99.7`, did it include the 2,000 PARTNER records, and under which rule set?
- If `ledger_reference` had not closed its books yet, where did a discrepancy of `0` come from?
- Can we retrieve the exact raw files/records evaluated, or has `latest` already rotated to newer data?
- Were any records dropped from the denominator to make the score look cleaner?

A system storing only those three fields **cannot answer**.

### 1.1. A More Complete Evaluation Run

Suppose run `dq-orders-20261210-r1` records:

| Mandatory Rule | Outcome | Primary Evidence |
| --- | --- | --- |
| `CRITICAL_CUSTOMER_PRESENT` | **FAIL** | 2/12,000 records missing customer ID |
| `CURRENCY_CODE_APPROVED` | PASS | 0/12,000 invalid codes |
| `ACTIVE_ORDER_KEY_UNIQUE` | PASS | 0 duplicate groups across 12,000 records |
| `LEDGER_RECONCILED` | **REFERENCE_NOT_READY** | Period ledger not yet FINALIZED; no delta available |

At the same time, all three source files arrived at the right versions matching manifests and expected record counts. **Complete source delivery does not imply every quality rule passed.**

The run verdict is **`BLOCKED_MANDATORY`** because a hard gate failed; `REFERENCE_NOT_READY` must also stay visible in the record so it is not forgotten. `pipeline_job_status = SUCCESS` can still accurately reflect infrastructure **completing collection of available outcomes**, while `release_allowed = false` governs publication eligibility.

A day later, the partner fixes the 2 records and the ledger finalizes. The system mints a **new source/correction version and evaluation run**, never rewriting the old run from FAIL to PASS:

```text
Run R1 -> source snapshot S1 -> rule set V3 -> BLOCKED
Run R2 -> source snapshot S2 -> rule set V3 -> possibly ELIGIBLE
               |
               +-> supersedes R1, keeps comparison evidence
```

Every run requires **its own evidence**. Retaining only the latest status erases **why yesterday's dashboard was blocked**.

## 2. Entities That Must Never Be Conflated

| Entity | Key / Example | Meaning |
| --- | --- | --- |
| **Business batch** | `orders/2026-12-09` | Periodic business dataset |
| **Source manifest** | `orders-manifest-v5` | Expected sources, partitions, counts, versions |
| **Source snapshot** | `orders-source-snapshot-s1` | Fixed set of raw/file/record versions |
| **Evaluation run** | `dq-orders-20261210-r1` | One logical evaluation pinning policy, rules, scope, and as-of |
| **Execution attempt** | `r1-attempt-2` | One worker try/retry of that run; may time out |
| **Expected check** | `run + rule_id + rule_version + scope` | Check mandated by policy |
| **Rule evaluation** | `run + expected check` | Measured outcome, unmeasured, infra error, or pending |
| **Finding** | `run + record_version + rule + field` | Concrete defect evidence; one record may trigger multiple findings |
| **Evidence artifact** | `run + artifact_id` | SQL output, manifest, defect list, digest, sanitized log |
| **Quality metric** | `dimension + grain + numerator/denominator` | Defined measurement with provenance |
| **Release decision** | `run + policy_version` | `BLOCKED`, `INDETERMINATE`, `ELIGIBLE`, etc. |
| **Publication** | `data_product_version` | Actual approved distribution to downstream consumers |

**Evaluation run differs from execution attempt:** Run is the logical identity answering "how did this policy judge this snapshot?" Attempt is a single worker execution trying to compute the run. An SQL timeout on an attempt does not corrupt source data; retrying the same run must **never double bad-record counts**.

### 2.1. Two Types of "Success"

```text
Infrastructure success:
  worker completed and persisted all planned results/evidence

Data-quality success:
  each applicable required rule has trustworthy evidence;
  thresholds and release policy met
```

A `RULE FAIL` outcome **can result from a technically successful engine execution**: the engine discovered defects and durably persisted full evidence. Never write `run_state = FAILED` merely because data failed a rule; separate **`run_state = FINALIZED`** from **`quality_decision = BLOCKED`**.

Conversely, a run that timed out has not finalized even if zero defects surfaced yet: `run_state = FAILED/INCOMPLETE`, **never** `quality_decision = PASS`.

### 2.2. Identifiers Must Be Scope-Stable

Do not identify runs solely by `batch_date`. On the same day you may have:

- A 07:00 run on snapshot `S1`.
- An 08:00 run after PARTNER backfills into `S2`.
- A shadow run on `S1` using rule set `V4` instead of `V3`.
- A run evaluating a single tenant rather than the entire business date.

A run identity and envelope require at minimum `run_id`, `batch_id`, `dataset_snapshot_id`, `scope`, `source_manifest_id`, `policy_version`, `rule_set_version`, `as_of`, `started_at`, and `finalized_at`.

**Never cite a mutable table like `latest_orders` as snapshot evidence**, because its contents shift over time. Pin versioned artifacts, transaction snapshots, or immutable data versions paired with identity controls.

## 3. Why Store Evidence Instead of Metrics Alone?

A bare count like `missing_customer_n = 2` may be accurate yet **unverifiable**:

| Question | Storing Only `2` | With Evidence |
| --- | --- | --- |
| Which two records? | Unknown | Restricted record-version refs |
| Was one record retried twice? | Unknown | Source locator + dedup identity |
| How many records were scanned? | Unknown | `expected_units = 12000, scanned_units = 12000` |
| Was customer ID mandatory across all sources? | Unknown | Rule applicability/version/scope |
| Originated at producer or parser? | Unknown | Raw + transform + evaluator refs |
| Did the rule change from last run? | Unknown | Code/rule/policy fingerprints |
| Is evidence still retrievable? | Unknown | Artifact metadata, retention, and access state |
| Was the source finalized? | Unknown | Source manifest/reference snapshot and cutoff |

### 3.1. Evidence Forms an End-to-End Chain

```mermaid
flowchart LR
    A["Approved policy + expected checks"] --> B["Evaluation run envelope"]
    C["Source manifests + immutable snapshots"] --> B
    D["Code/build/parser/reference versions"] --> B
    B --> E["Execution attempts"]
    B --> F["Rule outcomes + metrics"]
    E --> G["Execution diagnostics"]
    F --> H["Evidence artifacts + record refs"]
    G --> I["Run finalization/decision"]
    H --> I
    I --> J["Release approval / publication"]
    J --> K["Downstream lineage + audit"]
```

The chain must support both **forward traversal** (source → verdict) and **backward traversal** (decision → rule → source). Every link must bind to the **exact version active at cutoff**, never drifting to "latest."

### 3.2. Three Core Properties of Evidence

1. **Traceable:** Able to navigate from any rule verdict back to batch, source, artifact, and record—and forward again.
2. **Verifiable:** Captures method, units, denominator, digests, and authoritative expectations to independently verify conclusions.
3. **Conditionally reproducible:** As long as raw, reference, code, and policy versions remain within retention, evaluations can rerun or explain differences.

**Never confuse "SHA-256 matched" with "data is business-accurate."** A hash proves bytes match an expected digest under contract; it proves neither producer authorization, business truth, nor proper denominator coverage.

## 4. Evidence Layers to Persist

| Layer | Example Details | When Used |
| --- | --- | --- |
| **Run envelope** | ID, policy, rule set, snapshot, source manifests, cutoff | Identifies what the run evaluated |
| **Source/partition evidence** | Object version, checksum, expected/actual files/rows, watermark | Catches missing sources or version mismatches |
| **Attempt evidence** | Attempt ID, worker build, start/end, execution state, sanitized error | Separates infra timeouts from data defects |
| **Rule-level result** | Rule ID/version, threshold, scope, numerator/denominator, outcome | Explains PASS/FAIL |
| **Record/group findings** | Record-version refs, field paths, duplicate group, reason code | Drives fixes, quarantine, investigations |
| **Metric snapshot** | DQ dimensions, weighted score, sample scope, uncertainty | Trend tracking and scorecards |
| **Artifact evidence** | Evidence ref, type, digest, size, sensitivity, retention | Verifies underlying supporting records |
| **Decision evidence** | Expected/actual check coverage, blocking/unknown rules, policy | Explains release eligibility |
| **Lifecycle/approval audit** | Actor, transitions, remediation, supersession, release ID | Governance and change audits |

### 4.1. File and Batch Evidence

Example for `PARTNER`:

```json
{
  "batch_id": "orders-20261209",
  "source": "PARTNER",
  "source_manifest_id": "orders-manifest-v5",
  "file_key": "orders-partner-20261209",
  "object_version": "partner-object-v7",
  "raw_ref": "restricted:source/partner/orders-v7",
  "digest_algorithm": "SHA-256",
  "digest_ref": "restricted:digest/partner-v7",
  "expected_logical_rows": 2000,
  "parsed_logical_rows": 2000,
  "parser_version": "csv-parser-v3",
  "completion_evidence_ref": "restricted:partner-success-marker-v5",
  "as_of": "2026-12-10T00:00:00Z"
}
```

These IDs and refs are **illustrative**, not real files or computed digests. Naming a path `restricted` does not substitute for real access control; raw data may hold sensitive fields.

### 4.2. Record-Level Rule Evidence

```json
{
  "run_id": "dq-orders-20261210-r1",
  "rule_id": "DQ.ORDER.CRITICAL_CUSTOMER_PRESENT",
  "rule_version": "3.0.0",
  "scope": "all_finalized_orders",
  "grain": "source_record_version",
  "evaluation_mode": "FULL_CENSUS",
  "expected_units": 12000,
  "scanned_units": 12000,
  "metric_name": "missing_customer_count",
  "metric_unit": "RECORDS",
  "comparator": "EQ",
  "threshold": "0",
  "observed_value": "2",
  "outcome": "FAIL",
  "reason_code": "MISSING_REQUIRED_CUSTOMER",
  "finding_artifact_ref": "restricted:findings/run-r1/customer",
  "source_snapshot_id": "orders-source-s1",
  "evaluator_build": "dq-sql-build-v6",
  "evaluated_at": "2026-12-10T00:02:20Z"
}
```

**Counting 2 affected records differs from 2 failed attempts or 2 field-level findings.** If one record breaks multiple rules, use `COUNT(DISTINCT record_version_id)` for affected-record rate and `COUNT(findings)` for total violations. Never drop quarantined records from **`expected_units`** when the rule contract covers the full source.

### 4.3. Evidence for Unmeasurable Rules

```json
{
  "run_id": "dq-orders-20261210-r1",
  "rule_id": "DQ.ORDER.LEDGER_RECONCILED",
  "rule_version": "1.2.0",
  "required": true,
  "evaluation_state": "REFERENCE_NOT_READY",
  "observed_value": null,
  "reference_snapshot_id": null,
  "reason_code": "LEDGER_NOT_FINALIZED",
  "diagnostic_artifact_ref": "restricted:diagnostics/r1/ledger",
  "publication_allowed": false
}
```

**`observed_value = null` is not 0.** While that period's ledger remains open, never report `0` delta over an empty join and PASS. Record **the reason and exact missing dependency** so subsequent runs bind the proper reference snapshot.

## 5. Status Taxonomy to Prevent False Conclusions

A sound system never collapses everything into `status = 'SUCCESS'`.

### 5.1. Attempt States

| State | Meaning |
| --- | --- |
| `STARTED` | Worker claimed and started execution |
| `SUCCEEDED` | Attempt finished and persisted outputs/evidence per contract |
| `FAILED_RETRYABLE` | Timeout, I/O, or transient fault; eligible for retry |
| `FAILED_PERMANENT` | Config or parser error not fixable by unmodified retry |
| `CANCELLED` | Authorized termination; store actor and reason |

An attempt marked `SUCCEEDED` **can report a rule FAIL** without contradiction. Data outcomes sit at the **rule/release tier**, not execution state.

### 5.2. Rule Evaluation Outcomes

| Outcome | Meaning | Sufficient as PASS to Publish? |
| --- | --- | --- |
| `PASS` | Fully measured with complete evidence and threshold met | Yes for that rule |
| `FAIL` | Fully measured and violated threshold | **No** if mandatory gate |
| `NOT_EVALUATED` | No valid measurement recorded | **No** |
| `EVALUATION_ERROR` | Engine failed to complete reliably | **No** |
| `REFERENCE_NOT_READY` | Dependency/reference lacks a finalized version | **No** |
| `INCOMPLETE_EVIDENCE` | Measurement exists yet lacks coverage, refs, or version alignment | **No** |
| `REVIEW_REQUIRED` | Anomaly awaiting investigation | Per policy; typically insufficient |
| `NOT_APPLICABLE` | Proven out of scope under policy | Only with applicability evidence |

**`NOT_APPLICABLE` differs from `NOT_EVALUATED`.** A cash-handling rule can legitimately be N/A on a bank-transfer-only feed backed by contract evidence. A job timeout is never a valid reason to mark N/A.

### 5.3. Run and Release States

```text
run_state:   CREATED -> RUNNING -> FINALIZED | FAILED | REVOKED
quality_decision: BLOCKED | INDETERMINATE | BELOW_SCORE_FLOOR
                  | ELIGIBLE_TO_PUBLISH
publication_state: NOT_PUBLISHED | APPROVAL_PENDING | PUBLISHED
                   | SUPERSEDED | REVOKED
```

These **are not interchangeable values in one column**. `run_state = FINALIZED` means only that the run closed its logical accounting. If `quality_decision = BLOCKED`, it **cannot publish**.

### 5.4. Aggregation Precedence

Typical policy precedence:

1. **Any mandatory gate has confirmed FAIL:** `BLOCKED_MANDATORY`, while retaining unmeasured gates in the record.
2. **Zero FAILs, yet missing expected rules, incomplete evidence, unready reference, or broken run context:** `INDETERMINATE`.
3. **All applicable hard gates PASS, yet score is invalid or missing:** `INDETERMINATE`.
4. **All gates PASS, score valid yet below floor:** `BELOW_SCORE_FLOOR` if policy enforces a floor.
5. **All criteria satisfied:** `ELIGIBLE_TO_PUBLISH`, still requiring separate approval/publication.

Giving **FAIL precedence over UNKNOWN** blocks clearly once a verified breach occurs, yet the decision record must retain **both failed and unknown gate counts**. Never drop "reference pending" details simply because another rule failed.

## 6. Keys and Versions to Freeze

At minimum, each run binds:

| Field | Purpose |
| --- | --- |
| `run_id` | Immutable logical run identifier |
| `batch_id / data_product_id` | Exact period and product |
| `data_snapshot_id` | Prevents silent drift from `latest` tables |
| `source_manifest_id + manifest_version` | Authoritative expected source inventory |
| `policy_id + policy_version` | Approved hard gates and score weights/floors |
| `rule_set_version` | Exact rule suite and dependency graph |
| `rule_id + rule_version` | Semantics of each check |
| `evaluator_build / SQL artifact digest` | Exact code/SQL executed |
| `parser / schema version` | How raw payloads were decoded |
| `reference_snapshot_id` | Authoritative truth aligned to `as_of` |
| `as_of + source timezone` | Time cutoff and period bounds |
| `scope / grain / partition set` | Exact denominator and entities evaluated |
| `attempt_id` | Execution retry tracking, never data versioning |
| `evidence_schema_version` | Ensures artifacts stay readable after schema upgrades |
| `parent_run_id / supersedes_run_id` | Comparison, fixes, and backfills |

**References may not be ready yet.** Never fabricate a `reference_snapshot_id`; store `NULL` alongside `REFERENCE_NOT_READY`, reason, and pending dependency. When policy permits skipping an inapplicable reference rule, attach **applicability evidence**.

### 6.1. What Does a "Run Fingerprint" Hash Accomplish?

Compute a digest over a **canonical, versioned, deterministically ordered** serialization of:

```text
data_product_id, data_snapshot_id, manifest IDs/versions,
policy/version, rule set/version, evaluator build,
scope/as_of, reference snapshots, execution contract
```

A fingerprint **detects context drift**, supports idempotency, and aids run comparisons. However, it **does not by itself prove** manifest accuracy or publish authority. Cryptographic attestation requires **keys, owners, sign-offs, and a trust policy**; a self-computed SHA-256 does not establish source authenticity.

### 6.2. Using `as_of` Accurately

```text
business_event_at    = when the business event occurred
source_received_at   = when ingestion received the source
source_snapshot_as_of = source cutoff evaluated
evaluated_at         = when the engine executed the rules
recorded_at          = when evidence was persisted
published_at         = when the data product went live
```

Never substitute `evaluated_at` for the business cutoff. A run executing on Dec 11 can evaluate Dec 09's snapshot. If late data arrives and triggers backfill, mint `S2`/`R2` rather than rewriting `S1`/`R1` evidence to erase SLA history.

## 7. Per-Rule Evidence Contract

To make conclusions verifiable, rule evidence needs at minimum:

| Field | Question Answered |
| --- | --- |
| `rule_id + rule_version` | Which rule and definition? |
| `run_id + scope/grain` | Evaluated over which exact population? |
| `measurement_method` | `FULL_CENSUS`, deterministic constraint, or sample? |
| `expected_units` | How many units should have been checked? |
| `scanned_units` | How many units were actually scanned? |
| `numerator/denominator` | How is the ratio calculated? |
| `observed_value + metric_unit` | Measured value and unit? |
| `comparator + threshold` | Exact pass criteria? |
| `rule_outcome` | `PASS` / `FAIL` / `PENDING`... |
| `evidence_ref + digest + schema_version` | Where to fetch and decode evidence? |
| `reference/source snapshot` | Which effective truth was referenced? |
| `evaluator_build + evaluated_at` | Which build ran and when? |
| `applicability_evidence` | Why the rule applies or does not apply? |

Example:

```text
critical_missing_n = 2
expected_units = 12000
scanned_units = 12000
threshold = EQ 0
outcome = FAIL
evidence_ref = restricted:findings/r1/missing-customer
```

**`scanned_units = expected_units` checks quantity only—not identity coverage** when missing and duplicate source records offset each other. Reconcile manifests, hashes, and partition/key identities upstream. Strict `0-error` invariants must never pass simply from finding **zero errors in a small sample**.

### 7.1. Ratio Metrics and Denominators

Completeness example:

\[
\mathrm{CriticalCustomerCompleteness}
=\frac{12\,000-2}{12\,000}\times100
\approx99{,}9833\%.
\]

A headline percentage looks very high while the `missing_customer_n = 0` gate still FAILS. **A high overall percentage never overrides a critical missing record** when the contract forbids missing keys.

### 7.2. Evidence for Sampled Data

If accuracy is checked only on a **200-order SRS sample** from 12,000 rows, evidence must capture:

- `sampling_frame_snapshot_id` and eligible population size.
- `sample_size`, `selection_method = SRS`, and seed/algorithm/version.
- Accuracy rule, reference snapshot, and observed error count.
- Estimate and confidence interval or bound if policy uses them.
- Strata, clusters, or weights whenever sampling is not simple random.

**Never promote `accuracy_pass = 200/200` into `accuracy_full_population = 100%`.** Using sampled results as a mandatory gate requires policy defining **statistical uncertainty and acceptance bounds**, never treating zero sample errors as zero population errors.

### 7.3. Evidence Across the Six Quality Dimensions

| Dimension | Example Metric | Evidence to Retain |
| --- | --- | --- |
| **Completeness** | Missing critical fields / expected field checks | Null semantics, eligible frame, and record refs |
| **Validity** | Out-of-domain currency codes | Dictionary/schema version and bad-value refs |
| **Accuracy** | Value delta vs authoritative truth | Reference snapshot, temporal join, tolerance |
| **Consistency** | Detail-vs-header or debit-vs-credit delta | Grain, currency minor units, reconciliation refs |
| **Uniqueness** | Duplicate key groups | Namespace, active-version grain, group-member refs |
| **Timeliness** | Late/missing periods, source freshness lag | Expected calendar, timezone, deadline, arrival/`as_of` |

Composite scores should track **individual dimension scores and versioned weights**, never exposing one blended number as complete evidence. When a dimension lacks measurements, `NOT_EVALUATED` must not be silently re-weighted out if policy requires all six dimensions.

## 8. Defect Evidence Must Stay Separate From Checker System Errors

A run might record:

```text
Attempt A1: SQL_TIMEOUT at validation stage
Attempt A2: successful evaluation, found 2 bad customer IDs
Attempt A3: duplicate retry of A2 after checkpoint failure
```

Persist:

- **3 attempt records** carrying separate execution states.
- **1 logical rule result `FAIL`** in run R1 for the customer rule—never 3 duplicated findings.
- **2 distinct affected source record versions** per source and policy definition.
- If A2 and A3 inspect the **same logical key yet yield conflicting evidence**, log `CONFLICTING_RESULT` and open an incident rather than quietly keeping whichever attempt reported fewer defects.

### 8.1. Stable Reason-Code Taxonomy

| Group | Reason Code | Responsible Party |
| --- | --- | --- |
| Data failure | `MISSING_REQUIRED_CUSTOMER` | Producer / data steward post-investigation |
| Data failure | `DUPLICATE_ACTIVE_ORDER_KEY` | Source / ingestion / idempotency per evidence |
| File/manifest | `MISSING_EXPECTED_PARTITION` | Source / ingestion scheduling |
| Reference | `LEDGER_NOT_FINALIZED` | Reference owner |
| Execution | `SQL_TIMEOUT` | Pipeline / platform |
| Evidence | `EVIDENCE_REF_UNAVAILABLE` | Storage / retention / access owner |
| Policy | `UNAPPROVED_RULE_VERSION` | Quality policy owner |
| Conflict | `INCONSISTENT_RETRY_RESULT` | Evaluator / data integrity incident |

**A rule reason code is not a confirmed root cause.** `DUPLICATE_ACTIVE_ORDER_KEY` could come from duplicate partner emission or double ingestion; inspect raw files and attempts to confirm root cause.

### 8.2. Absence of Evidence Does Not Equal Absence of Errors

Wrong:

```text
if failed_findings.isEmpty():
    result = PASS
```

Right:

```text
resolve approved expected rules for run
join expected rule set to outcomes
if a required rule is not evaluated or evidence incomplete:
    mark it INDETERMINATE
if measured results violate a mandatory threshold:
    record FAIL and block release
only mark eligible when all required checks and score/policy
conditions are satisfied and necessary approvals are in place
```

**Expected rules must come from authorized policy**, never derived from whichever checks happened to emit rows.

## 9. Storage Model: Run → Expected Checks → Results → Artifacts

Relational schema structure:

```mermaid
erDiagram
    EVIDENCE_RUN ||--o{ RUN_SOURCE_PARTITION : references
    EVIDENCE_RUN ||--o{ EXECUTION_ATTEMPT : tracks
    EVIDENCE_RUN ||--o{ EXPECTED_CHECK : requires
    EXPECTED_CHECK ||--o| RULE_RESULT : evaluated_as
    EVIDENCE_RUN ||--o{ EVIDENCE_ARTIFACT : owns
    EVIDENCE_ARTIFACT ||--o{ RULE_RESULT : supports
    RULE_RESULT ||--o{ RECORD_FINDING : explains
    EVIDENCE_RUN ||--o| RELEASE_DECISION : concludes
```

This model captures **many expected checks per run**, each yielding **at most one settled logical outcome** in a finalized run. Attempts and intermediate diagnostics keep their own history; finalized runs/results are never overwritten. An artifact can back multiple findings, and a single record can fail multiple rules.

### 9.1. Which Records Must Be Immutable?

| Record Class | Retention / Mutation Policy |
| --- | --- |
| Raw / source snapshot refs | Never overwrite; mint new versions or snapshots |
| Run envelope after `FINALIZED` | Immutable; revisions mint a new run with `supersedes_run_id` |
| Approved expected-rules manifest | Frozen / signed hash per run |
| Finalized rule results | No in-place edits; keep append-only revisions/attempt evidence |
| Evidence artifacts | Content-addressed / versioned with digests and ACLs |
| Remediation case status | Current state updates under control; append-only audit log |
| Release decisions | Mint new ID/run when policy or inputs change |

**Primary keys alone do not enforce immutability.** Production must revoke unauthorized `UPDATE`/`DELETE` privileges and protect storage. Sample SQL cannot by itself guarantee cryptographic signing or RBAC enforcement.

### 9.2. Should Full Raw Payloads Sit in the Result Table?

Not by default. Artifacts can be huge and carry PII:

- **In relational tables:** metadata, reason codes, numerators/denominators, scopes, refs, digests, retention, and owners.
- **In access-controlled storage:** raw bytes, offending record-version ID lists, traces, or detail snapshots.
- **In operational logs:** sanitized codes, run IDs, attempt IDs, durations, and counts—keep payloads out.

Retrieval flows through an authenticated evidence service enforcing RBAC/ABAC and audit logging. Never mistake a string containing `"restricted"` in sample code for real authorization.

## 10. PostgreSQL: Schemas for Runs, Sources, and Attempts

Examples below target PostgreSQL as a **self-contained practice lab**. Placeholder strings serve for digests and refs; **never** treat them as cryptographic proof. Production systems require migrations, extra constraints, indexes/partitioning, RBAC, retention enforcement, manifest signature checks, and atomic finalization transactions.

### 10.1. Run Envelope

```sql
CREATE TABLE dq_evidence_runs (
    run_id               TEXT PRIMARY KEY,
    batch_id             TEXT NOT NULL,
    data_product_id      TEXT NOT NULL,
    dataset_snapshot_id  TEXT NOT NULL,
    source_manifest_id   TEXT NOT NULL,
    source_manifest_state TEXT NOT NULL
        CHECK (source_manifest_state IN (
            'DRAFT', 'FINALIZED', 'REVOKED'
        )),
    policy_version       TEXT NOT NULL,
    policy_state         TEXT NOT NULL
        CHECK (policy_state IN (
            'APPROVED', 'DRAFT', 'REVOKED'
        )),
    rule_set_version     TEXT NOT NULL,
    expected_rule_manifest_state TEXT NOT NULL
        CHECK (expected_rule_manifest_state IN (
            'DRAFT', 'FINALIZED', 'REVOKED'
        )),
    evaluator_build      TEXT NOT NULL,
    evaluation_scope     TEXT NOT NULL,
    evaluation_as_of     TIMESTAMPTZ NOT NULL,
    started_at           TIMESTAMPTZ NOT NULL,
    finalized_at         TIMESTAMPTZ,
    run_state            TEXT NOT NULL
        CHECK (run_state IN (
            'CREATED', 'RUNNING', 'FINALIZED',
            'FAILED', 'REVOKED'
        )),
    supersedes_run_id    TEXT REFERENCES dq_evidence_runs(run_id),
    CHECK (
        run_state <> 'FINALIZED'
        OR finalized_at IS NOT NULL
    )
);
```

Here **`run_state = FINALIZED` does not mean every rule PASSED**. It confirms only that the run's assessment workflow closed. A run can finalize as `BLOCKED`, even explicitly recording `REFERENCE_NOT_READY` rules. Release eligibility comes from dedicated decision queries/policies.

### 10.2. Sources Declared in the Run's Manifest

```sql
CREATE TABLE dq_run_source_partitions (
    run_id              TEXT NOT NULL
        REFERENCES dq_evidence_runs(run_id),
    source_id           TEXT NOT NULL,
    source_snapshot_id  TEXT NOT NULL,
    source_ref          TEXT NOT NULL,
    source_state        TEXT NOT NULL
        CHECK (source_state IN (
            'FINALIZED', 'NOT_READY', 'MISSING', 'REVOKED'
        )),
    expected_records    BIGINT NOT NULL
        CHECK (expected_records >= 0),
    captured_records    BIGINT
        CHECK (
            captured_records IS NULL
            OR captured_records >= 0
        ),
    manifest_evidence_ref TEXT NOT NULL,
    PRIMARY KEY (run_id, source_id)
);
```

**Check point:** Populate this table from an **approved expected source/partition catalog**; an expected source omitted from the manifest cannot be discovered solely by querying this table. Production must cross-check against the **source registry/calendar** and verify manifest versions/signatures. `captured_records = NULL` means unknown—**never** 0.

### 10.3. Execution Attempt History

```sql
CREATE TABLE dq_run_attempts (
    run_id          TEXT NOT NULL
        REFERENCES dq_evidence_runs(run_id),
    attempt_id      TEXT NOT NULL,
    attempt_number  INTEGER NOT NULL
        CHECK (attempt_number > 0),
    worker_build    TEXT NOT NULL,
    execution_state TEXT NOT NULL
        CHECK (execution_state IN (
            'STARTED', 'SUCCEEDED',
            'FAILED_RETRYABLE', 'FAILED_PERMANENT',
            'CANCELLED'
        )),
    started_at      TIMESTAMPTZ NOT NULL,
    ended_at        TIMESTAMPTZ,
    error_code      TEXT,
    diagnostics_ref TEXT,
    PRIMARY KEY (run_id, attempt_id),
    UNIQUE (run_id, attempt_number)
);
```

One logical run might have 3 attempts. Never use `COUNT(*) FROM dq_run_attempts` as `failed_record_count`. Re-inserting the same run/attempt ID with different payload indicates a **conflict**—never ignore it or mint "duplicate attempts."

## 11. PostgreSQL: Expected Checks and Evidence Artifacts

### 11.1. Independent Expected Check Manifest

```sql
CREATE TABLE dq_run_expected_checks (
    run_id              TEXT NOT NULL
        REFERENCES dq_evidence_runs(run_id),
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    required            BOOLEAN NOT NULL DEFAULT TRUE,
    applicability_state TEXT NOT NULL
        CHECK (applicability_state IN (
            'APPLIES', 'NOT_APPLICABLE', 'UNKNOWN'
        )),
    applicability_evidence_ref TEXT,
    scope_grain         TEXT NOT NULL,
    evaluation_mode     TEXT NOT NULL
        CHECK (evaluation_mode IN (
            'FULL_CENSUS', 'SAMPLE', 'OTHER_APPROVED'
        )),
    metric_name         TEXT NOT NULL,
    metric_unit         TEXT NOT NULL,
    comparator          TEXT NOT NULL
        CHECK (comparator IN ('EQ', 'LE', 'LT', 'GE', 'GT')),
    threshold_value     NUMERIC(28,8) NOT NULL,
    expected_units      BIGINT NOT NULL
        CHECK (expected_units >= 0),
    PRIMARY KEY (run_id, rule_id)
);
```

**Multi-scope rules:** If the same `rule_id` executes per merchant, country, or partition, include `scope_key` in the primary and foreign keys. This demo schema models **one aggregated scope per `rule_id` per run**; widen the key in production whenever granularity demands it.

Under `evaluation_mode = SAMPLE`, `expected_units` reflects the **sampling frame/design** rather than silently comparing sample size against the whole population. Demo queries restrict hard gates to `FULL_CENSUS` to avoid confusing sampled estimates with census scans.

### 11.2. Artifacts and Retrieval State

```sql
CREATE TABLE dq_evidence_artifacts (
    run_id             TEXT NOT NULL
        REFERENCES dq_evidence_runs(run_id),
    artifact_id        TEXT NOT NULL,
    artifact_kind      TEXT NOT NULL,
    storage_ref        TEXT NOT NULL,
    sha256_hex         TEXT NOT NULL
        CHECK (sha256_hex ~ '^[0-9a-fA-F]{64}$'),
    byte_size          BIGINT NOT NULL
        CHECK (byte_size >= 0),
    artifact_schema_version TEXT NOT NULL,
    sensitivity_class  TEXT NOT NULL
        CHECK (sensitivity_class IN (
            'PUBLIC_METADATA', 'INTERNAL', 'RESTRICTED'
        )),
    evidence_state     TEXT NOT NULL
        CHECK (evidence_state IN (
            'AVAILABLE', 'UNAVAILABLE', 'EXPIRED', 'REDACTED'
        )),
    produced_at        TIMESTAMPTZ NOT NULL,
    retention_until    TIMESTAMPTZ,
    PRIMARY KEY (run_id, artifact_id)
);
```

**Two distinct proof levels:**

- `evidence_state = 'AVAILABLE'` in the DB is **asserted metadata** saying an artifact exists.
- True verification requires the service to **fetch the exact object version with authorization, hash its bytes, match SHA-256, and validate schema/identity**. Never treat a stored `sha256_hex` column alone as verified byte integrity.

An artifact can store the list of 2 offending records, a partition manifest, sanitized SQL results, or unready reference diagnostics. Keep sensitive record lists separated from binary artifacts as needed rather than copying PII across logs and tables.

### 11.3. Logical Rule Results Linked to Artifacts

```sql
CREATE TABLE dq_run_rule_results (
    run_id              TEXT NOT NULL,
    rule_id             TEXT NOT NULL,
    rule_version        TEXT NOT NULL,
    evaluation_state    TEXT NOT NULL
        CHECK (evaluation_state IN (
            'MEASURED', 'NOT_EVALUATED', 'EVALUATION_ERROR',
            'REFERENCE_NOT_READY', 'REVIEW_REQUIRED'
        )),
    observed_value      NUMERIC(28,8),
    scanned_units       BIGINT
        CHECK (scanned_units IS NULL OR scanned_units >= 0),
    evidence_artifact_id TEXT,
    evaluator_build     TEXT NOT NULL,
    evaluation_attempt_id TEXT,
    evaluated_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, rule_id),
    FOREIGN KEY (run_id, rule_id)
        REFERENCES dq_run_expected_checks(run_id, rule_id),
    FOREIGN KEY (run_id, evidence_artifact_id)
        REFERENCES dq_evidence_artifacts(run_id, artifact_id),
    FOREIGN KEY (run_id, evaluation_attempt_id)
        REFERENCES dq_run_attempts(run_id, attempt_id)
);
```

`evaluation_state = 'MEASURED'` means a **measurement exists**, not whether it passed. Evaluation must compare `observed_value` against the **approved expected rule threshold**. Allowing `observed_value = NULL` captures unready references, yet queries must score it `INDETERMINATE` instead of running `COALESCE(NULL, 0)`.

Failed attempts may emit diagnostics before a successful attempt settles the rule. This table retains the **one settled logical result**, keeping attempt traces in `dq_run_attempts` and artifacts. Any value change under the same settled key triggers conflict/new revision rather than silent overwrite.

### 11.4. Record Findings and Final Decisions

```sql
CREATE TABLE dq_run_record_findings (
    run_id                TEXT NOT NULL,
    finding_id            TEXT NOT NULL,
    rule_id               TEXT NOT NULL,
    source_record_version_id TEXT NOT NULL,
    field_path            TEXT,
    reason_code           TEXT NOT NULL,
    evidence_artifact_id  TEXT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id, finding_id),
    FOREIGN KEY (run_id, rule_id)
        REFERENCES dq_run_expected_checks(run_id, rule_id),
    FOREIGN KEY (run_id, evidence_artifact_id)
        REFERENCES dq_evidence_artifacts(run_id, artifact_id)
);

CREATE TABLE dq_run_release_decisions (
    run_id              TEXT PRIMARY KEY
        REFERENCES dq_evidence_runs(run_id),
    decision            TEXT NOT NULL
        CHECK (decision IN (
            'BLOCKED_MANDATORY', 'INDETERMINATE',
            'BELOW_SCORE_FLOOR', 'ELIGIBLE_TO_PUBLISH'
        )),
    failed_required_n   INTEGER NOT NULL
        CHECK (failed_required_n >= 0),
    unknown_required_n  INTEGER NOT NULL
        CHECK (unknown_required_n >= 0),
    score_pct           NUMERIC(8,4)
        CHECK (score_pct IS NULL OR score_pct BETWEEN 0 AND 100),
    decided_at          TIMESTAMPTZ NOT NULL,
    decision_evidence_artifact_id TEXT NOT NULL,
    approval_state      TEXT NOT NULL,
    publication_allowed BOOLEAN NOT NULL,
    FOREIGN KEY (run_id, decision_evidence_artifact_id)
        REFERENCES dq_evidence_artifacts(run_id, artifact_id)
);
```

**`publication_allowed` must never be set arbitrarily by callers.** The decision service computes it from verified policy, source, expected rules, scores, and approvals, and the publish service re-validates the decision at commit time. Note that `ELIGIBLE_TO_PUBLISH` still does not mean `PUBLISHED`.

**Schema limitations:** The sample DDL omits constraints enforcing `SUM(weights) = 1`, manifest signatures, temporal validity, per-row applicability scopes, cross-store checksums, or formal approval transitions. Those live in policy/governance services outside this abbreviated DDL.

## 12. PostgreSQL: Illustrative Dataset With One FAIL and One UNKNOWN

This fixture populates run `R1`, three finalized sources, four required rules, one timed-out attempt, and one successful attempt, plus artifacts for the three measured rules and the diagnostic ledger. All refs, digests, and IDs are **synthetic placeholders** to test DB logic.

### 12.1. Run and Source Partitions

```sql
INSERT INTO dq_evidence_runs (
    run_id, batch_id, data_product_id, dataset_snapshot_id,
    source_manifest_id, source_manifest_state,
    policy_version, policy_state, rule_set_version,
    expected_rule_manifest_state, evaluator_build,
    evaluation_scope, evaluation_as_of,
    started_at, finalized_at, run_state, supersedes_run_id
) VALUES (
    'R1', 'orders-20261209', 'daily_orders',
    'orders-source-s1',
    'orders-manifest-v5', 'FINALIZED',
    'ORDERS_RELEASE_POLICY_V3', 'APPROVED',
    'orders-rules-v3', 'FINALIZED', 'dq-sql-build-v6',
    'ALL_THREE_SOURCES_FULL_BATCH',
    TIMESTAMPTZ '2026-12-10 00:00:00+00',
    TIMESTAMPTZ '2026-12-10 00:01:00+00',
    TIMESTAMPTZ '2026-12-10 00:04:00+00',
    'FINALIZED', NULL
);

INSERT INTO dq_run_source_partitions (
    run_id, source_id, source_snapshot_id, source_ref,
    source_state, expected_records, captured_records,
    manifest_evidence_ref
) VALUES
('R1', 'WEB', 'source-web-v3', 'restricted:raw/web-v3',
 'FINALIZED', 6000, 6000, 'restricted:manifest/web-v5'),
('R1', 'POS', 'source-pos-v6', 'restricted:raw/pos-v6',
 'FINALIZED', 4000, 4000, 'restricted:manifest/pos-v5'),
('R1', 'PARTNER', 'source-partner-v7',
 'restricted:raw/partner-v7',
 'FINALIZED', 2000, 2000, 'restricted:manifest/partner-v5');

INSERT INTO dq_run_attempts (
    run_id, attempt_id, attempt_number,
    worker_build, execution_state, started_at, ended_at,
    error_code, diagnostics_ref
) VALUES
('R1','R1-A1',1,'dq-sql-build-v6','FAILED_RETRYABLE',
 TIMESTAMPTZ '2026-12-10 00:01:00+00',
 TIMESTAMPTZ '2026-12-10 00:01:30+00',
 'SQL_TIMEOUT','restricted:attempts/R1-A1'),
('R1','R1-A2',2,'dq-sql-build-v6','SUCCEEDED',
 TIMESTAMPTZ '2026-12-10 00:01:40+00',
 TIMESTAMPTZ '2026-12-10 00:03:30+00',
 NULL,'restricted:attempts/R1-A2');
```

**Do not infer from `attempts = 2` that two quality runs happened.** R1 is one logical run; A1 hit an infra timeout and A2 completed evaluation cleanly.

### 12.2. Four Required Rules Manifest

```sql
INSERT INTO dq_run_expected_checks (
    run_id, rule_id, rule_version,
    required, applicability_state, applicability_evidence_ref,
    scope_grain, evaluation_mode, metric_name,
    metric_unit, comparator, threshold_value, expected_units
) VALUES
('R1','CRITICAL_CUSTOMER_PRESENT','3.0.0',
 TRUE,'APPLIES','restricted:scope/customer-r1',
 'SOURCE_RECORD_VERSION','FULL_CENSUS',
 'missing_customer_count','RECORDS','EQ',0,12000),
('R1','CURRENCY_CODE_APPROVED','2.0.0',
 TRUE,'APPLIES','restricted:scope/currency-r1',
 'SOURCE_RECORD_VERSION','FULL_CENSUS',
 'invalid_currency_count','RECORDS','EQ',0,12000),
('R1','ACTIVE_ORDER_KEY_UNIQUE','2.3.0',
 TRUE,'APPLIES','restricted:scope/uniqueness-r1',
 'SOURCE_RECORD_VERSION','FULL_CENSUS',
 'duplicate_group_count','GROUPS','EQ',0,12000),
('R1','LEDGER_RECONCILED','1.2.0',
 TRUE,'APPLIES','restricted:scope/ledger-r1',
 'SOURCE_RECORD_VERSION','FULL_CENSUS',
 'absolute_delta_minor','MINOR_UNITS','EQ',0,12000);
```

**Grain explanation:** `ACTIVE_ORDER_KEY_UNIQUE` measures **duplicate key groups**, while `expected_units = 12000` measures **scanned records**. `observed_value = 0 GROUPS` must reflect `GROUP BY` across active namespaces/versions. In production, `LEDGER_RECONCILED` may evaluate per currency partition; here the evaluator returns a cross-partition scalar once ready, so in R1 it stays pending with no scalar.

### 12.3. Evidence Artifacts and Logical Rule Results

```sql
INSERT INTO dq_evidence_artifacts (
    run_id, artifact_id, artifact_kind, storage_ref,
    sha256_hex, byte_size, artifact_schema_version,
    sensitivity_class, evidence_state,
    produced_at, retention_until
) VALUES
('R1','customer-list','RECORD_FINDINGS',
 'restricted:evidence/r1/customer',
 repeat('a',64),1024,'finding-v1','RESTRICTED',
 'AVAILABLE',TIMESTAMPTZ '2026-12-10 00:03:00+00',NULL),
('R1','currency-metric','AGGREGATE_METRIC',
 'restricted:evidence/r1/currency',
 repeat('b',64),256,'metric-v1','INTERNAL',
 'AVAILABLE',TIMESTAMPTZ '2026-12-10 00:03:00+00',NULL),
('R1','uniqueness-metric','AGGREGATE_METRIC',
 'restricted:evidence/r1/uniqueness',
 repeat('c',64),256,'metric-v1','INTERNAL',
 'AVAILABLE',TIMESTAMPTZ '2026-12-10 00:03:00+00',NULL),
('R1','ledger-pending','DEPENDENCY_DIAGNOSTIC',
 'restricted:evidence/r1/ledger-pending',
 repeat('d',64),512,'diagnostic-v1','INTERNAL',
 'AVAILABLE',TIMESTAMPTZ '2026-12-10 00:03:00+00',NULL),
('R1','decision-proof','RELEASE_DECISION',
 'restricted:evidence/r1/decision',
 repeat('e',64),512,'decision-v1','INTERNAL',
 'AVAILABLE',TIMESTAMPTZ '2026-12-10 00:04:00+00',NULL);

INSERT INTO dq_run_rule_results (
    run_id, rule_id, rule_version, evaluation_state,
    observed_value, scanned_units, evidence_artifact_id,
    evaluator_build, evaluation_attempt_id, evaluated_at
) VALUES
('R1','CRITICAL_CUSTOMER_PRESENT','3.0.0',
 'MEASURED',2,12000,'customer-list',
 'dq-sql-build-v6','R1-A2',
 TIMESTAMPTZ '2026-12-10 00:02:20+00'),
('R1','CURRENCY_CODE_APPROVED','2.0.0',
 'MEASURED',0,12000,'currency-metric',
 'dq-sql-build-v6','R1-A2',
 TIMESTAMPTZ '2026-12-10 00:02:30+00'),
('R1','ACTIVE_ORDER_KEY_UNIQUE','2.3.0',
 'MEASURED',0,12000,'uniqueness-metric',
 'dq-sql-build-v6','R1-A2',
 TIMESTAMPTZ '2026-12-10 00:02:40+00'),
('R1','LEDGER_RECONCILED','1.2.0',
 'REFERENCE_NOT_READY',NULL,NULL,'ledger-pending',
 'dq-sql-build-v6','R1-A2',
 TIMESTAMPTZ '2026-12-10 00:02:50+00');

INSERT INTO dq_run_record_findings (
    run_id, finding_id, rule_id,
    source_record_version_id, field_path,
    reason_code, evidence_artifact_id, created_at
) VALUES
('R1','F-C-001','CRITICAL_CUSTOMER_PRESENT',
 'restricted:raw-record/order-1001-v1','$.customer_id',
 'MISSING_REQUIRED_CUSTOMER','customer-list',
 TIMESTAMPTZ '2026-12-10 00:02:20+00'),
('R1','F-C-002','CRITICAL_CUSTOMER_PRESENT',
 'restricted:raw-record/order-1002-v1','$.customer_id',
 'MISSING_REQUIRED_CUSTOMER','customer-list',
 TIMESTAMPTZ '2026-12-10 00:02:20+00');
```

**Fixture caveat:** `repeat('a', 64)`, `repeat('b', 64)`, etc. are **syntactically valid hex strings**, not real artifact SHA-256 digests. Likewise, `evidence_state = 'AVAILABLE'` is simulated. Never cite fixture values as real cryptographic proof.

### 12.4. Decision Record for R1

```sql
INSERT INTO dq_run_release_decisions (
    run_id, decision, failed_required_n, unknown_required_n,
    score_pct, decided_at, decision_evidence_artifact_id,
    approval_state, publication_allowed
) VALUES (
    'R1','BLOCKED_MANDATORY',1,1,
    NULL,TIMESTAMPTZ '2026-12-10 00:04:00+00',
    'decision-proof','NOT_REQUESTED',FALSE
);
```

Here `score_pct = NULL` because the fixture has not defined a **weighted six-dimension score manifest**; never invent a score. Missing a composite score does not weaken the **hard gate FAIL** blocking release. Adding a score requires dimension scores, weights, and policies as described in Section 7.

## 13. PostgreSQL: Auditing Expected Checks via `LEFT JOIN`

The foundational query always starts from **`dq_run_expected_checks`**, never the result table. If a rule timed out without writing a row, that expected check still appears with outcome **`INDETERMINATE`**.

### 13.1. Audit View Verifying Measurements, Versions, Method, and Artifacts

```sql
CREATE VIEW dq_required_rule_evidence_audit AS
SELECT
    r.run_id,
    r.batch_id,
    r.dataset_snapshot_id,
    r.policy_version,
    r.rule_set_version,
    r.run_state,
    e.rule_id,
    e.rule_version AS expected_rule_version,
    e.required,
    e.applicability_state,
    e.evaluation_mode,
    e.scope_grain,
    e.metric_name,
    e.metric_unit,
    e.comparator,
    e.threshold_value,
    e.expected_units,
    m.evaluation_state,
    m.rule_version AS measured_rule_version,
    m.observed_value,
    m.scanned_units,
    m.evidence_artifact_id,
    a.evidence_state,
    a.storage_ref AS evidence_storage_ref,
    a.sha256_hex AS evidence_digest,
    CASE
        WHEN e.applicability_state = 'NOT_APPLICABLE'
         AND NULLIF(BTRIM(e.applicability_evidence_ref),'')
             IS NOT NULL
         AND m.rule_id IS NULL
            THEN 'NOT_APPLICABLE'
        WHEN e.applicability_state <> 'APPLIES'
          OR NULLIF(BTRIM(e.applicability_evidence_ref),'')
             IS NULL
            THEN 'INDETERMINATE'
        WHEN e.evaluation_mode <> 'FULL_CENSUS'
            THEN 'INDETERMINATE'
        WHEN m.rule_id IS NULL
            THEN 'INDETERMINATE'
        WHEN m.evaluation_state IS DISTINCT FROM 'MEASURED'
            THEN 'INDETERMINATE'
        WHEN m.rule_version IS DISTINCT FROM e.rule_version
          OR m.evaluator_build IS DISTINCT FROM r.evaluator_build
            THEN 'INDETERMINATE'
        WHEN m.observed_value IS NULL
          OR m.scanned_units IS NULL
          OR e.expected_units <= 0
          OR m.scanned_units <> e.expected_units
            THEN 'INDETERMINATE'
        WHEN a.artifact_id IS NULL
          OR a.evidence_state <> 'AVAILABLE'
          OR NULLIF(BTRIM(a.storage_ref),'') IS NULL
            THEN 'INDETERMINATE'
        WHEN
            (e.comparator = 'EQ'
                AND m.observed_value = e.threshold_value)
         OR (e.comparator = 'LE'
                AND m.observed_value <= e.threshold_value)
         OR (e.comparator = 'LT'
                AND m.observed_value < e.threshold_value)
         OR (e.comparator = 'GE'
                AND m.observed_value >= e.threshold_value)
         OR (e.comparator = 'GT'
                AND m.observed_value > e.threshold_value)
            THEN 'PASS'
        ELSE 'FAIL'
    END AS derived_outcome
FROM dq_evidence_runs AS r
JOIN dq_run_expected_checks AS e
  ON e.run_id = r.run_id
LEFT JOIN dq_run_rule_results AS m
  ON m.run_id = e.run_id
 AND m.rule_id = e.rule_id
LEFT JOIN dq_evidence_artifacts AS a
  ON a.run_id = m.run_id
 AND a.artifact_id = m.evidence_artifact_id
WHERE e.required;
```

**Diagnostic output is trustworthy only when the expected manifest comes from authoritative policy.** This view verifies neither policy/manifest signatures, external object bytes, nor record-identity coverage—those belong to the evidence service. `evidence_state = 'AVAILABLE'` is metadata only, never replacing digest verification.

**Why enforce `FULL_CENSUS`?** The fixture uses absolute zero-defect rules across the whole dataset. Sampled accuracy checks need their own contract covering sampling design, confidence bounds, and inference rules. The view conservatively classifies samples as `INDETERMINATE` for **hard gates in this lab**, without implying sampling is useless.

### 13.2. Query the View on R1

```sql
SELECT
    rule_id,
    expected_units,
    scanned_units,
    observed_value,
    threshold_value,
    evaluation_state,
    evidence_artifact_id,
    derived_outcome
FROM dq_required_rule_evidence_audit
WHERE run_id = 'R1'
ORDER BY rule_id;
```

Expected output:

| Rule | Scanned | Observed | Evidence | Outcome |
| --- | ---: | ---: | --- | --- |
| `ACTIVE_ORDER_KEY_UNIQUE` | 12,000 | 0 duplicate groups | `uniqueness-metric` | PASS |
| `CRITICAL_CUSTOMER_PRESENT` | 12,000 | 2 missing records | `customer-list` | **FAIL** |
| `CURRENCY_CODE_APPROVED` | 12,000 | 0 bad codes | `currency-metric` | PASS |
| `LEDGER_RECONCILED` | Unmeasured | `NULL` | `ledger-pending` diagnostic | **INDETERMINATE** |

The query returns **all 4 expected rows**, not just the 3 measured ones. The diagnostic ledger explains why measurement could not proceed without promoting a pending reference to PASS.

### 13.3. Catch Expected Checks Missing Result Rows Completely

```sql
SELECT
    e.run_id, e.rule_id, e.rule_version,
    e.scope_grain, e.expected_units
FROM dq_run_expected_checks AS e
LEFT JOIN dq_run_rule_results AS m
  ON m.run_id = e.run_id
 AND m.rule_id = e.rule_id
WHERE e.run_id = 'R1'
  AND e.required
  AND m.rule_id IS NULL
ORDER BY e.rule_id;
```

**On this fixture:** zero rows return because all four rules wrote logical result rows (one being `REFERENCE_NOT_READY`). Try inserting a test run missing one rule result row: this query surfaces the missing rule instead of shrinking the denominator.

**Note:** `m.rule_id IS NULL` detects only **missing result rows**. Measurements lacking artifacts, carrying wrong rule versions, or under-scanning are caught by the **full evidence audit view** above.

### 13.4. Find Rules Measured With Incomplete Evidence

```sql
SELECT
    run_id, rule_id, evaluation_state,
    expected_units, scanned_units,
    evidence_artifact_id, evidence_state,
    derived_outcome
FROM dq_required_rule_evidence_audit
WHERE run_id = 'R1'
  AND derived_outcome = 'INDETERMINATE'
ORDER BY rule_id;
```

**Expected:** `LEDGER_RECONCILED`. If an artifact expires later (`evidence_state = 'EXPIRED'`), future audits observe **evidence is no longer retrievable**; that does **not retroactively rewrite** historical decisions made while the artifact was live. Persist expiration events and report time-varying reproducibility limits.

## 14. PostgreSQL: Aggregating Gate Outcomes and Reconciling Sources

### 14.1. Count Expected, PASS, FAIL, Unknown, and N/A

```sql
SELECT
    run_id,
    COUNT(*) AS expected_required_n,
    COUNT(*) FILTER (
        WHERE derived_outcome = 'PASS'
    ) AS passed_n,
    COUNT(*) FILTER (
        WHERE derived_outcome = 'FAIL'
    ) AS failed_n,
    COUNT(*) FILTER (
        WHERE derived_outcome = 'INDETERMINATE'
    ) AS unknown_n,
    COUNT(*) FILTER (
        WHERE derived_outcome = 'NOT_APPLICABLE'
    ) AS not_applicable_n
FROM dq_required_rule_evidence_audit
WHERE run_id = 'R1'
GROUP BY run_id;
```

**Expected for R1:** `expected_required_n = 4`, `passed_n = 2`, `failed_n = 1`, `unknown_n = 1`, `not_applicable_n = 0`.

**Critical:** `failed_n = 0` is insufficient for PASS whenever `unknown_n > 0` or `expected_required_n = 0` from an empty manifest. Count **expected checks**, not raw findings; one failing rule can generate many findings while counting as one failed gate.

### 14.2. Source Count Reconciliation per Run

```sql
SELECT
    run_id,
    COUNT(*) AS source_partition_n,
    SUM(expected_records) AS expected_records,
    SUM(captured_records) AS captured_records,
    COUNT(*) FILTER (
        WHERE source_state <> 'FINALIZED'
           OR captured_records IS NULL
           OR captured_records <> expected_records
           OR NULLIF(BTRIM(manifest_evidence_ref),'') IS NULL
    ) AS unready_source_partition_n,
    CASE
        WHEN COUNT(*) = 0 THEN 'NO_SOURCE_MANIFEST'
        WHEN COUNT(*) FILTER (
            WHERE source_state <> 'FINALIZED'
               OR captured_records IS NULL
               OR captured_records <> expected_records
               OR NULLIF(BTRIM(manifest_evidence_ref),'') IS NULL
        ) > 0 THEN 'SOURCE_NOT_RECONCILED'
        ELSE 'SOURCE_RECORD_COUNTS_MATCH'
    END AS source_count_state
FROM dq_run_source_partitions
WHERE run_id = 'R1'
GROUP BY run_id;
```

**Expected:** 3 partitions, expected `12,000`, captured `12,000`, `unready = 0`. This proves only **metadata count agreement**, not the absence of **offsetting missing + duplicate records**. Identity coverage, manifest integrity, and authoritative confirmation are distinct checks.

### 14.3. Run Decision Following FAIL → UNKNOWN → Readiness Precedence

The query below operates independently of `dq_run_release_decisions` to cross-check whether the **persisted decision aligns with evidence**:

```sql
WITH target_run AS (
    SELECT *
    FROM dq_evidence_runs
    WHERE run_id = 'R1'
),
rule_counts AS (
    SELECT
        COUNT(*) AS expected_required_n,
        COUNT(*) FILTER (
            WHERE derived_outcome = 'FAIL'
        ) AS failed_n,
        COUNT(*) FILTER (
            WHERE derived_outcome = 'INDETERMINATE'
        ) AS unknown_n
    FROM dq_required_rule_evidence_audit
    WHERE run_id = 'R1'
),
sources AS (
    SELECT
        COUNT(*) AS source_n,
        COUNT(*) FILTER (
            WHERE source_state <> 'FINALIZED'
               OR captured_records IS NULL
               OR captured_records <> expected_records
        ) AS unready_source_n
    FROM dq_run_source_partitions
    WHERE run_id = 'R1'
)
SELECT
    r.run_id, r.dataset_snapshot_id,
    r.policy_version, r.run_state,
    c.expected_required_n, c.failed_n, c.unknown_n,
    s.source_n, s.unready_source_n,
    d.decision AS recorded_decision,
    CASE
        WHEN c.failed_n > 0
            THEN 'BLOCKED_MANDATORY'
        WHEN r.run_state <> 'FINALIZED'
          OR r.source_manifest_state <> 'FINALIZED'
          OR r.policy_state <> 'APPROVED'
          OR r.expected_rule_manifest_state <> 'FINALIZED'
          OR c.expected_required_n = 0
          OR c.unknown_n > 0
          OR s.source_n = 0
          OR s.unready_source_n > 0
            THEN 'INDETERMINATE'
        ELSE 'REQUIRED_GATES_PASSED_PENDING_SCORE_AND_APPROVAL'
    END AS recomputed_gate_decision
FROM target_run AS r
CROSS JOIN rule_counts AS c
CROSS JOIN sources AS s
LEFT JOIN dq_run_release_decisions AS d
  ON d.run_id = r.run_id;
```

**Expected for R1:** `failed_n = 1`, `unknown_n = 1`; both `recorded_decision` and `recomputed_gate_decision` equal `BLOCKED_MANDATORY`.

**Scope note:** This query evaluates only **expected rule gates, source metadata, and policy state**. It does not verify an independent source registry, manifest signatures, composite dimension scores, approvals, or release execution. Therefore, the all-pass branch intentionally outputs **`REQUIRED_GATES_PASSED_PENDING_SCORE_AND_APPROVAL`**, **not** `ELIGIBLE_TO_PUBLISH`.

### 14.4. Catching Self-Contradictory Decision Rows

```sql
SELECT
    d.run_id,
    d.decision,
    d.publication_allowed,
    d.failed_required_n,
    d.unknown_required_n
FROM dq_run_release_decisions AS d
WHERE d.run_id = 'R1'
  AND (
      (d.failed_required_n > 0
          AND d.decision <> 'BLOCKED_MANDATORY')
      OR (d.decision <> 'ELIGIBLE_TO_PUBLISH'
          AND d.publication_allowed)
  );
```

**Expected on fixture:** zero rows. This catches only **internal contradictions inside the decision row**, not divergence from latest evidence; production must join against the recomputed query in Section 14.3, verify approvals, and persist decisions strictly **after run, expected manifest, and artifacts finalize**.

## 15. PostgreSQL: Tracing Offending Records and Separating Finding Counts

### 15.1. From a Failing Rule to Source Record References

```sql
SELECT
    r.run_id,
    r.batch_id,
    r.dataset_snapshot_id,
    r.source_manifest_id,
    f.finding_id,
    f.rule_id,
    e.rule_version,
    f.source_record_version_id,
    f.field_path,
    f.reason_code,
    a.storage_ref,
    a.sha256_hex AS metadata_digest,
    a.sensitivity_class
FROM dq_evidence_runs AS r
JOIN dq_run_record_findings AS f
  ON f.run_id = r.run_id
JOIN dq_run_expected_checks AS e
  ON e.run_id = f.run_id
 AND e.rule_id = f.rule_id
JOIN dq_evidence_artifacts AS a
  ON a.run_id = f.run_id
 AND a.artifact_id = f.evidence_artifact_id
WHERE r.run_id = 'R1'
  AND f.rule_id = 'CRITICAL_CUSTOMER_PRESENT'
ORDER BY f.finding_id;
```

**Expected:** two rows (`F-C-001`, `F-C-002`), same rule yet distinct `source_record_version_id`s. Expose **restricted refs** only—never push broken customer IDs or raw plaintext onto unprivileged dashboards. To map back to exact files/offsets, join through the **raw record envelope/lineage registry** pinned to the same snapshot ID; the sample schema avoids fabricating fake source locators.

### 15.2. Count Distinct Affected Records Accurately

```sql
SELECT
    run_id,
    rule_id,
    COUNT(*) AS finding_n,
    COUNT(DISTINCT source_record_version_id)
        AS distinct_affected_record_n
FROM dq_run_record_findings
WHERE run_id = 'R1'
GROUP BY run_id, rule_id
ORDER BY rule_id;
```

**Expected:** `finding_n = 2` and `distinct_affected_record_n = 2` on the customer rule. Whenever one record violates multiple fields and emits multiple findings, these two counts diverge. If attempt A1 timed out, **never count failed attempts toward invalid data records**.

### 15.3. Artifacts Missing or Unretrievable per Metadata

```sql
SELECT
    a.run_id,
    a.artifact_id,
    a.artifact_kind,
    a.evidence_state,
    a.retention_until,
    a.storage_ref
FROM dq_evidence_artifacts AS a
WHERE a.run_id = 'R1'
  AND (
      a.evidence_state <> 'AVAILABLE'
      OR a.storage_ref IS NULL
      OR BTRIM(a.storage_ref) = ''
  )
ORDER BY a.artifact_id;
```

**Expected on fixture:** zero rows. Keep in mind this inspects **DB metadata only**. Actually certifying artifacts requires an authorized evidence service executing **FETCH + digest verification + schema parse + object version verification**, recording audited attestations. Artifacts past retention may have zero surviving bytes—never assume `AVAILABLE` merely because metadata exists.

### 15.4. Separate Source Defects From Attempt Retries

```sql
SELECT
    r.run_id,
    COUNT(*) AS execution_attempt_n,
    COUNT(*) FILTER (
        WHERE a.execution_state = 'SUCCEEDED'
    ) AS succeeded_attempt_n,
    COUNT(*) FILTER (
        WHERE a.execution_state = 'FAILED_RETRYABLE'
    ) AS retryable_failed_attempt_n
FROM dq_evidence_runs AS r
JOIN dq_run_attempts AS a
  ON a.run_id = r.run_id
WHERE r.run_id = 'R1'
GROUP BY r.run_id;
```

**Expected:** 2 attempts, 1 succeeded, 1 retryable failed. The customer rule remains **one logical FAIL** with **2 record findings**. Never use attempt counts in any data-quality numerator.

## 16. Comparing Two Runs: Data Changes vs Policy Changes

When R2 arrives after PARTNER submits corrections and the ledger finalizes, trace:

| Factor | R1 | R2 | Meaning |
| --- | --- | --- | --- |
| Data snapshot | `S1` | `S2` | Source content/versions changed |
| Rule set | `V3` | `V3` | Evaluation logic unchanged |
| Policy | `P3` | `P3` | Thresholds/conditions unchanged |
| Reference snapshot | Ledger pending | Ledger finalized | Dependency changed |
| Customer missing | 2 | 0 | Likely valid correction |
| Ledger outcome | `NOT_READY` | PASS if balanced | Never assume PASS prior to measurement |
| Release decision | `BLOCKED` | `ELIGIBLE` only if all gates/scores/approvals pass | New run keeps independent audit |

When comparing **R1/S1/V3** against **R3/S1/V4** (identical data, different rules), a higher FAIL count stems from **new rule logic**, not degrading source quality. Run **shadow evaluations** and retain both versions.

### 16.1. Query Comparing Rule Outcomes Across Two Runs

Run this query once **`R2` is inserted** under the Section 10–11 schema:

```sql
SELECT
    COALESCE(a.rule_id, b.rule_id) AS rule_id,
    a.derived_outcome AS r1_outcome,
    a.observed_value AS r1_observed,
    b.derived_outcome AS r2_outcome,
    b.observed_value AS r2_observed,
    a.expected_rule_version AS r1_rule_version,
    b.expected_rule_version AS r2_rule_version
FROM (
    SELECT *
    FROM dq_required_rule_evidence_audit
    WHERE run_id = 'R1'
) AS a
FULL JOIN (
    SELECT *
    FROM dq_required_rule_evidence_audit
    WHERE run_id = 'R2'
) AS b
  ON a.rule_id = b.rule_id
ORDER BY rule_id;
```

**On the current R1-only fixture**, this returns R1's four rules with `NULL`s for R2—which **does not** prove R2 failed or lacked rules when R2 has not been created yet. Always verify **R2 existence and finalization** before comparing. In real comparisons, join `scope_key`, `policy_version`, and reference snapshots to avoid comparing incompatible metrics.

### 16.2. When Evidence Has Passed Retention

If raw snapshot S1 was purged per retention policy while aggregate metrics and redacted findings remain, you can still explain **the historical decision within surviving evidence bounds**, yet cannot promise **exact byte-level replay**. Record `replay_capability = LIMITED` (or equivalent) rather than restoring purged data unlawfully from backups or DLQs.

## 17. Java 17+: Structured Verification of Runs, Rules, and Artifacts

The Java 17 code below implements **database-independent verification logic**. It:

- Accepts a **run context**, `expectedRules`, settled `RuleResult` map, artifacts, and attempt history.
- Compares `observedValue` using **`BigDecimal`**, never `double`, near threshold boundaries.
- Refuses to mark missing results, missing evidence, version mismatches, or incomplete scans as PASS.
- Verifies a SHA-256 digest over **in-memory demo artifact contents**.
- Separates **execution attempts** from **rule outcomes** so A1's timeout never taints data validity.
- Returns **`BLOCKED_MANDATORY`** on any hard gate failure while retaining pending reasons.
- When all rules PASS, returns `GATES_PASSED_PENDING_SCORE_AND_APPROVAL`—**never auto-publishing**.

**Boundary:** This snippet keeps artifact bytes **simulated in RAM** so learners can run it without an object store. In production, store artifacts in immutable/versioned access-controlled storage with expected digests sourced from a trusted manifest—never compute digests from untrusted bytes and assert authenticity.

```java
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Instant;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class RunEvidenceVerifier {
    enum Applicability {
        APPLIES, NOT_APPLICABLE, UNKNOWN
    }

    enum EvaluationState {
        MEASURED, NOT_EVALUATED, EVALUATION_ERROR,
        REFERENCE_NOT_READY, REVIEW_REQUIRED
    }

    enum Comparator {
        EQ, LE, LT, GE, GT
    }

    enum GateOutcome {
        PASS, FAIL, INDETERMINATE, NOT_APPLICABLE
    }

    record RunContext(
        String runId,
        String datasetSnapshotId,
        String policyVersion,
        String evaluatorBuild,
        Instant asOf,
        boolean runFinalized,
        boolean sourceManifestFinalized,
        boolean ruleManifestFinalized,
        boolean policyApproved,
        long expectedSourceRecords,
        long capturedSourceRecords
    ) {}

    record ExpectedRule(
        String ruleId,
        String ruleVersion,
        boolean required,
        Applicability applicability,
        String applicabilityEvidenceRef,
        String evaluationMode,
        String metricUnit,
        Comparator comparator,
        BigDecimal threshold,
        long expectedUnits
    ) {}

    record RuleResult(
        String ruleId,
        String ruleVersion,
        String evaluatorBuild,
        EvaluationState state,
        BigDecimal observed,
        Long scannedUnits,
        String artifactId,
        String attemptId
    ) {}

    record Attempt(
        String attemptId,
        String executionState
    ) {}

    record EvidenceArtifact(
        String artifactId,
        String storageRef,
        String digestFromTrustedManifest,
        byte[] demoBytes
    ) {
        EvidenceArtifact {
            Objects.requireNonNull(artifactId);
            Objects.requireNonNull(storageRef);
            Objects.requireNonNull(digestFromTrustedManifest);
            Objects.requireNonNull(demoBytes);
            demoBytes = demoBytes.clone();
        }

        @Override
        public byte[] demoBytes() {
            return demoBytes.clone();
        }
    }

    record CheckOutcome(
        String ruleId,
        GateOutcome outcome,
        String reasonCode
    ) {}

    record RunDecision(
        String status,
        int expectedRequiredRules,
        List<String> failedRules,
        List<String> unknownReasons,
        List<String> notApplicableRules,
        List<CheckOutcome> perRule
    ) {}

    static boolean hasText(String value) {
        return value != null && !value.isBlank();
    }

    static String sha256Hex(byte[] bytes) {
        try {
            MessageDigest digest =
                MessageDigest.getInstance("SHA-256");
            return HexFormat.of().formatHex(
                digest.digest(bytes)
            );
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "SHA-256 unavailable", e
            );
        }
    }

    static boolean artifactVerified(
        EvidenceArtifact artifact
    ) {
        if (artifact == null
                || !hasText(artifact.artifactId())
                || !hasText(artifact.storageRef())
                || !artifact.digestFromTrustedManifest().matches(
                    "[0-9a-fA-F]{64}"
                )) {
            return false;
        }
        String recomputed = sha256Hex(
            artifact.demoBytes()
        );
        return recomputed.equalsIgnoreCase(
            artifact.digestFromTrustedManifest()
        );
    }

    static boolean passes(
        BigDecimal observed,
        BigDecimal threshold,
        Comparator comparison
    ) {
        int relation = observed.compareTo(threshold);
        return switch (comparison) {
            case EQ -> relation == 0;
            case LE -> relation <= 0;
            case LT -> relation < 0;
            case GE -> relation >= 0;
            case GT -> relation > 0;
        };
    }

    static CheckOutcome evaluateRule(
        ExpectedRule spec,
        RuleResult result,
        RunContext context,
        Map<String, EvidenceArtifact> artifacts,
        Set<String> successfulAttemptIds
    ) {
        String ruleId = spec.ruleId();
        if (spec.applicability()
                == Applicability.NOT_APPLICABLE) {
            // N/A is never a shortcut for evaluator timeout.
            boolean validNonApplication =
                hasText(spec.applicabilityEvidenceRef())
                && result == null;
            return validNonApplication
                ? new CheckOutcome(
                    ruleId, GateOutcome.NOT_APPLICABLE,
                    "APPLICABILITY_DOCUMENTED"
                )
                : new CheckOutcome(
                    ruleId, GateOutcome.INDETERMINATE,
                    "INVALID_NOT_APPLICABLE"
                );
        }
        if (spec.applicability() != Applicability.APPLIES
                || !hasText(spec.applicabilityEvidenceRef())
                || !"FULL_CENSUS".equals(spec.evaluationMode())
                || spec.expectedUnits() <= 0
                || spec.threshold() == null
                || spec.comparator() == null
                || !hasText(spec.metricUnit())) {
            return new CheckOutcome(
                ruleId, GateOutcome.INDETERMINATE,
                "INVALID_RULE_SCOPE_OR_POLICY"
            );
        }
        if (result == null) {
            return new CheckOutcome(
                ruleId, GateOutcome.INDETERMINATE,
                "MISSING_EXPECTED_RULE_RESULT"
            );
        }
        if (result.state() != EvaluationState.MEASURED) {
            return new CheckOutcome(
                ruleId, GateOutcome.INDETERMINATE,
                "UNREADY_" + String.valueOf(result.state())
            );
        }
        if (!Objects.equals(
                result.ruleId(), spec.ruleId()
            )
                || !Objects.equals(
                    result.ruleVersion(), spec.ruleVersion()
                )
                || !Objects.equals(
                    result.evaluatorBuild(),
                    context.evaluatorBuild()
                )
                || !successfulAttemptIds.contains(
                    result.attemptId()
                )) {
            return new CheckOutcome(
                ruleId, GateOutcome.INDETERMINATE,
                "RESULT_VERSION_OR_ATTEMPT_CONFLICT"
            );
        }
        if (result.observed() == null
                || result.scannedUnits() == null
                || result.scannedUnits() != spec.expectedUnits()
                || !hasText(result.artifactId())
                || !artifactVerified(
                    artifacts.get(result.artifactId())
                )) {
            return new CheckOutcome(
                ruleId, GateOutcome.INDETERMINATE,
                "MISSING_COUNT_OR_ARTIFACT_EVIDENCE"
            );
        }
        return passes(
            result.observed(),
            spec.threshold(),
            spec.comparator()
        ) ? new CheckOutcome(
            ruleId, GateOutcome.PASS, "THRESHOLD_MET"
        ) : new CheckOutcome(
            ruleId, GateOutcome.FAIL, "THRESHOLD_VIOLATED"
        );
    }

    static RunDecision evaluateRun(
        RunContext context,
        List<ExpectedRule> expectedRules,
        Map<String, RuleResult> ruleResults,
        Map<String, EvidenceArtifact> artifacts,
        List<Attempt> attempts
    ) {
        Objects.requireNonNull(context);
        Objects.requireNonNull(expectedRules);
        Objects.requireNonNull(ruleResults);
        Objects.requireNonNull(artifacts);
        Objects.requireNonNull(attempts);

        Set<String> successfulAttempts = new HashSet<>();
        Set<String> seenAttemptIds = new HashSet<>();
        List<String> unknown = new ArrayList<>();
        for (Attempt attempt : attempts) {
            if (attempt == null
                    || !hasText(attempt.attemptId())
                    || !seenAttemptIds.add(attempt.attemptId())) {
                unknown.add("INVALID_OR_DUPLICATE_ATTEMPT");
                continue;
            }
            if ("SUCCEEDED".equals(attempt.executionState())) {
                successfulAttempts.add(attempt.attemptId());
            }
        }

        List<String> failed = new ArrayList<>();
        List<String> notApplicable = new ArrayList<>();
        List<CheckOutcome> checks = new ArrayList<>();
        Set<String> expectedIds = new HashSet<>();
        int expectedRequired = 0;

        for (ExpectedRule spec : expectedRules) {
            if (spec == null
                    || !hasText(spec.ruleId())
                    || !expectedIds.add(spec.ruleId())) {
                unknown.add("INVALID_EXPECTED_RULE_MANIFEST");
                continue;
            }
            if (!spec.required()) {
                // Optional warnings are handled separately.
                continue;
            }
            expectedRequired++;
            CheckOutcome check = evaluateRule(
                spec, ruleResults.get(spec.ruleId()),
                context, artifacts, successfulAttempts
            );
            checks.add(check);
            switch (check.outcome()) {
                case FAIL -> failed.add(spec.ruleId());
                case INDETERMINATE -> unknown.add(
                    spec.ruleId() + ":" + check.reasonCode()
                );
                case NOT_APPLICABLE ->
                    notApplicable.add(spec.ruleId());
                case PASS -> { /* valid evidence */ }
            }
        }

        if (expectedRequired == 0) {
            unknown.add("NO_REQUIRED_RULES_IN_MANIFEST");
        }
        for (String resultRule : ruleResults.keySet()) {
            if (!expectedIds.contains(resultRule)) {
                unknown.add(
                    "UNEXPECTED_RESULT:" + resultRule
                );
            }
        }
        if (!context.runFinalized()
                || !context.sourceManifestFinalized()
                || !context.ruleManifestFinalized()
                || !context.policyApproved()
                || !hasText(context.runId())
                || !hasText(context.datasetSnapshotId())
                || !hasText(context.policyVersion())
                || !hasText(context.evaluatorBuild())
                || context.asOf() == null
                || context.expectedSourceRecords() <= 0
                || context.capturedSourceRecords()
                   != context.expectedSourceRecords()) {
            unknown.add("RUN_OR_SOURCE_CONTEXT_NOT_READY");
        }

        // FAIL takes release precedence while preserving pending reasons.
        String outcome;
        if (!failed.isEmpty()) {
            outcome = "BLOCKED_MANDATORY";
        } else if (!unknown.isEmpty()) {
            outcome = "INDETERMINATE";
        } else {
            outcome =
                "GATES_PASSED_PENDING_SCORE_AND_APPROVAL";
        }

        return new RunDecision(
            outcome, expectedRequired,
            List.copyOf(failed),
            List.copyOf(unknown),
            List.copyOf(notApplicable),
            List.copyOf(checks)
        );
    }

    static EvidenceArtifact demoArtifact(
        String artifactId, String content
    ) {
        byte[] bytes = content.getBytes(
            StandardCharsets.UTF_8
        );
        // Fixture only: digest computed over demo payload.
        // Production takes expected digests from trusted manifests.
        return new EvidenceArtifact(
            artifactId,
            "restricted:evidence/r1/" + artifactId,
            sha256Hex(bytes),
            bytes
        );
    }

    public static void main(String[] args) {
        RunContext context = new RunContext(
            "R1", "orders-source-s1",
            "ORDERS_RELEASE_POLICY_V3",
            "dq-sql-build-v6",
            Instant.parse("2026-12-10T00:00:00Z"),
            true, true, true, true,
            12000, 12000
        );

        List<ExpectedRule> specs = List.of(
            new ExpectedRule(
                "CRITICAL_CUSTOMER_PRESENT","3.0.0",true,
                Applicability.APPLIES,"restricted:scope/customer",
                "FULL_CENSUS","RECORDS",Comparator.EQ,
                BigDecimal.ZERO,12000
            ),
            new ExpectedRule(
                "CURRENCY_CODE_APPROVED","2.0.0",true,
                Applicability.APPLIES,"restricted:scope/currency",
                "FULL_CENSUS","RECORDS",Comparator.EQ,
                BigDecimal.ZERO,12000
            ),
            new ExpectedRule(
                "ACTIVE_ORDER_KEY_UNIQUE","2.3.0",true,
                Applicability.APPLIES,"restricted:scope/unique",
                "FULL_CENSUS","GROUPS",Comparator.EQ,
                BigDecimal.ZERO,12000
            ),
            new ExpectedRule(
                "LEDGER_RECONCILED","1.2.0",true,
                Applicability.APPLIES,"restricted:scope/ledger",
                "FULL_CENSUS","MINOR_UNITS",Comparator.EQ,
                BigDecimal.ZERO,12000
            )
        );

        Map<String, RuleResult> results = Map.of(
            "CRITICAL_CUSTOMER_PRESENT",
                new RuleResult(
                    "CRITICAL_CUSTOMER_PRESENT","3.0.0",
                    "dq-sql-build-v6",EvaluationState.MEASURED,
                    new BigDecimal("2"),12000L,
                    "customer-list","R1-A2"
                ),
            "CURRENCY_CODE_APPROVED",
                new RuleResult(
                    "CURRENCY_CODE_APPROVED","2.0.0",
                    "dq-sql-build-v6",EvaluationState.MEASURED,
                    BigDecimal.ZERO,12000L,
                    "currency-metric","R1-A2"
                ),
            "ACTIVE_ORDER_KEY_UNIQUE",
                new RuleResult(
                    "ACTIVE_ORDER_KEY_UNIQUE","2.3.0",
                    "dq-sql-build-v6",EvaluationState.MEASURED,
                    BigDecimal.ZERO,12000L,
                    "uniqueness-metric","R1-A2"
                ),
            "LEDGER_RECONCILED",
                new RuleResult(
                    "LEDGER_RECONCILED","1.2.0",
                    "dq-sql-build-v6",
                    EvaluationState.REFERENCE_NOT_READY,
                    null,null,"ledger-pending","R1-A2"
                )
        );

        Map<String, EvidenceArtifact> artifacts = Map.of(
            "customer-list",
                demoArtifact(
                    "customer-list",
                    "2 source record version refs (redacted)"
                ),
            "currency-metric",
                demoArtifact(
                    "currency-metric", "invalid=0,scanned=12000"
                ),
            "uniqueness-metric",
                demoArtifact(
                    "uniqueness-metric", "groups=0,scanned=12000"
                ),
            "ledger-pending",
                demoArtifact(
                    "ledger-pending","LEDGER_NOT_FINALIZED"
                )
        );

        List<Attempt> attempts = List.of(
            new Attempt("R1-A1","FAILED_RETRYABLE"),
            new Attempt("R1-A2","SUCCEEDED")
        );
        RunDecision decision = evaluateRun(
            context, specs, results, artifacts, attempts
        );
        System.out.println(decision.status());
        // BLOCKED_MANDATORY
        System.out.println(decision.failedRules());
        // [CRITICAL_CUSTOMER_PRESENT]
        System.out.println(decision.unknownReasons());
        // [LEDGER_RECONCILED:UNREADY_REFERENCE_NOT_READY]
        System.out.println(
            "required=" + decision.expectedRequiredRules()
        ); // required=4
    }
}
```

### 17.1. Invariants Intentionally Enforced by the Java Code

1. **Missing rule result:** `ruleResults.get(ruleId) == null` ⇒ `INDETERMINATE`.
2. **Version/build mismatch:** result does not match pinned evaluator ⇒ `INDETERMINATE`.
3. **Result from failed attempt:** cannot trust incomplete execution ⇒ `INDETERMINATE`.
4. **Missing artifact or digest mismatch:** insufficient evidence ⇒ `INDETERMINATE`.
5. **Incomplete scan:** `scannedUnits != expectedUnits` ⇒ refuses to accept 0 as PASS.
6. **One rule FAILS:** run is `BLOCKED` even alongside multiple PASS rules and a pending rule.
7. **N/A lacking applicability evidence:** refuses to mark the rule inapplicable.
8. **Empty rule manifest:** refuses to conclude "0 failed ⇒ all passed."
9. **Attempt failure is not invalid data:** failed attempts never inflate `failedRules`.
10. **No self-publication:** passing all rules clears only the gate layer; scoring, policy, approvals, and release transactions remain separate.

### 17.2. Boundaries of the Java Example

- `RunContext.expectedSourceRecords = 12000` is **input metadata**, not proof that all 3 sources/periods arrived; reconcile manifests and record identities outside Java.
- `EvidenceArtifact.demoBytes` holds in-memory synthetic bytes. Production needs **immutable storage, streamed byte digests, ACLs, artifact sizes/schemas/versions, and expiration checks**.
- `digestFromTrustedManifest` in the fixture hashes the same demo payload, testing SHA-256 mechanics only—**not provenance or authenticity**. Never reuse "self-hash then self-verify" as a security control.
- Sample `RuleResult` omits measurement units, assuming `ExpectedRule.metricUnit`. Production must persist units inside measurements/evidence and enforce compatibility.
- Sampling uncertainty and multi-currency ledger reconciliations are omitted; those require **dedicated contracts**.
- The toy code uses in-memory Maps/Lists without cross-worker synchronization; production requires DB transactions, unique constraints, append-only attempts, conflict checks, and deterministic serialization.

## 18. Closing Runs Safely and Preserving Evidence

A run **must not transition to `FINALIZED`** merely because a worker returned exit code 0. Follow a strict workflow:

```mermaid
flowchart TD
    A["Freeze source snapshot + approved policy"] --> B["Persist expected checks manifest"]
    B --> C["Create run + attempt IDs"]
    C --> D["Execute rule evaluators"]
    D --> E["Persist artifacts to protected immutable storage"]
    E --> F["Verify bytes, digests, object versions and ACL"]
    F --> G["Persist logical rule results and finding refs"]
    G --> H["LEFT JOIN expected checks with results"]
    H --> I{"Missing/invalid evidence?"}
    I -->|"Yes"| J["Record INDETERMINATE reasons"]
    I -->|"No"| K["Compute PASS/FAIL per rule"]
    J --> L["Compute policy decision with failed + unknown"]
    K --> L
    L --> M["Atomic finalization + audit + outbox"]
    M --> N["Separate approval/publication"]
```

### 18.1. Recommended Workflow

1. **Freeze inputs**: locked source manifest version, object/partition versions, expected record frame, rule/policy/schema/reference versions, cutoff, and permissions.
2. **Persist expected check manifest** before running, signed or frozen per governance. Resolve applicability scopes per partition with evidence.
3. **Start attempt** under `(run_id, attempt_id)`; record infra failures as `FAILED_RETRYABLE`/`PERMANENT` with sanitized reason codes.
4. **Materialize artifacts** into protected staging, verify content versions and digests, and restrict PII exposure. Publish artifact refs only once storage is durable.
5. **Insert logical rule results** keyed by `(run_id, rule_id, scope_key)`. On retry collisions, compare content fingerprints; raise a conflict on divergence rather than skipping via `DO NOTHING`.
6. **Reconcile expected vs actual**: missing results, version mismatches, scan coverage, artifact availability, N/A evidence, source coverage, and batch gates.
7. **Compute decision** under policy (`FAIL`/`UNKNOWN`/score) and emit a decision artifact holding reason refs.
8. **Finalize atomically** (inside one DB transaction alongside decision/outbox where feasible) and record audits; across multiple stores use outbox/saga/reconciliation.
9. **Publish separately** only after approvals, release manifests, and downstream preconditions clear, recording publication ID, timestamp, and lineage.

### 18.2. Preventing "Phantom Evidence"

Failure scenario:

```text
Artifact upload to object storage: FAIL
SQL metric row: committed
Worker returns SUCCESS
```

If `dq_run_rule_results.evidence_artifact_id` points to a missing object, dashboards report PASS with zero backing evidence. Prevent this by:

- Materializing artifacts **before** committing pointers in result rows.
- Verifying object versions and digests post-upload; binding states via transactions/outboxes.
- Returning `INCOMPLETE_EVIDENCE` and blocking publish if an artifact is temporarily unreadable—never swallowing missing refs with `COALESCE(evidence_ref, '')`.
- Monitoring orphan artifacts and dangling result references.

### 18.3. Retries and Consistency

```text
Same logical run + same raw/rule/version + same evidence digest
    -> idempotent replay is acceptable.

Same logical key + different observed/evidence payload
    -> CONFLICTING_RESULT: stop, review, new revision/run.

Same data snapshot + new rule/policy version
    -> new evaluation run, not overwrite old evidence.

Corrected source record version / late-arriving partition
    -> new source snapshot and new evaluation run.
```

**Never promise end-to-end exactly-once solely from Kafka offsets and PostgreSQL rows.** A practical architecture is **at-least-once processing + idempotent keys + transactional outbox + reconciliation**, verifying durable writes prior to committing checkpoints.

### 18.4. Run and Decision Event History

Alongside current status tables, emit immutable lifecycle events:

```json
{
  "run_id": "R1",
  "sequence": 6,
  "event_type": "RUN_FINALIZED",
  "previous_state": "RUNNING",
  "new_state": "FINALIZED",
  "actor_ref": "restricted:service/dq-engine",
  "reason_code": "ALL_EXPECTED_CHECKS_ACCOUNTED_FOR",
  "policy_version": "ORDERS_RELEASE_POLICY_V3",
  "decision": "BLOCKED_MANDATORY",
  "decision_artifact_id": "decision-proof",
  "recorded_at": "2026-12-10T00:04:00Z"
}
```

Here `ALL_EXPECTED_CHECKS_ACCOUNTED_FOR` means **every expected rule has a recorded outcome, including `REFERENCE_NOT_READY`**—not that every rule PASSED. If any expected rule lacks an outcome, finalization policy either blocks `FINALIZED` or finalizes explicitly as `INDETERMINATE`; keep the state contract uniform.

## 19. Security, Access Control, and Evidence Lifecycle

### 19.1. Why Error-Record Artifacts Easily Leak Sensitive Data

Error artifacts often contain **rejected records**, frequently more sensitive than published outputs:

- Malformed customer IDs, emails, phone numbers, or payment identifiers.
- Anomalous strings containing tokens, scripts, internal URLs, or unsanitized payloads.
- Raw event/CSV lines exposing extraneous fields to dashboards.
- Duplicate records whose accidental pairing exposes two distinct profiles.
- Query diagnostics leaking connection strings, SQL parameters, or internal paths.

**Never do this:**

```text
logger.error("Bad record = " + fullRawPayload);
send_email("DQ FAIL " + fullCustomerEmail);
public_dashboard.attach(rawRejectionList);
```

Use **sanitized reason codes and access-controlled pointers** instead:

```json
{
  "run_id": "R1",
  "rule_id": "CRITICAL_CUSTOMER_PRESENT",
  "reason_code": "MISSING_REQUIRED_CUSTOMER",
  "affected_records": 2,
  "evidence_ref": "restricted:evidence/r1/customer",
  "sensitivity": "RESTRICTED",
  "approved_view": "AGGREGATE_ONLY"
}
```

### 19.2. Separate Roles and Permissions

| Role | Allowed to View | Must Not Receive by Default |
| --- | --- | --- |
| Dashboard consumer | Aggregate metrics, reason codes, states, coverage | Raw PII |
| Data steward | Scoped findings, source lineage, case evidence | Mutating policies or deleting historical runs |
| Producer owner | Defect evidence belonging to their own source | Other tenants' sources |
| Platform operator | Sanitized attempt diagnostics, technical logs | Unnecessary raw sensitive payloads |
| Policy approver | Rule/policy versions, scopes, risks, decisions | Editing metrics on finalized runs |
| Authorized auditor | Purpose-scoped evidence and attestations | Bypassing retention or statutory limits |

Evidence services need **RBAC/ABAC**, access audit logs, short-lived signed URLs, encryption at rest/in transit, separation of duties, and bans on exporting raw data into stores lacking equivalent retention.

### 19.3. A Hash Alone Does Not Anonymize Data

Hashes of emails or national IDs are vulnerable to brute-force reversal over small domains. When linking record errors across runs:

- Prefer **qualified internal record-version references** inside restricted zones.
- If tokenization is required, use a managed key vault with strict access controls.
- Never publish deterministic hashes of sensitive IDs onto broad dashboards claiming anonymization.

Similarly, `SHA-256(artifact bytes)` checks byte integrity against a digest—**never creator identity, manifest authority, or data accuracy**.

### 19.4. Evidence and Retention

| Data Class | Why Retained | Upon Retention Expiry |
| --- | --- | --- |
| Raw / file versions | Re-evaluation and root-cause analysis | Purge/mask per policy; disallow byte replay |
| PII-bearing findings | Open cases or regulatory mandate | Redact/delete per policy and authorization |
| De-identified aggregates | DQ trend reporting | Keep under justified aggregate retention |
| Decision metadata / audits | Prove policy versions and verdicts | Retain redacted summary if mandated |
| Attempts / logs | Infra debugging and idempotency | Enforce short TTL; sanitize and restrict access |
| Object-store snapshots / backups / DLQs | Authorized recovery windows | Include explicitly in deletion/retention schedules |

**Conditional replay:** Once raw or reference artifacts legitimately expire, historical verdicts remain explainable from surviving metadata, yet **full byte-level re-verification becomes impossible**. Surface `EXPIRED` or `REPLAY_UNAVAILABLE` rather than promising perpetual replay.

### 19.5. Signatures, Digests, and Evidence Chains

For stronger assurance, chain proofs:

```text
artifact bytes/version -> SHA-256 digest
artifact metadata + digest -> canonical evidence manifest
manifest digest -> signed attestation by authorized service
run decision -> evidence manifest ID + signing key identity
```

**Four caveats:**

1. Canonical serialization must be **versioned**; JSON key ordering, line endings, encodings, or compression change hashes.
2. Signatures require **trust stores, key provisioning, rotation/revocation**, and signing policies—not a naked `signature=...` string.
3. A valid digest on artifact A never proves A came from rule B on snapshot C; bind **manifest and source lineage**.
4. Never embed private signing keys in evidence rows or Markdown; examples illustrate structure, not live keys.

## 20. Metrics Monitoring the Evidence System Itself

Beyond the six data dimensions, monitor **the verification and evidence pipeline itself**. Never conflate "check reliability" with "source data quality."

### 20.1. Recommended Metrics

| Metric | Formula / Definition | Interpretation |
| --- | --- | --- |
| `expected_required_rule_n` | Count of required rules in active manifest | Verification denominator |
| `required_rule_outcome_coverage` | Rules with outcome rows / expected required rules | Records captured—**not** conclusive proof |
| `conclusive_rule_coverage` | `(PASS + FAIL) / applicable required rules` | Rate of trustworthy verdicts |
| `unready_rule_n` | Count of `NOT_EVALUATED`, `ERROR`, `REFERENCE_NOT_READY`, missing evidence | Reasons blocking certainty |
| `failed_mandatory_rule_n` | Failing required gates | Any failure can BLOCK |
| `evidence_artifact_metadata_coverage` | Measured rules carrying artifact metadata / measured rules | Does not replace byte verification |
| `artifact_digest_verification_rate` | Artifacts passing real digest checks / expected artifacts | Storage integrity rate |
| `record_finding_locator_coverage` | Findings with valid source-record refs / traceable findings | Debuggability |
| `source_manifest_reconciliation` | Expected vs captured counts and identity coverage | Catches missing sources |
| `attempt_retry_rate` | Retryable failed attempts / total attempts | Engine stability |
| `logical_result_conflict_n` | Identical logical keys with conflicting fingerprints | Nondeterminism / idempotency defect |
| `run_finalization_lag` | `finalized_at − started_at` | Operational SLA |
| `evidence_upload_lag` | `artifact_durable_at − check_completed_at` | Surfaces slow evidence sinks |
| `evidence_ref_unavailable_n` | Refs unreadable under access/retention rules | Auditability health |
| `policy_version_distribution` | Runs per approved policy/rule version | Prevents mixing scoring rules |
| `backfill_supersession_n` | Runs superseded by justified revisions | Tracks historical restatements |
| `high_score_blocked_run_n` | High composite score yet mandatory gate FAILED | Prevents mistaking score for release |
| `publication_without_approved_decision_n` | Releases missing valid decisions/approvals | Critical governance breach |

### 20.2. Metrics for R1

```text
Expected required rules: 4
Has logical result row: 4
PASS: 2
FAIL: 1
INDETERMINATE: 1
NOT_APPLICABLE: 0
Execution attempts: 2
Retryable failed attempts: 1
Affected customer source record versions: 2
```

\[
\mathrm{OutcomeRowCoverage}=\frac{4}{4}=100\%,
\quad
\mathrm{ConclusiveRuleCoverage}=\frac{2+1}{4}=75\%.
\]

**Never declare "100% data quality"** from 100% outcome row coverage. That means only that **100% of rules recorded a status**, one of which FAILED and one of which lacked evidence. Decision is **BLOCKED**, while **75% conclusive** highlights the pending dependency.

### 20.3. SQL: Monitor Inconclusive Rules by Policy and Version

```sql
SELECT
    run_id,
    policy_version,
    rule_id,
    expected_rule_version,
    evaluation_state,
    expected_units,
    scanned_units,
    derived_outcome,
    evidence_artifact_id
FROM dq_required_rule_evidence_audit
WHERE derived_outcome = 'INDETERMINATE'
ORDER BY run_id, rule_id;
```

On the fixture, this returns `R1 / LEDGER_RECONCILED`. In production, filter by `run_state`, source owner, deadline, and risk tier so `RUNNING` runs do not mix with finalized runs.

### 20.4. SQL: Verify Consistency Between Metrics and Findings

For a rule contracted to define `missing_customer_count` as **distinct record versions**:

```sql
SELECT
    m.run_id,
    m.rule_id,
    m.observed_value,
    COUNT(DISTINCT f.source_record_version_id)
        AS distinct_record_findings,
    CASE
        WHEN m.observed_value =
             COUNT(DISTINCT f.source_record_version_id)
            THEN 'COUNT_RECONCILED'
        ELSE 'COUNT_EVIDENCE_MISMATCH'
    END AS evidence_count_check
FROM dq_run_rule_results AS m
LEFT JOIN dq_run_record_findings AS f
  ON f.run_id = m.run_id
 AND f.rule_id = m.rule_id
WHERE m.run_id = 'R1'
  AND m.rule_id = 'CRITICAL_CUSTOMER_PRESENT'
GROUP BY
    m.run_id, m.rule_id, m.observed_value;
```

**Expected:** `observed_value = 2`, `distinct_record_findings = 2`, `COUNT_RECONCILED`. Never apply this check blindly to every metric: `duplicate_group_count` counts **key groups**, not distinct record versions; `absolute_delta_minor` is a monetary delta that cannot compare against finding row counts.

### 20.5. Actionable Alerts

| Signal | Owner to Notify |
| --- | --- |
| Expected rule lacks result at run finalization | DQ orchestrator / policy owner |
| Artifacts missing or failing digest verification | Evidence storage owner |
| Reference unfinalized past SLA | Reference / source owner |
| Same logical key emits two conflicting outcomes | Evaluator / platform incident |
| Rule version mismatches policy manifest | DQ governance / CI deployment owner |
| Full-census rule scanned 11,999/12,000 records | Ingestion / validation; block PASS |
| High score yet critical rule FAILS | Data steward; block publish |
| PII-bearing evidence exposed to broad dashboard | Security / privacy incident |
| Revoked policy version still executing | Policy owner; check effective rules |
| Run FINALIZED yet decision artifact missing | Run finalizer / transaction owner |
| High retry spike after deploy | Platform / release engineering |
| One entire period source missing while run PASSES | Source manifest integrity incident |

Group alerts by `run_id`, `rule_id`, `reason_code`, `source`, and cutoff while linking to artifacts and record refs. **Never substitute grouped alerts for detailed evidence** during triage.

## 21. Runbook: Investigating a Quality Decision

### 21.1. Start From the Decision, Not the Score

When paged on `R1 BLOCKED_MANDATORY`:

1. Fetch `run_id`, `decision`, `policy_version`, and `decision_evidence_artifact_id`.
2. Confirm `run_state` and pinned `source_manifest`/`rule_manifest` versions.
3. Query `dq_required_rule_evidence_audit` for **all expected rules**, not just failures.
4. Inspect `CRITICAL_CUSTOMER_PRESENT FAIL`: threshold 0, observed 2, scanned 12,000, artifact `customer-list`.
5. Query `dq_run_record_findings` for the two restricted record refs and trace raw/source lineage with authorization.
6. Inspect `LEDGER_RECONCILED REFERENCE_NOT_READY`: which dependency/reference version is missing?
7. Inspect attempts to separate A1's timeout from A2's clean evaluation.
8. Decide between **source correction**, **rule fix**, **waiting on reference**, or **engine fix**—never override the outcome just to publish.

### 21.2. R1 Was Blocked for Multiple Distinct Reasons

```text
Confirmed data defect:
  CRITICAL_CUSTOMER_PRESENT = FAIL
  observed=2, scanned=12000

Unresolved dependency:
  LEDGER_RECONCILED = REFERENCE_NOT_READY
  observed=NULL

Historical execution issue:
  R1-A1 = FAILED_RETRYABLE / SQL_TIMEOUT
  R1-A2 = SUCCEEDED
```

Never collapse those three lines into `"pipeline failed"`. Data defects, unready dependencies, and infra issues have **different owners, SLAs, fixes, and KPI impacts**.

### 21.3. When the Producer Fixes the Two Records

1. Capture the **new source record versions** linked to the old record versions; never overwrite raw S1.
2. Seal **source snapshot S2**, validating source manifest, partitions, counts, and lineage.
3. Evaluate rules under approved policy on **S2** inside **`R2`**, building R2's expected-rules manifest.
4. Re-evaluate **all related rules**, not just customer checks—fixes can affect uniqueness, amounts, and referential integrity.
5. Wait for the ledger reference to finalize and record its exact `reference_snapshot_id`.
6. Compare R1 vs R2 across source versions, rule versions, metrics, findings, and decisions.
7. Once all gates, scores, and approvals pass, publish a **new data product version** and notify downstream consumers that read stale outputs.

**R1 remains unchanged.** Historical audits must continue showing R1 had two missing-customer records and an unready ledger.

### 21.4. When the Initial Rule Was Wrong, Not the Producer

A rule may misapply a country filter or parser default against contract. Once confirmed:

```text
R1: rule V3 on S1 -> FAIL
R3: corrected rule V4 on S1 -> PASS or different outcome
```

Record new `R3` with `rule_version = V4`, implementation fingerprint, and rule-change approval. Never rewrite `R1` to PASS or blame the producer merely because buggy V3 failed.

### 21.5. When Evidence Purged Legitimately per Retention

Artifact bytes may expire past legal retention windows. Runbook:

- Check retention policy and confirm `EXPIRED`/`REDACTED` status—never confuse missing permissions with purged bytes.
- Identify surviving metadata and aggregate evidence.
- Surface **`REPLAY_UNAVAILABLE/LIMITED`** whenever historical raw/reference versions are gone.
- Never unlawfully restore purged data from backups or DLQs.
- If deeper audit is required, escalate to data owner, legal, and privacy teams rather than arbitrarily extending retention.

## 22. Common Mistakes in Per-Run Evidence Persistence

| Mistake | Consequence | Better Design |
| --- | --- | --- |
| Storing only `run_status = SUCCESS` | Unclear whether data passed or the job simply exited | Separate run state, rule outcome, quality decision, and publication |
| Storing only one `quality_score` | High score hides failing gates or short denominators | Dimension metrics + expected rule gates + evidence |
| Using `latest` as the data snapshot | Replays inspect altered inputs | Immutable source/file/record versions |
| Omitting `source_manifest_id` | Unknown how many sources belonged in the batch | Authoritative versioned manifests |
| Deriving expected rules from actual output rows | Unexecuted rules vanish silently | Independent approved expected-checks manifest |
| Missing result ⇒ PASS | Timeouts or skipped checks count as healthy data | `INDETERMINATE` and alerts |
| `COALESCE(NULL, 0)` on unmeasured counts | Turns unknown into "0 errors" | Distinguish missing metric from verified 0 |
| `MEASURED` ⇒ PASS | Skips threshold comparison | Apply policy comparator and threshold |
| Comparing results without `rule_version` | Stale logic results pass for current rules | Bind policy/rule/evaluator fingerprints |
| `scanned = expected` ⇒ proves complete source | Offsetting missing + duplicate records slip past | Identity, partition, and manifest reconciliation |
| Reporting `sample_errors = 0` as `full_errors = 0` | Overstates statistical certainty | Sampling design + uncertainty or full census |
| One customer with 2 bad fields ⇒ 2 bad records | Inflates record defect rates | Distinct source-record versions vs findings |
| One retry timeout ⇒ one source FAIL | Blames producers for infra errors | Separate attempt diagnostics |
| Retries writing rule results as fresh entries | Multiplies defects and warps KPIs | Logical key + compare-on-conflict |
| `ON CONFLICT DO NOTHING` on differing evidence | Masks nondeterminism and lineage breaks | Flag conflict, open incident, mint revision |
| Dropping `REFERENCE_NOT_READY` from verdicts | Publishes without authoritative verification | Explicit dependency outcomes |
| Marking `NOT_APPLICABLE` when job skipped | Bypasses mandatory gates | N/A only with scope/version/applicability evidence |
| Self-hashing and self-verifying payloads | Proves nothing against trusted origin | Expected digests from authenticated source |
| Keeping only object URLs | Files get overwritten or deleted unchecked | Immutable version + digest + retention state |
| Digest omits compressed vs uncompressed bytes | Rechecks compute mismatched hashes | Explicit artifact representation/schema version |
| Artifact upload fails while metric row commits PASS | Phantom PASS with zero proof | Durable object + transaction/outbox |
| Logging raw payloads to ease debugging | Leaks PII and secrets | Sanitized reason codes, restricted refs |
| Collapsing PASS and N/A into `OK` | Obscures non-evaluated applicability scopes | Separate outcomes and applicability proof |
| Run `FINALIZED` ⇒ auto-`PUBLISHED` | Bypasses policy and approvals | Separate release decision and publication transaction |
| Overwriting old runs after remediation | Destroys historical incident traceability | New run + `supersedes` + audit |
| Rerunning only failing rules | Source fixes can break passing rules | Re-evaluate affected dependency graph / full policy |
| Comparing run scores across changed weights | Mistakes policy drift for data drift | Version-aware / shadow comparisons |
| Treating DB `AVAILABLE` as byte-verified | Objects may be missing or corrupted | Active digest verification in evidence service |
| Assuming PII hashes are anonymous | Vulnerable to dictionary reversal | Access controls and managed tokenization |
| Retaining raw infinitely "for audits" | Violates privacy retention and inflates risk | Policy-based retention + explicit replay limits |
| Dashboard shows 100% coverage when expected = 0 | Zero-divide or silently dropped source | Policy-defined N/A / UNKNOWN |
| Dropping prior cutoff states on backfill | Polishes away historical timeliness misses | Immutable as-of runs |
| Concluding quality from raw row counts ignoring grain | Counts attempts or duplicates as records | Pin grain and run identity reconciliations |
| Reporting `count = 0` when result row is absent | Conflates unexecuted checks with zero defects | `LEFT JOIN` expected → actual, preserve NULL |

## 23. Test Suite for Run Evidence Systems

Tests must enforce **evidence completeness**, not merely threshold comparison math.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | R1 has 4 expected rules: 3 `MEASURED` and 1 `REFERENCE_NOT_READY` | 2 PASS, 1 FAIL, 1 `INDETERMINATE`, decision `BLOCKED` |
| T02 | One rule omitted completely from result table | Expected `LEFT JOIN` still surfaces rule as `INDETERMINATE` |
| T03 | Rule lacks `evidence_artifact_id` | Cannot PASS even if `observed = 0` |
| T04 | Metadata lists artifact ref yet object is unretrievable | Evidence unavailable / `INDETERMINATE` per policy |
| T05 | Byte digest fails verification | Integrity incident; reject artifact as PASS proof |
| T06 | Artifact has `evidence_state = EXPIRED` | Reports replay limitation rather than claiming bytes exist |
| T07 | Rule result carries wrong `rule_version` | `INDETERMINATE`, version mismatch alert |
| T08 | Result carries different evaluator build from run | `INDETERMINATE` or conflict requiring investigation |
| T09 | Full-census rule expects 12,000, scans 11,999 | Refuses PASS even with `observed = 0` |
| T10 | Expected 12,000, scanned 12,000 with offsetting missing + duplicate | Source identity reconciliation catches gap |
| T11 | `observed_value = NULL`, comparator `EQ 0` | `INDETERMINATE`; never `COALESCE` to 0 |
| T12 | `observed = 0` with valid artifact, scope, version, census | PASS for that `EQ 0` gate; insufficient alone for whole run |
| T13 | `observed = 2`, threshold `EQ 0` | FAIL and blocks mandatory gate |
| T14 | One FAIL alongside one unexecuted rule | `BLOCKED`, retaining pending reasons |
| T15 | Run has 2 attempts: A1 timed out, A2 succeeded | 2 execution attempts, 1 logical result per rule |
| T16 | Retry with identical logical key and artifact fingerprint | Idempotent; zero duplicate findings |
| T17 | Same settled key shifts observed from 2 to 0 in finalized run | `CONFLICT`; refuse overwrite |
| T18 | A2 claims `SUCCEEDED` yet result references failed A1 | Reject result; `INDETERMINATE` |
| T19 | Run context lacks snapshot ID | Refuses to confirm complete evidence |
| T20 | Source manifest `DRAFT` while rules PASS | `INDETERMINATE` / `NOT_READY` |
| T21 | Unapproved policy version | Blocked from publish regardless of high score |
| T22 | Rule set manifest wiped empty | Never turn "0 FAILs" into PASS |
| T23 | N/A rule carries valid scope evidence | Excluded solely from applicable checks per policy |
| T24 | N/A rule lacks applicability evidence | `INDETERMINATE` |
| T25 | Source file omitted due to bad manifest | Cross-check against source registry catches gap |
| T26 | Source record missing while input/accepted counters look equal | Expected source manifest frame catches shortage |
| T27 | Single record triggers multiple findings | Distinct record count and finding count tracked independently |
| T28 | Accuracy rule SRS 200/12,000 finds 0 errors | Never asserts 0 population errors |
| T29 | Missed timeliness backfilled after deadline | Old run preserves late/missing status; new run re-evaluates |
| T30 | New source correction shares business key | New raw record version and new run R2 |
| T31 | Rule bug fixed from V3 to V4 on same S1 | New run; never overwrite R1 |
| T32 | SQL and Java use differently rounded thresholds | Boundary and policy-semantics tests |
| T33 | Score 99.9 yet mandatory rule FAILS | `BLOCKED_MANDATORY` |
| T34 | Gates PASS yet dimension score missing | `INDETERMINATE_SCORE` per policy |
| T35 | Gates and score pass without approval | Still `NOT_PUBLISHED` |
| T36 | Artifact upload succeeds then DB insert fails | Orphan artifact reconciliation and idempotent retry |
| T37 | DB result commits then artifact upload fails | Cannot finalize or publish with missing artifact |
| T38 | Raw contains PII and malicious strings | Plaintext kept out of logs; evidence service enforces ACLs |
| T39 | Audit arrives after artifact expires per retention | Discloses limitation; never restores against policy |
| T40 | Parallel workers emit conflicting results | Freeze/block release, open incident, mint new revision |
| T41 | Attempted `UPDATE` on `FINALIZED` run | Rejected by permissions, triggers, and workflows |
| T42 | Two policy versions give different outcomes on same snapshot | Compare shadow diff rather than claiming source drifted |
| T43 | `expected_units = 0`, source manifest unsealed | `INDETERMINATE`; never auto-`PASS_EMPTY` |
| T44 | Approved empty batch with 0 expected rows | Dedicated empty/N/A policy with evidence |
| T45 | Compressed bytes digest compared against uncompressed bytes | Catches representation mismatch |
| T46 | Object version name unchanged yet bytes altered | Digest/version control catches integrity breach |
| T47 | Latest state PASSES while auditing old cutoff | Read as-of run R1 rather than substituting newer runs |
| T48 | Multi-currency rule evaluates only VND | Currency-partition coverage fails / unknown |

### 23.1. Invariants to Automate

```text
if mandatory_fail_count > 0:
    release_decision = BLOCKED_MANDATORY

if mandatory_fail_count = 0 and required_rule_unknown_count > 0:
    release_decision = INDETERMINATE

if rule_result_missing and rule_expected:
    result = NOT_EVALUATED / INDETERMINATE

if result_state = MEASURED and no verified evidence:
    result cannot be accepted as PASS

if source_expected_frame is not finalized:
    quality_release cannot be declared complete

if same logical result key and content fingerprints differ:
    raise CONFLICTING_RESULT

if run_id is finalized:
    do not overwrite its raw/rule/decision history

if publication = PUBLISHED:
    require eligible decision, valid approval and recorded lineage
```

These invariants represent **behavioral contracts**, not runnable code snippets. In production, enforce them via database constraints, service logic, state machines, and integration tests covering object stores, queues, and identity providers.

### 23.2. SQL–Java Parity Testing

To confirm two implementations produce identical decisions:

1. Identical `run_id`, `dataset_snapshot_id`, source manifests, policy version, and `as_of`.
2. Identical **expected rule manifest** and applicability evidence—never derived from actuals.
3. Identical rule IDs/versions, evaluator build contract, and `FULL_CENSUS`/`SAMPLE` method.
4. Identical thresholds, comparators, units, and `NULL`/`NOT_APPLICABLE` handling.
5. Identical expected/scanned record grain and source coverage frame.
6. Identical artifact IDs/versions, digest algorithms, and byte representations/schemas.
7. Identical handling of execution attempts (`SUCCEEDED` vs `FAILED_RETRYABLE`).
8. Compare detailed per-rule outcomes before comparing the **overall decision**.
9. Compare `COUNT(DISTINCT affected records)` against finding counts and reason codes.
10. On any mismatch, raise `EVALUATOR_DISAGREEMENT`—never pick whichever engine reported fewer failures.

**Never hash self-generated simulated results and claim byte verification passed.** Require independent origins, permissions, and object versions.

## 24. Practice Exercises: Reading, Designing, and Verifying Evidence

### 24.1. Scenario A — Four Rules of R1

Given run `R1` over a 12,000-record batch:

| Rule | Expected Scanned | Actual Scanned | Observed | State |
| --- | ---: | ---: | ---: | --- |
| Customer completeness | 12,000 | 12,000 | 2 missing | `MEASURED` |
| Currency validity | 12,000 | 12,000 | 0 invalid | `MEASURED` |
| Active key uniqueness | 12,000 | 12,000 | 0 duplicate groups | `MEASURED` |
| Ledger reconciliation | 12,000 | Unmeasured | `NULL` | `REFERENCE_NOT_READY` |

All rules are mandatory with threshold `EQ 0`. Two attempts occurred (A1 timed out, A2 succeeded), source manifests are `FINALIZED`, and policy is `APPROVED`.

**Questions 1–8:**

1. How many expected required rules, PASS, FAIL, and INDETERMINATE outcomes exist?
2. Can the run conclude `ELIGIBLE_TO_PUBLISH`? Why?
3. Since A1 timed out, should `invalid_record_count` increase by 1?
4. When A2 succeeds and persists results, can `run_state` become `FINALIZED` while quality decision is `BLOCKED`?
5. If the ledger rule has no row in `dq_run_rule_results`, which query still surfaces it?
6. If ledger `observed = NULL`, can you use `COALESCE(NULL, 0)` and PASS?
7. If 2 defective customer record versions share the same business key, what is the invalid **raw record version** rate? Can it count as 1 distinct business entity?
8. If actual scanned customer rows equal 11,999 with `observed missing = 0`, does the gate PASS?

### 24.2. Scenario B — Designing Run Envelopes and Artifacts

Batch `payments-20261210` pulls from two raw files and one reference snapshot. Auditing is required for 6 months within approved retention.

**Questions 9–16:**

9. List at least 12 run envelope fields needed to reproduce sources, rules, and decisions accurately.
10. Propose idempotency keys for a logical result and for an execution attempt.
11. Define artifact metadata including content ref, SHA-256, schema/version, sensitivity, and retention.
12. Why does computing `sha256Hex(actualBytes)` and saving it as expected digest fail to prove producer data integrity?
13. If an S3-compatible object ETag reads `a1b2...`, can you assume it is the byte MD5?
14. If an artifact holds bank account numbers, what should a dashboard-only reviewer see?
15. Once raw files expire lawfully under retention, how should replay capability be reported?
16. A decision from `R1` is superseded by `R2`; what linkage must persist, and what R1 data must stay untouched?

### 24.3. Scenario C — PostgreSQL

**Questions 17–24:**

17. Write a query listing every required rule of R1 including those **missing a result row**.
18. Write a query finding `MEASURED` rules lacking an `AVAILABLE` artifact.
19. Write a query counting `FAILED_RETRYABLE` and `SUCCEEDED` attempts per run.
20. Write a query comparing the customer rule's `observed_value` against distinct record versions in findings.
21. If `expected_rules` holds 5 rows and results hold 4 PASS rows, why does `COUNT(PASS) = 4` not prove completeness?
22. Write a query checking `source_state = 'FINALIZED'` and `expected_records = captured_records` per source.
23. If a V2 rule result enters a run expecting V3, what outcome applies?
24. Once R2 exists, write a query comparing R1/R2 outcomes and rule versions, and explain why snapshots and policies must also be compared.

### 24.4. Scenario D — Java and Commit Ordering

A worker executes 3 attempts for one rule on the same snapshot:

```text
A1: timeout, no logical measurement
A2: measured value=2, evidence artifact A uploaded
A3: retry after checkpoint failure, measured value=2, artifact A
```

**Questions 25–30:**

25. How many attempt records and how many settled logical rule results belong in storage?
26. If A3 instead yields `observed_value = 0` for the exact same key/run/rule, how should the system react?
27. Why must artifact durability and digest verification complete before the decision trusts a result?
28. If source offsets commit before artifacts/results persist and the worker crashes, what happens?
29. Why is `BigDecimal.compareTo` preferable to `double` near financial or rate thresholds?
30. When all gates PASS yet policy still requires a score and approval, which state applies instead of `PUBLISHED`?

### 24.5. Scenario E — Operations and Evidence Limits

**Questions 31–36:**

31. Explain the difference between `OutcomeRowCoverage = 100%` and `ConclusiveRuleCoverage = 75%` in R1.
32. Can `SUM(captured) = SUM(expected)` prove batch-wide source completeness? Give a counterexample.
33. An accuracy check sampling 200/12,000 records finds 0 errors; what extra evidence is required before generalizing to the population?
34. A run scores 99.8 while a hard customer gate FAILS; what is the proper verdict?
35. An artifact expired lawfully under retention; how should dashboards separate intentional policy expiration from operational evidence loss?
36. Design grouped alerting for 10,000 findings on one rule and source while still letting data stewards inspect authorized record-level evidence.

## 25. Guided Answers and Explanations

### 25.1. Questions 1–8: States of R1

1. **4 expected required rules**: **2 PASS**, **1 FAIL** (customer), and **1 INDETERMINATE** (ledger). Total expected must never shrink to only non-null measurements.
2. No. The run is **`BLOCKED_MANDATORY`** because the customer gate requires `EQ 0` while observing 2, and the ledger also lacks its reference. Decision records retain both failed and unknown counts.
3. No. A1 was an **execution timeout**, offering zero evidence of invalid source records. Track it under **execution error / retry metrics**, never invalid record counts.
4. Yes. `run_state = FINALIZED` records that all four rules reached closed states; quality decision stays `BLOCKED` and publication stays forbidden. Policies restricting `FINALIZED` strictly to all-measured runs are valid too—just stay consistent and **never equate job completion with quality PASS**.
5. Start from `dq_run_expected_checks` and `LEFT JOIN dq_run_rule_results` on `(run_id, rule_id)`. `m.rule_id IS NULL` exposes unrecorded rules.
6. No. `NULL` means **unmeasured**, not zero. Emit `REFERENCE_NOT_READY` with dependency/diagnostic evidence.
7. Measured at source record versions, **two distinct raw record versions** out of 12,000 yield `2/12000 ≈ 0.01667%`. That may map to one business entity if grain/keys prove it, yet **never silently swap denominators or semantics** outside the contract.
8. No. Under a 12,000 full-census policy, `scanned = 11999` lacks full coverage to certify zero population errors. Outcome is **`INDETERMINATE / INCOMPLETE_EVIDENCE`**, never PASS.

### 25.2. Questions 9–16: Run Envelope, Lineage, Privacy

9. Minimum fields: `run_id`, `batch_id`, `data_product_id`, `dataset_snapshot_id`, `source_manifest_id/version`, source partition refs/versions, `policy_id/version`, `rule_set_version`, `evaluator_build`, `parser/schema_version`, `reference_snapshot_id`, `evaluation_scope/grain`, `evaluation_as_of`, `started_at`, `finalized_at`, `run_state`, `decision_ref`, and `supersedes_run_id` when applicable.
10. Logical rule result: `(run_id, rule_id, rule_version, scope_key)`. Execution attempt: `(run_id, attempt_id)` or sequence with unique constraint. Source record locators need independent identities—never use retry numbers as business keys.
11. Artifact metadata: `artifact_id`, `run_id`, `kind`, `storage_ref`, `object_version`, `digest_algorithm`, `sha256_hex`, `byte_size`, `schema_version`, `produced_at`, `sensitivity_class`, `evidence_state`, `retention_until`, and creator service identity.
12. **Generating expectations from actual bytes** only confirms self-consistency; it never proves producer/manifest authority or that the artifact reflects the right snapshot and rule. Expected digests need an independent trust chain.
13. No. ETags vary across object stores, multipart uploads, encryption, and provider rules. Specify an explicit **digest algorithm and byte representation** in contract rather than assuming `ETag == MD5`.
14. Dashboards expose only **aggregate counts, rule ID/version, reason code, status, and masked/tokenized refs**. Account details require an authenticated, audited evidence service with RBAC/ABAC.
15. Report `EVIDENCE_EXPIRED` or `REPLAY_LIMITED/UNAVAILABLE` per surviving assets. Never promise full byte reconstruction or unlawfully recover purged data from backups/DLQs.
16. Store `R2.supersedes_run_id = 'R1'`, source snapshot/policy/rule refs, revision reason, and actor. **Never mutate R1**: its findings, rule results, attempts, snapshots, `as_of`, and verdict stay intact for retention audits.

### 25.3. Questions 17–24: PostgreSQL Queries

17. See Section 13.3:

```sql
SELECT e.run_id, e.rule_id, e.rule_version,
       m.evaluation_state, m.observed_value
FROM dq_run_expected_checks AS e
LEFT JOIN dq_run_rule_results AS m
  ON m.run_id = e.run_id
 AND m.rule_id = e.rule_id
WHERE e.run_id = 'R1' AND e.required;
```

18. Filter `MEASURED` then `LEFT JOIN` artifacts:

```sql
SELECT m.run_id, m.rule_id, m.evidence_artifact_id
FROM dq_run_rule_results AS m
LEFT JOIN dq_evidence_artifacts AS a
  ON a.run_id = m.run_id
 AND a.artifact_id = m.evidence_artifact_id
WHERE m.run_id = 'R1'
  AND m.evaluation_state = 'MEASURED'
  AND (
      a.artifact_id IS NULL
      OR a.evidence_state <> 'AVAILABLE'
  );
```

Note: this checks **metadata** only, not external storage bytes/digests.

19. See Section 15.4: `COUNT(*) FILTER (WHERE execution_state = 'FAILED_RETRYABLE')` and `COUNT(*) FILTER (WHERE execution_state = 'SUCCEEDED')` grouped by `run_id`—yielding 1 and 1 on R1.
20. See Section 20.4: compare `COUNT(DISTINCT source_record_version_id)` scoped to `(rule_id, run_id)` against the rule metric only when the rule contract counts distinct records.
21. **The fifth rule may never have run.** With 5 expected, 4 PASS, and 1 missing, coverage is **4/5** and the run is inconclusive. Never treat actual rows as the expected list.
22. See Section 14.2, or:

```sql
SELECT run_id, source_id,
       expected_records, captured_records,
       source_state
FROM dq_run_source_partitions
WHERE run_id = 'R1'
  AND (
      source_state <> 'FINALIZED'
      OR captured_records IS DISTINCT FROM expected_records
  );
```

Fixture returns 0 rows. Also verify source registry and record identities—not counts alone.

23. **`INDETERMINATE / RESULT_VERSION_MISMATCH`**; never accept a V2 metric as V3. Reusing V2 requires an explicit policy/run revision.
24. See Section 16.1: diff `rule_id/scope_key`, `rule_version`, `observed`, and `outcome` across R1/R2, plus `source_snapshot_id`, `policy_version`, reference versions, and `evaluation_mode` so measurement shifts are not mistaken for source data shifts.

### 25.4. Questions 25–30: Retries, Artifacts, and Java

25. **3 attempt records** (A1, A2, A3) and **1 settled logical rule result** per `(run, rule, scope)` assuming A2 and A3 agree. Attempt counts never inflate findings.
26. When the same logical key produces 0 instead of 2 on retry, raise **`CONFLICTING_RESULT / NONDETERMINISTIC_EVALUATION`**, preserve both attempts' evidence, investigate inputs/SQL/timestamps/cutoff, and open a formal revision—**never** silently skip via `ON CONFLICT DO NOTHING` or pick the cleaner number.
27. Without durable storage and verified digests, decisions can link to **phantom artifacts or corrupted bytes**. Complete artifact persistence, verify integrity, and store metadata before finalizing results/decisions; across stores use outboxes/reconciliation.
28. Crashing after committing offsets yet before saving evidence risks skipping the message/file permanently, losing verdicts or lineage. Commit checkpoints strictly after required writes are durable, paired with idempotent retries.
29. `BigDecimal.compareTo` preserves exact decimal semantics for money and rates, avoiding binary floating-point rounding drift around thresholds like `0.1`. Still standardize **scale, rounding, and currency units** inside policy.
30. Use `GATES_PASSED_PENDING_SCORE_AND_APPROVAL` or `ELIGIBLE_TECHNICALLY / WAITING_APPROVAL` per state model—**never `PUBLISHED`** before approvals and release execution complete.

### 25.5. Questions 31–36: Coverage, Sources, Sampling, and Monitoring

31. `OutcomeRowCoverage = 4/4 = 100%` means all four expected rules wrote an outcome row. `ConclusiveRuleCoverage = 3/4 = 75%` reflects only two PASS and one FAIL measured definitively while ledger stays `REFERENCE_NOT_READY`. **Neither implies 100% clean data.**
32. No. One missing record plus one duplicated record leaves `SUM(captured) = SUM(expected)`; reconcile **identities/locators/partition sets, signed manifests, and deduplication**.
33. Require **sampling frame, selection method/seed, sample size, population size, strata/weights if any, observed failures, reference version**, and **confidence bounds/uncertainty** matching the sampling plan. 0/200 never proves 0 errors across 12,000.
34. **`BLOCKED_MANDATORY`**. Composite scores are compensatory; mandatory gates on critical customer fields cannot be offset by high scores elsewhere.
35. `EXPIRED`/`REDACTED` per approved policy differs from `UNAVAILABLE_CORRUPT`/`MISSING_OBJECT` caused by infra failures. Retain expiration decisions, actors, timestamps, object states, and audits to distinguish them while disclosing replay limits.
36. Group incidents by `(source_system, batch_id, rule_id, rule_version, reason_code, window)` with `affected_record_count`, `findings_count`, `severity`, `owner`, `first/last_seen`, and `evidence_manifest_ref`. Keep record-level refs inside RBAC-protected audited stores—never blast 10,000 raw payloads into alerts.

## 26. Per-Run Evidence Implementation Checklist

- [ ] Defined **business batch, source snapshot, evaluation run, execution attempt, and publication** as distinct entities.
- [ ] Tagged every run with `run_id`, `batch_id`, `data_product_id`, `dataset_snapshot_id`, `source_manifest_id`, policy/rule_set versions, and `as_of`.
- [ ] Anchored **expected sources, partitions, and frames** to authoritative contracts rather than observed outputs.
- [ ] Locked **expected rule manifest** independently of results, including requiredness, applicability, and rule versions.
- [ ] Stored parser, schema, SQL/Java evaluator build fingerprints, reference snapshots, and temporal validity.
- [ ] Separated `event_at`, `source_received_at`, `evaluation_as_of`, `evaluated_at`, `recorded_at`, and `published_at`.
- [ ] Recorded `metric_name`, `metric_unit`, `comparator`, `threshold`, `observed`, `expected_units`, and `scanned_units` per rule at exact grain.
- [ ] Required **full-scope proof** for full-census zero-defect rules; never stretched clean samples to zero-error population claims.
- [ ] Granted PASS only when rule version/build, scope/applicability, comparator, and evidence all align.
- [ ] Separated `PASS`, `FAIL`, `NOT_EVALUATED`, `EVALUATION_ERROR`, `REFERENCE_NOT_READY`, `REVIEW_REQUIRED`, and `NOT_APPLICABLE`.
- [ ] Permitted N/A strictly with **applicability evidence**, never on unexecuted/timed-out jobs.
- [ ] Marked missing expected results as **`INDETERMINATE`** instead of assuming 0 FAIL.
- [ ] Enforced **`BLOCKED`** on any mandatory FAIL regardless of high composite score, while preserving unknown rules.
- [ ] Separated run `FINALIZED` from quality `PASS` and `PUBLISHED`.
- [ ] Attached immutable/content-addressed refs or object versions, SHA-256, byte size, schema version, sensitivity, and timestamps/expiry to every artifact.
- [ ] Verified bytes/digests against **expected values from trusted manifests** rather than self-hashing.
- [ ] Standardized artifact representation: encoding, canonicalization, compression state, and hash algorithm.
- [ ] Verified evidence link retrievability under RBAC/ABAC and PII protections.
- [ ] Persisted **record/group findings** with rule/record versions, field paths, and reason codes; separated affected records from finding counts.
- [ ] Prevented retries/attempts from multiplying findings via logical keys and content-conflict checks.
- [ ] Persisted artifacts durably before settling rule results/decisions; used outboxes/reconciliations across stores.
- [ ] Committed checkpoints strictly after required writes became durable.
- [ ] Finalized runs only once all expected checks carried outcomes or documented unknown reasons.
- [ ] Saved decision artifacts listing **blocking rules, unknown rules, scope, source/policy refs, and approval state**.
- [ ] Kept `ELIGIBLE_TO_PUBLISH` separate from `PUBLISHED`; gated release on approvals, permissions, and lineage.
- [ ] Blocked edits to runs/results after `FINALIZED`; routed corrections/backfills to new runs/snapshots with `supersedes`.
- [ ] Reconciled expected vs captured sources and identity coverage so missing + duplicate cannot cancel out.
- [ ] Stored versioned scores, weights, denominators, and metric definitions across all six dimensions.
- [ ] Refused to re-normalize away missing dimensions when policy mandates all six.
- [ ] Monitored outcome coverage, conclusive coverage, mandatory FAILs, pending references, unavailable artifacts, and retry conflicts separately.
- [ ] Monitored **evidence-system health** separately from **source data quality**.
- [ ] Kept raw payloads and PII out of broad logs/DLQs/dashboards using restricted refs and audited evidence services.
- [ ] Enforced retention, erasure, and legal policies; flagged replay limits once raw data expires.
- [ ] Preserved historical cutoff snapshots even after late arrivals or policy changes.
- [ ] Tested PASS/FAIL/UNKNOWN boundaries, version mismatches, missing artifacts, digest failures, and idempotent retries.
- [ ] Verified SQL–Java parity on **identical snapshots and policies**, not just displayed scores.
- [ ] Confirmed technical completion only after **full Markdown readback** or transactional verification per workflow; comprehensive domain QA stays separate.

## 27. Key Takeaways

**Per-run quality evidence forms a traceable chain: sealed source/manifest → snapshot → run and attempts → expected rules → measurements/findings → artifacts → decision → publication and revision history.** A `SUCCESS` status does not prove data quality; a `0` without denominators and artifacts does not prove zero defects; a high score never overrides a failing mandatory gate.

In the **DATA_QUALITY** module, pin **exact data and policy versions**, separate **source defects from evaluator failures**, protect **expected manifests and immutable evidence**, use **PostgreSQL for expected–actual reconciliation**, and use **Java to validate outcomes, versions, digests, and thresholds**. Evidence is truly actionable only when **sources and methods are explicit, artifacts stay retrievable under proper permissions and retention, run histories stay immutable, and every release decision remains explainable at its exact cutoff**.
