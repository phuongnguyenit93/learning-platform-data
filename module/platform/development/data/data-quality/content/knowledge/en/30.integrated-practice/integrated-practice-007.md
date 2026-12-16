# Designing Quarantine, Remediation, and Replay Flows

**Chapter:** Integrated Practice  
**Module:** `DATA_QUALITY`  
**Language:** English  
**Lab Stack:** PostgreSQL 14+ (SQL), Java 17+, batch or streaming event-processing architecture.  
**Audience:** Data engineers, backend engineers, data stewards, domain owners, and data pipeline operators.

A defective record should neither be **silently dropped** nor sent straight into downstream reports merely because it parses as JSON or inserts cleanly into a table. Upon encountering a shipment event with negative quantity, source values conflicting with the warehouse management system, or two differing payloads claiming the same source revision, a `DATA_QUALITY` system must **preserve evidence**, isolate blast radius, empower authorized owners to fix root causes, and replay **exactly one business effect** without duplicating shipments, rewriting history, or dropping late arrivals.

This practice integrates all six data quality dimensions — **completeness, validity, accuracy, consistency, uniqueness, and timeliness** — into an end-to-end flow spanning source manifests, data profiling, SQL/Java checks, quarantine, repair, replay, revalidation, publication, and operations. The focus extends far beyond creating a `dead_letter` table: learners must prove inputs **are never lost**, quarantine decisions **rest on evidence**, corrections **carry proper authority**, and replays **trigger zero duplicate business side effects**.

All datasets, names, timestamps, identifiers, quantities, and logic paths below are **synthetic** for educational practice. SQL scripts target PostgreSQL; Java snippets use Java 17+. Never run repair or publication commands against production data without authorization and rollback plans. Code fragments require appropriate orchestration wrappers and carry no claim of live production integration runs.

## Learning Objectives

After completing this lesson, learners will be able to:

1. Distinguish **technical DLQ**, **business quarantine**, **pending reference**, **source-gap incident**, **execution `CHECK_ERROR`**, and **accepted dataset**.
2. Separate four distinct identity layers: physical receipt, business event, source revision, and side-effect operation.
3. Design quarantine records carrying raw evidence, fingerprints, rule/policy versions, snapshots, detection timestamps, owners, security controls, and audit logs.
4. Explain when `FAIL` is proven, when `UNKNOWN` stems from missing sources/references/checkers, and when `HOLD`/`BLOCK` applies.
5. Build a SQL fixture where **distinct observed count equals expected count while key sets differ**, catching gaps invisible to `COUNT(*)`.
6. Write SQL detecting missing/extra events, NULL required fields, invalid values, broken references, same-revision conflicts, and late arrivals.
7. Design a rule router governed by **severity, evidence confidence, and reference finality**, avoiding arbitrary last-writer-wins rules.
8. Implement a quarantine state machine enforcing transition preconditions, ownership, and version/fencing guards.
9. Separate single-record corrections, source corrections, snapshot replays, and downstream data-product recomputations.
10. Apply Java 17+ for typed rules, deterministic case identities, safe validation, nullable values, and idempotent dispatch.
11. Choose safe protocols spanning intake, quarantine ledger, outbox, Kafka offsets, check results, and target publication.
12. Analyze crash, retry, and race scenarios to prevent lost findings or duplicate effects upon restart.
13. Establish **release** acceptance criteria: complete expected keysets, mandatory rule coverage, zero unwaived critical findings, and aligned source/reference snapshots.
14. Preserve **historical on-time `FAIL`** outcomes even when later corrections/replays bring current data into compliance.
15. Measure quarantine volume, dwell time, recovery correctness, replay error rates, and upstream improvement without distorting denominators.
16. Execute 60 boundary test cases, worked exercises, and an end-to-end mini-project.

## 1. End Deliverable of the Practice

### 1.1. Product to Design

Build **`Shipment Quality Control`** over delivery events emitted by source `FULFILLMENT`. Each logical shipment may arrive multiple times due to retries; sources may emit ascending revisions upon correction. Downstream delivery reporting may expose only **current, verified, usable shipments** meeting the approved contract.

~~~mermaid
flowchart TD
    S[Authoritative producer + source manifest] --> I[Durable intake: raw receipt + snapshot]
    I --> P[Profiling, identity, revision and rule checks]
    P --> V{Verification outcome?}
    V -->|Sufficient evidence + PASS| A[Candidate accepted, not yet published]
    V -->|Confirmed violation| Q[Business quarantine case + evidence]
    V -->|Reference/source not final| H[Pending/HOLD + dependency]
    V -->|Checker/transport failure| E[CHECK_ERROR + retry execution]
    S --> X[Expected source IDs/manifest finality]
    X --> G[Expected-vs-observed keyset reconciliation]
    G --> Q
    Q --> R[Review + approved source correction]
    H --> R
    R --> O[Durable correction/replay request + outbox]
    O --> F[Idempotent replay on pinned versions]
    F --> P
    A --> Z{Mandatory checks and full keyset ready?}
    Z -->|Yes| U[Publish versioned usable snapshot]
    Z -->|No| H
    U --> M[Monitoring + historical SLA/audit]
    M --> S
~~~

This architecture runs two feedback loops: **remediating broken data/events** and **fixing producers/rules to stop recurrence**. Replaying identical broken raw payloads repeatedly without fixing root causes triggers a retry storm; fixing producer code without reprocessing historical data leaves published reports corrupted.

### 1.2. Definition of “Done”

An incident or quarantine case is never considered resolved merely because an operator:

- Sent the message to a DLQ.
- Flipped a `reprocessed=true` flag.
- Executed an ad-hoc `UPDATE` on a reporting table.
- Advanced the Kafka offset past the bad event.
- Received HTTP 200 from a replay endpoint.
- Observed 0 errors among rules that **ran**, while mandatory rules remained unexecuted.

Minimum completion requires: complete evidence, approved source/remediation action, proper revision numbering, idempotent audited replay, finalized required authorities, exact expected keyset parity, complete mandatory checks, policy-compliant handling of critical failures, downstream consumers reading the **matching output version**, and preservation of original deadlines.

## 2. Commonly Conflated Concepts

| Component | When Used | What It Does **Not** Prove on Its Own |
|---|---|---|
| **Technical DLQ** | Deserialization failure, broker outage, schema incompatibility blocking parsing/routing. | Business-rule violation or exclusion from expected business population. |
| **Business quarantine** | Policy-backed evidence of rule FAIL/conflict blocking downstream impact. | That source data has been fixed; cases can remain open for days. |
| **Pending/HOLD** | Unfinalized source manifest, reference dimension, late parent, or missing owner decision. | Confirmed invalid data; `UNKNOWN` ≠ `FAIL`. |
| **CHECK_ERROR** | SQL timeout, crash, missing permissions, or reference outage during checker execution. | Zero business violations; requires retry/incident handling. |
| **Expected missing event** | Authoritative expected key finalized yet raw lacks any receipt. | Presence of a raw payload for DLQ; requires a source-gap case/reconciliation. |
| **Correction** | Authoritative source value update preserving revisions and audit history. | Automatic compliance against newer references or snapshots. |
| **Replay** | Re-executing an event/correction via an idempotent operation. | “Exactly-once” external side effects or restored prior snapshots. |
| **Revalidation** | Re-running mandatory checks across candidate + required references/expected keys. | Publication readiness; release gating is a separate boundary. |
| **Publication** | Pointing consumers to an immutable verified output version. | That historical SLA breaches turned into PASS. |

### 2.1. Four Grains That Must Stay Distinct

~~~text
physical receipt =
  tenant + source + topic/partition/offset/epoch
  or durable database intake receipt_id

logical business identity =
  tenant + source + business_date + shipment_id

source revision identity =
  logical business identity + source_revision

external side-effect identity =
  domain operation ID + effect type + authorized version
~~~

Two receipts for the same logical shipment sharing revision and fingerprint → valid retry candidate. Same shipment and revision carrying **two differing fingerprints** → conflict requiring owner resolution. Two valid ascending revisions for the same shipment → correction history, not two shipments. Conversely, proving inventory wasn't deducted twice requires auditing the **side-effect ledger**, never raw receipt counts.

### 2.2. Root Cause vs Symptom Detection

An event carrying `quantity=-2` is a confirmed rule violation under positive-quantity rules. Yet the root cause could be negative UI entry, a sign-flipping producer mapper, bad warehouse feeds, or buggy downstream transforms. **Quarantine decisions** shield outputs; **RCA** locates the earliest faulty boundary; **corrective actions** patch that verified boundary. Never assign fault solely based on whichever pipeline hop happened to observe the anomaly.

### 2.3. Business Rule Contract for This Lab

Per `(tenant, source, business_date, shipment_id)`:

- `status='DELIVERED'` requires `delivered_qty` **non-NULL and strictly positive (`> 0`)**.
- `source_revision` is a positive integer; higher revisions denote legitimate corrections under the source contract and must preserve prior revision history.
- Each `(logical identity, source_revision)` permits at most **one canonical fingerprint**; exact retries sharing identical fingerprints may collapse in current projections.
- Delivered quantity must match the **Warehouse Management System (WMS) authoritative snapshot** for the same shipment, unit, and cutoff.
- `warehouse_id` must resolve against a finalized reference snapshot with temporal matching; unfinalized references emit `PENDING_REFERENCE`.
- The source manifest acts as the **independent expected-keyset authority**. Any finalized manifest shipment absent from raw remains missing.
- The SLA deadline for business date `2026-12-08` is `2026-12-09 08:00:00+07`. Late delivery leaves historical timeliness as FAIL regardless of clean later corrections.
- Critical quarantined rules block candidate acceptance; `PENDING` states must never escalate to PASS on retry counts or elapsed timeouts.

Production systems must codify units/currency, allowed delivery state transitions, revision semantics, warehouse SCD effective dates, WMS ownership, and retention instead of guessing from matching column names.

## 3. Synthetic Dataset: Matching Row Counts Masking Keyset Mismatches

### 3.1. Golden Fixture Designed to Defeat `COUNT`

Source `FULFILLMENT` holds a finalized manifest for tenant A: **8 expected shipment IDs** from `S101` to `S108`. Ingestion logs **11 physical receipts** spanning **8 observed distinct shipment IDs**: `S101...S107` and `S109`. Thus `observed_count = expected_count = 8`, yet **`S108` is missing and `S109` is extra**. This illustrates why count equality never proves completeness.

| Shipment | Physical receipt IDs | Revision(s) | Quantity | Issue |
| --- | --- | --- | --- | --- |
| **S101** | 1, 2 | r1, r1 | 1, 1 | Exact retry with identical fingerprint. |
| **S102** | 3 | r1 | SQL NULL | Missing required quantity for `DELIVERED`. |
| **S103** | 4 | r1 | −2 | Fails positive quantity validity rule. |
| **S104** | 5 | r1 | 5 | WMS authoritative quantity 4 → accuracy mismatch. |
| **S105** | 6, 7 | r1, r1 | 4, 5 | Same-revision conflicting fingerprints. |
| **S106** | 8, 9 | r1, r2 | 2, 3 | Legitimate correction candidate; current r2. |
| **S107** | 10 | r1 | 3 | Late by 2h and warehouse reference pending. |
| **S108** | none | — | expected 2 | Missing expected source ID; no raw receipt for DLQ. |
| **S109** | 11 | r1 | 1 | Unexpected extra source ID; routing investigation needed. |

**Initial routing rules:** `S102`/`S103`/`S104`/`S105`/`S109` hold confirmed reasons to quarantine; `S107` holds (`HOLD`) due to pending warehouse reference alongside confirmed timeliness breach; `S108` opens a `MISSING_EXPECTED` incident; `S101` and `S106` pass as current accepted **candidates** after checks. These dispositions reflect lab policy, not universal production defaults.

### 3.2. PostgreSQL: Immutable Raw Receipts Table

~~~sql
-- PostgreSQL 14+; run sequentially within a SINGLE lab session.
-- TEMP tables exist only for the duration of the creating session.
CREATE TEMP TABLE dq_shipment_receipt (
  receipt_id BIGINT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  shipment_id TEXT,
  source_revision INT,
  payload_fingerprint TEXT,
  status TEXT,
  delivered_qty BIGINT,
  unit TEXT,
  warehouse_id TEXT,
  event_at TIMESTAMPTZ,
  ingested_at TIMESTAMPTZ
);

INSERT INTO dq_shipment_receipt VALUES
 (1,'A','FULFILLMENT',DATE '2026-12-08',
  'S101',1,'fp101','DELIVERED',1,'PCS','W-A',
  TIMESTAMPTZ '2026-12-08 09:00+07',
  TIMESTAMPTZ '2026-12-08 09:01+07'),
 (2,'A','FULFILLMENT',DATE '2026-12-08',
  'S101',1,'fp101','DELIVERED',1,'PCS','W-A',
  TIMESTAMPTZ '2026-12-08 09:00+07',
  TIMESTAMPTZ '2026-12-08 09:02+07'),
 (3,'A','FULFILLMENT',DATE '2026-12-08',
  'S102',1,'fp102','DELIVERED',NULL,'PCS','W-A',
  TIMESTAMPTZ '2026-12-08 09:10+07',
  TIMESTAMPTZ '2026-12-08 09:11+07'),
 (4,'A','FULFILLMENT',DATE '2026-12-08',
  'S103',1,'fp103','DELIVERED',-2,'PCS','W-A',
  TIMESTAMPTZ '2026-12-08 09:20+07',
  TIMESTAMPTZ '2026-12-08 09:21+07'),
 (5,'A','FULFILLMENT',DATE '2026-12-08',
  'S104',1,'fp104','DELIVERED',5,'PCS','W-B',
  TIMESTAMPTZ '2026-12-08 09:30+07',
  TIMESTAMPTZ '2026-12-08 09:31+07'),
 (6,'A','FULFILLMENT',DATE '2026-12-08',
  'S105',1,'fp105a','DELIVERED',4,'PCS','W-B',
  TIMESTAMPTZ '2026-12-08 09:40+07',
  TIMESTAMPTZ '2026-12-08 09:41+07'),
 (7,'A','FULFILLMENT',DATE '2026-12-08',
  'S105',1,'fp105b','DELIVERED',5,'PCS','W-B',
  TIMESTAMPTZ '2026-12-08 09:40+07',
  TIMESTAMPTZ '2026-12-08 09:42+07'),
 (8,'A','FULFILLMENT',DATE '2026-12-08',
  'S106',1,'fp106r1','DELIVERED',2,'PCS','W-B',
  TIMESTAMPTZ '2026-12-08 09:50+07',
  TIMESTAMPTZ '2026-12-08 09:51+07'),
 (9,'A','FULFILLMENT',DATE '2026-12-08',
  'S106',2,'fp106r2','DELIVERED',3,'PCS','W-B',
  TIMESTAMPTZ '2026-12-08 09:50+07',
  TIMESTAMPTZ '2026-12-08 10:30+07'),
 (10,'A','FULFILLMENT',DATE '2026-12-08',
  'S107',1,'fp107','DELIVERED',3,'PCS','W-C',
  TIMESTAMPTZ '2026-12-08 06:00+07',
  TIMESTAMPTZ '2026-12-09 10:00+07'),
 (11,'A','FULFILLMENT',DATE '2026-12-08',
  'S109',1,'fp109','DELIVERED',1,'PCS','W-X',
  TIMESTAMPTZ '2026-12-08 11:00+07',
  TIMESTAMPTZ '2026-12-08 11:01+07');
~~~

To preserve investigation evidence, raw receipts have no `UNIQUE(shipment_id)` constraint and are never deleted on quarantine. `payload_fingerprint` here is a **synthetic label**, not a cryptographic hash. Production requires canonicalized payload bytes, hashing or keyed HMAC per data classification, schema/revision versions, key rotation, and collision rules. Raw payloads may carry PII: store them in an encrypted, access-audited vault rather than printing into findings or dashboards.

### 3.3. Independent Expected Scope vs Raw

~~~sql
CREATE TEMP TABLE dq_required_scope (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  required BOOLEAN NOT NULL,
  PRIMARY KEY(tenant_id,source_system,business_date)
);

INSERT INTO dq_required_scope VALUES
 ('A','FULFILLMENT',DATE '2026-12-08',TRUE),
 ('B','FULFILLMENT',DATE '2026-12-08',TRUE),
 ('C','FULFILLMENT',DATE '2026-12-08',TRUE);

CREATE TEMP TABLE dq_source_manifest (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  source_snapshot_id TEXT,
  manifest_state TEXT NOT NULL,
  expected_distinct_ids BIGINT,
  PRIMARY KEY(tenant_id,source_system,business_date)
);

INSERT INTO dq_source_manifest VALUES
 ('A','FULFILLMENT',DATE '2026-12-08',
  'SRC-S1','COMPLETE',8),
 ('B','FULFILLMENT',DATE '2026-12-08',
  NULL,'PENDING',NULL);

CREATE TEMP TABLE dq_expected_shipment (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  shipment_id TEXT NOT NULL,
  source_snapshot_id TEXT NOT NULL,
  PRIMARY KEY(
    tenant_id,source_system,business_date,
    source_snapshot_id,shipment_id
  )
);

INSERT INTO dq_expected_shipment
SELECT 'A','FULFILLMENT',DATE '2026-12-08',
       'S' || n::TEXT,'SRC-S1'
FROM generate_series(101,108) AS n;
~~~

Tenant B is a required source whose manifest is still `PENDING`; tenant C is required yet **has no manifest row at all**. Querying `FROM dq_shipment_receipt` alone drops both B and C silently. If an authoritative manifest declares `COMPLETE` with `expected=0`, then `observed=0` can be valid, yet `0/0` has no numerical percentage: display `N/A` while preserving source-finality proof.

### 3.4. WMS Truth and Warehouse Reference

~~~sql
CREATE TEMP TABLE dq_wms_truth (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  shipment_id TEXT NOT NULL,
  wms_qty BIGINT NOT NULL,
  unit TEXT NOT NULL,
  ref_snapshot_id TEXT NOT NULL,
  PRIMARY KEY(
    tenant_id,source_system,business_date,
    shipment_id,ref_snapshot_id
  )
);

INSERT INTO dq_wms_truth VALUES
 ('A','FULFILLMENT',DATE '2026-12-08','S101',1,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S102',2,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S103',2,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S104',4,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S105',4,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S106',3,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S107',3,'PCS','WMS-R1'),
 ('A','FULFILLMENT',DATE '2026-12-08','S108',2,'PCS','WMS-R1');

CREATE TEMP TABLE dq_warehouse_reference (
  tenant_id TEXT NOT NULL,
  warehouse_id TEXT NOT NULL,
  reference_snapshot_id TEXT NOT NULL,
  reference_state TEXT NOT NULL,
  valid_from DATE,
  valid_to DATE,
  PRIMARY KEY(tenant_id,warehouse_id,reference_snapshot_id)
);

INSERT INTO dq_warehouse_reference VALUES
 ('A','W-A','WH-R1','COMPLETE',
  DATE '2026-01-01',DATE '2027-01-01'),
 ('A','W-B','WH-R1','COMPLETE',
  DATE '2026-01-01',DATE '2027-01-01'),
 ('A','W-C','WH-R1','PENDING',NULL,NULL);
~~~

WMS quantities in `WMS-R1` are **assumed authoritative and complete** for expected tenant-A shipments in this fixture. Warehouse `W-C` in `WH-R1` remains `PENDING`, so we can neither validate S107's parent nor declare it a confirmed orphan. `S109`'s `W-X` lacks a parent row while `S109` is already an **unexpected source key**. Never drop one finding simply because another exists; record every finding per shipment, then derive overall disposition via explicit precedence.

### 3.5. Initial Golden Counts

~~~sql
SELECT COUNT(*) AS physical_receipts,
       COUNT(DISTINCT shipment_id) AS observed_distinct_ids,
       COUNT(DISTINCT (shipment_id,source_revision))
           AS observed_distinct_revisions,
       COUNT(*) FILTER (
         WHERE shipment_id IS NULL
       ) AS null_business_id_receipts
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08';
~~~

Expected:

~~~text
physical_receipts          = 11
observed_distinct_ids      = 8
observed_distinct_revisions= 9
null_business_id_receipts  = 0
manifest expected IDs      = 8
missing expected ID        = S108
unexpected extra ID        = S109
~~~

`COUNT(DISTINCT (shipment_id, source_revision))` uses PostgreSQL row-constructor syntax; do not assume cross-dialect portability. `COUNT DISTINCT` drops or alters NULL semantics across SQL engines; enforce dedicated rules for `shipment_id IS NULL` and `source_revision IS NULL`. In this fixture all present IDs and revisions are non-NULL.

**Central Trap:** `8 observed = 8 expected` is **`COUNT_MATCH_ONLY`**, never a PASS. Two sets of identical cardinality can hold completely different keys; divergence must be exposed via exact set comparisons.

## 4. Data Profiling and Exact Source Reconciliation

### 4.1. Bidirectional Reconciliation

~~~sql
WITH expected_ids AS (
  SELECT tenant_id,source_system,business_date,shipment_id
  FROM dq_expected_shipment
  WHERE tenant_id='A'
    AND source_system='FULFILLMENT'
    AND business_date=DATE '2026-12-08'
    AND source_snapshot_id='SRC-S1'
),
observed_ids AS (
  SELECT DISTINCT tenant_id,source_system,business_date,shipment_id
  FROM dq_shipment_receipt
  WHERE tenant_id='A'
    AND source_system='FULFILLMENT'
    AND business_date=DATE '2026-12-08'
    AND shipment_id IS NOT NULL
),
missing_ids AS (
  SELECT * FROM expected_ids EXCEPT SELECT * FROM observed_ids
),
extra_ids AS (
  SELECT * FROM observed_ids EXCEPT SELECT * FROM expected_ids
)
SELECT 'MISSING_EXPECTED' AS finding,shipment_id FROM missing_ids
UNION ALL
SELECT 'EXTRA_OBSERVED',shipment_id FROM extra_ids
ORDER BY finding,shipment_id;
~~~

Expected: exactly **two rows**: `MISSING_EXPECTED S108` and `EXTRA_OBSERVED S109`. Having tenant A's `SRC-S1 COMPLETE` anchors raw membership verdicts. When expected manifests are unfinalized, report `PENDING_SOURCE_FINALITY` instead of a confirmed gap; never build expected keys by aggregating raw receipts to “prove” completeness.

### 4.2. Surfacing Completely Silent Sources

~~~sql
WITH observed AS (
  SELECT tenant_id,source_system,business_date,
         COUNT(*) AS physical_receipts,
         COUNT(DISTINCT shipment_id) AS observed_ids
  FROM dq_shipment_receipt
  GROUP BY tenant_id,source_system,business_date
)
SELECT req.tenant_id,req.business_date,
       man.manifest_state,man.source_snapshot_id,
       man.expected_distinct_ids,
       COALESCE(obs.physical_receipts,0) AS physical_receipts,
       COALESCE(obs.observed_ids,0) AS observed_ids,
       CASE
         WHEN man.tenant_id IS NULL THEN 'MISSING_MANIFEST'
         WHEN man.manifest_state <> 'COMPLETE'
           THEN 'PENDING_SOURCE_FINALITY'
         WHEN man.expected_distinct_ids IS NULL
           THEN 'UNKNOWN_EXPECTED_COUNT'
         WHEN COALESCE(obs.observed_ids,0)
              = man.expected_distinct_ids
           THEN 'COUNT_MATCH_MUST_CHECK_KEYSET'
         ELSE 'COUNT_MISMATCH'
       END AS stage
FROM dq_required_scope AS req
LEFT JOIN dq_source_manifest AS man
  ON man.tenant_id=req.tenant_id
 AND man.source_system=req.source_system
 AND man.business_date=req.business_date
LEFT JOIN observed AS obs
  ON obs.tenant_id=req.tenant_id
 AND obs.source_system=req.source_system
 AND obs.business_date=req.business_date
WHERE req.required
ORDER BY req.tenant_id;
~~~

Expected: A shows `COUNT_MATCH_MUST_CHECK_KEYSET` (yet fails keyset parity), B shows `PENDING_SOURCE_FINALITY`, and C shows `MISSING_MANIFEST`. A cannot pass on count match alone; B and C cannot pass with `observed=0`: every required scope must appear in the evaluation plan **even when zero raw rows arrive**.

### 4.3. Detecting Exact Retries, Conflicts, and Corrections

~~~sql
SELECT shipment_id,source_revision,
       COUNT(*) AS physical_receipts,
       COUNT(DISTINCT payload_fingerprint)
         AS distinct_payloads,
       COUNT(*) FILTER (
         WHERE payload_fingerprint IS NULL
       ) AS null_fingerprint_receipts
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08'
GROUP BY shipment_id,source_revision
ORDER BY shipment_id,source_revision;
~~~

Reading at grain `(shipment_id, source_revision)`:

| Group | Receipts | Distinct fingerprints | Conclusion |
| --- | ---: | ---: | --- |
| S101/r1 | 2 | 1 | Exact retry candidate. |
| S105/r1 | 2 | 2 | Source revision conflict. |
| S106/r1 | 1 | 1 | Earlier revision. |
| S106/r2 | 1 | 1 | Correction candidate; verify source revision contract. |
| All other groups | 1 each | 1 | No conflict at this grain. |

Whenever `payload_fingerprint IS NULL`, never deduce exact retries from `COUNT(DISTINCT)` because SQL excludes NULLs from distinct fingerprint counts. Hash equivalence also requires canonicalization versions and collision controls; demo labels alone provide no cryptographic integrity.

### 4.4. Building Current Candidates After Isolating Conflicts

~~~sql
WITH per_revision AS (
  SELECT tenant_id,source_system,business_date,
         shipment_id,source_revision,
         COUNT(DISTINCT payload_fingerprint)
           AS fingerprint_count,
         COUNT(*) FILTER (
           WHERE payload_fingerprint IS NULL
         ) AS missing_fingerprints
  FROM dq_shipment_receipt
  WHERE tenant_id='A'
    AND source_system='FULFILLMENT'
    AND business_date=DATE '2026-12-08'
  GROUP BY tenant_id,source_system,business_date,
           shipment_id,source_revision
),
bad_shipment AS (
  SELECT DISTINCT tenant_id,source_system,business_date,shipment_id
  FROM per_revision
  WHERE shipment_id IS NULL
     OR source_revision IS NULL
     OR fingerprint_count <> 1
     OR missing_fingerprints > 0
),
nonconflicted AS (
  SELECT r.*
  FROM dq_shipment_receipt AS r
  WHERE r.tenant_id='A'
    AND r.source_system='FULFILLMENT'
    AND r.business_date=DATE '2026-12-08'
    AND r.shipment_id IS NOT NULL
    AND r.source_revision IS NOT NULL
    AND NOT EXISTS (
      SELECT 1 FROM bad_shipment AS b
      WHERE b.tenant_id=r.tenant_id
        AND b.source_system=r.source_system
        AND b.business_date=r.business_date
        AND b.shipment_id=r.shipment_id
    )
)
SELECT DISTINCT ON (
  tenant_id,source_system,business_date,shipment_id
)
  shipment_id,source_revision,receipt_id,
  status,delivered_qty,unit,warehouse_id,
  event_at,ingested_at
FROM nonconflicted
ORDER BY tenant_id,source_system,business_date,shipment_id,
         source_revision DESC,receipt_id DESC;
~~~

Output yields **7 current nonconflicted raw candidates**: S101, S102, S103, S104, S106, S107, and S109. They have not yet cleared the quality gate: S102 is NULL, S103 is negative, S104 fails accuracy, S107 is reference-pending/late, and S109 is unexpected. `DISTINCT ON` is PostgreSQL-specific; pick the highest revision **only** when permitted by the source revision contract rather than blindly trusting latest arrival. S105 remains an expected key under quarantine, never dropped from reconciliation.

### 4.5. Denominators at True Business Grain

~~~text
physical input receipts                    = 11
observed distinct raw shipment IDs         =  8
expected distinct shipment IDs             =  8
exact source keyset equality               = FALSE
distinct current nonconflicted candidates  =  7
current candidates also in expected set    =  6
confirmed acceptable initial current IDs  =  2
~~~

The two current IDs clearing critical rules in this fixture are `S101` and `S106`. The `2/8 = 25%` acceptance ratio comes from an **intentionally fault-laden fixture**, not a production target. `S107` matches WMS quantity yet lacks finalized warehouse reference, keeping it out of the usable set. `S109` is extra and excluded from expected denominators. Never fold quarantined extra IDs into expected business partitions.

## 5. All Six DATA_QUALITY Dimensions on the Same Event Set

### 5.1. Completeness: Expected Membership and Required Fields

Separate two distinct checks: **`S108` lacks any raw receipt** despite a finalized manifest; **`S102` has a raw receipt with NULL quantity**. They differ in grain and remediation.

~~~sql
SELECT shipment_id,receipt_id
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08'
  AND status='DELIVERED'
  AND delivered_qty IS NULL;
~~~

Expected: `S102/receipt 3`. `S108` **cannot** appear in a raw `IS NULL` query because no row exists to scan. Both source keyset anti-joins and field completeness checks are required; database `NOT NULL` constraints never guarantee the source emitted all expected business IDs.

### 5.2. Validity: Positive Quantities for DELIVERED

~~~sql
SELECT shipment_id,receipt_id,delivered_qty,
       CASE
         WHEN status IS NULL THEN 'MISSING_STATUS'
         WHEN status <> 'DELIVERED' THEN 'CHECK_STATUS_CONTRACT'
         WHEN delivered_qty IS NULL THEN 'MISSING_REQUIRED_QTY'
         WHEN delivered_qty <= 0 THEN 'INVALID_DELIVERED_QTY'
         ELSE 'PASS_QTY_VALIDITY'
       END AS qty_rule
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08'
ORDER BY receipt_id;
~~~

`S102` emits `MISSING_REQUIRED_QTY`; `S103` emits `INVALID_DELIVERED_QTY`. `S104` has positive quantity 5 and passes validity here **yet fails accuracy**. `S105` requires cross-receipt conflict checks beyond single-row validation. Non-`DELIVERED` statuses require domain-specific contracts; never default unknown statuses to `NOT_APPLICABLE`.

### 5.3. Accuracy: Authoritative Independent WMS Snapshot

~~~sql
-- Candidates selected after revision/conflict checks.
WITH current_candidate(shipment_id,delivered_qty,unit) AS (
  VALUES
    ('S101',1::BIGINT,'PCS'),
    ('S102',NULL::BIGINT,'PCS'),
    ('S103',-2::BIGINT,'PCS'),
    ('S104',5::BIGINT,'PCS'),
    ('S106',3::BIGINT,'PCS'),
    ('S107',3::BIGINT,'PCS'),
    ('S109',1::BIGINT,'PCS')
)
SELECT c.shipment_id,c.delivered_qty,w.wms_qty,
       CASE
         WHEN w.shipment_id IS NULL THEN 'UNKNOWN_WMS_REFERENCE'
         WHEN c.delivered_qty IS NULL THEN 'MISSING_QTY'
         WHEN c.unit IS DISTINCT FROM w.unit THEN 'UNIT_MISMATCH'
         WHEN c.delivered_qty IS DISTINCT FROM w.wms_qty
           THEN 'WMS_QTY_MISMATCH'
         ELSE 'PASS_ACCURACY'
       END AS accuracy
FROM current_candidate AS c
LEFT JOIN dq_wms_truth AS w
  ON w.tenant_id='A'
 AND w.source_system='FULFILLMENT'
 AND w.business_date=DATE '2026-12-08'
 AND w.shipment_id=c.shipment_id
 AND w.ref_snapshot_id='WMS-R1'
ORDER BY c.shipment_id;
~~~

`S104` quantity 5 diverges from WMS 4; `S102` is NULL, `S103` differs from truth; `S109` lacks WMS truth and is extra. `S101`/`S106`/`S107` match WMS values. `S105` never enters candidates due to same-revision conflict. Production must pin WMS snapshot finality, effective times, and units; missing WMS data during an outage emits `PENDING_REFERENCE`, not confirmed source accuracy failure.

### 5.4. Consistency: Warehouse Parent Must Reach Finality

~~~sql
SELECT r.shipment_id,r.warehouse_id,
       CASE
         WHEN w.warehouse_id IS NULL
           THEN 'UNKNOWN_PARENT_REFERENCE'
         WHEN w.reference_state <> 'COMPLETE'
           THEN 'PENDING_WAREHOUSE_REFERENCE'
         WHEN r.business_date < w.valid_from
           OR r.business_date >= w.valid_to
           THEN 'INVALID_EFFECTIVE_DATE'
         ELSE 'PASS_PARENT'
       END AS parent_state
FROM dq_shipment_receipt AS r
LEFT JOIN dq_warehouse_reference AS w
  ON w.tenant_id=r.tenant_id
 AND w.warehouse_id=r.warehouse_id
 AND w.reference_snapshot_id='WH-R1'
WHERE r.tenant_id='A'
  AND r.source_system='FULFILLMENT'
  AND r.business_date=DATE '2026-12-08'
ORDER BY r.receipt_id;
~~~

`S107/W-C` returns `PENDING_WAREHOUSE_REFERENCE`, not confirmed orphan. `S109/W-X` yields unknown parent alongside being an extra source ID. In production with Slowly Changing Dimensions, one child may match overlapping parent versions at the same effective timestamp; `matched_parent_versions > 1` is a consistency ambiguity never to be hidden via `LIMIT 1`.

### 5.5. Uniqueness: Exact Retries vs Revision Conflicts

`S101`'s two identical receipts are a delivery retry candidate; `S106`'s two authorized revisions are a correction candidate; `S105`'s matching revision with differing canonical payloads forces logical-shipment quarantine for owner triage. **Never infer double inventory deduction solely from raw duplicates**: verifying external side effects requires a stock-adjustment operation ledger tracking operation IDs and idempotent semantics.

### 5.6. Timeliness: Event Time, Ingest Time, and Usable Time

~~~sql
WITH policy AS (
  SELECT TIMESTAMPTZ '2026-12-09 08:00+07'
           AS original_deadline
)
SELECT r.shipment_id,r.event_at,r.ingested_at,
       EXTRACT(EPOCH FROM (r.ingested_at-r.event_at))
         AS ingest_lag_seconds,
       EXTRACT(EPOCH FROM (r.ingested_at-p.original_deadline))
         AS seconds_after_deadline
FROM dq_shipment_receipt AS r
CROSS JOIN policy AS p
WHERE r.tenant_id='A'
  AND r.source_system='FULFILLMENT'
  AND r.business_date=DATE '2026-12-08'
  AND r.shipment_id='S107';
~~~

`S107` exhibits **28 hours ingestion lag = 100,800 seconds**, arriving **2 hours past the original deadline = 7,200 seconds**. `verified_usable_at` sits even later while the reference remains pending; track usable timeliness separately. Later corrections/backfills making current records valid **must never overwrite** historical `on_time_at_original_deadline=FALSE`.

### 5.7. Multiple Findings, Single Case-Level Disposition

`S107` carries a confirmed timeliness `FAIL` plus a `PENDING` warehouse reference. Lab policy places current publication on `HOLD` until the reference finalizes and an owner decides on the late exception. Individual findings stay preserved in the rule ledger; never erase the late finding once the warehouse confirms. `HOLD` is a business disposition, not a SQL checker failure. If the SQL checker times out, log `CHECK_ERROR` on the execution attempt rather than quarantining data as verified invalid.

## 6. Routing Policy: Errors, Pending States, and Checker Failures

### 6.1. Priority Decision Matrix with Rationale

| Verified Condition | Case/Attempt State | Decision | Retry Same Raw Payload? |
| --- | --- | --- | --- |
| Unparseable payload; raw bytes intact | `TECHNICAL_DLQ` | Store byte hash, headers, broker coordinates; fix parser/schema. | Only after parser/contract fix. |
| `S102` `DELIVERED.qty=NULL` | `QUARANTINED` + `COMPLETE/FAIL` | Exclude from accepted set. | After authorized source correction arrives. |
| `S103` negative qty | `QUARANTINED` + `COMPLETE/FAIL` | Finding `INVALID_DELIVERED_QTY`. | Only after approved correction. |
| `S104` qty 5 vs WMS-R1=4 | `QUARANTINED` + `COMPLETE/FAIL` | Finding `WMS_QTY_MISMATCH`. | After verified source/reference fix. |
| `S105` same revision, two payloads | `QUARANTINED` + `COMPLETE/FAIL` | Refuse last-writer-wins; owner resolves conflict. | With valid new revision/waiver and audit. |
| `S107` W-C reference `PENDING` | `PENDING_REFERENCE` + `UNKNOWN` parent | `HOLD`; retain original timeliness `FAIL`. | Re-evaluate when reference finalizes. |
| `S108` source final yet expected raw absent | `MISSING_EXPECTED` | Source-gap case; **no raw DLQ**. | Request authoritative source replay. |
| `S109` observed outside expected keyset | `QUARANTINED_EXTRA` | Investigate tenant/route/manifest mismatch. | Only after scope resolution. |
| Source B manifest `PENDING` | `PENDING_SOURCE` | `HOLD` required source scope. | Wait for source finality. |
| Source C missing manifest | `MISSING_MANIFEST` | `HOLD` + alert source authority. | No event available to replay. |
| SQL timeout / network failure | `CHECK_ERROR` on **execution attempt** | `UNKNOWN`; block promotion, bounded retry. | Retry checker; do not classify data invalid. |
| All checks `COMPLETE/PASS` and source final | `CANDIDATE_READY` | Await global keysets/rules before publish. | No duplicate replay needed. |

Example precedence in the release gate: **confirmed critical `FAIL`, then `UNKNOWN` critical evidence, finally verified `PASS`**. Confirmed `FAIL` triggers `BLOCK` immediately, while an incomplete scan leaves `invalid_total` as `UNKNOWN`. `UNKNOWN` never equals error-free; unfinalized sources/references must not be labeled confirmed violations merely to populate dashboard counts.

### 6.2. Rule Findings, Evaluations, and Dispositions Are Three Separate Layers

~~~text
Rule findings:
  shipment=S107, rule=TIMELINESS, outcome=FAIL
  shipment=S107, rule=WAREHOUSE_PARENT, outcome=UNKNOWN

Rule evaluation:
  rule versions, eligible population, snapshots, state,
  exact counts if COMPLETE, CHECK_ERROR/PENDING otherwise

Case disposition:
  shipment=S107, state=PENDING_REFERENCE, release=HOLD
~~~

Storing only one `error_code` per case drops secondary findings and obscures why release stays on `HOLD` after fixing one issue. Keep all findings in the rule/evaluation ledger; compute case disposition via policy and owner sign-offs.

### 6.3. Partial Scans Must Never Report Complete

Suppose a scanner flags `S102`, `S103`, `S104`, then times out on SQL before reaching `S105`:

~~~text
measurement_state = PARTIAL_WITH_CONFIRMED_FAIL
known_violating_shipment_ids = {S102,S103,S104}
invalid_total = UNKNOWN
release_gate = BLOCKED (confirmed critical findings)
execution_attempt = CHECK_ERROR, retry according to policy
~~~

Never report `invalid_total=3` as the exact population count for that source snapshot. If the checker crashes before finding any violations, report `UNKNOWN/HOLD`, never `PASS`. This separates **data quality** from **quality-checker availability**.

## 7. Quarantine Envelopes: Preserving Evidence Needed for Repair and Replay

### 7.1. Mandatory Quarantine Fields

| Group | Essential Fields | Purpose |
| --- | --- | --- |
| **Source scope** | Tenant, source, business date, source snapshot/manifest ID. | Prevent cross-population/tenant confusion. |
| **Physical provenance** | Broker/topic/partition/offset/epoch or durable receipt ID, ingest timestamp. | Trace retries, offsets, and dropped messages. |
| **Logical identity** | Shipment ID, source revision, canonical key version. | Separate retries from corrections. |
| **Raw evidence** | Restricted raw payload URI, byte length, digest, schema ID, encryption ref. | Reproducibility without mutating raw inputs. |
| **Canonical evidence** | Canonicalization version and fingerprint. | Catch same-revision payload conflicts. |
| **Rule evidence** | Rule ID/version, policy, input/ref snapshots, observed/expected values, checked-at, attempt ID. | Explain why a case failed or is pending. |
| **Lifecycle** | Case ID, state, version, owner, detection/review timestamps, SLA. | Prevent races and assign accountability. |
| **Repair** | Source authority, approved correction ID, revision, reviewer, rollback plan. | Prohibit ad-hoc edits from unverified inputs. |
| **Replay** | Durable request ID, idempotency token, processor version, attempt/result. | Prevent duplicate external side effects. |
| **Security** | Data classification, authorized roles/purposes, retention, legal hold, erasure suppression. | Keep DLQs from turning into unbounded PII hoards. |

Keep immutable raw bytes in an encrypted evidence vault while storing only restricted pointers/hashes on quarantine cases. Retention, legal holds, GDPR/local privacy laws, and erasure rights require domain/security review rather than retaining raw payloads indefinitely for debugging. Upon lawful erasure, persist a **suppression tombstone**/audit record so replay controllers never resurrect deleted data from backups.

### 7.2. Illustrative JSON Envelope

~~~json
{
  "case_id": "QC-S105-R1-CONFLICT-S1",
  "case_type": "REVISION_CONFLICT",
  "tenant_id": "A",
  "source_system": "FULFILLMENT",
  "business_date": "2026-12-08",
  "shipment_id": "S105",
  "source_revision": 1,
  "source_snapshot_id": "SRC-S1",
  "receipt_refs": ["receipt:6", "receipt:7"],
  "raw_payload_refs": ["secure:raw-6", "secure:raw-7"],
  "canonical_fingerprints": ["fp105a", "fp105b"],
  "canonicalization_version": "synthetic-v1",
  "rule_id": "ONE_FINGERPRINT_PER_REVISION",
  "rule_version": 1,
  "policy_version": "DQ-P1",
  "measurement_state": "COMPLETE",
  "outcome": "FAIL",
  "reason_code": "SAME_REVISION_DIFFERENT_PAYLOAD",
  "state": "QUARANTINED",
  "owner_ref": "fulfillment-owner",
  "security_classification": "RESTRICTED",
  "approved_repair_id": null,
  "replay_request_id": null
}
~~~

`fp105a`/`fp105b` are demo labels, not cryptographic digests. Merely writing `"SRC-S1"` in JSON does not pin the actual source population. Production requires verifiable snapshot/manifest provenance, broker coordinates, or immutable upstream exports.

### 7.3. Missing-Gap Case `S108` Lacks Any Receipt

~~~json
{
  "case_id": "GAP-S108-S1",
  "case_type": "MISSING_EXPECTED",
  "shipment_id": "S108",
  "source_snapshot_id": "SRC-S1",
  "expected_manifest_ref": "manifest:A/FULFILLMENT/2026-12-08/S1",
  "raw_receipt_refs": [],
  "measurement_state": "COMPLETE",
  "outcome": "FAIL",
  "reason_code": "EXPECTED_BUSINESS_KEY_ABSENT",
  "state": "SOURCE_GAP_BLOCKED",
  "next_action": "REQUEST_AUTHORIZED_SOURCE_REPLAY"
}
~~~

Never fabricate a synthetic raw `S108` event defaulting `quantity=0` just to route it through a DLQ. Missing-gap cases require an **expected key verified by a finalized manifest** and an owner procedure tracing source outboxes/CDC logs. Missing-gap ledgers may live in separate tables from raw quarantine cases.

## 8. Lifecycle with Preconditions and Accountability

### 8.1. Standard State Machine

~~~text
DETECTED
  -> EVIDENCE_CAPTURED
  -> QUARANTINED (confirmed FAIL)
       -> REPAIR_PROPOSED
       -> REPAIR_APPROVED
       -> REPLAY_QUEUED
       -> REPLAYING
       -> REVALIDATING
       -> READY_TO_RELEASE
       -> RELEASED

DETECTED -> PENDING_EVIDENCE -> REVALIDATING
REVALIDATING -> QUARANTINED (still FAIL)
REVALIDATING -> PENDING_EVIDENCE (still UNKNOWN)
RELEASED -> REOPENED (new evidence/regression)
CHECK_ERROR is an execution-attempt state, not fake PASS
~~~

`CLOSED_NOT_DEFECT` applies when an owner confirms a faulty rule/checker and versions the policy, while preserving audit and sign-off. Block direct `QUARANTINED → RELEASED` admin jumps bypassing revalidation, and never flip `PENDING_EVIDENCE` to PASS simply because a timeout expired.

### 8.2. Transition Guards

| Transition | Preconditions | Responsible Authority |
| --- | --- | --- |
| `DETECTED → EVIDENCE_CAPTURED` | Case + raw/expected refs, rule, and snapshot provenance persisted. | Intake / evaluation service. |
| `EVIDENCE_CAPTURED → QUARANTINED` | Critical `COMPLETE/FAIL` or owner-reviewed policy decision. | DQ policy engine / steward. |
| `EVIDENCE_CAPTURED → PENDING_EVIDENCE` | Unfinalized source/reference or incomplete checker. | Rule orchestrator. |
| `QUARANTINED → REPAIR_PROPOSED` | Root-cause analysis and concrete owner-backed fix plan. | Source engineer / steward. |
| `REPAIR_PROPOSED → REPAIR_APPROVED` | Verified source truth, revision plan, security, tests/rollback signed off. | Domain / source owner. |
| `REPAIR_APPROVED → REPLAY_QUEUED` | Durable request + idempotency key + transactional outbox commit. | Trusted repair controller. |
| `REPLAY_QUEUED → REPLAYING` | Valid worker lease/fencing token and pinned versions. | Replay worker. |
| `REPLAYING → REVALIDATING` | Durable effects, coverage, and execution attempt recorded. | Replay worker + controller. |
| `REVALIDATING → READY_TO_RELEASE` | Mandatory rules complete, zero unwaived critical FAIL/UNKNOWN, keysets match. | DQ gate. |
| `READY_TO_RELEASE → RELEASED` | Versioned candidate promotion and signed release approval/audit. | Release authority. |
| `RELEASED → REOPENED` | Reference shift, source correction, or regression invalidates output. | Incident owner / policy engine. |

Any correction altering expected membership or rule policy typically demands a **new evaluation ID** over the updated population/snapshot. Never blend metrics from two snapshots inside one run as though representing one dataset.

### 8.3. State Versions, Fencing, and Optimistic Locking

Two owners inspecting `S105` concurrently might approve conflicting repairs A and B. An unguarded `UPDATE state='APPROVED' WHERE case_id=...` silently overwrites one decision. Require `state_version`, an approved change ref, and compare-and-set (CAS) updates so stale writes fail cleanly. Upon worker lease handover, fencing generations block stale workers from writing `RELEASED`.

## 9. PostgreSQL: Designing an Auditable Quarantine Ledger

### 9.1. Why a Single `error_records` Table Is Insufficient

A flat `(event_id, error_message, payload, status)` table lacks source snapshots, reference versions, rule provenance, and per-attempt audits; replay workers can silently pick latest data; manual status edits erase history; data defects get mixed with `CHECK_ERROR`. A minimal schema separates:

~~~text
raw receipt evidence (immutable)
  -> quarantine case (logical ID + snapshot + state)
  -> case-to-receipt links (0..N, including missing-source 0)
  -> rule finding/evaluation instances
  -> processing attempts
  -> repair proposal/approval
  -> transition audit + transactional outbox
  -> replay attempts and output quality verification
~~~

Raw receipts retain origin inputs; cases track lifecycles; attempts trace individual checker/replay runs; audit/outbox record state transitions. **Never let a quarantine table substitute for independent source manifests or the mandatory rule registry.**

### 9.2. Case Table and Case-to-Receipt Links

~~~sql
CREATE TEMP TABLE dq_quarantine_case (
  case_id TEXT PRIMARY KEY,
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  shipment_id TEXT NOT NULL,
  source_snapshot_id TEXT NOT NULL,
  case_type TEXT NOT NULL,
  state TEXT NOT NULL,
  state_version BIGINT NOT NULL DEFAULT 0,
  policy_version TEXT NOT NULL,
  owner_ref TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  last_transition_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  CHECK (state_version >= 0),
  UNIQUE (
    tenant_id,source_system,business_date,shipment_id,
    source_snapshot_id,case_type,policy_version
  )
);

CREATE TEMP TABLE dq_case_receipt (
  case_id TEXT NOT NULL REFERENCES dq_quarantine_case(case_id),
  receipt_id BIGINT NOT NULL REFERENCES dq_shipment_receipt(receipt_id),
  PRIMARY KEY(case_id,receipt_id)
);
~~~

Human-readable case IDs help learning in the lab; production prefers deterministic opaque IDs derived from length-prefixed canonical tuples / HMAC or stable UUIDs paired with unique semantic DB constraints. **Never** use standalone `shipment_id` as a global unique key: identical IDs span tenants, sources, dates, snapshots, and policy versions.

### 9.3. Findings, Execution Attempts, Audits, and Outbox

~~~sql
CREATE TEMP TABLE dq_rule_finding (
  finding_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES dq_quarantine_case(case_id),
  evaluation_id TEXT NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INT NOT NULL,
  input_snapshot_id TEXT NOT NULL,
  reference_snapshot_id TEXT,
  measurement_state TEXT NOT NULL,
  outcome TEXT NOT NULL,
  reason_code TEXT NOT NULL,
  evidence_ref TEXT NOT NULL,
  checked_at TIMESTAMPTZ NOT NULL,
  UNIQUE(evaluation_id,rule_id,reason_code,case_id)
);

CREATE TEMP TABLE dq_case_attempt (
  attempt_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES dq_quarantine_case(case_id),
  attempt_type TEXT NOT NULL,
  worker_generation BIGINT NOT NULL,
  input_snapshot_id TEXT NOT NULL,
  processor_version TEXT NOT NULL,
  started_at TIMESTAMPTZ NOT NULL,
  ended_at TIMESTAMPTZ,
  execution_state TEXT NOT NULL,
  error_code TEXT,
  diagnostic_ref TEXT
);

CREATE TEMP TABLE dq_case_audit (
  audit_event_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES dq_quarantine_case(case_id),
  from_state TEXT NOT NULL,
  to_state TEXT NOT NULL,
  new_state_version BIGINT NOT NULL,
  actor_ref TEXT NOT NULL,
  decision_ref TEXT NOT NULL,
  occurred_at TIMESTAMPTZ NOT NULL,
  UNIQUE(case_id,new_state_version)
);

CREATE TEMP TABLE dq_case_outbox (
  outbox_event_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL REFERENCES dq_quarantine_case(case_id),
  state_version BIGINT NOT NULL,
  event_type TEXT NOT NULL,
  protected_payload_ref TEXT NOT NULL,
  delivery_state TEXT NOT NULL DEFAULT 'PENDING',
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  delivered_at TIMESTAMPTZ,
  UNIQUE(case_id,state_version,event_type)
);
~~~

Production adds ACL/tenant row-level security, retention/partitioning, schema migrations, append-only audit grants, transaction/pool tuning, query-aligned indexes, foreign keys, and throughput budgets. Even privileged admins should not freely edit or purge audits. Outbox `delivered_at` confirms **message delivery**, not consumer/external side-effect idempotency; receivers still need an inbox/dedup table.

### 9.4. Seeding the Fixture's Seven Case Identities

~~~sql
INSERT INTO dq_quarantine_case (
  case_id,tenant_id,source_system,business_date,
  shipment_id,source_snapshot_id,case_type,
  state,policy_version,owner_ref
) VALUES
 ('Q-S102','A','FULFILLMENT',DATE '2026-12-08',
  'S102','SRC-S1','MISSING_QTY','QUARANTINED','DQ-P1','dq-steward'),
 ('Q-S103','A','FULFILLMENT',DATE '2026-12-08',
  'S103','SRC-S1','INVALID_QTY','QUARANTINED','DQ-P1','dq-steward'),
 ('Q-S104','A','FULFILLMENT',DATE '2026-12-08',
  'S104','SRC-S1','WMS_MISMATCH','QUARANTINED','DQ-P1','fulfillment-owner'),
 ('Q-S105','A','FULFILLMENT',DATE '2026-12-08',
  'S105','SRC-S1','REVISION_CONFLICT','QUARANTINED','DQ-P1','fulfillment-owner'),
 ('Q-S107','A','FULFILLMENT',DATE '2026-12-08',
  'S107','SRC-S1','REFERENCE_PENDING','PENDING_EVIDENCE','DQ-P1','warehouse-steward'),
 ('Q-S108','A','FULFILLMENT',DATE '2026-12-08',
  'S108','SRC-S1','MISSING_EXPECTED','SOURCE_GAP_BLOCKED','DQ-P1','source-owner'),
 ('Q-S109','A','FULFILLMENT',DATE '2026-12-08',
  'S109','SRC-S1','EXTRA_UNEXPECTED','QUARANTINED','DQ-P1','source-owner');

INSERT INTO dq_case_receipt VALUES
 ('Q-S102',3),
 ('Q-S103',4),
 ('Q-S104',5),
 ('Q-S105',6),('Q-S105',7),
 ('Q-S107',10),
 ('Q-S109',11);
~~~

`S108` holds **zero** receipt links yet carries expected manifest evidence. `S105` holds **two** physical receipts under one logical case. `S107` stays `PENDING_EVIDENCE` rather than confirmed invalid parent. These inserts simulate post-triage state; production creates cases **atomically inside the same transaction as durable evidence, findings, and transition audits**.

### 9.5. Counting Cases by State Rather Than Physical Receipts

~~~sql
SELECT c.state,c.case_type,
       COUNT(DISTINCT c.case_id) AS logical_cases,
       COUNT(cr.receipt_id) AS linked_physical_receipts
FROM dq_quarantine_case AS c
LEFT JOIN dq_case_receipt AS cr ON cr.case_id=c.case_id
GROUP BY c.state,c.case_type
ORDER BY c.state,c.case_type;
~~~

Total: **7 logical cases**, **7 linked physical receipts** (2 for `S105`, 0 for `S108`). Never confuse total linked receipts with distinct invalid expected IDs, and never add extra `S109` into expected denominator 8. Having `COUNT(cr.receipt_id)=0` on source gaps is normal and never means the case is empty.

### 9.6. Recording Findings With Provenance: Multiple Reasons per Case

~~~sql
INSERT INTO dq_rule_finding VALUES
 ('F-S102','Q-S102','EV-S1','DELIVERED_QTY_REQUIRED',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'MISSING_REQUIRED_QTY','secure:reason-S102',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S103','Q-S103','EV-S1','DELIVERED_QTY_POSITIVE',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'INVALID_DELIVERED_QTY','secure:reason-S103',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S104','Q-S104','EV-S1','WMS_QTY_MATCH',1,
  'SRC-S1','WMS-R1','COMPLETE','FAIL',
  'WMS_QTY_MISMATCH','secure:reason-S104',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S105','Q-S105','EV-S1','REVISION_FINGERPRINT_UNIQUE',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'SAME_REVISION_DIFFERENT_PAYLOAD','secure:reason-S105',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S107-PARENT','Q-S107','EV-S1','WAREHOUSE_PARENT',1,
  'SRC-S1','WH-R1','PENDING','UNKNOWN',
  'PENDING_WAREHOUSE_REFERENCE','secure:reason-S107-parent',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S107-LATE','Q-S107','EV-S1','INGEST_ON_TIME',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'LATE_AFTER_ORIGINAL_DEADLINE','secure:reason-S107-late',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S108','Q-S108','EV-S1','SOURCE_KEYSET',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'MISSING_EXPECTED_KEY','secure:manifest-S1-S108',
  TIMESTAMPTZ '2026-12-09 11:00+07'),
 ('F-S109','Q-S109','EV-S1','SOURCE_KEYSET',1,
  'SRC-S1',NULL,'COMPLETE','FAIL',
  'EXTRA_UNEXPECTED_KEY','secure:reason-S109',
  TIMESTAMPTZ '2026-12-09 11:00+07');
~~~

Expected: **8 findings across 7 cases** because `S107` emits two rule outcomes. `COMPLETE` applies per individual rule/case here; **it does not prove** all mandatory dataset rules executed. Aggregate completion metrics live in a dedicated evaluation ledger keyed against the expected rule registry.

## 10. Durable Intake, Transactions, and Outbox

### 10.1. Ingestion Must Never Drop Raw Inputs Just Because Rules Fail

~~~text
1. Receive broker message or batch source row.
2. Validate minimal trusted envelope and source identity.
3. Persist immutable raw receipt, coordinates and digest.
4. Evaluate DQ rules against pinned policy/reference snapshots.
5. Persist findings, cases, routing decisions and outbox events.
6. Commit local durable transaction.
7. Only then acknowledge broker offset/checkpoint.
8. Reconcile retries by unique physical and semantic identities.
~~~

A business rule `FAIL` is never justification for silently dropping an event or throwing an exception into an infinite retry storm without durable progress. If the DB commit fails, withhold the broker ACK; upon restart, idempotent intake protects evidence. Conversely, ACKing offsets before durable commits risks permanently losing records on crash.

### 10.2. Physical Identity in Kafka

~~~text
broker cluster
topic generation or topic ID
topic and partition
offset
source snapshot/log epoch
raw payload digest
processing attempt ID (separate dimension)
~~~

Cluster + topic identity + partition + offset uniquely locates a Kafka record in the active log, yet topic recreations or cluster migrations can reuse offsets, demanding generation or broker-supplied identities. Processing attempt IDs differ from physical receipt IDs because one message may be evaluated multiple times. CDC/RDBMS connectors rely on source transaction-log coordinates (LSN/binlog epoch).

### 10.3. Unique Intake Coordinates and Digest Integrity

~~~sql
CREATE TEMP TABLE dq_intake_position (
  cluster_ref TEXT NOT NULL,
  topic_identity TEXT NOT NULL,
  partition_no INT NOT NULL,
  record_offset BIGINT NOT NULL,
  raw_digest TEXT NOT NULL,
  receipt_id BIGINT NOT NULL
    REFERENCES dq_shipment_receipt(receipt_id),
  PRIMARY KEY(
    cluster_ref,topic_identity,partition_no,record_offset
  ),
  UNIQUE(receipt_id)
);

INSERT INTO dq_intake_position VALUES
 ('lab-kafka','fulfillment-generation-1',0,101,'digest-demo-1',1),
 ('lab-kafka','fulfillment-generation-1',0,102,'digest-demo-2',2),
 ('lab-kafka','fulfillment-generation-1',0,103,'digest-demo-3',3)
ON CONFLICT DO NOTHING;
~~~

`ON CONFLICT DO NOTHING` illustrates transport replay deduplication only: production must **re-read the stored digest and receipt identity** on conflict. Seeing identical physical coordinates with differing payload bytes is an integrity/security alert never to swallow silently. Raw receipts and intake positions must commit in one DB transaction prior to source ACK.

### 10.4. Atomic State Transitions via CAS, Audit, and Outbox

After RCA confirms evidence, a steward proposes transitioning `S105` from `QUARANTINED → REPAIR_PROPOSED`. The SQL CTE writes audit and outbox rows **only if** state and version match:

~~~sql
BEGIN;

WITH moved AS (
  UPDATE dq_quarantine_case
  SET state='REPAIR_PROPOSED',
      state_version=state_version+1,
      last_transition_at=clock_timestamp()
  WHERE case_id='Q-S105'
    AND state='QUARANTINED'
    AND state_version=0
  RETURNING case_id,state_version
),
audited AS (
  INSERT INTO dq_case_audit (
    audit_event_id,case_id,from_state,to_state,
    new_state_version,actor_ref,decision_ref,occurred_at
  )
  SELECT 'AUD-S105-1',case_id,
         'QUARANTINED','REPAIR_PROPOSED',
         state_version,'fulfillment-steward',
         'secure:review-S105',clock_timestamp()
  FROM moved
  RETURNING case_id
)
INSERT INTO dq_case_outbox (
  outbox_event_id,case_id,state_version,
  event_type,protected_payload_ref
)
SELECT 'OUT-S105-1',moved.case_id,moved.state_version,
       'CASE_REPAIR_PROPOSED','secure:outbox-S105-1'
FROM moved
JOIN audited USING (case_id);

COMMIT;
~~~

Expected: case transitions `state_version 0→1`, producing one audit row and one outbox event. If a concurrent transition already bumped the version, `moved` returns 0 rows and emits no outbox row; callers must check `RETURNING`/affected counts and surface conflicts instead of falsely confirming transitions. Authorization and transition policies must be enforced externally; lab strings carry no authentication weight.

### 10.5. At-Least-Once Outbox Delivery Requires Idempotent Receivers

~~~sql
-- PostgreSQL: polling 10 pending events only.
-- A production dispatcher requires claim/lease transactions and ACKs.
SELECT outbox_event_id,case_id,state_version,
       event_type,protected_payload_ref
FROM dq_case_outbox
WHERE delivery_state='PENDING'
ORDER BY created_at,outbox_event_id
LIMIT 10
FOR UPDATE SKIP LOCKED;
~~~

Run `FOR UPDATE SKIP LOCKED` inside short worker transactions that **claim** work and commit promptly rather than holding DB locks across slow HTTP calls. Mark delivery status once acknowledged; crashes between publish and ACK trigger redelivery. Downstream consumers/inboxes must deduplicate on `outbox_event_id` and business idempotency keys; an outbox does not magically make remote side effects exactly-once.

### 10.6. Kafka Transactions and PostgreSQL Transactions Span Different Boundaries

Kafka transactional read-process-write plus offsets achieves Kafka-visible exactly-once semantics strictly within one cluster when consumer isolation levels are tuned properly. However, a Kafka transaction **rarely spans PostgreSQL and external WMS side effects atomically**.

~~~text
Kafka receive
  -> PostgreSQL transaction:
       raw receipt + finding/case + outbox
  -> commit PostgreSQL
  -> ack Kafka offset
  -> async outbox dispatch with retries
  -> idempotent consumer inbox/operation ledger
~~~

Crashing after DB commit before offset ACK causes Kafka redelivery; unique physical coordinates and case IDs deduplicate safely. Crashing before DB commit triggers clean retry since offsets stayed unacked. ACKing Kafka prior to DB commit risks **losing raw records and findings** permanently. Never claim “exactly-once stock adjustment” solely from Kafka transactional producers.

### 10.7. Database Transactions Do Not Eliminate All Race Conditions

Concurrent workers may attempt creating cases for identical semantic keys. Unique constraints stop duplicate cases under matching snapshots/types/policies, yet upon conflict a worker must **verify payload/finding parity** instead of blindly ignoring via `DO NOTHING`. Two-step “SELECT then INSERT” patterns invite TOCTOU races; use unique constraints, transactional upserts, and CAS. Whenever source revisions advance between scanning and publishing, pin snapshots or cut a new evaluation version rather than mixing populations.

## 11. Remediation Transactions: Authority and Repair Proposals

### 11.1. Repair Proposals vs Mutating Raw Records in Place

The owner verifies from `WMS-R1` that `S102` truly shipped quantity 2. A repair proposal captures source evidence and the proposed revision, yet only source-authorized producers/controllers may emit corrections. **Never** run `UPDATE dq_shipment_receipt SET delivered_qty=2 WHERE shipment_id='S102'`, which erases the NULL evidence and breaks replay determinism.

~~~sql
CREATE TEMP TABLE dq_repair_proposal (
  repair_id TEXT PRIMARY KEY,
  case_id TEXT NOT NULL
    REFERENCES dq_quarantine_case(case_id),
  source_authority_ref TEXT NOT NULL,
  new_source_revision INT,
  correction_payload_ref TEXT NOT NULL,
  correction_digest TEXT NOT NULL,
  proposal_reason TEXT NOT NULL,
  approval_state TEXT NOT NULL,
  approved_by_ref TEXT,
  approved_at TIMESTAMPTZ,
  expected_input_snapshot_id TEXT NOT NULL,
  policy_version TEXT NOT NULL,
  CHECK (
    approval_state <> 'APPROVED'
    OR (approved_by_ref IS NOT NULL AND approved_at IS NOT NULL)
  )
);

INSERT INTO dq_repair_proposal VALUES
 ('REP-S102','Q-S102','fulfillment-owner',
  2,'secure:correction-S102-rev2','digest-demo-S102',
  'Correct missing delivered quantity using authoritative WMS',
  'PROPOSED',NULL,NULL,'SRC-S1','DQ-P1');
~~~

This is not yet an `APPROVED` repair. Production must verify authenticated domain owners, roles/scopes, current source revisions, request expirations, encrypted payload evidence, retention/erasure flags, and code/policy versions. Lab authority strings carry no cryptographic weight.

### 11.2. Each Defect Category Requires a Tailored Fix

| Case | Valid Remediation | Pre-Replay Requirements |
| --- | --- | --- |
| Q-S102 | Source emits authorized revision 2 qty 2. | WMS-R1 verified, owner sign-off, raw r1 retained. |
| Q-S103 | Source revision 2 qty 2 after resolving negative mapping. | Confirm not a valid return/adjustment. |
| Q-S104 | Source revision 2 qty 4 or reference update if WMS erred. | Independent truth and effective dates verified. |
| Q-S105 | Owner resolves revision 1 conflict, emits fenced revision 2. | Retain both r1 raws; log authorized decision. |
| Q-S107 | W-C warehouse reference finalizes; apply lateness policy. | Historical SLA `FAIL` preserved. |
| Q-S108 | Producer replays missing expected event or approved manifest fix. | Audit original gap, provenance, and timing. |
| Q-S109 | Trace extra key caused by wrong route/tenant/manifest. | Never reassign tenants without authorization. |

CDC tables, compacted Kafka topics, and event-sourced logs enforce distinct revision semantics. This lab assumes monotonic revisions; production operators must never bump revision numbers arbitrarily downstream simply because they hold SQL write access.

### 11.3. Resolving Source vs WMS Reference Contradictions

On `S104`, producer reports 5 while `WMS-R1` reports 4. Before fixing:

1. Confirm WMS snapshot finality and effective cutoff align with the shipment.
2. Confirm full tenant/source/shipment identity, unit `PCS`, signed quantity, and warehouse.
3. Check whether WMS holds a newer `R2` revision or an unsynced upstream invoice/store edit.
4. Obtain a domain owner verdict declaring which source is authoritative alongside RCA evidence.
5. If WMS erred, issue a **new reference snapshot/version** and re-evaluate impacted scopes.
6. If the producer erred, emit an audited source correction revision.

Never guess between conflicting sources; disputed values stay `PENDING_OWNER_REVIEW` rather than introducing new errors.

### 11.4. Source Approval and Separation of Duties

Data stewards may propose repairs; source/domain owners certify business truth. High-impact feeds enforce dual control separating proposers, approvers, deployers, and security/privacy reviewers. Rule engines and AI helpers can draft candidate patches, yet never alter authoritative shipment/inventory records from unverified user inputs. Approvals record authenticated principals, scopes, purposes, change tickets, expirations, tests, and rollback steps.

### 11.5. Stale Repair Plans Must Not Dispatch

If the source already advanced to `SRC-S2` and `S102` was resolved, a proposal anchored on `SRC-S1` is stale. Controllers verify current source generation, case `state_version`, active source revision, policy, retention/erasure state, and replay purpose — rejecting mismatches as **`STALE_REPAIR_PLAN`** for rebasing instead of overwriting newer values.

## 12. Replay and Reprocessing: Accurate Data, Correct State, Single Side Effect

### 12.1. Four Distinct Operations Requiring Precise Naming

| Operation | Effect | Risk if Misnamed |
| --- | --- | --- |
| **Re-evaluate** | Re-run rules over the exact same immutable snapshot. | Silent policy/reference changes break cross-run comparability. |
| **Reprocess** | Re-apply transforms/quality rules over pinned raw receipts. | Does not repair broken raw payloads. |
| **Source correction/replay** | Producer emits authorized new revision or resends missing event. | Risks duplicate side effects if operation IDs aren't stable. |
| **Backfill/rebuild** | Rebuild historical partitions/candidates and publish new versions. | Must never erase immutable history or SLA breaches. |

`S102` NULL cannot be “fixed” by replaying identical invalid raw records under rule v1; it awaits an authorized producer correction or approved missing-data policy. `S108` missing source demands **producer outbox/CDC replay** because no raw receipt exists. `S107` lacking warehouse reference finality needs only **re-evaluation** once `WH-R2` finalizes if the payload itself is sound.

### 12.2. Replay Request Identity vs Execution Attempt Identity

~~~text
replay_request_id =
  stable semantic request (case, correction, target input snapshot,
                           processor/rule versions, purpose)

replay_attempt_id =
  a unique run/worker execution of that request

business_effect_id =
  source-authorized operation identity for external stock update
~~~

One request may span attempts 1, 2, 3 across crashes without triggering three warehouse stock deductions. A new request carrying a different scope or policy typically creates a **new evaluation version** even for the same source event ID. Privacy erasure or retention expiry permanently blocks replay requests or forces manual review.

### 12.3. Tables for Replays and Business Side Effects

~~~sql
CREATE TEMP TABLE dq_replay_request (
  replay_id TEXT PRIMARY KEY,
  repair_id TEXT NOT NULL
    REFERENCES dq_repair_proposal(repair_id),
  target_input_snapshot TEXT NOT NULL,
  processor_version TEXT NOT NULL,
  policy_version TEXT NOT NULL,
  replay_purpose TEXT NOT NULL,
  request_state TEXT NOT NULL,
  worker_generation BIGINT NOT NULL DEFAULT 0,
  result_evaluation_ref TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  UNIQUE(
    repair_id,target_input_snapshot,processor_version,
    policy_version,replay_purpose
  )
);

CREATE TEMP TABLE dq_business_effect_ledger (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_operation_id TEXT NOT NULL,
  effect_type TEXT NOT NULL,
  authoritative_effect_ref TEXT NOT NULL,
  effect_state TEXT NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
  PRIMARY KEY(
    tenant_id,source_system,business_operation_id,effect_type
  )
);
~~~

`dq_business_effect_ledger` illustrates identity uniqueness only. Real external stock/WMS side effects demand atomic idempotent inboxes inside the **actual inventory system**; a local table inside the DQ database cannot verify WMS executed once. Analytics pipelines should support **replaying evaluation/serving candidates with zero external side effects** as the safe default.

### 12.4. Phased Safe Replay Protocol

~~~text
PREPARE
  verify repair APPROVED, signed authority and current case version
  verify privacy suppression/retention and tenant scope
  pin raw/correction payload, input/reference/policy snapshots
  derive stable replay_request_id, idempotency key

CLAIM
  acquire worker lease with fencing generation
  mark replay attempt RUNNING, record worker/version/started_at

EXECUTE
  read immutable source/correction evidence
  validate schema/identity/current revision and source truth
  rebuild deterministic candidate in isolated staging
  persist findings and per-key processing result idempotently

VERIFY
  run mandatory six-dimensional rules over full expected scope
  compare source-to-candidate exact business keysets
  retain historical timeliness and old evaluation snapshots
  record COMPLETE/FAIL/PENDING/CHECK_ERROR explicitly

COMMIT
  persist new candidate/evaluation version and approval evidence
  mark request complete atomically with accepted chunk checkpoint
  publish versioned pointer only when global gates pass
~~~

If source `S2` advances to `S3` mid-execution after `PREPARE`, workers must stay pinned to the immutable snapshot or abort and rebase. Partial replays never report `COMPLETE`; missing `S108` never vanishes simply because all seven observed records reprocessed cleanly.

### 12.5. Crash Scenarios and Required Recovery

| Crash Point | Leftover State | Recovery |
| --- | --- | --- |
| Before raw durable | No receipt or case. | Kafka/source retries; offset still unacked. |
| Raw committed, before case | Receipt exists yet mandatory evaluation missing. | Reconcile inbox/work manifest; schedule missing check. |
| Case + outbox committed, before dispatch | Outbox row stays `PENDING`. | Dispatcher retries safely. |
| Outbox sent, before delivered mark | Receiver may have processed it. | Resend same event ID; receiver deduplicates. |
| Repair `APPROVED`, before replay | Durable approved request intact. | Worker claims under valid lease. |
| Replay writes 5/8 rows then crashes | Partial staging / chunk checkpoints. | Idempotent re-run of missing chunks + full reconciliation. |
| Worker A times out, B gets lease; A wakes up | Stale worker holds old token. | Fencing generation rejects A's writes. |
| Candidate built, before global gate | Unpublished candidate version. | Revalidate mandatory scope; block publication. |
| Pointer published, notification failed | Consumers may see new version. | Retry notification outbox without redoing effects. |
| Source fixed after deadline | Current values clean; historical SLA breached. | Keep both evaluations; never rewrite original deadline. |

### 12.6. Checkpoints Must Never Outrun Findings

Broken pattern:

~~~text
process receipts [1..500]
persist cursor=500
crash before findings for receipt470 are durable
restart from receipt501
receipt470 never receives DQ finding
~~~

Correct approach: persist **chunk outcomes + findings + cursor** atomically inside one local DB transaction, or enforce idempotent outbox/inbox protocols plus reconciliation. Across separate source/output databases where single transactions cannot span both, enforce snapshot pinning, effect ledgers, replayability, and full verification. `last_cursor=500` tracks **technical progress**, never proving “500/500 required business IDs PASS”.

### 12.7. Keyset Pagination and Group Boundaries

~~~sql
-- PostgreSQL: deterministic pagination by unique physical ID.
SELECT receipt_id,shipment_id,source_revision
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08'
  AND receipt_id > 5
ORDER BY receipt_id
LIMIT 3;
~~~

Returns receipt IDs 6, 7, 8 on the fixture. Chunking by physical receipt ID can split `S101` retries or `S105` conflicts across **separate chunks**. Never sum per-chunk `COUNT(DISTINCT shipment_id)` into a global unique count; shard by canonical business key or run durable per-key/global SQL reconciliation. Paginating a mutable live table also risks skipping back-inserted smaller IDs; read from immutable pinned snapshots.

### 12.8. Late Source Corrections Must Open a New Evaluation

Suppose the producer issues `SRC-S2` containing `S102/r2 qty 2`, `S103/r2 qty 2`, `S104/r2 qty 4`, `S105/r2 qty 4`, and `S108/r1 qty 2`, while warehouse reference `W-C` finalizes in `WH-R2`. That forms a **candidate repair plan**, never self-verifying completion:

- `S105/r1` conflicting raws persist in history; owner-approved supersession is required rather than letting `r2` erase r1.
- `S108` arrived past the original deadline: `S1`'s historical completeness and timeliness remain `FAIL`.
- `S109` raw extra still requires source routing resolution/quarantine rather than quiet deletion or tenant reassignment.
- `S107` was late in `S1`; `WH-R2` turns current consistency to `PASS` while keeping historical timeliness `FAIL`.
- All mandatory rules re-execute over `SRC-S2`/`WMS-R1`/`WH-R2`/approved policy without mixing `SRC-S1` and `SRC-S2` outcomes.

Managing multiple snapshots inside **one** append-only table requires explicit **`snapshot-to-receipt` membership tables** or immutable partitions/exports; filtering solely by `WHERE business_date=...` fails to isolate `SRC-S1` once `SRC-S2` rows arrive. The initial lab state captures `SRC-S1` before corrections append — a critical invariant to preserve.

## 13. Java 17+: Value Objects and Deterministic Rule Evaluation

### 13.1. Trusted Scope vs Raw Shipment Content

A `DqScope` supplied by an authenticated/authorized controller:

~~~java
import java.time.LocalDate;

public record DqScope(
        String tenantId,
        String sourceSystem,
        LocalDate businessDate,
        String sourceSnapshotId,
        String policyVersion) {

    public DqScope {
        require(tenantId,"tenantId");
        require(sourceSystem,"sourceSystem");
        require(sourceSnapshotId,"sourceSnapshotId");
        require(policyVersion,"policyVersion");
        if (businessDate == null) {
            throw new IllegalArgumentException(
                "businessDate required");
        }
    }

    private static void require(String s,String key) {
        if (s == null || s.isBlank()) {
            throw new IllegalArgumentException(
                key + " required");
        }
    }
}
~~~

A valid DTO **does not replace** a security context. A caller passing `tenantId="A"` must never gain unauthorized read/write access to A. Queries must bind full scope, enforce roles/purposes, and leverage row-level security where applicable without logging raw tenant/user identifiers into shared streams.

### 13.2. Raw DTOs Must Retain SQL NULLs to Surface Defects

~~~java
import java.time.Instant;

public record ShipmentRow(
    String shipmentId,
    Integer sourceRevision,
    String payloadFingerprint,
    String status,
    Long deliveredQty,
    String unit,
    String warehouseId,
    Instant eventAt,
    Instant ingestedAt) {
}
~~~

Fields stay nullable because **raw inputs are the subject under inspection**, not validated domain objects. Never throw an unchecked NPE on `deliveredQty=null` and discard the event: emit findings, quarantine, and keep raw evidence. Core routing envelope fields (tenant, source, receipt ID) belong at the trusted envelope parser, routing failures to restricted technical DLQs.

### 13.3. JDBC Mapping Must Not Convert Numeric NULLs to Zero

~~~java
import java.sql.ResultSet;
import java.sql.SQLException;

public final class ShipmentJdbcMapper {
    private ShipmentJdbcMapper() {}

    public static Long nullableLong(
            ResultSet rs,String column) throws SQLException {
        long value = rs.getLong(column);
        return rs.wasNull() ? null : value;
    }

    public static Integer nullableInt(
            ResultSet rs,String column) throws SQLException {
        int value = rs.getInt(column);
        return rs.wasNull() ? null : value;
    }

    public static ShipmentRow fromRow(ResultSet rs)
            throws SQLException {
        java.time.OffsetDateTime occurred =
            rs.getObject(
                "event_at",java.time.OffsetDateTime.class);
        java.time.OffsetDateTime received =
            rs.getObject(
                "ingested_at",java.time.OffsetDateTime.class);
        return new ShipmentRow(
            rs.getString("shipment_id"),
            nullableInt(rs,"source_revision"),
            rs.getString("payload_fingerprint"),
            rs.getString("status"),
            nullableLong(rs,"delivered_qty"),
            rs.getString("unit"),
            rs.getString("warehouse_id"),
            occurred == null ? null : occurred.toInstant(),
            received == null ? null : received.toInstant()
        );
    }
}
~~~

Read each `getObject(..., OffsetDateTime.class)` once with explicit null guards. `timestamptz` maps cleanly to `OffsetDateTime` under JDBC 4.2 in pgJDBC (test driver versions explicitly). Never assume UTC on `timestamp without time zone` without an explicit zone contract. Because `ResultSet.getLong` returns primitive `0` on SQL NULL, always invoke `wasNull()` immediately afterwards — otherwise `S102` silently turns into quantity `0`.

### 13.4. Finding Types: Separate Outcome From Blocking Treatment

~~~java
import java.util.Objects;

public enum DqOutcome {
    PASS, FAIL, UNKNOWN, NOT_APPLICABLE
}

public enum FindingTreatment {
    HARD_BLOCK,
    REQUIRE_EVIDENCE,
    TRACK_HISTORICAL_SLA
}

public record DqFinding(
    String ruleId,
    String reasonCode,
    DqOutcome outcome,
    FindingTreatment treatment) {

    public DqFinding {
        Objects.requireNonNull(ruleId);
        Objects.requireNonNull(reasonCode);
        Objects.requireNonNull(outcome);
        Objects.requireNonNull(treatment);
    }
}
~~~

`DqOutcome.FAIL` reports rule failure; `FindingTreatment` governs **policy disposition**. For instance, `S107` keeps historical `TIMELINESS FAIL` (`TRACK_HISTORICAL_SLA`) while policy may permit an approved late exception in current serving products without erasing `FAIL` from the ledger. Meanwhile `S107`'s pending `W-C` keeps it on `HOLD` until reference finality.

### 13.5. Reference Evidence Supplied by Trusted Stores

~~~java
public enum ReferenceFinality {
    COMPLETE, PENDING, MISSING
}

public record WmsExpected(
    ReferenceFinality finality,
    Long expectedQty,
    String expectedUnit,
    String referenceSnapshotId) {
}

public record WarehouseCheck(
    ReferenceFinality finality,
    boolean temporalParentMatched,
    String referenceSnapshotId) {
}
~~~

`ReferenceFinality.MISSING` indicates **no trustworthy reference is available**, distinct from a finalized reference proving **key absence**. Classifying orphan `FAIL` requires `finality == COMPLETE` and explicit `matched == false`. Missing HTTP/DB lookups during checker timeouts must trigger checker errors rather than returning `COMPLETE` with null payloads.

### 13.6. Java Rule Engine: Multi-Dimensional Findings

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

public final class ShipmentRules {
    private ShipmentRules() {}

    public static List<DqFinding> evaluate(
            ShipmentRow row,
            boolean isExpectedKey,
            WmsExpected wms,
            WarehouseCheck warehouse,
            Instant originalDeadline) {
        Objects.requireNonNull(row);
        Objects.requireNonNull(wms);
        Objects.requireNonNull(warehouse);
        Objects.requireNonNull(originalDeadline);

        List<DqFinding> out = new ArrayList<>();
        if (!isExpectedKey) {
            out.add(fail("SOURCE_KEYSET",
                "EXTRA_UNEXPECTED_KEY"));
        }

        if (row.shipmentId() == null
                || row.shipmentId().isBlank()) {
            out.add(fail("BUSINESS_KEY",
                "MISSING_SHIPMENT_ID"));
        }
        if (row.sourceRevision() == null
                || row.sourceRevision() < 1) {
            out.add(fail("SOURCE_REVISION",
                "INVALID_SOURCE_REVISION"));
        }

        if (!"DELIVERED".equals(row.status())) {
            out.add(fail("DELIVERY_STATUS",
                "MISSING_OR_UNEXPECTED_STATUS"));
        } else if (row.deliveredQty() == null) {
            out.add(fail("QTY_REQUIRED",
                "MISSING_REQUIRED_QTY"));
        } else if (row.deliveredQty() <= 0L) {
            out.add(fail("QTY_POSITIVE",
                "INVALID_DELIVERED_QTY"));
        }

        if (wms.finality() != ReferenceFinality.COMPLETE) {
            out.add(pending("WMS_ACCURACY",
                "WMS_REFERENCE_NOT_FINAL"));
        } else if (wms.expectedQty() == null
                || wms.expectedUnit() == null) {
            out.add(pending("WMS_ACCURACY",
                "WMS_TRUTH_UNAVAILABLE"));
        } else if (row.deliveredQty() != null
                && (!wms.expectedQty().equals(row.deliveredQty())
                    || !wms.expectedUnit().equals(row.unit()))) {
            out.add(fail("WMS_ACCURACY",
                "WMS_QUANTITY_OR_UNIT_MISMATCH"));
        }

        if (warehouse.finality()
                != ReferenceFinality.COMPLETE) {
            out.add(pending("WAREHOUSE_PARENT",
                "WAREHOUSE_REFERENCE_PENDING"));
        } else if (!warehouse.temporalParentMatched()) {
            out.add(fail("WAREHOUSE_PARENT",
                "CONFIRMED_INVALID_PARENT"));
        }

        if (row.eventAt() == null || row.ingestedAt() == null) {
            out.add(fail("TIME_REQUIRED",
                "MISSING_EVENT_OR_INGEST_TIME"));
        } else if (row.ingestedAt().isAfter(originalDeadline)) {
            out.add(new DqFinding(
                "INGEST_ON_TIME",
                "LATE_AFTER_ORIGINAL_DEADLINE",
                DqOutcome.FAIL,
                FindingTreatment.TRACK_HISTORICAL_SLA));
        }
        return List.copyOf(out);
    }

    private static DqFinding fail(
            String rule,String code) {
        return new DqFinding(
            rule,code,DqOutcome.FAIL,
            FindingTreatment.HARD_BLOCK);
    }

    private static DqFinding pending(
            String rule,String code) {
        return new DqFinding(
            rule,code,DqOutcome.UNKNOWN,
            FindingTreatment.REQUIRE_EVIDENCE);
    }
}
~~~

**Limitations:** this is a **per-current-row** evaluator. Scanning individual rows cannot detect `S105` same-revision conflicts, `S108` absent expected keys, or missing sources B/C. Those obligations require **group-level SQL and expected-registry checks** from Section 4. WMS/warehouse references here are assumed fetched against pinned snapshots/tenants/roles; Java alone does not prove upstream provenance.

### 13.7. Routing Must Preserve All Findings After Aggregation

~~~java
import java.util.List;

public final class DqRouter {
    private DqRouter() {}

    public enum Disposition {
        QUARANTINE,
        HOLD,
        ACCEPT_CANDIDATE
    }

    public static Disposition route(List<DqFinding> findings) {
        boolean hardFail = findings.stream().anyMatch(
            f -> f.outcome() == DqOutcome.FAIL
                && f.treatment()
                    == FindingTreatment.HARD_BLOCK);
        if (hardFail) {
            return Disposition.QUARANTINE;
        }
        boolean pending = findings.stream().anyMatch(
            f -> f.outcome() == DqOutcome.UNKNOWN
                || f.treatment()
                    == FindingTreatment.REQUIRE_EVIDENCE);
        if (pending) {
            return Disposition.HOLD;
        }
        return Disposition.ACCEPT_CANDIDATE;
    }
}
~~~

For `S107`, historical lateness carries `TRACK_HISTORICAL_SLA` while pending warehouse forces `HOLD`. Never publish directly upon `ACCEPT_CANDIDATE` (which is strictly per-row); global source/rule gates can still block. If a policy upgrades lateness into a hard release violation, update treatment through a versioned policy instead of rewriting outcomes to mask late arrivals.

## 14. Java 17+: Deterministic Identity, JDBC, and Safe Replay Plans

### 14.1. Collision-Free Deterministic Case IDs

Concatenating `tenant="AB", shipment="C"` vs `tenant="A", shipment="BC"` without delimiters collides. Use **length-prefixed binary framing** over all semantic fields before hashing:

~~~java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class StableCaseIds {
    private StableCaseIds() {}

    public static String deterministicCaseId(
            DqScope scope,
            String shipmentId,
            String caseType) {
        if (scope == null || shipmentId == null
                || shipmentId.isBlank()
                || caseType == null || caseType.isBlank()) {
            throw new IllegalArgumentException(
                "Missing semantic case identity");
        }

        try {
            ByteArrayOutputStream buffer =
                new ByteArrayOutputStream();
            try (DataOutputStream out =
                     new DataOutputStream(buffer)) {
                writePart(out,"DQ_CASE_ID_V1");
                writePart(out,scope.tenantId());
                writePart(out,scope.sourceSystem());
                writePart(out,scope.businessDate().toString());
                writePart(out,shipmentId);
                writePart(out,scope.sourceSnapshotId());
                writePart(out,scope.policyVersion());
                writePart(out,caseType);
            }
            byte[] digest = MessageDigest
                .getInstance("SHA-256")
                .digest(buffer.toByteArray());
            return "QC-" + HexFormat.of().formatHex(digest);
        } catch (IOException | NoSuchAlgorithmException e) {
            throw new IllegalStateException(
                "Cannot derive deterministic case ID",e);
        }
    }

    private static void writePart(
            DataOutputStream out,String s) throws IOException {
        byte[] b = s.getBytes(StandardCharsets.UTF_8);
        out.writeInt(b.length);
        out.write(b);
    }
}
~~~

SHA-256 is a collision-resistant digest, **neither encryption nor anonymization**; predictable IDs remain vulnerable to dictionary enumeration. Production prefers keyed HMAC with rotation or random opaque UUIDs backed by semantic unique DB constraints. Handle `shipmentId == null` via physical-receipt invalid-key cases rather than inventing a fake business ID.

### 14.2. Scoped JDBC Reader

~~~java
import java.sql.Connection;
import java.sql.Date;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.function.Consumer;
import javax.sql.DataSource;

public final class PgShipmentReader {
    private PgShipmentReader() {}

    private static final String SQL = """
        SELECT shipment_id,source_revision,payload_fingerprint,
               status,delivered_qty,unit,warehouse_id,
               event_at,ingested_at
        FROM dq_shipment_receipt
        WHERE tenant_id=?
          AND source_system=?
          AND business_date=?
        ORDER BY receipt_id
        """;

    public static long readWithinTransaction(
            DataSource source,
            DqScope scope,
            Consumer<ShipmentRow> consume)
            throws SQLException {
        Objects.requireNonNull(source);
        Objects.requireNonNull(scope);
        Objects.requireNonNull(consume);

        try (Connection c = source.getConnection()) {
            c.setReadOnly(true);
            c.setTransactionIsolation(
                Connection.TRANSACTION_REPEATABLE_READ);
            c.setAutoCommit(false);
            try {
                long rows = 0L;
                try (PreparedStatement ps = c.prepareStatement(
                         SQL,
                         ResultSet.TYPE_FORWARD_ONLY,
                         ResultSet.CONCUR_READ_ONLY)) {
                    ps.setString(1,scope.tenantId());
                    ps.setString(2,scope.sourceSystem());
                    ps.setDate(3,Date.valueOf(scope.businessDate()));
                    ps.setFetchSize(256); // pgJDBC cursor hint.
                    ps.setQueryTimeout(60);
                    try (ResultSet rs = ps.executeQuery()) {
                        while (rs.next()) {
                            consume.accept(
                                ShipmentJdbcMapper.fromRow(rs));
                            rows = Math.addExact(rows,1L);
                        }
                    }
                }
                c.commit();
                return rows;
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

Here `DataSource` is configured and authorized by the caller. `pgJDBC` cursor streaming requires `autoCommit=false`, `TYPE_FORWARD_ONLY`, and positive fetch size; other JDBC drivers differ. **Critical note:** the lab query filters by scope inside a PostgreSQL `REPEATABLE READ` snapshot; it **does not** filter by `sourceSnapshotId` in SQL because the demo fixture holds one single-snapshot table. Production must join immutable snapshot-membership tables, source version manifests, export transactions, or CDC pinning rather than assuming `DqScope.sourceSnapshotId()` automatically enforces `SRC-S1`.

### 14.3. Keep Side Effects Out of the Row Consumer

Keep `Consumer<ShipmentRow>` pure (CPU checks, bounded metrics, or chunked local persistence per protocol). **Never** invoke WMS REST APIs or deduct inventory row-by-row inside a long-held read transaction: that risks lock/connection exhaustion, N+1 latency, duplicate remote calls on rollback, and broken retries. Join pinned reference snapshots in SQL or perform bounded batch lookups with provenance. Never accumulate every row into an unbounded `ArrayList`/`HashMap`; `setFetchSize(256)` bounds driver fetch buffers only, not consumer heap usage.

### 14.4. Bounded Scanning Does Not Equal Global DQ Completeness

`readWithinTransaction` returning `rows=11` still misses absent `S108` and missing sources B/C unless paired with independent source manifests and exact keyset anti-joins. Single-row consumers also miss `S105` cross-receipt conflicts. Full pipeline flow:

~~~text
physical reader (bounded memory)
  -> per-revision aggregation (SQL or durable per-key state)
  -> expected source keyset reconciliation (SQL anti-join)
  -> reference WMS/warehouse checks on pinned snapshots
  -> finding/evaluation ledger
  -> case routing
  -> global release gate
~~~

If `SQLException` aborts after 8 of 11 rows, rollback and rethrow; orchestrators record `CHECK_ERROR` and `UNKNOWN` totals rather than claiming 8/8 coverage. Confirmed failures observed prior to crash still block, while exact invalid counts stay `UNKNOWN`.

### 14.5. Replay Requests Demand Explicit Preconditions

~~~java
import java.util.Objects;

public record ReplayPreconditions(
    String repairId,
    String expectedSourceSnapshot,
    String currentSourceSnapshot,
    String approvedProcessorVersion,
    String policyVersion,
    boolean ownerApproved,
    boolean rawEvidenceAvailable,
    boolean privacyReplayPermitted,
    boolean originalCaseStillOpen,
    boolean workerLeaseValid) {

    public ReplayPreconditions {
        Objects.requireNonNull(repairId);
        Objects.requireNonNull(expectedSourceSnapshot);
        Objects.requireNonNull(currentSourceSnapshot);
        Objects.requireNonNull(approvedProcessorVersion);
        Objects.requireNonNull(policyVersion);
    }
}

public enum ReplayDecision {
    READY_TO_QUEUE,
    STALE_SOURCE_SNAPSHOT,
    APPROVAL_REQUIRED,
    EVIDENCE_OR_PERMISSION_MISSING,
    STATE_OR_LEASE_CONFLICT
}

public final class ReplayPreflight {
    private ReplayPreflight() {}

    public static ReplayDecision decide(ReplayPreconditions p) {
        if (!p.expectedSourceSnapshot()
                .equals(p.currentSourceSnapshot())) {
            return ReplayDecision.STALE_SOURCE_SNAPSHOT;
        }
        if (!p.ownerApproved()) {
            return ReplayDecision.APPROVAL_REQUIRED;
        }
        if (!p.rawEvidenceAvailable()
                || !p.privacyReplayPermitted()) {
            return ReplayDecision.EVIDENCE_OR_PERMISSION_MISSING;
        }
        if (!p.originalCaseStillOpen()
                || !p.workerLeaseValid()) {
            return ReplayDecision.STATE_OR_LEASE_CONFLICT;
        }
        return ReplayDecision.READY_TO_QUEUE;
    }
}
~~~

This is a **pure decision helper** that never substitutes for server-side authentication, signed approvals/evidence checks, DB CAS locks, or execution orchestration. Boolean flags must come from trusted backend state, **never** untrusted HTTP request bodies. `READY_TO_QUEUE` authorizes queueing a durable outbox replay request, never immediate publication.

### 14.6. Never Turn Internal Retries into New Business Operations

If an operator clicks replay three times for `S105`, the API receives three HTTP requests yet must converge onto **one approved request identity** when payload, scope, and versions match. Varying replay purposes still demand explicit idempotency and separate business effect ledgers. Never generate a fresh `UUID.randomUUID()` stock-adjustment operation ID per retry attempt — doing so deducts inventory three times for one shipment.

## 15. Practicing Corrections in `SRC-S2` Without Mutating `SRC-S1`

### 15.1. Pin Snapshot Membership Prior to Appending Corrections

Because the fixture `dq_shipment_receipt` table has no snapshot column, create a membership bridge preserving original `SRC-S1` receipts before loading corrections:

~~~sql
CREATE TEMP TABLE dq_snapshot_receipt (
  source_snapshot_id TEXT NOT NULL,
  receipt_id BIGINT NOT NULL
    REFERENCES dq_shipment_receipt(receipt_id),
  PRIMARY KEY(source_snapshot_id,receipt_id)
);

INSERT INTO dq_snapshot_receipt
SELECT 'SRC-S1',receipt_id
FROM dq_shipment_receipt
WHERE tenant_id='A'
  AND source_system='FULFILLMENT'
  AND business_date=DATE '2026-12-08';
~~~

Joining `dq_snapshot_receipt ON source_snapshot_id='SRC-S1'` isolates `S1`'s exact receipt population even after newer rows append. Still, **row membership alone proves neither manifest finality nor reference accuracy**; maintain independent manifest/snapshot attestations and never delete or update historical `S1` raw rows.

### 15.2. Approved Correction Proposals for New Source Revisions

To simulate verified corrections, assume domain owners approved:

~~~text
S102 r2 delivered_qty=2, W-A
S103 r2 delivered_qty=2, W-A
S104 r2 delivered_qty=4, W-B
S105 r2 delivered_qty=4, W-B
  plus explicit authorized supersession of conflicted r1
S108 r1 delivered_qty=2, W-C
  producer sends previously missing expected ID late
S107 W-C reference moves PENDING -> COMPLETE at WH-R2
S109 remains out-of-scope raw evidence, not accepted
~~~

`S105 r2` **does not silently erase** the `r1` conflict; record the owner's authorized supersession in the ledger. `S108`'s late arrival still ties back to the original manifest without fabricating events solely because they were expected.

### 15.3. Build a Proposed Serving Target Separately From Raw Evidence

~~~sql
-- Synthetic target for learners to exercise quality checks;
-- NOT proof that producer already published SRC-S2.
CREATE TEMP TABLE dq_candidate_s2 (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  shipment_id TEXT NOT NULL,
  source_revision INT NOT NULL,
  delivered_qty BIGINT NOT NULL,
  unit TEXT NOT NULL,
  warehouse_id TEXT NOT NULL,
  candidate_snapshot_id TEXT NOT NULL,
  PRIMARY KEY (
    tenant_id,source_system,business_date,
    candidate_snapshot_id,shipment_id
  )
);

INSERT INTO dq_candidate_s2 VALUES
 ('A','FULFILLMENT',DATE '2026-12-08','S101',1,1,'PCS','W-A','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S102',2,2,'PCS','W-A','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S103',2,2,'PCS','W-A','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S104',2,4,'PCS','W-B','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S105',2,4,'PCS','W-B','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S106',2,3,'PCS','W-B','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S107',1,3,'PCS','W-C','CAND-S2'),
 ('A','FULFILLMENT',DATE '2026-12-08','S108',1,2,'PCS','W-C','CAND-S2');
~~~

**Important:** `dq_candidate_s2` is strictly a **proposed what-if target**. It did not execute from actual approved source events and replaces neither source manifests nor replay evidence. Allowing operators to hand-type expected rows into a serving table creates false green keysets even when producers never emitted events. Production binds every target row back to authorized source revisions, `repair_id`s, receipts/CDC coordinates, and end-to-end provenance.

### 15.4. New Reference Snapshot for `W-C`

~~~sql
INSERT INTO dq_warehouse_reference VALUES
 ('A','W-A','WH-R2','COMPLETE',
  DATE '2026-01-01',DATE '2027-01-01'),
 ('A','W-B','WH-R2','COMPLETE',
  DATE '2026-01-01',DATE '2027-01-01'),
 ('A','W-C','WH-R2','COMPLETE',
  DATE '2026-01-01',DATE '2027-01-01');
~~~

If a real warehouse registry remains unfinalized, **never insert `COMPLETE`** manually. This simulates an owner-verified `WH-R2`. `WH-R1` continues preserving `W-C PENDING` so historical `S1` evaluations stay intact.

### 15.5. Running Exact Set Diff on the Proposed Target

~~~sql
WITH expected AS (
  SELECT shipment_id
  FROM dq_expected_shipment
  WHERE tenant_id='A'
    AND source_system='FULFILLMENT'
    AND business_date=DATE '2026-12-08'
    AND source_snapshot_id='SRC-S1'
),
candidate AS (
  SELECT shipment_id
  FROM dq_candidate_s2
  WHERE tenant_id='A'
    AND source_system='FULFILLMENT'
    AND business_date=DATE '2026-12-08'
    AND candidate_snapshot_id='CAND-S2'
),
missing AS (
  SELECT * FROM expected EXCEPT SELECT * FROM candidate
),
extra AS (
  SELECT * FROM candidate EXCEPT SELECT * FROM expected
)
SELECT 'MISSING' AS reason,shipment_id FROM missing
UNION ALL
SELECT 'EXTRA',shipment_id FROM extra;
~~~

Expected: **0 rows** on the *target fixture*. Yet expected keys still reference `SRC-S1`; production must prove corrected snapshot `SRC-S2` has a compatible authoritative manifest or approved membership change. Zero diff on a **hand-typed `VALUES` table** never authorizes release while source replay, conflict resolution, and mandatory rule coverage remain unverified.

### 15.6. Verifying WMS and Warehouse References on Target

~~~sql
SELECT c.shipment_id,c.delivered_qty,w.wms_qty,
       CASE
         WHEN w.shipment_id IS NULL THEN 'MISSING_WMS_TRUTH'
         WHEN c.delivered_qty
              IS DISTINCT FROM w.wms_qty
           OR c.unit IS DISTINCT FROM w.unit
           THEN 'WMS_MISMATCH'
         WHEN wh.warehouse_id IS NULL
           THEN 'MISSING_WAREHOUSE'
         WHEN wh.reference_state <> 'COMPLETE'
           THEN 'PENDING_WAREHOUSE'
         WHEN c.business_date < wh.valid_from
           OR c.business_date >= wh.valid_to
           THEN 'INVALID_WAREHOUSE_EFFECTIVE_DATE'
         ELSE 'PASS_CANDIDATE_VALUES'
       END AS check_stage
FROM dq_candidate_s2 AS c
LEFT JOIN dq_wms_truth AS w
  ON w.tenant_id=c.tenant_id
 AND w.source_system=c.source_system
 AND w.business_date=c.business_date
 AND w.shipment_id=c.shipment_id
 AND w.ref_snapshot_id='WMS-R1'
LEFT JOIN dq_warehouse_reference AS wh
  ON wh.tenant_id=c.tenant_id
 AND wh.warehouse_id=c.warehouse_id
 AND wh.reference_snapshot_id='WH-R2'
WHERE c.candidate_snapshot_id='CAND-S2'
ORDER BY c.shipment_id;
~~~

Expected: 8 rows returning `PASS_CANDIDATE_VALUES` under **assumed** authoritative `WMS-R1` and `WH-R2`. This checks candidate values only, without replacing privacy, timeliness, manifest, or replay audits. Specifically, `S107` and `S108` remain historically late or absent at the original deadline.

### 15.7. Historical Timelines Must Remain Immutable

~~~text
original business date          = 2026-12-08
original readiness deadline     = 2026-12-09T08:00+07
S107 ingested in S1             = 2026-12-09T10:00+07
S107 historical late            = 7200 seconds
S108 absent at deadline         = historical missing/late
S2 target may be value-correct  = TRUE after verified replay
S1 historical on-time           = FALSE
~~~

If a business owner approves serving late verified data via a time-bounded waiver, log `APPROVED_LATE_EXCEPTION` in the policy/incident ledger — never reset historical `late_count=0`. Backfilling keys cleanly never means the upstream producer delivered on time.

### 15.8. Unresolved Extra `S109` Still Demands Resolution

`S109` sits in tenant A's raw `S1` while excluded from A's expected set. Never silently drop evidence or rename tenant `A` to `B` without authorization. Source owners must diagnose misrouting and issue authorized partition/manifest updates plus audit records. Whenever release gates require exact raw input parity, **unresolved `S109` keeps blocking** even when `dq_candidate_s2` holds the exact 8 expected keys — reinforcing the boundary between **proposed serving targets** and **source-to-output reconciliation**.

## 16. Mandatory Rule Registry: Unexecuted Checkers Are Failures Too

### 16.1. Expected Rule Instances Must Live Independently of Results

A job could execute 5 rules cleanly while skipping 3 critical ones. Dividing `SUM(pass)/COUNT(existing_results)` falsely displays “100% PASS” while **mandatory obligations never ran**. Populate the expected `(tenant, source, business_date, rule, rule_version)` registry strictly from policy, never from observed output rows.

~~~sql
CREATE TEMP TABLE dq_required_rule (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INT NOT NULL,
  required BOOLEAN NOT NULL,
  PRIMARY KEY(
    tenant_id,source_system,business_date,
    rule_id,rule_version
  )
);

INSERT INTO dq_required_rule VALUES
 ('A','FULFILLMENT',DATE '2026-12-08','SOURCE_KEYSET',1,TRUE),
 ('A','FULFILLMENT',DATE '2026-12-08','QTY_VALIDITY',1,TRUE),
 ('A','FULFILLMENT',DATE '2026-12-08','WMS_ACCURACY',1,TRUE),
 ('A','FULFILLMENT',DATE '2026-12-08','REVISION_UNIQUE',1,TRUE),
 ('A','FULFILLMENT',DATE '2026-12-08','WAREHOUSE_PARENT',1,TRUE),
 ('A','FULFILLMENT',DATE '2026-12-08','INGEST_TIMELINESS',1,TRUE),
 ('B','FULFILLMENT',DATE '2026-12-08','SOURCE_KEYSET',1,TRUE),
 ('C','FULFILLMENT',DATE '2026-12-08','SOURCE_KEYSET',1,TRUE);
~~~

This registry holds **8 mandatory instances**. Production additionally records applicability, eligibility grain, severity/criticality, thresholds, owners, policy version, reference finality, and source manifests. Out-of-scope rules per policy emit verified `NOT_APPLICABLE` rather than being deleted from expected obligations to inflate percentages.

### 16.2. Evaluation Results With Nullable Counts and Crisp States

~~~sql
CREATE TEMP TABLE dq_rule_result (
  tenant_id TEXT NOT NULL,
  source_system TEXT NOT NULL,
  business_date DATE NOT NULL,
  rule_id TEXT NOT NULL,
  rule_version INT NOT NULL,
  source_snapshot_id TEXT,
  reference_snapshot_id TEXT,
  policy_version TEXT NOT NULL,
  measurement_state TEXT NOT NULL,
  outcome TEXT NOT NULL,
  eligible_business_keys BIGINT,
  invalid_business_keys BIGINT,
  evidence_ref TEXT NOT NULL,
  checked_at TIMESTAMPTZ NOT NULL,
  PRIMARY KEY(
    tenant_id,source_system,business_date,
    rule_id,rule_version
  ),
  CHECK (
    eligible_business_keys IS NULL
    OR eligible_business_keys >= 0
  ),
  CHECK (
    invalid_business_keys IS NULL
    OR invalid_business_keys >= 0
  ),
  CHECK (
    measurement_state <> 'COMPLETE'
    OR (
      eligible_business_keys IS NOT NULL
      AND invalid_business_keys IS NOT NULL
      AND invalid_business_keys <= eligible_business_keys
    )
  )
);
~~~

In production, include `evaluation_id`, `input_snapshot_id`, and `policy_version` in the semantic key or separate immutable execution attempts from an approved pointer. A simple one-row-per-rule `TEMP` table simplifies teaching **expected-left comparison** rather than tracking multi-version histories.

### 16.3. Seeding Known Results While Intentionally Omitting One

~~~sql
INSERT INTO dq_rule_result VALUES
 ('A','FULFILLMENT',DATE '2026-12-08','SOURCE_KEYSET',1,
  'SRC-S1',NULL,'DQ-P1','COMPLETE','FAIL',8,1,
  'secure:keyset-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('A','FULFILLMENT',DATE '2026-12-08','QTY_VALIDITY',1,
  'SRC-S1',NULL,'DQ-P1','COMPLETE','FAIL',6,2,
  'secure:qty-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('A','FULFILLMENT',DATE '2026-12-08','WMS_ACCURACY',1,
  'SRC-S1','WMS-R1','DQ-P1','COMPLETE','FAIL',6,3,
  'secure:wms-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('A','FULFILLMENT',DATE '2026-12-08','REVISION_UNIQUE',1,
  'SRC-S1',NULL,'DQ-P1','COMPLETE','FAIL',8,1,
  'secure:revision-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('A','FULFILLMENT',DATE '2026-12-08','WAREHOUSE_PARENT',1,
  'SRC-S1','WH-R1','DQ-P1','PENDING','UNKNOWN',NULL,NULL,
  'secure:warehouse-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('A','FULFILLMENT',DATE '2026-12-08','INGEST_TIMELINESS',1,
  'SRC-S1',NULL,'DQ-P1','COMPLETE','FAIL',7,1,
  'secure:timeliness-S1',TIMESTAMPTZ '2026-12-09 11:10+07'),
 ('B','FULFILLMENT',DATE '2026-12-08','SOURCE_KEYSET',1,
  NULL,NULL,'DQ-P1','PENDING','UNKNOWN',NULL,NULL,
  'secure:source-B-pending',TIMESTAMPTZ '2026-12-09 11:10+07');
~~~

`SOURCE_KEYSET invalid_business_keys=1` on A counts **missing expected `S108`** against denominator 8; extra `S109` is tracked **separately** in source-extra findings rather than sneaking outside eligibility into the numerator. `QTY_VALIDITY` checks the 6 current nonconflicted expected IDs (excluding conflicted `S105` and extra `S109`), flagging `S102`/`S103`. `WMS_ACCURACY` in this lab classifies missing/negative values as **non-matching usable quantities**, hence 3 (`S102`/`S103`/`S104`); alternative policies using `NOT_EVALUABLE` must be explicitly versioned. `INGEST_TIMELINESS` checks 7 observed expected IDs and flags `S107`, while missing `S108` is reported by `SOURCE_KEYSET`. `S105` timeliness can still be assessed on raw receipts even though excluded from current usable candidates.

### 16.4. Expected-Left Query Across All Required Rules

~~~sql
SELECT e.tenant_id,e.source_system,e.business_date,
       e.rule_id,e.rule_version,
       COALESCE(r.measurement_state,'MISSING_RESULT')
         AS measurement_state,
       COALESCE(r.outcome,'UNKNOWN') AS outcome,
       r.eligible_business_keys,
       r.invalid_business_keys,
       r.source_snapshot_id,r.reference_snapshot_id
FROM dq_required_rule AS e
LEFT JOIN dq_rule_result AS r
  ON r.tenant_id=e.tenant_id
 AND r.source_system=e.source_system
 AND r.business_date=e.business_date
 AND r.rule_id=e.rule_id
 AND r.rule_version=e.rule_version
WHERE e.required
ORDER BY e.tenant_id,e.rule_id;
~~~

Expected:

~~~text
8 mandatory instances
7 stored results
5 COMPLETE results (A: keyset, quantity, WMS,
                    revision, timeliness)
2 PENDING results (A: warehouse, B: source keyset)
1 MISSING_RESULT (C: source keyset)
5 COMPLETE/FAIL results
mandatory completion coverage = 5/8 = 62.5%
~~~

Never cite `7/8 = 87.5%` as mandatory **completion** since two stored results remain `PENDING`. Never convert `invalid_business_keys=NULL` to 0 for warehouse/B/C; in Java, `getLong` must check `wasNull()` so missing checks never masquerade as “0 invalid”.

### 16.5. SQL Summary Gate

~~~sql
WITH required_states AS (
  SELECT
    COALESCE(r.measurement_state,'MISSING_RESULT') AS state,
    COALESCE(r.outcome,'UNKNOWN') AS outcome
  FROM dq_required_rule AS e
  LEFT JOIN dq_rule_result AS r
    ON r.tenant_id=e.tenant_id
   AND r.source_system=e.source_system
   AND r.business_date=e.business_date
   AND r.rule_id=e.rule_id
   AND r.rule_version=e.rule_version
  WHERE e.required
)
SELECT COUNT(*) AS required_count,
       COUNT(*) FILTER (
         WHERE state='COMPLETE'
       ) AS complete_count,
       COUNT(*) FILTER (
         WHERE state='PENDING'
       ) AS pending_count,
       COUNT(*) FILTER (
         WHERE state='MISSING_RESULT'
       ) AS missing_result_count,
       COUNT(*) FILTER (
         WHERE state='COMPLETE' AND outcome='FAIL'
       ) AS confirmed_failed_rules,
       CASE
         WHEN COUNT(*) FILTER (
           WHERE state='COMPLETE' AND outcome='FAIL'
         ) > 0 THEN 'BLOCKED_CONFIRMED_DEFECT'
         WHEN COUNT(*) FILTER (
           WHERE state <> 'COMPLETE'
         ) > 0 THEN 'HOLD_INCOMPLETE_EVIDENCE'
         WHEN COUNT(*) FILTER (
           WHERE outcome <> 'PASS'
         ) > 0 THEN 'HOLD_NON_PASS_RESULTS'
         ELSE 'RULE_RESULTS_ONLY_READY_FOR_OTHER_GATES'
       END AS rule_gate
FROM required_states;
~~~

Expected: `BLOCKED_CONFIRMED_DEFECT` alongside 3 incomplete obligations. **Never** mistake this rule gate for the entire release gate: source keyset parity, extra handling, source/reference versions, approved conflict resolution, privacy, and candidate provenance still govern release. Treat an empty expected rule registry as an explicit configuration error rather than letting `COUNT(*)=0` imply “no rules required”.

### 16.6. Source Manifest Finality Remains a Distinct Gate

The registry covers required scopes A/B/C. B and C lack final manifests; fixing A alone cannot mark the global product `READY` while B and C remain required. Distinguish `expected=0` finalized empty scopes carefully instead of printing `0/0 = 100%`. Dropping B/C from required scopes to turn dashboards green requires an approved audited scope/policy change, never silent population shrinking.

## 17. Release Gate: Verified Candidate ≠ `READY`/`RELEASED`

### 17.1. Four Independent Evidence Tiers Must Align

| Tier | Target | Must Verify |
| --- | --- | --- |
| **Intake completeness** | Required source scopes / raw receipts. | Finalized manifest, expected raw keyset, zero unresolved gaps/extras. |
| **Data quality** | Rules across logical business IDs. | All mandatory evaluations `COMPLETE` plus approved outcomes/exceptions. |
| **Candidate provenance** | Corrected serving snapshot. | Every row traces to authorized raw/correction records and source/ref/policy versions. |
| **Release authorization** | Consumer-visible product version. | Privacy, owner sign-off, rollback plan, SLA history, consumer notice. |

Never let `CAND-S2` matching expected keys replace `SRC-S2` producer proof. Running SQL over a hand-entered `VALUES` table checks only what you typed, proving nothing about real producer corrections.

### 17.2. Java 17+: Comparing Exact Rule Instance Sets Instead of Counts

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public enum EvaluationState {
    COMPLETE, PENDING, CHECK_ERROR, MISSING_RESULT
}

public record MandatoryResult(
        EvaluationState state,
        DqOutcome outcome,
        String inputSnapshotId,
        String policyVersion) {

    public MandatoryResult {
        Objects.requireNonNull(state);
        Objects.requireNonNull(outcome);
    }
}

public record ReleaseEvidence(
        Set<String> expectedRuleInstanceIds,
        Map<String,MandatoryResult> actualResults,
        Set<String> authorizedWaivedRuleIds,
        boolean requiredSourceManifestsFinal,
        boolean sourceInputKeysetsReconciled,
        boolean candidateKeysetsReconciled,
        boolean sourceCorrectionProvenanceValid,
        boolean referenceSnapshotsFinal,
        boolean snapshotsAndPoliciesMatch,
        boolean noUnresolvedCriticalSourceConflicts,
        boolean privacyChecksPassed,
        boolean ownerApprovalAvailable) {

    public ReleaseEvidence {
        expectedRuleInstanceIds =
            Set.copyOf(expectedRuleInstanceIds);
        actualResults = Map.copyOf(actualResults);
        authorizedWaivedRuleIds =
            Set.copyOf(authorizedWaivedRuleIds);
    }
}
~~~

`expectedRuleInstanceIds` must encode tenant, source, business period, rule, version, and input snapshot — never bare strings like `"WMS_ACCURACY"`. `authorizedWaivedRuleIds` must originate from a trusted, time-bounded, scoped waiver ledger (never client parameters), enforcing non-waivability on compliance-critical controls.

### 17.3. Precedence-Driven Release Gate

~~~java
public enum ReleaseDecision {
    BLOCK_CONFIRMED_FAILURE,
    HOLD_INCOMPLETE_EVIDENCE,
    READY_FOR_OWNER_RELEASE_APPROVAL
}

public final class GlobalReleaseGate {
    private GlobalReleaseGate() {}

    public static ReleaseDecision evaluate(ReleaseEvidence e) {
        if (e.expectedRuleInstanceIds().isEmpty()) {
            return ReleaseDecision.HOLD_INCOMPLETE_EVIDENCE;
        }
        for (var entry : e.actualResults().entrySet()) {
            if (entry.getValue().state()
                    == EvaluationState.COMPLETE
                && entry.getValue().outcome()
                    == DqOutcome.FAIL
                && !e.authorizedWaivedRuleIds()
                    .contains(entry.getKey())) {
                return ReleaseDecision.BLOCK_CONFIRMED_FAILURE;
            }
        }
        if (!e.actualResults().keySet()
                .equals(e.expectedRuleInstanceIds())) {
            return ReleaseDecision.HOLD_INCOMPLETE_EVIDENCE;
        }
        if (!e.requiredSourceManifestsFinal()
                || !e.sourceInputKeysetsReconciled()
                || !e.candidateKeysetsReconciled()
                || !e.sourceCorrectionProvenanceValid()
                || !e.referenceSnapshotsFinal()
                || !e.snapshotsAndPoliciesMatch()
                || !e.noUnresolvedCriticalSourceConflicts()
                || !e.privacyChecksPassed()
                || !e.ownerApprovalAvailable()) {
            return ReleaseDecision.HOLD_INCOMPLETE_EVIDENCE;
        }
        for (var entry : e.actualResults().entrySet()) {
            MandatoryResult r = entry.getValue();
            if (r.state() != EvaluationState.COMPLETE
                    || (r.outcome() != DqOutcome.PASS
                        && !(r.outcome() == DqOutcome.FAIL
                            && e.authorizedWaivedRuleIds()
                                .contains(entry.getKey())))) {
                return ReleaseDecision.HOLD_INCOMPLETE_EVIDENCE;
            }
        }
        return ReleaseDecision.READY_FOR_OWNER_RELEASE_APPROVAL;
    }
}
~~~

**Limitations/Risks:** this illustrative gate consumes booleans supplied by trusted orchestration rather than verifying authoritative manifests, waiver expiries, or per-`MandatoryResult` snapshot/policy alignment directly. Production must enforce exact snapshot/version equality, forbid duplicate outcomes, honor non-waivable controls, and audit end-to-end lineage; even `READY_FOR_OWNER_RELEASE_APPROVAL` does not self-publish.

### 17.4. Waivers Preserve Historical Outcomes

`S107` incurred `INGEST_TIMELINESS FAIL` in `S1`. A domain owner may approve using verified late records in current outputs via an exception waiver specifying:

~~~text
waiver ID and approved rule/version
tenant/source/business window and source snapshot
reason, impact, owner and auth evidence
effective/expiry dates, risk acceptance
review, revocation, rollback conditions
historical finding preserved = TRUE
~~~

Waivers must never override privacy ACLs, corrupted source identities, or duplicate external side effects when prohibited by policy. Historical SLA reports keep counting late arrivals without purging them from denominators.

### 17.5. Versioned Candidate Promotion

~~~text
data_product = shipment_daily_verified
currently_published = PUB-S0
candidate = CAND-S2
gate_evaluation = EVAL-S2
required_source_evidence = approved
owner_release_approval = signed

atomic CAS pointer: PUB-S0 -> PUB-S2
same transaction: audit + notification outbox
retain old published version, reason and rollback ref
~~~

If a concurrent run already promoted `PUB-S3`, the CAS transition from `PUB-S0` must fail rather than overwriting a newer authorized version. Promoting the analytical product **must not** re-trigger warehouse stock movements. If outbox notifications fail post-commit, retry notification delivery idempotently without re-running business effects.

### 17.6. Rollback Does Not Make a Bad Snapshot Healthy

Rolling consumers back to a prior last-known-good snapshot helps only if that snapshot actually satisfied the business contract and expected keyset for that window. Any stale snapshot missing expected events must carry explicit `DEGRADED`/`PROVISIONAL` warnings rather than appearing `PASS`. Rollbacks do not undo external WMS adjustments or source corrections — handle those via explicit compensating actions and audits.

## 18. Monitoring Quarantine, Repair, and Replay

### 18.1. Layered SLIs With Explicit Grains

| Metric | Definition / Denominator | Never Misinterpret As |
| --- | --- | --- |
| `raw_physical_receipts` | Broker deliveries by source/period. | Unique business shipments. |
| `source_expected_key_coverage` | Observed distinct expected IDs / expected IDs. | Usable verified data coverage. |
| `source_manifest_coverage` | Final source manifests / required scopes. | 0 observed = complete. |
| `mandatory_check_coverage` | `COMPLETE` rule instances / required instances. | 7 stored results / 8 required = 87.5% complete. |
| `quarantine_business_key_rate` | Distinct quarantined eligible IDs / expected eligible IDs. | Physical receipt failure rate. |
| `quarantine_entry_rate` | New confirmed logical cases per cohort/period. | Reduced real defects if detection turns off. |
| `quarantine_backlog_age` | Active case age grouped by severity/owner. | Dwell time of closed cases only. |
| `pending_reference_age` | Cases awaiting authoritative reference finality. | Confirmed orphans. |
| `source_gap_count` | Missing expected keys after finalized manifest. | Row count with NULL required columns. |
| `same_revision_conflict_count` | Distinct IDs sharing revision with differing fingerprints. | Double external side effects. |
| `replay_verified_rate` | Replays reaching verified state / eligible requests. | HTTP 200 responses. |
| `replay_attempts_per_request` | Execution attempts under one stable replay ID. | New correction operations. |
| `outbox_delivery_lag` | Delivery ACK − durable creation per event type. | Exactly-once business effect. |
| `checker_error_rate` | `CHECK_ERROR` executions / checker attempts. | Confirmed bad source records. |
| `source_to_usable_lag` | Verified ready timestamp vs business deadline. | Ingest latency alone. |
| `post_fix_recurrence_rate` | Same verified causal defect post-fix / eligible cohort. | Ticket reopens on historical data. |
| `privacy_replay_block_count` | Replays blocked by erasure/retention/permissions. | Retryable infrastructure outage. |

Break metrics down by tenant, source, asset, policy, rule, cohort, and measurement state while bounding high-cardinality labels. Keep raw shipment IDs, emails, and invoice refs out of public telemetry tags.

### 18.2. SQL Backlog Query Without Multiplying Cases by Receipts

~~~sql
SELECT state,
       COUNT(*) AS distinct_cases,
       MIN(created_at) AS oldest_created_at,
       MAX(last_transition_at) AS newest_change_at
FROM dq_quarantine_case
GROUP BY state
ORDER BY state;
~~~

If the **Section 10.4 CAS example ran**: 4 `QUARANTINED` (`S102`/`S103`/`S104`/`S109`), 1 `REPAIR_PROPOSED` (`S105`), 1 `PENDING_EVIDENCE` (`S107`), 1 `SOURCE_GAP_BLOCKED` (`S108`). Before CAS: 5 `QUARANTINED` and zero `REPAIR_PROPOSED`. Stateful SQL labs must clarify which mutation steps ran rather than asserting mutually exclusive counts simultaneously.

### 18.3. Never Close Cases by TTL Expiration Alone

A critical `S105` sitting pending for 14 days requires escalation, audit, retention handling, and owner RCA — never auto-`RELEASE` to shrink backlogs. Even when raw payloads expire per retention/erasure policy, retain restricted suppression/audit metadata to block illegal replays. Closed-case P95 dwell time suffers from **survivorship bias**; display active backlog age and overdue severity alongside it.

### 18.4. High Replay Success Does Not Prove Source Fixes

~~~text
case detected -> repair proposal -> approved correction
-> source correction observed -> replay verified
-> source/candidate keysets reconciled
-> all mandatory rules COMPLETE
-> consumer-ready snapshot published
-> no recurrence across agreed observation window
~~~

If replays keep succeeding daily while the producer keeps emitting `S104 qty=5`, the team is merely **treating symptoms**. Track source validation, WMS accuracy mismatches, revision conflict rates, and post-rollout recurrence separately from operational replay throughput.

### 18.5. Alert Deduplication Without Hiding Severity

A missing source batch can trigger tens of thousands of per-key alerts. Deduplicate onto a canonical source incident per causal signature while retaining distinct affected business IDs, scopes, and owners. Throttle repeat pages once acknowledged without suppressing a distinct critical privacy or uniqueness breach occurring on the same source.

## 19. Security, Privacy, and Governance for Quarantine Flows

### 19.1. Quarantine Stores Can Hold More Sensitive Data Than Outputs

Curated outputs often mask customer IDs, whereas raw quarantine holds unredacted malformed payloads or misrouted tenants. Therefore **DLQs must never be world-readable across all engineers**. Design controls for:

- Encrypted raw evidence vault with managed keys and separation of duties.
- Role/attribute-based access scoped by tenant, source, and purpose, with access audits.
- Opaque `case_id`/`evidence_ref` on dashboards revealing safe reason codes only.
- Differentiated retention across raw payloads, audits, incident metadata, and business effects.
- Legal holds, erasure workflows, suppression tombstones, and backup exclusions.
- Replay authentication, authorization, idempotency, and per-case rate limits.
- Data residency alignment when DLQ brokers/regions differ from sources.
- Payload size limits, strict parsing, and sanitization before rendering malformed content.

Unsalted SHA-256 hashes of predictable emails or shipment IDs are merely **pseudonyms**, not true anonymization. Use managed keyed HMAC tokenization with ACLs to curb enumeration while still governing re-identification risk via metadata.

### 19.2. Role-Based Least Privilege

| Role | Permitted | Prohibited |
| --- | --- | --- |
| Ingestion worker | Write immutable receipts; ACK offsets after durable commit. | Rewriting raw source history. |
| DQ checker | Read scoped source/references; write findings/evaluations. | Approving source corrections. |
| Data steward | Triage findings/impact; propose repairs. | Bypassing domain owners on critical edits. |
| Source owner | Certify business truth and authorized revisions. | Overriding privacy or legal holds. |
| Replay controller | Validate approved repairs; queue idempotent requests; fence workers. | Triggering arbitrary warehouse stock adjustments. |
| Release authority | Promote verified immutable candidates. | Flipping `CHECK_ERROR` into `PASS`. |
| Consumer / analyst | Read authorized statuses and serving outputs. | Reading raw quarantine PII outside purpose. |

For inventory- or finance-impacting feeds, enforce independent sign-off between repair implementers and release approvers. Automation removes toil, never accountability.

### 19.3. Treating the Replay API as an Attack Surface

A `POST /cases/{id}/replay` request is never safe merely because the caller supplied a case ID:

~~~text
authenticate caller and authorize tenant/source/purpose
load case state and state_version from trusted ledger
verify approved source repair and authority
check input/policy/ref snapshots and erasure/retention flags
derive stable replay request ID on server
enforce per-case concurrency and retry budget
persist durable request and outbox in one transaction
return opaque scoped request reference
~~~

Never accept raw SQL, arbitrary payload URLs, or client redirects as source truth. Guard remote evidence pointers against SSRF via allowlists, signed access, size bounds, and privacy checks. Never leak cross-tenant case existence in HTTP error responses.

### 19.4. Retention and Erasure Can Prohibit Replay

If raw evidence was purged under an approved privacy policy, replay controllers must return **`PRIVACY_REPLAY_PROHIBITED`** (or equivalent) rather than illegally restoring raw records from backups. Suppression markers store only minimal permitted metadata to block reprocessing. Resolve affected gap cases via documented non-replayable exceptions rather than fabricating synthetic events.

### 19.5. Separating Audits From Raw Business Payloads

Audits capture actor, action, signed decision ref, version, timestamp, scope, and outcome. Never dump stack traces containing SQL bind variables or PII into broad audit logs. Log safe reason codes and protected diagnostic pointers; confine raw details to restricted incident vaults under retention control.

## 20. Failure Injection: Verifying Resilience Under Faults

### 20.1. Required Postconditions for Every Test Case

~~~text
injection point / fault type
input source/reference/policy snapshots
expected durable receipts and cases
expected source offset and checkpoint state
expected user-visible release decision
expected retry budget and attempt counts
expected external side effects and audit
expected security and retention behavior
~~~

Testing goes beyond checking “no crash”. Any test skipped due to unavailable sources or permissions logs `NOT_EXECUTED` and marks mandatory test coverage incomplete — never “0 failures ⇒ PASS”.

### 20.2. ACKing the Broker Before DB Commit

**Broken:** ACK Kafka offset → insert raw/findings → commit DB. Injecting a kill between ACK and DB commit drops messages from Kafka without DB durability; manifests may later spot a gap after broker retention already expired. **Correct:** commit durable intake/case/outbox before ACKing offsets, paired with coordinate deduplication.

### 20.3. Crashing After DB Commit Before Broker ACK

Kafka redelivers identical physical coordinates; DB unique constraints and semantic case keys block duplication. Always compare incoming digests against stored records — matching coordinates with altered bytes raises an integrity alert. Generating fresh random UUIDs per attempt spawns duplicate cases and invalid stock movements.

### 20.4. Mid-Scan SQL Timeout

The checker flags `S102`/`S103` violations then loses DB connectivity on receipt 6: persist already-verified findings (per transaction strategy), mark **`invalid_total=UNKNOWN`**, and set attempt state to `CHECK_ERROR`. Never report `2/6` as the rate across all 8 expected keys, and block publication. Retry pinned to identical snapshot with idempotent finding keys.

### 20.5. WMS Reference Outage

With `WMS-R1` finalized and truth present, `S104` qty 5 vs 4 is a confirmed accuracy `FAIL`. If the WMS query times out before receiving truth, never substitute default `0` to fabricate a mismatch — emit `CHECK_ERROR`/`UNKNOWN`. Similarly, `WH-R1 W-C PENDING` leaves `S107` parent `UNKNOWN` rather than confirming an orphan early.

### 20.6. Stale Workers and Concurrent Approvals

Worker A holds lease generation 4 on `Q-S105`, times out, and Worker B acquires generation 5. When A wakes up attempting to write `REPLAY_COMPLETE`, fencing rejects A. When two approvers edit case version 0 concurrently, CAS permits only one commit, forcing the other reviewer to inspect the updated state/evidence.

### 20.7. Reference Snapshot Shifts Right Before Publication

Candidate was evaluated against `WMS-R1` while updated policy mandates `WMS-R2`. Never publish under `R2` using `R1`'s PASS: pin matching policy/ref snapshots or invalidate and re-evaluate affected scopes. Likewise, if `SRC-S2` lands while scanning `SRC-S1`, isolate snapshots rather than merging populations inside one evaluation ID.

### 20.8. Uncertain External Effect Commit

Replay controller dispatches a WMS stock adjustment and loses network before receiving the response. Never blindly retry under a fresh operation ID. Query the provider operation ledger via the stable business effect ID, retry idempotently under the exact same key if safe, or invoke owner-approved compensation/reconciliation.

### 20.9. Dashboards Still Serving Stale Caches

`PUB-S2` passed verification while dashboard caches still point to `PUB-S0`: consumers still see `S108` missing. Releases require versioned pointers, cache invalidation, notifications, and consumer revalidation. Never replay source events again just because a notification outbox attempt failed — retry the notification idempotently.

### 20.10. Raw Evidence Purged Under Retention

Replay finds an erased/suppressed evidence ref: emit a permanent policy failure or approved fallback rather than restoring prohibited backups or fabricating defaults. Count under privacy/policy replay blocks rather than retryable transient errors that trigger endless retries.

## 21. Root-Cause Analysis and Upstream Source Improvement After Quarantine

### 21.1. Quarantine Contains Impact; RCA Removes Root Causes

| Case | Hypothesis to **Verify** | Correction | Preventive Control |
| --- | --- | --- | --- |
| S102 NULL | Source mapper/import dropped required column. | Authorized r2 qty 2. | Server-side required-field invariants, contract tests. |
| S103 negative | Return sign or quantity mapping inverted. | r2 qty 2 post-RCA. | Status-aware quantity validation, return contracts. |
| S104 WMS mismatch | Source mapping or WMS snapshot lag/error. | Reconcile truth; fix faulty side. | Automated WMS-to-source reconciliation. |
| S105 conflict | Concurrent producer writes raced without revision lock. | Owner-approved r2/supersession. | Atomic revision allocation / optimistic locking. |
| S107 pending + late | Slow warehouse reference or queue lag. | Final `WH-R2` + revalidate/waiver. | Reference finality checks and usable SLA alerts. |
| S108 missing expected | Outbox/CDC drop, connector bug, or bad manifest. | Producer replay or manifest fix. | Source keyset/outbox/offset completeness audits. |
| S109 unexpected | Tenant/route misconfiguration or stale manifest. | Authorized route/rejection fix. | Strict source tenant scoping and key membership gates. |

Table entries represent **hypotheses**. Trace producer → ingest → transform → serving across pinned snapshots to locate the earliest faulty boundary using controlled reproduction and owner sign-off. If downstream transformation corrupted values, fix the transform/contract rather than asking the producer to alter valid raw inputs.

### 21.2. Avoiding Fake Improvements That Hide Defects

`COALESCE(delivered_qty, 0)` masks missing `S102` into invalid `0`; `ABS(-2)` masks `S103` return-sign bugs; `DISTINCT` masks `S105` payload conflicts; `last receipt wins` picks arbitrary truth; synthesizing `S108` from expected tables without source events **fabricates business facts**. Real improvements eliminate upstream defect generation while preserving completeness, revisions, audits, and consumer accuracy.

### 21.3. Post-Fix Recurrence Controls

If replays keep making outputs clean while the producer still emits `S104 qty=5` every day, the team is merely patching symptoms. Track confirmed upstream defect emissions, manifest coverage, WMS deltas, revision collisions, corrected/rejected counts, mandatory check coverage, late-arrival SLAs, and post-fix recurrence by causal signature and producer version. Never declare quality “improved” simply because quarantine counts fell after disabling a rule.

### 21.4. Timeline of a Source Correction

~~~text
T0: producer emits S104 qty5
T1: ingestion stores SRC-S1 receipt
T2: DQ finds WMS-R1 expected4, case QUARANTINED
T3: owner confirms first wrong boundary in producer
T4: producer deploys qty mapping fix
T5: authorized S104 r2 qty4 and repair evidence arrive
T6: replay builds candidate with pinned source/reference versions
T7: mandatory rules + full keysets verified, owner approves
T8: consumer version promoted and notification delivered
T9: recurrence check on future producer events
~~~

Never treat T4 deployment as T7 verification: historical `S104 r1` remains wrong, T5/T6 can still fail, and required scopes B/C remain pending. Fixing one case does not declare the entire data product ready.

## 22. Anti-Patterns: Designs That Look Functional Yet Break Semantics

| Anti-Pattern | Consequence | Replacement |
| --- | --- | --- |
| Validating JSON schema only, skipping business/ref checks. | `qty=5` passes syntax yet breaks WMS=4. | Six-dimensional DQ + authoritative WMS comparison. |
| Logging `error_message` while deleting raw payload. | Cannot reproduce/RCA; evidence lost. | Restricted immutable raw store + provenance refs. |
| Treating DLQ as a catch-all bucket for hard problems. | Missing `S108` has no raw event; upstream loss invisible. | Source manifest / expected-keyset gap ledger. |
| Marking any missing ref as confirmed invalid. | Pending `WH-R1` wrongly flags `S107` orphan. | `PENDING_REFERENCE` until reference finalizes. |
| Treating SQL timeout as `0 invalid`. | Checker failure turns into fake `PASS`. | `CHECK_ERROR/UNKNOWN` + bounded retries. |
| Measuring completeness via `observed / expected` counts alone. | `8/8` passes despite missing `S108` and extra `S109`. | Bidirectional expected↔observed set difference. |
| Using raw `COUNT(*)` as business operations count. | `S101` retries and `S106` revisions double-count. | Logical key / current-revision grain. |
| Hiding `S105` conflict with `DISTINCT` / last-write-wins. | Picks unverified arbitrary payload. | Per-revision fingerprint check + quarantine. |
| Hiding missing fields with `COALESCE(NULL, 0)`. | `S102` masquerades as numeric value. | Nullable DTO, `wasNull()`, explicit finding. |
| Running `ABS(-2)` without checking return semantics. | Quietly mutates `S103` without authority. | RCA + owner-approved source correction revision. |
| Blind `ON CONFLICT DO NOTHING` without digest compare. | Different bytes on same key silently vanish. | Unique constraints + payload hash/content/version checks. |
| ACKing Kafka offsets before durable DB findings commit. | Crash loses defective events permanently. | Commit DB prior to ACK + idempotent dedup. |
| Assuming DB commit guarantees exactly-once WMS side effects. | Replays risk duplicate stock deductions. | External operation ledger + idempotency + reconciliation. |
| Buffering all rows in Java Lists despite small `setFetchSize`. | Heap OOM and long-held DB connections. | Bounded streaming cursor + SQL/global reconciliation. |
| Advancing checkpoints before findings commit. | Crashes skip faulty records permanently. | Atomic chunk outcomes+findings+cursor or idempotent replay. |
| Summing per-chunk distinct counts. | Shipments spanning chunks double-count. | Business-key sharding or global SQL distincts. |
| Allowing stale workers to write after lease timeout. | Races and pointer regressions. | Lease fencing generations + CAS guards. |
| “Fixing” sources by `UPDATE` on curated tables. | Raw producer stays broken; audit trail destroyed. | Approved source revisions + replay/backfill. |
| Retrying unchanged broken payloads endlessly. | Poison retry storm. | Halt; route to owner repair or reference wait. |
| Treating a JSON snapshot string as population proof. | Could still read drifted tables. | Immutable snapshot-membership/transaction attestations. |
| Deleting `S109` from raw just to make keysets green. | Conceals upstream misrouting and breaks audit. | Quarantine + routing owner resolution. |
| Fabricating `S108` from expected tables lacking source events. | Invents business facts. | Authoritative producer replay / manifest correction. |
| Promoting hand-typed `S2` target `VALUES` as “source fixed”. | Proves zero producer emissions. | End-to-end source-to-target provenance/manifest verification. |
| Flipping historical late arrivals to `PASS` after backfill. | Falsifies SLA metrics. | Keep original deadline separate from current completeness. |
| Evaluating pass rates over executed rules only. | 5 executed checks masquerade as “100%”. | Expected rule registry + `LEFT JOIN` verification. |
| Letting weighted scores waive identity conflicts. | Risks duplicate external side effects. | Non-waivable hard gates per policy. |
| Issuing permanent/unscoped waivers without approvers. | Permanently disables controls. | Versioned, scoped, expiring approved waivers. |
| Exposing raw PII in shared DLQs/dashboards. | Privacy/security breach. | Encrypted vault, scoped pointers, retention policy. |
| Restoring erased raw records from backups during replay. | Violates retention/erasure compliance. | Suppression tombstones + policy block. |
| Counting closed tickets as pipeline success. | Producers keep emitting defects. | Track upstream prevention, recurrence, and consumer recovery. |

## 23. Sixty Boundary Test Cases

Every test specifies `input fixture/permissions`, expected states/outcomes/denominators, assertions, snapshot/rule versions, and execution evidence. **Never** mark an unexecuted test `PASS`. Run production tests in isolated environments with synthetic data — never inject faults directly into live fulfillment pipelines.

### 23.1. Group A — Identity, Completeness, and Six-Dimensional Rules (T01–T15)

| Test | Input / Condition | Mandatory Outcome |
| --- | --- | --- |
| **T01** | 11 physical receipts / 8 distinct observed / 8 expected. | `COUNT_MATCH_ONLY`, never `PASS`. |
| **T02** | Expected `S108` absent from raw. | `MISSING_EXPECTED` case with 0 raw receipt links. |
| **T03** | Raw `S109` outside expected set. | `EXTRA_OBSERVED` quarantine; never silently reassign tenant. |
| **T04** | Source B required, manifest `PENDING`, 0 raw rows. | `PENDING_SOURCE`/`UNKNOWN`; no `PASS`. |
| **T05** | Source C required, missing manifest and raw. | `MISSING_MANIFEST`/`UNKNOWN`; must appear in report. |
| **T06** | Finalized manifest declares `expected=0`, `observed=0`. | Verified empty scope; `0/0` reported `N/A`. |
| **T07** | `S101` two identical receipts. | One logical shipment; exact retry; does not prove single stock effect. |
| **T08** | `S105` same `r1`, two fingerprints. | `QUARANTINE` conflict; refuse last-receipt-wins. |
| **T09** | `S106` `r1 qty=2`, `r2 qty=3` authorized. | Current `r2`; `r1` history retained. |
| **T10** | `S102` quantity SQL `NULL`. | Completeness `FAIL`; Java nullable `Long` != 0. |
| **T11** | `S103` `qty=-2` on `DELIVERED`. | Validity `FAIL`; no automatic `ABS`. |
| **T12** | `S104` `qty=5`, `WMS-R1 qty=4`. | Accuracy `FAIL` despite positive-quantity `PASS`. |
| **T13** | `S107` warehouse `W-C` pending. | Parent `UNKNOWN`/`PENDING`; not confirmed orphan. |
| **T14** | `S107` ingested 10:00 vs deadline 08:00. | `7,200s` late; historical `FAIL`. |
| **T15** | WMS snapshot shifts mid-evaluation. | Snapshot mismatch; invalidate and re-evaluate. |

### 23.2. Group B — Quarantine Evidence, Lifecycle, and Triage (T16–T30)

| Test | Input / Condition | Mandatory Outcome |
| --- | --- | --- |
| **T16** | `S105` case attaches 2 receipt refs. | One logical case keeping all raw evidence refs. |
| **T17** | `S108` case lacks raw URI. | Missing gap persisted alongside expected manifest ref. |
| **T18** | Fingerprint `NULL` within same-revision group. | `UNKNOWN`/incomplete fingerprint evidence; refuse retry `PASS`. |
| **T19** | Identical physical coordinates with altered bytes/digest. | Integrity alert; never suppress via `DO NOTHING`. |
| **T20** | Differing case type/tenant/source sharing shipment ID. | Unique case identity per full semantic tuple. |
| **T21** | Concurrent repair proposals on same `state_version`. | Optimistic CAS commits at most one transition. |
| **T22** | Direct `QUARANTINED → RELEASED` transition attempt. | Guard rejects; revalidation required. |
| **T23** | SQL checker timeout on `S104`. | `CHECK_ERROR`/`UNKNOWN`; never confirmed data violation. |
| **T24** | Scan finds 2 defects then crashes. | Confirmed findings kept; `invalid_total` remains `UNKNOWN`. |
| **T25** | `WH-R1 W-C PENDING` alongside `S107` late `FAIL`. | Two separate findings kept; case disposition `HOLD`. |
| **T26** | Root-cause owner hasn't verified WMS truth yet. | `REPAIR_PROPOSED` cannot promote to `APPROVED`. |
| **T27** | Repair request targets outdated snapshot/policy. | `STALE`/`CONFLICT`; review before replay. |
| **T28** | Raw evidence erased per approved privacy policy. | Replay blocked; suppression tombstone honored. |
| **T29** | Incident audit leaks PII in diagnostic text. | Privacy test fails; emit redacted safe refs only. |
| **T30** | Single case carries multiple rule findings. | Ledger retains every reason/outcome without overwriting. |

### 23.3. Group C — Durable Intake, Replay, Crashes, and Concurrency (T31–T45)

| Test | Input / Condition | Mandatory Outcome |
| --- | --- | --- |
| **T31** | Kafka ACK before DB commit followed by crash. | Test detects lost data; forbids early ACKs. |
| **T32** | Crash after DB commit before Kafka ACK. | Redelivery deduplicates cleanly; zero duplicate raw/cases. |
| **T33** | Outbox sent yet not marked delivered. | Receiver inbox deduplicates on redelivery. |
| **T34** | `ON CONFLICT DO NOTHING` on same key / differing bytes. | Contract test detects silent conflict masking. |
| **T35** | Stale Worker A writes with old fencing generation after B. | Reject stale worker output. |
| **T36** | `S102` repair approved while source advanced snapshot. | `ReplayPreflight` returns `STALE_SOURCE_SNAPSHOT`. |
| **T37** | Replay `S102` same request/payload across 3 attempts. | One semantic replay; zero duplicate business effects. |
| **T38** | Worker generates random operation ID per retry. | Side-effect idempotency test fails. |
| **T39** | Checkpoint cursor=500 advances before finding 470 commits. | Missing finding caught; atomic checkpoint enforced. |
| **T40** | Replay crashes after writing 5 of 8 candidate rows. | Partial staging; global completeness cannot `PASS`. |
| **T41** | Source advances `S1→S2` while reprocess reads unpinned live table. | Cross-snapshot contamination caught; rebase/new evaluation. |
| **T42** | `S105` receipts split across chunks. | Global conflict detection stays exact. |
| **T43** | Summing per-chunk distinct shipment counts. | Reject double count; use global key reconciliation. |
| **T44** | Network drops mid-WMS stock call leaving outcome unknown. | Query provider operation ledger / idempotent retry; never allocate new effect ID. |
| **T45** | Source correction arrives concurrently with replay request. | Fencing, owner approval, and semantic request dedup protect state. |

### 23.4. Group D — Publication, Governance, and Monitoring (T46–T60)

| Test | Input / Condition | Mandatory Outcome |
| --- | --- | --- |
| **T46** | 8 required: 5 `COMPLETE`, 2 `PENDING`, 1 `MISSING`. | Completion coverage 62.5%; never `READY`. |
| **T47** | Rule results lack required `C/SOURCE_KEYSET`. | Expected-left query surfaces `MISSING_RESULT`. |
| **T48** | 5 `COMPLETE/FAIL` plus 3 incomplete results. | Confirmed `BLOCK` plus explicit incomplete-evidence flags. |
| **T49** | Zero expected rule instances due to config fault. | Gate `HOLD`, never vacuous `PASS`. |
| **T50** | Mandatory rule carries SQL `NULL` invalid count. | `UNKNOWN` vs measured 0; refuse coercion. |
| **T51** | Proposed `CAND-S2` matches 8 keys yet lacks source lineage. | Block publication; demand source/correction provenance. |
| **T52** | Proposed `S2` values match WMS and `WH-R2`. | Candidate-value pass only, not global release readiness. |
| **T53** | `S107` historically late, current reference now final. | Historical late stays `FAIL`; current release may need waiver. |
| **T54** | Unresolved `S109` raw extra persists post-`S2` target. | Source discrepancy keeps blocking/holding. |
| **T55** | Waiver omits owner, scope, or expiry. | Reject waiver; never convert defect into `PASS`. |
| **T56** | Publisher CAS `PUB-S0→PUB-S2` after `PUB-S3` published. | Reject stale promotion. |
| **T57** | Notification outbox fails after pointer commit. | Retry notification only; never replay business effects. |
| **T58** | Reporting drops active quarantine cases from P95 dwell. | Flag survivorship bias; display active backlog age. |
| **T59** | Raw PII exposed via quarantine UI/API. | Security/privacy test fails; restrict and redact. |
| **T60** | Source checker missing while weighted score hits 99.9%. | Mandatory hard gate blocks/holds appropriately. |

### 23.5. Five Failure-Injection Drills to Execute Hands-On

**Drill A — Equal Counts With Divergent Membership**

~~~text
source manifest expected={S101,...,S108}
observed raw={S101,...,S107,S109}
naive query: COUNT(DISTINCT)=8, expected=8
correct outcome: missing S108 + extra S109, FAIL
~~~

**Drill B — Missing Key Without Raw Payload**

~~~text
case S108 from expected registry, no receipt links
mutation: require receipt_id NOT NULL for every case
expected: schema/design test FAIL for source-gap support;
  keep separate gap case and request authoritative replay
~~~

**Drill C — Crash After DB Commit**

~~~text
same Kafka record redelivered due missing offset ack
mutation: new case ID random per processing attempt
expected: idempotency test FAIL; one receipt identity,
  one semantic case per snapshot/policy/type,
  no duplicate external effect
~~~

**Drill D — Mixed Snapshots During Rebuild**

~~~text
SRC-S1 old receipts, SRC-S2 corrections appended
mutation: reprocess reads all by business_date only
expected: cross-snapshot contamination detected;
  use immutable snapshot membership/as-of policy
~~~

**Drill E — Quality Gate Missing Mandatory Checks**

~~~text
8 required check instances
5 COMPLETE/FAIL, 2 PENDING, 1 MISSING_RESULT
mutation: score based only on completed runs
expected: confirmed failure BLOCK and incomplete
  required evidence shown; no READY
~~~

If fault injection was not actually run or lacks execution logs, mark `NOT_EXECUTED`. An unexecuted simulation proves nothing about production recovery resilience.

## 24. Practice Exercises

### Exercise A — Expected Keys vs Row Counts

~~~text
manifest SRC-S1 expected S101..S108
raw physical receipt IDs 1..11
observed shipment IDs S101..S107 and S109
source B manifest=PENDING; source C manifest absent
~~~

**Tasks:**

1. Compute physical receipt count, distinct observed IDs, and expected IDs.
2. Why doesn't `observed count = expected count` justify `PASS`?
3. Write bidirectional SQL identifying missing/extra shipment IDs using the full composite key.
4. Count distinct observed source revisions; why does this exceed distinct observed IDs?
5. Does `S108` have a raw payload to push into a DLQ? Which case type applies?
6. How must Sources B and C appear in the quality report?
7. If A has finalized `expected=0` and `raw=0`, what is the `0/0` rate?
8. If C is no longer required, who holds authority to update the required-scope registry?

### Exercise B — Routing and Findings

~~~text
S102 qty=NULL
S103 qty=-2
S104 qty=5, WMS qty=4
S105 same revision two payloads
S107 warehouse W-C pending, ingestion late
S109 unexpected extra source key
~~~

**Tasks:**

1. State the rule dimension and finding reason for each shipment.
2. May `S105` pick the newest receipt as truth?
3. How many logical `S106` shipments belong in the current snapshot?
4. How do `S107`'s parent outcome and timeliness outcome differ?
5. Contrast remediation workflows for `S109` vs `S108`.
6. If `WMS-R1` suffers an outage while checking `S104`, is that a confirmed mismatch?
7. Why keep multiple findings per case alongside one single disposition?
8. Define four case states and their transition guards.

### Exercise C — JDBC, Transactions, and Kafka Crashes

~~~text
receive S105 receipt6
persist raw to PostgreSQL
find conflict with receipt7
write quarantine case and outbox
ack source offset
~~~

**Tasks:**

1. Specify the proper durability and ACK sequence.
2. Recovering from a crash after DB commit yet before source ACK: how does it behave?
3. Crashing after source ACK before DB commit causes what defect?
4. Identical Kafka coordinates carrying differing digests: what is the fix?
5. Outbox dispatched yet unacked: how are duplicate side effects prevented?
6. Why doesn't Kafka EOS automatically guarantee exactly-once WMS stock adjustments?
7. What gets lost if checkpoint `cursor=500` commits before `finding 470` is durable?
8. Two workers concurrently approve case version 0: which concurrency control stops races?
9. Why must JDBC `ResultSet` never read a nullable SQL quantity straight into primitive `long`?

### Exercise D — Correction and Replay

~~~text
SRC-S1:
S102 r1 NULL; S103 r1=-2
S104 r1=5 vs WMS4
S105 r1 conflicting payloads
S107 WH-R1 pending, historical late
S108 completely absent; S109 unexpected

SRC-S2: proposed authorized corrections
WH-R2: proposed final warehouse reference
~~~

**Tasks:**

1. When is simple re-evaluation sufficient without a new source event?
2. When is producer replay mandatory because no raw record arrived?
3. Should `S102` be fixed via raw `UPDATE` or a new source revision?
4. Does `S105/r2` erase the `r1` conflict from audit history?
5. Why can't a manually populated `CAND-S2` table prove `SRC-S2` was validly emitted?
6. With unresolved `S109`, what must the release gate enforce?
7. Does `S107`'s historical lateness flip to `PASS` after correction?
8. List five mandatory preconditions prior to queuing a replay.
9. A replay request executes three attempts: may it trigger three external stock adjustments?

### Exercise E — Global Mandatory Quality Gate

~~~text
required rule instances=8
stored results=7
COMPLETE=5, all five FAIL
PENDING=2
MISSING_RESULT=1
A manifest COMPLETE, B PENDING, C MISSING
CAND-S2 has 8 manually constructed target rows
~~~

**Tasks:**

1. Compute stored-result coverage and mandatory completion coverage.
2. May quality pass when five completed rules all `FAIL`?
3. Does `raw=0` on B/C indicate zero violations or another status?
4. Why aren't 8 matching target rows sufficient for release?
5. A SQL checker times out leaving `invalid_count` NULL: how should Java map it?
6. Under what governance controls may a historical lateness waiver be granted?
7. Distinguish `READY_FOR_OWNER_APPROVAL` from `RELEASED`.
8. Given an empty expected registry, may Java call `allMatch(PASS)` and publish?
9. Name four release gates independent of rule counts.

### Exercise F — Backlog, Metrics, and Retention

~~~text
raw linked receipts in cases=7
logical cases=7
rule findings=8
before CAS: QUARANTINED=5, PENDING_EVIDENCE=1
            SOURCE_GAP_BLOCKED=1
~~~

**Tasks:**

1. Why don't 7 linked receipts imply 7 bad expected business IDs?
2. Why don't 8 findings across 7 cases mean 8 defective shipments?
3. After CAS `S105 → REPAIR_PROPOSED`, how do backlog state counts shift?
4. Propose eight SLIs monitoring quarantine, replay, and readiness.
5. Why does closed-case P95 dwell time introduce survivorship bias?
6. How must replay behave once raw evidence is lawfully erased?
7. How should APIs respond when an unauthorized consumer demands raw quarantine PII?
8. Contrast technical DLQ vs business quarantine in three ways.

### Exercise G — Production Integration Design

~~~text
100 required tenant/source/day scopes
94 final authoritative source manifests
1500 expected mandatory DQ evaluations
1410 COMPLETE, 60 PENDING, 20 CHECK_ERROR, 10 MISSING_RESULT
400 active business quarantine cases
25 authorized repair proposals approved
20 replay requests VERIFIED, 5 PENDING
source-to-usable timeliness remains critical in one domain
Kafka source streams, PostgreSQL case ledger
12 pods running replay and checker workers
~~~

**Tasks:**

1. Compute manifest coverage and mandatory completion coverage.
2. Can the overall data product be declared `READY`? Why or why not?
3. Compute replay verification rate assuming one request per approved proposal.
4. Design Kafka + Postgres transaction, outbox, inbox, and crash recovery.
5. Distinguish stable case ID, replay request ID, and external operation ID.
6. How should concurrency and fencing operate across 12 worker pods?
7. Design authority, retention, and security policies for quarantine data.
8. Provide one concrete check per each of the six `DATA_QUALITY` dimensions.
9. Outline a unified runbook handling missing sources, bad WMS values, checker errors, and replay collisions.
10. Write an executive status summary avoiding mistaking 20 verified replays for overall source/checker completeness.

## 25. Suggested Answers and Reasoning

### Answer A — Expected IDs and Silent Sources

1. **11 physical receipts, 8 observed distinct shipment IDs, 8 expected distinct IDs.** Two 8s matching reflects count equality only.
2. Expected `S101..S108` vs actual `S101..S107, S109`. Source **misses `S108` and adds extra `S109`**; exact keysets mismatch despite `8=8`.
3. Follow Section 4.1 SQL: build `expected_ids` from finalized manifest `SRC-S1`, `observed_ids` from distinct scoped raw rows, and compute `expected EXCEPT actual` alongside `actual EXCEPT expected`. Track NULL IDs separately against pinned snapshots.
4. Distinct source revisions equal **9**: `S106` contributes both `r1` and `r2`, while `S101` retries and `S105` conflicts retain one revision ID per shipment. Revision counts differ from business shipment counts.
5. `S108` has no raw receipt for a DLQ. Open a **`MISSING_EXPECTED` source-gap case** tied to the authoritative manifest requesting producer outbox/CDC replay without fabricating payloads.
6. B (`PENDING`) and C (`MISSING_MANIFEST`) must generate explicit evaluation rows from the **required source registry**; `0 observed` never becomes `PASS` or `expected=0`.
7. Authoritative `COMPLETE expected=0` with `raw=0` forms a verified empty scope; report `0/0 = N/A`, never auto-printing `100%`.
8. Altering the required-scope registry alters product scope/policy and requires domain/product owner approval, versioning, consumer communication, and audit — never drop C unilaterally to force green.

### Answer B — Rule Outcomes and Dispositions

1. `S102` required-field completeness `FAIL`; `S103` `DELIVERED` qty validity `FAIL`; `S104` WMS accuracy `FAIL`; `S105` same-revision uniqueness/consistency conflict `FAIL`; `S106` valid revision correction candidate; `S107` warehouse consistency `UNKNOWN/PENDING` plus historical timeliness `FAIL`; `S109` unexpected extra source key quarantine.
2. **No.** Two distinct fingerprints at identical revision 1 represent conflicting source truth. Require owner supersession rather than newest-receipt / last-writer-wins.
3. One logical shipment `S106` at current `r2 qty=3` when monotonic revision contracts hold; both physical revisions stay in audit history.
4. `S107 WH-R1/W-C` pending means insufficient reference evidence (`UNKNOWN`), whereas post-deadline arrival is a confirmed fact (`FAIL`, 7,200s); the two outcomes remain independent.
5. `S109` has raw data outside expected scope → quarantine and routing triage. `S108` is expected with zero raw data → source-gap incident and producer replay. Never route both via a single generic “DLQ retry”.
6. **No.** A WMS query outage produces `CHECK_ERROR`/`UNKNOWN`; accuracy mismatch confirms only when finalized `WMS-R1` returns `4` against `5`.
7. Per-rule findings preserve exact reasons, evidence, and measurement states; case disposition summarizes policy precedence. `S107` combines late `FAIL` and pending parent into `HOLD`; storing a single code loses one obligation.
8. E.g., `QUARANTINED → REPAIR_PROPOSED` needs RCA; `REPAIR_PROPOSED → REPAIR_APPROVED` needs source owner; `REPAIR_APPROVED → REPLAY_QUEUED` needs durable request/outbox; `REVALIDATING → READY_TO_RELEASE` needs complete mandatory checks and exact keysets, enforced with CAS/fencing and auth on every edge.

### Answer C — Durable Transactions and Crashes

1. Persist raw receipt/coordinates, evaluate rules, persist findings/cases/outbox, **commit DB**, then ACK source offset — backed by unique/idempotent keys against redelivery.
2. Kafka redelivers because offset remained unacked while DB persisted state. Verify matching physical coordinates and digest, deduplicate intake/cases without multiplying stock effects, then ACK after confirming durability.
3. Broker advanced past the message while DB rolled back → **risk of permanent data loss**. Faulty ordering; commit DB first.
4. Matching coordinates with differing digests represent an integrity conflict never to ignore via `ON CONFLICT DO NOTHING`. Alert/hold and inspect topic generations, raw bytes, and security.
5. Receivers deduplicate on `outbox_event_id` and semantic effect IDs; dispatchers safely resend identical identities. External inventory APIs must enforce transactional idempotency.
6. Kafka EOS covers Kafka-to-Kafka processing/offsets under proper isolation, not external PostgreSQL or WMS inventory APIs atomically. Business operation identities and WMS reconciliation remain mandatory.
7. Advancing `cursor=500` before `finding 470` commits drops record 470's defect permanently on restart. Commit chunk findings, completion, and cursor atomically or run idempotent chunk replay.
8. `state_version` CAS, approved change refs, owner auth, and worker lease/fencing generations rejecting stale writers.
9. JDBC `ResultSet.getLong` maps SQL `NULL` to primitive `0`; pair with `wasNull()` into nullable `Long`. Otherwise `S102` NULL misclassifies as qty `0`.

### Answer D — Corrections, Replay, and Historical Truth

1. When `S107`'s `WH-R1` moves to finalized `WH-R2`, **re-evaluate** parent consistency over the existing payload without forcing producer re-emission (creating a fresh evaluation identity if policy/refs shift).
2. `S108` lacks any raw receipt and requires tracing authoritative producer records/outboxes for source replay — never hand-typing an expected target row as truth.
3. Remediate `S102` via source-authorized revision `r2 qty=2`, retaining `r1 NULL/receipt 3` untouched in raw and audit ledgers.
4. **No.** `S105/r1`'s dual fingerprints stay in raw/audit history; `r2` becomes usable only after owner-approved supersession and revalidation.
5. `CAND-S2` comes from manual SQL `VALUES`, which can match WMS even if the producer never emitted corrections or extra `S109` persists. Require source-to-output lineage, `SRC-S2` manifests, approved correction receipts, and operation ledgers.
6. Unresolved extra `S109` can keep blocking under source-input parity policies even when the serving target holds the exact 8 expected keys. Owners must resolve routing/manifests and log disposition without erasing raw evidence.
7. **No.** `S107` arrived `7,200s` late against the original deadline; current `WH-R2` consistency passes while historical timeliness stays `FAIL` unless explicitly waived under scoped owner approval.
8. Approved source repair, open case at expected version, current source snapshot matching expected, authorized raw evidence present, privacy replay permitted, valid worker lease, pinned processor/rule versions, deterministic replay ID, and safe external side-effect rules.
9. One stable replay request may span three attempts **without causing three stock deductions**; external side effects execute strictly per authorized business operation identity with idempotency and ledger reconciliation.

### Answer E — Mandatory Rule Gate

1. Stored results `7/8 = 87.5%`, yet mandatory completion is **`5/8 = 62.5%`** (2 `PENDING` and 1 `MISSING_RESULT` remain incomplete).
2. **No.** Five completed rules all `FAIL` as confirmed DQ blockers while three obligations remain incomplete; report both facts independently without averaging.
3. Source B manifest is `PENDING` (`raw=0` is `UNKNOWN`); C lacks a manifest (`MISSING_MANIFEST`/`MISSING_RESULT`). Never assume empty scopes lacking finalized authority.
4. Eight matching target rows could be manually fabricated SQL `VALUES`. Require source correction lineage, `SRC-S2` manifest, resolved `S109`, complete mandatory rules, aligned reference/policy versions, historical SLA preservation, and owner release sign-off.
5. Map SQL `NULL` via nullable `Long` + `rs.wasNull()`; SQL checker timeouts map to `CHECK_ERROR`/`UNKNOWN` with `invalid_count=UNKNOWN`, never `0` or `PASS`.
6. Scoped historical lateness waivers apply only upon business/risk owner sign-off naming tenant, source, period, rule version, reason, expiry, and impact without breaching non-waivable controls — keeping original SLA `FAIL` preserved.
7. `READY_FOR_OWNER_APPROVAL` certifies technical gates and evidence for review; `RELEASED` represents an atomic version-pointer promotion post-approval with notifications and audits.
8. **No.** An empty expected rule registry violates configuration expectations. `allMatch` returns vacuously true on empty streams, so reject empty registries and compare exact rule instance ID sets.
9. Finalized source manifests/keysets; verified source-to-candidate correction lineage; finalized aligned reference snapshots; privacy/authorization compliance; zero unresolved critical conflicts; owner approval and rollback plans.

### Answer F — Metrics and Privacy

1. The 7 linked receipts include **two receipts for `S105`** and zero for missing `S108`, while the 7 cases include out-of-scope `S109` — never report 7 links as 7 faulty expected IDs.
2. `S107` triggers two findings (late `FAIL`, pending parent `UNKNOWN`) on one logical shipment: 8 findings != 7 affected IDs.
3. Pre-CAS: 5 `QUARANTINED` (`S102`/`S103`/`S104`/`S105`/`S109`), 1 `PENDING_EVIDENCE` (`S107`), 1 `SOURCE_GAP_BLOCKED` (`S108`). Post-CAS `S105→REPAIR_PROPOSED`: 4 `QUARANTINED`, 1 `REPAIR_PROPOSED`, 1 `PENDING_EVIDENCE`, 1 `SOURCE_GAP_BLOCKED`.
4. Physical receipts, expected keyset coverage, mandatory rule completion, quarantine entry/dwell, pending reference age, source gaps, conflict counts, replay attempts/request, verified replays, outbox lag, checker error rate, and source-to-usable lateness.
5. Stuck unresolved cases disappear from closed-case dwell distributions, making P95 look artificially fast as the hardest bugs rot. Pair resolution times with active backlog age and overdue severity.
6. Honor suppression markers, block replay permanently per privacy policy, and apply owner-approved fallbacks — never restore erased backups illegally or fabricate inputs.
7. Deny unauthorized reads with non-disclosing errors while exposing only role-authorized aggregate statuses and safe reason codes backed by scoped authentication and restricted pointers.
8. Technical DLQ handles transport/parser/broker failures on unparseable bytes; business quarantine isolates parsed identified events failing domain rules; source gap `S108` marks expected events missing entirely from raw; checker failures represent execution `UNKNOWN` rather than bad business records.

### Answer G — Production Design

1. Manifest coverage: `94/100 = 94%`. Mandatory rule completion: `1,410/1,500 = 94%`; 90 rules remain incomplete (`60 PENDING`, `20 CHECK_ERROR`, `10 MISSING_RESULT`).
2. **No.** Six unfinalized source scopes, 90 incomplete mandatory rules, 400 active quarantine cases, and unresolved critical timeliness keep the product at `HOLD`/`BLOCK` per policy. Confirmed critical `FAIL`s block immediately regardless of pending checker gaps.
3. Assuming a 1:1 ratio of proposals to requests, verified rate is `20/25 = 80%` (5 `PENDING`), subject to verifying scopes, source versions, and eligibility rather than blindly dividing approvals.
4. Kafka consume → atomic Postgres transaction (raw + case/finding + outbox) → commit → ACK offset; duplicate post-commit deliveries deduplicate via physical coordinate + digest. At-least-once outbox → receiver inbox/operation idempotency with WMS ledger checks on uncertain commits. Bounded poison retries + snapshot pinning + expected-key reconciliation.
5. Case ID keys `(tenant, source, date, shipment, snapshot, type, policy)`; replay request ID keys `(approved repair, target snapshot, processor/policy versions, purpose)`; external operation ID originates from authoritative warehouse contracts. Attempt IDs vary per run without creating duplicate external effects.
6. Enforce global scheduler leases and concurrency budgets sized to DB/Kafka/WMS capacity; separate intake/output pools, per-tenant fairness, bounded queues/backpressure, and fencing generations + CAS across all 12 pods instead of relying on local JVM semaphores.
7. Require source-owner approvals, encrypted raw vaults, short-lived scoped pointers, append-only audits/versioning, per-tenant ACLs, legal holds/erasure tombstones, signed dual-control repairs for high impact, and authenticated rate-limited replay APIs.
8. Completeness: expected keyset parity & required qty; Validity: `DELIVERED qty > 0`; Accuracy: WMS qty match; Consistency: temporal warehouse parent; Uniqueness: one canonical fingerprint per revision + external operation identity; Timeliness: verified usable by original deadline.
9. Runbook: durable intake/ACK ordering; pin scopes/manifests; bidirectional keyset and WMS diffs; separate `CHECK_ERROR` from confirmed violations; quarantine/hold with safe pointers; RCA earliest wrong boundary; owner correction or producer replay; idempotent transactions/outbox/fencing; full 6-dimension revalidation on new snapshot; owner-approved promotion; consumer notifications and recurrence checks.
10. Sample executive summary:

    > Across 100 required source scopes, 94 hold finalized authoritative manifests (94%). Out of 1,500 mandatory quality evaluations, 1,410 completed (94%), leaving 60 `PENDING`, 20 `CHECK_ERROR`, and 10 `MISSING_RESULT`. Meanwhile, 400 active quarantine cases await impact triage and owner resolution. Although 20 of 25 approved repairs verified cleanly (80% assuming 1:1 request mapping), verified repairs substitute for neither missing source finality nor incomplete checker coverage, and critical timeliness breaches persist. Accordingly, the data product is **not `READY`** and remains `HOLD`/`BLOCK` per policy. Priorities are finalizing the six missing manifests, resolving checker errors and missing evaluations, resolving critical cases/side effects, reprocessing via evidenced source revisions, validating all six DQ dimensions and historical SLAs, and only then seeking owner release approval.

Success means **correct business data, verifiable evidence, and single business side effects** across crashes and replays — never merely a high count of “successful” replay jobs.

## 26. Operational Checklist Before Quarantining, Remediating, and Publishing

### 26.1. Source Scope and Data Contracts

- [ ] Tenant, source, business date, and expected-membership authority defined.
- [ ] Source manifest independent of raw receipts with verifiable finality.
- [ ] Silent/missing expected scopes surfaced instead of dropped by observed-only queries.
- [ ] Physical receipts, logical keys, source revisions, and business side-effect operations kept distinct.
- [ ] Source snapshots, reference snapshots, and policy versions strictly pinned.
- [ ] Bidirectional expected↔observed keyset reconciliation enforced instead of count equality.
- [ ] Dedicated rules covering NULL business IDs and invalid revisions/fingerprints.
- [ ] WMS/warehouse references carry authority, effective intervals, units, and snapshot contracts.
- [ ] Deadlines enforce explicit timezones/calendars while keeping historical SLAs immutable.
- [ ] All six DQ dimensions carry rule IDs, versions, severities, eligible grains, and owners.

### 26.2. Quarantine Cases and Evidence

- [ ] Confirmed critical `FAIL` routes to quarantine; `UNKNOWN` references route to `HOLD`.
- [ ] Technical DLQs and business quarantine preserve distinct reasons, owners, and lifecycles.
- [ ] Missing-source gap cases support **zero raw receipt links** paired with expected manifest refs.
- [ ] Case identity scoped by full `(tenant, source, date, key, snapshot, type, policy)`.
- [ ] Raw URIs, digests, schema IDs, and broker coordinates protected under access control.
- [ ] Versioned canonical fingerprints detect differing-payload conflicts on matching revisions.
- [ ] Multi-rule findings stay intact without collapsing outcomes or measurement states.
- [ ] Checker `CHECK_ERROR` logs at execution-attempt grain, never as confirmed data defects.
- [ ] Transition audit logs are append-only with actor/decision refs, timestamps, and state versions.
- [ ] PII, credentials, and sensitive raw payloads kept out of shared monitoring logs.
- [ ] Retention, legal hold, and erasure suppression tombstones documented in runbooks.
- [ ] Quarantine storage enforces ownership instead of turning into an unowned data swamp.

### 26.3. Durable Intake, Transactions, and Concurrency

- [ ] Raw receipts, digests, and intake coordinates persist durably before ACKing source offsets.
- [ ] Cases, findings, outbox transitions, and checkpoints define atomic/idempotent guarantees.
- [ ] Duplicate physical coordinates verify payload digests instead of silent `DO NOTHING`.
- [ ] Kafka → DB → outbox boundaries documented honestly without claiming distributed exactly-once.
- [ ] Receiver inboxes / business effect ledgers deduplicate at-least-once outbox deliveries.
- [ ] Replay request IDs separated from attempt IDs and external operation IDs.
- [ ] Leases, fencing generations, and CAS block stale workers and concurrent approvals.
- [ ] Checkpoints never advance ahead of durable findings/chunk completion.
- [ ] Cross-chunk ID/revision conflicts resolved via global reconciliation.
- [ ] JDBC fetching, queues, concurrency, and timeouts remain explicitly bounded.
- [ ] Crash recovery tested before/after DB commit, source ACK, outbox dispatch, and pointer swap.
- [ ] Poison retries enforce budgets, backoff, and escalation instead of infinite loops.

### 26.4. Repair, Reprocessing, and Backfills

- [ ] RCA locates earliest faulty boundary backed by source/reference evidence.
- [ ] Repairs carry source authority, approvals, revision plans, and rollback steps.
- [ ] Raw `S1` history never mutated via `UPDATE`/`DELETE` just to fix views.
- [ ] Re-evaluation, reprocessing, source replay, and backfill distinguished correctly.
- [ ] Stale repair plans / snapshot drifts rejected for rebasing.
- [ ] Source corrections/replays carry idempotent identities and effect ledgers.
- [ ] External inventory/tax/payment effects never replayed blindly like analytics transforms.
- [ ] Pending references re-evaluate upon finality without fabricating missing parents.
- [ ] Missing `S108` traced in source outboxes/CDC rather than fabricating raw rows.
- [ ] Extra `S109` receives routing owner resolution/waivers rather than silent deletion.
- [ ] Repair plans cover all impacted windows, caches, and downstream exports.
- [ ] Clean current values never overwrite historical deadlines or prior DQ verdicts.

### 26.5. Release Gating and Operations

- [ ] Expected mandatory rule instances match executed evaluations 1:1.
- [ ] `COMPLETE/FAIL` stays distinct from `PENDING/UNKNOWN` and `CHECK_ERROR/UNKNOWN`.
- [ ] SQL `NULL` invalid counts never coerce to primitive `0`/`PASS` in Java.
- [ ] Critical `FAIL`/`HOLD` never masked by weighted averages or skipped checks.
- [ ] Source manifests finalized and both source/candidate keysets reconciled.
- [ ] Target snapshots carry source-correction provenance beyond manually typed `VALUES`.
- [ ] Reference snapshots, canonicalizers, and policy versions match candidate evaluations.
- [ ] Approved waivers remain scoped, expiring, and barred from waiving non-waivable controls.
- [ ] Privacy and tenant ACLs enforced across replay, diagnostics, and publication.
- [ ] Release pointer CAS/versioning, audit/outbox notices, and rollback tested.
- [ ] Source-to-usable SLAs and backlog/pending/replay SLIs respect physical vs business grains.
- [ ] Upstream prevention and post-fix recurrence monitors deployed.
- [ ] Downstream consumers notified of corrected versions, historical limits, and reopen triggers.

## 27. Mini-Project: From Broken Raw Events to Verified Reprocessing

### 27.1. Acceptance Scenario

Your team ingests `FULFILLMENT` events containing 11 physical receipts against 8 expected logical shipments in `SRC-S1`, accompanied by `WMS-R1` and warehouse `WH-R1`. Observed IDs match the expected count of 8 while diverging in membership; five IDs require quarantine, one requires `HOLD`, and one missing source triggers a gap incident. Build an **evidence-backed, crash-resilient workflow** rather than a simple invalid-row filter query.

### 27.2. Execution Script

1. **Define contracts:** identity grains, source revision rules, WMS truth, temporal parents, SLA timezone, and critical obligations.
2. **Seed fixture:** run Section 3 SQL in one PostgreSQL session; verify 11 rows, 8 observed IDs, 9 revisions.
3. **Read source registry:** query required scopes A/B/C and manifests rather than observed tables; surface B `PENDING`, C `MISSING`.
4. **Reconcile membership:** run `expected EXCEPT observed` and `observed EXCEPT expected` surfacing `S108`/`S109`.
5. **Group revisions:** detect `S101` retry, `S105` conflict, `S106` correction; prohibit last-write-wins on `S105`.
6. **Evaluate rules:** `S102` required qty, `S103` positive qty, `S104` WMS mismatch, `S107` warehouse pending + lateness.
7. **Build cases:** 7 case identities, 8 findings; confirm `S108` holds zero receipt links.
8. **Quarantine envelopes:** bind restricted raw refs/digests, snapshots, reasons, owners, and audits.
9. **Deploy DB schema:** `dq_quarantine_case`, `dq_case_receipt`, `dq_rule_finding`, `dq_case_attempt`, `dq_case_outbox`, `dq_case_audit`.
10. **Implement Java DTOs/rules:** nullable `ShipmentRow`, `ShipmentRules`, `DqRouter`, stable case IDs, typed `PgShipmentReader`.
11. **Implement durable intake:** atomic raw+case+outbox, Kafka ACK post-DB commit, idempotent retry dedup.
12. **Inject crashes:** post-commit pre-ACK; outbox sent pre-ACK; stale worker CAS; checkpoint ahead of findings.
13. **Draft repair proposals:** fix `S102`/`S103`/`S104`/`S105` from verified sources/refs while retaining raw originals.
14. **Pin target snapshot:** `CAND-S2` built from approved corrections (label manual SQL `VALUES` fixtures as unverified synthetic).
15. **Verify candidate:** check `S101..S108`, WMS qty, `WH-R2` parents while remembering this proves no producer `SRC-S2` emission.
16. **Resolve extra `S109`:** route through source owners for manifest/routing resolution; quarantine until settled without deleting raw evidence.
17. **Retain historical SLA:** keep `S107` 7,200s lateness and `S108` deadline absence; apply scoped waivers if policy allows late current data.
18. **Evaluate mandatory rule registry:** initially 8 expected, 5 `COMPLETE`, 2 `PENDING`, 1 `MISSING`; block `READY`.
19. **Test security:** verify tenant B cannot inspect A's raw cases; confirm erasure blocks replay; verify redacted logs.
20. **Design promotion:** versioned pointer CAS, owner approval, audit, notification outbox, safe rollback.
21. **Monitor operations:** build dashboards tracking manifest coverage, rule completion, backlog age, replay verification, pending refs, and usable lateness.
22. **RCA/retrospective:** document producer error prevention, recurrence monitors, and consumer communications.

### 27.3. Golden Expectations for `SRC-S1`

~~~text
source A: SRC-S1 manifest final, expected 8 shipment IDs
raw physical receipts:                    11
observed distinct shipment IDs:            8
distinct (shipment_id,source_revision):    9
source exact membership equality:          FALSE
missing expected:                          S108
unexpected extra:                          S109
exact retry:                               S101
source correction candidate:              S106 r2
revision conflict:                        S105 r1
required qty missing:                     S102
invalid qty:                              S103
WMS mismatch:                             S104
warehouse reference pending:              S107
ingestion late after original deadline:    S107 7200s
source B:                                  PENDING / UNKNOWN
source C:                                  MISSING_MANIFEST / UNKNOWN

logical cases:                              7
linked physical receipt refs:              7
rule findings:                              8
QUARANTINED before S105 CAS:                5
PENDING_EVIDENCE:                           1
SOURCE_GAP_BLOCKED:                         1

mandatory rule instances:                   8
stored results:                             7
COMPLETE:                                   5
PENDING:                                    2
MISSING_RESULT:                             1
mandatory completion:                      62.5%
initial product release:                   BLOCK/HOLD
~~~

`CAND-S2` holds 8 synthetic target rows matching `WMS-R1`/`WH-R2`, **yet remains non-source-verified** and unreleasable until owners supply `SRC-S2` replay provenance, resolve `S109` and scopes B/C, record lateness waivers, and re-run mandatory rules. Skipping any step blocks `READY` even when target diffs return zero rows.

### 27.4. Learner Submission Checklist

~~~text
architecture dataflow and state machine
business key and source snapshot contract
PostgreSQL fixture + exact keyset SQL
six-dimensional DQ rules and reference provenance
quarantine schema, case evidence and secure audit
Java 17+ DTOs, router, stable case ID, JDBC reader
transaction/outbox/inbox/offset crash protocol
repair approval, replay request and worker fencing
proposed S2 target with clearly separated source proof
mandatory rule registry/gates and release decision
historical SLA and privacy/retention controls
60 tests including failure injections and test outcomes
monitoring, RCA, runbook, rollback and communication
~~~

This lists learner deliverables in a practice workspace; authoring this document generates no separate repository code files and claims no CI/integration runs. Compiling the Java snippets requires placing each class into its matching `.java` file alongside a JDBC driver, `DataSource`, and sandbox DB.

### 27.5. Evaluation Rubric

| Criterion | Points |
| --- | ---: |
| Source scope, exact keysets, six-dimensional DQ | 20 |
| Quarantine evidence, lifecycle, and privacy | 15 |
| Java/SQL implementation and nullable semantics | 15 |
| Durable transactions, outbox, idempotency, crash recovery | 20 |
| Source repair/replay and historical integrity | 15 |
| Mandatory release gate, monitoring, and runbook | 10 |
| Consumer communication, rollback, and RCA | 5 |
| **Total** | **100** |

A high-scoring submission **still blocks publication** whenever critical source gaps, unverified references, missing mandatory checks, or replay side-effect risks remain. Academic scores never override production risk/authority controls.

## 28. Summary

Designing quarantine and replay flows in `DATA_QUALITY` is an engineering problem of **preserving business truth across failures, concurrency, and evolving data** — far beyond dumping bad messages onto another topic:

- **Verify completeness by expected membership.** `8 observed = 8 expected` still fails when `S108` is missing and `S109` is extra; silent scopes B/C must surface explicitly.
- **Pin identities and revisions strictly.** `S101` retries aren't two shipments; `S106 r1/r2` tracks corrections; `S105` conflicting payloads on one revision must quarantine for owner resolution.
- **Preserve full evidence.** Restricted raw pointers, source coordinates, canonical fingerprints, rule/source/reference versions, audits, and security classifications must accompany every case. Missing `S108` has no raw payload for a DLQ.
- **Separate check outcomes from business dispositions.** Confirmed `FAIL` → quarantine/block; pending reference → `HOLD`; checker crash → `CHECK_ERROR`/`UNKNOWN`, never fake `FAIL` or `PASS`.
- **Remediate without erasing history.** Authorized corrections retain old raws, replay against pinned snapshots, and keep historical `S1`/timeliness breaches intact when `S2` turns clean.
- **Keep replays crash-safe.** Persist raw/cases/outbox before ACKing Kafka offsets; pair idempotent requests and consumer ledgers with fencing, atomic checkpoints, and global keyset reconciliation.
- **Polished target tables never justify release alone.** Hand-typed `CAND-S2` rows matching expected keys and WMS still prove neither producer `SRC-S2` emissions, `S109` resolution, nor source B/C finality.
- **Mandatory rule coverage is core quality.** 8 required checks with 5 `COMPLETE`, 2 `PENDING`, and 1 `MISSING` equal **62.5% completion**, blocking release alongside confirmed defects.
- **Quarantine is not an unbounded dump.** Tenant/PII protection, retention/erasure tombstones, dual approvals, audits, and least privilege matter just as much as validation code.
- **Eliminate defects at the source.** Drive down upstream defect emissions and escapes through producer invariants, reconciliations, and revision/manifest controls rather than merely celebrating closed tickets or replay throughput.

A genuinely reliable pipeline can answer: **which records failed, why, who holds repair authority, which version was verified, whether replays risked duplicate effects, whether sources remain incomplete, and whether consumers see the intended snapshot.** When every answer carries hard evidence, quarantine–repair–replay matures into an auditable, safely scalable quality-control loop.
