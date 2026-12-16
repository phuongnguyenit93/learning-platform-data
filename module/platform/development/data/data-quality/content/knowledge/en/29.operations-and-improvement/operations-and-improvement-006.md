# Planning Backfills and Post-Incident Verification

## Lesson Objectives

In a **DATA_QUALITY** system, "backfilling" (*backfill*) is not simply re-running an ETL segment or `INSERT`ing missing records. After an outage, mapping bug, duplicate retry, or reference source change, a pipeline can simultaneously **drop IDs, retain stale versions, duplicate records, contain IDs not belonging to the source, and misclassify quarantine**. Merely comparing total row counts or total amounts can miss errors because discrepancies cancel each other out.

This lesson belongs to the **Operations and Improvement** chapter, topic **"Planning Backfills and Post-Incident Verification"**, helping learners design and operate a data recovery process that is provable: **right source, right key, right point in time, right rule version, without losing history, and without causing further errors for consumers**. The content connects the six data quality dimensions — **completeness, validity, accuracy, consistency, uniqueness, and timeliness** — using SQL (PostgreSQL 14+), Java 17, reconciliation, quality gates, and incident runbooks.

After this lesson, you will be able to:

1. Determine the **blast radius** by source partition, tenant, event window, checkpoint, and consumer; write entry/exit criteria before running a backfill.
2. Distinguish **repairing transport/processing errors** from **fixing invalid content directly at the source**; do not unilaterally "fix" source data through unapproved transformations.
3. Select an **authoritative source snapshot** and independent manifest, including exact expected IDs, revisions, counts, totals by unit, and finalization timestamps.
4. Build a **dry-run repair plan** as keyed operations, pre-calculating impact and protecting access rights/quotas.
5. Classify missing records, stale records, duplicate deliveries, unexpected IDs, missing quarantine, and late data; preserve distinct reason codes.
6. Design an **idempotent** backfill that prevents stale replays from overwriting newer corrections and prevents duplicate writes during sink retries.
7. Verify before/after state by **logical key + source revision + amounts + quality outcome** and verify against the **approved DQ rules**.
8. Separate **technical run completion**, **source reconciliation**, **quality gate**, and **consumer publish approval**.
9. Control system load during backfill: quotas, locks/fencing, shadow staging, canary, rollback, checkpoints, and post-cutover verification.
10. Measure true post-recovery SLA; do not turn late records into on-time records by altering historical timestamps.
11. Produce evidence for incident review: plan, approval status, snapshot refs, change ledger, before/after metrics, and consumer acknowledgements.
12. Organize hands-on SQL/Java exercises on a small dataset that covers all critical business cases.

**Assumptions and scope:** The order IDs, tenants, VND amounts, timestamps, ledger/reference sources, and quality thresholds in this lesson are all **synthetic fixtures**; they are not real customer data or production-ready policies. PostgreSQL uses TEMP tables within a single session; Java 17 uses the standard library. The illustrative code does not include distributed cross-system transactions, production authorization, or digital signatures. Academic QA, production operations, and deployment approvals must be handled separately.

---

## 1. First Step: Identify Exactly What Broke

A data quality incident can affect multiple layers:

| Layer | Example | What can backfill do? | What must NOT be done unilaterally |
| --- | --- | --- | --- |
| **Ingestion** | Dropped offset/partition, missed E02. | Replay exact source IDs, verify checkpoints. | Assume target count equals source count. |
| **Transformation** | E03 still holds an old-version amount. | Recompute from the right snapshot/revision and reconcile. | Change business truth when the owner has not confirmed. |
| **Deduplication** | E04 was written twice due to retry. | Exclude duplicate **from current projection**, retain raw audit. | Delete retry evidence. |
| **Routing** | E15 failed quality but has no quarantine record. | Create quarantine record with proper reason and evidence. | Silently push E15 into accepted. |
| **Contamination** | E99 is not in the manifest but appears in accepted. | Isolate, trace upstream, and remove from current projection. | Physically delete evidence before RCA/retention. |
| **Reference/master** | Parent FK not yet final or wrong effective time. | Hold as UNKNOWN; revalidate once source truth is complete. | Assign fake orphan FAIL or fake PASS. |
| **Timeliness** | E10 arrived after deadline even after recovery. | Preserve SLA breach and original `received_at`. | Overwrite timestamp to report "on time". |
| **Consumer** | Bad data was already published before the incident. | Emit correction/retraction and track ACK. | Consider fixing the target database as closing the incident. |

**Key point:** Backfill only restores pipeline state to match the authoritative source. If the source itself already has records missing required fields or having invalid currency, the right result of a backfill may be **complete quarantine**, not "100% data PASS".

### 1.1. Distinguish Datasets That Are Easily Conflated

- **Source manifest:** list of logical events that ought to exist, source snapshot and revision, independently certified.
- **Raw delivery log:** individual receive/send attempts, which may involve retries, duplicates, replays, and different arrival times.
- **Canonical accepted projection:** each valid logical event emitted exactly once per contract.
- **Quarantine projection:** logical events ineligible for accepted, retaining reason/evidence.
- **Finding ledger:** results of each event–rule across multiple evaluation revisions, including fixed issues.
- **Run summary:** counts, quality rates, expected ID coverage, hard/soft findings, processing status, and gate.
- **Consumer output:** published release, revision, excluded ID manifest, and ACK.

Never **sum raw deliveries and call them source logical events**. An event retried three times is still one business event; however, all three deliveries must be retained for infrastructure investigation.

### 1.2. Four Timestamps That Affect Decisions

1. **Event time:** when the business event occurred, determining which period it belongs to.
2. **Source revision/commit time:** which version the source of truth approved.
3. **Ingestion/received time:** when the record actually reached the pipeline; used to check timeliness.
4. **Assessment/publish time:** which version the DQ job and consumers received.

For example, event E10 belongs to W2 at **09:00+07**, received by the pipeline at **09:22+07**, with an SLA of **10 minutes**. When backfill completes at 11:00, E10 still has an **SLA breach of 12 minutes past the deadline**, and does not become on-time. If downstream has a reporting cutoff at 09:15, affected consumers must be verified and a late correction published.

---

## 2. Safe Recovery Sequence

~~~mermaid
flowchart TD
  A["Incident detected; scope source and consumers"] --> B["Freeze source snapshot + manifest / offsets / policy"]
  B --> C["Baseline: exact ID sets, counts, sums, revisions, DQ verdicts"]
  C --> D["Dry-run: generate repair plan and impact/rollback manifest"]
  D --> E{"Sufficient source truth, permissions, and approval?"}
  E -->|No| H["HOLD_EVIDENCE, do not blind-backfill"]
  E -->|Yes| F["Canary / bounded chunks / staging / idempotent keys"]
  F --> G["Verify exact reconciliation + quality + source completeness"]
  G --> I{"Exit criteria met?"}
  I -->|No| J["Rollback/hold, keep audit and investigate further"]
  I -->|Yes| K["Atomic cutover/versioned release per approval"]
  K --> L["Downstream comparison, consumer ACK, monitoring"]
  L --> M["Incident postmortem and prevention actions"]
~~~

**Do not invert the order:** "re-run first, check counts later" is risky without a source manifest, rule version, or rollback plan. In particular, never backfill all history just because a job can be re-run.

### 2.1. Minimum Entry Criteria

- Incident/severity/owner and scope approved; pipeline has a write-conflict prevention mechanism.
- Source snapshot is **finalized** or has a clear policy for provisional/late handling.
- Independent source manifest: expected IDs, partitions, counts, checksums/offsets, amount unit.
- Pre-repair target snapshot is frozen; audit retains retries/extras.
- Rule catalog and reference snapshot are **versioned**, with consistent effective dates.
- Incident classified across transport/transform/quality; missing source truth is not marked PASS.
- **Dry-run diff** exists with planned operations, row/amount bounds, and tenant scope.
- Staging writes, idempotency, fencing, retries, and rollback/compensation mechanisms are in place.
- Consumer owner and approved release/partial/quarantine standards exist.

### 2.2. Exit Criteria Are Not Just "SQL Succeeded"

- **Source coverage:** every exact expected event ID is properly classified as accepted or quarantine; no unexpected current IDs.
- **Multiplicity:** exactly one record per logical key in the current projection; raw retries stored separately.
- **Content parity:** matches source revision, amount/currency, and reference key per authoritative snapshot.
- **Conservation:** counts and sums share the same **grain, currency, window, tenant**; do not mix or net different currency units.
- **Rule execution coverage:** full expected event×rule verdicts; do not mask UNKNOWN with 0 FAIL.
- **Quarantine:** all invalid events accounted for, with reason codes, source refs, replay path, and owner.
- **Timeliness:** all original SLA breaches preserved, including backfilled records.
- **Consumer:** corrected revision, excluded-key manifest, approvals, and ACK.
- **Audit:** plan/run ID, before/after dataset versions, diff/decision, operator/owner, rollback plan.
- **Monitoring:** post-cutover verification, zero CDC drift or new errors caused by backfill.

---

## 3. Incident Fixture: 16 Canonical Source Events, Eight Repair Actions

Create **16 logical orders** E01–E16 across **two windows W1/W2** and **two tenants A/B**, with exactly **4 source IDs** per group. Amounts are `n×100,000 VND` for `n=1..16`. Therefore the source total is:

\[
100,000 \times (1+2+\cdots+16)
=13,600,000\text{ VND}.
\]

Each source record has a **logical ID, source revision, customer ID, currency, amount, ledger amount, event time, received time**. In the fixture, `amount_vnd` and `ledger_amount_vnd` are **VND-converted values provided by an independent reconciliation source**, while `currency` is the transaction's declared currency label; E15 has an invalid `XXX` label yet retains a separate **VND reconciliation value**. Therefore, summing to 13,600,000 VND is only meaningful on the **source-verified normalized amount column**, and **does not mean raw amounts in different currencies can be added directly**. In production, if an invalid currency label prevents authoritative conversion, the normalized amount must be placed in UNKNOWN/HOLD rather than arbitrarily deriving a VND value from the payload. The dataset has **two source errors requiring quarantine**, which must NOT be backfilled into accepted:

- **E06:** missing `customer_id` ⇒ completeness FAIL; amount **600,000 VND**.
- **E15:** currency `XXX` not in VND/USD whitelist ⇒ validity FAIL; amount **1,500,000 VND**.

There are **14 source-valid** orders totaling **11,500,000 VND**, and **2 source-invalid** orders totaling **2,100,000 VND**. Source E10 arrived at 09:22 despite an event time of 09:00 ⇒ **one timeliness breach**; this is a warning that must be preserved and remains in accepted under the illustrative policy, **without** altering its SLA during backfill.

### 3.1. Manifest by Window and Tenant

| Window | Tenant | Source IDs | Expected count | Source amount |
| --- | --- | --- | ---: | ---: |
| W1 | A | E01–E04 | 4 | **1,000,000** |
| W1 | B | E05–E08 | 4 | **2,600,000** |
| W2 | A | E09–E12 | 4 | **4,200,000** |
| W2 | B | E13–E16 | 4 | **5,800,000** |
| **Total** | | **16 IDs** | **16** | **13,600,000** |

The final source snapshot is `SRC-CANONICAL-v2`, policy `DQ-v1`, reference `CUSTOMER-REF-v1`, assessment `2026-12-10 11:00+07`. E03/E10 have source revision 2; all other IDs have revision 1. **Do not** count revision 2 as a new event.

### 3.2. Target State *Before* Incident Repair

- **Missing accepted:** E02 and E12 are completely missing.
- **Stale values:** E03 still holds `250,000` instead of canonical `300,000`; E10 still holds `900,000` instead of `1,000,000`, revision 1 instead of revision 2.
- **Duplicate physical deliveries:** E04 and E13 each appear **twice** in accepted due to retries.
- **Unexpected accepted:** E99 has **999,000 VND**, is not in the source manifest, and must be isolated.
- **Missing quarantine:** E15 has no quarantine row yet; E06 is already properly quarantined.
- **Late history:** E10 truly arrived late; do not modify `received_at`.

After subtracting two missing valid source events (200,000 + 1,200,000), adding two stale deltas (-50,000 - 100,000), two retry amounts (400,000 + 1,300,000), and unexpected E99 (+999,000), the pre-repair accepted target has:

\[
11,500,000-1,400,000-150,000
+1,700,000+999,000
=\boxed{12,649,000\text{ VND}}.
\]

Accepted has **15 physical rows**, but only **13 distinct IDs** (including **out-of-source E99**) and **12 distinct expected accepted IDs**. Pre-repair quarantine has only **E06: 600,000 VND**, missing E15.

**Common trap:** 15 accepted rows being close to 14 expected accepted rows does not tell you which records are wrong. Even if offsetting amounts happen to match totals, exact ID/revision checks must still catch the errors.

### 3.3. Eight Predefined Repair Actions

| Action | Logical event | Details | Target outcome |
| --- | --- | --- | --- |
| **INSERT_MISSING** | E02 | Insert canonical 200,000. | Accepted contains E02. |
| **INSERT_MISSING** | E12 | Insert canonical 1,200,000. | Accepted contains E12. |
| **REPLACE_STALE** | E03 | Revision 1→2, 250,000→300,000. | Accepted matches source. |
| **REPLACE_STALE** | E10 | Revision 1→2, 900,000→1,000,000. | Keep original `received_at`, SLA breach. |
| **EXCLUDE_RETRY** | E04 | Remove duplicate physical retry from current projection. | Raw audit remains. |
| **EXCLUDE_RETRY** | E13 | Same as E04. | Raw audit remains. |
| **EXCLUDE_UNEXPECTED** | E99 | Isolate out-of-manifest ID. | Do not treat E99 as valid source. |
| **INSERT_QUARANTINE** | E15 | Add reason `BAD_CURRENCY` and evidence. | Quarantine has all 2 IDs. |

Expected post-repair result: **14 accepted rows / 14 unique valid IDs / 11,500,000 VND**; **2 quarantine rows / 2 unique invalid IDs / 2,100,000 VND**. Union matches exact 16 source IDs, total **13,600,000 VND**; **0 missing, 0 unexpected, 0 stale, 0 current duplicates**, while still preserving **2 source-quality failures** and **1 SLA breach**. Do not auto-mark `PASS_FULL` if the consumer contract requires zero quarantine.

---

## 4. PostgreSQL: Create Authoritative Source and Manifest

All SQL uses **PostgreSQL 14+** with `CREATE TEMP TABLE/VIEW`. Run blocks sequentially in **one test PostgreSQL session**, without requiring production tables. Data refs are illustrative strings, not signed technical evidence. Do not run this script on a live system.

### 4.1. Source Snapshot Table and Synthetic Data

~~~sql
CREATE TEMP TABLE dq_source_orders (
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    source_revision integer NOT NULL CHECK (
        source_revision>=1
    ),
    customer_id text,
    amount_vnd numeric(16,0) NOT NULL,
    ledger_amount_vnd numeric(16,0) NOT NULL,
    currency text NOT NULL,
    event_time timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (window_id,tenant_id,event_id)
);

WITH numbered AS (
    SELECT
        n,
        'E'||LPAD(n::text,2,'0') AS event_id,
        CASE WHEN n<=8 THEN 'W1'
             ELSE 'W2'
        END AS window_id,
        CASE
            WHEN n BETWEEN 1 AND 4
              OR n BETWEEN 9 AND 12
                THEN 'A'
            ELSE 'B'
        END AS tenant_id,
        CASE WHEN n<=8
             THEN DATE '2026-12-09'
             ELSE DATE '2026-12-10'
        END AS business_date
    FROM GENERATE_SERIES(1,16) AS g(n)
)
INSERT INTO dq_source_orders (
    window_id,tenant_id,event_id,source_revision,
    customer_id,amount_vnd,ledger_amount_vnd,
    currency,event_time,received_at,source_record_ref
)
SELECT
    window_id,tenant_id,event_id,
    CASE WHEN n IN (3,10) THEN 2 ELSE 1 END,
    CASE
        WHEN n=6 THEN NULL::text
        WHEN tenant_id='A' THEN 'A01'
        ELSE 'B01'
    END,
    (n*100000)::numeric,
    (n*100000)::numeric,
    CASE WHEN n=15 THEN 'XXX'
         ELSE 'VND'
    END,
    (business_date::text||' 09:00:00+07')
        ::timestamptz,
    CASE
        WHEN n=10 THEN
            TIMESTAMPTZ '2026-12-10 09:22:00+07'
        ELSE
            (business_date::text||' 09:05:00+07')
                ::timestamptz
    END,
    'source:SRC-CANONICAL-v2:'||event_id
FROM numbered;
~~~

Source E10 has `received_at 09:22`, not 09:05; E03 and E10 have revision 2, all other records have revision 1. Check:

~~~sql
SELECT
    window_id,tenant_id,
    COUNT(*) AS source_rows,
    COUNT(DISTINCT event_id) AS distinct_ids,
    SUM(amount_vnd) AS source_amount_vnd,
    MAX(source_revision) AS max_revision
FROM dq_source_orders
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;
~~~

Each group has **4 logical events**. E03 belongs to W1/A, E10 belongs to W2/A, so only the two A groups have max source revision 2.

### 4.2. Manifest Independent of Target

~~~sql
CREATE TEMP TABLE dq_source_manifest (
    snapshot_id text NOT NULL,
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    expected_event_ids text[] NOT NULL,
    expected_count integer NOT NULL,
    expected_amount_vnd numeric(16,0) NOT NULL,
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (snapshot_id,window_id,tenant_id),
    CHECK (expected_count=CARDINALITY(expected_event_ids))
);

INSERT INTO dq_source_manifest VALUES
    ('SRC-CANONICAL-v2','W1','A',
     ARRAY['E01','E02','E03','E04'],
     4,1000000,
     TIMESTAMPTZ '2026-12-09 10:00:00+07'),
    ('SRC-CANONICAL-v2','W1','B',
     ARRAY['E05','E06','E07','E08'],
     4,2600000,
     TIMESTAMPTZ '2026-12-09 10:00:00+07'),
    ('SRC-CANONICAL-v2','W2','A',
     ARRAY['E09','E10','E11','E12'],
     4,4200000,
     TIMESTAMPTZ '2026-12-10 10:00:00+07'),
    ('SRC-CANONICAL-v2','W2','B',
     ARRAY['E13','E14','E15','E16'],
     4,5800000,
     TIMESTAMPTZ '2026-12-10 10:00:00+07');
~~~

In the fixture, the manifest consists of four independent declarations; in production it must come from an authoritative source offsets/manifest service, not generated from the target being checked. Each `expected_event_ids` contains 4 IDs and was finalized before `assessment_as_of 2026-12-10 11:00+07`.

**Note:** `CARDINALITY` does not prove array uniqueness; duplicate IDs in the manifest array must be checked. At hundreds of millions of events, do not store all IDs in a single SQL array: use partitioned/segmented manifests and external exact key reconciliation.

### 4.3. Attach Quality Reasons and Separate SLA

~~~sql
CREATE TEMP VIEW dq_source_classified AS
SELECT
    s.*,
    CASE
        WHEN s.customer_id IS NULL
          OR BTRIM(s.customer_id)=''
            THEN 'MISSING_CUSTOMER'
        WHEN s.amount_vnd<=0
            THEN 'AMOUNT_NOT_POSITIVE'
        WHEN s.currency NOT IN ('VND','USD')
            THEN 'BAD_CURRENCY'
        ELSE 'VALID'
    END AS source_quality_reason,
    CASE
        WHEN s.received_at >
             s.event_time+INTERVAL '10 minutes'
            THEN 'LATE_SLA'
        ELSE 'ON_TIME'
    END AS timeliness_state,
    CASE
        WHEN s.customer_id IS NULL
          OR BTRIM(s.customer_id)=''
          OR s.amount_vnd<=0
          OR s.currency NOT IN ('VND','USD')
            THEN 'QUARANTINE'
        ELSE 'ACCEPT'
    END AS required_route
FROM dq_source_orders s;

SELECT
    required_route,
    COUNT(*) AS events,
    SUM(amount_vnd) AS amount_vnd
FROM dq_source_classified
GROUP BY required_route
ORDER BY required_route;

SELECT event_id,timeliness_state
FROM dq_source_classified
WHERE timeliness_state='LATE_SLA';
~~~

Expected: `ACCEPT: 14 / 11,500,000 VND`; `QUARANTINE: 2 / 2,100,000 VND`; one late row `E10`. Rule applicability here is intentionally simplified for routing decisions: **accuracy, consistency, and uniqueness** require additional verification via ledger/master sources and versioned rule assignments; this lesson will not claim "full quality pass" from these three predicates alone.

---

## 5. PostgreSQL: Simulate Target Before Recovery

### 5.1. Accepted Physical Deliveries With Retries and Stale State

~~~sql
CREATE TEMP TABLE dq_delivery_before (
    delivery_id text PRIMARY KEY,
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    source_revision integer NOT NULL,
    amount_vnd numeric(16,0) NOT NULL,
    currency text NOT NULL,
    source_record_ref text NOT NULL
);

INSERT INTO dq_delivery_before
SELECT
    'raw-'||s.event_id,
    s.window_id,s.tenant_id,s.event_id,
    CASE WHEN s.event_id IN ('E03','E10')
        THEN 1 ELSE s.source_revision
    END,
    CASE
        WHEN s.event_id='E03' THEN 250000::numeric
        WHEN s.event_id='E10' THEN 900000::numeric
        ELSE s.amount_vnd
    END,
    s.currency,s.source_record_ref
FROM dq_source_classified s
WHERE s.required_route='ACCEPT'
  AND s.event_id NOT IN ('E02','E12');

-- Two physical redeliveries; do not create new logical orders.
INSERT INTO dq_delivery_before
SELECT
    'retry-'||event_id,
    window_id,tenant_id,event_id,
    source_revision,amount_vnd,currency,source_record_ref
FROM dq_delivery_before
WHERE event_id IN ('E04','E13')
  AND delivery_id LIKE 'raw-%';

-- One out-of-manifest ID; must be isolated before cutover.
INSERT INTO dq_delivery_before VALUES
    ('raw-E99','W2','B','E99',1,
     999000,'VND','untrusted:unexpected:E99');
~~~

E03/E10 carry **old amount/revision**, yet `source_record_ref` in the pre-repair row points to the canonical v2 name. This is **untrustworthy lineage metadata**, which must be caught by revision/content consistency checks; you cannot rely solely on the ref text looking valid. Production requires immutable authoritative source revision refs.

### 5.2. Quarantine Has Only One of the Two Invalid Events

~~~sql
CREATE TEMP TABLE dq_quarantine_before (
    window_id text NOT NULL,
    tenant_id text NOT NULL,
    event_id text NOT NULL,
    source_revision integer NOT NULL,
    amount_vnd numeric(16,0) NOT NULL,
    reason_code text NOT NULL,
    source_record_ref text NOT NULL,
    PRIMARY KEY (window_id,tenant_id,event_id)
);

INSERT INTO dq_quarantine_before
SELECT
    window_id,tenant_id,event_id,
    source_revision,amount_vnd,
    source_quality_reason,source_record_ref
FROM dq_source_classified
WHERE event_id='E06';
~~~

E15 is missing from quarantine even though the source manifest confirms it exists. **Do not** handle this by removing E15 from the denominator or "stuffing" E15 into accepted to match counts.

### 5.3. Count Physical Rows, Logical IDs, and Pre-Repair Amounts

~~~sql
SELECT
    window_id,tenant_id,
    COUNT(*) AS physical_deliveries,
    COUNT(DISTINCT event_id) AS distinct_delivered_ids,
    SUM(amount_vnd) AS accepted_raw_amount_vnd
FROM dq_delivery_before
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;

SELECT
    COUNT(*) AS raw_deliveries,
    COUNT(DISTINCT event_id) AS raw_distinct_ids,
    SUM(amount_vnd) AS raw_accepted_amount_vnd
FROM dq_delivery_before;

SELECT
    COUNT(*) AS quarantine_rows,
    SUM(amount_vnd) AS quarantine_amount_vnd
FROM dq_quarantine_before;
~~~

Expected:

| Scope | Physical accepted rows | Distinct IDs accepted | Physical accepted amount |
| --- | ---: | ---: | ---: |
| W1/A | **4** | **3** | **1,150,000** |
| W1/B | **3** | **3** | **2,000,000** |
| W2/A | **3** | **3** | **2,900,000** |
| W2/B | **5** | **4** (includes E99) | **6,599,000** |
| **Total** | **15** | **13** | **12,649,000** |

Pre-repair quarantine is **1 row / 600,000 VND**. Physical totals do not represent the true business grain because of retries and E99. **Never use these exact numbers as expected counts for backfill.**

---

## 6. Detect Discrepancies and Generate a Data-Driven Repair Plan

A solid plan must be **regenerated from the exact source snapshot + target snapshot**, not just a table of operations typed manually by an operator. It should output **action key, cause, evidence, expected source revision, affected scope, precondition, and approval** so others can verify it.

### 6.1. Source Manifest Must Match the Source Snapshot Itself

~~~sql
WITH expected_ids AS (
    SELECT
        m.window_id,m.tenant_id,e.event_id
    FROM dq_source_manifest m
    CROSS JOIN LATERAL
        UNNEST(m.expected_event_ids) AS e(event_id)
),
source_ids AS (
    SELECT window_id,tenant_id,event_id
    FROM dq_source_orders
),
missing_from_source AS (
    SELECT * FROM expected_ids
    EXCEPT SELECT * FROM source_ids
),
unexpected_in_source AS (
    SELECT * FROM source_ids
    EXCEPT SELECT * FROM expected_ids
)
SELECT 'SOURCE_MISSING' AS issue,* FROM missing_from_source
UNION ALL
SELECT 'SOURCE_UNEXPECTED',* FROM unexpected_in_source;
~~~

Expected **0 rows**. Source counts and totals against manifest:

~~~sql
SELECT
    m.window_id,m.tenant_id,
    m.expected_count,
    COUNT(s.event_id) AS observed_count,
    m.expected_amount_vnd,
    COALESCE(SUM(s.amount_vnd),0) AS observed_amount_vnd
FROM dq_source_manifest m
LEFT JOIN dq_source_orders s
  ON s.window_id=m.window_id
 AND s.tenant_id=m.tenant_id
GROUP BY
    m.window_id,m.tenant_id,
    m.expected_count,m.expected_amount_vnd
HAVING m.expected_count<>COUNT(s.event_id)
    OR m.expected_amount_vnd
        <>COALESCE(SUM(s.amount_vnd),0);
~~~

Expected **0 mismatched rows**. Combine both checks: **matching counts/sums does not prove matching exact ID sets**; `EXCEPT` has set semantics so duplicates in source and manifest entries still must be checked.

### 6.2. Check Duplicate Events in the Source Manifest

~~~sql
SELECT
    m.window_id,m.tenant_id,e.event_id,
    COUNT(*) AS occurrences
FROM dq_source_manifest m
CROSS JOIN LATERAL
    UNNEST(m.expected_event_ids) AS e(event_id)
GROUP BY m.window_id,m.tenant_id,e.event_id
HAVING COUNT(*)<>1;
~~~

Expected **0 rows**. For large-scale sources, full exact ID set checks are typically offloaded to dedicated stores/tables, external hash partitioning, or authoritative Merkle/checksum verification; the manifest must hold enough information to detect swapped IDs, duplicates, and missing partitions.

### 6.3. Canonicalize Duplicate Deliveries via *Ranking*, Not Arbitrary Choice

~~~sql
CREATE TEMP VIEW dq_delivery_ranked AS
SELECT
    d.*,
    ROW_NUMBER() OVER (
        PARTITION BY
            d.window_id,d.tenant_id,d.event_id
        ORDER BY
            CASE
                WHEN d.delivery_id LIKE 'raw-%' THEN 0
                ELSE 1
            END,
            d.delivery_id
    ) AS rn,
    COUNT(*) OVER (
        PARTITION BY
            d.window_id,d.tenant_id,d.event_id
    ) AS delivery_group_size
FROM dq_delivery_before d;

SELECT
    window_id,tenant_id,event_id,
    COUNT(*) AS physical_rows
FROM dq_delivery_before
GROUP BY window_id,tenant_id,event_id
HAVING COUNT(*)>1
ORDER BY window_id,tenant_id,event_id;
~~~

The two duplicate groups are **E04 and E13**, each with two physical rows. `rn=1` represents the retention candidate **only in the fixture**. Production must choose by immutable source revision, authoritative offset, valid time, and business precedence; **do not** assume a delivery named `raw-` is always more trustworthy than a retry. When duplicate payloads differ, handle via conflict/HOLD instead of blindly picking the first one.

### 6.4. Build the Plan View With Eight Actions

~~~sql
CREATE TEMP VIEW dq_repair_plan AS
WITH expected_accept AS (
    SELECT *
    FROM dq_source_classified
    WHERE required_route='ACCEPT'
),
expected_quarantine AS (
    SELECT *
    FROM dq_source_classified
    WHERE required_route='QUARANTINE'
),
canonical_delivered AS (
    SELECT *
    FROM dq_delivery_ranked
    WHERE rn=1
)
-- 1. Expected valid but no accepted key present.
SELECT
    'INSERT_MISSING'::text AS action_code,
    e.window_id,e.tenant_id,e.event_id,
    NULL::text AS delivery_id,
    'EXPECTED_ACCEPTED_ID_NOT_DELIVERED'::text
        AS reason_code
FROM expected_accept e
LEFT JOIN canonical_delivered d
  ON d.window_id=e.window_id
 AND d.tenant_id=e.tenant_id
 AND d.event_id=e.event_id
WHERE d.event_id IS NULL

UNION ALL

-- 2. Key exists but content/source revision is stale.
SELECT
    'REPLACE_STALE',
    e.window_id,e.tenant_id,e.event_id,
    d.delivery_id,
    'SOURCE_REVISION_OR_CONTENT_MISMATCH'
FROM expected_accept e
JOIN canonical_delivered d
  ON d.window_id=e.window_id
 AND d.tenant_id=e.tenant_id
 AND d.event_id=e.event_id
WHERE d.source_revision IS DISTINCT FROM e.source_revision
   OR d.amount_vnd IS DISTINCT FROM e.amount_vnd
   OR d.currency IS DISTINCT FROM e.currency
   OR d.source_record_ref
        IS DISTINCT FROM e.source_record_ref

UNION ALL

-- 3. Secondary retry delivery not belonging in current projection.
SELECT
    'EXCLUDE_RETRY',
    d.window_id,d.tenant_id,d.event_id,
    d.delivery_id,
    'DUPLICATE_PHYSICAL_DELIVERY'
FROM dq_delivery_ranked d
WHERE d.rn>1

UNION ALL

-- 4. Delivery key not belonging to accepted source population.
SELECT
    'EXCLUDE_UNEXPECTED',
    d.window_id,d.tenant_id,d.event_id,
    d.delivery_id,
    'UNEXPECTED_ACCEPTED_ID'
FROM dq_delivery_ranked d
LEFT JOIN expected_accept e
  ON e.window_id=d.window_id
 AND e.tenant_id=d.tenant_id
 AND e.event_id=d.event_id
WHERE e.event_id IS NULL

UNION ALL

-- 5. Invalid source record not yet present in quarantine.
SELECT
    'INSERT_QUARANTINE',
    e.window_id,e.tenant_id,e.event_id,
    NULL::text,
    'MISSING_REQUIRED_QUARANTINE'
FROM expected_quarantine e
LEFT JOIN dq_quarantine_before q
  ON q.window_id=e.window_id
 AND q.tenant_id=e.tenant_id
 AND q.event_id=e.event_id
WHERE q.event_id IS NULL;
~~~

Each action carries the **logical event key** and `delivery_id` when a specific physical row must be excluded/fixed. For source-invalid events mistakenly appearing in accepted, `EXCLUDE_UNEXPECTED` can also catch them, followed by a separate `INSERT_QUARANTINE`; deduplicate actions by target row ID and protect audit history.

### 6.5. Read the Dry-Run Report; Never Mutate Production Yet

~~~sql
SELECT
    action_code,
    COUNT(*) AS actions
FROM dq_repair_plan
GROUP BY action_code
ORDER BY action_code;

SELECT
    action_code,window_id,tenant_id,
    event_id,delivery_id,reason_code
FROM dq_repair_plan
ORDER BY window_id,tenant_id,event_id,action_code;
~~~

Expected:

| Action | Count | IDs |
| --- | ---: | --- |
| INSERT_MISSING | **2** | E02, E12 |
| REPLACE_STALE | **2** | E03, E10 |
| EXCLUDE_RETRY | **2** | E04, E13 |
| EXCLUDE_UNEXPECTED | **1** | E99 |
| INSERT_QUARANTINE | **1** | E15 |
| **Total** | **8** | |

**Four scopes:** W1/A has 3 actions; W1/B has 0 actions; W2/A has 2; W2/B has 3. This plan generates no action to "fix" E06/E15 into valid records: E06 is already quarantined, and E15 only needs **quarantine evidence added**.

### 6.6. Freeze the Plan Artifact to Prevent TOCTOU

In production, the **dynamic view** `dq_repair_plan` can return different results if source/target changes between dry run and write. Freeze it into an **approved plan artifact** with:

- `incident_id`, `plan_revision`, `source_snapshot_id`, `target_snapshot_id`, cutoff/offsets.
- Exact action keys and **preconditions**: current revision/hash/value, expected source revision/hash/value.
- Expected row/amount impacts, max affected tenants/partitions, execution budget.
- Scopes carrying publish/quarantine contracts and SLAs to preserve.
- Approval actor, expiry, maintenance window, and rollback pointer.
- Hash/checksum/signature of plan metadata per approved security posture.
- Idempotency key per action, source evidence pointer, and change audit.

Every write must verify the precondition inside the transaction; if the target changed between planning and execution, **do not force overwrite** — stop and re-diff. Never mix source data from time A with an expected manifest from time B.

---

## 7. Controlled Simulated Execution on *Staging*

To keep the before snapshot intact for audit, the lesson creates `dq_delivery_after` and `dq_quarantine_after` inside a test transaction, then operates **only on staging**. This section illustrates idempotent semantics and exactness; it is not a production swap mechanism across storage systems.

### 7.1. Prepare Shadow Projections and Execute per Plan

~~~sql
BEGIN;

CREATE TEMP TABLE dq_delivery_after (
    LIKE dq_delivery_before INCLUDING ALL
);

INSERT INTO dq_delivery_after
SELECT * FROM dq_delivery_before;

-- Exclude extra physical deliveries from CURRENT projection.
-- Table dq_delivery_before still preserves raw audit evidence.
DELETE FROM dq_delivery_after d
USING dq_repair_plan p
WHERE p.action_code IN (
        'EXCLUDE_RETRY','EXCLUDE_UNEXPECTED'
    )
  AND p.delivery_id=d.delivery_id;

-- Restore content and revision from the approved source.
UPDATE dq_delivery_after d
SET
    source_revision=s.source_revision,
    amount_vnd=s.amount_vnd,
    currency=s.currency,
    source_record_ref=s.source_record_ref
FROM dq_source_classified s
JOIN dq_repair_plan p
  ON p.window_id=s.window_id
 AND p.tenant_id=s.tenant_id
 AND p.event_id=s.event_id
WHERE p.action_code='REPLACE_STALE'
  AND p.delivery_id=d.delivery_id;

-- Fill missing accepted event identities.
INSERT INTO dq_delivery_after (
    delivery_id,window_id,tenant_id,event_id,
    source_revision,amount_vnd,currency,
    source_record_ref
)
SELECT
    'backfill-'||s.event_id,
    s.window_id,s.tenant_id,s.event_id,
    s.source_revision,s.amount_vnd,s.currency,
    s.source_record_ref
FROM dq_source_classified s
JOIN dq_repair_plan p
  ON p.window_id=s.window_id
 AND p.tenant_id=s.tenant_id
 AND p.event_id=s.event_id
WHERE p.action_code='INSERT_MISSING';

-- Enforce exact logical identity on the repaired projection.
CREATE UNIQUE INDEX dq_after_unique_logical_key
ON dq_delivery_after(
    window_id,tenant_id,event_id
);

-- Clone quarantine and add only missing invalid source IDs.
CREATE TEMP TABLE dq_quarantine_after (
    LIKE dq_quarantine_before INCLUDING ALL
);

INSERT INTO dq_quarantine_after
SELECT * FROM dq_quarantine_before;

INSERT INTO dq_quarantine_after (
    window_id,tenant_id,event_id,source_revision,
    amount_vnd,reason_code,source_record_ref
)
SELECT
    s.window_id,s.tenant_id,s.event_id,
    s.source_revision,s.amount_vnd,
    s.source_quality_reason,s.source_record_ref
FROM dq_source_classified s
JOIN dq_repair_plan p
  ON p.window_id=s.window_id
 AND p.tenant_id=s.tenant_id
 AND p.event_id=s.event_id
WHERE p.action_code='INSERT_QUARANTINE';

COMMIT;
~~~

**Safety notes:**

- This is a **one-time staging creation run** within the session. Re-running the full `CREATE TEMP TABLE` script a second time will fail because the tables already exist; production idempotency lies in **stable action keys + precondition-based writes**, not "you can re-run a raw `CREATE TABLE` script indefinitely".
- `dq_delivery_before` and `dq_quarantine_before` remain unchanged; excluding E99 and retries only cleans the **after projection**, without deleting source audit.
- `CREATE UNIQUE INDEX` after repair detects if duplicates remain in the projection. If it fails, the transaction must roll back; never drop the unique constraint to force the result through.
- Production requires durable staging, transaction isolation, lock/fencing, atomic cutover along the storage boundary, plus an outbox for consumer restatements; the TEMP transaction is just a rehearsal.

### 7.2. Post-Repair Results and Count/Amount Conservation

~~~sql
SELECT
    'ACCEPT'::text AS route,
    COUNT(*) AS logical_events,
    COUNT(DISTINCT event_id) AS distinct_ids,
    SUM(amount_vnd) AS amount_vnd
FROM dq_delivery_after
UNION ALL
SELECT
    'QUARANTINE',
    COUNT(*),
    COUNT(DISTINCT event_id),
    SUM(amount_vnd)
FROM dq_quarantine_after;

SELECT
    window_id,tenant_id,
    COUNT(*) AS accepted_count,
    SUM(amount_vnd) AS accepted_amount_vnd
FROM dq_delivery_after
GROUP BY window_id,tenant_id
ORDER BY window_id,tenant_id;
~~~

Expected:

| Route | Logical rows | Distinct IDs | Amount VND |
| --- | ---: | ---: | ---: |
| **ACCEPT** | **14** | **14** | **11,500,000** |
| **QUARANTINE** | **2** | **2** | **2,100,000** |
| **Combined routes** | **16** | **16** | **13,600,000** |

By scope: W1/A **4 accepted / 1,000,000**, W1/B **3 / 2,000,000**, W2/A **4 / 4,200,000**, W2/B **3 / 4,300,000**. Both quarantine records belong to tenant B across two different windows.

### 7.3. Reconcile Exact IDs and Content Parity of Accepted

~~~sql
WITH expected AS (
    SELECT
        window_id,tenant_id,event_id
    FROM dq_source_classified
    WHERE required_route='ACCEPT'
),
actual AS (
    SELECT
        window_id,tenant_id,event_id
    FROM dq_delivery_after
),
missing AS (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
),
unexpected AS (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
)
SELECT 'ACCEPT_MISSING' AS issue,* FROM missing
UNION ALL
SELECT 'ACCEPT_UNEXPECTED',* FROM unexpected;

SELECT
    s.window_id,s.tenant_id,s.event_id,
    s.source_revision AS expected_revision,
    d.source_revision AS actual_revision,
    s.amount_vnd AS expected_amount_vnd,
    d.amount_vnd AS actual_amount_vnd
FROM dq_source_classified s
JOIN dq_delivery_after d
  ON d.window_id=s.window_id
 AND d.tenant_id=s.tenant_id
 AND d.event_id=s.event_id
WHERE s.required_route='ACCEPT'
  AND (
        s.source_revision
            IS DISTINCT FROM d.source_revision
     OR s.amount_vnd
            IS DISTINCT FROM d.amount_vnd
     OR s.currency
            IS DISTINCT FROM d.currency
     OR s.source_record_ref
            IS DISTINCT FROM d.source_record_ref
  );
~~~

Both queries must return **0 discrepant rows**. Comparing only amounts could let E03/E10 match coincidentally after another transformation while still having the wrong revision. Compare **exact key + revision + authoritative content + evidence** under the same canonicalization rather than relying solely on total amounts.

### 7.4. Reconcile Exact Quarantine and Reasons

~~~sql
WITH expected AS (
    SELECT
        window_id,tenant_id,event_id
    FROM dq_source_classified
    WHERE required_route='QUARANTINE'
),
actual AS (
    SELECT
        window_id,tenant_id,event_id
    FROM dq_quarantine_after
),
missing AS (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
),
unexpected AS (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
)
SELECT 'QUARANTINE_MISSING' AS issue,* FROM missing
UNION ALL
SELECT 'QUARANTINE_UNEXPECTED',* FROM unexpected;

SELECT
    s.event_id,
    s.source_quality_reason AS expected_reason,
    q.reason_code AS actual_reason
FROM dq_source_classified s
JOIN dq_quarantine_after q
  ON q.window_id=s.window_id
 AND q.tenant_id=s.tenant_id
 AND q.event_id=s.event_id
WHERE s.required_route='QUARANTINE'
  AND (
       s.source_quality_reason
           IS DISTINCT FROM q.reason_code
    OR s.source_revision
           IS DISTINCT FROM q.source_revision
    OR s.amount_vnd
           IS DISTINCT FROM q.amount_vnd
    OR s.source_record_ref
           IS DISTINCT FROM q.source_record_ref
  );
~~~

Expected **0 discrepant rows**. Post-repair, E06 keeps `MISSING_CUSTOMER` and E15 has `BAD_CURRENCY`. **Complete quarantine does not mean source quality has improved**; it only proves the pipeline routed and preserved evidence properly.

### 7.5. Reconcile Both Routes Together Without Double Counting

~~~sql
WITH routed AS (
    SELECT
        window_id,tenant_id,event_id,
        amount_vnd,'ACCEPT'::text AS route
    FROM dq_delivery_after
    UNION ALL
    SELECT
        window_id,tenant_id,event_id,
        amount_vnd,'QUARANTINE'
    FROM dq_quarantine_after
),
expected AS (
    SELECT
        window_id,tenant_id,event_id,
        amount_vnd
    FROM dq_source_orders
),
unexpected_or_missing AS (
    (
        SELECT
            window_id,tenant_id,event_id
        FROM routed
        EXCEPT
        SELECT
            window_id,tenant_id,event_id
        FROM expected
    )
    UNION ALL
    (
        SELECT
            window_id,tenant_id,event_id
        FROM expected
        EXCEPT
        SELECT
            window_id,tenant_id,event_id
        FROM routed
    )
)
SELECT * FROM unexpected_or_missing;
~~~

Expected **0 rows**, though `EXCEPT` alone does not catch duplicated rows. Must accompany with:

~~~sql
SELECT window_id,tenant_id,event_id,
       COUNT(*) AS route_occurrences
FROM (
    SELECT window_id,tenant_id,event_id
    FROM dq_delivery_after
    UNION ALL
    SELECT window_id,tenant_id,event_id
    FROM dq_quarantine_after
) x
GROUP BY window_id,tenant_id,event_id
HAVING COUNT(*)<>1;
~~~

Expected **0 rows**. This is the invariant that **every expected source ID goes to exactly one route**, along with reason/content equality and source manifest coverage. If an ID sits in both accepted and quarantine, aggregate counts can still look off even if neither table individually has duplicates.

---

## 8. Certify Results With a Reproducible Assertion Suite

### 8.1. Assert Approved Counts and Amounts

~~~sql
DO $$
DECLARE
    source_n bigint;
    source_amount numeric;
    accepted_n bigint;
    accepted_amount numeric;
    quarantine_n bigint;
    quarantine_amount numeric;
    after_duplicate_count bigint;
BEGIN
    SELECT COUNT(*),SUM(amount_vnd)
    INTO source_n,source_amount
    FROM dq_source_orders;

    SELECT COUNT(*),SUM(amount_vnd)
    INTO accepted_n,accepted_amount
    FROM dq_delivery_after;

    SELECT COUNT(*),SUM(amount_vnd)
    INTO quarantine_n,quarantine_amount
    FROM dq_quarantine_after;

    SELECT COUNT(*) INTO after_duplicate_count
    FROM (
        SELECT window_id,tenant_id,event_id
        FROM (
            SELECT window_id,tenant_id,event_id
            FROM dq_delivery_after
            UNION ALL
            SELECT window_id,tenant_id,event_id
            FROM dq_quarantine_after
        ) all_routes
        GROUP BY window_id,tenant_id,event_id
        HAVING COUNT(*)<>1
    ) duplicate_keys;

    IF source_n<>16 OR source_amount<>13600000
      OR accepted_n<>14 OR accepted_amount<>11500000
      OR quarantine_n<>2 OR quarantine_amount<>2100000
      OR after_duplicate_count<>0 THEN
        RAISE EXCEPTION
            'Backfill count/amount/unique invariants failed';
    END IF;

    RAISE NOTICE
        'Backfill fixture: 16 source = 14 accept + 2 quarantine';
END $$;
~~~

**This is a fixture test**, not production data quality certification. Any operation changing source IDs/rules must be accompanied by updates to golden tests approved by the business owner. Source and target sums here share the VND currency; **never sum VND/USD/EUR amounts in the same column**.

### 8.2. Assert Exactly Eight Planned Actions

~~~sql
SELECT
    action_code,
    COUNT(*) AS action_count
FROM dq_repair_plan
GROUP BY action_code
ORDER BY action_code;

SELECT
    COUNT(*) AS planned_actions
FROM dq_repair_plan;
~~~

Expected total **8**: two missing inserts, two stale replacements, two retry exclusions, one unexpected exclusion, one quarantine insert. Recomputing the plan on the repaired tables after cutover would yield 0, so **keep the immutable pre-cutover plan artifact** to prove what was done; the demo view continues referencing the immutable before snapshot.

### 8.3. Verify Source Quality Was Not Erased After Backfill

~~~sql
SELECT
    source_quality_reason,
    COUNT(*) AS events,
    SUM(amount_vnd) AS amount_vnd
FROM dq_source_classified
GROUP BY source_quality_reason
ORDER BY source_quality_reason;

SELECT
    event_id,
    event_time,received_at,
    EXTRACT(EPOCH FROM (received_at-event_time))/60
        AS arrival_delay_minutes
FROM dq_source_classified
WHERE timeliness_state='LATE_SLA';
~~~

Expected:

- `VALID: 14`, `MISSING_CUSTOMER: 1` (E06), `BAD_CURRENCY: 1` (E15).
- `LATE_SLA: 1` (E10), arrival delay **22 minutes**, SLA **10 minutes**, exceeded by **12 minutes**.
- Original event/received times still belong to source W2 and were not rewritten when the backfill finished.

**Do not conclude E10 became "on time after replay".** If consumers needed data before the 09:10 cutoff, the incident also requires restatement and reporting the timeliness breach.

---

## 9. Prove All Six DQ Dimensions — Not Just Accepted/Quarantine Routing

The backfill in Section 7 only proves **the pipeline restored the projection per the routing contract**. We must still evaluate quality rules across all 16 source logical records to show that **two invalid sources and one SLA late record** still remain.

### 9.1. Declare Versioned Reference and Rule Catalog

~~~sql
CREATE TEMP TABLE dq_customer_master (
    tenant_id text NOT NULL,
    customer_id text NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_to timestamptz NOT NULL,
    PRIMARY KEY (tenant_id,customer_id),
    CHECK (valid_from<valid_to)
);

INSERT INTO dq_customer_master VALUES
    ('A','A01',
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07'),
    ('B','B01',
     TIMESTAMPTZ '2026-12-01 00:00:00+07',
     TIMESTAMPTZ '2027-01-01 00:00:00+07');

CREATE TEMP TABLE dq_rule_catalog (
    rule_id text NOT NULL,
    rule_version text NOT NULL,
    dimension text NOT NULL,
    hard_block boolean NOT NULL,
    rule_owner text NOT NULL,
    PRIMARY KEY (rule_id,rule_version)
);

INSERT INTO dq_rule_catalog VALUES
    ('CUSTOMER_REQUIRED','DQ-v1','COMPLETENESS',
     TRUE,'identity-steward'),
    ('AMOUNT_POSITIVE','DQ-v1','VALIDITY',
     TRUE,'payment-owner'),
    ('CURRENCY_ALLOWED','DQ-v1','VALIDITY',
     TRUE,'commerce-owner'),
    ('LEDGER_MATCH','DQ-v1','ACCURACY',
     TRUE,'payment-owner'),
    ('CUSTOMER_FK','DQ-v1','CONSISTENCY',
     TRUE,'identity-steward'),
    ('EVENT_ID_UNIQUE','DQ-v1','UNIQUENESS',
     TRUE,'orders-owner'),
    ('RECEIVED_WITHIN_SLA','DQ-v1','TIMELINESS',
     FALSE,'pipeline-oncall');
~~~

**Model limitations:** `dq_customer_master` and `ledger_amount_vnd` are **assumed** sources of truth in the fixture; production systems must ensure references are finalized, effective-dated, independent, free of overlapping validity intervals, and authority-traceable. The catalog shows timeliness is a **soft warning**, whereas missing customer/currency are hard source-quality findings. Rule version `DQ-v1` must preserve its definition during replay; changing the currency whitelist without bumping the rule version distorts historical trends.

### 9.2. One Verdict per Source Event and Rule

~~~sql
CREATE TEMP VIEW dq_full_source_verdicts AS
WITH feature AS (
    SELECT
        s.*,
        COUNT(*) OVER (
            PARTITION BY
                s.window_id,s.tenant_id,s.event_id
        ) AS source_id_group_size
    FROM dq_source_orders s
)
SELECT
    s.window_id,s.tenant_id,s.event_id,
    c.rule_id,c.rule_version,
    c.dimension,c.hard_block,
    v.verdict,v.reason_code
FROM feature s
CROSS JOIN LATERAL (
    VALUES
    (
        'CUSTOMER_REQUIRED'::text,
        CASE WHEN s.customer_id IS NULL
               OR BTRIM(s.customer_id)=''
             THEN 'FAIL' ELSE 'PASS' END,
        CASE WHEN s.customer_id IS NULL
               OR BTRIM(s.customer_id)=''
             THEN 'REQUIRED_ID_MISSING'
             ELSE 'CHECK_OK' END
    ),
    (
        'AMOUNT_POSITIVE',
        CASE WHEN s.amount_vnd IS NULL
               OR s.amount_vnd<=0
             THEN 'FAIL' ELSE 'PASS' END,
        CASE WHEN s.amount_vnd IS NULL
               OR s.amount_vnd<=0
             THEN 'AMOUNT_NOT_POSITIVE'
             ELSE 'CHECK_OK' END
    ),
    (
        'CURRENCY_ALLOWED',
        CASE WHEN s.currency IS NULL
               OR s.currency NOT IN ('VND','USD')
             THEN 'FAIL' ELSE 'PASS' END,
        CASE WHEN s.currency IS NULL
               OR s.currency NOT IN ('VND','USD')
             THEN 'CURRENCY_NOT_ALLOWED'
             ELSE 'CHECK_OK' END
    ),
    (
        'LEDGER_MATCH',
        CASE WHEN s.ledger_amount_vnd IS NULL
             THEN 'UNKNOWN'
             WHEN s.amount_vnd
                  IS DISTINCT FROM s.ledger_amount_vnd
             THEN 'FAIL'
             ELSE 'PASS' END,
        CASE WHEN s.ledger_amount_vnd IS NULL
             THEN 'LEDGER_EVIDENCE_MISSING'
             WHEN s.amount_vnd
                  IS DISTINCT FROM s.ledger_amount_vnd
             THEN 'AMOUNT_LEDGER_MISMATCH'
             ELSE 'CHECK_OK' END
    ),
    (
        'CUSTOMER_FK',
        CASE
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'NOT_APPLICABLE'
            WHEN NOT EXISTS (
                SELECT 1 FROM dq_customer_master m
                WHERE m.tenant_id=s.tenant_id
                  AND m.customer_id=s.customer_id
                  AND s.event_time>=m.valid_from
                  AND s.event_time<m.valid_to
            ) THEN 'FAIL'
            ELSE 'PASS'
        END,
        CASE
            WHEN s.customer_id IS NULL
              OR BTRIM(s.customer_id)=''
                THEN 'NO_PARENT_KEY_TO_CHECK'
            WHEN NOT EXISTS (
                SELECT 1 FROM dq_customer_master m
                WHERE m.tenant_id=s.tenant_id
                  AND m.customer_id=s.customer_id
                  AND s.event_time>=m.valid_from
                  AND s.event_time<m.valid_to
            ) THEN 'PARENT_NOT_FOUND'
            ELSE 'CHECK_OK' END
        END
    ),
    (
        'EVENT_ID_UNIQUE',
        CASE WHEN s.source_id_group_size>1
             THEN 'FAIL' ELSE 'PASS' END,
        CASE WHEN s.source_id_group_size>1
             THEN 'DUPLICATE_SOURCE_ID'
             ELSE 'CHECK_OK' END
    ),
    (
        'RECEIVED_WITHIN_SLA',
        CASE WHEN s.received_at >
                      s.event_time+INTERVAL '10 minutes'
             THEN 'FAIL'
             ELSE 'PASS' END,
        CASE WHEN s.received_at >
                      s.event_time+INTERVAL '10 minutes'
             THEN 'SLA_LATE_ARRIVAL'
             ELSE 'CHECK_OK' END
    )
) AS v(rule_id,verdict,reason_code)
JOIN dq_rule_catalog c
  ON c.rule_id=v.rule_id
 AND c.rule_version='DQ-v1';
~~~

The long-format verdict table has **16×7=112 results**. `EVENT_ID_UNIQUE` checks **source logical grain**, not retried raw physical deliveries. In production, if business identity is `(source_id,tenant_id,event_id)` or requires a `business_order_key` distinct from event ID, update the rule grain/version to match the contract.

### 9.3. Recompute Rule Measurements and Findings

~~~sql
SELECT
    rule_id,
    COUNT(*) FILTER (
        WHERE verdict='PASS'
    ) AS passed,
    COUNT(*) FILTER (
        WHERE verdict='FAIL'
    ) AS failed,
    COUNT(*) FILTER (
        WHERE verdict='UNKNOWN'
    ) AS unknown,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable
FROM dq_full_source_verdicts
GROUP BY rule_id
ORDER BY rule_id;

SELECT
    COUNT(*) AS total_rule_verdicts,
    COUNT(*) FILTER (WHERE verdict='PASS') AS passed,
    COUNT(*) FILTER (WHERE verdict='FAIL') AS failed,
    COUNT(*) FILTER (WHERE verdict='UNKNOWN') AS unknown,
    COUNT(*) FILTER (
        WHERE verdict='NOT_APPLICABLE'
    ) AS not_applicable,
    COUNT(DISTINCT event_id) FILTER (
        WHERE verdict='FAIL'
    ) AS affected_events,
    COUNT(*) FILTER (
        WHERE hard_block AND verdict='FAIL'
    ) AS hard_findings
FROM dq_full_source_verdicts;
~~~

| Rule | PASS | FAIL | UNKNOWN | N/A |
| --- | ---: | ---: | ---: | ---: |
| CUSTOMER_REQUIRED | 15 | **1** | 0 | 0 |
| AMOUNT_POSITIVE | 16 | 0 | 0 | 0 |
| CURRENCY_ALLOWED | 15 | **1** | 0 | 0 |
| LEDGER_MATCH | 16 | 0 | 0 | 0 |
| CUSTOMER_FK | 15 | 0 | 0 | **1** |
| EVENT_ID_UNIQUE | 16 | 0 | 0 | 0 |
| RECEIVED_WITHIN_SLA | 15 | **1** | 0 | 0 |
| **Total** | **108** | **3** | **0** | **1** |

**112 verdicts = 108 PASS + 3 FAIL + 1 N/A**, eligible = 111. There are **3 distinct affected events** E06/E10/E15, including **2 hard source-quality findings** and **1 soft timeliness finding**. Even though post-backfill accepted target contains all 14 source-valid IDs, you cannot claim `source quality pass 100%`.

### 9.4. Rule Denominators Differ From Routing Denominators

- `SOURCE_EXPECTED=16` is 16 logical events.
- `ROUTE_ACCEPT=14`, `ROUTE_QUARANTINE=2`, summing to 16.
- `RULE_OBSERVATIONS=112`, whereas `RULE_ELIGIBLE=111` because E06 customer FK is N/A.
- `RULE_PASS_SHARE=108/111≈97.30%`, **not the "clean order" rate**.
- `FULL_RULE_CLEAN_EVENTS=13` if clean means **zero FAIL/UNKNOWN on any required rule**: E06 (required), E10 (SLA), and E15 (currency) all have FAILs. If the policy only counts hard rules, there are **14 source-hard-clean** and two quarantined; yet E10 still retains a soft breach that must be preserved.
- `SLA_LATE=1` is a historical occurrence, **not erased upon rewriting the payload**.

A dashboard showing only "quality 97.30%" misleads users: **two quarantined records and one SLA breach still exist**. Always accompany metrics with statuses and counts.

### 9.5. Verify Execution Coverage; Do Not Trust "0 Findings"

~~~sql
WITH expected AS (
    SELECT
        s.window_id,s.tenant_id,s.event_id,
        r.rule_id
    FROM dq_source_orders s
    CROSS JOIN dq_rule_catalog r
    WHERE r.rule_version='DQ-v1'
),
actual AS (
    SELECT window_id,tenant_id,event_id,rule_id
    FROM dq_full_source_verdicts
),
missing AS (
    SELECT * FROM expected
    EXCEPT SELECT * FROM actual
),
unexpected AS (
    SELECT * FROM actual
    EXCEPT SELECT * FROM expected
)
SELECT 'MISSING_RULE_RESULT' AS issue,* FROM missing
UNION ALL
SELECT 'UNEXPECTED_RULE_RESULT',* FROM unexpected;
~~~

Expected **0 rows**. In production, **expected rules must come from independent approved assignments by scope/effective time**, rather than deriving the list from whichever rule rows happen to exist after a failure. Beyond exact keys, check duplicate verdict rows, reference authority, and version integrity.

---

## 10. Post-Backfill Quality Gate: A Technically Clean Pipeline Can Still HOLD

### 10.1. Two-Axis, Four-State Model

| Axis | State | Meaning |
| --- | --- | --- |
| **Pipeline reconciliation** | `RECONCILED` | Source manifest, accepted+quarantine, exact IDs, revisions, amounts, and rule coverage match. |
| **Pipeline reconciliation** | `HOLD_EVIDENCE` | Source/manifest/reference/rule execution is insufficient. |
| **Quality decision** | `PASS_FULL` | Zero publish-contract violations across the entire eligible population. |
| **Quality decision** | `PARTIAL_PENDING_APPROVAL` | Quarantined records or quality warnings exist, requiring consumer agreement and an excluded manifest. |
| **Quality decision** | `BLOCK_PUBLISH` | Hard findings remain unaddressed per policy or cannot be safely isolated. |
| **Consumer state** | `ACK_PENDING` | Corrected revision has not yet been acknowledged by downstream. |

In the fixture, **2 hard source FAILs** were **isolated in quarantine**, yet **source quality does not automatically become PASS**. If consumers accept only the 14 accepted IDs with **explicit excluded IDs E06/E15** and timeliness warning E10, it can be treated as **PARTIAL_PENDING_APPROVAL**; do not publish automatically if the contract requires all-source compliance.

### 10.2. Decide According to Business Contract

Before publishing the repair, align on:

1. Is **partial publish** permitted when 2/16 source IDs are quarantined?
2. Does any downstream need to see **14 accepted + 2 quarantine statuses**, rather than a silent 14-row table?
3. Did consumers already ingest bad E99/retries/stale records, and how far must **retraction/restatement** go?
4. Does late E10 breach a reporting cutoff, settlement SLA, or contractual penalty?
5. Is the reference/customer master finalized as-of the target time?
6. If consent/access policy changed, are corrections delivered uniformly to all consumers?
7. Who approves the release, who checks ACKs, and when can the incident be closed?

**Never assume "complete quarantine implies PASS_FULL".** A pipeline may be technically complete and still await decisions from the steward, payment owner, and consumer.

### 10.3. Example Two-Axis Report Output

~~~text
INCIDENT=INC-DQ-2026-1210
PLAN_REVISION=PLAN-v1
DATASET=orders_fixture
SOURCE_SNAPSHOT=SRC-CANONICAL-v2
REFERENCE_SNAPSHOT=CUSTOMER-REF-v1
RULE_POLICY=DQ-v1
ASSESSMENT_AS_OF=2026-12-10T11:00:00+07:00
SOURCE_EXPECTED_LOGICAL=16
SOURCE_EXPECTED_AMOUNT_VND=13600000
BEFORE_ACCEPTED_PHYSICAL=15
BEFORE_ACCEPTED_DISTINCT=13
BEFORE_QUARANTINE=1
PLANNED_ACTIONS=8
AFTER_ACCEPTED_LOGICAL=14
AFTER_ACCEPTED_AMOUNT_VND=11500000
AFTER_QUARANTINE_LOGICAL=2
AFTER_QUARANTINE_AMOUNT_VND=2100000
POST_REPAIR_MISSING=0
POST_REPAIR_UNEXPECTED=0
POST_REPAIR_STALE=0
POST_REPAIR_DUPLICATE_CURRENT=0
SOURCE_QUALITY_HARD_FINDINGS=2
SOURCE_TIMELINESS_BREACHES=1
SOURCE_RULE_VERDICTS=112
SOURCE_RULE_PASS=108
SOURCE_RULE_FAIL=3
SOURCE_RULE_UNKNOWN=0
SOURCE_RULE_NOT_APPLICABLE=1
SOURCE_ELIGIBLE_RULE_OBSERVATIONS=111
PIPELINE_STATE=RECONCILED
RELEASE_CANDIDATE=PARTIAL_PENDING_APPROVAL
EXCLUDED_SOURCE_IDS=E06,E15
LATE_SOURCE_IDS=E10
CONSUMER_ACK=ACK_PENDING
~~~

The output above is a **sample report**, not digitally signed evidence. In production, store an immutable evaluation revision alongside source/manifest/checksum refs, approvals, operator identity, audit timestamps, rollback pointer, and retention policy. Never emit raw customer IDs, PII, or account secrets into public telemetry.

---

## 11. Practical Backfill Execution: Canary, Idempotency, Cutover

### 11.1. Strategy Selection Matrix

| Strategy | When appropriate | Risks to guard against |
| --- | --- | --- |
| **Full snapshot rebuild** | Small dataset, deterministic, frozen source, downtime/cutover permitted. | High cost, risk of wiping newly arrived state, consumer cutover. |
| **Incremental diff-based patch** | Only a few logical keys/partitions are wrong, verified source revisions. | Missing dependency invalidation, retries, overlapping CDC writes. |
| **Partition backfill** | Clear blast radius by tenant/date, partition has source manifest. | Overlapping partition boundaries, late windows, hot partitions. |
| **CDC replay from checkpoint** | Log has clear offsets/revisions and update semantics. | Retries/double effects, tombstones, reordering, retention cutoff. |
| **Shadow dual-run/canary** | Need to compare old/new before switching consumers. | Double compute cost, source drift, mixing policy versions. |
| **Manual business correction** | Source truth is wrong, needs human approval. | Do not turn a source fix into a transport replay. |

### 11.2. Idempotency Key Differs From Source Business Key

One approach:

~~~text
repair_action_id =
  hash(incident_id, plan_revision, source_snapshot_id,
       scope_id, logical_event_key, action_type,
       expected_source_revision, target_delivery_id)
~~~

Here `hash` is a **design notation**, not a signing/authentication algorithm. Hashing does not replace preconditions, authorization, or write-conflict protection. Retrying the same `repair_action_id` with the same payload must no-op or return the same result; the same key with a different payload must raise **CONFLICT**, not silently `DO NOTHING`.

A single source event can have **multiple physical deliveries**, so a retry-exclusion action must include **target_delivery_id**; an update to a canonical record must check **expected old revision/value/hash**; an insert action must have an **absence precondition**. Keying solely on `event_id` can drop necessary actions.

### 11.3. Pre-Canary Checklist

- Freeze `source_snapshot_id`, manifest, policy/ref/evaluator versions.
- Assess health of read replicas/DB, lock contention, and available capacity.
- Define a **small canary scope that can be exact-ID compared** (e.g., W1/A in the fixture).
- Save baseline/source/target before snapshot IDs and expected plan actions.
- Set max row/amount bounds, timeouts, retry budgets, backpressure, and consumer impact budgets.
- Create durable staging and rollback artifacts; do not rely solely on transaction rollback if consumers have already seen output.
- Record `canary_result=PASS/HOLD/ROLLBACK` with reviewer.
- Expand only after the canary matches exact source keys, revisions, and quality counts.

### 11.4. Safe Commit Flow at Scale

~~~text
1  Acquire incident/partition fencing token.
2  Validate approved plan revision and input digests.
3  Read immutable source/target snapshot or bounded partition.
4  For each action, compare target precondition:
   - expected old revision/hash/value or expected absence;
   - if mismatch -> CONFLICT, stop scope.
5  Apply to versioned staging/current projection idempotently.
6  Persist all rule verdicts, findings, quarantine and lineage.
7  Reconcile exact source/target IDs and per-rule outcomes.
8  Emit completion audit + outbox for consumer corrections.
9  Commit sink and checkpoint consistently within boundary.
10 Cut over only approved scope/revision; notify consumers.
11 Verify consumer readback and ACK; monitor CDC catch-up.
12 Release lock/fence after state and audit are durable.
~~~

If the DB, object store, Kafka, and consumer API do not share a single transaction, you need **outbox/inbox, retries, idempotent consumers, an exactly-once-effects design, or at-least-once + exact reconciliation**. Never promise "exactly-once" just because a table has a unique key.

### 11.5. Rollback Does Not Mean Deleting Audit

When rolling back:
- Move the **consumer pointer** back to the last-known-good version if permitted; do not alter old source truth.
- Keep before/attempted-after states, plan, error logs, and finding evidence.
- Stop fenced writers; handle newly arriving CDC events via manifest/checkpoint.
- Reconcile which version consumers are using; if they already ingested the bad version, emit compensating events/retractions.
- Re-check inventory and amounts against the same snapshots before retrying.
- Open a new incident revision if the root cause changed.

Never declare rollback complete simply because SQL `ROLLBACK` succeeded in one database: data already exported to warehouses/caches/APIs may require separate correction.

### 11.6. Testing Race Conditions When Source Changes Mid-Backfill

A dangerous scenario: the plan verified E03 source revision 2 amount 300k; before execution, the source receives revision 3 amount 320k. Applying revision 2 to current state without a snapshot/revision policy can **downgrade the source version**. The right decision depends on the contract:

- **Historical snapshot backfill:** write to history matching `SRC-v2` without overwriting current projection v3; report versioned.
- **Current-state repair:** update the plan and source snapshot to v3, re-evaluate dependencies and assertions.
- **CDC merge:** fencing/compare-and-set protects revision ordering, preventing v2 from overwriting v3.

**Do not use `source_revision > target_revision` as the sole comparison** if revision namespaces differ across sources. You need source identity, version lineage, and an approved ordering contract.

---

## 12. Java 17: Planning and Independent Cross-Check

The Java program below provides an **independent cross-check separate from SQL**. It builds the 16-record source, pre-repair raw target, pre-repair quarantine, generates the plan, applies it to **in-memory staging structures**, and asserts exact IDs/content and source quality. It **does not** connect to a production DB or mutate live data. Keep the Java filename `BackfillIncidentReconciliation.java` during practice; the class has `public static void main` and uses the Java 17 standard library.

### 12.1. Complete Program

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public class BackfillIncidentReconciliation {

    enum ActionCode {
        INSERT_MISSING,
        REPLACE_STALE,
        EXCLUDE_RETRY,
        EXCLUDE_UNEXPECTED,
        INSERT_QUARANTINE
    }

    enum Rule {
        CUSTOMER_REQUIRED(true),
        AMOUNT_POSITIVE(true),
        CURRENCY_ALLOWED(true),
        LEDGER_MATCH(true),
        CUSTOMER_FK(true),
        EVENT_ID_UNIQUE(true),
        RECEIVED_WITHIN_SLA(false);

        final boolean hard;
        Rule(boolean hard) { this.hard = hard; }
    }

    enum Verdict {
        PASS, FAIL, UNKNOWN, NOT_APPLICABLE
    }

    record Scope(String window,String tenant) {}

    record Key(String window,String tenant,String eventId) {
        Scope scope() {
            return new Scope(window,tenant);
        }
    }

    record Source(
        Key key,int revision,String customerId,
        BigDecimal amount,BigDecimal ledger,
        String currency,Instant eventAt,Instant receivedAt,
        String sourceRef
    ) {}

    record Delivery(
        String deliveryId,Key key,int revision,
        BigDecimal amount,String currency,String sourceRef
    ) {}

    record Quarantine(
        Key key,int revision,BigDecimal amount,
        String reason,String sourceRef
    ) {}

    record Repair(
        ActionCode code,Key key,String deliveryId
    ) {}

    static final class Counts {
        long pass,fail,unknown,na,hard;

        void add(Verdict verdict,boolean hardRule) {
            switch (verdict) {
                case PASS -> pass=Math.addExact(pass,1);
                case FAIL -> {
                    fail=Math.addExact(fail,1);
                    if (hardRule) hard=Math.addExact(hard,1);
                }
                case UNKNOWN ->
                    unknown=Math.addExact(unknown,1);
                case NOT_APPLICABLE ->
                    na=Math.addExact(na,1);
            }
        }

        long total() {
            return Math.addExact(
                Math.addExact(pass,fail),
                Math.addExact(unknown,na)
            );
        }

        long eligible() {
            return Math.addExact(
                Math.addExact(pass,fail),unknown
            );
        }
    }

    static void require(boolean ok,String message) {
        if (!ok) throw new AssertionError(message);
    }

    static BigDecimal money(long value) {
        return BigDecimal.valueOf(value);
    }

    static String id(int n) {
        return String.format(Locale.ROOT,"E%02d",n);
    }

    static Source source(int n) {
        String window=n<=8 ? "W1" : "W2";
        String tenant=n<=4 || n>=9 && n<=12
            ? "A" : "B";
        String eventId=id(n);
        Key key=new Key(window,tenant,eventId);

        String businessDate=window.equals("W1")
            ? "2026-12-09" : "2026-12-10";
        Instant eventAt=Instant.parse(
            businessDate+"T02:00:00Z"
        );
        Instant receivedAt=Instant.parse(
            businessDate+(n==10
                ? "T02:22:00Z" : "T02:05:00Z")
        );

        return new Source(
            key,
            n==3 || n==10 ? 2 : 1,
            n==6 ? null
                : tenant.equals("A") ? "A01" : "B01",
            money(n*100000L),
            money(n*100000L),
            n==15 ? "XXX" : "VND",
            eventAt,receivedAt,
            "source:SRC-CANONICAL-v2:"+eventId
        );
    }

    static List<Source> sourceSnapshot() {
        List<Source> rows=new ArrayList<>();
        for (int n=1;n<=16;n++) rows.add(source(n));
        return List.copyOf(rows);
    }

    // Manifest is declared independently of received target.
    static Map<Scope,Set<String>> expectedIds() {
        Map<Scope,Set<String>> m=new HashMap<>();
        m.put(
            new Scope("W1","A"),
            Set.of("E01","E02","E03","E04")
        );
        m.put(
            new Scope("W1","B"),
            Set.of("E05","E06","E07","E08")
        );
        m.put(
            new Scope("W2","A"),
            Set.of("E09","E10","E11","E12")
        );
        m.put(
            new Scope("W2","B"),
            Set.of("E13","E14","E15","E16")
        );
        return Map.copyOf(m);
    }

    static String qualityReason(Source s) {
        if (s.customerId()==null
                || s.customerId().trim().isEmpty()) {
            return "MISSING_CUSTOMER";
        }
        if (s.amount()==null || s.amount().signum()<=0) {
            return "AMOUNT_NOT_POSITIVE";
        }
        if (s.currency()==null
                || !Set.of("VND","USD")
                    .contains(s.currency())) {
            return "BAD_CURRENCY";
        }
        return "VALID";
    }

    static boolean accepted(Source s) {
        return qualityReason(s).equals("VALID");
    }

    static Delivery fromSource(
        String deliveryId,Source s
    ) {
        return new Delivery(
            deliveryId,s.key(),s.revision(),
            s.amount(),s.currency(),s.sourceRef()
        );
    }

    static List<Delivery> deliveredBefore(
        List<Source> source
    ) {
        List<Delivery> rows=new ArrayList<>();
        for (Source s:source) {
            if (!accepted(s)) continue;
            if (Set.of("E02","E12")
                    .contains(s.key().eventId())) continue;

            String eventId=s.key().eventId();
            int revision=Set.of("E03","E10")
                    .contains(eventId)
                ? 1 : s.revision();
            BigDecimal amount=eventId.equals("E03")
                ? money(250000)
                : eventId.equals("E10")
                    ? money(900000)
                    : s.amount();

            rows.add(new Delivery(
                "raw-"+eventId,s.key(),
                revision,amount,s.currency(),s.sourceRef()
            ));
        }

        for (String eventId:List.of("E04","E13")) {
            Delivery base=rows.stream()
                .filter(d->d.key().eventId().equals(eventId))
                .findFirst().orElseThrow();

            rows.add(new Delivery(
                "retry-"+eventId,
                base.key(),base.revision(),
                base.amount(),base.currency(),
                base.sourceRef()
            ));
        }

        rows.add(new Delivery(
            "raw-E99",
            new Key("W2","B","E99"),
            1,money(999000),"VND",
            "untrusted:unexpected:E99"
        ));
        return List.copyOf(rows);
    }

    static Map<Key,Quarantine> quarantineBefore(
        List<Source> source
    ) {
        Map<Key,Quarantine> q=new HashMap<>();
        for (Source s:source) {
            if (s.key().eventId().equals("E06")) {
                q.put(s.key(),new Quarantine(
                    s.key(),s.revision(),s.amount(),
                    qualityReason(s),s.sourceRef()
                ));
            }
        }
        return q;
    }

    static Map<Key,Source> indexSources(
        List<Source> source,boolean wantAccepted
    ) {
        Map<Key,Source> indexed=new HashMap<>();
        for (Source s:source) {
            if (accepted(s)!=wantAccepted) continue;
            require(
                indexed.putIfAbsent(s.key(),s)==null,
                "SOURCE_DUPLICATE_KEY"
            );
        }
        return indexed;
    }

    static Map<Key,List<Delivery>> groupDeliveries(
        List<Delivery> deliveries
    ) {
        Map<Key,List<Delivery>> groups=new HashMap<>();
        for (Delivery d:deliveries) {
            groups.computeIfAbsent(
                d.key(),k->new ArrayList<>()
            ).add(d);
        }

        Comparator<Delivery> keepPriority=
            Comparator.<Delivery>comparingInt(
                d->d.deliveryId().startsWith("raw-")
                    ? 0 : 1
            ).thenComparing(Delivery::deliveryId);

        groups.values().forEach(
            list->list.sort(keepPriority)
        );
        return groups;
    }

    static boolean equalsCanonical(
        Delivery d,Source s
    ) {
        return d.revision()==s.revision()
            && d.amount().compareTo(s.amount())==0
            && d.currency().equals(s.currency())
            && d.sourceRef().equals(s.sourceRef());
    }

    static List<Repair> makePlan(
        Map<Key,Source> acceptedSource,
        Map<Key,Source> invalidSource,
        List<Delivery> before,
        Map<Key,Quarantine> quarantineBefore
    ) {
        Map<Key,List<Delivery>> groups=
            groupDeliveries(before);
        List<Repair> actions=new ArrayList<>();

        for (Source expected:acceptedSource.values()) {
            Key key=expected.key();
            List<Delivery> delivered=
                groups.getOrDefault(key,List.of());

            if (delivered.isEmpty()) {
                actions.add(new Repair(
                    ActionCode.INSERT_MISSING,key,null
                ));
            } else {
                Delivery current=delivered.get(0);
                if (!equalsCanonical(current,expected)) {
                    actions.add(new Repair(
                        ActionCode.REPLACE_STALE,
                        key,current.deliveryId()
                    ));
                }

                for (int i=1;i<delivered.size();i++) {
                    actions.add(new Repair(
                        ActionCode.EXCLUDE_RETRY,
                        key,delivered.get(i).deliveryId()
                    ));
                }
            }
        }

        for (Map.Entry<Key,List<Delivery>> entry
                :groups.entrySet()) {
            if (acceptedSource.containsKey(entry.getKey()))
                continue;

            for (Delivery d:entry.getValue()) {
                actions.add(new Repair(
                    ActionCode.EXCLUDE_UNEXPECTED,
                    d.key(),d.deliveryId()
                ));
            }
        }

        for (Source invalid:invalidSource.values()) {
            if (!quarantineBefore.containsKey(
                    invalid.key())) {
                actions.add(new Repair(
                    ActionCode.INSERT_QUARANTINE,
                    invalid.key(),null
                ));
            }
        }

        actions.sort(
            Comparator.comparing(
                (Repair a)->a.code().name()
            ).thenComparing(a->a.key().eventId())
        );
        return List.copyOf(actions);
    }

    static BigDecimal sumDelivery(
        Iterable<Delivery> rows
    ) {
        BigDecimal sum=BigDecimal.ZERO;
        for (Delivery d:rows) {
            sum=sum.add(d.amount());
        }
        return sum;
    }

    static BigDecimal sumQuarantine(
        Iterable<Quarantine> rows
    ) {
        BigDecimal sum=BigDecimal.ZERO;
        for (Quarantine q:rows) {
            sum=sum.add(q.amount());
        }
        return sum;
    }

    static void checkMoney(
        BigDecimal actual,long expected,String message
    ) {
        require(
            actual.compareTo(money(expected))==0,
            message
        );
    }

    static Verdict evaluate(
        Source s,Rule rule,
        Map<Key,Source> allSource,
        boolean referenceFinal
    ) {
        return switch (rule) {
            case CUSTOMER_REQUIRED ->
                s.customerId()==null
                || s.customerId().trim().isEmpty()
                    ? Verdict.FAIL : Verdict.PASS;

            case AMOUNT_POSITIVE ->
                s.amount()==null
                || s.amount().signum()<=0
                    ? Verdict.FAIL : Verdict.PASS;

            case CURRENCY_ALLOWED ->
                s.currency()==null
                || !Set.of("VND","USD")
                    .contains(s.currency())
                    ? Verdict.FAIL : Verdict.PASS;

            case LEDGER_MATCH ->
                s.ledger()==null
                    ? Verdict.UNKNOWN
                    : s.amount()==null
                    || s.amount().compareTo(s.ledger())!=0
                        ? Verdict.FAIL : Verdict.PASS;

            case CUSTOMER_FK -> {
                if (s.customerId()==null
                    || s.customerId().trim().isEmpty()) {
                    yield Verdict.NOT_APPLICABLE;
                }
                if (!referenceFinal) yield Verdict.UNKNOWN;

                boolean present=
                    s.key().tenant().equals("A")
                    && s.customerId().equals("A01")
                    || s.key().tenant().equals("B")
                    && s.customerId().equals("B01");
                yield present ? Verdict.PASS : Verdict.FAIL;
            }

            case EVENT_ID_UNIQUE ->
                allSource.containsKey(s.key())
                    ? Verdict.PASS : Verdict.UNKNOWN;

            case RECEIVED_WITHIN_SLA ->
                s.receivedAt().isAfter(
                    s.eventAt().plus(
                        Duration.ofMinutes(10)
                    )
                ) ? Verdict.FAIL : Verdict.PASS;
        };
    }

    static void checkManifest(
        List<Source> source
    ) {
        Map<Scope,Set<String>> missing=new HashMap<>();
        expectedIds().forEach(
            (scope,ids)->missing.put(
                scope,new HashSet<>(ids)
            )
        );

        for (Source s:source) {
            Set<String> ids=missing.get(s.key().scope());
            require(
                ids!=null && ids.remove(s.key().eventId()),
                "SOURCE_NOT_IN_MANIFEST_OR_DUPLICATE"
            );
        }

        for (Set<String> ids:missing.values()) {
            require(ids.isEmpty(),"SOURCE_MANIFEST_GAP");
        }
    }

    public static void main(String[] args) {
        List<Source> source=sourceSnapshot();
        checkManifest(source);

        Map<Key,Source> expectedAccepted=
            indexSources(source,true);
        Map<Key,Source> expectedInvalid=
            indexSources(source,false);

        List<Delivery> before=deliveredBefore(source);
        Map<Key,Quarantine> qBefore=
            quarantineBefore(source);

        require(
            source.size()==16
            && expectedAccepted.size()==14
            && expectedInvalid.size()==2,
            "SOURCE_SCOPE"
        );

        require(before.size()==15,"BEFORE_PHYSICAL");
        require(
            groupDeliveries(before).size()==13,
            "BEFORE_DISTINCT"
        );
        checkMoney(
            sumDelivery(before),12649000,
            "BEFORE_RAW_AMOUNT"
        );
        require(qBefore.size()==1,"QUARANTINE_BEFORE");
        checkMoney(
            sumQuarantine(qBefore.values()),600000,
            "QUARANTINE_BEFORE_AMOUNT"
        );

        List<Repair> plan=makePlan(
            expectedAccepted,expectedInvalid,
            before,qBefore
        );
        Map<ActionCode,Integer> actions=
            new EnumMap<>(ActionCode.class);

        for (Repair p:plan) {
            actions.merge(p.code(),1,Integer::sum);
        }
        require(
            plan.size()==8
            && actions.get(ActionCode.INSERT_MISSING)==2
            && actions.get(ActionCode.REPLACE_STALE)==2
            && actions.get(ActionCode.EXCLUDE_RETRY)==2
            && actions.get(
                ActionCode.EXCLUDE_UNEXPECTED
            )==1
            && actions.get(
                ActionCode.INSERT_QUARANTINE
            )==1,
            "PLAN_COUNTS"
        );

        Map<String,Delivery> after=new LinkedHashMap<>();
        for (Delivery d:before) {
            require(
                after.putIfAbsent(d.deliveryId(),d)==null,
                "PHYSICAL_DELIVERY_ID_DUPLICATE"
            );
        }

        Map<Key,Quarantine> qAfter=
            new HashMap<>(qBefore);

        for (Repair action:plan) {
            Key key=action.key();
            switch (action.code()) {
                case EXCLUDE_RETRY,EXCLUDE_UNEXPECTED -> {
                    require(
                        after.remove(action.deliveryId())!=null,
                        "EXCLUSION_TARGET_MISSING"
                    );
                }

                case REPLACE_STALE -> {
                    Source s=expectedAccepted.get(key);
                    require(s!=null,"STALE_SOURCE_MISSING");
                    Delivery old=after.get(action.deliveryId());
                    require(
                        old!=null && old.key().equals(key),
                        "STALE_PRECONDITION"
                    );
                    after.put(
                        action.deliveryId(),
                        fromSource(action.deliveryId(),s)
                    );
                }

                case INSERT_MISSING -> {
                    Source s=expectedAccepted.get(key);
                    require(s!=null,"INSERT_SOURCE_MISSING");
                    String deliveryId="backfill-"+key.eventId();
                    require(
                        after.putIfAbsent(
                            deliveryId,
                            fromSource(deliveryId,s)
                        )==null,
                        "INSERT_CONFLICT"
                    );
                }

                case INSERT_QUARANTINE -> {
                    Source s=expectedInvalid.get(key);
                    require(s!=null,"INVALID_SOURCE_MISSING");
                    require(
                        qAfter.putIfAbsent(
                            key,new Quarantine(
                                key,s.revision(),s.amount(),
                                qualityReason(s),s.sourceRef()
                            )
                        )==null,
                        "QUARANTINE_CONFLICT"
                    );
                }
            }
        }

        Set<Key> actualAccepted=new HashSet<>();
        for (Delivery d:after.values()) {
            Source expected=expectedAccepted.get(d.key());
            require(
                expected!=null
                && equalsCanonical(d,expected),
                "AFTER_CONTENT_MISMATCH"
            );
            require(
                actualAccepted.add(d.key()),
                "AFTER_DUPLICATE_LOGICAL_KEY"
            );
        }
        require(
            actualAccepted.equals(expectedAccepted.keySet()),
            "AFTER_ACCEPTED_ID_SET"
        );

        for (Map.Entry<Key,Quarantine> entry:
                qAfter.entrySet()) {
            Source s=expectedInvalid.get(entry.getKey());
            Quarantine q=entry.getValue();
            require(
                s!=null
                && q.revision()==s.revision()
                && q.amount().compareTo(s.amount())==0
                && q.reason().equals(qualityReason(s))
                && q.sourceRef().equals(s.sourceRef()),
                "AFTER_QUARANTINE_CONTENT_MISMATCH"
            );
        }
        require(
            qAfter.keySet().equals(expectedInvalid.keySet()),
            "AFTER_QUARANTINE_ID_SET"
        );

        Set<Key> routeUnion=new HashSet<>(actualAccepted);
        for (Key k:qAfter.keySet()) {
            require(
                routeUnion.add(k),
                "SOURCE_ID_IN_TWO_ROUTES"
            );
        }
        require(
            routeUnion.size()==16
            && after.size()==14
            && qAfter.size()==2,
            "ROUTE_CARDINALITY"
        );

        checkMoney(
            sumDelivery(after.values()),11500000,
            "AFTER_ACCEPTED_AMOUNT"
        );
        checkMoney(
            sumQuarantine(qAfter.values()),2100000,
            "AFTER_QUARANTINE_AMOUNT"
        );

        Counts verdicts=new Counts();
        Set<Key> affected=new HashSet<>();
        Set<Key> clean=new HashSet<>();

        Map<Key,Source> allSource=new HashMap<>();
        for (Source s:source) {
            require(
                allSource.putIfAbsent(s.key(),s)==null,
                "DUPLICATE_SOURCE_EVENT"
            );
        }

        for (Source s:source) {
            boolean failed=false;
            boolean unknown=false;
            for (Rule rule:Rule.values()) {
                Verdict v=evaluate(
                    s,rule,allSource,true
                );
                verdicts.add(v,rule.hard);
                if (v==Verdict.FAIL) failed=true;
                if (v==Verdict.UNKNOWN) unknown=true;
            }
            if (failed) affected.add(s.key());
            if (!failed && !unknown) clean.add(s.key());
        }

        require(
            verdicts.total()==112
            && verdicts.pass==108
            && verdicts.fail==3
            && verdicts.unknown==0
            && verdicts.na==1
            && verdicts.eligible()==111
            && verdicts.hard==2
            && affected.size()==3
            && clean.size()==13,
            "DQ_RULE_ORACLE"
        );

        long late=source.stream().filter(
            s->s.receivedAt().isAfter(
                s.eventAt().plus(
                    Duration.ofMinutes(10)
                )
            )
        ).count();
        require(late==1,"SLA_LATE_COUNT");

        Source e10=source.stream().filter(
            s->s.key().eventId().equals("E10")
        ).findFirst().orElseThrow();
        require(
            Duration.between(
                e10.eventAt(),e10.receivedAt()
            ).toMinutes()==22,
            "E10_ORIGINAL_LATENESS"
        );

        long totalVnd=0;
        for (Source s:source) {
            totalVnd=Math.addExact(
                totalVnd,s.amount().longValueExact()
            );
        }
        require(totalVnd==13600000,"SOURCE_TOTAL_VND");

        System.out.println(
            "SOURCE=16 AMOUNT_VND=13600000 "
            +"EXPECTED_ACCEPT=14 EXPECTED_QUARANTINE=2"
        );
        System.out.println(
            "BEFORE_ACCEPT_PHYSICAL=15 DISTINCT=13 "
            +"AMOUNT_VND=12649000 QUARANTINE=1"
        );
        System.out.printf(
            Locale.ROOT,
            "PLAN INSERT_MISSING=%d REPLACE_STALE=%d "
            +"EXCLUDE_RETRY=%d EXCLUDE_UNEXPECTED=%d "
            +"INSERT_QUARANTINE=%d TOTAL=%d%n",
            actions.get(ActionCode.INSERT_MISSING),
            actions.get(ActionCode.REPLACE_STALE),
            actions.get(ActionCode.EXCLUDE_RETRY),
            actions.get(ActionCode.EXCLUDE_UNEXPECTED),
            actions.get(ActionCode.INSERT_QUARANTINE),
            plan.size()
        );
        System.out.println(
            "AFTER_ACCEPT=14 AMOUNT_VND=11500000 "
            +"QUARANTINE=2 AMOUNT_VND=2100000 "
            +"MISSING=0 EXTRA=0 STALE=0"
        );
        System.out.printf(
            Locale.ROOT,
            "DQ_VERDICTS=%d PASS=%d FAIL=%d "
            +"UNKNOWN=%d N_A=%d HARD=%d "
            +"AFFECTED=%d CLEAN=%d LATE=%d%n",
            verdicts.total(),verdicts.pass,
            verdicts.fail,verdicts.unknown,
            verdicts.na,verdicts.hard,
            affected.size(),clean.size(),late
        );
        System.out.println(
            "ALL_BACKFILL_ASSERTIONS_PASS"
        );
    }
}
~~~

### 12.2. Expected Java Output

~~~text
SOURCE=16 AMOUNT_VND=13600000 EXPECTED_ACCEPT=14 EXPECTED_QUARANTINE=2
BEFORE_ACCEPT_PHYSICAL=15 DISTINCT=13 AMOUNT_VND=12649000 QUARANTINE=1
PLAN INSERT_MISSING=2 REPLACE_STALE=2 EXCLUDE_RETRY=2 EXCLUDE_UNEXPECTED=1 INSERT_QUARANTINE=1 TOTAL=8
AFTER_ACCEPT=14 AMOUNT_VND=11500000 QUARANTINE=2 AMOUNT_VND=2100000 MISSING=0 EXTRA=0 STALE=0
DQ_VERDICTS=112 PASS=108 FAIL=3 UNKNOWN=0 N_A=1 HARD=2 AFFECTED=3 CLEAN=13 LATE=1
ALL_BACKFILL_ASSERTIONS_PASS
~~~

**Caution with PASS output:** The Java demo builds snapshots in RAM and runs staging map operations. It **does not execute SQL**, does not test failures after partial DB commits, and has no distributed transactions, production ACLs, independent ledger truth, or consumer ACKs. Both Java and SQL rely on the same business casebook; actual verification requires owner-approved golden source/expected results and integration tests against the appropriate DB/JDK.

### 12.3. Pitfalls Causing Mismatches Between Java and PostgreSQL

- PostgreSQL `numeric` and Java `BigDecimal` represent exact VND units; across multiple currencies, group first before calling `SUM`.
- `BigDecimal.compareTo` compares numeric value regardless of scale (`100.0` vs `100.00`); `equals` may treat them as different due to scale.
- `String.trim()` and SQL `BTRIM` are not completely equivalent for Unicode whitespace; use a deterministic normalization contract.
- Java `Map<Key,Source>` uses an immutable `record` key; PostgreSQL `PRIMARY KEY (window_id,tenant_id,event_id)` enforces the equivalent logical namespace.
- The Java plan can run multiple times from the same before snapshot to produce identical keys, but **re-applying onto after** requires idempotency checks; never double-insert or apply an old action when the target revision has changed.
- PostgreSQL and Java share the same E10 event-time data (`UTC 02:00 = 09:00+07`); never rely on the host machine's default timezone for SLA calculation.
- The Java source enum `EVENT_ID_UNIQUE` in this demo relies on uniqueness already enforced by `indexSources`/`allSource`, and does not catch duplicate raw deliveries at the source. Production uniqueness requires business-key/namespace checks and authoritative key-group state.
- `sourceRef` is only an illustrative opaque label: cryptographic integrity cannot be proven by comparing self-generated strings.

---

## 13. Load Limits and Risk Calculation for Large Backfills

### 13.1. Forecast Impact From Dry Run, Not Row Counts Alone

A production plan must include at least:

| Metric | Question |
| --- | --- |
| `expected_source_keys` | How many logical IDs are in the partitions? |
| `physical_deliveries_to_scan` | How many raw deliveries must be read, including retries? |
| `actions_by_type` | How many insert/update/exclude/quarantine actions? |
| `read_bytes/write_bytes` | What is the IO volume and materialized view refresh cost? |
| `unique_group_count` | Is dedup/uniqueness state memory sustainable? |
| `affected_tenants/windows` | Does the blast radius exceed approval? |
| `source_version_age` | Is the manifest final and does retention still allow replay? |
| `consumer_lag` | Which dataset revision are consumers currently reading? |
| `throughput_limit` | DB quotas, log growth, batch rate, RPO/RTO? |
| `rollback_budget` | Can the current pointer safely return to a stable version? |
| `audit_size` | Are findings/plan/action records durably stored and traceable? |
| `quality_thresholds` | Hard vetoes, missing evidence, partial publish contracts? |

The fixture has eight actions, which does not extrapolate to the cost of 100 million records. Even a single `INSERT_MISSING` can trigger reference lookups and reaggregations across many tables; an `EXCLUDE_RETRY` can impact downstream event-driven consumers needing retractions.

### 13.2. Bounded Chunking That Preserves Identity

One batch processing pattern:

~~~text
for each approved source partition:
    verify snapshot and fence token
    stream canonical keys in stable order
    read bounded target index for that partition
    compute diff using exact logical key and revision
    persist plan chunk with checksum/sequence
    execute chunk with conditional writes
    persist all repair outcomes and evidence
    checkpoint only after source/target/plan parity
    if mismatch: HOLD partition; do not advance
after all chunks:
    reconcile global exact manifest and quality gates
    perform controlled publish/cutover
~~~

Using `OFFSET/LIMIT` on a table under concurrent writes can skip or duplicate records; prefer snapshot isolation, keyset/partition iterators, or CDC checkpoint boundaries. A memory budget that bounds only **chunk size** without bounding unique-group state or backlog is insufficient; monitor hash tables and in-flight queues as well.

### 13.3. Canary Must Never Become "Leave Broken Parts in Production"

Canary `W1/A` in the fixture has three actions (E02 missing, E03 stale, E04 retry). After the canary, expected scope A must have **4 accepted IDs / 1,000,000 VND**, 0 stale/dup; however, W2/A still lacks E12 and has stale E10 until full rollout. Mark the canary `scope_approved=W1/A` separately, and **do not** switch the global dataset to `RECONCILED` before the remaining scopes finish.

When rolling out across other tenants/windows, verify:

- Each chunk/partition does not exceed the planned action set.
- Full source ID coverage matches the snapshot; do not "inflate counts" using E99.
- No mixing of records from two rule versions or two source snapshot revisions.
- Outputs are idempotent on retry and recoverable after partial failure.
- Backpressure/lock budgets do not cause incidents in live pipelines.
- Consumers receive only the approved revision, never half-old/half-new tables.

---

## 14. Preserving Evidence and Operational Accountability

### 14.1. Incident Records Must Answer "Who, When, Which Source"

Minimum backfill record:

| Component | Contents |
| --- | --- |
| Incident header | ID, severity, detection time, on-call, business owner. |
| Scope | Source systems, tenant/windows/partitions, consumers, data sensitivity. |
| Source authority | Snapshot/manifest refs, offsets, checksums, finality, retention. |
| Rule/evidence | DQ policy, rule versions, reference/ledger snapshots, evaluator version. |
| Baseline | Before raw deliveries, duplicates, missing, stale, unexpected, quarantine. |
| Repair plan | Immutable action keys, preconditions, approvals, dry-run impact. |
| Execution | Chunk IDs, fencing token, retries, conflict/error logs, checkpoints. |
| Validation | Exact ID/content/amount/route conservation, zero drift, rule outcomes. |
| Quality gate | Hard/soft findings, unknown evidence, partial exclusions, owner signoff. |
| Consumer | Published revision, correction/retraction manifest, ACK, residual risks. |
| Follow-up | RCA, root-cause fix, SLO, prevention work, owners, and deadlines. |

**Do not put raw payloads or PII into default run metrics.** Store opaque source refs with ACLs, encryption, purpose limitation, audit logging, and retention/legal holds. If source payloads were lawfully purged, explicitly document replay limits rather than claiming infinite reproducibility.

### 14.2. Write Access Governance and Separation of Duties

- **Pipeline operator:** executes approved plans within scope; does not alter master business truth.
- **Data steward:** reviews DQ findings, quarantine reasons, affected consumers, and exceptions.
- **Source owner:** confirms source manifest/snapshot and correction version.
- **Security/privacy owner:** restricts raw evidence access, tenant isolation, deletion/retention.
- **Business/consumer owner:** approves partial publish and confirms downstream corrections.
- **Auditor:** read-only access to run/plan/decision history.

An on-call engineer permitted to re-run jobs should not automatically have permission to **delete findings, change rule thresholds, or authorize partial publishing**. Enforce RBAC, change approvals, audits, and monitored emergency break-glass access.

### 14.3. Do Not Delete Historical Findings After Fixing Projections

You can retain:
- `BEFORE_R1`: evaluated source/target findings at `2026-12-10 10:30+07` prior to incident repair, once source W2 was finalized and E10 arrived.
- `AFTER_R2`: evaluated corrected projection, same source policy, new run revision.
- `SOURCE_QUALITY`: E06/E15 hard invalid and E10 late still exist.
- `CONSUMER_RESTATEMENT`: which versions changed, who ACKed, and when.

A finding `E03_REVISION_STALE` can be marked **RESOLVED_IN_R2** in the incident tracker without `UPDATE`-ing R1's ledger to PASS. If raw payloads must be purged for retention, preserve authoritative metadata per policy without retaining unauthorized sensitive data.

---

## 15. Runbook When Backfill Does Not Go as Planned

### 15.1. Scenario A — Counts Match Yet a Record Is Still Missing

**Symptom:** Target reports 14 accepted rows, matching expected 14, yet users cannot find E12.

1. Pin the source snapshot/manifest ID and target projection revision; do not query an ambiguous "current" target.
2. Compare **exact composite IDs** of accepted against the expected accepted set.
3. Check for duplicate physical deliveries: two E04 rows can inflate the count to offset missing E12.
4. Check if unexpected E99 inflated the count to mask a missing key.
5. Inspect row-numbering/dedup precedence and `source_revision`.
6. Reconcile per-scope expected counts/sums and exact keys, not just the grand total.
7. If source authority is missing, HOLD; do not fabricate fake records.
8. Fix the plan and re-run the canary against the approved source snapshot.
9. Record both the original diff and corrected diff, plus operator approval.
10. After cutover, verify consumer readback of E12.

**Takeaway:** `COUNT(*) = expected` is a necessary check in some reports, **not** a substitute for exact key-set and content-parity checks.

### 15.2. Scenario B — Crash Retry Duplicates E04/E13

**Symptom:** The backfill job restarted after a timeout; accepted physical rows increased while the source manifest stayed unchanged.

1. Check `run_id`, source/target snapshots, `action_id`, and fencing token of the previous attempt.
2. Inspect which rows already committed and whether checkpoint/outbox advanced in the same transaction.
3. Compare `target_delivery_id` and logical key; do not pick the latest arbitrarily.
4. If same action + payload + precondition, retry must no-op or return the committed result.
5. If same action ID but different values, report **CONFLICT**; do not treat `ON CONFLICT DO NOTHING` as proof of success.
6. If retries were written as new business events, remove them from the current projection while **preserving raw delivery evidence**.
7. Rebuild/reconcile per-scope counters from source IDs rather than eyeballing "minus 2 rows".
8. Check whether downstream already observed duplicates; retraction may be needed.
9. Check the full finding ledger so physical-delivery uniqueness violations are not dropped.
10. Close the incident only after source/target/consumer parity.

### 15.3. Scenario C — Source Quality Fails Yet Operator Wants to Force `PASS_FULL`

**Symptom:** All 16 IDs are loaded via accepted+quarantine, invalid sources E06/E15 remain, and someone asks the dashboard to show 100% quality.

1. Separate **transport completeness = 16/16** from **full source quality**.
2. Keep E06/E15 in quarantine with exact source refs/reason codes; do not alter customer/currency unilaterally.
3. Retain 112 rule verdicts, 3 FAIL, 1 N/A, 2 hard findings, and 1 SLA breach.
4. Check if the consumer contract supports publishing 14 accepted plus a 2-ID excluded-key manifest.
5. Without partial-publish approval, the state must be HOLD/BLOCK, not `PASS_FULL`.
6. Ensure alerts for source-quality issues are not silenced after closing the pipeline-repair incident.
7. Assign E06/E15 to the source owner for separate business correction.
8. If source correction publishes v3, create a new run rather than `UPDATE`-ing source v2 verdicts.
9. Any consumer that mistakenly received E15 as accepted must receive a retraction and provide ACK.
10. Close the pipeline incident and source-quality incident under **separate criteria**.

### 15.4. Scenario D — A New Source Revision Arrives Mid-Backfill

**Symptom:** E03 source revision 3 arrives after approving a plan based on revision 2.

1. Confirm whether the intended target is historical S2 or current latest.
2. Mark the plan precondition as no longer valid for the current projection.
3. Halt the chunk containing E03; prevent revision 2 from overwriting revision 3.
4. Pin source CDC offsets/changelog and confirm revision monotonicity per key namespace.
5. For historical S2, write to a separate partition/revision; keep the current pointer on v3.
6. For current repair, create a new plan revision and reconcile E03 plus affected dependencies.
7. Re-evaluate amount/ledger and quality rules under the same as-of reference.
8. Check impacts on aggregate sums and consumer correction history.
9. Update rollback manifest and approvals.
10. Reconcile exact IDs in full after catching up new commits.

### 15.5. Scenario E — E10 Is Still Reported Late After Recovery

This is **not necessarily a bug**. E10 has event time 09:00 and received time 09:22, so the 10-minute SLA was breached; backfilling at 11:00 cannot make the event "arrive on time" in the past. Distinguish:

- **Processing/replay lag:** time from backfill decision to target repair.
- **Original ingestion timeliness:** original event time to `received_at`.
- **Data availability SLA:** when consumers get an accurate, complete snapshot.
- **Correction latency:** from finding/incident to repaired revision/ACK.

A report can achieve **100% post-backfill source completeness** while still recording **SLA violation = 1**. Deleting historical breaches corrupts monitoring data and obscures root causes.

### 15.6. Scenario F — Quarantine E15 Added, Yet Consumer Still Misses "One Order"

This is a **contract** question, not merely SQL:

1. Confirm E15 is in the source manifest with quality reason `BAD_CURRENCY`.
2. Verify the quarantine projection contains E15 at the right source revision.
3. Verify the accepted view intentionally excludes E15 per approved rules.
4. If consumers must account for **all 16 IDs**, provide a **route-status manifest** instead of only accepted 14.
5. If consumers need 16 values for monetary settlement, ask the owner to **fix currency truth**, rather than assuming E15 is valid VND.
6. Clearly report partial-release exclusions and correction/ACK timelines per policy.
7. Verify retention of raw source evidence to avoid losing auditability.

---

## 16. Post-Incident Monitoring and Improvement

### 16.1. Dashboards Must Show Source, Pipeline, and Quality Simultaneously

| Group | Metric | Expected fixture post-repair |
| --- | --- | --- |
| **Coverage** | Expected logical IDs | **16** |
| **Route coverage** | Accepted + quarantine IDs | **14 + 2 = 16** |
| **Missing IDs** | Expected minus routed | **0** |
| **Unexpected IDs** | Routed minus expected | **0** |
| **Multiplicity** | Duplicate logical IDs across current routes | **0** |
| **Revision/content** | Stale/mismatched rows | **0** |
| **Value conservation** | Source normalized VND = accepted + quarantine VND | **13.6m = 11.5m + 2.1m** |
| **Source-quality** | Required invalid source IDs | **2 (E06, E15)** |
| **Timeliness** | Original late events | **1 (E10)** |
| **Rule execution** | Expected source event×rule verdicts | **112** |
| **Source DQ** | PASS / FAIL / UNKNOWN / N/A | **108 / 3 / 0 / 1** |
| **Plan execution** | Controlled repair actions | **8** |
| **Publication** | State | **PARTIAL_PENDING_APPROVAL** |
| **Consumer ACK** | Corrected revision acknowledgements | **Per consumer; never assume received** |

Never let `post_repair_missing=0` replace `quality_invalid=2` or `late=1`. A dashboard showing "0 DQ errors" once invalid rows are routed into quarantine is incorrect; distinguish **active accepted errors**, **source violations**, and **quarantine backlog**.

### 16.2. Multi-Stage Verification to Prevent Recurrence

After cutover, monitor across stages:

- **Immediately post-cutover:** exact ID/revision parity, source manifest, quality gate, and consumer readback.
- **After source CDC catch-up:** prove no new events were dropped or duplicated due to replay/lag.
- **Across reporting cutoffs:** ensure no dashboard/billing group was misbuilt by late events.
- **Across consumer processing cycles:** confirm corrections/retractions are consumed idempotently.
- **Across a full business SLA cycle:** verify source completeness, drift, quarantine, and reference freshness alerts do not recur.

Do not enforce fixed intervals across all systems; cadence depends on RPO/RTO, consumer batch schedules, and data contracts.

### 16.3. SLOs and Alerts for Prevention

| SLO / metric | Signal and action |
| --- | --- |
| `source_to_target_coverage` | Below threshold / hard mismatch ⇒ HOLD and investigate missing manifest/offset. |
| `duplicate_delivery_rate` | Spikes after retry storm ⇒ verify idempotency/dedup. |
| `stale_revision_count` | Current state lags canonical ⇒ block version downgrades. |
| `unexpected_key_count` | >0 in critical scope ⇒ quarantine contamination / RCA. |
| `quarantine_reconciliation_rate` | Missing invalid source IDs ⇒ block publish even if accepted counts match. |
| `event_time_to_available_latency` | Exceeds deadline ⇒ preserve breach and consumer impact. |
| `repair_plan_conflict_rate` | Spikes ⇒ stale plan or concurrent writers. |
| `backfill_chunk_lag` | Rising ⇒ throttle load, apply backpressure, verify checkpoints. |
| `rule_execution_coverage` | Missing rule ⇒ HOLD; do not conclude quality PASS. |
| `consumer_correction_ack_lag` | Un-ACKed ⇒ do not close incident downstream. |

Alert on **exact integer counts and source evidence** before evaluating rounded percentage thresholds. Never turn `quarantine_count` into a high-cardinality label containing source IDs or PII.

### 16.4. Postmortem Must Include Root Causes and Prevention Actions

An RCA for the fixture can separate:

- **Ingestion root cause:** why E02/E12 failed to transport; which offset/cursor/checkpoint broke?
- **Transform/versioning root cause:** why E03/E10 stayed at revision 1 despite final source v2?
- **Dedup root cause:** why retries E04/E13 were written as current rows?
- **Data routing root cause:** why E15 was not written to quarantine?
- **Contamination root cause:** where E99 came from and how it bypassed the manifest gate?
- **Observability root cause:** why monitoring checked only counts/total amounts without exact-set assertions?
- **Consumer contract root cause:** who ingested the bad version, and where correction notifications went?

Prevention actions can include pre-publish source manifest gates, idempotent sink keys, exact revision comparisons, rule execution coverage checks, quarantine parity, chaos tests for retries, and canary/rollback drills. **Never close a postmortem with "backfill complete" without fixing the underlying cause of recurrence.**

---

## 17. Golden Tests and Mutation Tests Before Automation

### 17.1. Golden Cases for the Fixture

| Test | Data / condition | Expected |
| --- | --- | --- |
| G01 | Source snapshot E01–E16. | **16 unique source IDs**. |
| G02 | 4 tenant/window scopes. | 4 IDs per scope. |
| G03 | Manifest amounts. | 1.0m; 2.6m; 4.2m; 5.8m VND. |
| G04 | Total source normalized amount. | **13.6m VND**. |
| G05 | E03/E10 source revision 2. | Two source records at revision 2. |
| G06 | E06 missing customer. | Required FAIL, FK N/A, quarantine. |
| G07 | E15 currency XXX. | Currency FAIL, quarantine. |
| G08 | E10 received 09:22, event 09:00. | 22 minutes total, 12 minutes past SLA. |
| G09 | Source routing. | 14 accepted / 2 quarantine. |
| G10 | Expected accepted amount. | **11.5m VND**. |
| G11 | Expected quarantine amount. | **2.1m VND**. |
| G12 | Before accepted unique expected. | **12 expected valid IDs**. |
| G13 | Before physical accepted. | **15 deliveries**. |
| G14 | Before distinct accepted IDs. | **13**, including E99. |
| G15 | Before accepted raw amount. | **12.649m VND**. |
| G16 | Before quarantine. | 1 row E06, 600k VND. |
| G17 | Missing accepted. | E02, E12. |
| G18 | Stale amount/revision. | E03, E10. |
| G19 | Duplicate physical. | E04, E13 each twice. |
| G20 | Unexpected accepted. | E99, 999k VND. |
| G21 | Missing quarantine. | E15. |
| G22 | Plan action count. | **8**. |
| G23 | Plan action distribution. | Insert 2, Replace 2, Retry 2, Extra 1, Quarantine 1. |
| G24 | Plan actions per scope. | W1/A: 3, W1/B: 0, W2/A: 2, W2/B: 3. |
| G25 | After accepted rows. | **14**, no duplicate business keys. |
| G26 | After accepted amount. | **11.5m VND**. |
| G27 | After quarantine. | 2 rows, **2.1m VND**. |
| G28 | After exact source ID-set diff. | 0 missing / 0 unexpected. |
| G29 | After revision/content mismatch. | 0 rows. |
| G30 | After cross-route duplicate. | 0 IDs in both routes. |
| G31 | Source full rule observations. | **112**. |
| G32 | Source PASS/FAIL/UNKNOWN/N/A. | **108/3/0/1**. |
| G33 | Hard source quality findings. | **2** (E06/E15). |
| G34 | Soft SLA finding. | **1** (E10). |
| G35 | Source all-rule clean events. | **13**. |
| G36 | Pipeline reconciled. | Yes, yet **PARTIAL_PENDING_APPROVAL**. |
| G37 | Source manifest missing partition. | HOLD; target counts do not certify. |
| G38 | One missing expected rule verdict. | HOLD_RULE_EXECUTION. |
| G39 | Non-final ledger reference. | UNKNOWN, not PASS. |
| G40 | Same action retry, identical payload. | Idempotent no-op after comparison. |
| G41 | Same action key, different payload. | CONFLICT/HOLD. |
| G42 | Source updated revision 3 mid-plan. | Revision fence prevents downgrade. |
| G43 | Crash after partial writes. | No premature checkpoint/RECONCILED. |
| G44 | Consumer already received E99. | Correction/retraction and ACK required. |
| G45 | E10 backfilled after SLA. | Original timeliness FAIL retained. |
| G46 | Source E15 currency unknown. | No unauthorized FX conversion. |
| G47 | Unexpected ID + missing ID offset counts. | Exact set diff still detects. |
| G48 | Wrong tenant ID with same event ID. | Composite key/tenant scope check fails. |
| G49 | Quarantine reason stale. | Exact reason/version parity fails. |
| G50 | Raw replay duplicates after cutover. | Current projection stays unique. |

**G01–G36** have quantitative oracles from the fixture, SQL, and Java. **G37–G50** describe fault-injection/integration scenarios to implement in an organization's test environment; this lesson does not claim to have actually executed them or hold production privileges.

### 17.2. Mutation Tests That Must Make Checks FAIL

1. Drop E02 and add E99 so physical count stays close to expected.
2. Compare only `SUM(amount)`, skipping source ID/revision parity.
3. Use `COUNT(DISTINCT)` to "hide" duplicate physical deliveries without RCA.
4. Push E15 into accepted to satisfy source counts instead of quarantining.
5. Change source E06 `customer_id` to A01 without business owner approval.
6. Update E03 revision 1→2 while leaving amount at 250k.
7. Update E10 amount 900k→1,000k while marking it on-time.
8. Apply v2 update onto current source v3 without fencing.
9. Replay the same `INSERT_MISSING` action twice without a unique key.
10. `ON CONFLICT DO NOTHING` even when the same key has different content.
11. Remove unexpected E99 from *snapshot audit* instead of only excluding it from current projection.
12. Derive the source manifest from the very target being verified.
13. Use `LEFT JOIN` and `COUNT(*)` placeholder rows as source counts.
14. Sum amounts across different currencies/units after source currency is invalid.
15. Skip effective-time/tenant lookup when checking source FK.
16. Treat missing ledger truth as source accuracy PASS.
17. Drop E10's soft FAIL from quality reporting because accepted 14 is clean.
18. Compute clean-record rate as `PASS observations / 112`.
19. Treat `RECONCILED` as equivalent to `PASS_FULL`.
20. Change the currency whitelist rule without updating the policy version.
21. Recompute expected action count from post-cutover target and discard the original plan.
22. Skip consumer correction ACK because DB readback looks clean.
23. Use DB rollback to assume downstream Kafka/APIs rolled back.
24. Drop transaction/plan preconditions while another worker writes to the target.

---

## 18. Practical Exercises

Work through the exercises using the single-session PostgreSQL fixture (`dq_source_orders`, `dq_source_manifest`, `dq_source_classified`, `dq_delivery_before`, `dq_quarantine_before`, `dq_repair_plan`, `dq_delivery_after`, `dq_quarantine_after`, `dq_full_source_verdicts`) and Java `BackfillIncidentReconciliation`. Fault-simulation exercises should use **shadow CTEs or new test snapshots**, leaving the original baseline intact so results compare cleanly against initial expectations.

1. **Concept:** distinguish backfilling pipeline errors from correcting errors in source truth.
2. **Blast radius:** list at least six dimensions to scope when confirming a DQ incident.
3. **Grain:** what is the difference between a physical delivery, logical event, source revision, and event–rule verdict?
4. **Manifest:** why must `expected_count` be independent of current target counts?
5. **Set parity:** why does having equal total ID counts not prove there are no missing or extra IDs?
6. **Snapshot:** how must a new source revision arriving mid-backfill be handled?
7. **Temporal:** distinguish event time, received time, assessment time, and publish time.
8. **SLA:** E10 occurred at 09:00 and arrived at 09:22; how many minutes past the deadline is it?
9. **Source population:** count expected IDs by window and tenant.
10. **Source value:** compute total normalized VND across the 16 source events.
11. **Currency:** why is summing source VND only valid when the normalized amount has authority?
12. **Quality:** on which dimension did E06 fail, and why must it be quarantined?
13. **Quality:** on which dimension did E15 fail, and why must you not arbitrarily coerce it to VND?
14. **Completeness:** does having 14 accepted + 2 quarantine post-repair mean all 16 source records have good quality?
15. **Identity:** why do source revision 2 records E03/E10 not increase logical source counts?
16. **Before missing:** identify the two missing expected accepted IDs.
17. **Before stale:** identify the two stale values/revisions and their deltas.
18. **Before retry:** what are the two physical duplicate groups?
19. **Before unexpected:** is E99 in the source manifest? What should happen to its evidence?
20. **Before quarantine:** which expected invalid event lacks a quarantine row?
21. **Before raw count:** how many physical rows are in accepted?
22. **Before distinct count:** how many distinct event IDs are in accepted, and how many are source-valid?
23. **Before raw amount:** compute the pre-repair physical sum in accepted.
24. **Before quarantine:** how many rows and what amount are in quarantine?
25. **Repair plan:** list the five action types.
26. **Repair plan:** what is the total number of actions in the fixture?
27. **Plan by scope:** how many actions are in W1/A, W1/B, W2/A, and W2/B?
28. **Plan precondition:** why must the same plan not be reused after the target changes `source_revision`?
29. **Idempotency:** when retrying the same action with the same payload, what should be returned?
30. **Conflicting retry:** what happens with the same action key but a different payload?
31. **Dry run:** what metadata fields must an approved plan artifact contain?
32. **Canary:** selecting W1/A, what are the expected accepted IDs and sum after canary?
33. **Staging:** why not mutate `dq_delivery_before` directly in the example?
34. **Duplicate cleanup:** why retain `raw retry` evidence even though the current projection drops extras?
35. **Unexpected ID:** should E99 be wiped from all audit logs?
36. **After accepted:** how many rows, distinct IDs, and total VND are in accepted?
37. **After quarantine:** how many rows, distinct IDs, and total VND are in quarantine?
38. **Count conservation:** prove `16 = 14 + 2` via exact ID sets.
39. **Value conservation:** prove `13.6m = 11.5m + 2.1m VND` via authoritative normalized amounts.
40. **Cross-route uniqueness:** which query detects an ID present in both accepted and quarantine?
41. **Revision check:** how do you catch matching amounts where `source_revision` is still stale?
42. **Quarantine check:** how do you catch matching IDs whose `reason_code` differs from `source_quality_reason`?
43. **Rule catalog:** name the seven rules across the six quality dimensions.
44. **FK applicability:** what `CUSTOMER_FK` verdict does E06 receive, and why?
45. **Rule observations:** across 16 events × 7 rules, how many verdicts are produced?
46. **Rule outcomes:** compute PASS/FAIL/UNKNOWN/N/A and eligible counts from source.
47. **Distinct affected:** which three source events have at least one FAIL rule?
48. **Hard quality:** how many hard source-quality findings exist, and on which two IDs?
49. **All-rule clean:** how many source records have zero FAIL/UNKNOWN across all rules?
50. **Rule pass share:** compute `108/111`; why is this not the accepted-source rate?
51. **Partial publish:** why does a `RECONCILED` pipeline not automatically mean `PASS_FULL`?
52. **Excluded manifest:** what information about E06/E15 does a consumer accepting the 14 accepted records need?
53. **Consumer ACK:** if E99 had already been published, is backfilling the DB enough?
54. **Rollback:** once corrections were sent to an API, does SQL rollback automatically retract them?
55. **Race:** v3 arrives while a v2 plan is being applied; what precondition/fencing is needed?
56. **Privacy:** why not embed customer PII into source refs or metric labels?
57. **Java:** which counts, keys, amounts, and revisions does the Java program reconcile?
58. **Fault injection:** simulate dropping one verdict from the rule ledger; how do you block publish?
59. **Prevention:** propose three controls to prevent recurring E02/E12 drops, E04/E13 retries, and missing E15 quarantine.
60. **Capstone design:** design a backfill workflow for 20 million events/day across multiple tenants, handling late CDC corrections, hard DQ rules, an independent source manifest, staged cutover, rollback, bounded resource budgets, idempotent actions, per-rule evidence, consumer retractions, and approval gates. Specify which actions can be automated and which require business-owner confirmation.

### Quick Answers and Reconciliation Numbers

**Source snapshot:** 16 logical IDs across four scopes, **4 IDs** per scope. Manifest amounts: W1/A **1,000,000**, W1/B **2,600,000**, W2/A **4,200,000**, W2/B **5,800,000 VND**. Total normalized source **13,600,000 VND**. **E03/E10** at source revision 2; all remaining records at revision 1. `amount_vnd` is an assumed authoritative normalized value, **not** an arbitrary sum across currencies.

**Source quality:** E06 missing customer ID ⇒ `MISSING_CUSTOMER` quarantine **600,000 VND**. E15 currency `XXX` ⇒ `BAD_CURRENCY` quarantine **1,500,000 VND**. E10 late: event 09:00, received 09:22, **22 minutes** delay, exceeding the 10-minute SLA by **12 minutes**. **14 source-valid / 11,500,000 VND**, **2 source-invalid / 2,100,000 VND**.

**Before repair:**

| Discrepancy | IDs | Actions | Explanation |
| --- | --- | ---: | --- |
| Missing accepted | E02, E12 | **2** | Source-valid yet absent from target. |
| Stale | E03, E10 | **2** | Amount 250k→300k; 900k→1,000k, revision 1→2. |
| Retry duplicates | E04, E13 | **2** | Two physical deliveries per logical key. |
| Unexpected accepted | E99 | **1** | Outside source manifest, amount 999k. |
| Missing quarantine | E15 | **1** | Source-invalid yet absent from quarantine. |
| **Total** | | **8** | Does not alter source truth for E06/E15. |

Pre-repair accepted: **15 physical rows / 13 distinct IDs / 12 distinct expected accepted IDs / 12,649,000 VND**; quarantine: **1 ID E06 / 600,000 VND**. Plan actions by scope: W1/A **3**, W1/B **0**, W2/A **2**, W2/B **3**.

**After repair:** accepted **14 logical rows / 14 unique IDs / 11,500,000 VND**; quarantine **2 rows / 2 unique IDs / 2,100,000 VND**. Exact source IDs classified cleanly as **16 = 14 + 2**, normalized source sum **13,600,000 = 11,500,000 + 2,100,000 VND**. Missing, unexpected, stale, current duplicates, and cross-route duplicates are all **0**.

**By scope after repair:**

| Scope | Accepted | Accepted amount | Quarantine |
| --- | ---: | ---: | --- |
| W1/A | **4** | 1,000,000 VND | 0 |
| W1/B | **3** | 2,000,000 VND | 1 (E06) |
| W2/A | **4** | 4,200,000 VND | 0 |
| W2/B | **3** | 4,300,000 VND | 1 (E15) |

**Source DQ rule ledger:** **16×7 = 112 verdicts** comprising **108 PASS, 3 FAIL, 0 UNKNOWN, 1 N/A** (FK on E06); eligible **111**; hard findings **2** (E06/E15), soft timeliness **1** (E10), distinct affected **3**. `108/111 ≈ 97.30%` is strictly the rule-observation verified PASS share. **13/16** source events have zero FAIL/UNKNOWN across all seven rules; do not confuse with the 14 source-valid events under the **hard-rule routing contract**.

**Post-backfill gate:** Pipeline **RECONCILED**, while source still holds two quarantine records and one timeliness breach. For partial publish, status is **PARTIAL_PENDING_APPROVAL**, excluded IDs **E06/E15**, late ID **E10**, and consumer ACKs are not assumed complete. If the contract forbids partial releases, HOLD/BLOCK pending owner decision.

**Conservation and operations:** Independent manifest + exact key diff; compare source revision/content, accepted+quarantine route conservation, per-rule execution coverage, immutable action plan with preconditions, idempotent sinks, fencing, staged cutover, rollback/retraction, audit, and consumer ACK. Never erase source violations or SLA history after pipeline repair.

## Key Takeaways

**Post-incident backfilling is an evidence-backed recovery process, not "re-running the job until counts match".** Start by scoping the incident and locking an **independent source snapshot/manifest**, separate pipeline bugs from source errors, and build a **dry-run action plan** with scope, preconditions, idempotency, and rollback. Execute in controlled staging/chunks, verify **exact ID set + source revision + content + quarantine reason + counts/amounts at the right grain** before cutover; preserve all original findings, source timestamps, and consumer impacts. A pipeline can be **RECONCILED** while still carrying **source-quality FAILs or SLA breaches**, so never mark it `PASS_FULL` automatically. **DATA_QUALITY** operational excellence is trustworthy only when recovery pairs with **approval gates, audit trails, post-cutover monitoring, and root-cause fixes so incidents do not repeat**.
