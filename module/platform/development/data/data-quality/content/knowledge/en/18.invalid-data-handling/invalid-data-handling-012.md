# Post-Remediation Quality Verification and Closing the Feedback Loop

> **Chapter:** Invalid Data Handling  
> **Module:** DATA_QUALITY  
> **Goal:** Verify that a data fix genuinely resolves the exact root cause and scope; rerun quality rules against aligned evidence and snapshots; reconcile source data, replicas, reports, and consumers; establish auditable incident closure/reopen criteria; and feed investigation learnings back into **data contracts, quality rules, tests, baselines, and monitoring**. Practice with PostgreSQL, Java 17, profiling, invalid data handling, and pipelines.

## 1. The Hard Question: Is Fixing One Record Enough to Close an Incident?

At a retail enterprise, the system detects multiple orders from source `SALES_A` whose monetary amounts were accidentally scaled by 10x after deploying a new normalization version. Operations verifies the invoices, fixes the source or transform rules, and reruns the pipeline. The job runner reports **`JOB_SUCCESS`**.

Yet at that very moment, all of the following may still be true:

- Some records were corrected at the source while others sit awaiting approval.
- The source reached the new version, yet `curated.orders` still holds an older checkpoint.
- Detail tables look right, yet daily revenue totals still reflect pre-fix amounts.
- An entire `source_system` dropped a partition, emitting zero rows to inspect.
- An accuracy rule could not run yet because reference invoices are still unfinalized.
- A consumer reported "event received" without materializing or reconciling payloads.
- Detectors continue flagging the exact same bug on fresh data because **producer prevention is missing**.

**`JOB_SUCCESS` only states a technical step finished—never final proof that data is right, consumers received everything, and the bug will not recur.** Treat this as a full **remediation loop**: detection, confirmation, fixing, re-verification, reconciliation, closure sign-off, and preventive improvements.

### 1.1. Running Example

Suppose the investigation manifest confirms **200 logical order records** potentially affected. Progress across phases:

| Phase | Observation | What can you conclude? |
| --- | --- | --- |
| 1 | 200 records sit in evidenced `affected_scope`. | Initial scope defined; zero records proven fixed yet. |
| 2 | 180 records applied corrections with versions and approvals; 20 await proof. | Source correction coverage = `180/200 = 90%`. |
| 3 | 165/180 records passed post-fix DQ rules; 15 await references. | Post-fix verification coverage among **fixed records** = `165/180 ≈ 91.67%`; not all fixed records are verified healthy. |
| 4 | 150 records fully reconciled across **all required consumers**. | Full downstream reconciliation coverage across 200 records = `150/200 = 75%`. |
| 5 | Prior-period total revenue dashboard is not yet restated. | Business reports cannot yet be declared corrected. |
| 6 | Scale guard is still absent at the producer. | The **recurrence-prevention loop** remains open even if past data recovers. |

Numbers are illustrative. **Never close an incident off 180/180**, because 20 unfixed records cannot vanish from the denominator, and 30 corrected records still unfinished downstream are not yet end-to-end complete.

### 1.2. Three Non-Interchangeable Milestones

1. **`REMEDIATION_APPLIED`:** the source fix or updated transform has been committed/deployed.
2. **`POST_FIX_VERIFIED`:** post-fix checks verify outputs on the exact version, entities, and proof sources.
3. **`INCIDENT_CLOSED`:** all closure criteria are approved—covering downstream targets, coverage rates, residual risks, audits, and follow-up ownership.

Systems can model a state like `RECOVERED_PENDING_PREVENTION`: serving data is reconciled, while preventive actions carry owners and due dates. **Do not conflate "long-term improvement pending" with "live data is still corrupt"**; closure vs. follow-up workflows belong to policy.

## 2. Scope of Post-Remediation Verification

### 2.1. What to Verify, and Where?

| Layer | What must be verified | Example evidence |
| --- | --- | --- |
| **Authoritative source** | Corrected value/version or compensating event took effect. | Correction ledger, source state, approval, independent document. |
| **Raw and lineage** | Original data stays intact per retention; fixes remain traceable. | Raw event ID/hash, before/after versions, correction ID. |
| **Transform/staging** | Calculations, schemas, mappings, and units/timezones fixed cleanly. | Transform version, raw-to-curated reconciliation, sample proofs. |
| **Curated/current projection** | Fix landed on exact keys without stale events overwriting it. | `source_version`, payload hash, consumer inbox/checkpoint. |
| **Derived datasets** | Aggregates, features, marts, and caches recomputed for right periods. | Rebuild manifest, aggregate totals, correction/restatement versions. |
| **Business consumers** | Mandatory targets ingested and applied fixes per contract/SLA. | Required consumer manifest, applied versions, reconciliation receipts. |
| **Full-scope quality** | P/F/U/N/A rules scored cleanly across the expected set. | Expected rule instances, run IDs, reference watermarks, evidence refs. |
| **Recurrence prevention** | Root causes and detection gaps fixed according to risk level. | RCA, tests, alert/rule versions, owner, due date, regression tracking. |

**A single successful SQL `UPDATE` never substitutes for this entire matrix.** Verification scope flows from impact/dependency manifests, not whichever consumers happened to send callbacks.

### 2.2. Verification Units: Record, Event, Partition, Aggregate, Consumer

- `record`: one logical order/customer/measurement under a namespaced key.
- `event`: one domain event per event ID/idempotency key; retries can produce multiple physical deliveries.
- `partition`: period/date/source carrying an expected manifest.
- `aggregate`: summary table recomputable by grain, filter, and business time.
- `consumer`: a projection/report/target obligated to reflect the correction.
- `rule instance`: a specific rule execution bound to a scope/version/timestamp.

Never add "15 bad events + 3 bad partitions + 2 late consumers" into "20 wrong records." Those are **distinct measurement grains** needing separate denominators.

### 2.3. Know **Who Has Authority to Verify Truth**

Data engineers can confirm SQL ran cleanly, yet monetary/customer truth often requires business-owner sign-off. Separate approval roles:

1. **Data owner:** defines field truth and authoritative documents/references.
2. **Engineering owner:** confirms source/transform fixed at the right version and replayed safely.
3. **Consumer owner:** confirms downstream copies, reports, and side effects reconciled.
4. **Incident owner:** certifies scope, residual risk, SLA accounting, and closure decision.

For sensitive or regulated data, store approvals and evidence under governance policy. Never grant a detector truth-verification authority solely off a high anomaly score.

## 3. Separate Post-Fix Quality Outcomes from Execution Status

### 3.1. Four Outcomes of a Quality Rule

| Outcome | Post-remediation meaning | What you must never infer |
| --- | --- | --- |
| `PASS` | Rule executed with complete snapshot/references and evidence proves compliance. | Does not guarantee unrelated rules or other consumers pass. |
| `FAIL` | Rule had sufficient conditions and proved violations still exist. | Does not automatically mean the entire fix failed if confined to one record. |
| `INSUFFICIENT_DATA` | Rule applies, yet lacks documents, readiness, snapshots, or minimum sample size. | Neither PASS, FAIL, nor N/A. |
| `NOT_APPLICABLE` | Rule genuinely exempt **with proof** per scope/policy. | Never assign due to job timeout or difficulty checking. |

**`MISSING_RESULT`** belongs to the **collection layer** when an expected rule instance lacks any trustworthy result; keep it distinct instead of flipping it into PASS or U. Record `execution_status` (`SUCCEEDED`, `TIMEOUT`, `FAILED`, or `NOT_STARTED`) independently from quality outcome.

### 3.2. Fixed Record, Unfinalized Reference

Suppose `customer_id` was fixed per document, yet the customer registry has not reached the required watermark. `CUSTOMER_EXISTS_AS_OF_EVENT` remains **`INSUFFICIENT_DATA`** in that check run—never force PASS just because the correction ticket says APPROVED. Meanwhile, `REFERENCE_DELIVERY_SLA` may score `FAIL` if the reference missed its contractual deadline.

### 3.3. `N/A` Does Not Erase the Duty to Check

`ORDER_AMOUNT_POSITIVE` legitimately scores N/A on an event verified as `event_type=HEARTBEAT`. Yet if `event_type` is `NULL`, we cannot even tell whether it is an order → U. A fix need not update `SEARCH_INDEX` if that consumer **does not depend on the edited fields per contract**; mark N/A with manifest/evidence rather than silently dropping non-responsive consumers.

### 3.4. Overall Verification State Differs from Correction State

```text
correction_decision = APPROVED
source_mutation = APPLIED
post_fix_rule_outcome = INSUFFICIENT_DATA
distribution_status = PUBLISHED
consumer_reconciliation = PARTIAL
incident_status = VERIFYING
```

This combination is completely valid: the fix applied and events published, yet **insufficient proof exists to close the incident**. Conversely, a source rule scoring PASS never guarantees Kafka relays or caches updated properly.

## 4. Design Post-Fix Verification Before Executing Remediation

Before running fixes, draft a **verification plan** tied to the incident:

| Field | Required content |
| --- | --- |
| `incident_id`, `remediation_version` | Separates initial fix decision from subsequent reruns. |
| `affected_scope_id` | List of logical keys, sources, tenants, partitions, and impacted periods. |
| `before_reference` | Pre-fix snapshot or source version. |
| `expected_after_reference` | Target source/transform version, effective time, and checkpoint. |
| `quality_rule_set` | Mandatory/advisory rules, versions, and applicability conditions. |
| `required_consumers` | Targets requiring reconciliation plus per-target SLAs. |
| `truth_evidence` | Independent documents/registries/datasets confirming accuracy. |
| `expected_outputs` | Aggregates, dashboards, ledger entries, or caches needing updates. |
| `success_criteria` | PASS conditions, coverage targets, tolerances, hard gates, deadlines. |
| `reopen_policy` | Triggers reopening the incident if regression or drift reappears. |

**Never build the plan from whatever succeeded**, or completely missing records and silent consumers drop out of the denominator. Pull `expected` sets from versioned, owned impact manifests and dependency catalogs.

### 4.1. Fully Namespaced Keys and Timestamps

A logical key may read:

```text
(tenant_id, source_system, source_record_id)
```

If sources recycle IDs by year/branch, add namespace segments per contract. Never join on `order_id` alone in multi-tenant platforms. Capture distinct timestamps:

- `event_at`: when the business event occurred.
- `correction_effective_at`: when the correction takes business effect.
- `source_recorded_at`: when the source committed the new version.
- `evaluated_at`: when post-fix checks evaluated against a pinned snapshot/time.
- `consumer_applied_at`: when the consumer persisted the update.
- `reconciled_at`: when reconciliation evidence verified alignment.

Backdated effective times may force rebuilding **prior periods**, not merely updating today's current table.

### 4.2. Selecting Baselines and Regression Control Groups

Never claim victory by comparing `COUNT(errors_before)` across 10,000 records against `COUNT(errors_after)` across only 8,000 records: 2,000 missing records create an illusion of fewer errors. Enforce:

1. **Same-scope comparison:** evaluate identical affected logical keys before vs. after.
2. **Expected new arrivals:** include post-fix arrivals per independent scope manifest rather than locking only to the old cohort.
3. **Control/unaffected cohort:** inspect untouched sources/groups to detect regressions leaking into healthy data.
4. **Metric semantics:** align units, currencies, timezones, rule versions, and effective-date logic.
5. **Quarantine and excluded rows:** expose unresolved exclusions explicitly instead of polishing numbers by dropping bad rows.

If rule policies shifted between before and after, **raw error rates are incomparable** unless both periods are re-scored under identical rules or reconciled via approved restatement.

## 5. Verifying Data Rightness Across All Six Quality Dimensions

### 5.1. Six-Dimension Checklist

| Dimension | Post-remediation verification question | Example rule/evidence |
| --- | --- | --- |
| **Completeness** | Are all expected records/partitions/fields present, including previously silent sources? | Manifest IDs, source watermarks, required fields, `COUNT DISTINCT`. |
| **Validity** | Do fixes obey formats, domains, ranges, and effective-dated standard codes? | Schemas, `CHECK` constraints, catalog versions, conditional required fields. |
| **Accuracy** | Are values confirmed against reality/authoritative proof? | Supporting documents, raw-to-truth reconciliation, verification sign-off. |
| **Consistency** | Do fixes, replicas, and derived facts share versions and semantics? | Source↔curated↔consumer checks, unit/time/currency, payload hashes. |
| **Uniqueness** | Did retries, rekeys, replays, or JOIN fanouts introduce duplicates? | Logical keys, event IDs, uniqueness/duplicate checks. |
| **Timeliness** | Did fixes reach every mandatory target within SLAs? | Commit/dispatched/applied/reconciled timestamps, checkpoints. |

Fixing a monetary accuracy incident can inadvertently introduce **duplicate aggregates** when events replay twice. Therefore post-checks must run not only **the rule that initially FAILED**, but also **regression checks** matched to the repair mechanism.

### 5.2. Side-Effect Checks Matched to Remediation Method

| Fix approach | Extra post-fix checks |
| --- | --- |
| Versioned source `UPDATE` | Concurrency/CAS, audit trail, outbox, consumer versions, stale-event overwrites. |
| Transform/FX fix | Units, rate versions, historical backfill, rounding, confirm source stayed untouched. |
| Dedup/event replay | Ensure distinct valid events for one entity survived; idempotent side effects and counts. |
| Identity merge/split | Link history, cannot-link rules, access permissions, entity aggregates, split compensation. |
| Adding catalog code | Effective-date validity, older mappings, compatibility contracts. |
| Policy deletion/masking | Tombstone propagation, erasure scope, zero resurrection from old snapshots. |
| Closed-period correction | Restatement/compensating ledger, business approvals, consumer sign-offs. |

### 5.3. Separating Remaining Data Defects from Measurement Outages

If a verification job times out, data quality remains **inconclusive**. Log an execution failure and retry rather than auto-marking all records `FAIL`. If reference data arrives late, U is methodologically proper, yet the incident lacks proof to close. Only when a rule succeeds and finds violations do you get a data quality `FAIL`.

## 6. Evidence-Gated Verification Workflow

```mermaid
flowchart TD
    A["Incident + verified impact manifest"] --> B["Versioned remediation + audit"]
    B --> C["Rebuild/replay impacted data"]
    C --> D{"Source/partitions/refs ready?"}
    D -->|No| E["INSUFFICIENT_DATA + owner + recheck"]
    D -->|Yes| F["Run post-fix rules + regression checks"]
    F --> G{"Mandatory FAIL or missing results?"}
    G -->|Yes| H["Hold/rework, preserve evidence"]
    G -->|No| I["Reconcile required consumers + aggregates"]
    I --> J{"All expected consumers and outputs verified?"}
    J -->|No| K["Retry/backfill/restate + checkpoints"]
    K --> I
    J -->|Yes| L["Owner reviews residual risk and RCA"]
    L --> M{"Closure criteria approved?"}
    M -->|No| H
    M -->|Yes| N["Versioned CLOSED snapshot + feedback actions"]
    N --> O["Monitor recurrence/reopen trigger"]
    O -->|Regression detected| P["REOPENED with new evidence/version"]
    P --> B
    E --> D
    H --> B
```

### 6.1. Not Every Incident Must Block on Long-Term Engineering Work

Suppose monetary amounts are fixed, all required consumers reconciled, and post-fix rules pass; adding extra CI tests is scheduled for next week. Separate two statuses:

- `DATA_RECOVERED`: serving data is restored and reconciled.
- `PREVENTION_ACTION_OPEN`: preventive action has an owner and due date.

Whether to allow `CLOSED_WITH_TRACKED_ACTIONS` or hold incidents open until prevention deploys is a **policy choice**, never a reason for the system to drop follow-ups silently. Either way, open actions need tracking, escalation, and effectiveness checks.

### 6.2. When Must an Incident Stay Open?

- Records in the affected manifest remain unverified or unfixed.
- Hard-rule `FAIL`s lack an approved exception waiver.
- Mandatory rules sit at `INSUFFICIENT_DATA` or `MISSING_RESULT`, blocking confirmation.
- Required consumers lag/mismatch or aggregates still need restatement.
- Lack of an independent manifest leaves true blast radius unknown.
- Corrections lack source versions/proof or face identity conflicts.
- Mandatory legal/business reconciliation sign-offs are missing.

**"Zero new alerts"** also proves nothing on its own: detectors might be down or source feeds missing.

## 7. PostgreSQL: Modeling Evidence and Expected Targets

To illustrate, consider PostgreSQL tracking a monetary incident with **record-level affected scope**. The `dq_verify` schema models a **verification/reconciliation store** without assuming source and all real consumers share one DB. Across separate databases, ingest **frozen snapshots and checkpoint metadata** into the control store before joining. Parameter placeholders `:incident_id`, `:run_id` represent **bind parameters**, not raw psql literals.

### 7.1. Affected Scope From an Independent Manifest

```sql
CREATE SCHEMA IF NOT EXISTS dq_verify;

CREATE TABLE dq_verify.incident_scope (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    tenant_id text NOT NULL,
    source_system text NOT NULL,
    source_record_id text NOT NULL,
    expected_source_version bigint NOT NULL
        CHECK (expected_source_version >= 1),
    expected_amount_minor bigint NOT NULL,
    currency_code text NOT NULL,
    independent_truth_ref text NOT NULL,
    source_checkpoint_ref text NOT NULL,
    included_at timestamptz NOT NULL,
    PRIMARY KEY (incident_id, scope_key),
    UNIQUE (
        incident_id, tenant_id, source_system, source_record_id
    )
);
```

`scope_key` consistently identifies **one logical record inside the incident**. Namespacing `(tenant_id, source_system, source_record_id)` prevents collisions across systems. `expected_amount_minor` must originate from **verified proof**—never invent "expected truth" off an anomaly score alone. Unverified suspects can sit in a separate investigation manifest marked `truth_state=UNRESOLVED`; for simplicity, this table holds approved repair scope. When reporting **overall incident** completion, include unapproved items from the full impact manifest too.

### 7.2. Post-Correction Source Snapshot

```sql
CREATE TABLE dq_verify.source_observed (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    run_id text NOT NULL,
    snapshot_ready boolean NOT NULL,
    source_version bigint,
    amount_minor bigint,
    currency_code text,
    source_snapshot_ref text,
    observed_at timestamptz NOT NULL,
    PRIMARY KEY (incident_id, scope_key, run_id),
    FOREIGN KEY (incident_id, scope_key)
        REFERENCES dq_verify.incident_scope(incident_id, scope_key)
);
```

`snapshot_ready` must be confirmed via source watermarks/manifests, never assumed just because "one row appeared." If a record is absent from `source_observed` while the snapshot is unready, post-checks return **U**; once the snapshot finalizes and a mandatory record stays absent, a dedicated completeness check raises **`FAIL`**.

### 7.3. Expected Checks vs. Actual Execution Results

```sql
CREATE TABLE dq_verify.expected_checks (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    mandatory boolean NOT NULL DEFAULT TRUE,
    hard_gate boolean NOT NULL DEFAULT FALSE,
    PRIMARY KEY (incident_id, scope_key, rule_id),
    FOREIGN KEY (incident_id, scope_key)
        REFERENCES dq_verify.incident_scope(incident_id, scope_key)
);

CREATE TABLE dq_verify.actual_checks (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    rule_id text NOT NULL,
    run_id text NOT NULL,
    tested_source_version bigint,
    execution_status text NOT NULL CHECK (
        execution_status IN (
            'SUCCEEDED','TIMEOUT','FAILED','NOT_STARTED'
        )
    ),
    quality_outcome text CHECK (
        quality_outcome IN (
            'PASS','FAIL','INSUFFICIENT_DATA',
            'NOT_APPLICABLE'
        )
    ),
    applicability_verified boolean NOT NULL DEFAULT FALSE,
    evidence_ref text,
    reason_code text,
    evaluated_at timestamptz,
    PRIMARY KEY (incident_id, scope_key, rule_id, run_id)
);
```

**Usage guard:** `expected_checks` must come from a versioned rule catalog/verification plan audited against policy. Any scope entry lacking rows in `expected_checks` is a **configuration gap to fix**, never "zero rules required." `actual_checks` stores multiple runs; verification filters strictly to the **pinned `run_id`** rather than reusing old runs.

### 7.4. Expected Downstream Targets and Actual Receipts

```sql
CREATE TABLE dq_verify.expected_consumers (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    consumer_name text NOT NULL,
    required boolean NOT NULL DEFAULT TRUE,
    expected_by timestamptz NOT NULL,
    contract_version text NOT NULL,
    PRIMARY KEY (incident_id, scope_key, consumer_name),
    FOREIGN KEY (incident_id, scope_key)
        REFERENCES dq_verify.incident_scope(incident_id, scope_key)
);

CREATE TABLE dq_verify.consumer_receipts (
    incident_id uuid NOT NULL,
    scope_key text NOT NULL,
    consumer_name text NOT NULL,
    run_id text NOT NULL,
    receipt_state text NOT NULL CHECK (
        receipt_state IN (
            'APPLIED','PENDING','GAP','FAILED'
        )
    ),
    applied_source_version bigint,
    observed_amount_minor bigint,
    observed_currency_code text,
    checkpoint_ready boolean NOT NULL,
    evidence_ref text,
    applied_at timestamptz,
    reconciled_at timestamptz,
    PRIMARY KEY (
        incident_id, scope_key, consumer_name, run_id
    )
);
```

`receipt_state=APPLIED` does not guarantee right amounts/currencies; verify **checkpoint, version, payload, and evidence** together. A consumer intentionally omitting amounts requires its own **consumer-specific reconciliation rule** rather than fabricating fake monetary fields; this SQL intentionally models consumers storing full amount projections.

### 7.5. Are Derived Outputs Required?

Summary systems track a separate per-incident obligation list:

```sql
CREATE TABLE dq_verify.expected_outputs (
    incident_id uuid NOT NULL,
    output_key text NOT NULL,
    output_type text NOT NULL,
    expected_version text NOT NULL,
    required boolean NOT NULL DEFAULT TRUE,
    PRIMARY KEY (incident_id, output_key)
);

CREATE TABLE dq_verify.output_verifications (
    incident_id uuid NOT NULL,
    output_key text NOT NULL,
    run_id text NOT NULL,
    verified_version text,
    execution_status text NOT NULL,
    quality_outcome text,
    evidence_ref text,
    verified_at timestamptz,
    PRIMARY KEY (incident_id, output_key, run_id)
);
```

For example, `output_key=DAILY_REVENUE:2026-12-09` may require recomputing totals for the correction's business date. If an incident **genuinely impacts zero derived outputs**, the dependency owner must explicitly certify `no_required_outputs_verified=true` in closure policy rather than inferring "no outputs" from an empty table.

### 7.6. Production Structural Hardening

The DDL above enforces baseline uniqueness, yet **is insufficient alone** for production:

- Add FKs/scope checks linking actual receipts, output verifications, and contracted dependency versions.
- Pin source/consumer snapshots via immutable artifact IDs; reject mixed incompatible cutoffs within one `run_id`.
- Enforce effective-time checks across `rule_version`, `contract_version`, and `expected_version`.
- Separate opaque evidence refs from raw personal documents, enforcing ACLs and retention.
- Block unauthorized audit edits/deletes, storing approvers and decision pointers in append-only ledgers.
- Verify `incident_scope` against the **full impact manifest**. If scope omits 10 impacted records, checks on the remainder can still hit 100% PASS falsely.

## 8. PostgreSQL: Post-Remediation Source Verification

### 8.1. Checking Against Expected Version and Verified Values

Join from the expected manifest onto `source_observed` for the **target run**:

```sql
SELECT
    s.incident_id,
    s.scope_key,
    s.tenant_id,
    s.source_system,
    s.source_record_id,
    s.expected_source_version,
    o.source_version AS observed_version,
    s.expected_amount_minor,
    o.amount_minor AS observed_amount_minor,
    CASE
        WHEN o.scope_key IS NULL
            THEN 'INSUFFICIENT_DATA'
        WHEN o.snapshot_ready IS DISTINCT FROM TRUE
            THEN 'INSUFFICIENT_DATA'
        WHEN o.source_version IS NULL
            THEN 'FAIL'
        WHEN o.source_version < s.expected_source_version
            THEN 'FAIL'
        WHEN o.source_version > s.expected_source_version
            THEN 'INSUFFICIENT_DATA'
        WHEN o.amount_minor IS DISTINCT
                FROM s.expected_amount_minor
          OR o.currency_code IS DISTINCT
                FROM s.currency_code
            THEN 'FAIL'
        WHEN NULLIF(BTRIM(s.independent_truth_ref), '') IS NULL
            THEN 'INSUFFICIENT_DATA'
        ELSE 'PASS'
    END AS source_post_fix_outcome
FROM dq_verify.incident_scope AS s
LEFT JOIN dq_verify.source_observed AS o
  ON o.incident_id = s.incident_id
 AND o.scope_key = s.scope_key
 AND o.run_id = :run_id
WHERE s.incident_id = :incident_id
ORDER BY s.scope_key;
```

**Important note:** observed versions exceeding `expected_source_version` may reflect subsequent legitimate updates. Here they score **U** to avoid false verdicts against plans outside the verification target. Production systems should advance approved target snapshots/versions and **verify as-of truth** instead of blindly failing newer versions.

When `o.scope_key IS NULL`, the query cannot tell whether the source record is missing or only the **snapshot load** is missing; rely on independent readiness manifests. Once snapshot completeness is confirmed and a mandatory record stays missing, a completeness check returns `FAIL`. **Never treat an absent JOIN match as proof of a data defect when metadata is incomplete.**

### 8.2. Fixing Money Fails If Keys Got Swapped

Even if amounts match, assigning `(tenant_id, source_system, source_record_id)` to the wrong entity remains a critical error. Accuracy proof must tie documents to **the exact order, entity, and period**. Source records are never valid merely because numbers happen to match.

### 8.3. Checking Uniqueness After Replay

On a current-state table contracted at one row per key:

```sql
SELECT
    tenant_id,
    source_system,
    source_record_id,
    COUNT(*) AS rows_per_logical_order
FROM dq_fix_source_snapshot_for_review
WHERE run_id = :run_id
GROUP BY
    tenant_id, source_system, source_record_id
HAVING COUNT(*) > 1;
```

`dq_fix_source_snapshot_for_review` is an **illustrative table name** for a grain-enforced physical snapshot; it is outside section 7 DDL. If running only the provided DDL, query your readable source table or create an equivalent view/snapshot **in your practice sandbox**. **Never run this query on an event log and call multiple events for one `order_id` duplicates.**

### 8.4. Reconciling Expected Totals

```text
expected_logical_keys_by_manifest = 200
confirmed_source_versions_applied = 180
verified_post_fix_pass = 165
source_not_fixed_or_unknown = 20
source_fixed_but_unverified = 15
```

Over this 200-record cohort, `165` PASSED within **corrected records**—never report "165/165 everything passed." Annotate every metric with scope, denominator, and proof criteria; never confuse "committed" with "re-verified."

## 9. PostgreSQL: Re-Scoring Every Rule Without Dropping Missing Results

### 9.1. `LEFT JOIN` From Expected Rules

```sql
WITH expected_vs_actual AS (
    SELECT
        e.incident_id,
        e.scope_key,
        e.rule_id,
        e.rule_version,
        e.mandatory,
        e.hard_gate,
        r.execution_status,
        r.quality_outcome,
        r.tested_source_version,
        r.evidence_ref,
        r.reason_code,
        CASE
            WHEN r.rule_id IS NULL
                THEN 'MISSING_RESULT'
            WHEN r.execution_status IS DISTINCT FROM 'SUCCEEDED'
                THEN 'MISSING_RESULT'
            WHEN r.tested_source_version
                    IS DISTINCT FROM s.expected_source_version
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS effective_outcome
    FROM dq_verify.expected_checks AS e
    JOIN dq_verify.incident_scope AS s
      ON s.incident_id = e.incident_id
     AND s.scope_key = e.scope_key
    LEFT JOIN dq_verify.actual_checks AS r
      ON r.incident_id = e.incident_id
     AND r.scope_key = e.scope_key
     AND r.rule_id = e.rule_id
     AND r.run_id = :run_id
    WHERE e.incident_id = :incident_id
)
SELECT
    scope_key, rule_id, rule_version,
    mandatory, hard_gate,
    execution_status, quality_outcome, effective_outcome,
    reason_code, evidence_ref
FROM expected_vs_actual
ORDER BY scope_key, rule_id;
```

**Why check `tested_source_version`?** An old `PASS` on v7 never proves v8 passes. This logic strictly requires the exact planned version. If a valid v9 already landed, expand the plan/snapshot with approval before re-scoring instead of forcing v8 checks onto v9.

### 9.2. Counting Verification States and Hard Gates

Extending the `expected_vs_actual` CTE from section 9.1:

```sql
-- Continuation of the same expected_vs_actual CTE from section 9.1,
-- not a standalone query.
SELECT
    COUNT(*) AS expected_rule_instances,
    COUNT(*) FILTER (WHERE effective_outcome = 'PASS')
        AS pass_instances,
    COUNT(*) FILTER (WHERE effective_outcome = 'FAIL')
        AS fail_instances,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'INSUFFICIENT_DATA'
    ) AS insufficient_instances,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'MISSING_RESULT'
    ) AS missing_instances,
    COUNT(*) FILTER (
        WHERE effective_outcome = 'NOT_APPLICABLE'
    ) AS verified_na_instances,
    COUNT(*) FILTER (
        WHERE mandatory IS TRUE
          AND effective_outcome NOT IN (
              'PASS','NOT_APPLICABLE'
          )
    ) AS mandatory_unresolved_or_failed,
    COUNT(*) FILTER (
        WHERE hard_gate IS TRUE
          AND effective_outcome = 'FAIL'
    ) AS verified_hard_failures
FROM expected_vs_actual;
```

**Trap:** if a scope item lacks expected rule rows altogether, total `COUNT(*)` looks clean while hiding a configuration gap. Check separately:

```sql
SELECT
    s.scope_key,
    s.source_record_id
FROM dq_verify.incident_scope AS s
WHERE s.incident_id = :incident_id
  AND NOT EXISTS (
      SELECT 1
      FROM dq_verify.expected_checks AS e
      WHERE e.incident_id = s.incident_id
        AND e.scope_key = s.scope_key
  );
```

If this query returns rows, **never close the incident** based on `0 failed rules`: there is no proof those records were checked at all.

### 9.3. `U` and `MISSING` Trigger Distinct Actions

- `INSUFFICIENT_DATA` + `REFERENCE_NOT_READY`: inspect source readiness, wait/schedule recheck; post-SLA, a separate delivery rule may FAIL.
- `INSUFFICIENT_DATA` + `MIN_SAMPLE_NOT_MET`: extend observation windows or review cohorts per policy instead of fabricating conclusions.
- `MISSING_RESULT` + `TIMEOUT`: inspect executor resources, retry budgets, and run/version parameters.
- `MISSING_RESULT` + unverified `NOT_APPLICABLE`: fix applicability metadata; keep the rule in scope meantime.
- Evidenced `FAIL`: remediate further or roll back/compensate; never downgrade hard fails to U/M.

Each case requires its own `reason_code`, owner, `recheck_at`, evidence ref, SLA, and case log. **Never let a timed-out verification job return `QUALITY_PASS`.**

## 10. PostgreSQL: Reconciling All Required Consumers and Outputs

### 10.1. Consumers Must Confirm **Right Application**, Not Just "Receipt"

Reconcile `expected_consumers` against receipts **for the current verification run**. Here consumers carry `source_version`, `amount_minor`, and `currency_code` matching source; when targets store transformed metrics, evaluate contracted transformation checks instead of comparing raw values.

```sql
WITH consumer_status AS (
    SELECT
        e.incident_id,
        e.scope_key,
        e.consumer_name,
        e.required,
        e.expected_by,
        s.expected_source_version,
        s.expected_amount_minor,
        s.currency_code AS expected_currency_code,
        r.receipt_state,
        r.applied_source_version,
        r.observed_amount_minor,
        r.observed_currency_code,
        r.checkpoint_ready,
        r.reconciled_at,
        CASE
            WHEN r.consumer_name IS NULL
                THEN 'MISSING_RECEIPT'
            WHEN r.checkpoint_ready IS DISTINCT FROM TRUE
                THEN 'INSUFFICIENT_DATA'
            WHEN r.receipt_state IS DISTINCT FROM 'APPLIED'
                THEN 'NOT_APPLIED'
            WHEN r.applied_source_version
                    IS DISTINCT FROM s.expected_source_version
                THEN 'VERSION_MISMATCH'
            WHEN r.observed_amount_minor
                    IS DISTINCT FROM s.expected_amount_minor
              OR r.observed_currency_code
                    IS DISTINCT FROM s.currency_code
                THEN 'PAYLOAD_MISMATCH'
            WHEN NULLIF(BTRIM(r.evidence_ref), '') IS NULL
              OR r.reconciled_at IS NULL
                THEN 'INSUFFICIENT_EVIDENCE'
            ELSE 'RECONCILED'
        END AS consumer_verification
    FROM dq_verify.expected_consumers AS e
    JOIN dq_verify.incident_scope AS s
      ON s.incident_id = e.incident_id
     AND s.scope_key = e.scope_key
    LEFT JOIN dq_verify.consumer_receipts AS r
      ON r.incident_id = e.incident_id
     AND r.scope_key = e.scope_key
     AND r.consumer_name = e.consumer_name
     AND r.run_id = :run_id
    WHERE e.incident_id = :incident_id
)
SELECT
    scope_key,
    consumer_name,
    required,
    expected_by,
    expected_source_version,
    applied_source_version,
    consumer_verification
FROM consumer_status
ORDER BY scope_key, consumer_name;
```

### 10.2. Interpreting Consumer States Against Deadlines

| Verification | Interpretation | Next step |
| --- | --- | --- |
| `RECONCILED` | Checkpoint, version/payload, and proof align with expected snapshot. | Store authoritative receipt; proceed to outputs. |
| `MISSING_RECEIPT` | No confirmation received from expected consumer. | Check inbox/outbox/checkpoints; never drop from denominator. |
| `INSUFFICIENT_DATA` | Checkpoint unready or compatible snapshot unknown. | Wait/recheck; monitor SLA. |
| `NOT_APPLIED` | Stuck pending/gap/failed. | Replay, backfill, or resolve DLQ. |
| `VERSION_MISMATCH` | Consumer sits on a version different from expected. | Check stale/late/newer events without blind overwrites. |
| `PAYLOAD_MISMATCH` | Expected version present, yet values disagree. | Inspect schema/units/transforms/rogue writers. |
| `INSUFFICIENT_EVIDENCE` | Values look matching yet lack verified reconciliation receipts. | Confirm evidence instead of trusting job states. |

`expected_by` sets each consumer's SLA. Before expiry, `MISSING_RECEIPT` stays **PENDING_WITHIN_SLA**; past expiry with verified manifests/checkpoints, timeliness rules can `FAIL`. **In both cases, reconciliation remains open** if policy requires every receipt.

### 10.3. Never Multiply One-to-Many JOINs into Fake Counts

An incident spans 200 records × 6 checks × 4 consumers. Joining all three tables directly before `COUNT(*)` produces **4,800 rows**, despite only 200 logical records.

**Right pattern:** aggregate each metric group separately from `incident_scope`, `expected_checks`, `expected_consumers`, and `expected_outputs` by `incident_id` or scope, **and then** join 1:1 summaries. Masking fanout with `COUNT(DISTINCT ...)` obscures grain mistakes and mapping bugs—keep grains clean upfront.

### 10.4. Reconciling Derived Outputs by Exact Business Period

Fixing a Dec 09 order in a revenue table partitioned by `event_at` requires reprocessing **Dec 09's partition**, not defaulting to Dec 10 when the correction ran. For already-published reports, verify:

1. New output carries explicit `output_version` and checkpoint.
2. Recomputed from frozen sources under right filters, taxes, currencies, and FX policies.
3. Reconciled totals, counts, distinct keys, and edge cases (including refunds/cancellations).
4. Consumers reading the prior report receive correction/restatement notices.
5. Original and restated reports remain preserved with full lineage per retention policy.

**A clean detail table never proves summary dashboards are right.**

## 11. PostgreSQL: Proposing Incident Closure From Multi-Source Proof

### 11.1. Building a Transparent Gate

A minimum **closure gate** checks:

- Verified complete `impact manifest` alongside proven source snapshots/expected corrections.
- Every affected scope has **expected checks**, and mandatory checks hold PASS or verified N/A.
- Zero unresolved `FAIL`s, zero `U`s or `MISSING_RESULT`s on mandatory rules.
- Required consumers hold `RECONCILED` receipts.
- Required derived outputs are verified at exact version with independent evidence.
- Business owner confirms residual risks, external side-effect handling, and prevention plans.

The SQL below yields only **`READY_FOR_OWNER_REVIEW`**, never auto-setting `CLOSED`, because approvals and full manifest scope require coordinator validation.

### 11.2. Aggregating Each Expected Set Independently to Avoid Fanout

```sql
WITH source_evaluation AS (
    SELECT
        s.incident_id,
        s.scope_key,
        CASE
            WHEN o.scope_key IS NULL
              OR o.snapshot_ready IS DISTINCT FROM TRUE
                THEN 'U'
            WHEN o.source_version
                    IS DISTINCT FROM s.expected_source_version
              OR o.amount_minor
                    IS DISTINCT FROM s.expected_amount_minor
              OR o.currency_code
                    IS DISTINCT FROM s.currency_code
                THEN 'FAIL'
            WHEN NULLIF(BTRIM(s.independent_truth_ref), '') IS NULL
                THEN 'U'
            ELSE 'PASS'
        END AS outcome
    FROM dq_verify.incident_scope AS s
    LEFT JOIN dq_verify.source_observed AS o
      ON o.incident_id = s.incident_id
     AND o.scope_key = s.scope_key
     AND o.run_id = :run_id
    WHERE s.incident_id = :incident_id
),
source_totals AS (
    SELECT
        COUNT(*) AS expected_records,
        COUNT(*) FILTER (WHERE outcome = 'PASS') AS source_pass,
        COUNT(*) FILTER (WHERE outcome = 'FAIL') AS source_fail,
        COUNT(*) FILTER (WHERE outcome = 'U') AS source_unknown
    FROM source_evaluation
),
check_evaluation AS (
    SELECT
        e.scope_key,
        e.rule_id,
        e.mandatory,
        e.hard_gate,
        CASE
            WHEN r.rule_id IS NULL
              OR r.execution_status IS DISTINCT FROM 'SUCCEEDED'
              OR r.tested_source_version
                   IS DISTINCT FROM s.expected_source_version
                THEN 'MISSING_RESULT'
            WHEN r.quality_outcome = 'NOT_APPLICABLE'
             AND r.applicability_verified IS TRUE
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN 'NOT_APPLICABLE'
            WHEN r.quality_outcome IN ('PASS','FAIL')
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
                THEN r.quality_outcome
            WHEN r.quality_outcome = 'INSUFFICIENT_DATA'
             AND NULLIF(BTRIM(r.reason_code), '') IS NOT NULL
                THEN 'INSUFFICIENT_DATA'
            ELSE 'MISSING_RESULT'
        END AS outcome
    FROM dq_verify.expected_checks AS e
    JOIN dq_verify.incident_scope AS s
      ON s.incident_id = e.incident_id
     AND s.scope_key = e.scope_key
    LEFT JOIN dq_verify.actual_checks AS r
      ON r.incident_id = e.incident_id
     AND r.scope_key = e.scope_key
     AND r.rule_id = e.rule_id
     AND r.run_id = :run_id
    WHERE e.incident_id = :incident_id
),
check_totals AS (
    SELECT
        COUNT(*) AS expected_checks_count,
        COUNT(*) FILTER (
            WHERE mandatory IS TRUE
              AND outcome NOT IN ('PASS','NOT_APPLICABLE')
        ) AS unresolved_mandatory_checks,
        COUNT(*) FILTER (
            WHERE outcome = 'FAIL'
        ) AS remaining_fail_checks,
        COUNT(*) FILTER (
            WHERE hard_gate IS TRUE AND outcome = 'FAIL'
        ) AS remaining_hard_failures
    FROM check_evaluation
),
scopes_without_checks AS (
    SELECT COUNT(*) AS count_without_checks
    FROM dq_verify.incident_scope AS s
    WHERE s.incident_id = :incident_id
      AND NOT EXISTS (
          SELECT 1
          FROM dq_verify.expected_checks AS e
          WHERE e.incident_id = s.incident_id
            AND e.scope_key = s.scope_key
      )
),
consumer_evaluation AS (
    SELECT
        CASE
            WHEN r.consumer_name IS NOT NULL
             AND r.receipt_state = 'APPLIED'
             AND r.checkpoint_ready IS TRUE
             AND r.applied_source_version
                    = s.expected_source_version
             AND r.observed_amount_minor
                    = s.expected_amount_minor
             AND r.observed_currency_code = s.currency_code
             AND NULLIF(BTRIM(r.evidence_ref), '') IS NOT NULL
             AND r.reconciled_at IS NOT NULL
                THEN 1
            ELSE 0
        END AS verified
    FROM dq_verify.expected_consumers AS e
    JOIN dq_verify.incident_scope AS s
      ON s.incident_id = e.incident_id
     AND s.scope_key = e.scope_key
    LEFT JOIN dq_verify.consumer_receipts AS r
      ON r.incident_id = e.incident_id
     AND r.scope_key = e.scope_key
     AND r.consumer_name = e.consumer_name
     AND r.run_id = :run_id
    WHERE e.incident_id = :incident_id
      AND e.required IS TRUE
),
consumer_totals AS (
    SELECT
        COUNT(*) AS required_consumer_scopes,
        COALESCE(SUM(verified), 0) AS reconciled_consumer_scopes
    FROM consumer_evaluation
),
output_evaluation AS (
    SELECT
        CASE
            WHEN v.output_key IS NOT NULL
             AND v.execution_status = 'SUCCEEDED'
             AND v.quality_outcome = 'PASS'
             AND v.verified_version = e.expected_version
             AND NULLIF(BTRIM(v.evidence_ref), '') IS NOT NULL
             AND v.verified_at IS NOT NULL
                THEN 1
            ELSE 0
        END AS verified
    FROM dq_verify.expected_outputs AS e
    LEFT JOIN dq_verify.output_verifications AS v
      ON v.incident_id = e.incident_id
     AND v.output_key = e.output_key
     AND v.run_id = :run_id
    WHERE e.incident_id = :incident_id
      AND e.required IS TRUE
),
output_totals AS (
    SELECT
        COUNT(*) AS required_outputs,
        COALESCE(SUM(verified), 0) AS verified_outputs
    FROM output_evaluation
)
SELECT
    st.expected_records,
    st.source_pass,
    st.source_fail,
    st.source_unknown,
    ct.expected_checks_count,
    ct.unresolved_mandatory_checks,
    ct.remaining_fail_checks,
    ct.remaining_hard_failures,
    sw.count_without_checks,
    dc.required_consumer_scopes,
    dc.reconciled_consumer_scopes,
    dout.required_outputs,
    dout.verified_outputs,
    CASE
        WHEN st.expected_records = 0
          OR ct.expected_checks_count = 0
          OR sw.count_without_checks > 0
            THEN 'BLOCK_CONFIGURATION_GAP'
        WHEN st.source_fail > 0
          OR ct.remaining_hard_failures > 0
          OR ct.remaining_fail_checks > 0
            THEN 'NEEDS_REMEDIATION'
        WHEN st.source_unknown > 0
          OR ct.unresolved_mandatory_checks > 0
            THEN 'NEEDS_VERIFICATION_EVIDENCE'
        WHEN dc.required_consumer_scopes = 0
          OR dout.required_outputs = 0
            THEN 'NEEDS_DEPENDENCY_SCOPE_CONFIRMATION'
        WHEN dc.reconciled_consumer_scopes
                < dc.required_consumer_scopes
          OR dout.verified_outputs < dout.required_outputs
            THEN 'NEEDS_DOWNSTREAM_RECONCILIATION'
        ELSE 'READY_FOR_OWNER_REVIEW'
    END AS proposed_incident_gate
FROM source_totals AS st
CROSS JOIN check_totals AS ct
CROSS JOIN scopes_without_checks AS sw
CROSS JOIN consumer_totals AS dc
CROSS JOIN output_totals AS dout;
```

### 11.3. Assumptions and Limits of the Closure SQL

1. The **impact manifest** must certify `incident_scope` covers all impacted records. SQL cannot discover records omitted from the manifest.
2. `source_snapshot_ref` and checkpoints must align. SQL checks flags and versions, while trust in snapshots/receipts comes from **outside** this query.
3. For illustration, the query requires **at least one required consumer and one required output**. Incidents truly lacking either need an **explicit verified exemption**, swapping `=0` checks for owner-confirmed flags rather than skipping checks silently.
4. `NOT_APPLICABLE` on a mandatory rule holds only when applicability is verified; hard rules must never self-exempt via missing metadata.
5. `READY_FOR_OWNER_REVIEW` is not `CLOSED`. You still need approvals, legal/business-period checks, risk acceptance, prevention follow-ups, and external effects absent from DDL.
6. Observed `source_version > expected` may be valid yet triggers a refreshed verification plan here; never validate an old version using unreviewed newer-version outputs.
7. Output `quality_outcome=PASS` must come from **independent recomputation checks**, not a consumer claiming PASS because its job exited cleanly.
8. If **optional** rules stay at U/MISSING (with zero FAILs), the query can still return READY. Real policy needs **weighted coverage** and waiver rules rather than equating READY with 100% check completion.

### 11.4. Should the Gate Distinguish SLA Breaches?

Yes. The query measures whether data **currently reconciled accurately**, not the severity of arriving **late**. A consumer might finally reach `RECONCILED` at 11:00 against a 10:00 deadline: current state is right, yet `TIMELINESS_SLA` historically `FAIL`ed. Incidents can close post-recovery after recording the SLA breach, RCA, and impact rather than pretending no delay happened. Track separately:

- `current_state_reconciled` for current data state,
- `sla_breached` for recorded deadline misses,
- `closure_policy` governing closure once SLA impacts are documented/addressed.

Never flip an evidenced SLA breach to PASS simply because data synced before a reviewer opened the dashboard.

## 12. Evidence and Versioning of Closure Decisions

### 12.1. Closure Evidence Manifest

A **versioned** evidence bundle can look like:

```yaml
incident_id: "INC-20261210-018"
closure_candidate_version: 3
scope_manifest_version: "impact-20261210-v2"
scope_manifest_verified: true
remediation_plan_version: "remedy-v4"
source_truth_reference: "approved-invoice-evidence-set-v2"
verification_run_id: "dq-verify-20261210-1600"
source_snapshot_ref: "sales-a-checkpoint-8851"
rule_set_version: "orders-postfix-rules-v3"
expected_logical_records: 200
source_corrected_count: 180
source_post_fix_verified_count: 165
full_downstream_reconciled_count: 150
remaining_unverified_count: 35
mandatory_rule_unknown_count: 15
required_outputs_verified: false
proposed_gate: "NEEDS_VERIFICATION_EVIDENCE"
incident_owner: "order-data-steward"
consumer_owners:
  - "sales-analytics"
  - "commission-platform"
rca_id: "RCA-20261210-018"
prevention_action_plan: "PREV-20261210-004"
closure_approved_at: null
recheck_due_at: "2026-12-11T10:00:00+07:00"
```

Figures above are **synthetic** and reflect a case **not ready to close**. Define `remaining_unverified_count` cleanly without double-counting: 35 = 200 − 165 counts logical records not yet passing post-fix verification, **not** 35 confirmed bad rows; 20 unfixed and 15 fixed-but-unverified remain separate buckets.

### 12.2. Why Version Decisions?

Suppose at 14:00 source holds 20 pending rows, at 16:00 it holds 5, and at 18:00 all sources align yet a consumer uncovers a broken aggregate. Overwriting one `status='CLOSED'` flag while wiping prior evidence stops investigators from explaining **why the team trusted data at each checkpoint**.

Persist:

- `decision_id`, `incident_id`, `decision_version`, `evaluated_at`.
- `policy_version`, `scope_manifest_version`, source/consumer snapshot refs.
- Counts and U/MISSING/FAIL/PASS/N/A breakdowns across approved denominators.
- `reason_code`, owner/approver, and `supersedes_decision_id` whenever decisions advance.
- `effective_at` when status shifts affect consumers.
- `reopened_from_decision_id` when regressions reopen closed incidents.

**Closing an incident never deletes history.** A post-closure recurrence either moves to `REOPENED` per policy or opens a linked incident with `recurrence_of`—preserving old decisions alongside fresh proof.

### 12.3. Keep Sensitive Data Out of Closure Dashboards

Dashboards should expose **pseudonymized keys**, aggregates, statuses, and permissioned evidence references instead of copying customer PII or invoice scans into alert logs. Governance rules control evidence retention and ACLs—never hoard raw personal data indefinitely just for traceability.

## 13. Java 17: Evidence- and Coverage-Based Closure Decider

The Java class below is a **pure closure planner**. Callers supply verified manifest and evidence counts **never queried from success-only tables**. It never mutates incident status or dispatches alerts directly.

### 13.1. Data Model and Outcomes

```java
public final class IncidentClosureDecider {

    public enum Decision {
        BLOCK_CONFIGURATION,
        NEEDS_SOURCE_REMEDIATION,
        NEEDS_QUALITY_REMEDIATION,
        NEEDS_EVIDENCE,
        NEEDS_DOWNSTREAM_RECONCILIATION,
        NEEDS_BUSINESS_APPROVAL,
        NEEDS_PREVENTION_TRACKING,
        READY_FOR_OWNER_REVIEW,
        READY_TO_RECORD_CLOSURE
    }

    public record EvidenceCounts(
        int expectedRecords,
        int sourcePass,
        int sourceFail,
        int sourceUnknown,
        int expectedRuleInstances,
        int rulePass,
        int ruleFail,
        int ruleInsufficient,
        int ruleMissingResult,
        int ruleVerifiedNa,
        int scopesWithoutChecks,
        int hardFailCount,
        int requiredConsumers,
        int reconciledConsumers,
        int requiredOutputs,
        int verifiedOutputs
    ) {}

    public record ClosureContext(
        boolean impactManifestVerified,
        boolean sourceEvidenceVerified,
        boolean consumerDependencyManifestVerified,
        boolean outputDependencyManifestVerified,
        boolean noRequiredConsumersVerified,
        boolean noRequiredOutputsVerified,
        boolean externalEffectsReconciled,
        boolean preventionPlanTracked,
        boolean legalApprovalRequired,
        boolean legalApprovalProvided,
        boolean incidentOwnerApproved
    ) {}

    public record Gate(
        Decision decision,
        String reasonCode,
        boolean mayRecordClosed
    ) {}

    public static Gate evaluate(
        EvidenceCounts x, ClosureContext c
    ) {
        if (x == null || c == null || !validCounts(x)) {
            return reject(
                Decision.BLOCK_CONFIGURATION,
                "INVALID_OR_INCONSISTENT_COUNTS");
        }
        if (!c.impactManifestVerified()
                || x.expectedRecords() == 0
                || !c.consumerDependencyManifestVerified()
                || !c.outputDependencyManifestVerified()
                || x.expectedRuleInstances() == 0
                || x.scopesWithoutChecks() > 0) {
            return reject(
                Decision.BLOCK_CONFIGURATION,
                "UNVERIFIED_OR_INCOMPLETE_EXPECTED_SCOPE");
        }

        if (!c.sourceEvidenceVerified()) {
            return reject(
                Decision.NEEDS_EVIDENCE,
                "SOURCE_TRUTH_OR_SNAPSHOT_NOT_VERIFIED");
        }

        if (x.sourceFail() > 0) {
            return reject(
                Decision.NEEDS_SOURCE_REMEDIATION,
                "POST_FIX_SOURCE_FAILURES_REMAIN");
        }
        if (x.ruleFail() > 0 || x.hardFailCount() > 0) {
            return reject(
                Decision.NEEDS_QUALITY_REMEDIATION,
                "POST_FIX_RULE_FAILURES_REMAIN");
        }
        if (x.sourceUnknown() > 0
                || x.ruleInsufficient() > 0
                || x.ruleMissingResult() > 0) {
            return reject(
                Decision.NEEDS_EVIDENCE,
                "POST_FIX_RESULTS_NOT_FULLY_DECIDED");
        }

        // Required consumers/outputs may be 0 only when the
        // dependency owner certifies no obligation exists.
        boolean consumerScopeValid =
            x.requiredConsumers() > 0
                || c.noRequiredConsumersVerified();
        boolean outputScopeValid =
            x.requiredOutputs() > 0
                || c.noRequiredOutputsVerified();

        if (!consumerScopeValid || !outputScopeValid) {
            return reject(
                Decision.BLOCK_CONFIGURATION,
                "DEPENDENCY_SCOPE_HAS_NO_PROOF");
        }

        if (x.reconciledConsumers() <
                    x.requiredConsumers()
                || x.verifiedOutputs() < x.requiredOutputs()
                || !c.externalEffectsReconciled()) {
            return reject(
                Decision.NEEDS_DOWNSTREAM_RECONCILIATION,
                "DESTINATIONS_OR_SIDE_EFFECTS_PENDING");
        }

        if (!c.preventionPlanTracked()) {
            return reject(
                Decision.NEEDS_PREVENTION_TRACKING,
                "NO_VERSIONED_PREVENTION_OWNER_AND_DUE_DATE");
        }

        if (c.legalApprovalRequired()
                && !c.legalApprovalProvided()) {
            return reject(
                Decision.NEEDS_BUSINESS_APPROVAL,
                "REQUIRED_LEGAL_APPROVAL_MISSING");
        }

        if (!c.incidentOwnerApproved()) {
            return reject(
                Decision.READY_FOR_OWNER_REVIEW,
                "POST_FIX_VERIFIED_OWNER_SIGNOFF_PENDING");
        }

        return new Gate(
            Decision.READY_TO_RECORD_CLOSURE,
            "ALL_REQUIRED_GATES_VERIFIED",
            true
        );
    }

    private static boolean validCounts(EvidenceCounts x) {
        if (x.expectedRecords() < 0
                || x.sourcePass() < 0
                || x.sourceFail() < 0
                || x.sourceUnknown() < 0
                || x.expectedRuleInstances() < 0
                || x.rulePass() < 0
                || x.ruleFail() < 0
                || x.ruleInsufficient() < 0
                || x.ruleMissingResult() < 0
                || x.ruleVerifiedNa() < 0
                || x.scopesWithoutChecks() < 0
                || x.hardFailCount() < 0
                || x.requiredConsumers() < 0
                || x.reconciledConsumers() < 0
                || x.requiredOutputs() < 0
                || x.verifiedOutputs() < 0) {
            return false;
        }

        long recordStates =
            (long) x.sourcePass()
            + x.sourceFail()
            + x.sourceUnknown();
        long ruleStates =
            (long) x.rulePass()
            + x.ruleFail()
            + x.ruleInsufficient()
            + x.ruleMissingResult()
            + x.ruleVerifiedNa();

        return recordStates == x.expectedRecords()
            && ruleStates == x.expectedRuleInstances()
            && x.hardFailCount() <= x.ruleFail()
            && x.scopesWithoutChecks() <= x.expectedRecords()
            && x.reconciledConsumers() <= x.requiredConsumers()
            && x.verifiedOutputs() <= x.requiredOutputs();
    }

    private static Gate reject(
        Decision d, String reason
    ) {
        return new Gate(d, reason, false);
    }
}
```

### 13.2. Correct Usage

With 200 expected records, 165 fixed and verified at source, and 35 unknown (20 unfixed + 15 fixed without proof):

```text
expectedRecords = 200
sourcePass = 165
sourceFail = 0
sourceUnknown = 35
=> NEEDS_EVIDENCE
```

Even if 180 records received source `UPDATE`s, only **165 hold full post-fix proof**. Even if 150 records reconciled all required consumers, **closure remains blocked** until all 200 pass the source gate. Mature systems keep **not yet corrected** distinct from **corrected but not verified** to route work cleanly.

### 13.3. Key Assumptions of the Java Gate

1. `sourceEvidenceVerified` and `impactManifestVerified` turn true only after validating **manifest provenance, snapshot readiness, reference scope, and evidence rights**—never from an unchecked client boolean.
2. All counts must align on `incident_id`, `verification_run_id`, `as_of`, and contracted versions rather than mixing yesterday's numbers with today's checkpoint.
3. `ruleVerifiedNa` counts applicability-verified N/A only; questionable N/As belong in `ruleMissingResult` or U.
4. This model is **strict**: any U/MISSING rule—even optional—holds at `NEEDS_EVIDENCE`. Policies allowing closure with optional U require explicit risk waivers/coverage rules and approvals rather than silent omission.
5. `externalEffectsReconciled` stems from **independent confirmation**, not "event published."
6. `preventionPlanTracked` means owners, deadlines, acceptance tests, and monitors exist—**not that every long-term task already finished**. Add a completion predicate if policy mandates finishing prevention pre-closure.
7. `mayRecordClosed=true` authorizes only **the next write step** into the closure ledger. Executors still enforce CAS by incident decision version, write audits, and emit outbox alerts rather than mutating stale states.
8. At scale, aggregate source/checks/consumers inside SQL or data services enforcing uniqueness/provenance to avoid integer overflow or join fanout.

### 13.4. Test Matrix

| Input | Expected decision |
| --- | --- |
| 200 expected, 165 source PASS, 35 U | `NEEDS_EVIDENCE`. |
| 200 source PASS yet one hard rule FAILS | `NEEDS_QUALITY_REMEDIATION`. |
| All rules PASS, one consumer lacks receipt | `NEEDS_DOWNSTREAM_RECONCILIATION`. |
| Consumers align, aggregate report unverified | `NEEDS_DOWNSTREAM_RECONCILIATION`. |
| Source/consumers PASS yet scope manifest unverified | `BLOCK_CONFIGURATION`. |
| Expected rule count 0 despite affected records | `BLOCK_CONFIGURATION`. |
| 0 required consumers without verified consumer exemption | `BLOCK_CONFIGURATION`. |
| 0 required outputs with verified output exemption | Passes the outputs gate. |
| All gates verified, owner sign-off pending | `READY_FOR_OWNER_REVIEW`. |
| All gates verified, owner signed, mandatory legal approval present | `READY_TO_RECORD_CLOSURE`. |
| Sum of source P/F/U diverges from expected count | `BLOCK_CONFIGURATION` due to inconsistent denominator. |

## 14. From Closure Decision to Events and Audit

### 14.1. Writing `CLOSED` Must Be Version-Guarded

A 16:00 check computes `READY_TO_RECORD_CLOSURE`, yet at 16:01 a consumer spots a regression and opens a new finding. A plain `UPDATE status='CLOSED'` without version checks **closes stale state**.

Safe closure flow:

1. Read `incident_version` and `closure_candidate_version` from the ledger.
2. Confirm all evidence and snapshots remain current for the same check period.
3. Enforce optimistic concurrency: commit only if `current_incident_version = expected_version`.
4. Atomically write an **append-only closure decision**, update the status projection, and enqueue an outbox notification.
5. On CAS failure, **re-evaluate** rather than overwriting the newer decision.

SQL sketch for the compare-and-swap update (`dq_incident_current` is an **illustrative table**, outside section 7 DDL):

```sql
-- Execute inside a transaction after application/stored-procedure
-- checks on approval, evidence refs, and exact row count.
UPDATE dq_incident_current
SET status = 'CLOSED',
    incident_version = incident_version + 1,
    latest_closure_decision_id = :closure_decision_id,
    closed_at = :closed_at
WHERE incident_id = :incident_id
  AND incident_version = :expected_incident_version
  AND status = 'VERIFYING'
RETURNING incident_version;
```

**If UPDATE affects 0 rows, roll back and re-verify.** This SQL covers only the CAS update; production must insert the closure ledger + outbox **in the same transaction** rather than updating status separately and sending manual emails. Build `dq_incident_current` in your incident store with proper keys and constraints.

### 14.2. Illustrative Incident Lifecycle

```text
DETECTED -> TRIAGED -> REMEDIATING -> VERIFYING
                       |                  |
                       |                  v
                       |              DATA_RECOVERED
                       |                  |
                       v                  v
                 NEEDS_REWORK         OWNER_REVIEW
                       ^                  |
                       |                  v
                       +----- REOPENED <- CLOSED
```

This is a **logical state machine**, not a mandate forcing every system into the exact enum names. What matters is transitioning with **reasons, evidence, actors, and versions** while preserving old records intact.

### 14.3. Conditional Closure and Residual Risk

An incident may still leave an **optional** consumer out of sync, an improvement follow-up open, or a period-closed report awaiting business approval. Operational data may close **under an approved waiver**, recording:

- `waiver_id`, authorized approver, and waiver boundaries.
- Exact waived obligation—never falsify `FAIL` into `NOT_APPLICABLE`.
- Status `CLOSED_WITH_TRACKED_ACTIONS` or equivalent.
- Owners, deadlines, and reopen/escalation triggers for residual items.
- Impacts communicated to affected consumers.

**Never abuse waivers to shrink denominators and hit KPIs.** Underlying data retains true `FAIL/U/MISSING` verdicts; only the **risk acceptance decision** records separately.

### 14.4. When Must You Reopen?

- Previously PASS post-fix rule flips to FAIL on the **same lineage/source version** after uncovering a check bug.
- Fixes get overwritten by stale events or non-idempotent replays.
- A required consumer/cached output drifts back behind checkpoint.
- RCA uncovers missing sources/partitions omitted from initial scope.
- Accuracy proof or approval is revoked or found invalid.
- Root cause recurs within a policy-defined observation window triggering reopen.

Do not auto-reopen solely on minor statistical noise absent policy/evidence; open a linked investigation instead. Distinguish a **reopened original issue** from a **new independent incident**.

## 15. Closing the **Feedback Loop**: Turning Fixed Defects into Stronger Systems

### 15.1. Root Cause Analysis Must Pinpoint Effective Prevention

An RCA should separate:

| Component | Question | Example for 10x amount bug |
| --- | --- | --- |
| **Trigger** | What change immediately preceded the incident? | Producer sent `amount_minor` using a new unit convention. |
| **Root cause** | Why did the system process it wrong? | Unversioned unit contract; transform blindly multiplied by 10. |
| **Detection gap** | Why wasn't it stopped early? | No source-vs-invoice reconciliation; detectors only checked format. |
| **Containment gap** | Why did bad data spread? | Curated publish lacked hard gates on unit-scale shifts. |
| **Propagation gap** | Why did consumers stay wrong? | Broker "delivered" acks were mistaken for "reconciled." |
| **Recovery gap** | Why was fixing slow? | Missing replay/idempotency and affected-source manifests. |
| **Prevention action** | Where do we prevent recurrence? | Versioned money contract, contract tests, DQ gates, and owners. |

"Human typo" usually describes only **the final action**, falling short as an RCA when unit checks, permissions, bounds, proof checks, and monitors were missing. Focus on systemic defenses rather than blaming individuals.

### 15.2. Turning Lessons into Versioned Rules, Tests, and Contracts

From a `amount_minor ×10` incident, derive concrete actions:

1. **Data contract:** specify currency, minor unit, gross/net, and effective dates across versioned producer/consumer contracts.
2. **Source validation:** verify units per schema/event type prior to persistence.
3. **Reconciliation rule:** check amounts against verified documents/sources on high-value cohorts.
4. **Quality gate:** block curated publishing for partitions/records failing hard financial rules.
5. **Schema compatibility tests:** add fixtures whenever producers change fields/units, testing decoders and transforms.
6. **Profiling monitors:** alert on median/p95/invalid-rate shifts per cohort without assuming anomalies automatically mean defects.
7. **Replay tests:** resend duplicate events and out-of-order versions confirming aggregates never double-count.
8. **SLA alerts:** watch missing receipts, consumer checkpoint lag, and expected partitions.

Each action requires **owner, priority, deadline, acceptance test, release/rollback plan, and effectiveness metrics**—never a bare `TODO` in an RCA doc.

### 15.3. Feedback to Detectors: Avoiding Self-Confirming Loops

If a detector `FLAGGED` a large B2B order that invoices prove valid, that is a **false positive relative to finding true errors**. If a 10x mistake slipped past detectors, that is a **false negative**. Safeguards:

- Truth labels must come from **independent proof/reviewers**, never `QUARANTINE` or `CLOSED` flags.
- Record `detector_version`, `rule_version`, `cohort`, `time_window`, and evidence.
- Sample **unflagged** records too to estimate false negatives.
- Never retrain baselines on an **unfixed incident window**.
- Monitor precision/recall by cohort alongside costs of blocking good data vs. missing bad data.
- Adjust thresholds only after shadow/canary validation and approvals—never raise thresholds merely to cut ticket noise.

Every resolved incident also supplies **regression test fixtures**: pre-fix defective input expecting FAIL, fixed input expecting PASS, plus explicit checks for U/N/A and duplicate retries.

### 15.4. Verifying Prevention Effectiveness Post-Deployment

Never treat "merged validation PR" as proof recurrence is impossible. Enforce an **observation window**:

```text
prevention_action_deployed_at
    -> production contract test PASS
    -> arrival/scoring coverage sufficient
    -> no recurrence of verified root cause in defined window
    -> business owner confirms no unintended rejection
    -> prevention_action VERIFIED_EFFECTIVE
```

"Zero new detections" means nothing if detectors stopped running, sources went silent, or traffic saw zero exposure. If zero qualifying orders arrived over 7 days, zero incidents proves nothing about validation effectiveness.

### 15.5. Concrete Outputs of a Closed Feedback Loop

| Signal from incident | Change to record | How to verify |
| --- | --- | --- |
| Confirmed defective record | New rule/contract fixture | Test catches defect while sparing valid examples. |
| Missing source left checks at U | Expected source manifest/SLA | Silent sources get counted instead of faking PASS. |
| Consumer only ACKed transport receipt | Reconciliation receipt contract | Consumer sends version + content proof tied to checkpoints. |
| Replay duplicated aggregates | Inbox/idempotent adjustment | Fire duplicate events twice; aggregates change once. |
| Real campaign shifted baseline | Cohort/seasonal reference policy | Compare aligned scope/time and check false alerts. |
| Unverified N/A rule | Applicability verification check | Rules never drop out of denominators absent proof. |
| Unrestated historical report | Derived-output impact registry | Versioned recompute/restatement confirmed by consumers. |

**Closing the feedback loop** means tracing from *incident proof* → *root cause* → *approved change* → *tests/monitors proving effectiveness*, never merely emailing "fixed."

## 16. KPIs Require Right Denominators and Timing

### 16.1. Remediation Dashboards Need Multiple Ratios, Not Just "% Done"

| KPI | Numerator / denominator | Meaning |
| --- | --- | --- |
| `scope_discovery_coverage` | Reconciled logical keys / expected keys from independent manifest. | Prevents overlooking hidden sources/partitions. |
| `source_correction_coverage` | Keys corrected at source with proof / planned keys needing repair. | Source fix progress—**not yet accuracy PASS**. |
| `post_fix_verification_coverage` | Keys passing mandatory post-fix checks / expected verifiable keys. | Quality across full required scope. |
| `required_rule_execution_coverage` | Succeeded rule instances / obligated expected instances. | Verification health, not pass rate. |
| `rule_decision_coverage` | Evidenced P+F / P+F+U+M on applicable rules. | Weight or count of rules reaching decisions. |
| `full_consumer_reconciliation_coverage` | Record keys reconciled across **all required consumers** / expected keys. | End-to-end record completeness. |
| `consumer_receipt_coverage` | Valid required consumer×record receipts / required consumer×record instances. | Can look high while a few records lag one consumer. |
| `output_rebuild_verification_coverage` | VERIFIED required output partitions / required output partitions. | Rebuilt aggregates and reports. |
| `time_to_correct_source` | Source correction commit − incident detection. | Source repair speed. |
| `time_to_verify` | Complete post-fix proof − correction commit. | Verification time separated from fixing. |
| `time_to_reconcile_end_to_end` | All required consumers reconciled − source commit. | End-to-end remediation latency. |
| `reopen_rate` | Reopened incidents / closed incidents in tracked cohort. | Meaningful only with sufficient post-closure window. |
| `recurrence_rate` | Defects sharing same root cause / corresponding post-fix exposure. | Measures recurrence prevention. |
| `false_fix_rate` | Correction proposals later proven wrong / reviewed proposals. | Guards against breaking valid records. |

**Never divide every numerator by the same arbitrary `COUNT(*)`.** Records, rule instances, consumer×record pairs, and aggregate partitions occupy distinct grains.

### 16.2. Calculating on the 200-Record Example

Suppose an approved `impact manifest` holds 200 logical keys: 180 committed source corrections (165 PASSED post-checks, 15 sitting at U), while 20 await fix/approval. Among the 165 passing post-checks, 150 reconciled **all required consumers and outputs**, leaving 15 pending.

```text
expected_affected_records = 200
source_corrected = 180
source_corrected_postfix_verified = 165
end_to_end_fully_reconciled = 150

source_correction_coverage = 180/200 = 90%
post_fix_coverage_on_corrected = 165/180 ≈ 91.67%
post_fix_coverage_on_all_expected = 165/200 = 82.50%
downstream_coverage_on_verified = 150/165 ≈ 90.91%
end_to_end_coverage_on_all_expected = 150/200 = 75%
```

**Disjoint partition of the exact same 200 records at one timestamp:**

```text
20 = not yet corrected / approved
15 = corrected but not yet post-fix verified
15 = post-fix verified but not yet reconciled end-to-end
150 = post-fix verified and fully reconciled
Total = 200
```

This **does not** claim the remaining 50 records hold "bad data": pending items may simply await proof. Keep P/F/U distinct and expose remaining obligations clearly.

### 16.3. Never Compare Pre/Post Error Rates Across Unmatched Sets

A report reads:

```text
Before: 200 FAIL among 10000 records -> 2.0% error rate
After:  10 FAIL among 8000 received -> 0.125% error rate
```

You cannot claim error rate plunged from 2% to 0.125%, because **2,000 records may simply not have arrived yet**. Require:

1. Expected key manifests and frozen sources.
2. Same-scope before/after or matched cohorts under unchanged rules.
3. Explicit counts of U/MISSING/N/A and unevaluated sources.
4. Post-dedup grain-aligned counts.
5. Separation of fresh errors from pre-existing backlog.

When policy/rule versions changed, re-score both periods identically or label `NOT_COMPARABLE` with explanation.

### 16.4. Measuring Incident Closure Quality Itself

Closing fast yet reopening repeatedly can perform worse than waiting a few hours to finish checks. Track:

- `closure_evidence_completeness`: share of closure decisions carrying full scope, refs, owners, versions, SLAs, and consumer receipts.
- `premature_closure_count`: incidents closed before hard gates or required consumers finished, forcing rework.
- `reopened_due_to_missing_scope`: cases where initial manifests missed affected cohorts.
- `mean_feedback_action_delay`: elapsed time from RCA to deployed/verified prevention action.
- `preventive_test_effectiveness`: new tests catching target root-cause regressions without false positives.
- `monitoring_coverage_after_fix`: share of sources/cohorts actively monitored post-deploy.

**A closed incident never guarantees perpetual quality.** It certifies only that policy-defined closure conditions were verified and approved **at that snapshot in time**.

## 17. Real-Incident Execution Runbook

### 17.1. Phase A — Build the Impact Map

1. Log `incident_id`, initial signal, quality rule, proof, and source owner.
2. Identify affected logical keys with **exact tenant/source/grain**, partitions, and business periods.
3. Check against independent manifests/references to catch completely silent sources.
4. Confirm **authoritative fix location** and business truth; if U, open review without overwriting source.
5. List required consumers, derived outputs, and already-published schedules/reports.
6. Freeze `scope_manifest_version` and `verification_plan_version` as progress baselines.

### 17.2. Phase B — Remediate Safely

1. Approve source corrections, transform fixes, or compensating events per field ownership.
2. Use CAS/expected versions so newer changes are never overwritten.
3. Persist before/after state, approvals, reasons, proof, and mutations in ledgers.
4. Propagate via outbox/CDC or checkpointed rebuilds; absorb retries idempotently.
5. Publish **versioned** snapshots/outputs, keeping rollback paths and audit trails.

### 17.3. Phase C — Verify Source and Rules

1. Capture `source snapshot` with version, watermark, and expected record counts.
2. Execute quality rules under `verification_run_id`, accounting for every expected rule instance.
3. For U, inspect source/reference readiness and set `recheck_at`; for MISSING, inspect executors.
4. Check both *the originally failed rules* and regression rules across completeness, validity, accuracy, consistency, uniqueness, and timeliness.
5. Reconcile against independent truth, units/currencies, effective timestamps, and logical keys.
6. Check **untouched** cohorts to catch out-of-scope regressions.

### 17.4. Phase D — Reconcile Downstream and Publish

1. Confirm each required consumer reports `applied_source_version` with trusted receipts.
2. Verify payloads and derived fields at aligned checkpoints—not just "broker delivered."
3. Recompute period aggregates/partitions and check control totals.
4. Refresh caches, search indices, feature stores, and previously published reports.
5. Track off-system business side effects (invoices/payments/emails) via business owners.
6. If gaps appear, backfill/replay idempotently and rerun verification.

### 17.5. Phase E — Review, Close, and Feed Back

1. Compute KPIs against the **expected manifest**; account for all remaining U/MISSING/FAIL/N/A items.
2. Propose `READY_FOR_OWNER_REVIEW`; owner verifies hard gates, residual risks, and approvals.
3. Record closure via CAS + append-only audit + outbox without wiping old decisions.
4. Complete RCA covering root cause plus detection/containment/propagation gaps.
5. Mint versioned follow-ups: contract updates, tests, rules/thresholds, alerts, runbooks, training.
6. Monitor actions and observation windows; on confirmed recurrence, reopen/link incidents per policy.

### 17.6. Internal Post-Remediation Notice Template

State strictly what proof verified—never promise "all data everywhere is guaranteed accurate":

> `Incident INC-...` completed verification on `200/200` logical records in manifest `v3`, passed hard rules under `rule-set-v4`, reconciled all required consumers at checkpoint `S`, and restated report `v2`. Decision `CLOSE-v5` was approved by the owner at `...`. Preventive action `PREV-...` carries an assigned owner and effectiveness-check deadline; monitors will reopen on same-lineage regressions.

This is a **sample template for a fully evidenced resolution**; never send wording like `200/200` when actual verification stands at `150/200`.

## 18. Common Mistakes Causing Premature Closure

| Bad practice | Why dangerous | Better alternative |
| --- | --- | --- |
| Closing on correction script exit code = 0. | Job may silently drop records/consumers. | Verify scope, rules, and downstream targets independently. |
| Counting only fixed rows. | Artificially inflates completion by hiding unfixed rows. | Pull affected manifest from independent source. |
| Rerunning only the initially FAILED rule. | Fixes can introduce duplicates, unit shifts, or key bugs. | Run regression suites matched to the repair path. |
| Reusing PASS from a prior run. | Data/reference versions changed since. | Bind every rule outcome to `run_id` and tested version. |
| Turning execution TIMEOUT into DQ FAIL. | Conflates checker outage with broken data. | Separate execution/quality/outcome; use MISSING/U properly. |
| Turning U or missing outcomes into N/A. | Drops obligations and inflates KPIs. | Require applicability proof and policy backing. |
| Treating "0 alerts" as zero defects. | Scorers may be stopped or sources silent. | Monitor scoring/arrival coverage and pipeline health. |
| Treating consumer ACK as synced. | Consumer may not materialize or transforms stayed broken. | Verify source version + checkpoint + payload reconciliation. |
| Recomputing aggregates without checkpoints. | Mixes pre-fix and post-fix snapshots. | Use aligned snapshots/backfill versions + control totals. |
| Deleting raw/incident proof post-fix. | Breaks auditability and root-cause analysis. | Follow governed retention/lineage policies. |
| Updating baselines from incident-tainted data. | Normalizes broken data as "expected." | Train baselines only on verified data and approved baselines. |
| Applying last-write-wins on out-of-order events. | Stale events overwrite newer fixes. | Enforce per-key version guards, inboxes, and gap recovery. |
| Failing to detect silent missing sources. | Reports 100% quality over incomplete arrivals. | Maintain expected groups/IDs/manifests. |
| Updating incident status without CAS. | Late discoveries get overwritten by stale closures. | Versioned closure decisions inside transactions. |
| Letting waivers overwrite FAIL to PASS. | Erases defect history and masks risk. | Record waivers/approvals separately; preserve raw verdicts. |
| Ending RCA at "user made a typo." | Ignores missing contracts, checks, and gates. | Pin systemic root cause, detection/containment gaps, and tests. |
| Raising thresholds to silence recurrence alerts. | Drops alert noise by driving up FN. | Test thresholds in shadow mode using evidenced labels and impact metrics. |
| Closing over paper-only prevention tasks. | No owner, deadline, or verification check. | Track versioned preventive actions with monitors/acceptance criteria. |

## 19. Practice Exercises with Answers

### Exercise 1 — Fixed at Source, Yet Not Ready to Close

An incident spans 200 records in its manifest: 180 committed source corrections, 165 PASSED post-checks, and 150 reconciled across all required consumers.

**Question:** Calculate the four KPIs.

**Answer:**

```text
source correction coverage = 180/200 = 90%
post-fix coverage on corrected = 165/180 ≈ 91.67%
post-fix coverage on all expected = 165/200 = 82.50%
end-to-end full coverage = 150/200 = 75%
```

**Conclusion:** keep open; 20 remain unfixed, 15 fixed lack verification proof, and 15 verified await downstream reconciliation.

### Exercise 2 — Detail Table Fixed, Aggregate Wrong

Order `O-2048` changed from 12,500,000 to 1,250,000 VND in source and curated; yesterday's revenue report still displays the old number.

**Answer:** record-level accuracy may PASS, yet derived-output consistency **FAILS** given valid snapshots/proof. Recompute the event/business-effective-date partition, reconcile totals, and publish a restatement if reports already shipped. The analytical delta is `-11,250,000 VND`; never generate unilateral accounting entries solely because a dashboard needs adjustment.

### Exercise 3 — Both Source and Consumer Missing Records

Source snapshot and consumer both hold 950 orders with 100% matching keys and values. An independent manifest expects 1,000.

**Answer:** source↔consumer consistency over those 950 records may PASS, yet manifest completeness **FAILS** once the period closed. Never proclaim "100% accurate" just because two incomplete replicas agree.

### Exercise 4 — Post-Fix PASS Tested Against Stale Version

Expected source version is v8, yet `actual_checks` reported PASS after evaluating source v7.

**Answer:** reject v7 evidence for verifying v8. Queries comparing `tested_source_version` classify **`MISSING_RESULT`** for target v8 (triggering a rerun) while keeping execution logs so it isn't misread as data FAIL. If v9 has since become authoritative, update the verification plan cleanly instead of treating v8 as current truth.

### Exercise 5 — `U` Because References Lag

An order's customer ID was corrected, yet the customer reference table lags behind watermark; referential integrity executes cleanly and outputs U.

**Answer:** hold at **`INSUFFICIENT_DATA`**, schedule recheck upon reference readiness; never mark N/A or PASS. If reference arrival breached SLA, a separate timeliness rule may FAIL. Meanwhile mandatory verification evidence remains incomplete.

### Exercise 6 — Valid `N/A` vs. Fake `N/A`

An amount rule applies to `SALE` and exempts `HEARTBEAT`. Record A has verified event type `HEARTBEAT`; record B has event type `NULL`.

**Answer:** A legitimately returns **`NOT_APPLICABLE`** when policy/effective dates match; B returns **`INSUFFICIENT_DATA`** on applicability. If the job never ran, collection status is **`MISSING_RESULT`**. Never convert B or timeouts into N/A.

### Exercise 7 — Consumer Redeliveries

Correction v8 is relayed twice. The consumer applied projection v8 cleanly yet added `delta` to aggregates a second time on redelivery.

**Answer:** side-effect idempotency failure. Enforce inbox/event-ID guards atomically with adjustments, or recompute aggregates directly from authoritative current state. Add regression tests firing duplicate/out-of-order deliveries verifying aggregates remain steady.

### Exercise 8 — Observed Version Ahead of Plan

Verification plan targets v8; live source already sits at v9 due to a valid subsequent business update.

**Answer:** neither mark v9 wrong nor force v8 PASS blindly. Either inspect an aligned v8 as-of snapshot or advance the plan/manifest to v9 with updated evidence—always reconciling consumers at matching checkpoints.

### Exercise 9 — Overcounting via JOIN Fanout

An incident spans 200 records, 5 rules/record, and 3 consumers/record. A query joins all three tables and runs `COUNT(*)`.

```text
200 * 5 * 3 = 3000 joined rows
```

**Answer:** 3,000 is **not** affected records. Aggregate each set at its true grain first (200 logical keys, 1,000 rule instances, 600 consumer×record obligations), then join summary totals by incident ID.

### Exercise 10 — Closing When `expected_outputs` Is Empty

An incident touches zero aggregates or reports, leaving `expected_outputs` empty.

**Answer:** require the **dependency owner to certify** zero required outputs with explicit proof/approval. The illustrative closure SQL returns `NEEDS_DEPENDENCY_SCOPE_CONFIRMATION`; the Java decider checks `noRequiredOutputsVerified` to honor certified exemptions. Never infer N/A from an empty table.

### Exercise 11 — Source Fixed on Time, Consumer Breached SLA

A required consumer carries a 30-minute SLA, and the fix committed at 10:00. At 10:10 it holds the old version; at 10:40 it finally applies and reconciles.

**Answer:** at 10:10 it sits in pending-within-SLA without enough proof to close end-to-end. By 10:40 current consistency may PASS, yet **the timeliness SLA breached by 10 minutes** against the 10:30 cutoff given valid sources/checkpoints. Record the historical SLA FAIL, impact, and resolution rather than erasing lateness just because state eventually caught up.

### Exercise 12 — Detector Feedback Calibration

A detector flags 100 orders; reviewers verify 20 real errors and 80 legitimate large orders. In an independent random sample of 100 **unflagged** orders, 10 real errors appear.

**Answer:** over those **200 independently labeled sample orders**—assuming the 100 unflagged orders form a cleanly defined comparison sample—`TP=20, FP=80, FN=10, TN=90`. Precision = `20/100=20%`; recall = `20/30≈66.67%` **on the verified sample**, never extrapolating production-wide if non-alerts are unrepresentative. Tune thresholds by cohort/cost in shadow mode rather than assuming every quarantined record was truly wrong.

### Exercise 13 — Fixed Cleanly, Reopened by Regression

An incident CLOSED at v8; next day an older CDC replay overwrites cache state back to v7.

**Answer:** verify matching source key and content version; if covered under policy's root cause/scope, mint a new `REOPENED` decision version with proof; repair consumer ordering/inbox, replay v8 safely, and reconcile caches/outputs. Never delete historical CLOSED records, and never bump source to v9 artificially if source v8 remains right.

### Exercise 14 — Java Closure Planner

Write unit tests covering `IncidentClosureDecider`:

| Scenario | Expected result |
| --- | --- |
| `expectedRecords=200`, sourcePass 165, sourceUnknown 35 | `NEEDS_EVIDENCE`. |
| One evidenced quality rule FAIL | `NEEDS_QUALITY_REMEDIATION`. |
| Mandatory checks exist yet `expectedRuleInstances=0` | `BLOCK_CONFIGURATION`. |
| Consumer reconciliation incomplete | `NEEDS_DOWNSTREAM_RECONCILIATION`. |
| Zero consumers without certified N/A exemption | `BLOCK_CONFIGURATION`. |
| All gates pass except owner sign-off missing | `READY_FOR_OWNER_REVIEW`. |
| Owner approved, all gates pass | `READY_TO_RECORD_CLOSURE`, **without auto-writing CLOSED**. |
| Source P/F/U sum differs from expected | `BLOCK_CONFIGURATION`. |

**Extra tests:** negative counts, missing outbox, invalid evidence refs, and missing mandatory legal approvals. Java validates only **the counts and flags supplied**; integration layers must source those flags from trusted data/approval services.

### Exercise 15 — Defending Against Rigged Denominators

A team proposes dropping 15 unverified records from the manifest and flipping 3 U rules to N/A so the dashboard displays 100%.

**Answer:** that corrupts both denominator and verdicts. Keep all 15 records inside affected scope and leave all 3 U rules at U until valid proof arrives. If a record/rule truly falls outside scope under updated policy, approve, version, and document it formally—restating prior numbers if needed. Incidents never close by "editing the denominator."

### Exercise 16 — Writing Prevention Actions in an RCA

A 10x monetary error slipped past format-only detectors after a producer schema update; a consumer materialized wrong values and later received duplicate events during recovery.

**Question:** draft 4 concrete preventive items.

**Suggested answer:** (1) versioned unit/schema contracts with compatibility tests; (2) source-vs-truth accuracy reconciliation + source completeness manifests; (3) pre-publish hard gates/risk policies and coverage monitors; (4) inbox idempotency/version guards + replay tests—each assigned an owner, due date, acceptance criteria, and observation window. Never write "remind engineers to be careful."

## 20. Closure Checklist and Takeaways

### 20.1. Pre-Sign-Off Checklist

- [ ] Verified `incident_id`, source-of-truth, and business impact.
- [ ] `affected_scope` derives from an independent manifest matching logical grain and tenant/source namespaces.
- [ ] Absent records, missing partitions, backfills, and unready sources **never drop out of denominators**.
- [ ] Corrections/transform fixes/compensating events came from right owners with before/after, versions, and approvals.
- [ ] Post-fix verification ran on aligned source/reference snapshots, event/effective times, and rule versions.
- [ ] Every expected rule instance is checked or explicitly marked U/MISSING/N/A with rationale; zero recycled PASS outcomes.
- [ ] Hard-rule FAILs are fixed or explicitly waived per policy; true outcomes are never altered to inflate scores.
- [ ] Regression suites checked completeness, validity, accuracy, consistency, uniqueness, and timeliness appropriately.
- [ ] Required consumer list came from dependency manifests rather than callbacks alone.
- [ ] Consumer receipts confirm applied versions/checkpoints, payload proof, and reconciliation outcomes.
- [ ] Derived aggregates, caches, dashboards, and published reports are verified/restated across impacted periods.
- [ ] Off-system business side effects and legal obligations have owners, approvals, or recorded residual risks.
- [ ] KPIs preserve exact grains (record, rule, consumer×record, output) free of JOIN fanout.
- [ ] Closure proposals underwent owner review carrying source/evidence/manifest/policy versions.
- [ ] `CLOSED` decisions committed via CAS + append-only audit + reasons + synchronized notifications.
- [ ] RCA pinpoints systemic root causes plus detection/containment/propagation gaps instead of surface symptoms.
- [ ] Preventive actions carry owners, due dates, acceptance tests, monitors, and effectiveness checks.
- [ ] Versioned reopen/recurrence triggers preserve decision history.
- [ ] Sensitive audit/ticket data obeys role-based access and retention policies.

### 20.2. Takeaways

- **Job completion does not mean the data is fixed; fixing the source does not mean every consumer matches; reconciling one snapshot does not stop future recurrence.** Verify across multiple evidence-backed gates.
- **Anchor post-fix denominators to expected scopes, rules, consumers, and outputs**, retaining pending records, rules, and silent consumers; separate `PASS/FAIL/INSUFFICIENT_DATA/NOT_APPLICABLE` from execution and correction states.
- **Confirm all six quality dimensions** matched to the repair method: completeness, validity, accuracy, consistency, uniqueness, and timeliness. Always pair target rechecks with regression suites.
- **Closing an incident is a versioned, accountable decision**, never a history-erasing UPDATE. Reconcile aligned source/consumer checkpoints and resolve hard gates, U/MISSING items, and external effects before owner sign-off.
- **Close the feedback loop** via evidenced RCA, versioned contracts/rules/tests, coverage-aware monitoring, false-positive/negative audits, and observation windows proving prevention works.
- Across **DATA_QUALITY**, combining profiling, PostgreSQL, Java 17, manifests, post-remediation verification, invalid record handling, and pipeline monitoring turns one-off firefighting into **a verifiable, self-improving data quality cycle**.
