# Verifying Completeness After Reruns or Backfills

**Chapter:** Batch Controls  
**Module:** `DATA_QUALITY`

A Dec 09 payment batch expects **10,000 logical transactions**. The initial run receives **9,850 physical messages**, of which **150 are retries** of existing events. After deduplicating by business key, only **9,700 logical transactions** remain. Among them, 9,300 pass for downstream use, 250 sit in quarantine for reconciliation, and 150 are rejected. Another **300 expected transactions have not yet arrived**.

The next day, operations backfills the 300 missing transactions. Another remediation job resolves 200 of the 250 quarantined transactions. The system now holds all **10,000 expected transaction keys**, yet only **9,800 transactions are accepted for use**; 50 remain quarantined and 150 remain rejected. Can revenue reporting declare "100% completeness"? The answer depends on **the exact definition of completeness** and **usability criteria**, not raw row counts alone.

This is the core operational challenge of batch controls: **reruns**, **backfills**, and **reprocessing** can silently drop records, create duplicates, overwrite newer revisions with stale data, alter processing verdicts, or make dashboards report false completion. A pipeline can finish cleanly at the technical layer while failing contract completeness.

In `DATA_QUALITY`, quality spans beyond syntax: pipelines must enforce **completeness, validity, accuracy, consistency, uniqueness, and timeliness** using profiling, rules, SQL/Java, exception handling, and pipeline monitoring. This lesson focuses on **verifying completeness after reruns and backfills**; data may publish only once source scope, expected denominators, logical events, record verdicts, snapshots, and release conditions are all clear.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **transport receipts**, **logical records/events**, **entity revisions**, **usable records**, **complete partitions**, and **ready data products**.
2. Establish the **expected source grid, manifests, control totals, watermarks, and snapshot/as-of** prior to reruns or backfills.
3. Reconcile **counts**, **keysets**, **extra records**, **missing records**, **duplicates**, **fingerprints**, and **monetary/business totals** at the right grain.
4. Separate **keyset completeness** from **usable completeness** and **deadline timeliness**.
5. Model `PENDING`, `CHECK_ERROR`, `MISSING_MANIFEST`, `NO_DATA`, `NOT_EXPECTED`, `INCOMPLETE`, `RECONCILED`, and `RELEASE_BLOCKED` consistently.
6. Preserve idempotency across replays/backfills without inflating logical events, current-state rows, quarantine cases, or external side effects.
7. Write PostgreSQL queries checking expected vs observed coverage, source-level completeness, identity gaps, and batch release blockers.
8. Write Java 17+ verification code detecting missing/extra records, bad manifests, unmeasured states, and unusable data.
9. Test **crashes, partial writes, races, late corrections, totally absent sources, explicit empty batches, policy drift, and privacy suppression**.
10. Persist verification evidence, release decisions, and recovery histories for full auditability and reproducibility.

## 1. Technical Success Does Not Prove Data Completeness

### 1.1. Different Kinds of "Complete"

| Claim | What Is Actually Known? | What Could Still Be Missing? |
| --- | --- | --- |
| Job exit code = 0 | Program exited cleanly per application logic. | Source never arrived, records skipped, outputs uncommitted. |
| Finished reading file/topic | No more data currently at read cursor. | Source file never generated, offset gaps, period still open. |
| Input count = output count | Two counts happen to match under one tally. | **10 missing and 10 extra**, duplicate logical IDs, wrong amounts. |
| Duplicate-free curated table | No two rows share the defined business key. | Expected business keys **never arrived**. |
| Expected keyset satisfied | Every expected key has an observed representative. | Records sit in `REJECT`, `QUARANTINE`, or `CHECK_ERROR`. |
| Every row is `ACCEPT` | **Observed** rows passed record checks. | An entire required source vanished silently. |
| Snapshot `RECONCILED` | Completeness checks passed with evidence. | May lack permissions or downstream product gates. |
| Product `PUBLISHED` | An output version was released. | Does not imply historical SLA deadlines were met. |

**Always state which completeness definition applies.** `job_status = SUCCESS` is merely an operational signal; it never implies `data_quality_status = COMPLETE`.

### 1.2. Scope of a Verification Run

Every verification must bind explicitly to:

~~~text
verification_id / processing_run_id
asset_id / data_product_id / intended_usage
tenant_id / source_system
business_period / partition / event window
expected_source_registry_version
source_snapshot_id / control_manifest_id
expected_key_definition / event_or_entity_grain
source_revision_policy / canonicalization_version
rule_policy_version / transformation_version
verification_as_of / deadline
evidence_refs / owner / decision_state
~~~

Never compare a manifest keyed by **business date** against outputs filtered by **ingestion date** without mapping. Never compare event history against a one-row-per-order table and call the difference missing data.

### 1.3. A Source Can Legitimately Produce Zero Records

Suppose `BANK_SETTLEMENT` has zero settlements on a holiday. Contrast two cases:

- **`COMPLETE_ZERO`:** the source delivered a finalized manifest with `expected_count = 0`, backed by valid snapshot, watermark, and trusted signatures.
- **`MISSING_MANIFEST`:** the pipeline received nothing from the source and cannot tell whether zero records truly occurred.

In both cases, the data table holds **0 rows**. Only the first case proves **completeness of an empty set**. Never compute \(0/0 = 100\%\) as a record rate silently; report **`COMPLETE_ZERO` and rate not applicable** per policy.

## 2. Distinguishing Recovery Operations

| Operation | Purpose | Event Identity | Risk |
| --- | --- | --- | --- |
| **Retry** | Re-attempt a failing action, typically on identical input. | Preserves **logical event/operation ID**. | Double-applying side effects. |
| **Rerun** | Re-execute a batch with identical or near-identical input. | Preserves source keys; new `run_id` or attempt. | Appending outputs instead of atomically replacing snapshots. |
| **Replay** | Re-read historical events from log/raw storage. | Preserves event ID/revision and ordering contract. | Consumers re-triggering payments or emails. |
| **Backfill** | Populate missing historical intervals/partitions. | Preserves source identities and business periods. | Stamping ingest time instead of event time, or overwriting newer revisions. |
| **Correction** | Fix erroneous values/semantics with evidence. | **New revision** or correction protocol. | Misclassifying as duplicate and losing history. |
| **Reconciliation rerun** | Re-evaluate measurements without necessarily rewriting data. | Same source snapshot/expected manifest and explicit policy version. | Changing thresholds and calling the shift "data improved." |

A backfill may re-run historical pipeline code, yet it **must never trigger a second business payment** merely because `processing_run_id` changed. Conversely, a legitimate correction must never be dropped by naive deduplication that keys only on `order_id` and keeps the first row.

### 2.1. Reruns May Fix Execution Errors Without Fixing Bad Data

Suppose the currency registry lookup timed out. Rerunning once the registry recovers can yield `VALIDITY = PASS` for previously unmeasured records. Before releasing, distinguish:

- **Measurement error:** prior rule returned `CHECK_ERROR`; data was never confirmed bad.
- **Data defect:** prior rule confirmed `FAIL`; requires correction or governed policy change.
- **Timing shift:** data arrived late yet valid; completeness recovers at the new as-of, while **historical timeliness still missed**.

## 3. Four Completeness Layers to Report Separately

### 3.1. Source / Manifest Completeness

Suppose the registry requires source set \(S_\text{required}\) for date \(t\). Define:

\[
S_\text{complete}=\{s\in S_\text{required}\mid
\text{manifest of }s\text{ is verified COMPLETE}\}.
\]

Then:

\[
\operatorname{SourceCoverage}
=\frac{|S_\text{complete}|}{|S_\text{required}|}.
\]

If \(|S_\text{required}|=0\), never default to 100%; inspect registry and calendar first. A `NOT_EXPECTED` source leaves the denominator only **per approved schedule/contract**, never simply because data failed to arrive.

### 3.2. Logical Keyset Completeness

For an authoritative source snapshot, let \(E\) be the expected keyset and \(O\) be the output keyset at identical grain. Define:

\[
M=E\setminus O\quad(\text{missing}),\qquad
X=O\setminus E\quad(\text{unexpected/extra}),
\]
\[
I=E\cap O\quad(\text{matched}).
\]

When exact key matching applies:

\[
|E|=|I|+|M|,\qquad
|O|=|I|+|X|.
\]

\[
\operatorname{KeysetCoverage}
=\frac{|I|}{|E|}\quad\text{if }|E|>0.
\]

**Full keyset completeness** requires `M = ∅` **and** `X = ∅` within scope—never merely \(|E|=|O|\). Both sets could hold 10,000 keys while **5 keys are missing and 5 extra keys slipped in**.

A `QUARANTINE` row may appear in \(O\) as **observed**, yet never equates to "usable record."

### 3.3. Usable Completeness

Let \(U\subseteq O\) denote keys holding a **final allowed usability verdict** for the target data product: typically `ACCEPT`, or `WARN` **when permitted by policy**, with zero suppressing gates.

\[
\operatorname{UsableCoverage}
=\frac{|E\cap U|}{|E|}\quad\text{if }|E|>0.
\]

Report `REJECT`, `QUARANTINE`, `PENDING`, `CHECK_ERROR`, and `SUPPRESSED` counts **separately**. Never "fix completeness" by stripping those keys out of the denominator; if privacy suppression forbids using a record, access rules prevail and require **redesigning the expected contract**, not restoring banned data.

### 3.4. Deadline Timeliness

A record backfilled tomorrow can achieve completeness in tomorrow's snapshot while **never qualifying as on-time yesterday**:

\[
\operatorname{OnTimeCoverage}(t_\text{deadline})
=\frac{\#\text{expected keys ready before deadline}}
{\#\text{expected keys required before deadline}}.
\]

`ready_at` must come from trusted audits, never timestamps overwritten by backfill jobs. Retain both pre- and post-recovery `as_of` snapshots with source evidence for audited restatement without altering historical SLAs.

## 4. Worked Calculation: Rising Completeness Does Not Equal Release

The manifest for `SETTLEMENT-20261209` confirms **10,000 expected logical payment IDs**.

| State | Pre-Recovery | Post-Backfill & Partial Fix |
| --- | ---: | ---: |
| Expected logical IDs | 10,000 | 10,000 |
| Physical receipts | 9,850 | 10,270 *(+300 new and 120 retries)* |
| Exact retry receipts | 150 | 270 |
| Observed unique logical IDs | 9,700 | 10,000 |
| Usable ACCEPT/WARN | 9,300 | 9,800 |
| QUARANTINE | 250 | 50 |
| REJECT | 150 | 150 |
| Missing expected IDs | 300 | 0 |
| Extra logical IDs | 0 | 0 |

Breakdown:

1. Initially, `9,850 - 150 = 9,700` logical IDs, with **9,300** usable.
2. Backfill delivers the **300 missing IDs** without generating new logical IDs from retries.
3. Of 250 quarantined cases, **200 are revalidated and released**, leaving 50 open.
4. Rejected records remain tracked in the logical inventory with dedicated evidence and decisions.

| Metric | Before | After |
| --- | ---: | ---: |
| Keyset coverage | 9,700/10,000 = **97%** | 10,000/10,000 = **100%** |
| Usable coverage | 9,300/10,000 = **93%** | 9,800/10,000 = **98%** |
| Missing rate | 300/10,000 = **3%** | 0/10,000 = **0%** |
| Unusable rate | 400/10,000 = **4%** | 200/10,000 = **2%** |

If the final settlement report requires **100% usable expected payments**, then after backfill:

~~~text
job_result               = SUCCESS
source_manifest_state    = COMPLETE
logical_keyset_coverage  = 100%
usable_coverage          = 98%
remaining_quarantine     = 50
remaining_rejected       = 150
data_product_decision    = RELEASE_BLOCKED
reason                  = UNUSABLE_EXPECTED_PAYMENTS
~~~

Even if all remaining records eventually clear, **the initial batch's on-time SLA status** stays anchored to its deadline snapshot. Never use `physical_receipts = 10,270` as a completeness denominator; retries add **zero** business events.

## 5. Lock Expectations Before Checking Outputs

### 5.1. Start From the Expected Source Grid

For Dec 09, Tenant A expects two mandatory sources:

| Tenant | Required Source | Business Period | Expected Manifest |
| --- | --- | --- | --- |
| A | `ORDER_API` | 2026-12-09 | Required; may carry 0 or more orders. |
| A | `BANK_SETTLEMENT` | 2026-12-09 | Required; verify control totals. |
| A | `CAMPAIGN_PARTNER` | 2026-12-09 | Optional when calendar marks `NOT_EXPECTED`. |

Core rule:

> **A silent source must still occupy a row in the expected grid.**

Running `GROUP BY source_system` on raw receipts makes a completely missing source **vanish from reports**, creating the illusion of zero errors.

Build the expected grid from an approved, versioned **data contract / registry** tied to the business calendar—never from `SELECT DISTINCT source_system` over the batch output under test.

### 5.2. Source Manifests Must Prove Closure

Minimum manifest fields:

~~~text
tenant_id / source_system / business_period
manifest_id / source_snapshot_id / source_revision
manifest_state = COMPLETE | PENDING | CHECK_ERROR | NOT_EXPECTED
expected_logical_key_count
expected_file_list / partition list
start_offset / exclusive_end_offset (for logs)
source_watermark / extracted_at / effective_as_of
expected_amount_sum / currency (for monetary feeds)
checksum_algorithm / checksum_value / canonicalization_version
source_contract_version / producer_signature_or_control_ref
~~~

If a source legitimately has **0 records** and sends `COMPLETE`, `expected_count = 0` is valid proof. **No manifest** means `MISSING_MANIFEST`—never coerce to count = 0. While `PENDING`, period completeness cannot be finalized.

### 5.3. Multiple Files/Partitions: Missing One Shard Can Be Fatal

A batch expects 12 files and 11 arrive. When files vary in size, `file_coverage = 11/12` does **not** mean `record_coverage = 91.67%`. Check:

- Set of **expected file/partition IDs** vs received.
- Per-file byte checksums/integrity where applicable.
- **Per-file** record counts, not just grand totals.
- Duplicate file IDs with conflicting payloads.
- Log/stream offset continuity, respecting **inclusive start / exclusive end**.
- Commit/readiness consistency under concurrent writers.

Never treat an un-atomic `_SUCCESS` marker file as proof across data files and manifest. Use **atomic manifest/pointer commits** or staged files with a transactional commit protocol.

## 6. Anchor Baselines Independently: Never Use Current Output to Define Expectations

If a pre-backfill run wrote 9,700 logical events and someone sets "expected = 9,700 because that matches prior output," verification will **never catch the 300 events that never arrived**.

Anchor expected populations via:

1. **Authoritative source snapshot** listing all expected logical IDs.
2. **Signed/export control manifest** with expected counts and file/partition/offset sets.
3. **CDC source sequence** and high-watermark backed by gapless-range proof.
4. **Canonical business ledger** supplying total payment IDs for the day.
5. **Scheduled delivery registry** per source/tenant/calendar, with explicit empty confirmation on zero-row days.

Never compare two downstream tables fed by **the same leaky upstream extract** and conclude completeness holds. Reconciliation requires **independent or authoritative evidence**.

### 6.1. When Full Source ID Lists Are Unavailable

Sometimes only `expected_count = 10,000` is available without all 10,000 IDs. In that case:

- Count reconciliation is **necessary yet insufficient**.
- Cross-check monetary totals, per-partition counts, min/max sequences, key ranges, and independent manifest checksums sharing identical definitions.
- Require an authoritative extraction/query to verify keysets on high-risk assets.
- Tag the verdict `COUNT_RECONCILED_ONLY` or `PARTIAL_EVIDENCE`—**never `KEYSET_VERIFIED`**.

Aggregate hashes or `SUM(id)` can collide across missing/extra keys; multiset fingerprints require **canonical multiset hashing**, deterministic ordering, and versioned algorithms rather than ad-hoc checksum sums.

## 7. Select the Right Logical Grain and Revision Policy

| Dataset | Completeness Grain | Common Trap |
| --- | --- | --- |
| **Order event log** | `(tenant, source, source_event_id, event_revision)` or contract event identity. | Keying solely on `order_id` drops CREATED/PAID/SHIPPED. |
| **Order current state** | `(tenant, source, order_id)`, single active revision. | Counting historical event revisions as separate orders. |
| **Payment capture ledger** | `(tenant, operation_type, payment_operation_id)`. | Keying by receipt ID turns retries into extra payments. |
| **Customer snapshot** | `(tenant, canonical_customer_id, snapshot_id)`. | Merges/splits alter grain without mapping versions. |
| **CDC transactions** | Source transaction/row identity + commit sequence. | Counting every CDC update as a new entity. |
| **Daily file extracts** | Business key scoped by file, window, and source version. | Cross-day dedupe drops valid appearances in other periods. |

Reconciling event history differs from reconciling current entities. When one payment emits two valid source revisions, confirm whether the contract expects **two event versions** or **one current logical operation**.

### 7.1. Idempotency Across Reruns and Backfills

A logical source key must stay **invariant** across runs; `processing_run_id` is execution metadata only. For the same `(tenant, source, logical_key, revision)`:

- **Identical fingerprint** → exact retry/replay; emit no new records or side effects.
- **Conflicting fingerprint at identical revision** → `KEY_PAYLOAD_CONFLICT`; retain evidence and block per policy.
- **Higher valid revision per contract** → correction/revalidation; never label as duplicate.
- **Older revision than current** → retain history/as-of without regressing current state when ordering forbids it.

Never run `INSERT ... ON CONFLICT DO NOTHING` without comparing fingerprints: doing so **silently masks payload conflicts** under the guise of idempotency.

### 7.2. Candidate Duplicates vs Verified Duplicates

Two payments from the same customer for the same amount within one minute can **both be genuine**. Two identical receipt payloads can be redelivery of **one** operation. Confirming duplicates requires **business operation identities and side-effect ledgers**, never `SELECT DISTINCT amount, customer, date`.

Resending 100 receipts for 10 existing IDs increases **physical counts** while adding **zero** to `logical completeness` if other expected IDs stay missing.

## 8. Tracking States Before and After Recovery

| State | Evidence Behind It | Verification Action |
| --- | --- | --- |
| `EXPECTED_NOT_SEEN` | Key in expected snapshot, absent from observed projection. | Backfill exact source/window; trace lineage. |
| `OBSERVED_NOT_EXPECTED` | Key in output, absent from expected snapshot. | Investigate wrong scope, extra source, mapping bug. |
| `ACCEPT` | Evaluated record cleared for downstream use. | Count toward usable coverage. |
| `WARN` | Conditionally usable per target consumer. | Count usable **only when policy permits WARN**. |
| `REJECT` | Confirmed rule violation; unusable. | Retain reason/evidence; await producer fix. |
| `QUARANTINE` | Held for inspection, verification, or repair. | Excluded from usable; track owner/SLA. |
| `PENDING` | Awaiting watermark, parent record, or check completion. | Neither PASS nor FAIL; not finalized. |
| `CHECK_ERROR` | System failed to evaluate rules. | Neither confirmed data defect nor PASS. |
| `MISSING_MANIFEST` | Unknown whether required source completed. | Block declaring batch complete. |
| `COMPLETE_ZERO` | Source confirmed empty period legitimately. | Record rate `NOT_APPLICABLE`; source control passes. |
| `NOT_EXPECTED` | Calendar/registry confirms source is not due this period. | Exclude from missing or zero-arrival counts. |
| `SUPPRESSED` | Privacy/access policy forbids processing or serving. | Never restore via raw/backfill against policy. |

Across a backfill, a key may progress `EXPECTED_NOT_SEEN → QUARANTINE → ACCEPT` across snapshots. **Never overwrite prior snapshot history** to pretend it passed originally.

## 9. Two-Phase Control Flow: Recover First, Verify Read-Only Second

### 9.1. Recovery Phase (Write Path)

1. Lock `asset/tenant/source/business_window` and the **expected snapshot**.
2. Pin source manifest/revision, policy, and transformation version as baseline.
3. Assign a fresh `backfill_run_id` while **preserving source business keys**.
4. Write into **versioned staging** via transactional, idempotent upsert/merge.
5. Persist raw receipts, conflict logs, record verdicts, and quarantine under durable identities.
6. Withhold overwriting current serving while revision conflicts or suppression blocks exist.
7. Write the output manifest only after writes and validations succeed—not merely when the job exits.

### 9.2. Verification Phase (Read-Only Gate)

1. Verify the **expected source grid** and every source manifest.
2. Reconcile **file, partition, and offset coverage**.
3. Diff **expected vs observed logical keys**, not counts alone.
4. Check **duplicate logical keys**, revision ordering, extras, and payload conflicts.
5. Audit **record-level verdicts**: `ACCEPT`, `WARN`, `REJECT`, `QUARANTINE`, `PENDING`, `CHECK_ERROR`, `SUPPRESSED`.
6. Verify **business control totals**, freshness, and cross-source consistency.
7. Compute **keyset coverage and usable coverage** against thresholds and hard gates.
8. Emit an **immutable verification report** linking evidence refs, snapshots, policy, and verdict.
9. Flip the data product pointer to the new snapshot **only upon `VERIFIED_AND_RELEASE_ALLOWED`**.

A clean rerun never automatically satisfies Step 8. **The verification layer must operate independently of "job SUCCESS"** and gate publication.

## 10. Batch / Product Decision Matrix

| Check Result | Batch State | Publish? |
| --- | --- | --- |
| All sources COMPLETE; keysets match; usability clears contract; gates pass. | `VERIFIED_AND_RELEASE_ALLOWED` | Yes, atomically by snapshot/version. |
| Keysets match yet `REJECT`/`QUARANTINE` remain and product needs 100% usable. | `RELEASE_BLOCKED_UNUSABLE` | No. |
| A required source lacks a manifest. | `MISSING_MANIFEST` | Do not finalize. |
| Source before deadline / watermark unsealed. | `PENDING_SOURCE` | No final release; preview only if contracted. |
| Source checker or control checksum failed. | `CHECK_ERROR` | Neither pass nor confirm defect. |
| Counts match yet missing/extra keys exist. | `KEYSET_MISMATCH` | No, despite equal counts. |
| Manifest `expected_count` disagrees with expected key list. | `INVALID_EXPECTATION` | No; repair expected baseline. |
| Explicit zero source finalized and output empty. | `COMPLETE_ZERO` | Release empty set if product contract permits. |
| Conflicting revisions or payloads on same identity. | `IDENTITY_CONFLICT` | Quarantine/hold by scope. |
| Confirmed duplicate business payment side effect. | `CRITICAL_GATE_FAILED` | No; escalate incident regardless of counts. |
| Output attempts to expose suppressed records. | `SECURITY_BLOCKED` | No. |
| Only control totals or counts exist without keysets. | `PARTIAL_EVIDENCE` | Per policy; never claim full keyset verification. |

A recovered partition can hit `100% keyset` and still be **ineligible for release**. Weighted quality scores never override hard gates on settlement, access control, or regulatory outputs.

## 11. PostgreSQL Data Model for a Verification Run

Examples use **PostgreSQL** pinned to a single `verification_id`. In production, manifest and expected-key tables must come from **authoritative sources**, while observed represents a **valid-revision-selected snapshot** of reprocessed output. One physical receipt must **never** be equated one-to-one with one observed logical row.

### 11.1. Expected Source Registry and Manifests

~~~sql
CREATE TABLE dq_verification_runs (
    verification_id TEXT PRIMARY KEY,
    asset_id TEXT NOT NULL,
    expected_registry_version TEXT NOT NULL,
    rule_policy_version TEXT NOT NULL,
    transformation_version TEXT NOT NULL,
    verification_as_of TIMESTAMPTZ NOT NULL,
    batch_deadline TIMESTAMPTZ NOT NULL,
    run_state TEXT NOT NULL CHECK (
        run_state IN ('OPEN', 'SEALED', 'VERIFIED', 'BLOCKED')
    ),
    created_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE dq_required_source_scopes (
    verification_id TEXT NOT NULL
        REFERENCES dq_verification_runs(verification_id),
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    required_for_product BOOLEAN NOT NULL DEFAULT TRUE,
    warn_allowed_as_usable BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (
        verification_id, tenant_id, source_system, business_date
    )
);

CREATE TABLE dq_source_manifests (
    verification_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    manifest_state TEXT NOT NULL CHECK (
        manifest_state IN (
            'COMPLETE', 'PENDING', 'CHECK_ERROR', 'NOT_EXPECTED'
        )
    ),
    expected_key_count BIGINT CHECK (
        expected_key_count IS NULL OR expected_key_count >= 0
    ),
    source_watermark TIMESTAMPTZ,
    source_manifest_ref TEXT NOT NULL,
    PRIMARY KEY (
        verification_id, tenant_id, source_system, business_date
    ),
    FOREIGN KEY (
        verification_id, tenant_id, source_system, business_date
    )
    REFERENCES dq_required_source_scopes (
        verification_id, tenant_id, source_system, business_date
    ),
    CHECK (
        manifest_state <> 'COMPLETE'
        OR expected_key_count IS NOT NULL
    )
);
~~~

**Important:**

- `dq_required_source_scopes` comes from an **approved registry**, never `SELECT DISTINCT` over observed outputs.
- `required_for_product = FALSE` applies solely when **calendar/contract** excludes that scope—never flipped to FALSE after noticing data is missing.
- `source_snapshot_id` must bind to immutable or versioned content; mutating content under the same ID ruins reproducibility.
- `manifest_state = 'COMPLETE'` alone does not validate payloads; verify metadata, signatures/checksums, file/offset lists, and control totals.
- Transition to `run_state = 'SEALED'` only after both expected and observed snapshots are **frozen**; never write more rows into the same verification after reconciling.
- `PENDING`/`CHECK_ERROR` never count as COMPLETE. `NOT_EXPECTED` requires calendar authorization—never an alias for `MISSING_MANIFEST`.

### 11.2. Expected Keys and Post-Recovery Projection

~~~sql
CREATE TABLE dq_expected_logical_keys (
    verification_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    logical_key TEXT NOT NULL,
    expected_business_revision BIGINT,
    expected_amount_minor BIGINT,
    currency TEXT,
    PRIMARY KEY (
        verification_id, tenant_id, source_system,
        business_date, logical_key
    ),
    FOREIGN KEY (
        verification_id, tenant_id, source_system, business_date
    )
    REFERENCES dq_required_source_scopes (
        verification_id, tenant_id, source_system, business_date
    ),
    CHECK (
        expected_business_revision IS NULL
        OR expected_business_revision >= 1
    )
);

CREATE TABLE dq_observed_logical_keys (
    verification_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    logical_key TEXT NOT NULL,
    selected_business_revision BIGINT NOT NULL CHECK (
        selected_business_revision >= 1
    ),
    source_snapshot_id TEXT NOT NULL,
    decision_state TEXT NOT NULL CHECK (
        decision_state IN (
            'ACCEPT', 'WARN', 'REJECT', 'QUARANTINE',
            'PENDING', 'CHECK_ERROR', 'SUPPRESSED'
        )
    ),
    payload_fingerprint TEXT NOT NULL,
    amount_minor BIGINT,
    currency TEXT,
    ready_at TIMESTAMPTZ,
    record_evidence_ref TEXT NOT NULL,
    PRIMARY KEY (
        verification_id, tenant_id, source_system,
        business_date, logical_key
    )
);
~~~

This is a **projected logical-key table**, holding **one row per business key per `verification_id`**. When an event carries two revisions, source history stores both while this projection holds the **selected valid revision**. If a contract verifies *event versions* instead of *business entities*, change the PK grain (include revision) rather than **silently mixing grains**.

**There is intentionally no FK from observed to expected here:** we must retain the ability to catch **extra keys**. An observed key lacking an expected counterpart must surface in `EXTRA_KEYS`, not be blocked silently by an FK constraint before audit.

Production requires additional constraints for run context, scope access, canonicalization version, expected snapshot ID, schema validity, and immutability. These simplified tables demonstrate reconciliation mechanics rather than a full production DDL.

### 11.3. Persist Raw Attempts Separately From Logical Rows

~~~sql
CREATE TABLE dq_recovery_receipts (
    receipt_id TEXT PRIMARY KEY,
    processing_run_id TEXT NOT NULL,
    verification_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    business_date DATE NOT NULL,
    logical_key TEXT,
    source_revision BIGINT,
    payload_fingerprint TEXT,
    received_at TIMESTAMPTZ NOT NULL,
    raw_object_ref TEXT NOT NULL,
    CHECK (source_revision IS NULL OR source_revision >= 1)
);
~~~

Receipts with `logical_key = NULL` must be flagged **`INVALID_IDENTITY`** individually rather than coalescing into a shared `UNKNOWN` key. Receipt counts grow on replay; completeness verifies the properly deduplicated `logical_key` projection.

### 11.4. Input Scope Pre-Checks Before Verification

Before executing verification queries:

1. `verification_id` holds valid **run metadata** and a sealed/stable state.
2. Every required scope carries a **manifest** or surfaces as `MISSING_MANIFEST`.
3. Expected keys originate from an **audited source** matching snapshot and period.
4. Observed keys come from a **frozen output snapshot** under matching scope/projection—never a live table actively mutated by writers.
5. File, offset, and watermark boundaries match the source before checking individual records.
6. A corrected source snapshot gets a **new `verification_id`** rather than mutating a historical report's input baseline.

## 12. SQL: Detecting Totally Missing or Explicitly Empty Sources

### 12.1. Always Start From the Expected Registry

~~~sql
SELECT
    s.verification_id, s.tenant_id,
    s.source_system, s.business_date,
    s.required_for_product,
    m.source_snapshot_id,
    m.expected_key_count,
    CASE
        WHEN m.verification_id IS NULL
            THEN 'MISSING_MANIFEST'
        WHEN m.manifest_state = 'CHECK_ERROR'
            THEN 'CHECK_ERROR'
        WHEN m.manifest_state = 'PENDING'
            THEN 'PENDING'
        WHEN m.manifest_state = 'NOT_EXPECTED'
         AND s.required_for_product
            THEN 'CONTRACT_CONFLICT'
        WHEN m.manifest_state = 'NOT_EXPECTED'
            THEN 'NOT_EXPECTED'
        WHEN m.manifest_state = 'COMPLETE'
         AND m.expected_key_count = 0
            THEN 'COMPLETE_ZERO_PENDING_OUTPUT_CHECK'
        WHEN m.manifest_state = 'COMPLETE'
            THEN 'COMPLETE_PENDING_RECONCILIATION'
        ELSE 'INVALID_MANIFEST'
    END AS source_precheck
FROM dq_required_source_scopes AS s
LEFT JOIN dq_source_manifests AS m
  ON m.verification_id = s.verification_id
 AND m.tenant_id = s.tenant_id
 AND m.source_system = s.source_system
 AND m.business_date = s.business_date
WHERE s.verification_id = 'VERIFY-20261209-v2'
ORDER BY s.tenant_id, s.source_system, s.business_date;
~~~

If `BANK_SETTLEMENT` produces no row, it is not because the query failed to spot the source—check whether the **registry** includes that scope. Missing a required source from a misconfigured registry is **`INVALID_EXPECTATION/REGISTRY_ERROR`**, never PASS.

### 12.2. Detect Observed Scopes Missing From the Registry

~~~sql
SELECT
    o.verification_id, o.tenant_id,
    o.source_system, o.business_date,
    COUNT(*) AS unregistered_scope_records
FROM dq_observed_logical_keys AS o
LEFT JOIN dq_required_source_scopes AS s
  ON s.verification_id = o.verification_id
 AND s.tenant_id = o.tenant_id
 AND s.source_system = o.source_system
 AND s.business_date = o.business_date
WHERE o.verification_id = 'VERIFY-20261209-v2'
  AND s.verification_id IS NULL
GROUP BY o.verification_id, o.tenant_id,
         o.source_system, o.business_date;
~~~

**Never ignore unregistered scopes** simply because they fall outside the required table. They may expose wrong tenants, wrong business dates, undeclared sources, or filter bugs; resolve prior to publish.

### 12.3. `COMPLETE_ZERO` Sources Still Require Output Checks

When `expected_count = 0`, both `dq_expected_logical_keys` and `dq_observed_logical_keys` for that scope must be empty per policy. If 10 "stale" rows linger in output due to a bad pointer, that triggers **`EXTRA_KEYS`** despite the source declaring zero transactions.

Never report `keyset_coverage = 100%` via \(0/0\); output:

~~~text
source_state      = COMPLETE_ZERO
expected_keys     = 0
observed_keys     = 0
keyset_rate       = NULL (not applicable for empty denominator)
equality_verified = TRUE
~~~

## 13. SQL: Reconciling Missing, Extra, and Revision-Mismatched Keys

### 13.1. Missing Expected Keys

~~~sql
SELECT
    e.tenant_id, e.source_system, e.business_date,
    e.logical_key, e.expected_business_revision
FROM dq_expected_logical_keys AS e
LEFT JOIN dq_observed_logical_keys AS o
  ON o.verification_id = e.verification_id
 AND o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.logical_key = e.logical_key
WHERE e.verification_id = 'VERIFY-20261209-v2'
  AND o.logical_key IS NULL
ORDER BY e.tenant_id, e.source_system,
         e.business_date, e.logical_key;
~~~

**Reading the result:** each row is an **expected logical key absent from output**, not merely a rejected record. A `REJECT` record still appears in observed with `decision_state = 'REJECT'`—making it **unusable**, not a **missing key**.

### 13.2. Extra / Unexpected Keys

~~~sql
SELECT
    o.tenant_id, o.source_system, o.business_date,
    o.logical_key, o.selected_business_revision,
    o.decision_state
FROM dq_observed_logical_keys AS o
LEFT JOIN dq_expected_logical_keys AS e
  ON e.verification_id = o.verification_id
 AND e.tenant_id = o.tenant_id
 AND e.source_system = o.source_system
 AND e.business_date = o.business_date
 AND e.logical_key = o.logical_key
WHERE o.verification_id = 'VERIFY-20261209-v2'
  AND e.logical_key IS NULL
ORDER BY o.tenant_id, o.source_system,
         o.business_date, o.logical_key;
~~~

Extra keys may stem from:

- Records belonging to **another business date** filtered by `ingested_at`.
- Replay pulling from an outdated source/snapshot.
- Logical identity drift between backfills.
- Output pulling from an undeclared source.
- A legitimate transaction **whose expected baseline has not updated yet**.

**Never blindly delete all extra keys**; confirm scope and source authority first, especially for genuine corrections.

### 13.3. Set Diff via `EXCEPT` When Keys Are Unique

~~~sql
WITH expected_only AS (
    SELECT
        tenant_id, source_system, business_date, logical_key
    FROM dq_expected_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    EXCEPT
    SELECT
        tenant_id, source_system, business_date, logical_key
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
),
observed_only AS (
    SELECT
        tenant_id, source_system, business_date, logical_key
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    EXCEPT
    SELECT
        tenant_id, source_system, business_date, logical_key
    FROM dq_expected_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
)
SELECT 'MISSING' AS kind, * FROM expected_only
UNION ALL
SELECT 'EXTRA' AS kind, * FROM observed_only
ORDER BY kind, tenant_id, source_system,
         business_date, logical_key;
~~~

`EXCEPT` uses **set semantics** (discarding duplicates). That works when tables enforce a PK at logical grain. For checking **multiset counts** prior to deduplication, use `EXCEPT ALL` or grouped multiplicities; plain `EXCEPT` hides duplicate physical rows.

### 13.4. Present Keys Whose Revision Differs From Baseline

~~~sql
SELECT
    e.tenant_id, e.source_system, e.business_date,
    e.logical_key,
    e.expected_business_revision,
    o.selected_business_revision,
    o.decision_state
FROM dq_expected_logical_keys AS e
JOIN dq_observed_logical_keys AS o
  ON o.verification_id = e.verification_id
 AND o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.logical_key = e.logical_key
WHERE e.verification_id = 'VERIFY-20261209-v2'
  AND e.expected_business_revision IS NOT NULL
  AND e.expected_business_revision
      <> o.selected_business_revision;
~~~

**Do not assume a higher revision is wrong**: the source may have issued a valid correction *after* the initial baseline. Reconcile source snapshot/as-of and open a **new verification run** rather than silently patching `expected_business_revision` inside the old audit.

### 13.5. Matching Counts Can Still Hide Missing and Extra Keys

Example:

~~~text
Expected: {A, B, C, D}
Observed: {A, B, C, X}
COUNT(Expected) = COUNT(Observed) = 4
Missing = {D}
Extra   = {X}
Matched = {A, B, C}
Keyset coverage = 3/4 = 75%
~~~

Comparing only `COUNT(*)` yields a **false PASS**. Complete reporting needs at least `expected, observed, matched, missing, extra`—along with usability breakdowns on matched keys.

## 14. PostgreSQL: Auditing Record-Level Verdicts and Usable Coverage

### 14.1. Breakdown of States Across Matched Keys

~~~sql
SELECT
    e.tenant_id, e.source_system, e.business_date,
    o.decision_state,
    COUNT(*) AS matched_expected_keys
FROM dq_expected_logical_keys AS e
JOIN dq_observed_logical_keys AS o
  ON o.verification_id = e.verification_id
 AND o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.logical_key = e.logical_key
WHERE e.verification_id = 'VERIFY-20261209-v2'
GROUP BY e.tenant_id, e.source_system,
         e.business_date, o.decision_state
ORDER BY e.tenant_id, e.source_system,
         e.business_date, o.decision_state;
~~~

Never lump `REJECT` and `QUARANTINE` into "missing"; they are present yet **unusable**. `PENDING`/`CHECK_ERROR` lack verified outcomes—**not confirmed data errors**.

### 14.2. Usable Coverage Respects Scope Policy for `WARN`

~~~sql
SELECT
    s.tenant_id, s.source_system, s.business_date,
    COUNT(e.logical_key) AS expected_keys,
    COUNT(o.logical_key) AS matched_keys,
    COUNT(o.logical_key) FILTER (
        WHERE o.decision_state = 'ACCEPT'
           OR (
               o.decision_state = 'WARN'
               AND s.warn_allowed_as_usable
           )
    ) AS matched_usable_keys,
    COUNT(o.logical_key) FILTER (
        WHERE o.decision_state IN (
            'QUARANTINE', 'REJECT', 'CHECK_ERROR',
            'PENDING', 'SUPPRESSED'
        )
    ) AS matched_not_usable_keys,
    CASE
        WHEN COUNT(e.logical_key) > 0 THEN
            ROUND(
                100.0 * COUNT(o.logical_key) FILTER (
                    WHERE o.decision_state = 'ACCEPT'
                       OR (
                           o.decision_state = 'WARN'
                           AND s.warn_allowed_as_usable
                       )
                ) / COUNT(e.logical_key), 2
            )
        ELSE NULL
    END AS usable_coverage_pct
FROM dq_required_source_scopes AS s
LEFT JOIN dq_expected_logical_keys AS e
  ON e.verification_id = s.verification_id
 AND e.tenant_id = s.tenant_id
 AND e.source_system = s.source_system
 AND e.business_date = s.business_date
LEFT JOIN dq_observed_logical_keys AS o
  ON o.verification_id = e.verification_id
 AND o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.logical_key = e.logical_key
WHERE s.verification_id = 'VERIFY-20261209-v2'
GROUP BY s.tenant_id, s.source_system,
         s.business_date, s.warn_allowed_as_usable
ORDER BY s.tenant_id, s.source_system, s.business_date;
~~~

**This metric is a diagnostic view over expected key rows.** It is **insufficient to authorize release** when manifests are missing, expected key lists disagree with expected counts, extra keys appear, snapshots mismatch, or critical gates fail. `matched_not_usable_keys` intentionally omits disallowed `WARN` rows; when `WARN` is disallowed, track `warn_disallowed_count` separately or compute `expected - usable` for total unusable keys. **Never add this column to missing counts and claim it captures all unusable keys without accounting for disallowed `WARN` rows.**

### 14.3. Catching Observed Keys From Wrong Source Snapshots

~~~sql
SELECT
    o.tenant_id, o.source_system, o.business_date,
    o.logical_key,
    m.source_snapshot_id AS manifest_snapshot,
    o.source_snapshot_id AS observed_snapshot
FROM dq_observed_logical_keys AS o
JOIN dq_source_manifests AS m
  ON m.verification_id = o.verification_id
 AND m.tenant_id = o.tenant_id
 AND m.source_system = o.source_system
 AND m.business_date = o.business_date
WHERE o.verification_id = 'VERIFY-20261209-v2'
  AND o.source_snapshot_id
      IS DISTINCT FROM m.source_snapshot_id;
~~~

A source snapshot mismatch does not necessarily mean business values are wrong; it proves **verification cannot certify the declared baseline**, demanding `INVALID_CONTEXT` or a fresh verification run. Never let matching counts override provenance failures.

## 15. Consolidating Batch Decisions Across Independent Checks

### 15.1. Structuring Scoped Aggregation

The CTEs below:

- Count expected and observed keys.
- Compute matched, missing, and extra **via key joins**, never count subtraction.
- Compute usable matched keys respecting the `WARN` policy flag.
- Anchor on registry manifest state and `expected_count` so missing sources stay visible.
- Block when snapshots diverge or records lack valid final decisions.

~~~sql
WITH expected_counts AS (
    SELECT
        verification_id, tenant_id,
        source_system, business_date,
        COUNT(*) AS expected_rows
    FROM dq_expected_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    GROUP BY verification_id, tenant_id,
             source_system, business_date
),
observed_counts AS (
    SELECT
        verification_id, tenant_id,
        source_system, business_date,
        COUNT(*) AS observed_rows,
        COUNT(*) FILTER (
            WHERE decision_state IN ('PENDING', 'CHECK_ERROR')
        ) AS unfinalized_rows,
        COUNT(*) FILTER (
            WHERE decision_state IN (
                'REJECT', 'QUARANTINE', 'SUPPRESSED'
            )
        ) AS unusable_rows
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    GROUP BY verification_id, tenant_id,
             source_system, business_date
),
expected_matching AS (
    SELECT
        e.verification_id, e.tenant_id,
        e.source_system, e.business_date,
        COUNT(*) FILTER (
            WHERE o.logical_key IS NOT NULL
        ) AS matched_rows,
        COUNT(*) FILTER (
            WHERE o.logical_key IS NULL
        ) AS missing_rows,
        COUNT(*) FILTER (
            WHERE o.decision_state = 'ACCEPT'
               OR (
                   o.decision_state = 'WARN'
                   AND s.warn_allowed_as_usable
               )
        ) AS usable_matched_rows
    FROM dq_expected_logical_keys AS e
    JOIN dq_required_source_scopes AS s
      ON s.verification_id = e.verification_id
     AND s.tenant_id = e.tenant_id
     AND s.source_system = e.source_system
     AND s.business_date = e.business_date
    LEFT JOIN dq_observed_logical_keys AS o
      ON o.verification_id = e.verification_id
     AND o.tenant_id = e.tenant_id
     AND o.source_system = e.source_system
     AND o.business_date = e.business_date
     AND o.logical_key = e.logical_key
    WHERE e.verification_id = 'VERIFY-20261209-v2'
    GROUP BY e.verification_id, e.tenant_id,
             e.source_system, e.business_date
),
extras AS (
    SELECT
        o.verification_id, o.tenant_id,
        o.source_system, o.business_date,
        COUNT(*) AS extra_rows
    FROM dq_observed_logical_keys AS o
    LEFT JOIN dq_expected_logical_keys AS e
      ON e.verification_id = o.verification_id
     AND e.tenant_id = o.tenant_id
     AND e.source_system = o.source_system
     AND e.business_date = o.business_date
     AND e.logical_key = o.logical_key
    WHERE o.verification_id = 'VERIFY-20261209-v2'
      AND e.logical_key IS NULL
    GROUP BY o.verification_id, o.tenant_id,
             o.source_system, o.business_date
),
snapshot_mismatches AS (
    SELECT
        o.verification_id, o.tenant_id,
        o.source_system, o.business_date,
        COUNT(*) AS mismatched_rows
    FROM dq_observed_logical_keys AS o
    JOIN dq_source_manifests AS m
      ON m.verification_id = o.verification_id
     AND m.tenant_id = o.tenant_id
     AND m.source_system = o.source_system
     AND m.business_date = o.business_date
    WHERE o.verification_id = 'VERIFY-20261209-v2'
      AND o.source_snapshot_id
          IS DISTINCT FROM m.source_snapshot_id
    GROUP BY o.verification_id, o.tenant_id,
             o.source_system, o.business_date
),
summary AS (
    SELECT
        s.verification_id, s.tenant_id,
        s.source_system, s.business_date,
        s.required_for_product,
        m.manifest_state, m.expected_key_count,
        COALESCE(ec.expected_rows, 0) AS expected_rows,
        COALESCE(oc.observed_rows, 0) AS observed_rows,
        COALESCE(em.matched_rows, 0) AS matched_rows,
        COALESCE(em.missing_rows, 0) AS missing_rows,
        COALESCE(em.usable_matched_rows, 0) AS usable_rows,
        COALESCE(x.extra_rows, 0) AS extra_rows,
        COALESCE(oc.unfinalized_rows, 0) AS unfinalized_rows,
        COALESCE(oc.unusable_rows, 0) AS unusable_rows,
        COALESCE(sm.mismatched_rows, 0) AS snapshot_mismatches
    FROM dq_required_source_scopes AS s
    LEFT JOIN dq_source_manifests AS m
      ON m.verification_id = s.verification_id
     AND m.tenant_id = s.tenant_id
     AND m.source_system = s.source_system
     AND m.business_date = s.business_date
    LEFT JOIN expected_counts AS ec
      ON ec.verification_id = s.verification_id
     AND ec.tenant_id = s.tenant_id
     AND ec.source_system = s.source_system
     AND ec.business_date = s.business_date
    LEFT JOIN observed_counts AS oc
      ON oc.verification_id = s.verification_id
     AND oc.tenant_id = s.tenant_id
     AND oc.source_system = s.source_system
     AND oc.business_date = s.business_date
    LEFT JOIN expected_matching AS em
      ON em.verification_id = s.verification_id
     AND em.tenant_id = s.tenant_id
     AND em.source_system = s.source_system
     AND em.business_date = s.business_date
    LEFT JOIN extras AS x
      ON x.verification_id = s.verification_id
     AND x.tenant_id = s.tenant_id
     AND x.source_system = s.source_system
     AND x.business_date = s.business_date
    LEFT JOIN snapshot_mismatches AS sm
      ON sm.verification_id = s.verification_id
     AND sm.tenant_id = s.tenant_id
     AND sm.source_system = s.source_system
     AND sm.business_date = s.business_date
    WHERE s.verification_id = 'VERIFY-20261209-v2'
)
SELECT
    tenant_id, source_system, business_date,
    manifest_state, expected_key_count,
    expected_rows, observed_rows, matched_rows,
    missing_rows, extra_rows, usable_rows,
    unfinalized_rows, unusable_rows, snapshot_mismatches,
    CASE WHEN expected_rows > 0
        THEN ROUND(100.0 * matched_rows / expected_rows, 2)
        ELSE NULL END AS keyset_coverage_pct,
    CASE WHEN expected_rows > 0
        THEN ROUND(100.0 * usable_rows / expected_rows, 2)
        ELSE NULL END AS usable_coverage_pct,
    CASE
        WHEN manifest_state IS NULL
            THEN 'MISSING_MANIFEST'
        WHEN manifest_state = 'CHECK_ERROR'
            THEN 'CHECK_ERROR'
        WHEN manifest_state = 'PENDING'
            THEN 'PENDING'
        WHEN manifest_state = 'NOT_EXPECTED'
         AND required_for_product
            THEN 'CONTRACT_CONFLICT'
        WHEN manifest_state = 'NOT_EXPECTED'
            THEN 'NOT_EXPECTED'
        WHEN expected_key_count IS NULL
            THEN 'INVALID_EXPECTATION'
        WHEN expected_key_count <> expected_rows
            THEN 'INVALID_EXPECTATION'
        WHEN snapshot_mismatches > 0
            THEN 'INVALID_CONTEXT'
        WHEN missing_rows > 0 OR extra_rows > 0
            THEN 'KEYSET_MISMATCH'
        WHEN unfinalized_rows > 0
            THEN 'INCOMPLETE_MEASUREMENT'
        WHEN usable_rows <> expected_rows
            THEN 'RELEASE_BLOCKED_UNUSABLE'
        WHEN expected_rows = 0 AND observed_rows = 0
            THEN 'COMPLETE_ZERO'
        ELSE 'VERIFIED_KEYS_AND_USABLE'
    END AS verification_state
FROM summary
ORDER BY tenant_id, source_system, business_date;
~~~

### 15.2. Limitations of the Consolidated Query

1. It **classifies only scopes listed in the registry**. Always run Query 12.2 as well to detect **unregistered observed scopes**.
2. It assumes both expected and observed snapshots are **frozen**; never run it over actively mutated tables where CTEs could observe drifting state.
3. `expected_key_count` is compared against `COUNT(dq_expected_logical_keys)`. If a manifest gives **count only without keys**, mark **`PARTIAL_EVIDENCE`** rather than synthesizing fake key rows.
4. `snapshot_mismatches` blocks outputs built from the wrong source snapshot. Production must additionally check rule versions, transform versions, canonicalization, tenant, event window, and manifest signatures.
5. `unusable_rows` counts `REJECT`/`QUARANTINE`/`SUPPRESSED` across **all observed rows**, including extras; `usable_rows` restricts to **matched expected** rows. For exact expected-key defect attribution, join from the expected keyset.
6. `VERIFIED_KEYS_AND_USABLE` **does not** alone permit release: verify **file/offset completeness, content checksums, business control totals, critical gates, privacy/consent, SLOs, and atomic publication**. The verdict name is intentionally scoped.
7. If `required_for_product = FALSE` and manifest says `NOT_EXPECTED` yet observed rows appear, enforce an **extra-source control** rather than ignoring unexpected data.
8. Never blindly wrap **manifest `expected_count`** in `COALESCE(NULL, 0)`: NULL denotes missing evidence. The `COALESCE` calls inside the summary aggregate **actual row counts from sealed snapshots**, never replacing expected expectations.

### 15.3. Product-Wide Release Condition

A multi-source data product must clear gates across **the entire expected source grid**, never merely an average across sources:

~~~text
product_releasable =
    expected_source_registry_valid
    AND all_required_manifests_complete
    AND all_required_file_offset_controls_pass
    AND every_required_scope_keyset_reconciled
    AND all_expected_keys_usable_for_this_product
    AND no_unregistered_extra_scopes
    AND no_snapshot_or_revision_conflicts
    AND no_mandatory_check_error_or_pending
    AND all_business_control_totals_pass
    AND no_critical_integrity_or_security_gate_failed
    AND atomic_output_snapshot_is_ready
~~~

Surface `missing manifests`, `unusable rows`, and `critical violations` under **distinct reason codes**. Never let a high composite score erase a release blocker.

## 16. Verifying Files, Shards, and Offsets Before Record Checks

### 16.1. Expected File List Differs From Total Row Count

A batch lists three file IDs: `f-001`, `f-002`, and `f-003`. Receiving only `f-001` and `f-003` must catch missing `f-002` even if their combined row count coincidentally matches expectations.

~~~sql
WITH expected_files(file_id, expected_rows, expected_digest) AS (
    VALUES
        ('f-001', 1000::BIGINT, 'digest-001'),
        ('f-002', 2500::BIGINT, 'digest-002'),
        ('f-003', 1500::BIGINT, 'digest-003')
),
observed_files(file_id, observed_rows, observed_digest) AS (
    VALUES
        ('f-001', 1000::BIGINT, 'digest-001'),
        ('f-003', 1500::BIGINT, 'digest-003')
)
SELECT
    COALESCE(e.file_id, o.file_id) AS file_id,
    e.expected_rows, o.observed_rows,
    CASE
        WHEN e.file_id IS NULL THEN 'UNEXPECTED_FILE'
        WHEN o.file_id IS NULL THEN 'MISSING_FILE'
        WHEN e.expected_rows <> o.observed_rows
            THEN 'COUNT_MISMATCH'
        WHEN e.expected_digest <> o.observed_digest
            THEN 'CONTENT_MISMATCH'
        ELSE 'FILE_VERIFIED'
    END AS file_state
FROM expected_files AS e
FULL OUTER JOIN observed_files AS o
  ON o.file_id = e.file_id
ORDER BY file_id;
~~~

Strings like `digest-001` are **placeholders**, not real SHA-256 digests. In production, compute checksums over **file bytes** or **canonical content** using a fixed versioned algorithm. Byte checksums verify **copy integrity** from a trusted producer; they do not validate business correctness. Keep an **independent** file registry rather than building expectations from output files.

### 16.2. Offset Continuity Across Consumed Segments

Suppose the source publishes half-open **offset ranges `[start, end)`** per shard and contracts contiguous coverage:

~~~sql
WITH committed_segments(partition_id, start_offset, end_offset) AS (
    VALUES
        ('p0', 0::BIGINT, 100::BIGINT),
        ('p0', 100::BIGINT, 180::BIGINT),
        ('p0', 200::BIGINT, 250::BIGINT),
        ('p1', 0::BIGINT, 120::BIGINT)
),
ordered AS (
    SELECT
        partition_id, start_offset, end_offset,
        LAG(end_offset) OVER (
            PARTITION BY partition_id
            ORDER BY start_offset, end_offset
        ) AS prior_end
    FROM committed_segments
)
SELECT
    partition_id, prior_end, start_offset, end_offset,
    CASE
        WHEN start_offset >= end_offset
            THEN 'INVALID_RANGE'
        WHEN prior_end IS NULL THEN 'FIRST_SEGMENT'
        WHEN start_offset > prior_end THEN 'OFFSET_GAP'
        WHEN start_offset < prior_end THEN 'OVERLAPPING_SEGMENT'
        ELSE 'CONTIGUOUS'
    END AS segment_state
FROM ordered
ORDER BY partition_id, start_offset;
~~~

This flags **gap `[180,200)`** on `p0`. Keep in mind:

- The first segment may not begin at the **expected start offset**; compare against the control manifest's window bounds.
- Continuous offsets on seen partitions do not guarantee **all expected partitions** appeared; cross-check the expected partition grid.
- Kafka/logs feature **compaction, transaction markers, aborted records, and sparse offsets**; never blindly assume every offset holds a business event. Rely on producer semantics and guaranteed markers.
- An empty interval `start = end` can be a valid **`COMPLETE_EMPTY_RANGE`** if manifest-confirmed. The sample marks it `INVALID_RANGE` to require explicit review rather than claiming all empty intervals are errors.

Offset continuity **never replaces** logical ID checks, record states, or business control totals.

## 17. Reconciling Business Totals and Values After Backfill

Having every key **does not prove monetary accuracy**. An output containing all 10,000 payment IDs can still carry wrong amounts or mis-mapped currencies.

### 17.1. Per-Key Amount Verification

~~~sql
SELECT
    e.tenant_id, e.source_system,
    e.business_date, e.logical_key,
    e.currency AS expected_currency,
    o.currency AS observed_currency,
    e.expected_amount_minor,
    o.amount_minor AS observed_amount_minor
FROM dq_expected_logical_keys AS e
JOIN dq_observed_logical_keys AS o
  ON o.verification_id = e.verification_id
 AND o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.logical_key = e.logical_key
WHERE e.verification_id = 'VERIFY-20261209-v2'
  AND e.expected_amount_minor IS NOT NULL
  AND (
      e.expected_amount_minor IS DISTINCT FROM o.amount_minor
      OR e.currency IS DISTINCT FROM o.currency
  );
~~~

For money, align **currency, minor unit, rounding, refund signs, and amount type**. Never add VND and USD together. A NULL source amount may mean unverified rather than 0; when authoritative expectations are absent, **never fabricate accuracy proof** by comparing two values computed from the same flawed source.

### 17.2. Control Totals by Currency and Scope

~~~sql
WITH expected_totals AS (
    SELECT
        tenant_id, source_system, business_date, currency,
        COUNT(*) AS expected_rows,
        COUNT(expected_amount_minor) AS amounts_available,
        SUM(expected_amount_minor::NUMERIC) AS total_minor
    FROM dq_expected_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    GROUP BY tenant_id, source_system, business_date, currency
),
observed_totals AS (
    SELECT
        tenant_id, source_system, business_date, currency,
        COUNT(*) AS observed_rows,
        COUNT(amount_minor) AS amounts_available,
        SUM(amount_minor::NUMERIC) AS total_minor
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
    GROUP BY tenant_id, source_system, business_date, currency
)
SELECT
    COALESCE(e.tenant_id, o.tenant_id) AS tenant_id,
    COALESCE(e.source_system, o.source_system) AS source_system,
    COALESCE(e.business_date, o.business_date) AS business_date,
    COALESCE(e.currency, o.currency) AS currency,
    e.expected_rows, o.observed_rows,
    e.total_minor AS expected_total_minor,
    o.total_minor AS observed_total_minor,
    CASE
        WHEN e.tenant_id IS NULL THEN 'UNEXPECTED_CURRENCY_GROUP'
        WHEN o.tenant_id IS NULL THEN 'MISSING_CURRENCY_GROUP'
        WHEN e.amounts_available <> e.expected_rows
          OR o.amounts_available <> o.observed_rows
            THEN 'UNKNOWN_AMOUNT'
        WHEN e.expected_rows <> o.observed_rows
            THEN 'COUNT_MISMATCH'
        WHEN e.total_minor IS DISTINCT FROM o.total_minor
            THEN 'CONTROL_TOTAL_MISMATCH'
        ELSE 'AGGREGATE_RECONCILED'
    END AS control_state
FROM expected_totals AS e
FULL OUTER JOIN observed_totals AS o
  ON o.tenant_id = e.tenant_id
 AND o.source_system = e.source_system
 AND o.business_date = e.business_date
 AND o.currency IS NOT DISTINCT FROM e.currency
ORDER BY tenant_id, source_system, business_date, currency;
~~~

**Never cite `AGGREGATE_RECONCILED` as keyset or accuracy proof.** Opposite errors of +100 and −100 cancel out in sums; per-key comparisons are still mandatory. When expected = 0 and both tables are empty, this query emits zero rows—use the **registry/manifest** to certify `COMPLETE_ZERO`.

### 17.3. Control Totals Must Be Independent

If expected sums are derived from **the backfilled output itself**, expected and observed match "perfectly" even when wrong. Anchor control totals to an **authoritative producer/ledger**, a sealed source snapshot, or an approved reconciliation system. On critical flows, also verify **operation uniqueness and external side effects**, not counts and sums alone.

## 18. Comparing Verifications Before and After a Rerun

### 18.1. Compare Strictly Under Identical Definitions

Claiming improvement requires identical **tenant/source/business period, logical grain, expected registry contract**, usability policy, or **re-scoring under the same policy**. When a new source snapshot introduces legitimate corrections, log a **baseline change** rather than pretending the pipeline either dropped or invented data.

If policy shifts from "WARN allowed" to "WARN blocked," usable coverage drops even with unchanged data. That is a **policy effect**, not necessarily a data regression.

### 18.2. Distinguish Newly Observed From Disappeared

~~~sql
WITH old_observed AS (
    SELECT tenant_id, source_system, business_date, logical_key
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v1'
),
new_observed AS (
    SELECT tenant_id, source_system, business_date, logical_key
    FROM dq_observed_logical_keys
    WHERE verification_id = 'VERIFY-20261209-v2'
),
newly_observed AS (
    SELECT * FROM new_observed
    EXCEPT
    SELECT * FROM old_observed
),
disappeared AS (
    SELECT * FROM old_observed
    EXCEPT
    SELECT * FROM new_observed
)
SELECT 'NEWLY_OBSERVED' AS change_type, * FROM newly_observed
UNION ALL
SELECT 'DISAPPEARED' AS change_type, * FROM disappeared
ORDER BY change_type, tenant_id, source_system,
         business_date, logical_key;
~~~

Seeing **300 newly observed and 0 disappeared** confirms count grew by 300, yet **does not prove** those 300 keys belong to the expected set—join against sealed expected keys. If previously observed keys disappeared, inspect corrections, suppression, re-keying, or overwrites; **never assume vanished rows mean "successful dedupe."**

### 18.3. Tracking State Transitions on the Same Expected Key

~~~sql
SELECT
    e.tenant_id, e.source_system, e.business_date,
    e.logical_key,
    old.decision_state AS previous_state,
    now.decision_state AS current_state,
    old.selected_business_revision AS previous_revision,
    now.selected_business_revision AS current_revision
FROM dq_expected_logical_keys AS e
LEFT JOIN dq_observed_logical_keys AS old
  ON old.verification_id = 'VERIFY-20261209-v1'
 AND old.tenant_id = e.tenant_id
 AND old.source_system = e.source_system
 AND old.business_date = e.business_date
 AND old.logical_key = e.logical_key
LEFT JOIN dq_observed_logical_keys AS now
  ON now.verification_id = 'VERIFY-20261209-v2'
 AND now.tenant_id = e.tenant_id
 AND now.source_system = e.source_system
 AND now.business_date = e.business_date
 AND now.logical_key = e.logical_key
WHERE e.verification_id = 'VERIFY-20261209-v2'
  AND (
      old.decision_state IS DISTINCT FROM now.decision_state
      OR old.selected_business_revision
         IS DISTINCT FROM now.selected_business_revision
  )
ORDER BY e.tenant_id, e.source_system,
         e.business_date, e.logical_key;
~~~

Transitions like `QUARANTINE → ACCEPT` demand **correction/revalidation evidence** in the new snapshot. `ACCEPT → REJECT` triggered by a new rule must be labeled **policy drift**. Missing `now` reveals a **disappeared** key needing investigation.

### 18.4. Never Retroactively Alter Deadline SLAs

A record accepted after backfill **does not prove** it was ready before deadline. Never pair `decision_state = 'ACCEPT'` from a later snapshot with an old timestamp to report `ON_TIME`. SLA reporting must inspect **decision/ready history or snapshots frozen at deadline**, backed by trusted event, ingest, and ready timestamps.

Example:

~~~text
deadline                 = 2026-12-10 08:00 +07:00
old_as_of                = 2026-12-10 08:00 +07:00
old_keyset_coverage      = 97%
old_usable_coverage      = 93%
new_as_of                = 2026-12-11 08:00 +07:00
new_keyset_coverage      = 100%
new_usable_coverage      = 98%
historical_SLA_at_08:00 = unchanged
~~~

## 19. Atomic and Idempotent Snapshot Publication

### 19.1. Never Publish Partially

If a backfill updates 10 partitions and crashes after partition 7, consumers see **7 new partitions + 3 old partitions** whenever writes mutate live tables directly. Safe protocol:

1. Write to a **new staging snapshot** `snapshot_v2` without touching the live pointer.
2. Seal input/output snapshots and run all source, file, keyset, usability, critical, and total checks.
3. Commit an **immutable** verification decision with evidence refs.
4. Only upon `VERIFIED_AND_RELEASE_ALLOWED`, **atomically** flip the live pointer or storage manifest.
5. Consumers bind to **one stable snapshot ID** per query rather than reading across mid-query pointer switches.
6. Retain `snapshot_v1` and old decisions per retention for rollback and audit.

### 19.2. DDL for Verification Decisions and Publication Pointers

~~~sql
CREATE TABLE dq_verification_decisions (
    verification_id TEXT PRIMARY KEY
        REFERENCES dq_verification_runs(verification_id),
    output_snapshot_id TEXT NOT NULL,
    verdict TEXT NOT NULL CHECK (
        verdict IN (
            'VERIFIED_AND_RELEASE_ALLOWED',
            'RELEASE_BLOCKED', 'INCOMPLETE', 'CHECK_ERROR'
        )
    ),
    evidence_manifest_ref TEXT NOT NULL,
    verified_at TIMESTAMPTZ NOT NULL,
    approved_by TEXT NOT NULL
);

CREATE TABLE dq_product_snapshot_pointers (
    asset_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    business_date DATE NOT NULL,
    output_snapshot_id TEXT NOT NULL,
    verification_id TEXT NOT NULL,
    pointer_version BIGINT NOT NULL CHECK (
        pointer_version >= 1
    ),
    published_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (asset_id, tenant_id, business_date)
);
~~~

### 19.3. Transactional Compare-and-Swap on Pointer

Suppose `pointer_version = 7` and the new verification passed approval:

~~~sql
BEGIN;

SELECT output_snapshot_id, pointer_version
FROM dq_product_snapshot_pointers
WHERE asset_id = 'PAYMENTS'
  AND tenant_id = 'A'
  AND business_date = DATE '2026-12-09'
FOR UPDATE;

UPDATE dq_product_snapshot_pointers AS p
SET
    output_snapshot_id = v.output_snapshot_id,
    verification_id = v.verification_id,
    pointer_version = p.pointer_version + 1,
    published_at = CURRENT_TIMESTAMP
FROM dq_verification_decisions AS v
WHERE p.asset_id = 'PAYMENTS'
  AND p.tenant_id = 'A'
  AND p.business_date = DATE '2026-12-09'
  AND p.pointer_version = 7
  AND v.verification_id = 'VERIFY-20261209-v2'
  AND v.verdict = 'VERIFIED_AND_RELEASE_ALLOWED'
RETURNING p.output_snapshot_id, p.verification_id,
          p.pointer_version;

COMMIT;
~~~

**0 rows updated does not mean success.** The pointer may have advanced, the verdict may disallow release, or the row may not exist. The publisher must roll back or re-read and check verification identity rather than inserting a pointer past the gate.

This demonstrates **local transactional compare-and-swap** only. Production must also enforce:

- `verification_id` matches the **exact asset, tenant, and date** of the pointer (abbreviated DDL omits full cross-table constraints).
- `output_snapshot_id` is an **immutable snapshot complete** across all files and partitions.
- `approved_by` holds authority, evidence manifests are verified, and no fresh suppression or security block arose pre-publish.
- Data lakes/object stores require **atomic manifest commits or native transactions**; PostgreSQL transactions do not govern external object storage.
- Publish request IDs, audit logs, and idempotent outboxes ensure retries after timeout inspect the pointer rather than emitting duplicate notifications or side effects.

### 19.4. Rerunning Twice Must Never Emit Two Business Effects

~~~text
First publish:
  snapshot pointer = snapshot_v2
  verification_id  = VERIFY-20261209-v2
Retry publish:
  pointer already targets snapshot_v2/verification_id
  => ALREADY_PUBLISHED
  => no second payment or email emitted
~~~

To notify downstream systems, use a **transactional outbox** keyed by stable event ID paired with idempotent consumers. Never treat a new `run_id` during replay as a new business operation.

## 20. Handling Crashes, Concurrent Writers, and Late Corrections

| Crash Point | Possible Surviving State | Recovery |
| --- | --- | --- |
| Before staging write | No new output. | Retry with stable source keys. |
| After 7/10 partitions | Partial staging. | Idempotent resume/rewrite; **do not publish**. |
| Post-staging, pre-verification | Candidate exists without proof. | Run verification on locked snapshot. |
| Post-verification PASS, pre-pointer switch | Validated candidate not yet live. | Retry CAS with identical `verification_id`. |
| Post-pointer switch, pre-HTTP response | New snapshot already live. | Return existing outcome; do not switch again. |
| Post-outbox send, pre-broker ACK | Message may redeliver. | Consumer deduplicates via stable key. |
| External payment timeout | Uncertain whether effect executed. | `UNKNOWN_EFFECT` + provider reconciliation. |

**Concurrent backfill writers:** each uses an isolated staging snapshot; leases/fencing or optimistic pointer versions prevent races. Losing writers keep audit records per retention. Never rely on unsynchronized local wall clocks to arbitrate exclusive ownership.

**Never overwrite newer revisions via stale backfills:** if current state holds `order O-1001 rev3`, replaying `rev1` retains event history without downgrading current state when revisions increase monotonically. Valid-time corrections require bitemporal rules rather than blind `MAX(ingested_at)`.

**Poison messages do not heal on retry:** sending `currency = '??'` 100 times still represents one invalid logical record. Bound technical retries with backoff, and route confirmed defects to owned quarantine/reject queues. Never open 100 quarantine cases or pretend 100 duplicate receipts fill 100 missing expected keys.

## 21. Java 17+: Scope-Level Keyset and Usability Verification

This Java code demonstrates **pure verification logic**. It ingests an expected source grid, expected key list, and projected observed rows from the **same verification snapshot**. It performs no database writes, API calls, backfill launches, or product publications.

Verifiable outcomes include:

- Missing manifest → `MISSING_MANIFEST`.
- `PENDING`/`CHECK_ERROR` manifest → never PASS.
- Expected count disagreeing with expected keyset → `INVALID_EXPECTATION`.
- Duplicate projected observed key → `DUPLICATE_OBSERVED` (never picks first blindly).
- Same key with differing fingerprints → `KEY_PAYLOAD_CONFLICT`.
- Scope or snapshot mismatch between expected and observed → blocked.
- Complete keyset still holding `QUARANTINE`/`REJECT`/`SUPPRESSED` → `RELEASE_BLOCKED_UNUSABLE`.
- Empty expected set with COMPLETE manifest and empty output → `COMPLETE_ZERO`.

### 21.1. Verification Model and Engine (Java 17+)

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class BatchCompletenessVerifier {
    private BatchCompletenessVerifier() {}

    public enum ManifestState {
        COMPLETE, PENDING, CHECK_ERROR, NOT_EXPECTED
    }

    public enum DecisionState {
        ACCEPT, WARN, REJECT, QUARANTINE,
        PENDING, CHECK_ERROR, SUPPRESSED
    }

    public enum Verdict {
        MISSING_MANIFEST,
        PENDING_SOURCE,
        CHECK_ERROR,
        CONTRACT_CONFLICT,
        INVALID_EXPECTATION,
        DUPLICATE_OBSERVED,
        KEY_PAYLOAD_CONFLICT,
        INVALID_CONTEXT,
        KEYSET_MISMATCH,
        INCOMPLETE_MEASUREMENT,
        RELEASE_BLOCKED_UNUSABLE,
        NOT_EXPECTED,
        COMPLETE_ZERO,
        VERIFIED_KEYS_AND_USABLE
    }

    // One source within a tenant and business period.
    public record Scope(
            String tenant,
            String source,
            LocalDate businessDate) {}

    // Null manifestState => required source lacks a manifest.
    // Null expectedCount => denominator cannot be verified.
    public record SourceSpec(
            Scope scope,
            boolean requiredForProduct,
            ManifestState manifestState,
            Long expectedCount,
            String sourceSnapshotId,
            boolean warnAllowedAsUsable) {}

    public record LogicalKey(Scope scope, String logicalId) {}

    // Projected logical data, not raw physical receipts.
    public record Observed(
            LogicalKey key,
            String sourceSnapshotId,
            DecisionState decision,
            String payloadFingerprint) {}

    public record ScopeReport(
            Scope scope,
            Verdict verdict,
            long expectedRows,
            long observedRows,
            long matchedRows,
            long missingRows,
            long extraRows,
            long usableRows,
            long unfinalizedRows,
            long duplicateObservedRows,
            long conflictingFingerprintRows,
            long snapshotMismatchRows) {
        // Never treat 0/0 as a completeness ratio.
        public BigDecimal keysetCoveragePct() {
            if (expectedRows == 0) return null;
            return BigDecimal.valueOf(matchedRows)
                    .multiply(BigDecimal.valueOf(100))
                    .divide(BigDecimal.valueOf(expectedRows),
                            2, RoundingMode.HALF_UP);
        }

        public BigDecimal usableCoveragePct() {
            if (expectedRows == 0) return null;
            return BigDecimal.valueOf(usableRows)
                    .multiply(BigDecimal.valueOf(100))
                    .divide(BigDecimal.valueOf(expectedRows),
                            2, RoundingMode.HALF_UP);
        }

        public boolean recordLevelReady() {
            return verdict == Verdict.VERIFIED_KEYS_AND_USABLE
                    || verdict == Verdict.COMPLETE_ZERO;
        }
    }

    public record VerificationResult(
            List<ScopeReport> scopeReports,
            Set<Scope> unexpectedObservedScopes,
            boolean allRequiredRecordScopesReady) {}

    private static boolean filled(String s) {
        return s != null && !s.isBlank();
    }

    private static void requireScope(Scope scope) {
        if (scope == null || !filled(scope.tenant())
                || !filled(scope.source())
                || scope.businessDate() == null) {
            throw new IllegalArgumentException(
                    "Missing tenant/source/business date");
        }
    }

    public static VerificationResult verify(
            List<SourceSpec> expectedSourceRegistry,
            List<LogicalKey> expectedKeys,
            List<Observed> projectedObservedRows) {

        Objects.requireNonNull(expectedSourceRegistry);
        Objects.requireNonNull(expectedKeys);
        Objects.requireNonNull(projectedObservedRows);
        if (expectedSourceRegistry.isEmpty()) {
            throw new IllegalArgumentException(
                    "Approved source registry cannot be empty");
        }

        Map<Scope, SourceSpec> byScope =
                new LinkedHashMap<>();
        boolean hasRequired = false;
        for (SourceSpec spec : expectedSourceRegistry) {
            if (spec == null) {
                throw new IllegalArgumentException("Null source spec");
            }
            requireScope(spec.scope());
            if (byScope.putIfAbsent(
                    spec.scope(), spec) != null) {
                throw new IllegalArgumentException(
                        "Duplicated source scope in registry");
            }
            hasRequired |= spec.requiredForProduct();
            if (spec.expectedCount() != null
                    && spec.expectedCount() < 0) {
                throw new IllegalArgumentException(
                        "Negative manifest expected count");
            }
        }
        if (!hasRequired) {
            throw new IllegalArgumentException(
                    "No required scope: validate registry/calendar");
        }

        Map<Scope, Set<String>> expectedByScope =
                new HashMap<>();
        Map<Scope, Integer> duplicateExpected =
                new HashMap<>();
        for (LogicalKey key : expectedKeys) {
            if (key == null) {
                throw new IllegalArgumentException(
                        "Null expected logical key");
            }
            requireScope(key.scope());
            if (!byScope.containsKey(key.scope())
                    || !filled(key.logicalId())) {
                throw new IllegalArgumentException(
                        "Unknown scope or invalid expected key");
            }
            Set<String> ids = expectedByScope
                    .computeIfAbsent(
                        key.scope(), s -> new HashSet<>());
            if (!ids.add(key.logicalId())) {
                duplicateExpected.merge(
                        key.scope(), 1, Integer::sum);
            }
        }

        Map<Scope, Map<String, Observed>> obsByScope =
                new HashMap<>();
        Map<Scope, Integer> duplicateObserved =
                new HashMap<>();
        Map<Scope, Integer> conflictingPayloads =
                new HashMap<>();
        Set<Scope> unexpectedScopes = new HashSet<>();
        for (Observed row : projectedObservedRows) {
            if (row == null || row.key() == null
                    || !filled(row.key().logicalId())) {
                throw new IllegalArgumentException(
                        "Invalid observed row identity");
            }
            requireScope(row.key().scope());
            Scope scope = row.key().scope();
            if (!byScope.containsKey(scope)) {
                unexpectedScopes.add(scope);
                continue;
            }
            Map<String, Observed> ids = obsByScope
                    .computeIfAbsent(
                        scope, s -> new HashMap<>());
            Observed previous = ids.putIfAbsent(
                    row.key().logicalId(), row);
            if (previous != null) {
                duplicateObserved.merge(
                        scope, 1, Integer::sum);
                if (!Objects.equals(
                        previous.payloadFingerprint(),
                        row.payloadFingerprint())) {
                    conflictingPayloads.merge(
                            scope, 1, Integer::sum);
                }
            }
        }

        List<ScopeReport> reports = new ArrayList<>();
        boolean allRequiredReady = unexpectedScopes.isEmpty();

        for (SourceSpec spec : expectedSourceRegistry) {
            Scope scope = spec.scope();
            Set<String> e = expectedByScope.getOrDefault(
                    scope, Set.of());
            Map<String, Observed> o = obsByScope.getOrDefault(
                    scope, Map.of());

            long matched = 0;
            long missing = 0;
            long usable = 0;
            long unfinalized = 0;
            long snapshotMismatch = 0;
            long extra = 0;

            for (String id : e) {
                Observed row = o.get(id);
                if (row == null) {
                    missing++;
                    continue;
                }
                matched++;
                if (row.decision() == DecisionState.ACCEPT
                        || (row.decision() == DecisionState.WARN
                            && spec.warnAllowedAsUsable())) {
                    usable++;
                }
            }
            for (Map.Entry<String, Observed> entry :
                    o.entrySet()) {
                if (!e.contains(entry.getKey())) extra++;
                Observed row = entry.getValue();
                if (row.decision() == DecisionState.PENDING
                        || row.decision() == DecisionState.CHECK_ERROR
                        || row.decision() == null) {
                    unfinalized++;
                }
                if (!Objects.equals(
                        row.sourceSnapshotId(),
                        spec.sourceSnapshotId())) {
                    snapshotMismatch++;
                }
            }

            long dup = duplicateObserved.getOrDefault(
                    scope, 0);
            long conflicts = conflictingPayloads.getOrDefault(
                    scope, 0);
            long expectedDup = duplicateExpected.getOrDefault(
                    scope, 0);

            Verdict verdict;
            if (spec.manifestState() == null) {
                verdict = Verdict.MISSING_MANIFEST;
            } else if (spec.manifestState()
                    == ManifestState.CHECK_ERROR) {
                verdict = Verdict.CHECK_ERROR;
            } else if (spec.manifestState()
                    == ManifestState.PENDING) {
                verdict = Verdict.PENDING_SOURCE;
            } else if (spec.manifestState()
                    == ManifestState.NOT_EXPECTED) {
                verdict = spec.requiredForProduct()
                        || !e.isEmpty() || !o.isEmpty()
                        ? Verdict.CONTRACT_CONFLICT
                        : Verdict.NOT_EXPECTED;
            } else if (spec.expectedCount() == null
                    || spec.expectedCount() != e.size()
                    || expectedDup > 0) {
                verdict = Verdict.INVALID_EXPECTATION;
            } else if (conflicts > 0) {
                verdict = Verdict.KEY_PAYLOAD_CONFLICT;
            } else if (dup > 0) {
                verdict = Verdict.DUPLICATE_OBSERVED;
            } else if (!filled(spec.sourceSnapshotId())
                    || snapshotMismatch > 0) {
                verdict = Verdict.INVALID_CONTEXT;
            } else if (missing > 0 || extra > 0) {
                verdict = Verdict.KEYSET_MISMATCH;
            } else if (unfinalized > 0) {
                verdict = Verdict.INCOMPLETE_MEASUREMENT;
            } else if (usable != e.size()) {
                verdict = Verdict.RELEASE_BLOCKED_UNUSABLE;
            } else if (e.isEmpty() && o.isEmpty()) {
                verdict = Verdict.COMPLETE_ZERO;
            } else {
                verdict = Verdict.VERIFIED_KEYS_AND_USABLE;
            }

            ScopeReport report = new ScopeReport(
                    scope, verdict, e.size(), o.size(),
                    matched, missing, extra, usable,
                    unfinalized, dup, conflicts,
                    snapshotMismatch);
            reports.add(report);
            if (spec.requiredForProduct()
                    && !report.recordLevelReady()) {
                allRequiredReady = false;
            }
        }

        return new VerificationResult(
                List.copyOf(reports),
                Set.copyOf(unexpectedScopes),
                allRequiredReady);
    }
}
~~~

### 21.2. Reading Outcomes and Boundaries

1. `expectedSourceRegistry` must come from an **approved source contract**. If the registry omits `BANK_SETTLEMENT`, Java cannot magically infer it belongs there.
2. `expectedKeys` must come from an authoritative snapshot. If key lists are unavailable and only `expectedCount` exists, **never fabricate synthetic keys** to make counts match; return **`PARTIAL_EVIDENCE`** at the integration tier.
3. `projectedObservedRows` should already reflect a stable **one-row-per-logical-key** snapshot. Java detects duplicate rows in that input list without arbitrarily picking a winner.
4. Conflicting fingerprints on the same key flag a conflict. `payloadFingerprint` assumes version-aligned canonicalization; production must also verify canonicalization version, source revision, and field semantics.
5. `allRequiredRecordScopesReady = TRUE` **proves only the checks inside this function**; it does not certify file lists, offset continuity, control totals/accuracy, permissions, absence of critical side effects, or publication pointer readiness.
6. `COMPLETE_ZERO` applies strictly when a COMPLETE manifest declares `expected_count = 0` with empty data—never merely missing data.
7. `NOT_EXPECTED` applies to optional scopes per calendar with zero expected/observed rows. An unregistered scope appearing in observed outputs populates `unexpectedObservedScopes`.
8. `SourceSpec.expectedCount` uses `Long` to distinguish **NULL unknown** from **explicit 0**; never default a primitive `long = 0` when manifests are absent.
9. Duplicate keys inside `expectedKeys` trigger `INVALID_EXPECTATION` rather than silently deduplicating and passing.
10. When raw receipts hold multiple revisions per key, build the projected snapshot **under the source revision policy** before calling the verifier; the function does not resolve which revision wins.
11. Never store raw PII or transaction payloads in `ScopeReport`. For concrete missing/extra key lists, use secured evidence refs.

### 21.3. Four-Key Usage Example

~~~java
// Place this method inside BatchCompletenessVerifier.
// LocalDate and List are already imported at top of file.
static void demonstration() {
Scope s = new Scope(
    "A", "BANK_SETTLEMENT", LocalDate.parse("2026-12-09"));

SourceSpec source = new SourceSpec(
    s, true, ManifestState.COMPLETE, 4L, "SNAP-A1", false);

List<LogicalKey> expected = List.of(
    new LogicalKey(s, "A"),
    new LogicalKey(s, "B"),
    new LogicalKey(s, "C"),
    new LogicalKey(s, "D")
);

List<Observed> observed = List.of(
    new Observed(new LogicalKey(s, "A"), "SNAP-A1",
        DecisionState.ACCEPT, "f1"),
    new Observed(new LogicalKey(s, "B"), "SNAP-A1",
        DecisionState.ACCEPT, "f2"),
    new Observed(new LogicalKey(s, "C"), "SNAP-A1",
        DecisionState.ACCEPT, "f3"),
    new Observed(new LogicalKey(s, "X"), "SNAP-A1",
        DecisionState.ACCEPT, "fx")
);

VerificationResult result = BatchCompletenessVerifier.verify(
    List.of(source), expected, observed);
ScopeReport report = result.scopeReports().get(0);

// report.expectedRows() = 4
// report.observedRows() = 4
// report.matchedRows() = 3
// report.missingRows() = 1
// report.extraRows() = 1
// report.keysetCoveragePct() = 75.00
// report.verdict() = KEYSET_MISMATCH
// result.allRequiredRecordScopesReady() = false
}
~~~

This is an **illustrative method**: place it directly inside `BatchCompletenessVerifier` from Section 21.1 so nested enums and records resolve cleanly. If invoking externally, qualify names such as `BatchCompletenessVerifier.Scope` or import nested types. Comments indicate **expected output**, not claims of live execution here.

### 21.4. Property-Based Invariants

For a given expected registry and policy:

\[
0\le\text{usable}\le\text{matched}\le\text{expected}
\]

\[
\text{expected}=\text{matched}+\text{missing}
\]

\[
\text{observed distinct}=\text{matched}+\text{extra}.
\]

These invariants hold over **distinct logical keys**. Whenever `duplicateObservedRows > 0`, fail projection checks rather than treating counts as uniqueness proof. When `expected = 0`, `keysetCoveragePct` returns `null` rather than dividing by zero.

Also test idempotency: **running the verifier twice over the same snapshot, registry, and policy must return identical verdicts and counts**. Any drift reveals mutable snapshots or unversioned inputs.

## 22. Operational Playbook When Verification Fails

### 22.1. Missing Keys After Backfill

Suppose 300 expected keys remain absent from observed projection:

1. Export authorized **missing-key evidence**, tagged with `verification_id` and authoritative source references.
2. Compare expected manifest, file list, and offsets against raw landing; classify into `NOT_EXTRACTED`, `EXTRACTED_NOT_STAGED`, `STAGED_NOT_CURATED`, `FILTERED_BY_RULE`, or `INVALID_IDENTITY`.
3. Check whether records collapsed across tenant/source namespaces, entity merges, `DISTINCT`, or wrong business dates.
4. If absent from raw landing, request the producer/connector to re-deliver **those exact keys or source partitions**.
5. If present in raw yet lost in transforms, fix the bug or schema mapping and **replay that exact scope** onto a new snapshot.
6. Confirm newly loaded keys neither **multiply logical events**, regress higher revisions, nor trigger duplicate side effects.
7. Re-run source, keyset, usability, total, and gate checks; save **before/after evidence**.

**Never insert synthetic dummy records to inflate completeness.** Legitimately deleted or re-identified entities follow approved eligibility/mapping rules—never fabricate source-less rows.

### 22.2. Extra Keys After Rerun

Investigate sequentially:

- Did records from another **business period** slip in via ingestion-time filtering?
- Did a legitimate new source arrive before registry registration?
- Did the producer emit a different correction revision?
- Did key canonicalization split **one identity into two keys**?
- Did deduplication use receipt IDs instead of logical event IDs?
- Does output still expose an **unswapped legacy partition**?

Never run `DELETE WHERE NOT IN expected` before gathering evidence; extras can represent **valid business transactions missing from a stale baseline**. Remediation may mean updating the registry, fixing partitioning, quarantining, or running an audited correction.

### 22.3. Counts Match While Checksums or Totals Diverge

| Check Level | Symptom | Investigation Path |
| --- | --- | --- |
| File byte checksum | Identical file ID, differing digest. | Copy/encoding/object version or mutable manifest. |
| Canonical row digest | Identical key, differing fingerprint. | Schema version, timezone, currency, numeric scale, NULL rules. |
| Per-currency total | Expected count holds while sum diverges. | Amount mapping, refund signs, rounding, duplicate side effects. |
| Business keyset | Equal missing and extra counts. | Wrong tenant/source/date, identity mapping mismatch. |
| Usable verdicts | Keyset passes while 200 rows blocked. | Quarantine, reject, `CHECK_ERROR`, suppression, critical gates. |

Preserve raw inputs and lineage, find **the earliest point where invariants break**, and never balance totals with arbitrary ± adjustments.

### 22.4. Reruns Lower Row Counts

Decreasing logical rows can reflect **better deduplication**, **lost source data**, **verified entity merges**, **filter/join bugs**, or **privacy suppression**. Never judge purely by the sign of count delta; diff key lists, revisions, mappings, and record verdicts.

### 22.5. Incident Closure Criteria

Close a missing-payment incident only once you have root cause, remediation, reconciled manifests/keys, usable records or approved exceptions, verified business totals and side effects, a gated candidate snapshot published (when authorized), downstream restatement notices, and full audit metadata (run, snapshot, versions, owner).

## 23. Post-Backfill Monitoring Dashboard

### 23.1. Metrics and Explicit Denominators

| Metric | Definition / Denominator | Meaning |
| --- | --- | --- |
| `required_source_count` | Required scopes from locked registry. | Keeps silent sources inside denominator. |
| `manifest_complete_count` | Scopes holding trusted `COMPLETE` manifests. | Source availability. |
| `missing_manifest_count` | Required scopes without manifests. | Silent sources. |
| `file_coverage_pct` | Verified required file IDs / required file IDs. | Detects missing files. |
| `offset_gap_count` | Missing ranges against source offset contract. | Streaming event-loss risk. |
| `physical_receipt_count` | Total receipts including retries. | Raw traffic, distinct from business events. |
| `distinct_logical_key_count` | Unique keys at exact grain/tenant/source/period. | Checks replay non-multiplication. |
| `exact_retry_receipt_count` | Receipts classified as exact retries. | Broker/producer redelivery volume. |
| `payload_conflict_count` | Event identities carrying conflicting payloads. | Idempotency contract violations. |
| `expected_key_count` | Key count from authoritative snapshot. | Completeness denominator. |
| `matched_key_count` | Expected IDs with observed representatives. | Keyset coverage numerator. |
| `missing_key_count` | \(|E\setminus O|\). | Events yet unseen. |
| `extra_key_count` | \(|O\setminus E|\). | Unexpected outputs. |
| `keyset_coverage_pct` | Matched / expected keys. | Logical identity completeness. |
| `usable_coverage_pct` | Matched allowed / expected keys. | Product-usable completeness. |
| `pending_count/check_error_count` | Undecided rows/checks. | Prevents turning unmeasured checks into PASS. |
| `quarantine_backlog_age_p95` | P95 age of open quarantine cases. | Data remediation SLA. |
| `control_total_delta_by_currency` | Observed − expected sums per currency. | Monetary reconciliation. |
| `revision_conflict_count` | Identical entity/revision with differing payloads. | Detects broken corrections. |
| `newly_observed_after_backfill` | Keys present only in new snapshot. | Backfill yield. |
| `disappeared_after_backfill` | Keys present in old snapshot absent in new. | Surfaces new data loss. |
| `release_blocked_count` | Products/partitions held by gates. | Operational impact. |
| `critical_duplicate_effect_count` | Business operations with confirmed duplicate side effects. | Critical incidents. |
| `historical_timeliness_breach_count` | Keys missing original historical deadline. | Preserves honest SLA history. |
| `verification_version_coverage` | Scopes verified under current policy/snapshot. | Avoids mixing grading standards. |

**Store numerator, denominator, and status together.** When `expected_count = 0` under `COMPLETE_ZERO`, rate is `NULL/N/A` with proof; when manifests are missing, rate may also be NULL yet **the status is completely different**.

### 23.2. Dimensional Breakdown

~~~text
verification_id / processing_run_id
tenant_id / source_system / business_date
source_snapshot_id / output_snapshot_id
entity_type / business_grain / key_namespace
manifest_state / source_contract_version
policy_version / transformation_version
record_decision_state / quarantine_reason
criticality / currency / payment_operation_type
first_seen_at / ready_at / verification_as_of
owner_team / incident_id / remediation_state
~~~

Never expose raw payloads, PII, or payment secrets on dashboards. Small cohorts carrying re-identification risk require display suppression, access controls, and opaque evidence references.

### 23.3. Signals Easily Misinterpreted

- `received_count` jumps after replay while `unique_key_count` stays flat: likely pure retries.
- `reject_rate` drops because the checker hit `CHECK_ERROR`: does not signal improved data.
- `keyset = 100%` while `usable = 98%`: unusable records still block strict products.
- `source_complete_count = 1/1` when the registry omitted a source: misconfigured denominator.
- Monetary totals match while per-key amounts diverge: errors cancel out.
- Snapshot v2 holds all keys yet reports stay wrong: serving pointer/view did not swap atomically.
- `on_time_rate` jumps post-backfill: historical SLA was wrongly recomputed from current state.

### 23.4. Thresholds and Escalation

| Risk | Illustrative Condition | Decision |
| --- | --- | --- |
| Missing manifest | Required bank lacks a manifest. | Block finalized release. |
| Missing critical key | One high-value payment absent despite tiny overall rate. | Severity-gated hold. |
| Unusable expected records | Quarantine/reject in a 100%-usable product. | `RELEASE_BLOCKED_UNUSABLE`. |
| Amount delta | Unreconciled gap against ledger/contract. | Escalate; never force totals to match. |
| Duplicate effect | Verified double-charge. | Critical incident. |
| Checker outage | Mandatory rule unmeasurable. | `CHECK_ERROR` / HOLD. |
| Late corrections | Arrived late yet valid and recovered. | New snapshot + restatement; old SLA unchanged. |

Thresholds require **owner sign-off** aligned to severity and business impact. Never let an aggregate score override a hard gate.

## 24. Privacy, Data Contracts, and Timeliness

### 24.1. Erasure and Suppression During Backfills

An old raw snapshot may retain an email address a user later requested erased. A technically successful replay must never reintroduce erased data into curated tables:

1. Check the current suppression/erasure registry **before processing and before publishing**.
2. Never promote a suppressed record to `ACCEPT` solely because its schema/format is valid.
3. Retain minimal tombstones/deny markers if needed to prevent reappearance under legal retention rules.
4. Reconcile downstream consumers, backups, quarantine zones, and access controls.
5. Record `SUPPRESSED` or an **owner-approved eligibility exclusion** instead of silently dropping from the denominator to hit KPI targets.

### 24.2. Contract Changes Between Runs

Source v1 sends `customer_id`; source v2 switches to `canonical_customer_id`. Backfilling v1 under v2 mappings without an approved converter can preserve row counts while corrupting every logical key. Persist:

~~~text
source_contract_version
canonicalization_version
business_key_definition_version
source_snapshot_id
transformation_version
DQ_rule_policy_version
expected_manifest_version
~~~

Across contract upgrades, execute **dual-runs/backtests** over identical inputs, reconcile mappings and versions, and report separately. Never subtract scores computed under incompatible definitions and claim data improved or regressed.

### 24.3. Event Time Differs From Processing Time

| Timestamp | Example | Purpose |
| --- | --- | --- |
| `event_occurred_at` | Payment happens Dec 09 23:59. | Assigns business period per contract. |
| `source_committed_at` | Ledger commits Dec 10 00:00. | Source commit/ordering. |
| `ingested_at` | Backfill reads Dec 11. | Tracks transport and reprocessing. |
| `ready_at` | Validated for use Dec 11 08:30. | Timeliness. |
| `verification_as_of` | Verified Dec 11 09:00. | Freezes audit evidence. |
| `publication_time` | v2 published Dec 11 09:10. | Audits release and restatements. |

A post-deadline correction improves current completeness without **erasing historical lateness**. Never default to `MAX(ingested_at)` as the "correct revision" during replay.

## 25. Post-Rerun / Backfill Decision Flow

~~~mermaid
flowchart TD
    A[Start rerun/backfill with new run ID] --> B[Lock expected registry and source snapshot]
    B --> C{All required source manifests present?}
    C -->|No| D[MISSING_MANIFEST or PENDING: do not publish]
    C -->|Yes| E[Write new staging snapshot idempotently]
    E --> F{File, partition, offset controls pass?}
    F -->|No| G[BLOCK: fix extraction/chunk]
    F -->|Yes| H[Compare expected and observed logical keys]
    H --> I{Missing, extra, duplicate, or conflict?}
    I -->|Yes| J[KEYSET_MISMATCH: evidence and remediation]
    I -->|No| K[Assess usability and six DQ dimensions]
    K --> L{Mandatory PENDING or CHECK_ERROR?}
    L -->|Yes| M[INCOMPLETE_MEASUREMENT: hold]
    L -->|No| N{Reject, quarantine, or critical gate?}
    N -->|Yes| O[RELEASE_BLOCKED: remediate records]
    N -->|No| P[Reconcile control totals]
    P --> Q{Snapshot, totals, usage rights valid?}
    Q -->|No| R[INVALID_CONTEXT or CONTROL_MISMATCH]
    Q -->|Yes| S[Verification PASS with immutable evidence]
    S --> T[Atomic pointer switch / manifest publish]
    T --> U[Audit old/new as-of and downstream restatements]
    J --> V[Versioned idempotent correction/replay]
    G --> V
    M --> V
    O --> V
    V --> E
~~~

**Every remediation path loops back into verification**, never flipping a manual `is_complete = TRUE` flag. Privacy/security blocks always supersede passing data rules.

## 26. Boundary Test Suite

Tests must assert **source evidence**, key counts, verdicts, release outcomes, and side effects—never just `job exit code = 0`.

| Case | Input / Scenario | Expected Result |
| --- | --- | --- |
| T01 | Expected 10,000, observed 9,700 unique, missing 300. | Keyset = 97%; not certified complete. |
| T02 | Backfill delivers exact 300 missing IDs. | Observed = 10,000; keyset = 100% if zero extras. |
| T03 | Backfill resends 300 receipts for existing IDs. | Logical keyset stays unchanged; missing stays 300. |
| T04 | Physical receipts = 10,270, logical unique = 10,000. | Track retries separately; never treat receipts as payments. |
| T05 | Keyset 100%, 50 QUARANTINE and 150 REJECT. | Usable = 98%; blocks product needing 100%. |
| T06 | Expected `{A,B,C,D}`, observed `{A,B,C,X}`. | Counts equal 4 yet missing D, extra X; 75% coverage. |
| T07 | Expected zero, COMPLETE manifest, empty output. | `COMPLETE_ZERO`; record rate N/A, no zero-divide. |
| T08 | No manifest, empty output. | `MISSING_MANIFEST`; never treat as `COMPLETE_ZERO`. |
| T09 | Required source absent from raw/input. | Expected grid still displays source and missing status. |
| T10 | Scheduled off-day source carries approved `NOT_EXPECTED`. | Never counted as missing required source. |
| T11 | Required source self-marks `NOT_EXPECTED` unapproved. | `CONTRACT_CONFLICT` / `INVALID_POLICY`. |
| T12 | Manifest COMPLETE `expected_count = 100`, expected keys = 99. | `INVALID_EXPECTATION`; never synthesize key. |
| T13 | Manifest lists count 100 without ID list. | `PARTIAL_EVIDENCE` / `COUNT_ONLY`; never claim verified keyset. |
| T14 | 3 files required; 2/3 arrive matching row totals by chance. | `MISSING_FILE`; release blocked. |
| T15 | Same file ID yet differing byte checksum. | `CONTENT_MISMATCH`; inspect source version. |
| T16 | Offset segments `[0,100)`, `[100,180)`, `[200,250)`. | `OFFSET_GAP` `[180,200)` under contiguous contract. |
| T17 | Empty offset range confirmed valid by manifest. | `COMPLETE_EMPTY_RANGE`; no lost-event assumption. |
| T18 | One required partition lacks any segment. | Caught via expected partition grid. |
| T19 | Log compaction creates valid offset gaps. | Honor source semantics rather than flagging every gap as loss. |
| T20 | Identical event ID/revision and canonical hash, two receipts. | Exact retry; one logical event. |
| T21 | Identical event ID/revision with differing hash. | `KEY_PAYLOAD_CONFLICT` / `QUARANTINE`; retain evidence. |
| T22 | Valid revision-2 correction for an entity. | Revalidate new version while retaining rev1 history. |
| T23 | Backfill rev1 arrives when current is rev3. | History retains rev1; current does not regress. |
| T24 | Two tenants share an event ID. | Namespace isolation; no cross-tenant false dedupe. |
| T25 | NULL event ID on multiple receipts. | `INVALID_IDENTITY` per receipt; never merge onto NULL key. |
| T26 | Source emits all 10,000 keys yet 1 key has wrong amount. | Keyset may be 100%; accuracy/control still fails. |
| T27 | Two amount errors +100 and −100 leave total unchanged. | Caught by per-key comparison rather than aggregate sum alone. |
| T28 | Currency flips VND to USD with identical numeric value. | Currency mismatch; never sum across currencies. |
| T29 | Expected amount NULL lacking authoritative source. | `UNKNOWN_AMOUNT`; never coerce NULL to 0. |
| T30 | Matching keys yet manifest and observed cite different source snapshots. | `INVALID_CONTEXT`; refuse to claim reconciled. |
| T31 | Source snapshot mutates under unchanged ID. | Provenance broken, non-reproducible; gate fails. |
| T32 | Manifest `PENDING` prior to watermark. | Unsealed; never declare source complete. |
| T33 | Manifest `CHECK_ERROR` due to checksum service outage. | `CHECK_ERROR`; never label as confirmed data FAIL. |
| T34 | Mandatory rule hits `CHECK_ERROR` while others PASS. | Official verification incomplete; never fail-open. |
| T35 | All observed rows ACCEPT while second required source vanished. | Product lacks full source completeness. |
| T36 | `WARN` disallowed for settlement. | Exclude `WARN` from usable count. |
| T37 | `WARN` permitted on exploratory dashboard. | Counts usable for that consumer while preserving warning. |
| T38 | Record `SUPPRESSED` for privacy; replayed from old raw. | Never restore PII; handle eligibility with approval. |
| T39 | 200 quarantined keys repaired and revalidated. | Usable rises by 200 while keyset may stay unchanged. |
| T40 | Reprocess identical snapshot/policy twice. | Identical verdicts and counts; zero multiplied side effects. |
| T41 | Two writers backfill the same partition concurrently. | Unique constraints, transactions, fencing prevent duplicate current rows. |
| T42 | Job crashes after staging 7/10 partitions. | Never publish a mixed snapshot. |
| T43 | Job crashes post-verification PASS, pre-pointer switch. | Retry publish using the same `verification_id`. |
| T44 | Pointer switch commits yet HTTP response times out. | `ALREADY_PUBLISHED`; emit no second event ID. |
| T45 | Outbox sends yet broker ACK drops. | Consumer inbox/idempotency blocks repeat execution. |
| T46 | Payment provider times out post-capture. | `UNKNOWN_EFFECT` / `RECONCILE`; do not mint new token. |
| T47 | Confirmed double-charge on 1/1,000,000. | Critical gate FAILS regardless of rosy counts/scores. |
| T48 | Output v2 drops a key present in v1. | `DISAPPEARED`; investigate before assuming dedupe. |
| T49 | Output v2 gains 300 keys outside expected snapshot. | Extra keys; never assume backfill completed cleanly. |
| T50 | Contract swaps business key definition while counts stay identical. | Not comparable / mapping version needed; approved rebaseline. |
| T51 | Next-day backfill pushes prior day's completeness to 100%. | Historical deadline timeliness stays unchanged. |
| T52 | Identical raw receipts after retry yield fewer logical keys. | Could be proper dedupe; inspect keysets rather than count delta alone. |
| T53 | Producer resends same broken key 100 times. | One quarantine case tracking attempts—not 100 defects. |
| T54 | Source emits two valid logical revisions while current holds one row. | Verify event history vs current grain separately. |
| T55 | Job exits 0 before versioned manifest commits. | Batch unready; do not finalize. |
| T56 | New policy alters `WARN` eligibility, shifting score. | Policy drift; re-score against common baseline. |
| T57 | Output contains a source absent from registry. | `UNREGISTERED_SCOPE`; never ignore. |
| T58 | Zero required sources due to empty broken registry. | `INVALID_EXPECTATION` / `CONFIG_ERROR`; never auto-pass. |
| T59 | Quarantine flipped to `ACCEPT` lacking revalidation evidence. | Release blocked. |
| T60 | Snapshot v2 PASSES yet new suppression arises pre-publish. | Security gate prevails; block unauthorized release. |

### 26.1. Minimum Concurrency and Crash Tests

**Scenario 1 — Two writers, same logical keys**

~~~text
W1: builds candidate v2 / keys A..Z, unpublished
W2: builds candidate v3 / same expected snapshot
W1: verify PASS, pointer_version=7
W2: verify PASS, pointer_version=7
W1: CAS live pointer 7 -> 8, succeeds
W2: CAS expecting version 7 -> 0 rows
EXPECTED:
  zero mixed v2/v3 partitions
  W2 must re-read/compare pointer; never overwrite blindly
~~~

**Scenario 2 — Crash after partial staging**

~~~text
staging expected partitions = p1..p10
worker writes p1..p7 then crashes
EXPECTED:
  output snapshot unsealed
  verification does not PASS
  live pointer stays on prior snapshot
  resume/backfill creates zero logical duplicates
~~~

**Scenario 3 — Post-publish replay**

~~~text
snapshot_v2 published and outbox sent event ID X
broker redelivers X after timeout
EXPECTED:
  consumer inbox recognizes X
  zero duplicate payment/email/aggregate effects
  audit appends retry attempt if tracked
~~~

**Scenario 4 — Missing source despite "pretty" counts**

~~~text
expected sources = ORDER_API + BANK_SETTLEMENT
ORDER_API sends 10,000 valid receipts plus 500 retries
BANK_SETTLEMENT lacks manifest
EXPECTED:
  MISSING_MANIFEST for BANK_SETTLEMENT
  no final settlement release
  ORDER_API counts never offset missing source
~~~

**Scenario 5 — Equal count, different keys**

~~~text
expected keys = A,B,C,D
observed keys = A,B,C,X
EXPECTED:
  missing D; extra X; keyset coverage 75%
  blocked despite expected_count=observed_count=4
~~~

### 26.2. Property Checks for Automated Testing

When manifest/keysets are sound and logical keys are unique:

\[
|E|=|E\cap O|+|E\setminus O|;
\qquad
|O|=|E\cap O|+|O\setminus E|.
\]

\[
0\le \operatorname{usable}\le\operatorname{matched}\le|E|.
\]

Every data quality test suite should jointly assert:

- Identity: zero multiplied logical keys or operation effects.
- Completeness: zero dropped expected keys or required sources.
- Correctness: per-key fingerprints, amounts, and relationships match contract.
- Timeliness: deadline SLAs are never altered by post-backfill state.
- Consistency: snapshots/versions never mix; pointers switch atomically.
- Privacy: suppressions hold across both replay and serving.

## 27. Practice Exercises

### Scenario A — 97% Keyset to 100%, Still Blocked From Publish

Asset `payment_settlement_daily` has **10,000 payment IDs** confirmed by the bank manifest. Run 1 receives 9,850 physical receipts, including 150 exact retries. Validation yields 9,300 usable ACCEPT/WARN, 250 QUARANTINE, and 150 REJECT. Backfill delivers 300 missing IDs and 120 exact retries; 200 of 250 quarantine cases are fixed and revalidated to ACCEPT.

**Tasks:**

1. Compute initial and post-backfill observed logical ID counts.
2. Compute keyset coverage and usable coverage at both points.
3. How many records remain unusable post-backfill?
4. If the report requires 100% usable expected payments, can it publish?
5. Why can post-backfill physical receipts not serve as the completeness denominator?
6. If the remaining 50 quarantine rows are repaired while 150 REJECT stay unchanged, what is the new usable coverage?
7. If all records eventually pass, does yesterday's "ready before 08:00" SLA automatically become PASS?

### Scenario B — Totally Absent Source vs Explicit Empty

On Dec 09, Tenant A requires `ORDER_API` and `BANK_SETTLEMENT`. `ORDER_API` sends 5,000 orders; `BANK_SETTLEMENT` produces zero data rows.

**Tasks:**

1. Describe two situations where "zero rows" in `BANK_SETTLEMENT` mean completely different things.
2. Design at least five manifest fields distinguishing them.
3. Sketch a SQL `LEFT JOIN` starting from the required source registry to expose missing sources.
4. If the bank sends a `COMPLETE` manifest with `expected_count = 0` and empty output, how should keyset coverage display?
5. If manifest is `CHECK_ERROR`, may you record 0 errors?
6. When the bank file arrives on Dec 11, what metadata preserves the distinction between current completeness and historical timeliness?

### Scenario C — Equal Counts Yet Wrong Keys and Amounts

Authoritative source:

~~~text
Key A: 100000 VND
Key B: 200000 VND
Key C: 300000 VND
Key D: 400000 VND
~~~

Post-rerun output:

~~~text
Key A: 100000 VND
Key B: 200000 VND
Key C: 350000 VND
Key X: 350000 VND
~~~

**Tasks:**

1. Calculate expected, observed, matched, missing, and extra counts.
2. Calculate keyset coverage. Why is count = 4 insufficient?
3. Calculate expected and observed total amounts. Since they match, does that prove accuracy?
4. Name two checks beyond aggregate totals that expose the errors.
5. If X is a valid correction omitted from the expected source snapshot, what is the proper procedure?
6. If raw inputs hold a duplicate receipt for B, may B emit two logical rows to "make up for" missing D?

### Scenario D — Rerun, Crash, and Outbox

A 10-partition backfill writes only 7 partitions to staging before crashing. A recovery job finishes, passes verification, and crashes right after switching the pointer; the publisher had also emitted notifications prior to receiving an ACK.

**Tasks:**

1. Why must the 7/10 staging snapshot never publish?
2. Minimum preconditions to mark a snapshot `SEALED` / `VERIFIED`?
3. Explain pointer CAS using `pointer_version` to resolve concurrent publisher races.
4. If the pointer-update HTTP response was lost, how do you confirm publication succeeded?
5. Why can an outbox still deliver duplicate notifications?
6. If a consumer invokes an external payment service, what key is needed beyond the outbox event ID?
7. List three crash/retry tests and their expected business outcomes.

### Scenario E — Design an End-to-End Verification Pipeline

You manage customer, order, and payment data across multiple tenants, sources, and business periods, with weekly backfills, source revision corrections, PII data, and financial reports carrying critical gates.

**Tasks:**

1. Propose minimal schemas for registry, manifests, expected keys, observed projections, and verification decisions.
2. Pick grains/PKs for event history, customer current state, and payment operations.
3. Define rules for `COMPLETE_ZERO`, `MISSING_MANIFEST`, `KEYSET_MISMATCH`, and `RELEASE_BLOCKED_UNUSABLE`.
4. Write one SQL query catching missing expected keys and one catching extra keys.
5. Define how to compare monetary control totals per currency and per key.
6. Propose 10 dashboard metrics with explicit denominators.
7. Design atomic snapshot publication and a rollback strategy.
8. Describe handling erasure/suppression rights when backfilling from old backups.
9. List at least eight test cases covering missing sources, explicit zeros, equal counts/wrong keys, late corrections, duplicate side effects, and checker outages.

## 28. Answer Hints and Verification Notes

### Answer A — Keyset, Usability, and SLA

1. Initially `9,850 - 150 = 9,700` logical IDs; post-backfill **10,000**.
2. Before: keyset \(9{,}700/10{,}000=\mathbf{97\%}\); usable \(9{,}300/10{,}000=\mathbf{93\%}\). After: keyset \(10{,}000/10{,}000=\mathbf{100\%}\); usable \(9{,}800/10{,}000=\mathbf{98\%}\).
3. Remaining unusable: **200** (**50 QUARANTINE + 150 REJECT**).
4. **No.** Product demands 100% usable; return `RELEASE_BLOCKED_UNUSABLE` alongside evidence on remaining keys.
5. Physical receipts include **150 + 120 retries**; treating receipts as business transactions inflates completeness and risks double-counting revenue.
6. Repairing just the 50 quarantined items gives usable = **9,850/10,000 = 98.5%**, while 150 REJECT stay unusable.
7. **No.** The new snapshot is more complete, yet **original deadline SLA** stays anchored to the deadline snapshot; late backfills do not become on-time retroactively.

### Answer B — Missing Manifest vs Empty Batch

1. Either the source genuinely had **zero settlements** and sent manifest `COMPLETE, expected_count = 0`; or the source **failed to deliver**, leaving no manifest and unknown record presence.
2. Fields: `tenant/source`, `business_date`, `source_snapshot_id`, `manifest_state`, `expected_key_count`, `watermark`, `file_list`, and `control_checksum`.
3. `required_source_scopes s LEFT JOIN source_manifests m` on verification/tenant/source/business_date; `m IS NULL ⇒ MISSING_MANIFEST`.
4. Display **`COMPLETE_ZERO`**, expected = 0, observed = 0, `keyset_rate = NULL/N/A`, equality verified; **never** divide `0/0`.
5. **No.** `CHECK_ERROR` indicates a measurement failure, never confirmation of zero data defects.
6. Persist event/processing/ready timestamps, deadline, old and new snapshot/as-of timestamps, source manifest ID, and verification version; late backfills never alter historical lateness.

### Answer C — Equal Counts and Totals Masking Errors

1. Expected = 4; observed = 4; matched = **3** (A/B/C); missing = **1** (D); extra = **1** (X).
2. Keyset coverage \(3/4=\mathbf{75\%}\). Count = 4 alone misses both D and X.
3. Expected \(100{,}000+200{,}000+300{,}000+400{,}000=\mathbf{1{,}000{,}000\ VND}\); observed \(100{,}000+200{,}000+350{,}000+350{,}000=\mathbf{1{,}000{,}000\ VND}\). Sums **match**, yet C is off by +50,000 and X replaced D; **does not** prove accuracy.
4. Compare **expected vs observed keysets**, compare **amount/currency per matched key**, and where available compare **trusted source fingerprints**.
5. X requires an evidence-backed mapping/correction/source revision updating the authoritative snapshot and opening a **new verification** rather than silently patching v1 expectations.
6. **No.** A duplicate raw receipt for B remains one logical event B; duplicating B never compensates for missing expected key D.

### Answer D — Atomic Publication and Retries

1. A 7/10 snapshot lacks completeness against its manifest; publishing creates **mixed versions** and missing source slices.
2. Complete manifests/registry, all partitions/files/offsets, reconciled expected/observed keysets, usable statuses, control totals, critical/privacy gates cleared, immutable evidence, and versions.
3. Read `pointer_version` and execute `UPDATE ... WHERE pointer_version = expected` inside a transaction; confirm **1 row updated** before committing.
4. Inspect the active pointer: if `snapshot_id`/`verification_id` match and the decision is approved → `ALREADY_PUBLISHED`.
5. Publishers can send cleanly and crash before persisting delivered/ACK, so outbox replays **redeliver**. Consumer inboxes keyed on stable event ID prevent duplicate local effects.
6. Require a **business operation idempotency key** at the provider/ledger—not just the outbox message ID. Provider timeouts resolve to `UNKNOWN_EFFECT` plus reconciliation, never minting new tokens.
7. Tests: partial staging crash (unpublished), pointer CAS race (one winner, loser rechecks), outbox redelivery (single consumer effect), provider timeout (no double charge).

### Answer E — Complete Verification System

1. Expected source registry by tenant/source/period, manifest state/count/snapshot, expected keys, projected observed rows, and decision records (`verification_id`, `policy_version`, `evidence_ref`, `verdict`, `approved_by`).
2. Event history on `(tenant, source, event_id, revision)`; customer current on `(tenant, canonical_customer_id)` after controlled matching; payment operations on `(tenant, operation_type, operation_id)`.
3. `COMPLETE_ZERO` requires `COMPLETE` manifest with `expected = 0` and empty output; `MISSING_MANIFEST` marks required sources lacking manifests; `KEYSET_MISMATCH` catches missing/extra keys; `RELEASE_BLOCKED_UNUSABLE` catches complete keysets containing unusable records.
4. `expected LEFT JOIN observed WHERE observed.key IS NULL` finds missing; `observed LEFT JOIN expected WHERE expected.key IS NULL` finds extras, joining on **full tenant/source/period/logical_key**.
5. Compare `amount_minor` and `currency` per key; aggregate sums **per currency/scope** while verifying independent manifests without omitting NULLs, extras, or duplicates.
6. Metrics: required source count, complete manifest count, missing manifest count, missing key count, extra keys, matched/expected coverage, usable/expected coverage, quarantine count, check-error count, critical side-effect violations, per-currency control delta, and publish-blocked count—always recording **denominator and timestamp**.
7. Stage immutable snapshot, verify fully, record decisions/evidence, perform **atomic pointer swap**, and retain old snapshots/audits for controlled rollback.
8. Enforce current erasure/suppression lists prior to replay and publish; never resurrect PII from backups; track tombstones/lineage and notify downstream appropriately.
9. Test cases: missing source manifest; explicit empty source; equal count/different keys; source snapshot mismatch; duplicate retry; new correction revision; stale backfill; checker outage; external double-charge; partial staging crash; pointer CAS race; privacy suppression.

## 29. Pre-Closure Checklist for Backfilled Batches

### Expected Sources and Identities

- [ ] Maintained a versioned **expected source registry** by tenant, source, and business period.
- [ ] Every required source has a manifest or surfaces as `MISSING_MANIFEST`; `NOT_EXPECTED` holds calendar approval.
- [ ] `expected_count` and expected logical keys derive from an **independent/authoritative source**.
- [ ] Separated grains for event history, current entities, and payment operations.
- [ ] Locked source snapshot/as-of, source contract, canonicalization, and policy versions.
- [ ] Confirmed all files, partitions, and offset ranges per manifest with valid checksums and sizes.

### Data Content

- [ ] Checked **missing and extra keys**, not just row counts.
- [ ] Caught duplicate logical IDs and payload conflicts at the exact grain.
- [ ] Prevented stale backfill events from overwriting higher current revisions.
- [ ] Reconciled business control totals **per currency** and per key against trusted sources.
- [ ] Retained evidence for `REJECT`/`QUARANTINE`/`PENDING`/`CHECK_ERROR`/`SUPPRESSED` without dropping them arbitrarily from denominators.
- [ ] Separated `keyset coverage` from `usable coverage`, keeping critical gates independent of composite scores.
- [ ] Never turned unknown source/checker statuses into PASS or "0 errors."

### Idempotency and Publication

- [ ] Reruns preserve **logical event/operation identities** rather than turning `processing_run_id` into business keys.
- [ ] Inboxes, current tables, quarantine, decisions, and outboxes enforce unique/idempotent constraints and transactional conflict checks.
- [ ] Candidate staging snapshot is **complete and immutable** prior to verification.
- [ ] Verification decision committed by owner/approver with evidence and policy versions.
- [ ] Live pointer switches **atomically**; consumers read one consistent snapshot.
- [ ] Retrying publishers, consumers, or providers emits zero duplicate financial or email side effects.
- [ ] Supported controlled rollback, reconciliation, and incident workflows.

### Monitoring and Data Governance

- [ ] Dashboards retain numerators, denominators, and statuses across source, keyset, and usable dimensions.
- [ ] Before/after comparisons align on identical baselines and flag policy or source-snapshot drift.
- [ ] Original deadline/as-of markers stay intact; late backfills never polish historical SLA numbers.
- [ ] Erasure/suppression rules run pre-replay and pre-publish; audit logs protect PII.
- [ ] Clear owners and SLAs cover missing sources, unmatched keys, quarantine, check errors, and critical violations.

## Key Takeaways

- **A technically successful rerun/backfill does not prove batch completeness.** You need **independent expected expectations** and finalized manifests for every required source.
- **Source completeness**, **logical keyset completeness**, **usable record completeness**, and **deadline timeliness** are four distinct measures; report each separately rather than blending into one percentage.
- **Matching row counts do not prove completeness**: missing and extra records cancel out. Compare sets by `tenant/source/period/key`, plus revisions, fingerprints, and per-currency totals.
- **Raw retries never increase logical completeness**, valid corrections need proper revisions, and replays must never multiply side effects. Conflicts and `CHECK_ERROR` must never fail-open.
- **`COMPLETE_ZERO` differs from `MISSING_MANIFEST`**; zero counts are valid only when the source confirms an empty window. `NO_DATA`/`PENDING`/`CHECK_ERROR` never equal PASS or 0% defects.
- **100% keyset coverage can still be blocked from release** if expected records sit in `REJECT`/`QUARANTINE`/`SUPPRESSED`, or if critical, security, or control-total gates fail.
- **Keep staging and snapshots immutable, and publish atomically** post-verification; partial writes and pointer races must stay hidden from downstream consumers.
- **Late backfills can restore completeness on a new snapshot without altering original deadline timeliness.** Keep before/after reports and restatement audits intact.
- Across `DATA_QUALITY`, verifying completeness works alongside **validity, accuracy, consistency, uniqueness, and timeliness**, anchored on SQL/Java checks, authoritative sources, versioned evidence, recovery workflows, and explicit release gates.
