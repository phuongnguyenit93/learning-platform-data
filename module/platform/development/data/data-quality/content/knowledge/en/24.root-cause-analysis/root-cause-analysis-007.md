# Reconstructing Fault Conditions Using Saved Data and Versions

A settlement dashboard shows **900,000 VND**, while the source transactions for the same batch total only **700,000 VND**. In the logs, the job reports `SUCCESS`, there are zero malformed records, and the consumer already received the report. The next day, re-running the pipeline on current data outputs 700,000 VND. Did the bug vanish on its own, or does today's rerun environment no longer match the conditions under which the failure happened?

Root cause analysis (*RCA*) requires more than reading stack traces or re-running the latest code. You must **reconstruct the exact conditions**: *source dataset, delivery order or attempt set, processing code version, quality rules, reference snapshots, configuration, timestamps, and storage state* at the time of failure. Then use **controlled counterfactual experiments** to separate a plausible hypothesis from an evidence-backed root cause.

The lesson **"Reconstructing Fault Conditions Using Saved Data and Versions"** belongs to the **Root Cause Analysis** chapter of the **DATA_QUALITY** module. The module evaluates **completeness, validity, accuracy, consistency, uniqueness, and timeliness** through profiling, rules/metrics, anomaly detection, error-record isolation, pipeline monitoring, and controls implemented in **SQL/Java**, rather than mere format validation.

> **Principle:** *A successful replay* does not prove the bug was reproduced. An RCA conclusion is trustworthy only when you verify **the input evidence comes from the exact same snapshot**, **dependency versions are pinned**, **the symptom reproduces accurately**, and **a single controlled variable change** makes the symptom appear or disappear. Never mutate production data or re-trigger external side effects in production to test hypotheses.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **symptom**, **trigger**, **contributing factor**, **root cause**, **data impact**, and **remediation**.
2. Construct an **incident evidence bundle** containing source snapshots, raw payloads/manifests, hashes, code artifacts, rule/schema/reference versions, configuration, environment settings, timestamps, and lineage.
3. Distinguish **exact replay**, **re-evaluation**, **counterfactual reproduction**, and approved **restatement**.
4. Restore reference data by both **event time** and **knowledge/snapshot time** (*bitemporal reasoning*) to avoid evaluating a past incident against a "current reference."
5. Verify grain and invariants across **delivery attempts → raw unique → join cardinality → decision → fact → publication**.
6. Reconstruct a **fan-out incident caused by SCD reference overlap**, isolating it from a competing hypothesis of "broker retry duplication."
7. Use PostgreSQL 15+ to build fixtures, replay joins, measure misattributed keys/amounts, detect SCD overlaps, and run 2×2 controlled comparisons.
8. Write Java 17 code to simulate deterministic replay with payload conflict checks, effective reference resolution, and independent assertions.
9. Validate **causal hypotheses** by changing one variable while holding all others constant and evaluating falsification outcomes.
10. Design an RCA runbook, post-incident regression suite, sensitive data access controls, fix/replay plan, and auditable report.

## 2. One Fault and Four Distinct Questions

| Question | Example with Transaction Batch | Evidence Type |
|---|---|---|
| **What is the symptom?** | Consumer received 900,000 instead of 700,000 | Publication, ledger reconciliation |
| **What directly produced the symptom?** | Two M02 events joined into two rows each | Join cardinality by event key |
| **Why did safeguards fail to block it?** | Transform version did not enforce 1-to-1; sink only had a surrogate key | Code artifact, DB schema, rule config |
| **What condition triggered it?** | Reference snapshot v2 held two overlapping active rows for M02 | Immutable reference snapshot, valid-time ranges |

A **symptom** is not a **cause**. "Inflated total amount" is the symptom. "Two M02 rows were multiplied" is the failure mechanism. "Reference overlap + join lacking a cardinality gate + sink lacking per-event uniqueness enforcement" is the causal chain of fault conditions. "The broker had two retries" is simply a **competing hypothesis** to test.

### 2.1. Distinguishing Root Causes from Contributing Conditions

In this example, we can establish:

- **Trigger data:** the reference snapshot contained two overlapping active versions for M02.
- **Processing defect:** transformation executed a 1-to-many `JOIN` while implicitly assuming 1-to-1.
- **Control gap:** missing quality rule `effective_matches=1`, missing unique business key on the output table, and missing reconciled amount gate prior to publication.
- **Observed effect:** events E203 and E205 appeared twice; total amount increased by 200,000.
- **Ruled out under pinned conditions:** two delivery retries with matching event IDs and hashes had already been deduplicated prior to the reference join.

A rigorous RCA avoids vague attributions like "dirty data" or "human error" without identifying **where divergence originated and verifiable controls to block it**.

## 3. Case Study: Batch B42 Inflated Total Amount

Assume the pipeline `ORDER_API → raw → deduplicated staging → merchant SCD lookup → settlement fact → Finance`. The defective publication recorded:

```text
incident_id           = RCA-20261210-42
tenant                = T1
source_system         = ORDER_API
batch_id              = B42
source_snapshot_id    = source-B42-v1
source_manifest       = CLOSED, VERIFIED
expected_unique       = 6
expected_vnd_minor    = 700000
delivery_attempts     = 8
code_artifact         = build-unsafe-1
schema_version        = order-event-v1
rule_version          = dq-settlement-v1
reference_snapshot    = merchant-ref-v2
execution_run_id      = run-20261210-1100
event_window_utc      = [2026-12-10 10:00,10:10)
published_vnd_minor   = 900000
published_rows        = 8
```

`expected_vnd_minor` is an **independently verified source oracle** in the fixture. In production systems, reconcile against a verified manifest, ledger, or another authoritative source; never use the output of the pipeline under investigation as "expected."

### 3.1. Six Source Events

All amounts are **integer VND minor units** within the same `(T1, ORDER_API, event_id)` namespace:

| Event ID | Merchant | Event Time UTC | Amount VND | Reference Usage |
|---|---|---|---:|---|
| E201 | M01 | 10:01 | 100,000 | One merchant reference row |
| E202 | M01 | 10:02 | 200,000 | One row |
| **E203** | **M02** | **10:03** | **50,000** | Reference v2 has two active rows |
| E204 | M03 | 10:04 | 120,000 | One row |
| **E205** | **M02** | **10:05** | **150,000** | Reference v2 has two active rows |
| E206 | M01 | 10:06 | 80,000 | One row |
| **Total 6 unique** | | | **700,000** | |

Beyond the first six deliveries, the source re-sent **E201 and E205** once each with **the exact same event ID and payload fingerprint**, yielding **eight delivery attempts**. Those retries represent **at-least-once delivery**, not new business transactions.

\[
100000+200000+50000+120000+150000+80000
=700000.
\]

### 3.2. Two Merchant Reference Snapshots

| Snapshot | Merchant | Row ID | Effective Interval UTC |
|---|---|---|---|
| **merchant-ref-v1** | M01 | R01 | `[2026-01-01,+∞)` |
| merchant-ref-v1 | M02 | R02 | `[2026-01-01,+∞)` |
| merchant-ref-v1 | M03 | R03 | `[2026-01-01,+∞)` |
| **merchant-ref-v2** | M01 | R11 | `[2026-01-01,+∞)` |
| merchant-ref-v2 | **M02** | **R12** | `[2026-01-01,+∞)` |
| merchant-ref-v2 | **M02** | **R13** | `[2026-12-01,+∞)` |
| merchant-ref-v2 | M03 | R14 | `[2026-01-01,+∞)` |

For an `event_at` on 2026-12-10, **both R12 and R13 are effective**, so `M02` produces **two matches**. This fixture simulates an SCD overlap bug; it does not imply any real merchant has this state.

### 3.3. Two Code Builds with Different Behavior

- `build-unsafe-1`: deduplicates raw deliveries by ID/hash, then runs a reference `JOIN` on merchant and event time, **without checking match count**, appending each joined row to the sink with a surrogate PK.
- `build-safe-2`: verifies **every unique event has strictly one enabled reference match** before publishing; if any event has 0 or ≥2 matches, it **BLOCKS the entire batch**, logs affected keys/reasons to an investigation area, and **creates no new publication**.

**Do not misunderstand:** safe code does not silently "fix" two reference rows into one via `LIMIT 1`; it **detects and halts** so the owner can resolve the reference root cause.

## 4. Expected Reproduction Outcomes and Hand-Check Figures

With `build-unsafe-1 + merchant-ref-v2`:

| Event | Source Count | Reference Matches | Sink Rows | Contributed Amount |
|---|---:|---:|---:|---:|
| E201 | 1 | 1 | 1 | 100,000 |
| E202 | 1 | 1 | 1 | 200,000 |
| **E203** | 1 | **2** | **2** | **100,000** |
| E204 | 1 | 1 | 1 | 120,000 |
| **E205** | 1 | **2** | **2** | **300,000** |
| E206 | 1 | 1 | 1 | 80,000 |
| **Total** | **6** | | **8** | **900,000** |

\[
\text{extra rows}=8-6=2;
\quad
\text{extra VND}=50000+150000=200000.
\]

The source had eight delivery attempts **and** the sink has eight rows, yet that is **pure numerical coincidence**: the sink's eight rows came from the **reference join**, not retries. To prove this, test removing retries while keeping reference v2. Using only the **six first deliveries**, sink output stays **8 rows, 900,000 VND**.

### 4.1. First Invariants

```text
source attempts          = 8
unique event IDs         = 6
duplicate retry attempts = 2
payload conflict IDs     = 0
manifest unique          = 6
source amount            = 700000 VND
reference matches M02    = 2 per event
unsafe joined rows       = 8
unsafe joined amount     = 900000 VND
sink distinct event IDs  = 6
sink duplicated IDs      = {E203,E205}
```

**Never compare only `COUNT(*)`.** If the sink holds six rows yet E203 is missing and E999 appeared, row counts still match; you must verify **key sets, key multiplicity, per-key amount/currency**, source→decision→fact lineage, and publication revisions.

## 5. What Evidence Tiers Does "Reconstruction" Include?

| Tier | What Can Be Asserted | What Cannot Yet Be Asserted |
|---|---|---|
| **L0 – Symptom confirmed** | Discrepancy 900,000 vs 700,000, timestamp, and scope exist | Root cause |
| **L1 – Evidence preserved** | Raw/reference/code/config/logs stored with cryptographic hashes | Reproducibility |
| **L2 – Reproduced** | Running pinned snapshots/versions reproduces the exact discrepancy | Unique causal mechanism |
| **L3 – Controlled isolation** | Toggling one variable makes the defect appear/disappear as predicted | No competing hypotheses remain |
| **L4 – Causal explanation** | Join fan-out mechanism, affected keys, and control gaps established | Fixed thoroughly across all environments |
| **L5 – Fix/regression verified** | Safe code/constraints/gates block the defect; verified via replay | All historical data restated properly |
| **L6 – Impact/remediation closed** | Affected consumers, revisions, corrections, and approvals reconciled | — |

**One replay reproducing the same wrong number** shows reproducibility, but does not yet establish **necessary and sufficient conditions**. Conversely, a replay that **fails** to reproduce the bug while using today's reference **does not refute** an incident that occurred against an older snapshot.

### 5.1. Distinguishing Exact Replay from Counterfactual

- **Exact replay:** holds source snapshot, code artifact, rules, reference snapshot, configuration, clock/progress semantics, and sink behavior identical; expects matching canonical output.
- **Counterfactual replay:** deliberately alters **one variable**—for instance keeping source and code fixed while swapping reference v2→v1—to test a hypothesis.
- **Re-evaluation:** uses newer rules or references to determine outcomes under current policy; must never be presented as "actual historical behavior."
- **Recovery replay:** re-feeds source after a crash to test durability/idempotency; may intentionally produce no additional side effects.
- **Restatement:** issues a new revision superseding a published output **only after authorization and consumer impact review**.

Every run must record **mode, evidence pointers, immutable input hashes, policy/build versions, output hash, comparison result, and approval**. Never share a `run_id` between exact replay and a new policy evaluation.

## 6. Evidence Bundle: What Must Be Preserved?

A minimal manifest (illustrative fixture, no secrets):

```yaml
incident_id: RCA-20261210-42
evidence_bundle_version: rca-bundle-v1
data_owner: settlement-domain
source:
  system: ORDER_API
  tenant: T1
  snapshot_id: source-B42-v1
  window_start_utc: 2026-12-10T10:00:00Z
  window_end_utc: 2026-12-10T10:10:00Z
  manifest_closed: true
  manifest_verified: true
  expected_unique_events: 6
  expected_amount_minor:
    currency: VND
    value: 700000
  raw_object_uri: restricted://evidence/B42/raw
  raw_sha256: RECORDED_FROM_ACTUAL_BYTES
  raw_encoding: UTF-8
  identity_contract: tenant+source+event_id
  delivery_attempts: 8
  source_partition_offsets: recorded-separately
execution:
  code_commit: pinned-commit-sha
  build_artifact_digest: pinned-container-digest
  transform_version: build-unsafe-1
  schema_version: order-event-v1
  validation_rule_version: dq-settlement-v1
  config_bundle_digest: pinned-config-digest
  feature_flags_snapshot_id: flags-incident-v1
  reference_snapshot_id: merchant-ref-v2
  db_schema_migration: migration-42
  db_isolation_policy: recorded
  runtime_jdk: recorded
  time_zone: UTC
  tzdb_version: recorded
  clock_and_watermark_snapshot: recorded
output:
  publication_id: settlement-B42-r1
  published_row_count: 8
  published_amount_minor: 900000
  publication_digest: RECORDED_FROM_ACTUAL_BYTES
  consumer_ack_and_access: recorded-separately
retention:
  storage_class: immutable-restricted
  approval_reference: incident-owner-approval
  evidence_custodian: designated-data-steward
```

**Placeholders are not valid hashes.** In a real investigation, store **actual SHA-256 digests** computed over the collected bytes and re-verified on retrieval, along with the algorithm, byte span, and immutable storage location. **Never embed passwords, tokens, or PII inside the manifest**; use restricted references and separate access controls for raw data.

### 6.1. Evidence Source Checklist

| Layer | Evidence to Pin | Why It Matters |
|---|---|---|
| **Source** | Raw bytes, schema, manifest, expected counts/keys, partitions/offsets | Prevents confusing today's data with incident-time data |
| **Identity/dedup** | Tenant/source/event ID, attempts, hashes, retry policy | Separates delivery duplicates from output fan-out |
| **Transform** | Commit, build digest, dependency locks, feature flags, SQL view definitions | "Same branch" does not guarantee identical executable code |
| **Rules** | Rule version, thresholds, null/rounding policies | Rule changes yield different decisions |
| **Reference** | Snapshot ID, valid-time rows, ingest/knowledge version | SCD validity evolves over time |
| **Clock/progress** | Event time, processing time, watermark, time zone, schedule cutoff | Prevents shifting late/expiry classifications |
| **Database** | Schema, constraints, indexes, isolation, transaction boundaries | Joins, uniqueness, and partial writes behave differently |
| **Publication** | Output row keys/amounts, revisions, outbox and consumer ACKs | Distinguishes calculated results from what consumers saw |
| **Runtime** | DB engine version, JDK, locale, encoding, deterministic seeds | Avoids environment-dependent divergence |
| **Audit** | Captured-at, actor, change log, hash verification log | Proves evidence has not been tampered with |

### 6.2. Negative Evidence Matters Too

If a test confirms **zero payload conflicts**, record the query, row count, and inspected snapshot. Without that, post-incident reviewers see only "not a duplicate" without seeing **why**. If a source manifest lacks an expected key list, never invent missing event IDs; document the evidence limitation.

## 7. Preserving Chain of Custody and Access Controls

Data used for RCA may include transactions, addresses, personal identifiers, or secrets. You must specify:

1. Who acts as **custodian**, who is authorized to inspect raw/PII data, and retention duration.
2. Where the byte stream was captured, when, and under which transaction or snapshot.
3. **Actual hash** and algorithm for each artifact, recorded alongside the hash manifest.
4. How **immutability** is enforced: object lock / read-only buckets, access logs, versioning.
5. **Masked/synthetic** copies for general engineering investigation, with hash-mapping proofs managed separately.
6. **Redaction** rules that preserve key ordering and formatting required for reproduction, noting any constraints if affected.
7. Procedures for **revoking access, purging on retention expiry**, and preventing leaks into chat or logs.
8. Clear separation between **restricted forensic copies** and **sanitized/aggregated fixtures** shareable with developers.

**Never copy an entire production database onto an unprotected laptop** to reproduce a bug. Never run SQL that writes live facts or outbox events in production during investigation. The rule is **isolated sandbox, least privilege, no external publication**, verifying destination bindings before every replay.

### 7.1. Hashes Do Not Replace Source Truth

SHA-256 verifies byte integrity between two copies under proper handling; **it does not prove the source supplied complete data** or valid business values. A JSON payload carrying `amount=900000` can hash cleanly while remaining business-incorrect. Always maintain an independent manifest, ledger, or key count.

## 8. Capturing Exact Snapshots and Versions, Not Just Filenames

"Grab the December 10 dataset" is far too vague. A dataset can change via retroactive updates, CDC corrections, or late arrivals. Pin all of:

```text
source_snapshot_id      (immutable raw set)
source_manifest_version (expected population)
reference_snapshot_id   (merchant SCD contents)
schema_version          (parser and semantic meaning)
rule_version            (validation decisions)
build_digest            (actual executable)
config/flags_digest     (feature toggles)
runtime/DB version      (execution semantics)
clock/progress capture  (time-dependent decisions)
output_revision         (what consumer saw)
```

### 8.1. Reference Data Has Two Time Axes

An SCD reference has at least two temporal dimensions:

- **Valid time:** the business interval over which the row applies, e.g., `[2026-12-01,+∞)`.
- **Knowledge/transaction time:** when the system learned of or published the new row, e.g., snapshot `merchant-ref-v2`.

If record R13 carries `valid_from=2026-12-01` yet **was only added on 12/10 at 10:55**, then replaying a run from 12/10 at 10:30 using reference v1 means R13 **did not exist in that run's knowledge snapshot**, even though its valid time covers 12/01 onward. Therefore:

\[
\text{effective reference row}
=\text{exists in pinned knowledge snapshot}
\land
valid\_from\le event\_at<valid\_to.
\]

Filtering solely on `event_at` and `valid_from` without pinning snapshot/version fails to reconstruct historical execution conditions.

### 8.2. Half-Open Effective Intervals

\[
[valid\_from,valid\_to)
\]

An event falling exactly on `valid_to` **does not match** the expired row. `NULL valid_to` denotes no upper bound. If intervals for the same merchant overlap, the join can generate **`n` rows per event**; never apply `LIMIT 1` just to restore the sum, as that hides the underlying defect.

## 9. Restoring Ordering and Clocks for Time-Dependent Faults

Not every fault stems from SCD overlaps. Other incidents may require pinning:

- **Event time** and source timezone/precision.
- **Arrival/processing time**, wall clock, and clock synchronization.
- **Watermark** immediately prior to first decision, plus window/grace policies.
- **Broker offsets/partitions**, batch ordering, and retry attempts.
- **Source CDC version/LSN** when current state depends on version order.
- **Scheduler calendar**, holiday/maintenance overrides, and business cutoffs.
- **Lock contention, transaction isolation, and concurrent workers**.
- **Random seeds** if sampling, ML, or anomaly thresholds involve randomness.

For example, replaying an event originally within the grace period using **today's watermark** turns `LATE_WITHIN_GRACE` into `TOO_LATE`—which is **re-evaluation**, not exact replay. Replaying CDC v11 arriving after v12 must follow the authoritative source sequence rather than wall-clock arrival.

### 9.1. You Cannot "Pin" a Mutable Dependency with Notes Alone

If an external dependency only exposes "latest" state with no snapshot, version, or ETag, **exact replay may be impossible**. Report `NOT_REPRODUCIBLE_MISSING_DEPENDENCY_SNAPSHOT`, preserve all available evidence, and state the scope limitation explicitly; never synthesize fake production-like data and label it an exact reproduction.

## 10. Building an Independent Test Oracle

In B42, the oracle can be verified independently from the **source manifest** and unique source events:

```text
expected unique keys:
E201 E202 E203 E204 E205 E206

expected amount by key (VND minor):
E201 100000
E202 200000
E203  50000
E204 120000
E205 150000
E206  80000

expected unique total = 700000
expected source retries = 2 identical deliveries
expected reference cardinality under v1:
  every key=1
expected cardinality under v2:
  E203=2, E205=2, other keys=1
```

**Never derive expected data from the output of the suspected pipeline**; if the pipeline produced 900,000 and the oracle relies on the same join logic, the test will falsely PASS. Have the source owner or a Finance reviewer sign off on key/amount oracles and keep the snapshot immutable.

### 10.1. Row-Count Invariants Alone Are Insufficient

\[
|\operatorname{unique\_source\_keys}|=6,
\quad
|\operatorname{sink\_rows}|=8.
\]

The discrepancy is obvious, yet you must trace back to individual events:

\[
\operatorname{sink\_multiplicity}(E203)=2,
\quad
\operatorname{sink\_multiplicity}(E205)=2.
\]

And the per-key amount differential:

\[
\sum_{k}
\left(\operatorname{sink\_amount}(k)-
\operatorname{source\_amount}(k)\right)
=200000.
\]

If source/sink span multiple currencies, **never sum directly across currencies**. Reconcile by `(tenant, source, event_id, currency)` and convert only under a versioned FX contract.

## 11. Rebuilding an Isolated Sandbox

Checklist before running SQL replay:

1. Provision an authorized **disposable PostgreSQL database/schema**; verify the connection string does not target production.
2. Record `incident_id`, `source_snapshot`, `code_digest`, rule/reference versions, DB migration, and operator.
3. Load **hash-verified raw data**, source manifest, and pinned reference snapshots.
4. Restore the **schema, indexes, and constraints** active at incident time; a unique constraint added post-incident could mask the original bug.
5. Apply **timezone/locale/runtime configs** from evidence; substitute fixed `as_of` timestamps instead of `NOW()`.
6. Disable **external side effects**: emails, payouts, live broker publishing, webhooks, and CDC offset ACKs.
7. Run exact replay once and **capture output before applying any fix**.
8. Compare output against incident publication digest, keys, and amounts; classify as `EXACT_PARITY / PARTIAL / NOT_REPRODUCED`.
9. Run **counterfactuals in a separate sandbox or against unchanged immutable inputs**, never overwriting original snapshots.
10. Collect evidence and tear down or archive the sandbox per retention rules without deleting the incident archive.

**Dangerous mistake:** patching reference v2 in place inside the reproduction table, leaving yourself unable to prove why the original run doubled amounts. Instead of overwriting, create a new snapshot ID for v1 or a corrected v2.

## 12. PostgreSQL 15+: Creating Investigation Fixture Tables

The SQL below runs in an **isolated test schema/database**. It creates only `dq_rca_*` objects in test and never drops or modifies production tables. Execution order: DDL → seed manifest/raw/reference → source preflight → unsafe replay → assertions → controlled comparison.

### 12.1. Storing the Manifest with Independent Verification Totals

```sql
CREATE TABLE dq_rca_manifest (
    source_snapshot_id TEXT PRIMARY KEY,
    incident_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    expected_unique BIGINT NOT NULL,
    expected_amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    manifest_closed BOOLEAN NOT NULL,
    manifest_verified BOOLEAN NOT NULL,
    window_start TIMESTAMPTZ NOT NULL,
    window_end TIMESTAMPTZ NOT NULL,
    CHECK (expected_unique>=0),
    CHECK (expected_amount_minor>=0),
    CHECK (window_end>window_start)
);
```

### 12.2. Eight Delivery Attempts (Without Deduplicating on Raw Ingest)

```sql
CREATE TABLE dq_rca_delivery (
    source_snapshot_id TEXT NOT NULL
      REFERENCES dq_rca_manifest(source_snapshot_id),
    delivery_id TEXT NOT NULL,
    source_offset BIGINT NOT NULL,
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    event_at TIMESTAMPTZ NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL,
    payload_fingerprint TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (source_snapshot_id,delivery_id),
    UNIQUE (source_snapshot_id,source_offset),
    CHECK (amount_minor>=0),
    CHECK (BTRIM(event_id)<>''),
    CHECK (BTRIM(payload_fingerprint)<>'')
);
```

The fixture models one tenant/source; production must use an identity namespace such as **`(tenant_id, source_system, event_id)`** or equivalent contract. `payload_fingerprint='h-E201'` here is only a **test label**, not a cryptographic hash of raw bytes; production requires SHA-256 validation over immutable raw bytes.

### 12.3. Valid-Time Reference Snapshots

```sql
CREATE TABLE dq_rca_merchant_ref (
    reference_snapshot_id TEXT NOT NULL,
    reference_row_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    merchant_id TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_to TIMESTAMPTZ,
    enabled BOOLEAN NOT NULL,
    PRIMARY KEY (
      reference_snapshot_id,reference_row_id
    ),
    CHECK (
      valid_to IS NULL
      OR valid_to>valid_from
    )
);
```

The PK prevents duplicate `reference_row_id` within a snapshot, yet **does not prohibit overlapping valid-time intervals** for the same merchant. That vulnerability is modeled intentionally; production should add an exclusion constraint or release check while still validating join cardinality.

### 12.4. Append-Only Observed Sink Exposing Fan-Out

```sql
CREATE TABLE dq_rca_observed_sink (
    sink_row_id BIGINT GENERATED ALWAYS
       AS IDENTITY PRIMARY KEY,
    run_id TEXT NOT NULL,
    source_snapshot_id TEXT NOT NULL,
    reference_snapshot_id TEXT NOT NULL,
    transform_version TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    reference_row_id TEXT NOT NULL,
    amount_minor NUMERIC(20,0) NOT NULL,
    currency_code TEXT NOT NULL
);
```

**A surrogate PK lets E203/E205 appear twice**, matching the reproduction target. Production sink schemas may differ; if production enforces a PK on `event_id`, the same overlap might surface as a **unique constraint violation / transaction failure** instead of inflated totals. Always **pin actual DB schema/migrations** rather than assuming every sink multiplies totals.

## 13. SQL: Seeding Saved Data and Versions

### 13.1. Manifest B42

```sql
INSERT INTO dq_rca_manifest VALUES (
    'source-B42-v1','RCA-20261210-42',
    'T1','ORDER_API',6,700000,'VND',
    TRUE,TRUE,
    '2026-12-10T10:00:00Z',
    '2026-12-10T10:10:00Z'
);
```

### 13.2. Six Initial Deliveries and Two Retries

```sql
INSERT INTO dq_rca_delivery (
    source_snapshot_id,delivery_id,source_offset,
    tenant_id,event_id,merchant_id,event_at,
    amount_minor,currency_code,payload_fingerprint,
    received_at
) VALUES
('source-B42-v1','D01',101,'T1','E201','M01',
 '2026-12-10T10:01:00Z',100000,'VND','h-E201',
 '2026-12-10T10:01:03Z'),
('source-B42-v1','D02',102,'T1','E202','M01',
 '2026-12-10T10:02:00Z',200000,'VND','h-E202',
 '2026-12-10T10:02:03Z'),
('source-B42-v1','D03',103,'T1','E203','M02',
 '2026-12-10T10:03:00Z', 50000,'VND','h-E203',
 '2026-12-10T10:03:02Z'),
('source-B42-v1','D04',104,'T1','E204','M03',
 '2026-12-10T10:04:00Z',120000,'VND','h-E204',
 '2026-12-10T10:04:02Z'),
('source-B42-v1','D05',105,'T1','E205','M02',
 '2026-12-10T10:05:00Z',150000,'VND','h-E205',
 '2026-12-10T10:05:01Z'),
('source-B42-v1','D06',106,'T1','E206','M01',
 '2026-12-10T10:06:00Z', 80000,'VND','h-E206',
 '2026-12-10T10:06:03Z'),
-- Valid at-least-once retries: same ID/meaning/hash
('source-B42-v1','D07',107,'T1','E201','M01',
 '2026-12-10T10:01:00Z',100000,'VND','h-E201',
 '2026-12-10T10:31:00Z'),
('source-B42-v1','D08',108,'T1','E205','M02',
 '2026-12-10T10:05:00Z',150000,'VND','h-E205',
 '2026-12-10T10:32:00Z');
```

### 13.3. Two Immutable Reference Snapshots

```sql
INSERT INTO dq_rca_merchant_ref (
    reference_snapshot_id,reference_row_id,
    tenant_id,merchant_id,valid_from,valid_to,enabled
) VALUES
('merchant-ref-v1','R01','T1','M01',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v1','R02','T1','M02',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v1','R03','T1','M03',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v2','R11','T1','M01',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v2','R12','T1','M02',
 '2026-01-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v2','R13','T1','M02',
 '2026-12-01T00:00:00Z',NULL,TRUE),
('merchant-ref-v2','R14','T1','M03',
 '2026-01-01T00:00:00Z',NULL,TRUE);
```

**Do not edit R12 to set `valid_to=2026-12-01` directly inside the v2 snapshot used for reproduction.** That belongs in a **separate approved correction candidate** after the RCA, otherwise you destroy evidence proving the incident.

## 14. SQL: Source Preflight and Eliminating the Retry Hypothesis

### 14.1. Verify Attempts, Uniques, Conflicts, and Total Amount

```sql
WITH per_event AS (
  SELECT
    source_snapshot_id,tenant_id,event_id,
    COUNT(*) AS attempts,
    COUNT(DISTINCT payload_fingerprint)
      AS hash_versions,
    COUNT(DISTINCT (
      merchant_id,event_at,amount_minor,currency_code
    )) AS typed_versions,
    MIN(amount_minor) AS amount_minor
  FROM dq_rca_delivery
  WHERE source_snapshot_id='source-B42-v1'
  GROUP BY source_snapshot_id,tenant_id,event_id
),
counts AS (
  SELECT
    COUNT(*)::BIGINT AS unique_events,
    COALESCE(SUM(attempts),0)::BIGINT AS attempts,
    COALESCE(SUM(attempts-1),0)::BIGINT AS retries,
    COUNT(*) FILTER (
      WHERE hash_versions>1 OR typed_versions>1
    )::BIGINT AS conflict_ids,
    COALESCE(SUM(amount_minor),0) AS unique_amount
  FROM per_event
)
SELECT
    m.expected_unique,m.expected_amount_minor,
    c.unique_events,c.attempts,c.retries,
    c.conflict_ids,c.unique_amount,
    CASE
      WHEN m.manifest_closed IS DISTINCT FROM TRUE
        OR m.manifest_verified IS DISTINCT FROM TRUE
        THEN 'UNKNOWN_MANIFEST'
      WHEN c.conflict_ids>0
        THEN 'BLOCK_PAYLOAD_CONFLICT'
      WHEN c.unique_events<>m.expected_unique
        OR c.unique_amount<>m.expected_amount_minor
        THEN 'BLOCK_SOURCE_RECONCILIATION'
      ELSE 'PASS_SOURCE'
    END AS source_gate
FROM dq_rca_manifest m
CROSS JOIN counts c
WHERE m.source_snapshot_id='source-B42-v1';
```

Expected output:

```text
expected_unique = 6   unique_events = 6
attempts = 8          retries = 2
conflict_ids = 0      unique_amount = 700000
source_gate = PASS_SOURCE
```

**SQL note:** `COUNT(DISTINCT (merchant_id,event_at,amount_minor,currency_code))` counts distinct composite rows, detecting conflicting typed payloads even if a placeholder hash label did not change. Production must compare actual raw bytes/hashes, schemas, tenants, and correction semantics. If IDs or hashes conflict, **BLOCK before `DISTINCT ON`**; never silently pick the last attempt.

### 14.2. Selecting Unique Events After Preflight

```sql
WITH first_unique AS (
  SELECT DISTINCT ON (
    source_snapshot_id,tenant_id,event_id
  )
    source_snapshot_id,tenant_id,event_id,
    merchant_id,event_at,amount_minor,currency_code,
    payload_fingerprint
  FROM dq_rca_delivery
  WHERE source_snapshot_id='source-B42-v1'
  ORDER BY
    source_snapshot_id,tenant_id,event_id,
    received_at,source_offset,delivery_id
)
SELECT *
FROM first_unique
ORDER BY event_id;
```

Run this query **only after** the preflight gate reports zero conflicts within the same pinned DB snapshot; checking the gate in a separate transaction while new deliveries arrive can introduce race conditions. The fixture uses an immutable snapshot so it is stable; production requires strict transaction isolation contracts.

## 15. SQL: Confirming Reference Overlap Before Transform

### 15.1. Counting Effective Matches per Event

```sql
WITH first_unique AS (
    SELECT DISTINCT ON (
      source_snapshot_id,tenant_id,event_id
    )
      source_snapshot_id,tenant_id,event_id,
      merchant_id,event_at
    FROM dq_rca_delivery
    WHERE source_snapshot_id='source-B42-v1'
    ORDER BY source_snapshot_id,tenant_id,event_id,
             received_at,source_offset,delivery_id
)
SELECT
    s.event_id,s.merchant_id,
    r.reference_matches,
    r.enabled_matches,
    CASE
      WHEN r.reference_matches=0
        THEN 'REF_MISSING'
      WHEN r.reference_matches>1
        THEN 'REF_AMBIGUOUS_OVERLAP'
      WHEN r.enabled_matches<>1
        THEN 'REF_DISABLED'
      ELSE 'REF_OK'
    END AS reference_gate
FROM first_unique s
CROSS JOIN LATERAL (
    SELECT
      COUNT(*) AS reference_matches,
      COUNT(*) FILTER (WHERE enabled) AS enabled_matches
    FROM dq_rca_merchant_ref x
    WHERE x.reference_snapshot_id='merchant-ref-v2'
      AND x.tenant_id=s.tenant_id
      AND x.merchant_id=s.merchant_id
      AND s.event_at>=x.valid_from
      AND (
          x.valid_to IS NULL
          OR s.event_at<x.valid_to
      )
) r
ORDER BY s.event_id;
```

Expect `E203, E205 → reference_matches=2, REF_AMBIGUOUS_OVERLAP`, and the remaining four keys `=1, REF_OK`. **Count matches before joining into output** so missing records are not silently dropped and ambiguous ones are not quietly multiplied.

### 15.2. Finding Overlapping Time-Interval Pairs

```sql
SELECT
  a.reference_snapshot_id,
  a.tenant_id,a.merchant_id,
  a.reference_row_id AS row_a,
  b.reference_row_id AS row_b,
  a.valid_from AS a_from,a.valid_to AS a_to,
  b.valid_from AS b_from,b.valid_to AS b_to
FROM dq_rca_merchant_ref a
JOIN dq_rca_merchant_ref b
  ON a.reference_snapshot_id=b.reference_snapshot_id
 AND a.tenant_id=b.tenant_id
 AND a.merchant_id=b.merchant_id
 AND a.reference_row_id<b.reference_row_id
WHERE a.valid_from<
      COALESCE(b.valid_to,'infinity'::TIMESTAMPTZ)
  AND b.valid_from<
      COALESCE(a.valid_to,'infinity'::TIMESTAMPTZ)
ORDER BY a.reference_snapshot_id,a.merchant_id;
```

Expect **one pair**: `merchant-ref-v2, M02, R12/R13`, and zero pairs in `merchant-ref-v1`. This query locates **snapshot-wide overlaps**, not solely overlaps at event time; combine it with the effective-matches query to determine **affected event keys**.

## 16. SQL: Re-Running the Unsafe Build and Observing the Symptom

Execute the snippet below **strictly inside a test sandbox**. It replicates `build-unsafe-1`: raw inputs are deduplicated, yet reference join omits cardinality verification and appends to a sink with a surrogate PK.

```sql
BEGIN;

WITH first_unique AS (
    SELECT DISTINCT ON (
      source_snapshot_id,tenant_id,event_id
    )
      source_snapshot_id,tenant_id,event_id,
      merchant_id,event_at,amount_minor,currency_code
    FROM dq_rca_delivery
    WHERE source_snapshot_id='source-B42-v1'
    ORDER BY source_snapshot_id,tenant_id,event_id,
             received_at,source_offset,delivery_id
)
INSERT INTO dq_rca_observed_sink (
    run_id,source_snapshot_id,reference_snapshot_id,
    transform_version,tenant_id,event_id,
    reference_row_id,amount_minor,currency_code
)
SELECT
    'repro-unsafe-v2','source-B42-v1',
    'merchant-ref-v2','build-unsafe-1',
    s.tenant_id,s.event_id,r.reference_row_id,
    s.amount_minor,s.currency_code
FROM first_unique s
JOIN dq_rca_merchant_ref r
  ON r.reference_snapshot_id='merchant-ref-v2'
 AND r.tenant_id=s.tenant_id
 AND r.merchant_id=s.merchant_id
 AND r.enabled=TRUE
 AND s.event_at>=r.valid_from
 AND (
     r.valid_to IS NULL
     OR s.event_at<r.valid_to
 );

COMMIT;
```

**Never run the same `run_id` twice and mistake the inflated count for the original symptom**: appending twice multiplies rows from the replay itself. Exact replay requires a **fresh sandbox/sink namespace** or pinned idempotency semantics. Keep a single insert under `repro-unsafe-v2` in this demo.

### 16.1. Confirming the Symptom via SQL

```sql
SELECT
    COUNT(*) AS sink_rows,
    COUNT(DISTINCT event_id) AS sink_unique_events,
    SUM(amount_minor) AS published_minor
FROM dq_rca_observed_sink
WHERE run_id='repro-unsafe-v2'
  AND currency_code='VND';
```

Expect `8 rows, 6 unique events, 900000 VND`. This verifies **symptom parity**. Production additionally requires checking **canonical output key+amount multiset hashes**, publication ID/revision, schema, flags, partitions, and transaction effects; matching row counts and sums are necessary but not sufficient.

### 16.2. Measuring Multiplicity per Event

```sql
SELECT
    event_id,
    COUNT(*) AS sink_multiplicity,
    ARRAY_AGG(reference_row_id
              ORDER BY reference_row_id) AS matched_refs,
    SUM(amount_minor) AS contributed_vnd_minor
FROM dq_rca_observed_sink
WHERE run_id='repro-unsafe-v2'
GROUP BY event_id
HAVING COUNT(*)<>1
ORDER BY event_id;
```

Expected output:

```text
E203 | 2 | {R12,R13} | 100000
E205 | 2 | {R12,R13} | 300000
```

Retried E201 does **not** have `sink_multiplicity=2`; if duplication stemmed from retries rather than the reference join, the duplicated event IDs would differ. Never inspect only the total of 8 and guess the cause.

## 17. SQL: Key-Level and Amount Reconciliation, Not Just Totals

Compare the **unique source oracle** against the produced sink to pinpoint affected keys:

```sql
WITH oracle AS (
    SELECT DISTINCT ON (
      source_snapshot_id,tenant_id,event_id
    )
      tenant_id,event_id,
      amount_minor,currency_code
    FROM dq_rca_delivery
    WHERE source_snapshot_id='source-B42-v1'
    ORDER BY source_snapshot_id,tenant_id,event_id,
             received_at,source_offset,delivery_id
),
sink AS (
    SELECT
      tenant_id,event_id,currency_code,
      COUNT(*) AS sink_rows,
      SUM(amount_minor) AS sink_total_minor
    FROM dq_rca_observed_sink
    WHERE run_id='repro-unsafe-v2'
    GROUP BY tenant_id,event_id,currency_code
),
diff AS (
    SELECT
      COALESCE(o.event_id,s.event_id) AS event_id,
      COALESCE(o.tenant_id,s.tenant_id) AS tenant_id,
      o.amount_minor AS expected_minor,
      s.sink_total_minor,
      s.sink_rows,
      CASE
        WHEN o.event_id IS NULL
          THEN 'EXTRA_SINK_KEY'
        WHEN s.event_id IS NULL
          THEN 'MISSING_SINK_KEY'
        WHEN s.sink_rows<>1
          THEN 'DUPLICATE_SINK_CONTRIBUTION'
        WHEN o.amount_minor IS DISTINCT FROM
             s.sink_total_minor
          THEN 'AMOUNT_MISMATCH'
        ELSE 'MATCH'
      END AS diff_reason
    FROM oracle o FULL OUTER JOIN sink s
      ON s.tenant_id=o.tenant_id
     AND s.event_id=o.event_id
     AND s.currency_code=o.currency_code
)
SELECT *
FROM diff
ORDER BY event_id;
```

Expect **E203 and E205 flagged as `DUPLICATE_SINK_CONTRIBUTION`**, and the remaining four keys as `MATCH`. If output introduces a wrong currency, joining on `currency_code` exposes an **extra + missing pair** rather than hiding it inside one row; that is valuable diagnostic behavior. In production, clarify whether **`currency` belongs to the business key** by contract and explicitly distinguish currency mismatches.

### 17.1. Reconciling Per-Key Amount Deltas

```sql
WITH base AS (
  SELECT DISTINCT ON (event_id)
      event_id,amount_minor
  FROM dq_rca_delivery
  WHERE source_snapshot_id='source-B42-v1'
  ORDER BY event_id,received_at,source_offset
),
sink AS (
  SELECT event_id,SUM(amount_minor) AS total_minor
  FROM dq_rca_observed_sink
  WHERE run_id='repro-unsafe-v2'
  GROUP BY event_id
)
SELECT
    b.event_id,b.amount_minor AS source_minor,
    s.total_minor AS sink_minor,
    s.total_minor-b.amount_minor AS extra_minor
FROM base b
JOIN sink s USING(event_id)
WHERE s.total_minor<>b.amount_minor
ORDER BY b.event_id;
```

Expect `E203 extra 50000` and `E205 extra 150000`, totaling **200000**. This query uses an inner `JOIN` specifically to display deltas on matched keys; always check **missing/extra keys** with the `FULL OUTER JOIN` above first so unmatched rows are never hidden.

## 18. 2×2 Controlled Comparison to Test Causal Hypotheses

Hold source snapshot `source-B42-v1`, schema, rules, and clock identical, varying only **code build** and **reference snapshot**.

| Transform | `merchant-ref-v1`, 1 match per merchant | `merchant-ref-v2`, M02 overlap |
|---|---|---|
| **`build-unsafe-1`** | 6 rows, 700,000 VND | **8 rows, 900,000 VND** |
| **`build-safe-2`** | 6 rows, 700,000 VND | **`BLOCK_REF_AMBIGUOUS`**, no publication |

Two interacting factors emerge:

1. **Reference overlap** is the data trigger causing fan-out.
2. **Missing cardinality gate** in the unsafe transform allowed fan-out to reach the sink and consumer.

Fixing only the reference without adding a code gate allows the same class of bug to recur on the next flawed snapshot. Fixing only the code without fixing the reference blocks publication indefinitely while leaving a data quality incident open for the reference owner.

### 18.1. Single-Query Comparison Across Reference Versions

```sql
WITH refs(snapshot_id) AS (
    VALUES ('merchant-ref-v1'::TEXT),
           ('merchant-ref-v2'::TEXT)
),
source_unique AS (
    SELECT DISTINCT ON (
      source_snapshot_id,tenant_id,event_id
    )
      tenant_id,event_id,merchant_id,event_at,
      amount_minor
    FROM dq_rca_delivery
    WHERE source_snapshot_id='source-B42-v1'
    ORDER BY source_snapshot_id,tenant_id,event_id,
             received_at,source_offset,delivery_id
),
per_event AS (
    SELECT
      v.snapshot_id,
      s.event_id,s.amount_minor,
      COUNT(r.reference_row_id) AS effective_matches
    FROM refs v CROSS JOIN source_unique s
    LEFT JOIN dq_rca_merchant_ref r
      ON r.reference_snapshot_id=v.snapshot_id
     AND r.tenant_id=s.tenant_id
     AND r.merchant_id=s.merchant_id
     AND r.enabled
     AND s.event_at>=r.valid_from
     AND (r.valid_to IS NULL OR s.event_at<r.valid_to)
    GROUP BY v.snapshot_id,s.event_id,s.amount_minor
)
SELECT
    snapshot_id,
    COUNT(*) AS unique_source_events,
    SUM(effective_matches) AS unsafe_joined_rows,
    SUM(effective_matches*amount_minor)
       AS unsafe_amount_minor,
    COUNT(*) FILTER (
      WHERE effective_matches<>1
    ) AS unsafe_reference_events,
    CASE
      WHEN COUNT(*) FILTER (
        WHERE effective_matches<>1
      )>0 THEN 'SAFE_BUILD_BLOCKS'
      ELSE 'SAFE_BUILD_CAN_PUBLISH'
    END AS safe_gate
FROM per_event
GROUP BY snapshot_id
ORDER BY snapshot_id;
```

Expected:

```text
merchant-ref-v1 | 6 | 6 | 700000 | 0 | SAFE_BUILD_CAN_PUBLISH
merchant-ref-v2 | 6 | 8 | 900000 | 2 | SAFE_BUILD_BLOCKS
```

**Limitation:** this query reproduces the **logic** and compares versions, which does not replace running the **actual build artifact** to check parsers, feature flags, and runtime side effects. Distinguish **controlled SQL models** from **exact binary replays** in your RCA report.

### 18.2. Counterfactual Refuting "Retries Caused It"

Run the same `build-unsafe-1 + merchant-ref-v2` using only D01–D06 (the six initial deliveries). The output stays **8 joined rows, 900,000 VND**. Conversely, with `merchant-ref-v1`, keeping **all eight deliveries plus dedup** yields **6 rows, 700,000 VND**.

These two observations demonstrate retries are **not required** to produce fan-out under pinned conditions. Removing source deduplication might cause a **second, independent defect**, but retries were not the mechanism active in this unsafe incident build. Avoid generalizing from one case to claim "retries can never cause duplicate data."

## 19. Safe Replay Must Block Before Creating Side Effects

A sound fix pattern:

```text
BEGIN
  verify source manifest and payload identity
  deduplicate deliveries by authoritative event key
  for every unique event:
     count effective reference matches in pinned snapshot
     if count != 1 or row not enabled:
         collect affected event/reason
  if any blocking reason:
     persist rejected run and evidence, NO publication
  else:
     insert exact one fact per unique event
     compare keys/currency/amount to oracle
     append publication outbox with stable revision/idempotency key
COMMIT
ACK source only after durable transaction
```

Against `merchant-ref-v2`, the safe build must block **E203/E205**. If policy elects **per-event quarantine** instead of whole-batch blocking, the expected output contract must declare the accepted subset and consumer caveats rather than publishing partial results as complete for all 6/6 events.

### 19.1. Preventing Overlap at Reference Release Time

Alongside the pipeline gate, enforce constraints in the reference store. PostgreSQL supports range types and exclusion constraints, though exact syntax depends on key types, snapshots, tenants, and time ranges; validate migrations carefully for production. Even with constraints, **pipelines should still verify 0/1/n effective matches** to catch issues from external reference APIs or legacy snapshots.

### 19.2. Protecting Sink Business Grain

A surrogate PK on the fact table only guarantees physical rows have distinct IDs; it does **not** enforce uniqueness of `(tenant, source, event_id, publication_revision)`. Define the event grain, enforce uniqueness/idempotent writes, and assert:

\[
keys(accepted)=keys(published)
\]

and

\[
amount_{accepted}(k)=amount_{published}(k).
\]

If business rules allow multiple revisions of an event, track an explicit **revision/generation** without erasing provenance.

## 20. Java 17: Replay Simulation and Controlled Experiments

The Java snippet below compiles and runs standalone on **JDK 17** with no external dependencies. It serves as a **deterministic reference model** supporting independent assertions, not a replacement for restoring production binaries, PostgreSQL transactions, and publishers.

The model deliberately separates **delivery attempts**, **unique event identity**, **reference valid-time rows**, **unsafe fan-out**, and the **safe gate**. Monetary values use `BigDecimal`, never `double`.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.TreeMap;

public final class ReproduceSavedVersions {
    record Event(
        String tenant, String id, String merchant,
        Instant eventAt, String currency,
        BigDecimal amountMinor, String payloadHash
    ) {}

    record Delivery(String attemptId, Event event) {}

    record ReferenceRow(
        String snapshotId, String rowId,
        String tenant, String merchant,
        Instant validFrom, Instant validTo,
        boolean enabled
    ) {
        boolean matches(String snapshot, Event e) {
            return snapshotId.equals(snapshot)
                && tenant.equals(e.tenant())
                && merchant.equals(e.merchant())
                && !e.eventAt().isBefore(validFrom)
                && (validTo == null
                    || e.eventAt().isBefore(validTo));
        }
    }

    enum Build { UNSAFE_JOIN_APPEND, SAFE_CARDINALITY_GATE }

    record PublishedRow(
        String eventId, String refRowId,
        String currency, BigDecimal amount
    ) {}

    record Result(
        String status, long attempts,
        int uniqueEvents, List<PublishedRow> rows,
        List<String> reasons
    ) {
        int rowCount() { return rows.size(); }

        BigDecimal total(String currency) {
            BigDecimal amount=BigDecimal.ZERO;
            for (PublishedRow r : rows) {
                if (r.currency().equals(currency))
                    amount=amount.add(r.amount());
            }
            return amount;
        }
    }

    static Event e(
        String id, String merchant, String time,
        String amount, String hash
    ) {
        return new Event(
            "T1",id,merchant,Instant.parse(time),
            "VND",new BigDecimal(amount),hash
        );
    }

    static ReferenceRow ref(
        String snapshot,String row,String merchant,
        String start
    ) {
        return new ReferenceRow(
            snapshot,row,"T1",merchant,
            Instant.parse(start),null,true
        );
    }

    static Map<String,Event> unique(
        List<Delivery> deliveries
    ) {
        Map<String,Event> byId=new LinkedHashMap<>();
        for (Delivery d : deliveries) {
            Event incoming=d.event();
            String key=incoming.tenant()+"|"+incoming.id();
            Event existing=byId.get(key);
            if (existing==null) {
                byId.put(key,incoming);
            } else if (
                !existing.payloadHash().equals(
                    incoming.payloadHash()
                )
                || !existing.merchant().equals(
                    incoming.merchant()
                )
                || !existing.eventAt().equals(
                    incoming.eventAt()
                )
                || !existing.amountMinor().equals(
                    incoming.amountMinor()
                )
                || !existing.currency().equals(
                    incoming.currency()
                )
            ) {
                throw new IllegalStateException(
                    "BLOCK_PAYLOAD_CONFLICT: "+key
                );
            }
        }
        return byId;
    }

    static Result run(
        List<Delivery> deliveries,
        List<ReferenceRow> references,
        String snapshot,Build build
    ) {
        Map<String,Event> first=unique(deliveries);
        List<String> reasons=new ArrayList<>();
        List<PublishedRow> candidate=new ArrayList<>();

        List<Event> sorted=first.values().stream()
            .sorted(Comparator.comparing(Event::id))
            .toList();

        for (Event event : sorted) {
            List<ReferenceRow> matching=references.stream()
                .filter(r -> r.matches(snapshot,event))
                .toList();
            if (build==Build.SAFE_CARDINALITY_GATE) {
                if (matching.size()!=1
                    || !matching.get(0).enabled()) {
                    reasons.add(
                        event.id()+": REF_EFFECTIVE_MATCHES="
                        + matching.size()
                    );
                    continue;
                }
            }

            for (ReferenceRow r : matching) {
                if (!r.enabled()) {
                    reasons.add(event.id()+": REF_DISABLED");
                    continue;
                }
                candidate.add(new PublishedRow(
                    event.id(),r.rowId(),
                    event.currency(),event.amountMinor()
                ));
            }
        }

        // SAFE build checks all keys before any external publish.
        if (build==Build.SAFE_CARDINALITY_GATE
                && !reasons.isEmpty()) {
            return new Result(
                "BLOCK_NO_PUBLICATION",
                deliveries.size(),first.size(),
                List.of(),List.copyOf(reasons)
            );
        }

        // UNSAFE build: blindly append each effective join row.
        return new Result(
            "PUBLISHED",
            deliveries.size(),first.size(),
            List.copyOf(candidate),List.copyOf(reasons)
        );
    }

    static void must(boolean condition,String message) {
        if (!condition) throw new AssertionError(message);
    }

    static void check(
        Result r,String expectedStatus,
        int expectedRows,String expectedAmount
    ) {
        must(r.status().equals(expectedStatus),
            "status: "+r.status());
        must(r.rowCount()==expectedRows,
            "rows: "+r.rowCount());
        must(r.total("VND").compareTo(
            new BigDecimal(expectedAmount))==0,
            "amount: "+r.total("VND"));
    }

    static Map<String,Integer> multiplicity(Result r) {
        Map<String,Integer> n=new TreeMap<>();
        for (PublishedRow row : r.rows())
            n.merge(row.eventId(),1,Integer::sum);
        return n;
    }

    public static void main(String[] args) {
        Event a=e("E201","M01",
            "2026-12-10T10:01:00Z","100000","h-E201");
        Event b=e("E202","M01",
            "2026-12-10T10:02:00Z","200000","h-E202");
        Event c=e("E203","M02",
            "2026-12-10T10:03:00Z","50000","h-E203");
        Event d=e("E204","M03",
            "2026-12-10T10:04:00Z","120000","h-E204");
        Event f=e("E205","M02",
            "2026-12-10T10:05:00Z","150000","h-E205");
        Event g=e("E206","M01",
            "2026-12-10T10:06:00Z","80000","h-E206");

        List<Delivery> firstSix=List.of(
            new Delivery("D01",a),
            new Delivery("D02",b),
            new Delivery("D03",c),
            new Delivery("D04",d),
            new Delivery("D05",f),
            new Delivery("D06",g)
        );
        List<Delivery> attempts=new ArrayList<>(firstSix);
        attempts.add(new Delivery("D07",a));
        attempts.add(new Delivery("D08",f));

        List<ReferenceRow> refs=List.of(
            ref("merchant-ref-v1","R01","M01",
                "2026-01-01T00:00:00Z"),
            ref("merchant-ref-v1","R02","M02",
                "2026-01-01T00:00:00Z"),
            ref("merchant-ref-v1","R03","M03",
                "2026-01-01T00:00:00Z"),
            ref("merchant-ref-v2","R11","M01",
                "2026-01-01T00:00:00Z"),
            ref("merchant-ref-v2","R12","M02",
                "2026-01-01T00:00:00Z"),
            ref("merchant-ref-v2","R13","M02",
                "2026-12-01T00:00:00Z"),
            ref("merchant-ref-v2","R14","M03",
                "2026-01-01T00:00:00Z")
        );

        Result unsafeV1=run(
            attempts,refs,"merchant-ref-v1",
            Build.UNSAFE_JOIN_APPEND
        );
        Result unsafeV2=run(
            attempts,refs,"merchant-ref-v2",
            Build.UNSAFE_JOIN_APPEND
        );
        Result safeV1=run(
            attempts,refs,"merchant-ref-v1",
            Build.SAFE_CARDINALITY_GATE
        );
        Result safeV2=run(
            attempts,refs,"merchant-ref-v2",
            Build.SAFE_CARDINALITY_GATE
        );

        check(unsafeV1,"PUBLISHED",6,"700000");
        check(unsafeV2,"PUBLISHED",8,"900000");
        check(safeV1,"PUBLISHED",6,"700000");
        check(safeV2,"BLOCK_NO_PUBLICATION",0,"0");

        must(unsafeV2.attempts()==8
             && unsafeV2.uniqueEvents()==6,
             "8 attempts/6 unique");
        must(multiplicity(unsafeV2).get("E203")==2,
             "E203 fan-out");
        must(multiplicity(unsafeV2).get("E205")==2,
             "E205 fan-out");
        must(safeV2.reasons().size()==2,
             "Two reference mismatches");

        // Counterfactual: remove retries only, keep unsafe+ref-v2.
        Result withoutRetries=run(
            firstSix,refs,"merchant-ref-v2",
            Build.UNSAFE_JOIN_APPEND
        );
        check(withoutRetries,"PUBLISHED",8,"900000");

        // Replaying same inputs in memory yields same projection.
        Result exactReplay=run(
            attempts,refs,"merchant-ref-v2",
            Build.UNSAFE_JOIN_APPEND
        );
        must(
            Objects.equals(
                unsafeV2.rows(),exactReplay.rows()
            ),
            "Deterministic canonical output"
        );

        System.out.println(
          "PASS: v1/unsafe=6/700000, v2/unsafe=8/900000"
        );
        System.out.println(
          "PASS: v1/safe=6/700000, v2/safe=BLOCK"
        );
        System.out.println(
          "PASS: removing retries retains v2 fan-out"
        );
    }
}
```

### 20.1. What Does the Java Program Prove?

- Inputs hold **8 deliveries yet 6 unique business events**; source deduplication preserves exact amounts.
- Reference v1 and v2 produce divergence **only under the unsafe code build**.
- `build-unsafe-1 + ref-v2` generates **8 rows, 900,000**; `build-safe-2 + ref-v2` **BLOCKS without publishing**.
- Removing retries while retaining ref v2 preserves the defect, **eliminating the competing retry hypothesis within the fixture**.
- Re-running the same snapshots produces an identical `List<PublishedRow>`, verifying **canonical deterministic parity**.

**Insufficient to claim full production equivalence:** the Java class assumes deterministic input ordering and in-memory reference data; it does not test JDBC drivers/SQL query plans, DB migrations, concurrency, broker ACKs, outbox state, runtime flags, or random ordering. Exact binary replay requires the real build artifact and sandboxed infrastructure backed by hashes.

### 20.2. Arithmetic and Security Caveats

Use `BigDecimal` for money, never `double`. Compare amounts by **currency and minor unit scale**; cross-currency totals require an explicit FX rate version. Never use labels like `h-E201` in place of real SHA-256 hashes. Production systems must handle overflow, NULLs, source corrections, timezone precision, and duplicate IDs across tenants.

## 21. Repeated Replays: Properly Checking Deterministic Parity

A reproduction output should not compare raw JSON containing `processed_at`, `run_id`, or `worker_id`, since those fields vary naturally across runs. Build a **canonical projection**:

```text
sort by tenant,event_id,reference_row_id,currency,amount
include business key multiplicity
include decision/status/reason/source+rule+reference versions
exclude nondeterministic log/trace/processing timestamps
hash serialized canonical output with documented encoding
```

Comparison outcomes:

- **EXACT_PARITY:** identical unique key multiset, multiplicities, amounts, reference associations, statuses, and business projection hash.
- **SYMPTOM_PARITY:** matching erroneous total and key pattern, while metadata or minor details differ; not yet exact.
- **NOT_REPRODUCED:** symptom did not materialize despite complete evidence.
- **NOT_COMPARABLE:** source, schema, reference, code, or clock versions do not match.
- **UNKNOWN_EVIDENCE:** missing dependency snapshots, clock config, or raw data; never label this "no bug existed."
- **INFRA_ERROR:** sandbox/DB unavailable; measurement incomplete.

### 21.1. SQL Ordering and Concurrency Effects

Never rely on unsorted query results when hashing canonical output. If a pipeline uses `ROW_NUMBER() OVER()` without deterministic ordering, nondeterminism itself may be the defect. For race conditions:

- pin concurrency level, transaction isolation, execution ordering, and partition distribution;
- use synchronization barriers or fault injection to trigger the target interleaving;
- run **multiple repetitions** and report observed probabilities, seeds, and traces;
- **do not declare full reproduction** from a single-threaded unit test.

A concurrency bug occurring only when two workers commit simultaneously will not reproduce on a single-worker laptop run. At minimum, retain transaction traces/lock logs and write a concurrency-specific integration test.

## 22. Distinguishing "Missing Evidence" from "Bug Fixed"

| Replay Result | Likely Explanation | Action |
|---|---|---|
| New code + new reference = 700k | Changed at least 2 variables simultaneously | Cannot conclude original root cause yet |
| Unsafe code + ref-v1 = 700k | No overlap present in ref v1 | Valid controlled comparison |
| Unsafe code + ref-v2 = 900k | Fan-out reproduced | Gather key-level evidence |
| Safe code + ref-v2 = BLOCK | Safeguard gate works | Verify zero partial publications |
| Old binary missing config flags | Incomplete environment state | `UNKNOWN_CONFIG_VERSION` |
| Different source snapshot with late/corrected rows | Population mismatch | Pin raw source & manifest |
| Metadata matches, output differs | Isolation, ordering, runtime, or clock drift? | Diff stage-by-stage and dependencies |
| Raw unreadable due to expired retention | Real evidence gap | Document limitation; never fabricate |
| Sandbox crashes | Test incomplete | `INFRA_ERROR` |
| Output sum matches yet key counts differ | Offsetting discrepancies | Compare multisets/keys/values |

### 22.1. Narrowing Down via Checkpoint Binary Search

A **pipeline binary-search strategy**:

```text
Source raw
  8 attempts, 6 unique, 700k
      ↓
Dedup stage
  6 rows, 6 keys, 700k         → PASS
      ↓
SCD join output
  8 rows, 6 keys, 900k         → FIRST DIVERGENCE
      ↓
Fact append
  8 rows, 6 keys, 900k
      ↓
Published settlement
  8 rows, 6 keys, 900k
```

**First divergence** pinpoints where the amount first inflated, without starting blind from the consumer dashboard. If raw already showed 900k, investigate source/manifest first rather than blaming the reference join.

## 23. Hypothesis Matrix and Falsifiable Tests

| Hypothesis | Supporting Evidence | Falsification / Control Test | Fixture Outcome |
|---|---|---|---|
| H1: broker retries double-counted | 8 deliveries, 8 sink rows | Drop retries while keeping ref-v2 | **Still 8/900k → H1 fails to explain symptom** |
| H2: source emitted colliding IDs with different hashes | 2 redeliveries observed | Count distinct hashes/typed payloads per ID | 0 conflicts |
| H3: reference SCD fan-out | E203/E205 on M02; ref v2 overlap | Join ref-v1 vs ref-v2 | Bug appears only under v2 + unsafe |
| H4: code lacks cardinality gate | Unsafe join appends blindly | Run safe build holding ref-v2 | BLOCK prior to publication |
| H5: currency conversion error | Total rose by 200k | Inspect `currency=VND` and per-key deltas | Not FX in fixture |
| H6: one event overwritten with wrong amount | One anomalous monetary delta | Compare source amount vs sink rows by key | Each duplicate row preserves source amount |
| H7: consumer summed two publication revisions | Inflated dashboard total | Inspect published revision IDs + sink multiset | Single revision r1; fan-out exists in sink |
| H8: timezone error picked wrong SCD row | Event time in UTC | Check `event_at` and valid intervals in UTC | Overlap exists even under accurate UTC |

**Never declare a hypothesis "100% proven"** based solely on a synthetic fixture. Confidence rises once production evidence matches; always document scope and verified assumptions.

### 23.1. When Changing One Variable Affects Multiple Layers

Swapping `reference_snapshot_id` can simultaneously alter merchant statuses, valid intervals, and mappings. To isolate **overlap itself** as the trigger mechanism, create an additional counterfactual `merchant-ref-v2-fixed` changing **strictly `R12.valid_to=2026-12-01`** while holding all other fields identical inside a new test snapshot. Seeing output revert to 6/700k strengthens causal certainty.

**Never overwrite original `ref-v2`.** Give the counterfactual reference its own snapshot ID, diff record, reviewer, and `"test-only"` purpose tag.

## 24. Evaluating Evidence Completeness and Quality

Two distinct targets must be assessed for quality:

1. **Source/output data:** completeness, validity, accuracy, consistency, uniqueness, and timeliness.
2. **Investigation evidence:** sufficiency to reproduce, verify, and establish accountability.

An evidence-readiness checklist:

| Requirement | Example Status | If Missing |
|---|---|---|
| Immutable raw source + hash | READY | Cannot verify input parity |
| Verified source manifest | READY | Cannot prove completeness |
| Code artifact digest | READY | Cannot verify identical executable |
| Rule/schema/config flags | READY | Semantic mismatch risk |
| Reference snapshot + SCD rows | READY | Cannot reproduce join cardinality |
| Clock/source offsets/watermark | READY for this case | Fatal for time-dependent faults |
| DB schema/migration/isolation | READY | Uniqueness/rollback semantics may shift |
| Published output/revision | READY | Cannot reconcile against consumer view |
| Authorization/RBAC/retention | READY | Raw data barred from sandbox |
| Expected outcome oracle | READY | Code ends up validated against itself |

If any mandatory item is `UNKNOWN`, downgrade an **exact replay** conclusion to `PARTIAL_REPRODUCTION` or `UNKNOWN`. Never forge hashes or versions to "fill in blanks."

### 24.1. Evidence Manifest Versioning

When a missing snapshot is discovered and added later, publish a **new bundle version** recording `added_by`, `added_at`, `source_ref`, `hash`, and `reason`. Never silently edit `rca-bundle-v1`; audits require knowing exactly which evidence set each investigator relied upon.

## 25. From RCA to Fix and Safe Replay

### 25.1. Multi-Layered Remediation

- **Reference data:** repair SCD overlaps via a versioned, approved release checking 0/1/n matches prior to publication.
- **Transform:** verify reference cardinality and enabled flags before joining/publishing; never pick an arbitrary row.
- **Storage:** enforce unique business grain, atomic decision→fact→outbox transactions, and duplicate-effect protection.
- **Monitoring:** alert on `reference_match_count>1`, source/fact key multiset diffs, and accepted/published amount mismatches.
- **Consumer:** freeze corrupted batches, notify affected publications, and reconcile by revision.
- **Regression tests:** cover ref-v1, ref-v2 overlap, missing/disabled refs, interval boundaries, retry conflicts, and concurrent replay.

### 25.2. Restatements Must Carry Clear Revisions

Bad publication already released:

```text
settlement-B42-r1
  published_rows=8
  total=900000 VND
  status=INVALIDATED_AFTER_INCIDENT
```

After owner/Finance sign-off and verified correction:

```text
settlement-B42-r2
  supersedes=settlement-B42-r1
  unique_events=6
  published_rows=6
  total=700000 VND
  source_snapshot=source-B42-v1
  reference_snapshot=merchant-ref-v2-fixed
  transform_build=build-safe-2
  status=APPROVED_RESTATEMENT
```

**Never sum 900,000 + 700,000 = 1,600,000**: `r2` is a **replacement/restatement**, not an incremental settlement batch. Consumers must apply `revision/supersedes` or proper retraction/delta protocols, and re-delivering `r2` must be idempotent.

### 25.3. Never Declare Victory Merely Because "The Error Vanished"

Minimum validation suite:

- `build-safe-2 + ref-v1` → 6 rows / 700k.
- `build-safe-2 + ref-v2` → BLOCK, zero new publications.
- `build-safe-2 + ref-v2-fixed` → 6 rows / 700k when correction is valid.
- Retries with identical raw event/hash → zero duplicated effects.
- Conflicting same event ID / differing payload → quarantine/BLOCK.
- Missing or disabled reference → explicit reason code.
- R12/R13 boundary overlap at exact `event_at` → explicit rejection.
- Fact→consumer revision parity → consumers read strictly the latest approved revision.

**Do not fix only reference data** without code guards; **do not fix only code** while omitting reference correction governance.

## 26. Divergent Replay Symptoms and Triage Actions

| Symptom During Replay | First Check |
|---|---|
| Output gives 6 rows, 700k instead of 8/900k | Are build digest, ref snapshot, and schema truly the incident versions? |
| Output gives 10 rows | Did you insert twice under the same `run_id` without resetting the sandbox namespace? |
| Output gives 9 rows | Differing retries/source conflicts, different reference rows, or missing dedup? |
| Output sums to 900k yet duplicated keys differ | Source snapshot, ordering, or reference version mismatch |
| M02 matches only 1 reference row | Are you running against `ref-v1`, `ref-v2-fixed`, or a shifted `event_at`? |
| Event IDs altered during data masking | Pseudonymization failed to preserve identity and join cardinality |
| SQL uses `NOW()` and changes behavior tomorrow | Clock / `as_of` timestamp was not pinned |
| Recompiled binary behaves differently from same Git commit | Build dependencies, compiler flags, or runtime unpinned |
| Staging query shows rows yet consumer sees nothing | Uncommitted transaction, pending outbox, caching, or stale revision |
| Race occurs only in production | Missing concurrency, offset, or transaction isolation traces |
| Reference API returns "latest" | Lacks immutable snapshots or ETags |
| Source expected manifest missing or unverified | Cannot certify source coverage as PASS |
| New run reports success yet audit table is empty | Evidence collector failed; inspect monitor health |
| Sink still reports 900k after safe build deploys and blocks | Old `r1` publication remains current or cached by consumers |
| Total amount matches yet row counts differ | Verify key multiplicity and offsetting anomalies |

**If reproduction fails**, honestly report `NOT_REPRODUCED` or `UNKNOWN_EVIDENCE`. Failing to reproduce is never sufficient evidence to dismiss a user incident report.

## 27. Regression Test Matrix for Recurring Fault Classes

| Test | Condition | Expected Outcome |
|---|---|---|
| R01 | Raw 8 deliveries, 6 unique, matching retry hashes | 6 source events |
| R02 | E205 retry same ID / differing hash | `BLOCK_PAYLOAD_CONFLICT` |
| R03 | Ref-v1 with no overlaps | 6 facts / 700k |
| R04 | Ref-v2 M02 overlap | Safe build BLOCKs prior to publication |
| R05 | Ref-v2 overlap with unsafe build | Reproduces 8/900k strictly inside sandbox |
| R06 | Drop retries, keep unsafe + ref-v2 | Still 8/900k, refuting retry hypothesis |
| R07 | Ref-v2-fixed with one active M02 row | 6/700k plus approval |
| R08 | Event timestamp exactly equal to `valid_to` | Expired row does not match |
| R09 | Missing reference | `REF_MISSING`, never silently dropped |
| R10 | Disabled reference | `REF_DISABLED`, never `ACCEPTED` |
| R11 | Cross-tenant reference sharing merchant ID | No cross-tenant match |
| R12 | Two output rows sharing same event ID | Unique/idempotency guard BLOCKs |
| R13 | Fact count matches while keys are missing/extra | Caught by symmetric key diff |
| R14 | Mixed USD and VND source currencies | Reconcile amounts per currency |
| R15 | Identical raw/rule/ref/build re-run | Canonical output parity |
| R16 | Replay with current reference instead of pinned snapshot | `NOT_COMPARABLE` / explicit new evaluation |
| R17 | Different feature flag state | Hash/flag parity fails; never labeled exact |
| R18 | Different timezone configuration | Time-boundary regression caught |
| R19 | DB migration introduces a unique constraint | Versioned change in safe behavior recorded |
| R20 | Crash prior to transaction commit | Zero partial business effects |
| R21 | Crash after commit before source ACK | Retry acts as idempotent no-op |
| R22 | Two workers race on identical event | Exactly one effect or clean transaction retry |
| R23 | Unverified source manifest | `UNKNOWN_SOURCE_COMPLETENESS` |
| R24 | Source snapshot updated with late arrivals | `NOT_COMPARABLE` to earlier population |
| R25 | Matching output sum with altered key multiset | Reproduction not exact |
| R26 | Missing permission to inspect raw PII | Zero data leak; documented evidence gap |
| R27 | Sanitized fixture alters SCD cardinality | Synthetic parity warning flagged |
| R28 | Old revision `r1` and restated `r2` | Consumer current equals `r2`; never sums both |
| R29 | Identical revision ID with differing payload hash | `REVISION_CONFLICT` |
| R30 | Monitor fails to persist check outcome | `INFRA_ERROR`/`UNKNOWN`, never PASS |
| R31 | Retroactive SCD knowledge-time correction | Pin snapshot; distinguish old vs new |
| R32 | Source expects 0 / receives 0 | `EMPTY_VALID` only if verified |
| R33 | Source expects 6 / raw unique has 5 | `BLOCK_SOURCE_COVERAGE` |
| R34 | Ref-v2 overlap outside event valid-time | Separate global overlap from affected events |
| R35 | Bitemporal row valid before knowledge publish time | Exact run must not look ahead |

Place **R01–R15** in fast unit/integration CI close to source and DB layers, **R16–R29** in release/replay suites, and focus production monitoring on key/amount parity, effective reference cardinality, and publication revisions. Clearly annotate whether verification relied on SQL models or exact binary replay.

## 28. Evidence-Ordered RCA Runbook

1. **Detect and preserve:** log the alert, affected consumers, batch/window/revision, and erroneous totals; do not touch live outputs immediately.
2. **Contain new impact:** pause publication or mark the build unsafe if authorized under change control.
3. **Confirm symptom:** fetch the source oracle and what consumers actually received, reconciling currency, amounts, and key counts.
4. **Isolate evidence:** collect raw snapshots/manifests, offsets, code/build digests, schema/rule/reference snapshots, configs, clocks, DB migrations, and outputs.
5. **Verify integrity and access:** validate hashes, scope, tenant boundaries, authorization, and retention; never copy raw data loosely.
6. **Provision sandbox:** use a disposable environment with external side effects disabled and pinned timestamps/versions.
7. **Verify source:** reconcile attempts→unique, hash conflicts, manifest counts/amounts, and source partitions.
8. **Reconcile checkpoints:** trace `raw → dedup → SCD join → decision/fact → publisher` to locate first divergence.
9. **Run exact replay:** execute original build + reference snapshot, capture output, and classify parity.
10. **Formulate hypotheses:** duplicate delivery, SCD overlap, FX, transform logic, storage constraint, or consumer revision handling.
11. **Execute controlled counterfactuals:** vary one factor while holding source, clock, and rules fixed; log every run ID.
12. **Falsify actively:** do not stop at matching signs; test whether changing a factor makes the bug disappear or shows it was unnecessary.
13. **Confirm mechanism:** query effective reference matches, duplicated event keys, and extra amount deltas.
14. **Assess blast radius:** enumerate all affected batches, dates, merchants, tenants, currencies, consumers, and publication revisions.
15. **Propose multi-layer fixes:** reference release validation, cardinality gates, unique sink keys, reconciliations, and alerts.
16. **Run regression and fault injection:** test retries, missing/disabled refs, concurrency, rollbacks, and replay parity.
17. **Prepare restatement plan:** obtain owner sign-off, dry-run, stamp new revision, notify consumers, and prepare rollback.
18. **Verify post-correction state:** assert source→fact parity, `700k VND`, zero duplicates, and consumer ACKs.
19. **Close RCA:** finalize timeline, evidence pointers, causal chain, root/control gaps, owners, due dates, and verification proof.
20. **Monitor for recurrence:** track baseline/SCD overlap alerts, key-multiplicity metrics, invoice reconciliation, and unowned incidents.

### 28.1. Auditable Conclusion Template

```text
Incident: RCA-20261210-42
Impact: settlement-B42-r1 published 900000 VND,
        expected verified 700000 VND.
Affected event IDs: E203, E205.
First divergence: merchant time-effective join.
Evidence: source-B42-v1, build-unsafe-1,
          merchant-ref-v2, pinned DB schema.
Mechanism: reference M02 rows R12/R13 overlap;
           two effective matches for E203 and E205.
Control gap: transform did not enforce exactly-one match;
             append sink lacked business event uniqueness;
             release missed key/amount reconciliation.
Counterfactual: ref-v1→700000; safe build+v2→BLOCK;
                removing retries leaves 900000.
Root cause confidence: supported by controlled fixture
          and needs production artifact parity confirmation.
Remediation: validate reference release, gate cardinality,
             constrain fact identity, restate with revision.
Residual risk: old consumer caches and other batches require
               scoped impact analysis.
```

**Never mark root cause confidence "100%" without hash/version verification on the actual production artifacts and data.** In this hypothetical case, pinned evidence suffices for the model; production still requires verifying the real build artifact and consumer ACKs.

## 29. Common Pitfalls

| Pitfall | Why It Is Wrong | Proper Practice |
|---|---|---|
| "Today's rerun passed" ⇒ no bug ever happened | Inputs, references, or code changed since the incident | Pin exact snapshots and versions |
| Saving only stack traces | Lacks data and lineage context | Preserve full source→sink evidence bundle |
| Using erroneous output as expected oracle | Self-confirming flawed logic | Use independent manifest or ledger |
| Treating delivery attempts as unique events | Turns benign retries into false duplicates | Separate identity/hash and source grain |
| Blaming retries because `8 == 8` | Coincidental numerical match | Run remove-retry counterfactual |
| Inspecting only "latest" reference | Hides historical overlaps | Pin immutable snapshots |
| Filtering valid time without knowledge time | Looks ahead into retroactive corrections | Apply bitemporal replay |
| Adding `LIMIT 1` on SCD match > 1 | Masks cardinality defect | BLOCK or use owner-approved resolution |
| Deleting/editing R13 inside original `ref-v2` | Destroys incident evidence | Publish a new corrected snapshot |
| Checking only `COUNT(source) == COUNT(fact)` | Offsetting missing and extra rows hide bugs | Run symmetric key diff |
| Checking only total monetary sum | Opposite discrepancies cancel out | Reconcile per-key amount and currency |
| Fact table using only surrogate PK | Permits duplicate business events | Enforce unique grain + revision |
| Using `NOW()` in queries | Nondeterministic across runs | Pin `as_of` clock timestamps |
| Re-running replay under same `run_id` | Multiplies rows in append sinks | Use a fresh sandbox namespace |
| Rebuilding from the same Git branch | Dependencies or flags may drift | Pin immutable build digest |
| Mistaking unit model for exact production replay | Omits DB/broker semantics | Validate with binary artifacts and integration tests |
| Ignoring timezone or locale | Alters parsing and time windows | Pin IANA `tzdb` and encodings |
| Omitting source manifest | Expected population stays unknown | Preserve verified manifest |
| Copying PII to unauthorized laptops | Data breach exposure | Use authorized masked data / sandboxes |
| Coercing missing dependency to valid NULL | Masks failures | Report `UNKNOWN_EVIDENCE` |
| Seeking only evidence that confirms one theory | Confirmation bias | Design falsification counterfactuals |
| Fixing reference without adding code gate | Defect recurs on next overlap | Apply multi-layer controls |
| Fixing code without fixing reference | Batch remains blocked indefinitely | Coordinate reference owner remediation |
| Publishing corrected data as a new incremental batch | Consumers add 900k + 700k | Issue versioned restatement |
| Purging audit history post-correction | Prevents future impact tracing | Retain superseded revisions |
| Calling totals-only match "reproducible" | Keys or values may still differ | Require canonical projection parity |
| Concluding without raw PII access | Unsupported claim | Document evidence limitation |
| Reporting PASS when collector failed to run | Unmeasured state | Report `INFRA_ERROR`/`UNKNOWN` |
| Shipping a one-off fix without regression tests | Bug class returns later | Add CI + SCD/key regression suites |

## 30. Practice Exercises with Answers

### 30.1. Exercise A — Delivery Attempts vs. Unique Events

There are 8 deliveries, with E201 and E205 retried once each using identical hashes. The manifest lists 6 unique events.

**Task:** Compute unique events, retries, and receipt coverage.

**Answer A:** `unique = 8 − 2 = 6`; retry attempts = `2`; assuming a closed/verified manifest, receipt coverage = `6/6 = 100%`. You cannot attribute 8 sink rows to retries if deduplication occurred upstream.

### 30.2. Exercise B — Source Total vs. Discrepancy

Six event amounts are `100000, 200000, 50000, 120000, 150000, 80000`, all in VND. The sink published 900000.

**Answer B:** Unique source total = `700000`; extra = `900000 − 700000 = 200000`, or roughly **28.57%** above source. This quantifies impact, not root cause.

### 30.3. Exercise C — Calculating SCD Fan-Out

E203 (50k) and E205 (150k) belong to M02; each matches two reference rows. The other four events match one each.

**Answer C:** Joined rows = `4×1 + 2×2 = 8`. Total = `700000 + 50000 + 150000 = 900000`. Fan-out adds 2 extra rows and 200000 extra VND. Identify the overlapping reference row IDs and document the snapshot.

### 30.4. Exercise D — Why Did Replaying Reference v1 Show No Bug?

Reference v1 holds one effective row per merchant while running `build-unsafe-1`.

**Answer D:** Output is `6 rows / 700000` because the join is 1-to-1. That does not refute the `ref-v2` incident; it serves as a **controlled counterfactual** proving dependency on the reference snapshot.

### 30.5. Exercise E — Falsifying the Retry Hypothesis

Keep the unsafe code and `ref-v2`, but drop retries D07 and D08.

**Answer E:** Output remains **6 unique source events, 8 joined rows, and 900000 VND**, driven by M02's reference overlap. This refutes "retries were necessary to cause the unsafe build's fan-out," without claiming retries can never duplicate rows under different designs.

### 30.6. Exercise F — Safe Build Against Reference v2

The new build validates that each event matches strictly one enabled merchant row prior to writing output. Two M02 events yield `match_count = 2`.

**Answer F:** Expect **`BLOCK_REF_AMBIGUOUS`**, affected keys `E203, E205`, and **0 published rows** under whole-batch blocking. Never pick `R13` arbitrarily inside code; reference correction requires owner approval.

### 30.7. Exercise G — Equal Counts Yet Different Keys

A post-fix run emits 6 output rows, yet `E203` vanished and `E999` appeared. Total amount accidentally remains 700k.

**Answer G:** Even though counts and totals match, **exact replay and source parity fail**. Use `FULL OUTER JOIN` on business keys to expose `MISSING E203` and `EXTRA E999`, and check per-key amounts and currencies.

### 30.8. Exercise H — Valid Time vs. Knowledge Time

Reference row R13 has `valid_from = 12/01` yet was only released inside `ref-v2` on 12/10. An earlier run executed against `v1` prior to that release.

**Answer H:** An exact replay of the earlier run **must not see R13**, even though its valid time covers the 12/10 event. Pin **knowledge snapshot v1** alongside the valid-time filter; evaluating with v2 belongs to a distinct re-evaluation mode/version.

### 30.9. Exercise I — Reproducing with Missing Evidence

The team only retains the newest code branch and an edited CSV, having lost raw hashes, manifests, and older reference snapshots.

**Answer I:** Conditions for **exact replay** are absent. Report `UNKNOWN_EVIDENCE` or `PARTIAL_REPRODUCTION`, list all assumptions, and request authorized restoration from backups or artifact stores. Never forge missing hashes/versions to claim a proven RCA.

### 30.10. Exercise J — Using Current Wall-Clock Timestamps

Late-record classification depends on a watermark. An investigator re-runs a day later using today's watermark instead of the incident's captured watermark.

**Answer J:** `LATE_WITHIN_GRACE` may flip to `TOO_LATE`; this is **not an exact replay**. Restore the first-decision watermark, strategy, and source progress snapshot, or explicitly label the run a re-evaluation under current policy.

### 30.11. Exercise K — Consumer Mishandling Restatements

Finance received revision `r1=900k`; after remediation, `r2=700k` supersedes `r1`. The consumer added both and reported 1,600,000.

**Answer K:** The consumer treated replacement snapshots as additive events. Current truth must be **`r2=700000`**, keeping `r1` strictly for audit. Implement `revision-aware upserts` or idempotent retraction/delta protocols, and verify consumer ACKs and caches post-release.

### 30.12. Exercise L — Two-Layer Remediation

Team A proposes setting `R12.valid_to` so M02 has only one row; Team B proposes adding a cardinality gate in transform. Which should you pick?

**Answer L:** **Both**, because they safeguard distinct layers: the reference owner releases an approved non-overlapping snapshot, transformation **fails closed** whenever effective matches != 1, the sink enforces business uniqueness, and pre-release checks reconcile source→fact keys and amounts. Never mutate `ref-v2` forensic evidence in place.

### 30.13. Exercise M — Flaky Reproduction

Across ten replays of the same "CSV file," inflation happened only three times. Code uses `ROW_NUMBER() OVER()` with no `ORDER BY`, and two workers write concurrently to the sink.

**Answer M:** Deterministic exact replay is not yet achieved; pin **source order/offsets, transaction isolation, worker concurrency, random seeds, and explicit SQL ordering**, add synchronization barriers or fault injection, and tag every run ID. Never blame "random luck" before collecting key-level traces.

### 30.14. Exercise N — Improperly Anonymized Test Data

To sanitize test inputs, an analyst replaced all merchant IDs with `TEST` without preserving SCD relationships; the join fan-out vanished.

**Answer N:** Masking altered **join cardinality**, breaking fixture fidelity. Apply **consistent pseudonymization** preserving key relationships, duplicate counts, SCD effective ranges, data types, and expected outcomes while enforcing access controls—and note any structural limitations if full fidelity is impossible.

### 30.15. Exercise O — Fixed Snapshot Yet Stale Output

The reference is fixed and safe build runs cleanly at 6/700k, yet Finance still sees 900k on the dashboard.

**Answer O:** Distinguish **stage execution results** from **published revisions and consumer caches**. Check whether `r1` is still marked current, whether `r2` specifies `supersedes`, and inspect outbox/consumer ACKs, materialized views, and cache invalidation. Never close an incident solely because a staging SQL check passed.

### 30.16. Exercise P — Minimal RCA Evidence Bundle Design

List at least ten evidence fields enabling another engineer to reconstruct B42 and verify its conclusions.

**Reference Answer P:** `incident_id, source_system, tenant, batch_id, source_snapshot_id, raw_sha256, manifest_expected_unique, manifest_expected_amount, source_offsets/schema_version, code_commit, build_digest, rule_version, config_digest, reference_snapshot_id, reference_valid_time_rows, db_schema_version, clock/timezone, run_id, published_revision, published_output_hash, consumer_ack, evidence_owner`. Keep passwords, tokens, and raw PII out of public reports.

## 31. Key Takeaways

**Reconstructing fault conditions using saved data and versions** means restoring the **exact input population and dependency state from incident time**, backed by hashes, manifests, and proper access controls, then reconciling **every checkpoint by business key, multiplicity, and amount**. **Never run latest code, "latest" references, wall-clock `NOW()`, or edited CSVs and claim an exact replay.** In B42, **8 delivery attempts → 6 unique events → 700,000 VND at source**; **overlapping rows R12/R13 in `merchant-ref-v2`** caused the unsafe join to multiply **E203 and E205**, yielding **8 sink rows / 900,000 VND**. Controlled comparisons (`unsafe+ref-v1 = 6/700k`, `unsafe+ref-v2 = 8/900k`, `safe+ref-v2 = BLOCK`, and **dropping retries still gives 8/900k**) cleanly separate the join fan-out mechanism from the competing broker-retry hypothesis. An RCA closes only when **causal evidence, reference and code/storage fixes, regression tests, approved versioned restatement, and verified consumer adoption** are all fully auditable.
