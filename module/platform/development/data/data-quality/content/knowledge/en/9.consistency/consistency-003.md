# Consistency Across Tables, Systems, and Data Replicas

**Chapter:** Consistency  
**Module:** `DATA_QUALITY`

Imagine a sales system records order `O-1001` as paid in the `orders` table. The `payment_captures` table still lacks a corresponding payment capture, the analytics warehouse displays status `PENDING`, and the search replica stores `PAID` yet with a different total amount. Are we looking at **an actual data defect**, **acceptable replication lag**, or **snapshots taken at different points in time**?

A simple comparison `orders.status = order_replica.status` cannot answer this. To measure **consistency**, you must specify **which pairs of data must agree**, under **which business rules**, at **which common grain, unit, status, and point in time**. For asynchronous replicas, you must also distinguish a replica that **has not yet caught up to the source revision** from one that **has caught up yet holds conflicting values**.

This lesson belongs to the `DATA_QUALITY` module, combining data profiling, rule and metric design, SQL/Java, anomaly detection, pipeline monitoring, and erroneous record handling. Consistency is closely tied to **completeness, validity, accuracy, uniqueness, and timeliness**, yet must never be used as a substitute for those dimensions.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **intra-table, inter-table, cross-system, and cross-replica consistency**.
2. Design matching logic by **business key, grain, mapping contract, version, and snapshot/as-of**.
3. Distinguish **semantic conflict**, **missing record**, **stale replica**, **within sync window**, and **unevaluable**.
4. Write SQL to detect inter-table mismatches, status/amount conflicts, and replica reconciliation incidents.
5. Write Java evaluating sync state using **source revision**, change timestamps, and approved lag windows.
6. Establish metrics, severity levels, remediation actions, and recovery workflows without inflating quality rates by discarding unsynced data.

## 1. What Is Consistency?

**Consistency** in data quality is the degree to which **related representations or attributes obey shared constraints and do not contradict one another** under a defined business contract, processing state, and point in time.

Not every pair of unequal values is erroneous. For instance, one column stores **pre-tax total** while another stores **tax-inclusive total**: the two numbers need not be equal. They must satisfy **the right mapping formula**. Similarly, `PENDING` and `PAID` can temporarily coexist if the target table updates via CDC within an agreed propagation grace window.

| Scope | Consistency Question | Constraint Example |
| --- | --- | --- |
| **Intra-record** | Do fields describe a plausible business state? | `paid_at` is only present when status and workflow have recorded appropriate payment. |
| **Intra-table** | Do rows for the same entity obey version and state relationships? | Each tenant + order ID has one current version in the snapshot table. |
| **Inter-table** | Do attributes and states across related entities satisfy rules? | A `PAID` order has valid captures summing to the payable amount. |
| **Cross-system** | Do two systems accurately represent the same event/entity after mapping? | CRM, OMS, and billing statuses reflect one order per contract. |
| **Cross-replica** | Does the replica keep up with source changes and accurately reflect the applied version's content? | When replica reaches `source_revision = 12`, canonical values for revision 12 must match. |

### Distinguishing from Other Quality Dimensions

| Dimension | Question | Easily Confused Case |
| --- | --- | --- |
| **Completeness** | Are expected fields and records present? | Target lacks order O-1001 entirely → coverage defect; insufficient basis to call it a value conflict. |
| **Validity** | Do values conform to type, domain, and format? | `order_status = "PADI"` is a domain error, even before comparing with source. |
| **Accuracy** | Do values reflect the true real-world source of truth? | Two tables differing proves disagreement; deciding which table is wrong requires an authoritative source. |
| **Consistency** | Do related records/representations satisfy shared constraints? | Order is `PAID` yet ledger confirms no capture after the sync deadline. |
| **Uniqueness** | Is a logical entity duplicated? | A redelivered CDC event may create two rows; counting checks must deduplicate properly. |
| **Timeliness** | Is data available and sufficiently fresh? | A replica can be consistent with an old version yet miss a 5-minute update requirement. |

**Two systems that are both wrong can still be consistent with each other.** Thus high consistency does not prove high accuracy. Conversely, two systems accurate at **two different points in time** can hold different values without being a consistency error when compared at the proper as-of.

## 2. Four Foundations Before Comparing

### 2.1. Fix Grain and Business Keys

Suppose an order system uses key `(tenant_id, order_id)`. Yet the payment table may have **multiple captures per order**, order lines have multiple items, and the raw CDC table has multiple **versions** of the same order.

| Dataset | Grain | Proper Reconciliation Approach |
| --- | --- | --- |
| `orders_current` | One row per current order. | Compare by `(tenant_id, order_id)`. |
| `payment_captures` | One row per logical capture. | **Aggregate per order first** before comparing totals; check duplicate capture IDs separately. |
| `order_lines` | One row per line item. | Aggregate quantities/amounts per order per tax/fee/discount rules. |
| `orders_cdc_raw` | One row per received event/change/retry. | Select current state by **reliable version/sequence**, never treat every raw row as an order. |
| `orders_search_replica` | One row per indexed order. | Compare using the same key, **applied source revision**, and sync window. |

**Never do a one-to-one JOIN when the true relationship is one-to-many.** For instance, joining `orders` directly to three captures and summing `orders.total_amount` triples the order total. That is a measurement query bug, not automatically a source quality defect.

### 2.2. Fix Mapping and Status Rules

Systems may use different catalogs:

- OMS: `PENDING`, `PAID`, `CANCELLED`.
- Billing: `AUTHORIZED`, `CAPTURED`, `REFUNDED`.
- Search: `awaiting_payment`, `completed`, `cancelled`.

You cannot compare `PAID = completed` directly by string. You need a **business-owner-approved mapping**, e.g., `OMS.PAID ↔ Search.completed` after successful capture processing per definition.

Moreover, mappings may not be strictly one-to-one: partial refunds, post-payment cancellations, multiple captures, or chargebacks require **dedicated state models**. If a status lacks a mapping, emit **UNKNOWN_MAPPING** or an appropriate control state rather than treating it as a match.

### 2.3. Fix Comparison Point in Time

Comparing metrics at mismatched points in time easily triggers false alarms. Key timestamps:

- **Event time:** when the business event occurred.
- **Commit time/sequence:** when the transaction was written to the source system.
- **Ingest time:** when the pipeline received the change.
- **Applied time:** when the replica successfully applied the change.
- **As-of/snapshot:** the data state reproduced at a check milestone.
- **Watermark/checkpoint:** source change marker or event window processed by the pipeline.

Example: source updates O-1001 to revision **12** at 10:00, replica is at revision **11** at 10:02. If policy allows **up to 5 minutes** of lag, this is **pending sync**, not evidence that the replica mishandled revision 12. If at 10:10 it is still at 11, it is an **overdue stale replica**.

### 2.4. Fix the Authoritative Source

In disagreements among OMS, billing, and the data warehouse, you must know which system **has authority over each attribute**. OMS may own order status, billing may own collected amounts, and CRM may own contact addresses.

Consistency between two sources is a **reconciliation condition**, not proof of which system is right. When a discrepancy is found, remediation must consult **the authoritative reference source for the field under test** and keep an audit trail of the fix decision.

## 3. Inter-Table Consistency: Order and Capture Example

Suppose a store has two tables in the same locked snapshot:

- `order_snapshot`: each `(tenant_id, order_id)` has **exactly one row**, containing `order_status`, `order_total`, and `currency`.
- `payment_capture_snapshot`: each `(tenant_id, payment_id)` is **exactly one logical capture** with `order_id`, `capture_status`, `captured_amount`, and `currency`.

**Learning contract:** consider only `PAID` and `PENDING` orders; no refunds/chargebacks; an order may have multiple captures, each with a distinct ID; the sum of `CAPTURED` captures for a `PAID` order must equal `order_total` in the same currency. `PENDING` orders are not allowed to have successful captures **after the status-reflection lag window expires**. In production, separately model authorized, partial capture, fee, tax, refund, void, and settlement timing.

### 3.1. Why Check Both Relationships and Values?

| Order | Order Status | Order Total | Successful Captures | Assessment After Sync Window |
| --- | --- | ---: | --- | --- |
| O1 | `PAID` | 1,000 VND | 1,000 VND | **MATCH** |
| O2 | `PAID` | 1,500 VND | 1,000 VND | **AMOUNT_MISMATCH** |
| O3 | `PAID` | 2,000 VND | None | **MISSING_CAPTURE** |
| O4 | `PENDING` | 600 VND | 600 VND | **STATUS_CONFLICT**, if locked and past sync limit |
| O5 | `PAID` | 500 VND | 500 USD | **CURRENCY_MISMATCH** |
| O6 | `PAID` | 700 VND | 400 + 300 VND | **MATCH**, valid multiple captures |

Not every mismatch can be fixed by running `UPDATE status='PAID'`:

- For O2, investigate missing captures, wrong amounts, duplicates, or partial payment flows.
- For O3, if the capture source is delayed, this may be a **completeness/timeliness** defect; you cannot yet conclude payment did not occur in reality.
- For O4, check event version and sync time before confirming an **actual conflict**.
- For O5, numerically equal amounts have **different units** and must not be considered a match.
- For O6, directly joining one order to two captures and comparing each capture against 700 creates a false error; you must aggregate to the same grain.

### 3.2. PostgreSQL SQL: Cross-Checking Orders and Captures

**Assumption:** both tables have `snapshot_at TIMESTAMPTZ` and were captured in a consistent reconciliation pass at `2026-11-02 06:00:00+07`. If snapshots are non-atomic or capture data arrives late, add a completeness window and watermark before publishing final errors.

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of
),
scoped_orders AS (
    SELECT o.*
    FROM order_snapshot AS o
    JOIN params AS p ON o.snapshot_at = p.as_of
    WHERE o.order_status IN ('PAID', 'PENDING')
),
capture_rollup AS (
    SELECT
        c.tenant_id, c.order_id,
        COUNT(*) FILTER (
            WHERE c.capture_status = 'CAPTURED'
        ) AS captured_count,
        COUNT(*) FILTER (
            WHERE c.capture_status = 'CAPTURED'
              AND c.captured_amount IS NULL
        ) AS capture_missing_amount,
        COUNT(*) FILTER (
            WHERE c.capture_status = 'CAPTURED'
              AND (c.currency IS NULL OR BTRIM(c.currency) = '')
        ) AS capture_missing_currency,
        SUM(c.captured_amount) FILTER (
            WHERE c.capture_status = 'CAPTURED'
        ) AS captured_total,
        MIN(c.currency) FILTER (
            WHERE c.capture_status = 'CAPTURED'
        ) AS min_currency,
        MAX(c.currency) FILTER (
            WHERE c.capture_status = 'CAPTURED'
        ) AS max_currency
    FROM payment_capture_snapshot AS c
    JOIN params AS p ON c.snapshot_at = p.as_of
    GROUP BY c.tenant_id, c.order_id
),
evaluated AS (
    SELECT
        o.tenant_id, o.order_id, o.order_status,
        o.order_total, o.currency,
        COALESCE(c.captured_count, 0) AS captured_count,
        c.captured_total,
        CASE
            WHEN o.tenant_id IS NULL OR BTRIM(o.tenant_id) = ''
              OR o.order_id IS NULL OR BTRIM(o.order_id) = ''
              OR o.order_total IS NULL
              OR o.currency IS NULL OR BTRIM(o.currency) = ''
                THEN 'INVALID_ORDER_CONTEXT'
            WHEN COALESCE(c.capture_missing_amount, 0) > 0
              OR COALESCE(c.capture_missing_currency, 0) > 0
                THEN 'INVALID_CAPTURE_FIELDS'
            WHEN COALESCE(c.captured_count, 0) > 0
             AND (c.min_currency IS DISTINCT FROM o.currency
                  OR c.max_currency IS DISTINCT FROM o.currency)
                THEN 'CURRENCY_MISMATCH'
            WHEN o.order_status = 'PAID'
             AND COALESCE(c.captured_count, 0) = 0
                THEN 'MISSING_CAPTURE'
            WHEN o.order_status = 'PAID'
             AND c.captured_total IS DISTINCT FROM o.order_total
                THEN 'AMOUNT_MISMATCH'
            WHEN o.order_status = 'PENDING'
             AND COALESCE(c.captured_count, 0) > 0
                THEN 'STATUS_CONFLICT'
            ELSE 'MATCH'
        END AS consistency_result
    FROM scoped_orders AS o
    LEFT JOIN capture_rollup AS c
      ON c.tenant_id = o.tenant_id
     AND c.order_id = o.order_id
)
SELECT
    consistency_result,
    COUNT(*) AS orders,
    SUM(CASE WHEN consistency_result = 'AMOUNT_MISMATCH'
             THEN ABS(order_total - captured_total)
             ELSE 0::numeric END) AS absolute_amount_gap_vnd
FROM evaluated
GROUP BY consistency_result
ORDER BY consistency_result;
~~~

**Explanation:**

1. CTE `capture_rollup` transforms grain from **per capture** to **per order** before joining with `scoped_orders`.
2. `COUNT(*) FILTER` counts successful captures while `SUM` sums amounts; missing amounts and currencies must be checked before trusting the sum.
3. `IS DISTINCT FROM` handles NULL-safe comparison. However, **INVALID_...** branches are checked first so two NULLs are never treated as matching.
4. `MISSING_CAPTURE` differs from `AMOUNT_MISMATCH`. A PAID order without a capture requires source/lag investigation; do not fill missing captures with 0.
5. Non-VND currencies, if present, must be grouped and measured separately; column `absolute_amount_gap_vnd` is only accurately named once **every order in the reporting set is confirmed VND**. With multiple currencies, add `currency` to `GROUP BY` or normalize per policy before summing.
6. The query inspects only `PAID`/`PENDING` orders in `order_snapshot`. It **does not** automatically detect orphan captures lacking an order, duplicate capture IDs, missing source orders, or refund/chargeback states; additional rules are needed.
7. `MATCH` here means **conforming to a defined inter-table rule**, not that values are confirmed strictly accurate.

### 3.3. SQL: Finding Orphan Captures

Keep the same snapshot to detect rows in `payment_capture_snapshot` referencing an order **absent from `order_snapshot`**:

~~~sql
WITH params AS (
    SELECT TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of
)
SELECT
    c.tenant_id, c.order_id, COUNT(*) AS capture_rows
FROM payment_capture_snapshot AS c
JOIN params AS p ON c.snapshot_at = p.as_of
WHERE NOT EXISTS (
    SELECT 1
    FROM order_snapshot AS o
    WHERE o.snapshot_at = p.as_of
      AND o.tenant_id = c.tenant_id
      AND o.order_id = c.order_id
)
GROUP BY c.tenant_id, c.order_id
ORDER BY capture_rows DESC;
~~~

This is an **anti-join** from capture keys to order keys. Results must distinguish:

- **Order genuinely missing** from the target snapshot → completeness or referential integrity issue.
- **Capture has wrong order_id/tenant** → possible bad mapping or invalid key.
- **Order and capture are in two incomplete snapshots** → wait for watermark or query at an aligned point.

If a capture's `tenant_id` or `order_id` is NULL, `NOT EXISTS` can also return that row; log a separate key defect rather than treating it as proof the order was deleted.

## 4. Cross-System Consistency: Compare by Semantics, Not Just Strings

Reconciling OMS, CRM, billing, ERP, and the analytics warehouse is harder than joining two tables in one DB due to differing **schemas, IDs, update timings, and business processes**.

### 4.1. Creating a Cross-System Mapping Contract

| Component | Must Lock | Error If Ignored |
| --- | --- | --- |
| **Identity** | Tenant, source, original order_id, cross-system mapping ID, merge/split rules. | Wrongly pairing two orders from different tenants sharing an ID. |
| **Field semantics** | `gross_amount` vs `net_amount`, are fees/taxes included? | Comparing two numbers with different meanings and reporting false mismatches. |
| **Status domain** | Transition map `OMS.PAID` ↔ `Search.completed` ↔ ledger captured. | Comparing different strings despite equivalent meaning. |
| **State lifecycle** | Can orders be refunded, cancelled, or charged back after payment? | Mislabeling valid state transitions. |
| **Comparison milestone** | Snapshot, source commit sequence, watermark, and lag threshold. | Wrong conclusion when one side has not updated yet. |
| **Units** | Currency, time zone, minor unit, precision, and rounding. | "Same value" yet different unit or rounding method. |
| **Attribute ownership** | Which system is authoritative for each field? | Fixing the wrong source or overwriting valid data. |

**Controlled normalization** is critical: if Search stores `completed` and OMS stores `PAID`, map both to canonical state `PAID` before comparing. Store **raw value, normalized value, and mapping_version** to separate source errors from transformation errors.

### 4.2. Two Systems Can Be Consistent at Different Times

For instance, at 10:00 an order transitions to PAID in OMS, at 10:03 Search updates, and analytics receives it at 10:04. A check at 10:01 between OMS and Search logs **current-state mismatch**, yet the final quality conclusion must account for the **propagation delay contract**.

Do not handle this by blindly excluding all records updated within the last 24 hours, as that can mask real defects. Use a **bounded grace window** (e.g., 5 minutes approved by the business), track `PENDING_GRACE` counts, and re-measure once the deadline passes.

## 5. Cross-Replica Consistency: Strong, Eventual, and Lag

Systems may use synchronous replication, asynchronous replication, event-driven sync, or Change Data Capture (CDC). You must understand the commitment model before designing rules.

| Model / Mechanism | What Can Be Expected | Measurement Risk |
| --- | --- | --- |
| **Synchronous with strong consistency guarantee at designated read point** | Mechanism provides latest value per system guarantees. | Never assume every replica/read path shares the same guarantee; consult architecture docs. |
| **Asynchronous / eventual consistency** | Replica may lag, yet once updates stop and the system operates normally, convergence is expected per model. | No automatic time bound comes solely from the word "eventual"; a 5-minute SLA is a **separate policy**. |
| **Log/sequence-based CDC** | Source changes can be reconciled by commit position, revision, or version. | Out-of-order, duplicates, gaps, and replays if the consumer handles them improperly. |
| **Materialized view / batch ETL** | Reflects state only at the completed watermark or batch snapshot. | Comparing yesterday's batch state with latest OLTP triggers false errors. |

**Eventual consistency does not permit unbounded operational lag.** If the product commits to updating data within 5 minutes, a replica still on an old version after 5 minutes violates the **freshness/propagation SLA**, even if it converges later.

### 5.1. Classifying Replica States Beyond PASS/FAIL

Assume source and replica store a **monotonically increasing source revision per order**; the replica's revision is the **applied source revision**, not an incomparable internal version.

| Case | Interpretation | Status |
| --- | --- | --- |
| Same revision, all canonical fields match | Replica accurately applied the compared version. | `MATCH` |
| Same revision yet `status`/`amount`/`currency` differ | Data contradicts **when both sides claim the same version**. | `FIELD_CONFLICT` |
| Replica revision lower than source, within allowed window | Sync incomplete yet within SLA. | `PENDING_GRACE` |
| Replica revision lower than source, past allowed window | Replica failed to keep up with source. | `STALE_REPLICA` |
| Replica key absent, within initial ingestion window | Target record has not appeared yet, still in valid window. | `PENDING_GRACE` |
| Replica key absent, past initial window | Expected record missing from replica. | `MISSING_REPLICA` |
| Replica revision greater than source snapshot | Snapshot/revision definition mismatch or ordering issue. | `SNAPSHOT_VERSION_CONFLICT` |
| Missing revision, key, or required canonical fields | Insufficient evidence to compare. | `UNKNOWN_CONTEXT` / `INVALID_FIELDS` |
| Unable to fetch snapshot, query timeout | Check could not execute. | `CHECK_ERROR` |

**Note:** `STALE_REPLICA` is a freshness defect; `FIELD_CONFLICT` is a consistency defect on an aligned version. Do not merge them into a single "mismatch" without preserving the root cause.

### 5.2. Two Different Lag Anchors for Missing vs. Stale Records

- For a **replica that has never had the record**, the grace deadline should start from **first_expected_at** — when the record was first published by the source. Using the latest **source_changed_at** causes every order update to accidentally **reset the clock**, hiding a long-missing record.
- For a **replica holding an older version**, the deadline can be measured from **source_changed_at of the latest source revision**. When per-revision SLAs or preventing continuous resets are required, also store **the timestamp of the first missed revision** in the change stream/log.

In production, define timestamps from **a reliable clock/commit log** and also track queue age, offset lag, and replay lag to prevent cross-system clock skew.

## 6. SQL: Reconciling Source Snapshot with Replica by Source Revision

Assume PostgreSQL has received two **immutable snapshots at the same as-of**. Both are normalized to **the same semantics** and **currency**, and each snapshot has **one row per `(tenant_id, source_system, order_id)`**. If uniqueness does not hold, inspect and quarantine conflicts before joining.

~~~text
order_source_snapshots(
    snapshot_at TIMESTAMPTZ,
    tenant_id TEXT,
    source_system TEXT,
    order_id TEXT,
    source_revision BIGINT,
    first_expected_at TIMESTAMPTZ,
    source_changed_at TIMESTAMPTZ,
    canonical_status TEXT,
    total_amount NUMERIC(18,2),
    currency TEXT
)

order_replica_snapshots(
    snapshot_at TIMESTAMPTZ,
    tenant_id TEXT,
    source_system TEXT,
    order_id TEXT,
    applied_source_revision BIGINT,
    canonical_status TEXT,
    total_amount NUMERIC(18,2),
    currency TEXT
)
~~~

**Contract assumptions:** `source_revision` increases monotonically per key; `applied_source_revision` holds only the **applied** source revision, not an unrelated topic offset. `first_expected_at` and `source_changed_at` are trustworthy source timestamps no later than the snapshot. The **5-minute** wait allowance is illustrative. Snapshot locked at `2026-11-02 06:00:00+07`. Canonical fields went through a version-controlled mapping.

### 6.1. SQL Classifying Missing, Stale, and Conflicting Replicas

~~~sql
WITH params AS (
    SELECT
        TIMESTAMPTZ '2026-11-02 06:00:00+07' AS as_of,
        INTERVAL '5 minutes' AS grace
),
source_asof AS (
    SELECT s.*
    FROM order_source_snapshots AS s
    JOIN params AS p ON s.snapshot_at = p.as_of
),
replica_asof AS (
    SELECT r.*
    FROM order_replica_snapshots AS r
    JOIN params AS p ON r.snapshot_at = p.as_of
),
evaluated AS (
    SELECT
        s.tenant_id, s.source_system, s.order_id,
        s.source_revision,
        r.applied_source_revision,
        CASE
            WHEN s.tenant_id IS NULL OR BTRIM(s.tenant_id) = ''
              OR s.source_system IS NULL
              OR BTRIM(s.source_system) = ''
              OR s.order_id IS NULL OR BTRIM(s.order_id) = ''
              OR s.source_revision IS NULL
              OR s.first_expected_at IS NULL
              OR s.source_changed_at IS NULL
              OR s.first_expected_at > p.as_of
              OR s.source_changed_at > p.as_of
                THEN 'UNKNOWN_SOURCE_CONTEXT'
            WHEN r.order_id IS NULL
             AND p.as_of < s.first_expected_at + p.grace
                THEN 'PENDING_GRACE'
            WHEN r.order_id IS NULL
                THEN 'MISSING_REPLICA'
            WHEN r.applied_source_revision IS NULL
                THEN 'UNKNOWN_REPLICA_VERSION'
            WHEN r.applied_source_revision < s.source_revision
             AND p.as_of < s.source_changed_at + p.grace
                THEN 'PENDING_GRACE'
            WHEN r.applied_source_revision < s.source_revision
                THEN 'STALE_REPLICA'
            WHEN r.applied_source_revision > s.source_revision
                THEN 'SNAPSHOT_VERSION_CONFLICT'
            WHEN s.canonical_status IS NULL
              OR r.canonical_status IS NULL
              OR s.total_amount IS NULL OR r.total_amount IS NULL
              OR s.currency IS NULL OR BTRIM(s.currency) = ''
              OR r.currency IS NULL OR BTRIM(r.currency) = ''
                THEN 'INVALID_COMPARABLE_FIELDS'
            WHEN s.canonical_status IS DISTINCT FROM r.canonical_status
              OR s.total_amount IS DISTINCT FROM r.total_amount
              OR s.currency IS DISTINCT FROM r.currency
                THEN 'FIELD_CONFLICT'
            ELSE 'MATCH'
        END AS compare_result
    FROM source_asof AS s
    CROSS JOIN params AS p
    LEFT JOIN replica_asof AS r
      ON r.tenant_id = s.tenant_id
     AND r.source_system = s.source_system
     AND r.order_id = s.order_id
)
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    compare_result,
    COUNT(*) AS source_orders
FROM evaluated
GROUP BY
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__'),
    compare_result
ORDER BY source_group, compare_result;
~~~

**Why Does the `CASE` Order Matter?**

1. First verify the source has **key, revision, and timestamps**; missing context must not be mislabeled as a missing replica record.
2. If the replica lacks a row, use `first_expected_at` to distinguish still-in-grace from overdue missing.
3. If the replica has a row with a lower revision, use `source_changed_at` to distinguish syncing from overdue stale.
4. **Only after both revisions are equal** compare canonical values. This avoids reporting `FIELD_CONFLICT` merely from comparing an old version against a new one.
5. `IS DISTINCT FROM` detects differences involving NULLs, yet missing fields are classified as `INVALID_COMPARABLE_FIELDS` first so two NULLs are not called "consistent."

**Limitation:** the example assumes trustworthy snapshots and revisions. Systems without an explicit revision can use log sequence/LSN or an equivalent checkpoint, yet **must never** compare Kafka offsets from two different topics as if they shared an ordering axis. If the source changes multiple times within 5 minutes, verifying SLA on **every single change** requires change event history and apply timestamps rather than just comparing latest revisions across two snapshots.

### 6.2. SQL Computing Metrics Without Hiding Unsynced Buckets

Keeping CTEs `params`, `source_asof`, `replica_asof`, `evaluated` above, replace the final `SELECT` with:

~~~sql
SELECT
    COALESCE(NULLIF(BTRIM(source_system), ''),
             '__MISSING_SOURCE__') AS source_group,
    COUNT(*) AS expected_source_orders,
    COUNT(*) FILTER (
        WHERE compare_result = 'MATCH'
    ) AS matched_orders,
    COUNT(*) FILTER (
        WHERE compare_result = 'FIELD_CONFLICT'
    ) AS field_conflicts,
    COUNT(*) FILTER (
        WHERE compare_result = 'PENDING_GRACE'
    ) AS pending_grace,
    COUNT(*) FILTER (
        WHERE compare_result = 'STALE_REPLICA'
    ) AS stale_replicas,
    COUNT(*) FILTER (
        WHERE compare_result = 'MISSING_REPLICA'
    ) AS missing_replicas,
    COUNT(*) FILTER (
        WHERE compare_result NOT IN ('MATCH', 'FIELD_CONFLICT',
                                    'PENDING_GRACE', 'STALE_REPLICA',
                                    'MISSING_REPLICA')
    ) AS unknown_or_invalid,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE compare_result = 'MATCH'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE compare_result IN ('MATCH', 'FIELD_CONFLICT')
            ), 0
        ), 2
    ) AS aligned_content_match_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE compare_result = 'MATCH'
        ) / NULLIF(
            COUNT(*) FILTER (
                WHERE compare_result <> 'PENDING_GRACE'
            ), 0
        ), 2
    ) AS mature_end_to_end_match_pct
FROM evaluated
GROUP BY COALESCE(NULLIF(BTRIM(source_system), ''),
                  '__MISSING_SOURCE__')
ORDER BY expected_source_orders DESC;
~~~

**Two percentages answer two different questions:**

- `aligned_content_match_pct`: among pairs with **the same revision and complete fields yielding MATCH/FIELD_CONFLICT**, how many match? It **does not** assess whether the replica arrives on time or contains all records.
- `mature_end_to_end_match_pct`: among orders **no longer in grace**, how many fully match? This metric **includes unverified states** in the denominator to show end-to-end readiness; `unknown_or_invalid` must be published and properly named rather than simply called "content consistency rate."

If `aligned_content_match_pct` has a zero denominator, return `NULL`, **not 100%**. A replica receiving no data may have **0 FIELD_CONFLICT** yet fail completely on **completeness and freshness**.

### 6.3. Do Not Forget Extra Records in the Replica

The main query uses **source as the expected set**, so it misses keys **present only in the replica**. You can add a complementary anti-join at the same snapshot:

~~~sql
SELECT r.tenant_id, r.source_system, r.order_id
FROM order_replica_snapshots AS r
WHERE r.snapshot_at = TIMESTAMPTZ '2026-11-02 06:00:00+07'
  AND NOT EXISTS (
      SELECT 1
      FROM order_source_snapshots AS s
      WHERE s.snapshot_at = r.snapshot_at
        AND s.tenant_id = r.tenant_id
        AND s.source_system = r.source_system
        AND s.order_id = r.order_id
  );
~~~

Keys present only in the replica may be **records not yet deleted after tombstone**, source data outside snapshot scope, tenant mapping bugs, or an incomplete source snapshot. Never delete immediately: verify **retention, soft-delete policy, and tombstone propagation** before evaluating or remediating.

## 7. Numerical Example and Proper Interpretation

Suppose at a locked `as_of` there are **10,000 expected source orders** in scope, snapshots have no duplicate keys, and revisions are comparable. Results:

| Status | Orders | Meaning |
| --- | ---: | --- |
| `MATCH` | 9,800 | Same revision, canonical fields match. |
| `FIELD_CONFLICT` | 20 | Same revision yet content differs. |
| `STALE_REPLICA` | 60 | Replica exists with older revision, past 5-minute grace. |
| `MISSING_REPLICA` | 40 | Not yet in replica, overdue since first expected from source. |
| `PENDING_GRACE` | 80 | Within sync window, not yet marked failing. |
| **Total** | **10,000** | No unknown group in this example. |

\[
\text{Content match rate on same-version pairs}
=\frac{9,800}{9,800+20}\times100\%
\approx99.80\%.
\]

\[
\text{End-to-end match rate on post-grace set}
=\frac{9,800}{10,000-80}\times100\%
\approx98.79\%.
\]

The two numbers do not contradict each other. Same-revision pairs match at a very high rate, yet **100 overdue orders remain missing or stale**, and **80 pending orders** cannot automatically be recorded as PASS.

**Total overdue defects** in the example is \(20+60+40=120\) orders, yet root causes differ. Do not lump all 120 into "value conflicts": only 20 are `FIELD_CONFLICT`, 60 are **freshness/propagation** defects, and 40 are **completeness/replication** defects.

### Group Consistency Can Differ Sharply from System-Wide Rates

If 15 of the 20 `FIELD_CONFLICT` rows are concentrated in a POS connector with only 200 orders, that is **7.5%** of the POS segment, even though system-wide conflict is only **0.2%** across 10,000 orders. Always display **counts and rates broken down by source, tenant, schema version, transaction type, and time window**.

Never divide total errors after joining with one-to-many tables by 10,000. The denominator in the example is **10,000 verified distinct source order keys**, not total change event rows or total capture records.

## 8. Java 17+: Distinguishing Stale from Conflict via Revision

In Java, return a **semantic status** instead of a boolean `isConsistent`. The following example models the same **5-minute** policy and assumes fields on both sides are already mapped to a canonical model:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;

enum CompareState {
    MATCH,
    FIELD_CONFLICT,
    PENDING_GRACE,
    STALE_REPLICA,
    MISSING_REPLICA,
    SNAPSHOT_VERSION_CONFLICT,
    UNKNOWN_SOURCE_CONTEXT,
    UNKNOWN_REPLICA_VERSION,
    INVALID_COMPARABLE_FIELDS
}

record SourceOrder(
        String tenantId,
        String sourceSystem,
        String orderId,
        Long sourceRevision,
        Instant firstExpectedAt,
        Instant sourceChangedAt,
        String canonicalStatus,
        BigDecimal totalAmount,
        String currency) {}

record ReplicaOrder(
        Long appliedSourceRevision,
        String canonicalStatus,
        BigDecimal totalAmount,
        String currency) {}

record CompareResult(CompareState state, String reasonCode) {}

final class ReplicaConsistencyRule {
    private static boolean blank(String value) {
        return value == null || value.isBlank();
    }

    static CompareResult compare(
            SourceOrder source,
            ReplicaOrder replica,
            Instant asOf,
            Duration allowedLag) {

        if (asOf == null || allowedLag == null
                || allowedLag.isNegative()) {
            throw new IllegalArgumentException(
                    "Missing or invalid measurement configuration");
        }
        if (source == null
                || blank(source.tenantId())
                || blank(source.sourceSystem())
                || blank(source.orderId())
                || source.sourceRevision() == null
                || source.firstExpectedAt() == null
                || source.sourceChangedAt() == null
                || source.firstExpectedAt().isAfter(asOf)
                || source.sourceChangedAt().isAfter(asOf)) {
            return new CompareResult(
                    CompareState.UNKNOWN_SOURCE_CONTEXT,
                    "SOURCE_CONTEXT_INCOMPLETE");
        }

        if (replica == null) {
            if (asOf.isBefore(
                    source.firstExpectedAt().plus(allowedLag))) {
                return new CompareResult(
                        CompareState.PENDING_GRACE,
                        "FIRST_COPY_STILL_ALLOWED");
            }
            return new CompareResult(
                    CompareState.MISSING_REPLICA,
                    "FIRST_COPY_OVERDUE");
        }
        if (replica.appliedSourceRevision() == null) {
            return new CompareResult(
                    CompareState.UNKNOWN_REPLICA_VERSION,
                    "APPLIED_REVISION_MISSING");
        }

        long sourceRev = source.sourceRevision();
        long appliedRev = replica.appliedSourceRevision();
        if (appliedRev < sourceRev) {
            if (asOf.isBefore(
                    source.sourceChangedAt().plus(allowedLag))) {
                return new CompareResult(
                        CompareState.PENDING_GRACE,
                        "NEW_REVISION_STILL_ALLOWED");
            }
            return new CompareResult(
                    CompareState.STALE_REPLICA,
                    "REVISION_BEHIND_SLA");
        }
        if (appliedRev > sourceRev) {
            return new CompareResult(
                    CompareState.SNAPSHOT_VERSION_CONFLICT,
                    "REPLICA_AHEAD_OF_SOURCE_SNAPSHOT");
        }

        if (blank(source.canonicalStatus())
                || blank(replica.canonicalStatus())
                || source.totalAmount() == null
                || replica.totalAmount() == null
                || blank(source.currency())
                || blank(replica.currency())) {
            return new CompareResult(
                    CompareState.INVALID_COMPARABLE_FIELDS,
                    "CANONICAL_FIELDS_INCOMPLETE");
        }

        boolean sameStatus = source.canonicalStatus()
                .equals(replica.canonicalStatus());
        boolean sameCurrency = source.currency()
                .equals(replica.currency());
        boolean sameAmount = source.totalAmount()
                .compareTo(replica.totalAmount()) == 0;

        if (!sameStatus || !sameCurrency || !sameAmount) {
            return new CompareResult(
                    CompareState.FIELD_CONFLICT,
                    "SAME_REVISION_DIFFERENT_VALUES");
        }
        return new CompareResult(CompareState.MATCH, "ALIGNED_MATCH");
    }
}
~~~

**Important design notes:**

- `sourceRevision` and `appliedSourceRevision` must share **the same per-key reference frame**; you cannot compare version numbers of two independent services.
- `BigDecimal.compareTo` compares numeric values, preventing `1.0` and `1.00` from being treated as mismatched solely due to different decimal scales. Units/currency must already match **beforehand**.
- If the replica lacks a row, use `firstExpectedAt` rather than the latest update to avoid resetting the missing-record deadline.
- Do not compare content when revisions differ. However, a `STALE_REPLICA` remains a control failure past SLA and must alert.
- The code **does not access the DB**, verify metadata ownership, or prove snapshots share the same as-of. Real systems must build those guarantees in the snapshot/CDC generation layer.
- If snapshots or the rule registry fail to load, the integration layer must emit **CHECK_ERROR**, never call `compare` and default to MATCH.

### Essential Test Cases

| Case | Source / Replica | Result |
| --- | --- | --- |
| T01 | Same revision, matching status/amount/currency | `MATCH` |
| T02 | Same revision, differing status | `FIELD_CONFLICT` |
| T03 | Same revision, amount differs by 0.01 in same currency | `FIELD_CONFLICT` if contract requires exact match |
| T04 | Replica revision lower, source changed 2 minutes ago | `PENDING_GRACE` with 5-minute grace |
| T05 | Replica revision lower, source changed 10 minutes ago | `STALE_REPLICA` |
| T06 | Replica missing, first expected 2 minutes ago | `PENDING_GRACE` |
| T07 | Replica missing, first expected 10 minutes ago | `MISSING_REPLICA` |
| T08 | Replica revision greater than source snapshot | `SNAPSHOT_VERSION_CONFLICT` |
| T09 | Missing source revision or key | `UNKNOWN_SOURCE_CONTEXT` |
| T10 | Equal revisions yet missing currency | `INVALID_COMPARABLE_FIELDS` |
| T11 | Two amounts 1.0 and 1.00, same currency | `MATCH` on numeric value |
| T12 | Data changed at exact **5-minute** mark | Under rule `asOf < deadline`, grace has **expired** at equality |

Some tests are only meaningful when **source timestamps are trustworthy**. If source clocks skew, use infrastructure-verified commit sequences/timestamps and monitor clock skew; never arbitrarily lengthen grace to hide defects.

## 9. CDC, Out-of-Order, Replay, and Soft Delete

Replica comparisons cannot be trusted if the replication mechanism loses ordering or duplicates events. Common scenarios:

### 9.1. Out-of-Order Events

Source emits revision 10 then 11, yet the consumer receives revision 11 before revision 10. If applied using "last arrival wins," the replica can **regress** to an older state even though the pipeline already received the newer change.

Control principles:

1. Maintain a trustworthy `source_revision` or sequence, monotonically increasing **within the defined key scope**.
2. Apply new updates only when the valid revision is higher than the applied revision, or handle business redelivery/rollbacks via an explicit protocol.
3. Log late events, duplicate events, missing revisions, and conflicting payloads.
4. If a transaction modifies **multiple entities**, never assume per-key revisions guarantee cross-table **atomic consistency**; use appropriate checkpoints/transaction boundaries.

### 9.2. Duplicates and Retries

CDC or a message broker can redeliver a message. If you keep adding `captured_amount` on every receipt, a 500,000 VND transaction can become 1,000,000 VND even though both messages carry the same payment ID.

Design **idempotency by event/change ID**, distinguishing harmless retries with identical payloads from conflicting data sharing an ID with different payloads. Never drop all rows sharing an ID without keeping an audit trail of the original records.

### 9.3. Deletes and Tombstones

When the source deletes an order, a replica still retaining the record appears as an **extra key**. Verify tombstone messages, soft-deletes, retention periods, and delete application. Not every record in the replica absent from the source must be deleted: a replica may intentionally retain **history** per contract.

### 9.4. Lag Differs from Content Errors

Track separately:

- **Replication lag:** time/sequence needed to catch up to the source.
- **Update integrity:** does content match after applying the same revision?
- **Coverage:** are all source keys present in the replica?
- **Order/event correctness:** are revisions skipped, double-applied, or out-of-order?
- **Staleness at point of consumption:** is data ready for queries/decisions on time?

A replica can have a **100% match on caught-up keys**, yet still lack 20% of un-replicated keys or suffer severe lag. Never report "100% consistency" and leave consumers thinking "replica data is complete and ready."

## 10. Rule Definition, Severity, and Actions

A rule should fully record:

| Component | Example | Rationale |
| --- | --- | --- |
| `rule_id / version` | `CON-REPLICA-ORDER-01 / v1.0` | Period results are reproducible. |
| `scope / grain / key` | tenant A, WEB, one logical order; `(tenant_id, source_system, order_id)` | Prevents comparing wrong entities or multiplying rows. |
| `source_of_truth` | OMS for status, billing for captures. | Defines meaning and authority to fix each field. |
| `mapping_version` | `OMS_TO_CANONICAL-v3` | Compares the same semantics across systems. |
| `snapshot_as_of / watermark` | 06:00 Nov 02, UTC+07; locked checkpoint. | Prevents comparing out-of-scope points in time. |
| `grace / SLA` | 5 minutes for copy/propagation per contract. | Distinguishes pending from stale/missing. |
| `success_condition` | Same source revision and matching canonical fields. | Measurable definition of consistency. |
| `result_states` | MATCH, FIELD_CONFLICT, STALE, MISSING, PENDING, UNKNOWN. | Prevents collapsing errors into a boolean. |
| `severity / action` | Based on data risk at the serving point. | Avoids halting the entire pipeline for every discrepancy. |
| `evidence / owner` | Run ID, keys, revisions, hash/field diff, timestamps, ticket. | Enables investigation, remediation, and audit. |

### 10.1. Actions by State

| Status | Appropriate Handling |
| --- | --- |
| `MATCH` | Record pass for that specific comparison; proceed with other accuracy/validity controls. |
| `PENDING_GRACE` | Report pending count; re-check after expiration, do not treat as PASS or final error. |
| `STALE_REPLICA` | Alert on lag, inspect CDC/queue/consumer, backfill missing revisions. |
| `MISSING_REPLICA` | Reconcile manifest/source keys; inspect initial load, tombstones, and dead-letter queues. |
| `FIELD_CONFLICT` | Inspect raw payloads, mapping/version, transforms, and event ordering; quarantine or block impacted subset if high-risk. |
| `SNAPSHOT_VERSION_CONFLICT` | Verify snapshot consistency and revision reference frame; never arbitrarily pick one side as right. |
| `UNKNOWN_CONTEXT` / `INVALID_FIELDS` | Check completeness, validity, keys, and metadata; do not hide from dashboards. |
| `CHECK_ERROR` | Bounded retry or keep unverified status; never assign PASS. |

For example, search may serve slightly stale results for a few minutes, whereas **the payment ledger must never create erroneous money transfers from unreconciled data**. Actions must follow downstream impact: alert, flag stale, hold a partition, quarantine records, or block publication at critical boundaries. High severity does not automatically mean halting the entire system.

## 11. Monitoring and Investigating Consistency Defects in Pipelines

### 11.1. Dashboard Metrics to Publish

| Metric | Calculation / Unit | Alert Signal |
| --- | --- | --- |
| `aligned_content_match_pct` | MATCH / (MATCH + FIELD_CONFLICT) at same revision, complete fields. | Applied version has content differing from source. |
| `mature_end_to_end_match_pct` | MATCH / post-grace set per policy. | Low due to missing/stale/conflict or unverified; break down components. |
| `replica_missing_count` | Source keys absent in replica after grace. | Initial load/CDC lost data. |
| `stale_replica_count` | Source keys with lower target revision after grace. | Stuck consumer, sequence gap, or backlog. |
| `field_conflict_count` | Pairs with same revision yet conflicting canonical data. | Wrong mapping, buggy transform, corruption, or source contract change. |
| `pending_grace_count` | Keys still within allowed window. | Sustained rise warns of backlog about to breach SLA. |
| `extra_replica_keys` | Replica keys outside compared source set. | Unapplied tombstone or scope mismatch. |
| `replication_lag_p95` | 95th percentile time from source commit to apply; only on rows with valid apply timestamp. | Prolonged lag before becoming stale. |
| `no_data / comparison_check_error` | Source expected to have data but empty, or check failed to run. | Artificially clean metrics because nothing was checked. |

**Do not compute p95 of NULL timestamps as zero duration.** Unapplied records must stay in separate pending/missing groups. If p95 lag across the entire population is required, use censored-observation conventions or appropriate backlog metrics rather than mixing them into observed lag.

### 11.2. Investigating in a Reproducible Sequence

~~~mermaid
flowchart TD
    A[Lock scope, grain, key, and as-of] --> B[Check snapshot/watermark and mapping]
    B --> C{Both sides have context and same revision?}
    C -->|No - missing| D[Reconcile source/replica IDs]
    C -->|No - older version| E[Check grace, lag, CDC, and queue]
    C -->|Yes| F[Compare canonical status, amount, currency]
    F -->|Match| G[MATCH: continue monitoring]
    F -->|Differ| H[FIELD_CONFLICT: preserve payload and field diff]
    D --> I[Distinguish pending, missing, extra key/tombstone]
    E --> J[Distinguish pending vs overdue stale]
    H --> K[Check attribute owner, mapping, and transform logs]
    I --> L[Fix source/consumer, idempotent replay]
    J --> L
    K --> L
    L --> M[Re-compare at aligned revision and verify coverage]
    M --> N[Close incident after owner confirmation]
~~~

Operational steps:

1. **Preserve raw evidence:** `run_id`, rule version, source, tenant, IDs, source revision, applied revision, event/commit/applied time, snapshot/as-of, raw and canonical values or secure references.
2. **Identify discrepancy type before fixing:** missing row, stale, canonical conflict, bad mapping, duplicate, snapshot error, or missing query permission on source.
3. **Find root cause:** out-of-order CDC, consumer restart, dead-letter, schema evolution, wrong-grain join, missing metadata, mismatched update timing, or valid business state transition.
4. **Fix at the right place:** mapping if transform is wrong, source system if raw data is wrong, CDC/consumer if revision was skipped; do not patch replica over without fixing the defect source.
5. **Idempotent replay:** verify keys, revisions, and tombstones; prevent duplicate capture processing or overwriting newer versions with older ones.
6. **Reconcile and close conditionally:** verify counts, versions, canonical values, downstream behavior, and owner sign-off.

### 11.3. Do Not "Achieve 100%" by Filtering Out Hard Data

The following actions boost metrics without genuine improvement:

- Using `INNER JOIN` on two tables and **dropping IDs missing on one side** without reporting coverage.
- Removing stale groups before computing and reporting the overall match rate.
- Measuring only rows with `source_revision` present while letting rows missing revisions disappear.
- Counting CDC events instead of **logical keys**, letting retries inflate the denominator.
- Extending grace from 5 minutes to 1 hour without justification, then claiming errors dropped.
- Merging `PENDING_GRACE`, `NOT_APPLICABLE`, or approved exemptions into PASS.

Every metric must disclose **numerator, denominator, excluded states, data cutoff, and trustworthiness of the reference source**.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Comparing raw statuses of two systems with `=`. | False alarms when two words share meaning. | Map to versioned canonical statuses. |
| Joining order directly to multiple captures. | Multiplies rows, wrong total amount. | Aggregate to order grain, check payment IDs separately. |
| Comparing live OLTP snapshot with yesterday's batch warehouse. | Timing-induced mismatch. | Lock consistent as-of and watermarks. |
| Using current timestamp alone to judge all replicas right/wrong. | Ignores latency SLA and revision ordering. | Compare source revision, applied revision, and approved lag window. |
| Using source last-update to reset grace of a record never seen at target. | Masks long-missing data. | For missing records, measure from `first_expected_at` or manifest first-seen. |
| Treating lower revision as wrong content. | Mixes staleness with semantic conflict. | Compare values only after aligning versions; report stale separately. |
| Comparing version numbers between two independent systems. | Groundless "ahead/behind" verdicts. | Use one authoritative source revision/LSN axis. |
| Taking MAX status/amount when source has duplicates. | Masks reference conflicts and corrupts values. | Check uniqueness and versions before joining. |
| Using `COALESCE(amount, 0)` on missing values. | Turns missing data into 0 and creates false matches. | Separate `INVALID_FIELDS`/`MISSING` statuses. |
| Ignoring tombstones and soft-deletes. | False extra-key alerts or leaving deleted data alive. | Retention/delete contract and tombstone reconciliation. |
| Collapsing all source errors into one consistency rate. | Hides missing vs stale vs conflict vs check errors. | Explicit state labels, breakdown tables, multiple metrics. |
| Treating matching values across two sources as accuracy. | Both sides could be wrong together. | Verify against each attribute's source of truth. |

## 13. Practice Exercises

An e-commerce system has **10,000 source order keys** in a locked `as_of` snapshot; its search replica updates asynchronously with an operational SLA of **up to 5 minutes** after source changes. Key uniqueness and source revisions have been verified.

Result set:

- **9,800** keys have the same revision and matching status/amount/currency.
- **20** keys have the same revision yet at least one canonical value differs.
- **60** keys have a lower replica revision than source and are past the 5-minute grace.
- **40** keys are not yet in the replica and are overdue since first expected.
- **80** keys remain within the valid sync window.
- Among the 20 `FIELD_CONFLICT` rows, **15** belong to source POS, which has only **200 orders**.
- A CDC change for O-77 had revision **12** and status `PAID`, yet after receiving a delayed revision **11** event, the consumer overwrote it back to `PENDING`.
- A source record has `order_total = 700 VND` and two captures `400 VND` and `300 VND`; both captures are unique and successful.

**Questions**

1. Compute `aligned_content_match_pct` and `mature_end_to_end_match_pct` per the lesson's definitions. Are these two percentages interchangeable?
2. How many **actual FIELD_CONFLICT cases** exist on aligned-revision pairs? How many **stale or missing past SLA** cases exist?
3. Compute the `FIELD_CONFLICT` rate for the POS segment across all 200 POS orders per the facts. Why must this segment be inspected rather than looking only at 20/10,000?
4. Why did O-77 break? Propose a Java/consumer control to prevent lower-revision events from overwriting higher revisions.
5. Is the 700 VND order with two captures of 400 and 300 VND consistent under the illustrative contract? Why would directly joining each capture draw the wrong conclusion?
6. If an order **created 2 minutes ago** is not yet in the replica, should it be labeled overdue `MISSING_REPLICA`? What if it was **created 30 minutes ago yet just updated 1 minute ago**?
7. If two different systems both report `PAID`, can you conclude the order was accurately paid? What additional checks are needed?
8. Propose at least **three dashboard metrics** and **two conditions before lifting a publish block** after a replication outage.

### Suggested Answers

1. Content match among same-revision pairs = \(9,800/(9,800+20)\approx\mathbf{99.80\%}\). End-to-end match on post-grace set = \(9,800/(10,000-80)\approx\mathbf{98.79\%}\). One metric measures aligned content while the other also reflects overdue missing/stale records; **they are not interchangeable**.
2. There are **20 FIELD_CONFLICT** cases on aligned versions; **60 STALE_REPLICA + 40 MISSING_REPLICA = 100** cases failing freshness/coverage SLAs. **80 PENDING_GRACE** must be monitored rather than marked PASS.
3. \(15/200=\mathbf{7.5\%}\) of POS orders have conflicts, whereas 20/10,000 is **0.2%** system-wide. The POS source has a severe localized issue easily masked by overall rates.
4. The consumer applied event **11 after 12** by arrival time (*last arrival wins*), reverting data to `PENDING`. It must compare `source_revision` and reject/log stale events or use controlled reprocessing; never overwrite newer state with a lower revision.
5. **Yes**, if the contract permits multiple successful captures for the same order, \(400+300=700\) VND, same VND currency, and no refunds/chargebacks. You must `GROUP BY tenant_id, order_id` before joining; comparing individual captures of 400 or 300 against 700 creates false mismatches.
6. An order first expected 2 minutes ago is still in **PENDING_GRACE**. An order expected 30 minutes ago and still missing **is overdue**, even if the source just updated 1 minute ago; for missing records, grace must be measured from **first_expected_at**.
7. **Not necessarily.** Two representations both saying `PAID` only show status consistency. Confirming reality requires the authoritative ledger/billing source, captured amounts, keys, currency, and version/time reconciliation.
8. Examples: `FIELD_CONFLICT` by source, `STALE_REPLICA` and p95 lag, `MISSING_REPLICA`/coverage, `PENDING_GRACE`, `CHECK_ERROR`, and extra keys. Lift the block when **the replica has caught up to the required watermark/revision** and **re-checks of content, coverage, tombstones, and downstream consumption points** meet owner-approved thresholds; preserve evidence and continue monitoring for recurrence.

## Key Takeaways

- **Consistency** is adherence to constraints across **fields, tables, systems, and replicas**, not necessarily string equality.
- Accurate comparisons require locking **grain, keys, mappings, units, statuses, source of truth, snapshot/as-of, and watermarks**.
- **FIELD_CONFLICT**, **STALE_REPLICA**, **MISSING_REPLICA**, **PENDING_GRACE**, **UNKNOWN_CONTEXT**, and **CHECK_ERROR** are distinct states; never collapse them to manufacture a pretty metric.
- For CDC replicas, track **source revision, applied revision, first-expected timestamp, lag, ordering, retries, and tombstones**; compare values only when both sides are genuinely at the same version.
- Inter-table reconciliation must handle **one-to-many relationships and key uniqueness** before computing amounts or statuses; matching data in one table does not prove completeness and accuracy across the entire process.
- In `DATA_QUALITY`, SQL and Java support constraint checking, anomaly detection, and pipeline monitoring; remediation workflows must preserve raw data, investigate the right source, perform idempotent replays, and verify before publishing data.
