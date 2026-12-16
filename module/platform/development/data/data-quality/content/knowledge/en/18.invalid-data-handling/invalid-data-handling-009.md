# Data Backfill and Post-Repair Reconciliation

## Lesson Objectives

In the **DATA_QUALITY** module, invalid data does not finish its lifecycle when it is detected, quarantined, or fixed at the source. For users to trust reports and pipelines, the system must also **backfill missing records or repair misloaded data**, verify **idempotency**, and **reconcile after remediation** against an independent source of proof.

An `INSERT` or `UPDATE` query returning success does not prove the target dataset is right: records may still be missing, events may be duplicated, tenants misassigned, totals skewed, newer versions skipped, or someone else's fix overwritten. Proper backfill manages **scope, source of truth, versions, effective time, permissions, before/after evidence, and recovery paths**.

This lesson belongs to the **Invalid Data Handling** chapter, covering **"Data Backfill and Post-Repair Reconciliation."** It ties into data profiling, quality rules and metrics, anomaly detection, error record handling, pipeline monitoring, and hands-on **PostgreSQL/Java 17+**. Backfill must preserve **completeness, validity, accuracy, consistency, uniqueness, and timeliness**, rather than simply inflating row counts.

After this lesson, learners can:

1. Distinguish **backfill, replay, reprocessing, repair, migration, compensating event,** and **reconciliation**.
2. Define remediation scope by partition, tenant, business key, source snapshot, source version, and timestamp.
3. Design a **preflight → dry-run → approval → apply → reconcile → release/rollback** workflow with risk controls.
4. Insert missing records and update wrong fields conditionally, avoiding overwriting newer data or duplicating on retry.
5. Reconcile **counts, key sets, field-level values, monetary sums by unit, references, quarantine, and lineage**.
6. Compute metrics from a PostgreSQL dataset of **12 source orders**, **10 pre-fix target orders**, and **12 matched orders post-fix**.
7. Use Java 17 to validate evidence and enforce an independent quality gate separate from SQL execution status.
8. Manage access control, audit trails, SLAs, replay, rollback, and consumer notifications once data has been corrected.

---

## 1. What Problem Does Backfill Solve?

**Backfill** is the process of loading historical data or missing/wrong subsets into a target dataset under **a defined plan**. Data may need backfilling when:

- A pipeline skipped partitions during a job failure.
- Late events arrived after consumers already pulled reports.
- Mapping dropped required fields or used the wrong currency unit.
- Missing reference data caused valid records to enter quarantine.
- A new quality rule suite surfaced historical records requiring fixes.
- A bad deployment corrupted values across a time window.
- Downstream materializations lost or duplicated rows on retries.

**Backfill does not mean writing all old data back into the target.** Only **approved scope** should be touched, selecting the right source versions while protecting incoming live writes.

### 1.1. Related Yet Distinct Operations

| Term | Meaning | Caution |
| --- | --- | --- |
| **Backfill** | Load missing history or fix target against a pinned source. | Pin scope, snapshot, expected manifest, and reconciliation method. |
| **Replay** | Re-emit events/operations from a provenance-preserving log. | Events must be idempotent; may contain ordered updates/deletes. |
| **Reprocessing** | Rerun transformations over stored data. | Updated code or references can produce different results. |
| **Repair** | Fix records/datasets violating constraints. | Never alter raw evidence to hide root errors. |
| **Migration** | Move schemas/platforms/formats per plan. | May involve backfill plus compatibility and cutover gates. |
| **Compensating event** | Append an adjusting event reversing/offsetting impact in append-only systems. | Do not simply delete financial history. |
| **Reconciliation** | Independent comparison between target output and source figures/evidence. | Align period, grain, keys, versions, and units. |

For example, if an order was dropped due to queue lag, replaying from an event log can serve as backfill. Yet if the source already updated the customer on that order, you must apply the **newer version** per contract; blindly replaying an older event would cause **regression** at the target.

### 1.2. "Fixed" and "Verified" Are Two Separate States

A workflow should separate:

1. `DETECTED`: defective or missing dataset is identified.
2. `QUARANTINED`: failing records held with reason codes.
3. `REPAIR_PLANNED`: source, scope, impact, and owner defined.
4. `APPROVED`: remediation plan formally approved.
5. `APPLIED`: technical write operations completed.
6. `RECONCILING`: comparing contents against expected snapshot.
7. `RECONCILED`: mandatory invariants satisfied on the aligned snapshot.
8. `PUBLISHED`: consumers cleared to read the new version.
9. `REOPENED` or `ROLLED_BACK`: post-check failed and requires rework.

**APPLIED does not mean RECONCILED; RECONCILED does not automatically mean PUBLISHED.** Data may match row counts yet fail quality gates on foreign keys, security policies, or consumer SLAs.

## 2. Pin Contracts and Proof Before Editing

A backfill plan should capture:

| Info group | Example | Why it matters |
| --- | --- | --- |
| `incident_id / reason` | `INC-DQ-241`, mapping bug | Links remediation to incident and root cause. |
| `run_id / idempotency_key` | `BF-20261209-001` | Prevents re-applying a batch on retry. |
| `dataset / owner` | `orders_curated`, order data team | Who may write and sign off? |
| `scope` | Dec 09, tenants A/B, VND | Avoid editing whole tables for one bad partition. |
| `business_grain` | `(tenant_id, order_id)` | Deduplicate and reconcile the exact entity. |
| `source_snapshot_id` | `src-20261209-v1` | Frozen source of truth. |
| `source_manifest` | 6 orders A, 6 orders B | Independent expected-count proof. |
| `source_version / offset` | Per-order version | Blocks overwriting newer state. |
| `source_as_of` | Known source cutoff time | Prevents lookahead/corrupt historical replay. |
| `target_snapshot_before` | Pre-fix target image | Supports diffing and rollback. |
| `business_time / ingestion_time` | Order date / receipt time | Separates late arrivals from business cutoffs. |
| `fields_allowed_to_update` | `customer_id`, `amount_vnd` | Limits out-of-scope edits. |
| `quality_policy_version` | `dq-orders-v3` | Reproduces rules and thresholds. |
| `authorization / approval_ref` | Owner and consumer sign-off | Prevents unauthorized edits on critical data. |
| `reconciliation_contract` | Counts + keys + field diffs + sums | Defines "success" via evidence. |
| `rollback_or_compensation` | Snapshot/undo/compensating record | Recovers if the fix itself turns out wrong. |

**Never use the broken target itself to establish expected counts.** If target is missing two orders and the manifest comes from target's `COUNT(*)`, the system falsely "verifies" 10 as complete.

### 2.1. Grain Must Be Confirmed First

An order can appear at multiple layers:

- Raw CDC: multiple **INSERT/UPDATE/DELETE** events for the same `order_id`.
- Staging: multiple retries sharing an `event_id`.
- Curated current-state: one active row per `(tenant_id, order_id)`.
- Fact history: multiple valid versions by effective date.

Our practice uses **current-state orders**: one row per `(tenant_id, order_id)`, rather than calling `COUNT(*)` on raw CDC the number of orders.

If production uses an SCD Type 2 history table, backfill must preserve **non-overlapping effective intervals** instead of upserting by `order_id` and wiping historical versions.

### 2.2. Choosing the Right Source of Truth

The source used for backfill must provide:

1. Provenance: source system, snapshot ID, owner, and freeze timestamp.
2. Key and partition rules: every record falls within scope.
3. Valid versions/sequences so older records never overwrite newer ones.
4. Expected manifest and verifiable checksums.
5. Compatibility across schemas, currencies, UOMs, timezones, and references.
6. Usage/retention rights, PII rules, and sensitive data controls.
7. Reproducibility: rerunning against the same snapshot yields identical content.

If source records contradict each other or references remain unverified, **HOLD** to gather proof. Backfill must never launder questionable source data into truth by writing it to target tables.

## 3. Preflight: Identifying Scope and Risk Zones

A safe backfill starts with a **dry-run**:

- Count **MISSING_TARGET**: present in source, absent in target.
- Count **FIELD_MISMATCH**: matching key with differing values per contract.
- Count **ALREADY_MATCHED**: already right, skip touching.
- Count **TARGET_NEWER**: target holds a newer source version than the snapshot—**must not overwrite**.
- Count **EXTRA_TARGET**: present in target yet absent in the source snapshot; may sit out of scope, be a tombstone, or be a stray row.
- Count **UNKNOWN_EVIDENCE**: missing source version, currency, reference, or unable to compare reliably.

### 3.1. Distinguishing Data Drift from Operational Mistakes

| Condition | Initial conclusion | Decision |
| --- | --- | --- |
| Source has key K, target lacks it | Missing target within frozen source scope. | Propose INSERT if evidence suffices. |
| Source/target share K, different amounts | Need authoritative value and version check. | Conditional UPDATE once owner approves. |
| Target has **higher** version than source | Regression risk. | HOLD/BLOCK stale update. |
| Same key across different tenants | Not the same entity by default. | BLOCK cross-tenant overwrite. |
| Target has key absent from source | Do not automatically DELETE. | Investigate scope, tombstones, and retention rules. |
| Equal counts, one ID missing and one extra | **Fails key reconciliation**. | Compare key sets, not just COUNT. |
| Equal counts/keys, different amounts | **Fails field/amount reconciliation**. | Reconcile business values. |
| Equal total amount, offsetting row errors | **Fails record-level equality**. | Compare key + field; totals alone miss errors. |
| Missing manifest or unfrozen source | Expected unknown. | HOLD; never substitute target counts. |
| NULL field at source may reflect masking | Insufficient proof to overwrite. | Verify provenance and NULL semantics. |

In DATA_QUALITY, **quarantine** is a risk-control mechanism rather than a trash bin: preserve invalid records, reason codes, timestamps, and sources for investigation. Never "fix" values automatically simply because they breach a threshold.

### 3.2. Post-Backfill Invariants

Example batch conditions:

\[
K_{\mathrm{target}}=K_{\mathrm{source}},
\]

\[
\forall k,\ \operatorname{fields}_{\mathrm{target}}(k)
=\operatorname{fields}_{\mathrm{source}}(k)
\quad\text{across approved fields},
\]

\[
\operatorname{count}_{\mathrm{target},g}
=\operatorname{count}_{\mathrm{manifest},g},
\]

\[
\operatorname{amount}_{\mathrm{target},g}
=\operatorname{amount}_{\mathrm{manifest},g},
\]

where \(g\) denotes the specified tenant/currency/partition. Furthermore:

- Zero unauthorized `EXTRA_TARGET` rows added outside scope.
- Zero duplicate business keys created.
- Zero broken foreign keys or identity mappings.
- Zero unresolved critical errors inside the publishable set.
- Zero `TARGET_NEWER` records overwritten.
- Replaying the same `run_id` changes nothing on the second pass.
- Any remaining variance carries an **approved exception** rather than being hidden from metrics.

## 4. Standard Workflow: Preflight → Apply → Reconcile → Release

~~~mermaid
flowchart TD
    A["Incident + scope + owner"] --> B["Freeze source snapshot / manifest / version"]
    B --> C["Profile source, target, reference"]
    C --> D{"Preflight gate"}
    D -->|PASS| E["Dry-run: missing, mismatch, newer, extra"]
    D -->|HOLD/BLOCK| Q["Quarantine / gather more evidence"]
    E --> F["Approve plan and remediation window"]
    F --> G["Transactional conditional upsert"]
    G --> H["Write audit / preserve before snapshot"]
    H --> I["Key + row + count + sum + FK reconciliation"]
    I --> J{"Post-repair gate"}
    J -->|PASS| K["Publish corrected versioned snapshot"]
    J -->|FAIL| L["Stop publish / rollback or compensate"]
    L --> E
    Q --> C
    K --> M["Monitor late arrivals, downstream impact, SLA"]
~~~

**Design point:** fixes must be **strictly scoped**, replay-safe, and never labeled "healthy" until independent reconciliation queries pass.

### 4.1. Why Must Backfill Be Transactional and Idempotent?

Backfills can restart after network blips, timeouts, scheduler expirations, or operator reruns. Running unguarded `INSERT`s duplicates rows on retry. Running `UPDATE` across every record churns `updated_at` and CDC feeds even for unchanged rows.

A standard strategy:

1. Lock or isolate the target slice inside a transaction appropriate to table size and DB engine.
2. Compute the **delta** against the pinned source snapshot.
3. Verify target holds no newer version.
4. Use `ON CONFLICT`/merge keyed strictly at exact grain.
5. `UPDATE` only when fields actually differ and source is no older.
6. Write audit in the same transaction (or transactional outbox).
7. Reconcile post-commit against an aligned snapshot.
8. Publish only after post-check gates PASS.

**Idempotency** means retrying identical inputs/versions introduces no extra business mutations—**not that every run produces right data**. Bad source inputs or buggy rules can still fail "very idempotently."

### 4.2. Changing History Must Not Destroy Event Streams

In append-only stores, fixing a published transaction usually requires a **correction record** or **offsetting entry** instead of silently deleting/overwriting raw rows. Even on editable current-state tables, retain:

- Before and after snapshots.
- `source_event_id`, `source_version`, and approver.
- Exact list of actually modified keys.
- Input/output hashes or checksums where feasible.
- `run_id` and which systems consumed the prior version.

Our exercise uses a **current-state target table** permitting `UPSERT`, not an immutable accounting ledger.

## 5. PostgreSQL Example: 12 Source Orders, 10 Pre-Fix Target Orders

All numbers, tenants, and orders below are **educational synthetic fixtures**. Run the PostgreSQL blocks **sequentially within one session** since they use temporary tables. No network access or external packages are needed.

### 5.1. Target Outcome to Prove

The source of truth holds **12 orders** (tenant A: 6, tenant B: 6), totaling **7,800,000 VND**.

Pre-fix target holds **10 orders**:

- **O011, O012 are completely missing** in tenant B.
- **O003** in tenant A shows `900,000` instead of `300,000`.
- **O005** in tenant A lacks `customer_id`.
- **O008** in tenant B shows `820,000` instead of `800,000`.
- **The remaining 7 orders** match across every reconciled field.

Initial target totals **6,120,000 VND**—a variance of **−1,680,000 VND** against source. After a valid backfill batch, the goal is **12 orders, 12 matched keys, 12 matched rows, total 7,800,000 VND**, and zero extra keys.

### 5.2. Creating the Immutable Source Snapshot Fixture

~~~sql
CREATE TEMP TABLE source_orders (
    source_snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    order_date date NOT NULL,
    customer_id text NOT NULL,
    amount_vnd numeric(18,0) NOT NULL
        CHECK (amount_vnd > 0),
    source_version integer NOT NULL
        CHECK (source_version > 0),
    PRIMARY KEY (source_snapshot_id, tenant_id, order_id)
);

INSERT INTO source_orders (
    source_snapshot_id, tenant_id, order_id, order_date,
    customer_id, amount_vnd, source_version
)
SELECT
    'src-20261209-v1',
    CASE WHEN n <= 6 THEN 'A' ELSE 'B' END,
    'O' || LPAD(n::text, 3, '0'),
    DATE '2026-12-09',
    'C' || LPAD(n::text, 3, '0'),
    n * 100000::numeric,
    1
FROM GENERATE_SERIES(1, 12) AS x(n);

SELECT
    tenant_id,
    COUNT(*) AS source_rows,
    SUM(amount_vnd) AS source_amount_vnd
FROM source_orders
WHERE source_snapshot_id = 'src-20261209-v1'
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

Expected: **A = 6 orders / 2,100,000 VND**, **B = 6 orders / 5,700,000 VND**.

**In production, the source table must be read from a frozen/immutable snapshot or proper transaction isolation**, never treating a live mutable table receiving continuous writes as a static "source of truth."

### 5.3. Independent Source-Confirmed Manifest

~~~sql
CREATE TEMP TABLE source_manifests (
    source_snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    expected_orders integer NOT NULL
        CHECK (expected_orders >= 0),
    expected_amount_vnd numeric(18,0) NOT NULL
        CHECK (expected_amount_vnd >= 0),
    finalized_at timestamptz NOT NULL,
    PRIMARY KEY (source_snapshot_id, tenant_id)
);

INSERT INTO source_manifests VALUES
    ('src-20261209-v1','A',6,2100000,
     TIMESTAMPTZ '2026-12-10 08:00+07'),
    ('src-20261209-v1','B',6,5700000,
     TIMESTAMPTZ '2026-12-10 08:00+07');

-- Verify source snapshot before using it to repair target.
WITH src AS (
    SELECT
        source_snapshot_id, tenant_id,
        COUNT(*) AS actual_orders,
        SUM(amount_vnd) AS actual_amount_vnd
    FROM source_orders
    GROUP BY source_snapshot_id, tenant_id
)
SELECT
    m.tenant_id,
    m.expected_orders,
    COALESCE(s.actual_orders, 0) AS source_orders,
    m.expected_amount_vnd,
    COALESCE(s.actual_amount_vnd, 0)
        AS source_amount_vnd,
    CASE
        WHEN m.finalized_at
             > TIMESTAMPTZ '2026-12-10 09:00+07'
            THEN 'MANIFEST_NOT_FINAL'
        WHEN COALESCE(s.actual_orders, 0) <> m.expected_orders
          OR COALESCE(s.actual_amount_vnd, 0)
                <> m.expected_amount_vnd
            THEN 'SOURCE_NOT_RECONCILED'
        ELSE 'SOURCE_READY_FOR_BACKFILL'
    END AS source_gate
FROM source_manifests m
LEFT JOIN src s
  ON s.source_snapshot_id = m.source_snapshot_id
 AND s.tenant_id = m.tenant_id
WHERE m.source_snapshot_id = 'src-20261209-v1'
ORDER BY m.tenant_id;
~~~

Both tenants must return `SOURCE_READY_FOR_BACKFILL`. **Never start repairs if the source snapshot fails manifest reconciliation.** Production checks must also cover **tenants present in source yet missing from the manifest**, currencies, schemas, ACLs, transaction-type breakdowns, and signed/approved manifests.

### 5.4. Creating the Defective Initial Target with Two Error Patterns

~~~sql
CREATE TEMP TABLE target_orders (
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    order_date date NOT NULL,
    customer_id text,
    amount_vnd numeric(18,0),
    source_version integer NOT NULL,
    updated_at timestamptz NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);

INSERT INTO target_orders (
    tenant_id, order_id, order_date, customer_id,
    amount_vnd, source_version, updated_at
)
SELECT
    CASE WHEN n <= 6 THEN 'A' ELSE 'B' END,
    'O' || LPAD(n::text, 3, '0'),
    DATE '2026-12-09',
    CASE WHEN n = 5 THEN NULL
         ELSE 'C' || LPAD(n::text, 3, '0') END,
    CASE
        WHEN n = 3 THEN 900000::numeric
        WHEN n = 8 THEN 820000::numeric
        ELSE n * 100000::numeric
    END,
    1,
    TIMESTAMPTZ '2026-12-10 07:45+07'
FROM GENERATE_SERIES(1, 10) AS x(n);

SELECT
    tenant_id,
    COUNT(*) AS target_rows,
    SUM(amount_vnd) AS target_amount_vnd,
    COUNT(*) FILTER (WHERE customer_id IS NULL)
        AS missing_customer_ids
FROM target_orders
GROUP BY tenant_id
ORDER BY tenant_id;
~~~

Before backfill:

| Tenant | Source count | Target count | Source amount | Target amount | Target − source |
| --- | ---: | ---: | ---: | ---: | ---: |
| **A** | 6 | 6 | 2,100,000 | **2,700,000** | **+600,000** |
| **B** | 6 | 4 | 5,700,000 | **3,420,000** | **−2,280,000** |
| **Total** | **12** | **10** | **7,800,000** | **6,120,000** | **−1,680,000** |

Tenant A exceeds source, while tenant B falls short. Looking only at the −1,680,000 VND total hides **errors pulling in opposite directions**. That is why reconciliation must run **by tenant/currency/partition** and at the **per-key** level.

### 5.5. View Classifying Differences by Business Key

~~~sql
CREATE TEMP VIEW reconciliation_checks AS
SELECT
    s.source_snapshot_id,
    s.tenant_id,
    s.order_id,
    s.order_date AS expected_order_date,
    s.customer_id AS expected_customer_id,
    s.amount_vnd AS expected_amount_vnd,
    s.source_version AS expected_source_version,
    t.order_date AS actual_order_date,
    t.customer_id AS actual_customer_id,
    t.amount_vnd AS actual_amount_vnd,
    t.source_version AS actual_source_version,
    CASE
        WHEN t.order_id IS NULL
            THEN 'MISSING_TARGET'
        WHEN t.source_version > s.source_version
            THEN 'TARGET_NEWER'
        WHEN t.order_date IS DISTINCT FROM s.order_date
          OR t.customer_id IS DISTINCT FROM s.customer_id
          OR t.amount_vnd IS DISTINCT FROM s.amount_vnd
          OR t.source_version IS DISTINCT FROM s.source_version
            THEN 'FIELD_MISMATCH'
        ELSE 'MATCHED'
    END AS reconciliation_status
FROM source_orders s
LEFT JOIN target_orders t
  ON t.tenant_id = s.tenant_id
 AND t.order_id = s.order_id
WHERE s.source_snapshot_id = 'src-20261209-v1';
~~~

Comparisons use `IS DISTINCT FROM` because it **distinguishes NULL from non-null values**. With standard `<>`, `NULL <> 'C005'` evaluates to **UNKNOWN**, causing O005's defect to be missed if written as `WHERE t.customer_id <> s.customer_id`.

~~~sql
SELECT
    reconciliation_status,
    COUNT(*) AS source_orders
FROM reconciliation_checks
GROUP BY reconciliation_status
ORDER BY reconciliation_status;

SELECT
    tenant_id, order_id,
    expected_customer_id, actual_customer_id,
    expected_amount_vnd, actual_amount_vnd,
    reconciliation_status
FROM reconciliation_checks
WHERE reconciliation_status <> 'MATCHED'
ORDER BY tenant_id, order_id;
~~~

Before repair, exact output is:

| Status | Orders | IDs |
| --- | ---: | --- |
| **MATCHED** | **7** | O001, O002, O004, O006, O007, O009, O010 |
| **FIELD_MISMATCH** | **3** | O003, O005, O008 |
| **MISSING_TARGET** | **2** | O011, O012 |
| **TARGET_NEWER** | **0** | None |

**Never use `INNER JOIN` for reconciliation** when checking for missing targets. An inner join keeps only the 10 existing keys and **makes O011/O012 vanish**, giving a false impression of completeness.

### 5.6. Finding Extra Keys via an Independent Anti-Join

Because the view starts from source, it **cannot catch target-only rows**. Check separately:

~~~sql
SELECT
    t.tenant_id, t.order_id,
    t.customer_id, t.amount_vnd, t.source_version
FROM target_orders t
LEFT JOIN source_orders s
  ON s.source_snapshot_id = 'src-20261209-v1'
 AND s.tenant_id = t.tenant_id
 AND s.order_id = t.order_id
WHERE s.order_id IS NULL
  AND t.order_date = DATE '2026-12-09'
  AND t.tenant_id IN ('A','B')
ORDER BY t.tenant_id, t.order_id;
~~~

The fixture returns **0 rows**. In real systems, **`EXTRA_TARGET` is not automatically data to delete**: it may belong to a newer source snapshot, another batch, a retracted event, or a downstream-specific record. Confirm scope and delete/tombstone policies before touching it; never run `DELETE` solely because an anti-join returns rows.

## 6. Planning Remediation, Writing Audit, and Conditional Loading

### 6.1. Edit Only After Knowing the Exact Delta

A dry-run plan should state:

- `INSERT` for O011, O012.
- `UPDATE` for O003, O005, O008.
- `NOOP` for the 7 matching records.
- `HOLD` for any record where target is newer than source or conflicts outside scope.

**Expected** operation count is **5**: **2 INSERT + 3 UPDATE**. Do not rewrite already-correct records just to make counts look like 12.

### 6.2. Batch Plan / Audit Table

~~~sql
CREATE TEMP TABLE backfill_actions (
    run_id text NOT NULL,
    source_snapshot_id text NOT NULL,
    tenant_id text NOT NULL,
    order_id text NOT NULL,
    action_kind text NOT NULL
        CHECK (action_kind IN ('INSERT','UPDATE')),
    expected_order_date date NOT NULL,
    expected_customer_id text NOT NULL,
    expected_amount_vnd numeric(18,0) NOT NULL,
    expected_source_version integer NOT NULL,
    before_customer_id text,
    before_amount_vnd numeric(18,0),
    planned_at timestamptz NOT NULL,
    PRIMARY KEY (run_id, tenant_id, order_id)
);

-- Keep a before-image table matching the view structure for comparison.
CREATE TEMP TABLE pre_reconciliation AS
SELECT *
FROM reconciliation_checks
WHERE FALSE;
~~~

**The `backfill_actions` table here is an action plan holding before/after evidence, not a DB WAL or transaction log.** Production requires `executed_status`, actual rows mutated, approval, checksums, actor, `committed_at`, and outbox events so "APPLIED" is never claimed from planning alone.

### 6.3. Locking Transaction with Overwrite Guards

This is an **illustrative fixture transaction**. Never apply whole-table locking verbatim on multi-terabyte production warehouses: use partition/row-level locks, optimistic version predicates, CDC controls, and proper transaction logs.

~~~sql
BEGIN;

-- In a small fixture, lock target to block concurrent writers
-- while capturing before-image and applying deltas.
LOCK TABLE target_orders IN SHARE ROW EXCLUSIVE MODE;

-- Save initial reconciliation snapshot once; replay keeps original before.
INSERT INTO pre_reconciliation
SELECT *
FROM reconciliation_checks
WHERE NOT EXISTS (
    SELECT 1 FROM pre_reconciliation
);

-- Safety gate: forbid loading if source mismatches manifest
-- or target already holds a newer version than the snapshot.
DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM source_manifests m
        LEFT JOIN (
            SELECT
                source_snapshot_id, tenant_id,
                COUNT(*) AS observed_count,
                SUM(amount_vnd) AS observed_amount
            FROM source_orders
            GROUP BY source_snapshot_id, tenant_id
        ) s
          ON s.source_snapshot_id = m.source_snapshot_id
         AND s.tenant_id = m.tenant_id
        WHERE m.source_snapshot_id = 'src-20261209-v1'
          AND (
              m.finalized_at > TIMESTAMPTZ '2026-12-10 09:00+07'
              OR COALESCE(s.observed_count, 0) <> m.expected_orders
              OR COALESCE(s.observed_amount, 0)
                    <> m.expected_amount_vnd
          )
    ) OR EXISTS (
        SELECT 1
        FROM reconciliation_checks
        WHERE reconciliation_status = 'TARGET_NEWER'
    ) THEN
        RAISE EXCEPTION 'BACKFILL_PREFLIGHT_FAILED';
    END IF;
END $$;

-- Build delta plan from before-image, persisted deterministically by run_id.
INSERT INTO backfill_actions (
    run_id, source_snapshot_id, tenant_id, order_id,
    action_kind, expected_order_date,
    expected_customer_id, expected_amount_vnd,
    expected_source_version, before_customer_id,
    before_amount_vnd, planned_at
)
SELECT
    'BF-20261209-001',
    p.source_snapshot_id,
    p.tenant_id,
    p.order_id,
    CASE
        WHEN p.reconciliation_status = 'MISSING_TARGET'
            THEN 'INSERT'
        ELSE 'UPDATE'
    END,
    p.expected_order_date,
    p.expected_customer_id,
    p.expected_amount_vnd,
    p.expected_source_version,
    p.actual_customer_id,
    p.actual_amount_vnd,
    TIMESTAMPTZ '2026-12-10 09:00+07'
FROM pre_reconciliation p
WHERE p.reconciliation_status IN (
    'MISSING_TARGET','FIELD_MISMATCH'
)
ON CONFLICT (run_id, tenant_id, order_id) DO NOTHING;

-- Conditional write: mutate only when content genuinely differs.
INSERT INTO target_orders (
    tenant_id, order_id, order_date, customer_id,
    amount_vnd, source_version, updated_at
)
SELECT
    a.tenant_id,
    a.order_id,
    a.expected_order_date,
    a.expected_customer_id,
    a.expected_amount_vnd,
    a.expected_source_version,
    TIMESTAMPTZ '2026-12-10 09:00+07'
FROM backfill_actions a
WHERE a.run_id = 'BF-20261209-001'
ON CONFLICT (tenant_id, order_id)
DO UPDATE SET
    order_date = EXCLUDED.order_date,
    customer_id = EXCLUDED.customer_id,
    amount_vnd = EXCLUDED.amount_vnd,
    source_version = EXCLUDED.source_version,
    updated_at = EXCLUDED.updated_at
WHERE target_orders.source_version
        <= EXCLUDED.source_version
  AND (
      target_orders.order_date
          IS DISTINCT FROM EXCLUDED.order_date
      OR target_orders.customer_id
          IS DISTINCT FROM EXCLUDED.customer_id
      OR target_orders.amount_vnd
          IS DISTINCT FROM EXCLUDED.amount_vnd
      OR target_orders.source_version
          IS DISTINCT FROM EXCLUDED.source_version
  );

COMMIT;
~~~

**Key technical mechanics:**

- `PRIMARY KEY (tenant_id,order_id)` prevents duplicate business keys in current-state target.
- `ON CONFLICT ... DO UPDATE` handles missing INSERTs and mismatched UPDATEs in one statement.
- `WHERE target_orders.source_version <= EXCLUDED.source_version` blocks older snapshots from overwriting newer target state.
- The `IS DISTINCT FROM` guard skips redundant UPDATEs, keeping `updated_at` steady on retries and preventing noisy CDC churn.
- `pre_reconciliation` captures the initial diff; replaying in the same session leaves the original before-image intact.
- `backfill_actions` keys actions by `(run_id,tenant_id,order_id)`.
- `LOCK TABLE` gives the demo a consistent read/write boundary; **it does not replace write authorization, isolation levels, and contention controls in production**.
- `COMMIT` only means writes persisted; run post-checks before publishing.

**Known limitation:** the snippet uses the same source snapshot across runs. If the source snapshot changes, mint a **new `run_id`/policy** and revalidate instead of reusing an old `run_id` on altered contents. In production, manifest checks must validate **all expected tenants/partitions, checksums, permissions, schemas, and source immutability** rather than just two predefined tenants.

### 6.4. Checking Planned Action Counts

~~~sql
SELECT
    action_kind,
    COUNT(*) AS planned_actions
FROM backfill_actions
WHERE run_id = 'BF-20261209-001'
GROUP BY action_kind
ORDER BY action_kind;
~~~

Result:

| Action | Keys |
| --- | ---: |
| **INSERT** | **2** |
| **UPDATE** | **3** |
| **Total** | **5** |

In the isolated fixture, all five actions commit cleanly. **In production, never equate planned action counts with committed updates** under concurrency, policy precedence, or conflicts: capture `RETURNING`/row counts/outbox inside the transaction and verify actual state afterward.

### 6.5. Testing Idempotent Replay

Rerun **only the transaction block from section 6.3** in the same session **without recreating fixture DDL**:

- Action-plan PK prevents duplicate plan records.
- `target_orders` already matches expected, so `WHERE ... IS DISTINCT FROM` triggers zero UPDATEs.
- Target row count remains **12**, total amount remains **7,800,000 VND**.
- `updated_at` does not advance on retry.
- `backfill_actions` still contains exactly **5** rows under the same `run_id`.

Verify before/after retry:

~~~sql
SELECT
    COUNT(*) AS target_orders,
    SUM(amount_vnd) AS target_total_vnd,
    COUNT(*) FILTER (
        WHERE updated_at =
              TIMESTAMPTZ '2026-12-10 09:00+07'
    ) AS rows_touched_by_demo_backfill
FROM target_orders;
~~~

After repair and after retry, `rows_touched_by_demo_backfill=5` in the fixture: two inserted rows and three updated rows. **However, identical timestamps are unreliable as production audits.** Rely on `run_id`/outbox and commit logs to prove exact batch actions.

## 7. Post-Repair Reconciliation: Go Beyond `COUNT(*)`

### 7.1. Comparing Before/After Per Business Key

~~~sql
SELECT
    phase,
    reconciliation_status,
    COUNT(*) AS source_keys
FROM (
    SELECT
        'BEFORE'::text AS phase,
        reconciliation_status
    FROM pre_reconciliation

    UNION ALL

    SELECT
        'AFTER'::text AS phase,
        reconciliation_status
    FROM reconciliation_checks
) x
GROUP BY phase, reconciliation_status
ORDER BY phase, reconciliation_status;
~~~

Output:

| Phase | MATCHED | FIELD_MISMATCH | MISSING_TARGET | TARGET_NEWER |
| --- | ---: | ---: | ---: | ---: |
| **BEFORE** | **7** | **3** | **2** | **0** |
| **AFTER** | **12** | **0** | **0** | **0** |

At AFTER, confirm **12/12 source keys** match target across `order_date`, `customer_id`, `amount_vnd`, and `source_version`.

**Warning:** `12/12` against the source sample does not prove source snapshot completeness. You still need a **source vs. independent manifest** gate plus target-only key checks; if the source missed a partition, comparing two incomplete tables yields a false "match."

### 7.2. Comparing Counts and Amounts Per Tenant

~~~sql
WITH expected AS (
    SELECT
        tenant_id,
        COUNT(*) AS expected_orders,
        SUM(amount_vnd) AS expected_amount_vnd
    FROM source_orders
    WHERE source_snapshot_id = 'src-20261209-v1'
    GROUP BY tenant_id
),
actual AS (
    SELECT
        tenant_id,
        COUNT(*) AS actual_orders,
        SUM(amount_vnd) AS actual_amount_vnd
    FROM target_orders
    WHERE order_date = DATE '2026-12-09'
      AND tenant_id IN ('A','B')
    GROUP BY tenant_id
)
SELECT
    m.tenant_id,
    m.expected_orders,
    COALESCE(a.actual_orders, 0) AS actual_orders,
    COALESCE(a.actual_orders, 0) - m.expected_orders
        AS count_delta,
    m.expected_amount_vnd,
    COALESCE(a.actual_amount_vnd, 0) AS actual_amount_vnd,
    COALESCE(a.actual_amount_vnd, 0) - m.expected_amount_vnd
        AS amount_delta_vnd
FROM expected m
LEFT JOIN actual a USING (tenant_id)
ORDER BY m.tenant_id;
~~~

After repair:

| Tenant | Expected | Actual | Count delta | Expected amount | Actual amount | Amount delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **A** | 6 | 6 | **0** | 2,100,000 | 2,100,000 | **0** |
| **B** | 6 | 6 | **0** | 5,700,000 | 5,700,000 | **0** |
| **Total** | **12** | **12** | **0** | **7,800,000** | **7,800,000** | **0** |

**Never add VND and USD directly** in real reports. With multiple currencies or units of measure, group by `currency/unit`, converting only with an approved exchange-rate policy and valuation timestamp.

### 7.3. Complete Three-Level Check

A post-check gate needs three independent layers:

**Level 1 – Manifest/source:** source snapshot is complete per manifest.

**Level 2 – Key/row:** zero missing keys, zero target-only keys, key fields match, no version regressions.

**Level 3 – Aggregate/downstream:** counts, sums, uniqueness, FKs, source-to-target accepted/quarantined parity, group totals, and zero downstream join fanout.

Final gate query for the fixture:

~~~sql
WITH source_summary AS (
    SELECT
        COUNT(*) AS expected_keys,
        SUM(amount_vnd) AS expected_amount
    FROM source_orders
    WHERE source_snapshot_id = 'src-20261209-v1'
),
target_summary AS (
    SELECT
        COUNT(*) AS actual_keys,
        SUM(amount_vnd) AS actual_amount
    FROM target_orders
    WHERE order_date = DATE '2026-12-09'
      AND tenant_id IN ('A','B')
),
row_diffs AS (
    SELECT
        COUNT(*) FILTER (
            WHERE reconciliation_status <> 'MATCHED'
        ) AS not_matched
    FROM reconciliation_checks
),
extra_keys AS (
    SELECT COUNT(*) AS unexpected
    FROM target_orders t
    WHERE t.order_date = DATE '2026-12-09'
      AND t.tenant_id IN ('A','B')
      AND NOT EXISTS (
          SELECT 1
          FROM source_orders s
          WHERE s.source_snapshot_id = 'src-20261209-v1'
            AND s.tenant_id = t.tenant_id
            AND s.order_id = t.order_id
      )
)
SELECT
    s.expected_keys, t.actual_keys,
    s.expected_amount, t.actual_amount,
    d.not_matched, x.unexpected,
    CASE
        WHEN s.expected_keys = t.actual_keys
         AND s.expected_amount = t.actual_amount
         AND d.not_matched = 0
         AND x.unexpected = 0
            THEN 'RECONCILED'
        ELSE 'NOT_RECONCILED'
    END AS repair_gate
FROM source_summary s
CROSS JOIN target_summary t
CROSS JOIN row_diffs d
CROSS JOIN extra_keys x;
~~~

Returns **RECONCILED** on the fixture. To be production-ready, you must also verify independent manifests, full partition coverage, other critical rules, versions, and downstream reconciliation. Never turn one minimal check into an unconditional publish license.

### 7.4. Field-Level Reconciliation Beats Totals

Suppose one order is overstated by 100,000 VND and another understated by 100,000 VND: **the total still matches**, yet two records are wrong. Likewise, if target has 12 rows—missing O011 while adding an extra O999—**row count matches**, yet one key is lost.

Enforce layered invariants:

1. **Key set equality:** source keys = target keys in scope.
2. **Row values equality:** compare each critical field using `IS DISTINCT FROM`.
3. **Aggregate equality:** counts and totals per currency/tenant/date.
4. **Reference integrity:** valid customer/order/product references by namespace and temporal interval.
5. **Grain and uniqueness:** zero duplicate event/order keys.
6. **Timeliness:** did the backfill land before consumer deadlines?
7. **Lineage:** every record traces to source snapshot, run ID, and verification outcome.

### 7.5. Counting Multiple Findings on One Order

A single order may miss `customer_id` **and** have an amount mismatch. Counting raw violations yields more findings than broken keys.

Store findings as:

`(run_id, tenant_id, order_id, rule_code, observed_value, expected_value, severity, evidence_ref)`

and compute:

- `finding_occurrences = COUNT(*)`.
- `affected_business_keys = COUNT(DISTINCT (tenant_id, order_id))` or an equivalent composite key expression.
- `failed_partition_count` by scope/partition.
- `unresolved_count` excluding issues already remediated **with post-check evidence**.

Never add violation counts across rules and call the sum "number of bad records."

## 8. Source Version and Concurrent Updates

### 8.1. Why Are Source Version Guards Mandatory?

Suppose O008 in target was already updated by live traffic to `source_version=2` with a fresher value, yet the backfill batch runs from a version-1 snapshot. Without version checks, the repair job would **overwrite newer fixes**, degrading data quality.

Core rule:

\[
\operatorname{allow\_update}
\implies v_{\mathrm{source}}\ge v_{\mathrm{target}}
\]

paired with **same namespace/tenant**, provenance, and actual field differences. Versions must carry **clear semantics and ordering**: `version=2` from two different sources are not directly comparable. Production typically relies on source sequences, event offsets, or compare-and-swap on target revision.

### 8.2. Is a Single Newer Target Row Enough to Stop the Batch?

Depends on policy:

- For **strictly atomic batches**, any `TARGET_NEWER` puts the whole batch into HOLD/BLOCK pending investigation.
- Where **partial backfill is allowed**, newer keys may be skipped with explicit logging, **reconciling the remaining scope** rather than declaring the whole partition synced.
- If the source has newer edits, mint a **new source snapshot version** and a fresh backfill plan.

Never delete newer rows or decrement `source_version` just to force plan counts to match.

### 8.3. Write Contention in Production

Full-table locks like the demo fail under high throughput. Real options include:

- Partition/key-range transactions with narrow locks.
- Optimistic concurrency `WHERE current_revision=read_revision`.
- Bounded batch sizes, circuit breakers, and per-chunk rollback.
- Watermarked CDC pause/replay/cutover.
- Conditional insert/update by unique key and source ordering.
- Durable run ledger with per-chunk status and checkpoints.
- Transactional outbox/commit log to audit applied mutations.
- Post-checks on aligned snapshots rather than comparing source at T1 against a moving target at T2.

**Never treat wall-clock `updated_at` timestamps as authoritative versions** when clocks can skew or multiple writers contend.

## 9. Handling Late Arrivals, CDC, and Final State

### 9.1. Late Arrival Is Not Always Bad Data

An event occurring on Dec 09 that arrives on Dec 11 may be **business-valid**, merely failing timeliness. If consumers already published Dec 10's snapshot, backfill must:

1. Route the event to its exact **business_date/partition**.
2. Apply reference data and business rules **effective at event time**.
3. Record `ingested_at` and `backfill_applied_at` to track latency.
4. Publish a **corrected versioned snapshot** instead of silently mutating past reports.
5. Preserve the historical SLA breach record even after data becomes complete.

**Recovering completeness does not erase past timeliness violations.**

### 9.2. CDC Streams Can Contain UPDATEs, DELETEs, and Retries

If the source emits:

~~~text
offset=100  order=O011  operation=INSERT  version=1
offset=101  order=O011  operation=UPDATE  version=2
offset=102  order=O011  operation=DELETE  version=3
~~~

Then **replaying only offset=100** today resurrects a deleted order if ordering is ignored. Current-state backfill must materialize **the exact source state at the selected snapshot**, including tombstones and superseded events.

Never treat every event sharing `order_id` as a retry; `UPDATE` is a valid state transition. If two events share the same event ID yet hold differing payloads, raise a conflict instead of running `SELECT DISTINCT` arbitrarily.

### 9.3. Backfilling Append-Only Ledgers

For financial/audit records, evaluate **reversing and compensating entries** per domain design rather than UPDATE/DELETE on already-recorded raw entries. Adjusted current-balance snapshots can be built from compensating events, provided original chains, supporting documents, approvers, and explainable deltas stay intact.

## 10. Java 17+: Reconciliation Gate Independent of Committed SQL

This Java program uses only standard libraries and `BigDecimal` to verify:

- **Exact key-set parity** between source and target per tenant.
- Zero duplicate composite keys in either set.
- Zero overwrites of newer target versions.
- Matching `order_date`, `customer_id`, `amount_vnd`, and `source_version`.
- Counts and sums globally and per tenant.
- **PASS** only when zero missing/extra/mismatched records and zero inconsistencies remain.
- Returns **BLOCK/HOLD** with reasons without mutating data itself.

Inputs represent **frozen source and target snapshots**; Java does not query live changing tables or build manifests from target.

~~~java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class BackfillReconciliationGate {
    enum Status {
        MATCHED, MISSING_TARGET, FIELD_MISMATCH,
        TARGET_NEWER, EXTRA_TARGET
    }

    enum Gate { PASS, HOLD, BLOCK }

    record Key(String tenant, String orderId) {}

    record Order(
        String tenant,
        String orderId,
        LocalDate orderDate,
        String customerId,
        BigDecimal amountVnd,
        long sourceVersion
    ) {
        Key key() { return new Key(tenant, orderId); }
    }

    record Finding(Key key, Status status, String reason) {}

    record Report(
        Gate gate,
        int expectedCount,
        int actualCount,
        BigDecimal expectedAmountVnd,
        BigDecimal actualAmountVnd,
        List<Finding> findings,
        String reason
    ) {}

    static Map<Key, Order> index(List<Order> orders) {
        Map<Key, Order> indexed = new HashMap<>();
        for (Order o : orders) {
            if (o == null || o.tenant() == null
                    || o.tenant().isBlank()
                    || o.orderId() == null || o.orderId().isBlank()
                    || o.orderDate() == null
                    || o.amountVnd() == null
                    || o.sourceVersion() <= 0
                    || indexed.putIfAbsent(o.key(), o) != null) {
                throw new IllegalArgumentException(
                    "INVALID_ORDER_OR_DUPLICATE_BUSINESS_KEY"
                );
            }
        }
        return indexed;
    }

    static BigDecimal sumByTenant(
        Map<Key, Order> orders, String tenant
    ) {
        BigDecimal result = BigDecimal.ZERO;
        for (Order o : orders.values()) {
            if (o.tenant().equals(tenant)) {
                result = result.add(o.amountVnd());
            }
        }
        return result;
    }

    static BigDecimal sumAll(Map<Key, Order> orders) {
        BigDecimal result = BigDecimal.ZERO;
        for (Order o : orders.values()) {
            result = result.add(o.amountVnd());
        }
        return result;
    }

    static Report reconcile(
        List<Order> source, List<Order> target,
        Map<String, Integer> manifestCounts,
        Map<String, BigDecimal> manifestAmounts
    ) {
        if (source == null || target == null
                || manifestCounts == null || manifestAmounts == null
                || manifestCounts.isEmpty()) {
            return new Report(
                Gate.HOLD, 0, 0, null, null,
                List.of(), "MISSING_AUTHORITATIVE_EVIDENCE"
            );
        }

        Map<Key, Order> s;
        Map<Key, Order> t;
        try {
            s = index(source);
            t = index(target);
        } catch (IllegalArgumentException ex) {
            return new Report(
                Gate.BLOCK, source.size(), target.size(),
                null, null, List.of(), ex.getMessage()
            );
        }

        Set<String> tenants = new HashSet<>();
        for (Key k : s.keySet()) tenants.add(k.tenant());
        for (Key k : t.keySet()) tenants.add(k.tenant());

        // Manifest must list the exact authorized tenant scope.
        if (!tenants.equals(manifestCounts.keySet())
                || !tenants.equals(manifestAmounts.keySet())) {
            return new Report(
                Gate.HOLD, s.size(), t.size(),
                sumAll(s), sumAll(t),
                List.of(), "MANIFEST_SCOPE_MISMATCH"
            );
        }

        for (String tenant : tenants) {
            int expectedInSource = 0;
            for (Key k : s.keySet()) {
                if (k.tenant().equals(tenant)) expectedInSource++;
            }

            Integer declaredCount = manifestCounts.get(tenant);
            BigDecimal declaredAmount = manifestAmounts.get(tenant);
            if (declaredCount == null || declaredCount < 0
                    || declaredAmount == null
                    || declaredCount != expectedInSource
                    || declaredAmount.compareTo(
                        sumByTenant(s, tenant)
                    ) != 0) {
                return new Report(
                    Gate.HOLD, s.size(), t.size(),
                    sumAll(s), sumAll(t),
                    List.of(), "SOURCE_NOT_RECONCILED_TO_MANIFEST"
                );
            }
        }

        List<Finding> findings = new ArrayList<>();
        boolean newer = false;
        boolean mismatch = false;

        for (Order expected : s.values()) {
            Order actual = t.get(expected.key());
            if (actual == null) {
                mismatch = true;
                findings.add(new Finding(
                    expected.key(), Status.MISSING_TARGET,
                    "ORDER_MISSING_FROM_TARGET"
                ));
            } else if (actual.sourceVersion()
                    > expected.sourceVersion()) {
                newer = true;
                findings.add(new Finding(
                    expected.key(), Status.TARGET_NEWER,
                    "DO_NOT_OVERWRITE_NEWER_TARGET"
                ));
            } else if (!Objects.equals(
                    expected.orderDate(), actual.orderDate())
                    || !Objects.equals(
                        expected.customerId(), actual.customerId())
                    || expected.amountVnd().compareTo(
                        actual.amountVnd()) != 0
                    || expected.sourceVersion()
                        != actual.sourceVersion()) {
                mismatch = true;
                findings.add(new Finding(
                    expected.key(), Status.FIELD_MISMATCH,
                    "KEY_MATCHES_BUT_VALUES_DIFFER"
                ));
            } else {
                findings.add(new Finding(
                    expected.key(), Status.MATCHED, "VALUES_MATCH"
                ));
            }
        }

        for (Key key : t.keySet()) {
            if (!s.containsKey(key)) {
                mismatch = true;
                findings.add(new Finding(
                    key, Status.EXTRA_TARGET,
                    "TARGET_ONLY_KEY_NEEDS_INVESTIGATION"
                ));
            }
        }

        BigDecimal sourceAmount = sumAll(s);
        BigDecimal targetAmount = sumAll(t);
        Gate gate = newer ? Gate.HOLD
            : mismatch
              || s.size() != t.size()
              || sourceAmount.compareTo(targetAmount) != 0
                ? Gate.BLOCK : Gate.PASS;

        return new Report(
            gate, s.size(), t.size(),
            sourceAmount, targetAmount,
            List.copyOf(findings),
            gate == Gate.PASS
                ? "RECONCILED_WITH_SOURCE_AND_MANIFEST"
                : "RECONCILIATION_NOT_PASSED"
        );
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.parse("2026-12-09");
        List<Order> src = new ArrayList<>();
        List<Order> before = new ArrayList<>();

        for (int n = 1; n <= 12; n++) {
            String tenant = n <= 6 ? "A" : "B";
            String id = "O%03d".formatted(n);
            String customer = "C%03d".formatted(n);
            BigDecimal money = BigDecimal.valueOf(n * 100000L);

            src.add(new Order(
                tenant, id, day, customer, money, 1
            ));

            if (n <= 10) {
                before.add(new Order(
                    tenant, id, day,
                    n == 5 ? null : customer,
                    n == 3 ? new BigDecimal("900000")
                      : n == 8 ? new BigDecimal("820000")
                      : money,
                    1
                ));
            }
        }

        Map<String, Integer> counts =
            Map.of("A", 6, "B", 6);
        Map<String, BigDecimal> amounts =
            Map.of(
                "A", new BigDecimal("2100000"),
                "B", new BigDecimal("5700000")
            );

        Report prior = reconcile(src, before, counts, amounts);
        System.out.println(
            "BEFORE: " + prior.gate() + ", "
            + prior.actualCount() + " rows, "
            + prior.actualAmountVnd() + " VND"
        );
        // BEFORE: BLOCK, 10 rows, 6120000 VND

        Report after = reconcile(src, src, counts, amounts);
        System.out.println(
            "AFTER: " + after.gate() + ", "
            + after.actualCount() + " rows, "
            + after.actualAmountVnd() + " VND"
        );
        // AFTER: PASS, 12 rows, 7800000 VND
    }
}
~~~

### 10.1. What Does This Sample Java Code Not Replace?

- `reconcile(src,src)` illustrates **target state after proper remediation**; it does not write to any database.
- `manifestCounts/manifestAmounts` must come from an independent verification source, never derived from `src` in production.
- Java checks only the two passed tenants and omits `manifest_finalized_at`, source snapshot ID, and ACL validation.
- No currency conversion, discount, refund, timezone, customer/product registry FK, or tombstone logic is present.
- `Map<Key,Order>` can consume heavy memory on huge sources; production should reconcile by partition or streaming.
- A **PASS gate in Java** certifies sample invariants, **not** timely consumer delivery of the corrected snapshot.
- Never auto-edit `TARGET_NEWER` records; investigate source vs. target versions.
- No per-run audit ledger is persisted to DB; orchestration must log runs and guard execution.

## 11. Quarantine, Correction Versions, and Approved Exceptions

Not every defect resolves via `UPDATE`.

| Issue type | Status | Permitted action |
| --- | --- | --- |
| Missing in target, source pinned | `MISSING_TARGET` | Conditional INSERT, then reconcile. |
| ETL value error, source authoritative | `FIELD_MISMATCH` | Versioned UPDATE of approved fields. |
| Target holds higher version | `TARGET_NEWER` | HOLD, investigate; never overwrite. |
| Source mismatches manifest | `SOURCE_NOT_RECONCILED` | HOLD/BLOCK batch; fix source/reference first. |
| Customer code absent from registry | `INVALID_REFERENCE` | Quarantine, supply proof/registry, replay. |
| Same key, two conflicting payloads | `CONFLICTING_EVENT` | HOLD, determine right version/offset. |
| Target-only key | `EXTRA_TARGET` | Investigate tombstone/ownership; do not auto-DELETE. |
| Approved business exception | `APPROVED_EXCEPTION` | Record ID, scope, expiry, and owner; still report count. |
| Backfill wrote yet post-check failed | `APPLIED_NOT_RECONCILED` | Block publish, roll back/compensate per plan. |

**Quarantined records must never disappear invisibly from metrics.** When consumers permit partial publishing, report full counts for **expected, accepted, held, blocked, quarantined, and pending replay** under the same partition and run version.

An approved exception does not mean "data is right." It means **the organization acknowledges and accepts the risk within an approved scope**. Recheck upon expiry; never let old exceptions renew silently.

### 11.1. Privacy and Traceability

- Restrict `customer_id` and sensitive fields to authorized roles.
- Surface **record references**, checksums, reason codes, and masked values in broad metrics/dashboards.
- Enforce ACLs and retention policies on raw/quarantine stores.
- Separate human approvers from executing service accounts when segregation of duties applies.
- Never dump full PII into metric labels, uncontrolled logs, or chat alerts.
- When backfill alters identity/access history, audit downstream permissions and accidental entity merges.

## 12. Protecting Consumers When Historical Data Changes

A `RECONCILED` batch can affect:

- Published daily dashboards.
- Snapshots/feature stores feeding models.
- Revenue/tax/financial reconciliation reports.
- CDC sinks, warehouse marts, search indices, and caches.
- Downstream systems relying on canonical IDs or foreign keys.
- Previously emitted SLAs and alerts.

### 12.1. Never Silently Rewrite Finalized Reports

A safe publishing process:

1. Attach `corrected_snapshot_version`, e.g., `orders-20261209-r2`.
2. Expose `effective_business_date` and `published_at` separately.
3. Highlight **which partitions/tenants changed** along with before/after counts and amounts.
4. Distinguish **restated** metrics from values originally reported at cutoff time.
5. Require downstream acknowledgment or automatically invalidate caches per contract.
6. Where consumers cannot retroactively reload, define explicit adjusting entries.
7. Preserve incident history and notify dependent apps/contracts.
8. Never erase records of the **initial timeliness violation** just because data was later backfilled.

### 12.2. Rollback vs. Compensating Correction

**Transaction rollback** works only before commit. Once committed and propagated to consumers, `ROLLBACK` alone is insufficient.

Depending on system design:

- Restore a prior snapshot and rebuild downstream cleanly.
- Emit versioned correction/tombstone events.
- Record compensating transactions when the domain requires immutability.
- Publish a new manifest and rerun reconciliation across every consumer.
- Open an incident if bad data altered permissions or business actions.

**Never blindly reverse with an inverse UPDATE** if newer valid transactions arrived afterward; check source versions and event streams first.

## 13. Monitoring Backfill and Post-Checks

### 13.1. Metrics to Persist

| Metric | Grain / definition |
| --- | --- |
| `backfill_run_count` | Run ID and source snapshot. |
| `planned_insert_keys` | Source keys missing from target. |
| `planned_update_keys` | Keys with permitted field mismatches. |
| `committed_insert_count` | INSERTs **actually committed**, not just planned. |
| `committed_update_count` | UPDATEs **actually committed**. |
| `skipped_newer_count` | Keys where target held newer version than source. |
| `source_manifest_coverage` | Received source / finalized source expectation. |
| `source_target_key_match_rate` | Matched source keys / total source keys within scope. |
| `field_mismatch_count` | Keys with at least one mismatched field. |
| `extra_target_count` | Target-only keys requiring investigation. |
| `amount_delta_by_currency` | Target total − expected source total. |
| `quarantine_pending_count` | Held records awaiting resolution. |
| `reconciliation_gate` | PASS/HOLD/BLOCK and reason. |
| `replay_idempotency_failures` | Retries causing unauthorized extra business effects. |
| `rollback_count` | Rollbacks or compensations triggered. |
| `backfill_lag` | Duration from occurrence/detection to repair and verification. |
| `consumer_restated_partition_count` | Number of report partitions restated. |
| `manifest_policy_version` | Approved source, rule, and replay config versions. |

**Never take an unweighted average of success rates across unevenly sized tenants.** Sum numerators and denominators when groups are disjoint under identical definitions, and keep dedicated metrics for high-risk tenants.

### 13.2. Post-Repair Alert Format

~~~text
DATA_QUALITY / BACKFILL_RECONCILIATION
dataset=orders_curated
run_id=BF-20261209-001
source_snapshot_id=src-20261209-v1
business_date=2026-12-09
scope_tenants=A,B
before_target_count=10
source_manifest_expected_count=12
planned_inserts=2
planned_updates=3
after_target_count=12
source_target_matched_keys=12
field_mismatch_count=0
missing_target_count=0
extra_target_count=0
expected_amount_vnd=7800000
actual_amount_vnd=7800000
amount_delta_vnd=0
reconciliation_status=RECONCILED
publish_status=PENDING_CONSUMER_GATE
next_action=publish_versioned_corrected_snapshot_if_all_gates_pass
~~~

This notice reflects **hypothetical fixture results**. In production, never infer `committed_insert_count=2` and `committed_update_count=3` from `backfill_actions` alone: rely on execution/transaction logs. `RECONCILED` proves **final state** matches chosen invariants, not which operation mutated which individual row.

### 13.3. Post-Publish Monitoring

Backfill does not end the moment SQL returns PASS. Continue:

- Comparing downstream reports/systems against the newly published snapshot.
- Watching for duplicated facts caused by joins or CDC replay.
- Detecting recurrence of the same mapping bug in newer periods.
- Measuring when consumers actually ingest the corrected snapshot.
- Verifying IDs/references as data flows into subsequent transforms.
- Keeping a post-release observation window and reopen/rollback readiness.
- Persisting run state and checkpoints in durable storage.

## 14. Common Design Pitfalls

| Pitfall | Consequence | Remedy |
| --- | --- | --- |
| Using target count as expected count | Missing data goes undetected. | Independent manifest from source. |
| Replaying all events blindly | Duplicates rows or overwrites newer versions. | Idempotency keys and source ordering/versions. |
| Checking row count only | Missing and extra keys cancel out. | Reconcile key sets and field values. |
| Checking total money only | Offsetting errors hide row bugs. | Reconcile per key and group totals. |
| Using `INNER JOIN` for diffs | Drops missing target keys completely. | Bidirectional `LEFT JOIN`/anti-joins. |
| Comparing nullable fields with `<>` | Misses mismatches involving NULL. | Use `IS DISTINCT FROM`. |
| Running updates before dry-run | Unknown blast radius/rollback path. | Approve scope and action plan first. |
| Overwriting newer target versions | Data regression. | Version predicates / CAS. |
| Deduplicating every row per order ID | Loses valid CDC versions. | Deduplicate by event/version and exact grain. |
| Counting planned actions as committed actions | Inaccurate audit trail. | Capture `RETURNING`/transactional outbox. |
| Equating commit with data PASS | Errors go unchecked post-write. | Independent reconciliation gate. |
| Deleting quarantine to raise pass rates | Destroys evidence and bad rows. | Track accepted/held/blocked and replay. |
| Summing amounts across currencies | Meaningless total. | Group by currency/UOM. |
| Updating append-only raw tables | Breaks lineage/audit. | Correction/compensating events. |
| Erasing late SLA status post-backfill | Falsifies timeliness history. | Preserve incident and correction timestamps. |
| Failing to notify consumers of restatement | Contradictory before/after reports. | Publish versioned snapshot and impact notice. |

## 15. Hands-On Exercises

Using `source_orders`, `source_manifests`, `target_orders`, `reconciliation_checks`, `pre_reconciliation`, and `backfill_actions` from the walkthrough:

1. **Concepts:** distinguish backfill, replay, reprocessing, compensating event, and reconciliation.
2. **Grain:** why must `(tenant_id, order_id)` include tenant? If the same `order_id` appears in two tenants, is that a duplicate?
3. **Source manifest:** compute per-tenant counts/totals confirming A = 6/2.1M and B = 6/5.7M.
4. **Before profile:** verify target has 10 rows totaling 6.12M; calculate per-tenant variance against source.
5. **Delta classification:** run pre-fix `reconciliation_checks` and list the 2 missing and 3 mismatched keys.
6. **NULL semantics:** why does O005 require `IS DISTINCT FROM` to catch the missing customer ID?
7. **Dry-run:** populate action plan with 2 INSERTs, 3 UPDATEs, and reasons; why leave the 7 matched rows untouched?
8. **Transaction:** explain `LOCK TABLE` in the fixture and why production uses narrower locks.
9. **Idempotency:** rerun the transaction block and show target counts, amounts, and `updated_at` on matched rows stay unchanged.
10. **Newer target:** set `source_version=2` on one target row before rerunning from source snapshot v1. What must the gate return and why?
11. **Unknown evidence:** if source lacks currency or version, may you assume matching currency/version to proceed?
12. **Post-reconciliation:** verify 12 MATCHED, 0 FIELD_MISMATCH, 0 MISSING_TARGET, and 0 TARGET_NEWER.
13. **Extra target:** insert O999 for the same date and tenant; why does count=13 fail? Should O999 be auto-DELETED?
14. **Sum cancellation:** inject two offsetting mismatches +100,000/−100,000 so total stays unchanged. Why is amount-only validation still broken?
15. **Tenant scope:** if O011 is written under tenant A instead of B, what happens to key sets, per-tenant sums, and uniqueness?
16. **Source incompleteness:** temporarily delete one source order while keeping manifest expected=12. Why must backfill halt on an unreconciled source snapshot?
17. **FK integrity:** if customer `C011` is absent from registry, why are post-check count/amount matches still insufficient to publish?
18. **CDC:** how do you process INSERT v1 → UPDATE v2 → DELETE v3 so replaying v1 does not resurrect deleted data?
19. **Partial publish:** if a consumer requires 100% completeness, may you publish 10 orders and hold back the remaining two?
20. **Correction history:** describe how to publish a corrected snapshot when historical figures already fed revenue reports.
21. **Java:** run `BackfillReconciliationGate` on before/after plus a record holding a newer version; compare Gate BLOCK/HOLD/PASS.
22. **Audit:** distinguish planned actions, committed actions, and final matched records. What logs prove each figure?
23. **Performance:** propose partition/chunk sizing, watermarks, retry policies, and rollback plans for large tables.
24. **Monitoring:** design a dashboard tracking missing/extra/mismatched rows, amount deltas, quarantine, source manifest coverage, replay lag, and consumer readiness.
25. **Investigation:** backfill finishes yet downstream reports higher transaction counts due to join fanout; at which grains and layers should you reconcile?
26. **Six quality dimensions:** explain how backfill can improve completeness while simultaneously harming consistency, uniqueness, or timeliness.

### Quick Check Answers

- Frozen source: **12 orders / 7,800,000 VND**; A **6 / 2,100,000**, B **6 / 5,700,000**.
- Pre-fix target: **10 orders / 6,120,000 VND**; A **6 / 2,700,000**, B **4 / 3,420,000**.
- **7 MATCHED, 3 FIELD_MISMATCH (O003, O005, O008), 2 MISSING_TARGET (O011, O012)**.
- Dry-run requires **3 UPDATE + 2 INSERT**, leaving the 7 correct records untouched.
- Post-fix: **12 MATCHED, 0 unresolved field/key differences**, total **7,800,000 VND**, per-tenant amount delta **0**.
- Re-running backfill with the same snapshot and `run_id` **adds zero records and skips modifying already-matched rows**.
- Even when source/target totals match, you still need **key-set, field-equality, referential-integrity, data-grain, and source-version checks**.
- Unreconciled source snapshots or newer target versions trigger **HOLD/BLOCK**, never blind edits.
- **RECONCILED differs from PUBLISHED**; consumers still need quality gates, snapshot versions, and restatement notices.
- Never erase late-arrival history after backfill; timeliness incidents must stay recorded.

## Takeaways

**Data backfill is trustworthy only when backed by defined scope, frozen sources, and post-repair reconciliation proof.** Never stop at "UPSERT succeeded" or "COUNT looks right." Verify **independent manifests, business keys, field-level values, versions/namespaces, totals by tenant/currency, extra/missing records, quarantine, and downstream reconciliation**. Run backfills through **dry-run, approval, conditional/idempotent writes, audit logging, post-checks, and versioned publication**; protect raw lineage, avoid overwriting newer data, and preserve timeliness breach records. Combine PostgreSQL, Java 17, monitoring, and quality gates to repair data **without creating a harder-to-spot layer of new errors**.
