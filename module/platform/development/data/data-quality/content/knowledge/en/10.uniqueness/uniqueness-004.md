# Checking Uniqueness by Composite Keys and Partitions

An order-processing pipeline may receive two rows carrying the same order code `O-105` with **no error whatsoever**: the two rows may belong to two different sellers, two independent code-issuing sources, two different line items, or two daily snapshots. Conversely, if **the exact same order line** is written twice within **the same scope that should contain only one row**, total quantities and revenue can be doubled even though every individual value is valid.

In the **Uniqueness** chapter of the **DATA_QUALITY** module, this lesson covers how to define and test uniqueness **by composite key and by partition**. Learners practice data profiling, rule/metric design, PostgreSQL SQL, Java, pipeline monitoring, anomaly detection, and error-record handling. Uniqueness is one of the six quality dimensions alongside **completeness, validity, accuracy, consistency, and timeliness**; it cannot be evaluated merely by checking whether a single column repeats.

> **Principle:** Two records can only be called "duplicates" after defining the **unit of observation, business key, time scope, partitions, and versioning policy**. `DISTINCT` or a single `UNIQUE` constraint cannot replace the business definition.

## 1. Learning Objectives

After completing this lesson, you can:

1. Distinguish physical keys, business keys, composite keys, event keys, and keys used for idempotency.
2. Determine when uniqueness applies **within a snapshot/partition** versus when it must be checked **across partitions or all history**.
3. Properly handle `NULL`, empty strings, case normalization, and schema changes when constructing keys.
4. Write SQL to detect duplicate key groups, **excess rows**, and **affected rows** without miscounting.
5. Understand the limitations of unique constraints in PostgreSQL partitioned tables and design complementary global uniqueness checks.
6. Combine uniqueness checks with record-preservation reconciliation, retry/CDC detection, and conflict-resolution policies.
7. Use Java 17+ to evaluate composite keys, store evidence, and implement `PASS/WARN/BLOCK` per use case.

## 2. Defining "One Unique Record" Starts with Grain

**Grain** is what **one row** represents. For example:

| Dataset | One Row Represents | Scope and Candidate Key |
|---|---|---|
| `order_line_snapshot` | One line item of an order in a **daily snapshot** | `(snapshot_date, tenant_id, source_system, order_id, line_no)` |
| `order_events` | One **immutable emitted event** from a source | `(tenant_id, source_system, event_id)` across **all history** |
| `customer_current` | Current state of one customer within a tenant | `(tenant_id, customer_id)` |
| `customer_history` (SCD Type 2) | One effective version of a customer | `(tenant_id, customer_id, valid_from)`; also check non-overlapping effective intervals |
| `payment_entries` | One payment ledger entry; multiple entries may exist per order | `(provider_id, ledger_entry_id)`, **not** `order_id` alone |

Thus, two payment events sharing `order_id` are not necessarily duplicates; an order may have multiple payments or refunds. However, two line items sharing `tenant_id`, `source_system`, `order_id`, `line_no`, and `snapshot_date` in a one-row-per-line snapshot model are anomalous.

### 2.1. Five Types of Keys to Distinguish

- **Technical key (`source_row_id`):** identifies an ingested row; aids traceability. Two redeliveries of the same entity may receive two different `source_row_id` values.
- **Business key (`order_id`, `line_no`):** identifies a business entity per the contract.
- **Composite key:** combination of multiple fields required for uniqueness, e.g., `(tenant_id, source_system, order_id, line_no)`.
- **Event key (`event_id`):** identifies an action or source notification; one order can have many distinct events.
- **Idempotency key:** identifies an operation/input unit so a retry does not produce a new outcome. May match the event key, but must be explicitly defined by contract.

**Do not substitute a business key with a technical key generated anew on every load.** If each duplicate row is automatically assigned a distinct `row_id`, a unique constraint on `row_id` always passes while revenue still gets double-counted.

## 3. Uniqueness Scope: Same Day, Same Source, or All History?

A rule should be documented explicitly:

```text
unique_key = (snapshot_date, tenant_id,
              source_system, order_id, line_no)

valid_scope = each completed snapshot_date
dedup_scope = only rows in the same snapshot and with the same key definition
```

This means:

- Same `order_id` across **two tenants** is not automatically a duplicate.
- Same `order_id` from **two independent sources** is not automatically a duplicate if order code namespaces are per-source.
- Same `order_id` with `line_no=1` and `line_no=2` on the same day are **two valid line items**.
- Same line-item key **yesterday and today** can be valid because those are **two different snapshots**.
- Same full key appearing **twice in one snapshot** is an error under this example's contract.

For `order_events`, the story differs: if `event_id` means **a single source event unique over its full lifecycle**, a record appearing in Monday's partition and reloaded in Tuesday's partition is still a **history-wide duplicate event**. Checking each partition alone will miss it.

### 3.1. Physical Partitioning Does Not Automatically Define Business Scope

PostgreSQL partitioning by `snapshot_date` is a way to organize storage, optimize queries, and manage lifecycle. It **does not prove** that business uniqueness only needs to hold within one day. Scope must be decided by the data contract.

Conversely, if the contract specifies keys are unique only **within each day**, combining all days and running `GROUP BY order_id` will generate floods of false alerts. First specify **grain and scope**; only then choose partition design and SQL.

## 4. Composite Keys and Edge Cases

### 4.1. `NULL` and Blank Values

For a key consisting of `(tenant_id, source_system, order_id, line_no)`:

- `NULL` in **any required field** must be measured as a **missing key**, never automatically treated as a valid key.
- `order_id = ''` or whitespace-only strings can be treated as missing after `BTRIM` if the contract permits normalization.
- `line_no=0` or negative values must be rejected if line numbers start at 1.
- Never use `COALESCE(order_id,'UNKNOWN')` to build keys: multiple orders with unknown codes get collapsed into one fake "entity."

In PostgreSQL, a standard `UNIQUE` constraint **permits multiple `NULL` values** because `NULL` is treated as distinct in default uniqueness checks. PostgreSQL 15+ supports `UNIQUE NULLS NOT DISTINCT` when `NULL` values must be treated as equal in a constraint. However, for **required business keys**, the right solution is usually **`NOT NULL` + blank/validity checks**; do not use `NULLS NOT DISTINCT` as an excuse to legitimize missing data.

### 4.2. Normalize Before or After Comparing Keys?

Are `' O-100 '` and `'O-100'` the same order? Are `'ab12'` and `'AB12'` the same code? The answer depends on the source contract:

| Rule | Appropriate When | Risk If Misused |
|---|---|---|
| `BTRIM(order_id)` | Leading/trailing whitespace is meaningless noise | May alter codes that the provider genuinely distinguishes |
| `LOWER(order_id)` | IDs are defined as **case-insensitive** | Merges two entities if IDs are actually case-sensitive |
| Agreed Unicode normalization | Source has equivalent character encodings per contract | May lose meaningful differences or create false duplicates |
| Concatenating with `\|` | Only for display/debugging | Ambiguous if field values contain the same delimiter |

**Never use raw string concatenation** like `tenant_id || '|' || order_id` as the primary reconciliation key without safe escaping/encoding: two distinct tuples can produce the same string. In SQL, `GROUP BY` individual columns; in Java, use a **record/key object** with separate fields.

### 4.3. A "Duplicate" Row Can Have Conflicting Content

Two rows sharing a key may be:

1. **Exact physical duplicates** caused by retries.
2. Same key yet differing in amount, status, or update timestamp.
3. Two valid versions of the same entity in a CDC stream, erroneously loaded into a snapshot table.
4. One valid row and a subsequent correction record, requiring a version-selection policy.

A `SELECT DISTINCT *` query only removes rows identical across every column; it **does not resolve records with the same key but conflicting content**. And `DISTINCT ON (business_key)` picks an arbitrary row unless backed by a reliable ordering rule, potentially hiding financial bugs.

## 5. Practice Dataset: Line-Item Snapshots

Suppose PostgreSQL has the table:

```sql
-- Illustrative structure, constraints not yet applied as raw data profiling is needed.
CREATE TABLE order_line_snapshot (
    snapshot_date DATE,
    source_row_id TEXT,
    tenant_id TEXT,
    source_system TEXT,
    order_id TEXT,
    line_no INTEGER,
    amount_vnd NUMERIC(18,2),
    source_updated_at TIMESTAMPTZ,
    ingested_at TIMESTAMPTZ
);
```

**Data contract for the lesson:**

1. One row is one line item in a daily snapshot under the confirmed business timezone.
2. `snapshot_date` is the **snapshot date**, distinct from ingestion timestamp `ingested_at`. A row reloaded the next day still belongs to the **original snapshot**; do not change `snapshot_date` to the rerun date.
3. `tenant_id`, `source_system`, and `order_id` must be non-empty; `line_no > 0`; `source_row_id` uniquely identifies the **input row** within each snapshot and is kept for traceability.
4. The business key must be unique by `(snapshot_date, tenant_id, source_system, order_id, line_no)`. In this example, `order_id` is **case-sensitive** while permitting trimming of leading/trailing whitespace; other conventions require a separate rule version.
5. The snapshot must be complete before official evaluation. `BACKFILL` batches must be compared against the original snapshot, not merged as a new day.
6. If duplicate records differ in `amount_vnd`, do not blindly pick the latest row by `ingested_at`; consult the authoritative source or approved versioning policy.

Identification examples:

| `snapshot_date` | `tenant_id` | `source_system` | `order_id` | `line_no` | Conclusion |
|---|---|---|---|---:|---|
| 2026-12-10 | T1 | WEB | O-100 | 1 | First valid row |
| 2026-12-10 | T1 | WEB | O-100 | 2 | **Not duplicate**: different line item |
| 2026-12-10 | T1 | WEB | O-100 | 1 | **Duplicate** of first row |
| 2026-12-10 | T2 | WEB | O-100 | 1 | **Not duplicate**: different tenant |
| 2026-12-10 | T1 | PARTNER | O-100 | 1 | **Not duplicate** if IDs have per-source namespaces |
| 2026-12-11 | T1 | WEB | O-100 | 1 | **Not duplicate** in a daily snapshot model |
| 2026-12-10 | T1 | WEB | `NULL` | 1 | **Missing key**, cannot be used to pass uniqueness |
| 2026-12-10 | T1 | WEB | O-100 | 0 | **Invalid `line_no`**, handle separately |

These examples use the same `O-100` code while differing in **grain or scope**. Computing metrics by `order_id` alone would falsely flag many valid rows as duplicates.

## 6. PostgreSQL: Checking Keys Before Measuring Duplicates

### 6.1. Profiling Required Key Fields

Before counting duplicates, determine how many rows are **ineligible to form a key**:

```sql
-- $1: start date (inclusive), $2: end date (exclusive)
WITH scoped AS (
    SELECT
        snapshot_date,
        source_row_id,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(order_id), '') AS order_key,
        line_no
    FROM order_line_snapshot
    WHERE snapshot_date >= $1::date
      AND snapshot_date <  $2::date
)
SELECT
    snapshot_date,
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (
        WHERE source_row_id IS NULL
           OR BTRIM(source_row_id) = ''
    ) AS missing_source_row_ids,
    COUNT(*) FILTER (
        WHERE tenant_key IS NULL
           OR source_key IS NULL
           OR order_key IS NULL
           OR line_no IS NULL
           OR line_no <= 0
    ) AS invalid_business_key_rows,
    COUNT(*) FILTER (
        WHERE tenant_key IS NULL
    ) AS missing_tenant_ids,
    COUNT(*) FILTER (
        WHERE source_key IS NULL
    ) AS missing_source_systems,
    COUNT(*) FILTER (
        WHERE order_key IS NULL
    ) AS missing_order_ids,
    COUNT(*) FILTER (
        WHERE line_no IS NULL OR line_no <= 0
    ) AS invalid_line_numbers
FROM scoped
GROUP BY snapshot_date
ORDER BY snapshot_date;
```

**Notes:**

- The query uses `WHERE snapshot_date >= ...`, so it **cannot see rows where `snapshot_date IS NULL`**. Separate completeness/routing checks for the partition field are needed at the raw landing zone.
- If a key column is blank, the row still counts as **invalid key** even if a subsequent `GROUP BY` on `NULL` fields would lump missing rows into one group.
- Because `snapshot_date` defines the partition, a day with **zero rows** will not appear in the `GROUP BY` output; compare against snapshot schedules/manifests to detect a completely missing partition.

### 6.2. Counting Duplicate Key Groups and Excess Rows

Count duplicates only over **valid keys**, within the same day and under the same normalization definition:

```sql
WITH eligible AS (
    SELECT
        snapshot_date,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(order_id), '') AS order_key,
        line_no
    FROM order_line_snapshot
    WHERE snapshot_date >= $1::date
      AND snapshot_date <  $2::date
),
key_groups AS (
    SELECT
        snapshot_date, tenant_key, source_key, order_key, line_no,
        COUNT(*) AS occurrences
    FROM eligible
    WHERE tenant_key IS NOT NULL
      AND source_key IS NOT NULL
      AND order_key IS NOT NULL
      AND line_no > 0
    GROUP BY
        snapshot_date, tenant_key, source_key, order_key, line_no
)
SELECT
    snapshot_date,
    COUNT(*) AS distinct_business_keys,
    COUNT(*) FILTER (WHERE occurrences > 1)
        AS duplicated_key_groups,
    COALESCE(
        SUM(occurrences - 1) FILTER (WHERE occurrences > 1), 0
    ) AS duplicate_excess_rows,
    COALESCE(
        SUM(occurrences) FILTER (WHERE occurrences > 1), 0
    ) AS rows_in_duplicated_groups,
    SUM(occurrences) AS eligible_rows
FROM key_groups
GROUP BY snapshot_date
ORDER BY snapshot_date;
```

The three counts are **not equivalent**:

- **`duplicated_key_groups`:** how many key combinations appear more than once.
- **`duplicate_excess_rows`:** for each key with `n` rows, the excess is `n-1`; this is the physical row count above one row per key.
- **`rows_in_duplicated_groups`:** all rows belonging to groups that have duplicates (including the original row). It is typically larger than the excess row count.

For example, one key with **4 rows** and two other keys each with **2 rows**:

```text
Duplicate key groups:        3
Rows in duplicate groups:    4 + 2 + 2 = 8
Excess rows:                 (4-1) + (2-1) + (2-1) = 5
```

Never call **8** "excess rows" and never call **5** "duplicate key groups." Every metric must clearly define numerator, denominator, grain, and group.

### 6.3. Tracing Specific Keys and Concrete Evidence

```sql
WITH normalized AS (
    SELECT
        snapshot_date,
        source_row_id,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(order_id), '') AS order_key,
        line_no,
        amount_vnd,
        source_updated_at,
        ingested_at
    FROM order_line_snapshot
    WHERE snapshot_date = $1::date
),
flagged AS (
    SELECT
        *,
        COUNT(*) OVER (
            PARTITION BY
                snapshot_date, tenant_key, source_key, order_key, line_no
        ) AS occurrences
    FROM normalized
    WHERE tenant_key IS NOT NULL
      AND source_key IS NOT NULL
      AND order_key IS NOT NULL
      AND line_no > 0
)
SELECT
    snapshot_date, tenant_key, source_key, order_key, line_no,
    source_row_id, amount_vnd, source_updated_at, ingested_at,
    occurrences
FROM flagged
WHERE occurrences > 1
ORDER BY
    tenant_key, source_key, order_key, line_no,
    source_updated_at NULLS LAST,
    ingested_at NULLS LAST,
    source_row_id;
```

Send results to an **access-controlled investigation/quarantine area**; do not put sensitive transaction keys into high-cardinality metric labels. Compare `amount_vnd`, `source_updated_at`, retry logs, and event IDs to distinguish **identical copies** from **content conflicts**.

When querying very large datasets, filter by the partition and source under investigation and leverage appropriate indexes. `COUNT(*) OVER` can be memory-intensive; using `GROUP BY` to build a duplicate-key list and joining back may suit the execution plan better.

### 6.4. Counting by Source Without Altering the Key

To learn which source produces the most excess rows, keep the full business key **inside the inner group**, then aggregate by source afterward:

```sql
WITH groups AS (
    SELECT
        snapshot_date,
        NULLIF(BTRIM(tenant_id), '') AS tenant_key,
        NULLIF(BTRIM(source_system), '') AS source_key,
        NULLIF(BTRIM(order_id), '') AS order_key,
        line_no,
        COUNT(*) AS occurrences
    FROM order_line_snapshot
    WHERE snapshot_date = $1::date
    GROUP BY
        snapshot_date,
        NULLIF(BTRIM(tenant_id), ''),
        NULLIF(BTRIM(source_system), ''),
        NULLIF(BTRIM(order_id), ''),
        line_no
)
SELECT
    source_key,
    COALESCE(SUM(occurrences - 1), 0)
        AS duplicate_excess_rows,
    COUNT(*) FILTER (WHERE occurrences > 1)
        AS duplicated_key_groups
FROM groups
WHERE tenant_key IS NOT NULL
  AND source_key IS NOT NULL
  AND order_key IS NOT NULL
  AND line_no > 0
GROUP BY source_key
ORDER BY duplicate_excess_rows DESC;
```

If you drop `tenant_key`, `order_key`, or `line_no` from the inner `GROUP BY` here, the measurement becomes **a different rule** and can misclassify valid rows. To break down further by `region`, `app_version`, ingestion time, or tenant, clarify whether those attributes are **analysis dimensions** or **entity-identifying components**.

## 7. Within-Partition vs. Cross-Partition Uniqueness

### 7.1. Daily Snapshots: Keys Including Date Are Valid

For `order_line_snapshot`, having the same line-item key appear on two different dates is **valid under the stated contract**. Duplicate-counting queries must include `snapshot_date`.

A common mistake:

```sql
-- WRONG for a daily snapshot model:
SELECT order_id, COUNT(*)
FROM order_line_snapshot
GROUP BY order_id
HAVING COUNT(*) > 1;
```

This query mixes tenants, sources, line items, and multiple days. It does not measure uniqueness at the table's grain. The right query must use the full composite key, or compute duplicate flags with `PARTITION BY` covering all components.

### 7.2. Event Streams: Cross-Day Duplicates Are Still Duplicates

Now consider a different table:

```text
order_events(
    event_date DATE,
    tenant_id TEXT,
    source_system TEXT,
    event_id TEXT,
    order_id TEXT,
    event_type TEXT,
    payload_hash TEXT,
    ingested_at TIMESTAMPTZ
)
```

Suppose the source guarantees `(tenant_id, source_system, event_id)` is a **unique event code across all history**, independent of `event_date`. If the same event lands in the 12/10 and 12/11 partitions due to retries or mispartitioning, **each partition may individually pass uniqueness** while full history fails.

```sql
-- Full historical scope must be checked per contract.
-- Ensure required key columns have been checked for NOT NULL/blank.
SELECT
    tenant_id,
    source_system,
    event_id,
    COUNT(*) AS occurrences,
    COUNT(DISTINCT event_date) AS distinct_event_dates,
    MIN(event_date) AS first_partition,
    MAX(event_date) AS last_partition
FROM order_events
WHERE tenant_id IS NOT NULL
  AND source_system IS NOT NULL
  AND event_id IS NOT NULL
GROUP BY tenant_id, source_system, event_id
HAVING COUNT(*) > 1
ORDER BY occurrences DESC;
```

**Scanning only the last 7 days does not prove history-wide uniqueness.** A duplicate of an old event from 6 months ago would be missed. To enforce this at scale, maintain an **event-key registry**, a global index via an appropriate architecture, or scheduled historical reconciliation checks with explicit retention policies.

If `event_date` is derived from `event_at` by business date, check whether events were routed to the wrong partition:

```sql
-- If the contract defines dates in Vietnam time:
SELECT
    event_id, event_date, event_at,
    (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE
        AS expected_event_date
FROM order_events
WHERE event_at IS NOT NULL
  AND event_date IS DISTINCT FROM
      (event_at AT TIME ZONE 'Asia/Ho_Chi_Minh')::DATE;
```

The query above assumes `order_events` actually has `event_at TIMESTAMPTZ`, though it is omitted from the simplified diagram above. If partitioned by **ingestion date** rather than event date, do not apply this rule. Never adjust partition dates before confirming the timezone contract and backfill policy.

### 7.3. UNIQUE Constraint Limitations in PostgreSQL Partitioned Tables

PostgreSQL supports `UNIQUE`/`PRIMARY KEY` constraints on partitioned tables with a condition: **all partition key columns must be included in the constraint** (and the partition key design must comply with PostgreSQL restrictions). With RANGE partitioning by `event_date`, you can declare:

```sql
-- Illustrating a new table; do not run on an existing populated table.
CREATE TABLE order_events_partitioned (
    event_date DATE NOT NULL,
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT
) PARTITION BY RANGE (event_date);

ALTER TABLE order_events_partitioned
ADD CONSTRAINT uq_event_per_date
UNIQUE (event_date, tenant_id, source_system, event_id);
```

This constraint guarantees **a full key does not repeat within the same day** (when partitions are configured properly), but **does not prevent** the same `(tenant_id,source_system,event_id)` across **two different days**. It cannot replace the all-history uniqueness requirement of `event_id`.

To enforce history-wide uniqueness, design options to consider include:

- **Centralized registry:** an `event_id_registry` table with `PRIMARY KEY(tenant_id,source_system,event_id)`, written **in the same transaction** as the accept/emit decision. Must handle retries, rollbacks, and content conflicts.
- **Partitioning by the appropriate key:** in certain hash-partitioning designs on the key, partitions co-locate rows by the target unique code, though keys and constraints still require proper design; do not assume every partition schema supports global uniqueness.
- **Centralized check on ingestion + historical audits:** suitable for lakehouse systems lacking global unique indexes; detection latency and divergence handling must be explicitly documented.

Simple registry example:

```sql
CREATE TABLE event_id_registry (
    tenant_id TEXT NOT NULL,
    source_system TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_hash TEXT NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (tenant_id, source_system, event_id)
);
```

When using `INSERT ... ON CONFLICT DO NOTHING`, a skipped insert can be either a **retry with the same payload** or a **same-ID conflict with different content**. You must query back `payload_hash` and consult source policy to distinguish them; do not treat every conflict as "already processed." Registry writes and primary data writes must coordinate transactions and idempotency properly, never letting the registry succeed while primary data fails and blocks retries.

## 8. CDC, Updates, and Retries: Do Not Mislabel Valid Records

In a **Change Data Capture (CDC)** stream, one order may have versions:

| `order_id` | `operation` | `source_version` | `event_id` |
|---|---|---:|---|
| O-200 | INSERT | 1 | E-1 |
| O-200 | UPDATE | 2 | E-2 |
| O-200 | UPDATE | 3 | E-3 |

These three rows are **not three duplicate event records**, because each `event_id` is distinct. In an event log, they are three valid events if `event_id` is unique. In `customer_current`/`order_current`, there is typically **one row per entity key**; the pipeline must select the final version per a trusted policy and load idempotently.

**Common mistake:** `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ingested_at DESC) = 1` and calling it "cleaning duplicates." `ingested_at` is merely receipt time and may not reflect source update ordering: a late retry of an older version can overwrite a newer version.

If a monotonic, trustworthy `source_version` exists:

```sql
WITH versions AS (
    SELECT
        tenant_id, source_system, order_id, event_id,
        source_version, source_updated_at, ingested_at,
        ROW_NUMBER() OVER (
            PARTITION BY tenant_id, source_system, order_id
            ORDER BY source_version DESC, event_id DESC
        ) AS rn
    FROM order_cdc_events
    WHERE batch_id = $1
)
SELECT *
FROM versions
WHERE rn = 1;
```

This is **only an illustration** of version selection: ensure `source_version` is complete, monotonic, and conflict-free; `event_id` may serve as a secondary tie-breaker only when guaranteed stable with proper semantics by the source. If two events share `source_version` yet differ in content, report **CONFLICTING_VERSION** rather than letting lexicographical `event_id` order hide the bug.

**Deduplication differs from conflict resolution**:

- *Dedup*: removes repeated receipts of the **exact same input unit** once verified equivalent.
- *Conflict resolution*: determines which record is authoritative when **the same key carries differing values**.
- *Compaction*: builds a latest-state table from a valid stream of events.

These three processes require distinct rules, evidence, and versions; they cannot be collapsed into a single `DISTINCT`.

## 9. Source → Accepted → Fact Reconciliation

A system may handle duplicates properly at intake yet still **multiply rows during a JOIN** after staging. Therefore, measure at every boundary:

```text
Source events
  │
  ├─► check required and valid keys
  │
  ├─► duplicate / conflict groups ──► quarantine + reason_codes
  │
  └─► accepted rows
            │
            ├─► JOIN/transform
            ▼
         fact rows ─────────────► consumer/report
            │                         │
            └─► reconcile key sets, amounts, row totals, SLA
```

For a snapshot model, if **each accepted row must yield exactly one fact row**, three invariants hold:

1. Each valid source key is routed **exactly once** to accepted or quarantine.
2. Each accepted key reaches the fact table **exactly once** at the published fact grain.
3. No key outside the accepted set is fabricated in the fact table (unless governed by an **explicitly approved data-generation rule**).

Example checking occurrence counts of accepted keys in the fact table:

```sql
WITH accepted_keys AS (
    SELECT
        snapshot_date, tenant_id, source_system, order_id, line_no,
        COUNT(*) AS accepted_n
    FROM accepted_order_lines
    WHERE snapshot_date = $1::date
    GROUP BY
        snapshot_date, tenant_id, source_system, order_id, line_no
),
fact_keys AS (
    SELECT
        snapshot_date, tenant_id, source_system, order_id, line_no,
        COUNT(*) AS fact_n
    FROM fact_order_lines
    WHERE snapshot_date = $1::date
    GROUP BY
        snapshot_date, tenant_id, source_system, order_id, line_no
)
SELECT
    a.tenant_id, a.source_system, a.order_id, a.line_no,
    a.accepted_n,
    COALESCE(f.fact_n, 0) AS fact_n
FROM accepted_keys AS a
LEFT JOIN fact_keys AS f
  ON f.snapshot_date = a.snapshot_date
 AND f.tenant_id = a.tenant_id
 AND f.source_system = a.source_system
 AND f.order_id = a.order_id
 AND f.line_no = a.line_no
WHERE a.accepted_n <> 1
   OR COALESCE(f.fact_n, 0) <> 1;
```

This query catches duplicate accepted rows, missing fact rows, or multiplied fact rows for **keys present in accepted**. To check for **orphan facts**, run a reverse anti-join (fact → accepted). Check for `NULL` keys before joining because `=` does not match `NULL`. If key normalization differs across layers, apply the exact same normalization logic version before reconciling.

A one-to-many JOIN can inflate row counts even when source keys do not duplicate. If a lookup table stores multiple versions, add effective-time conditions and verify lookup uniqueness instead of slapping `DISTINCT` onto the fact table to mask row multiplication.

## 10. Java 17+: Checking Composite Keys per Snapshot

The self-contained Java example below checks snapshot rows before publication, separating **invalid keys** from **excess rows caused by duplicate keys**. `record SnapshotKey` structures each field separately, avoiding collision-prone string concatenation.

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

public final class CompositeUniquenessCheck {
    public record OrderLine(
        LocalDate snapshotDate,
        String sourceRowId,
        String tenantId,
        String sourceSystem,
        String orderId,
        Integer lineNo
    ) {}

    public record SnapshotKey(
        LocalDate date,
        String tenant,
        String source,
        String order,
        int lineNo
    ) {}

    public record TraceKey(
        LocalDate date,
        String tenant,
        String source,
        String sourceRowId
    ) {}

    public record Profile(
        long checkedRows,
        long invalidKeyRows,
        long duplicateTraceRows,
        long duplicateExcessRows,
        List<String> duplicateSourceRowIds
    ) {}

    private static String cleaned(String value) {
        if (value == null) return null;
        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }

    public static Profile profile(List<OrderLine> input) {
        if (input == null)
            throw new IllegalArgumentException("Input list is null");

        Set<SnapshotKey> seen = new HashSet<>();
        Set<TraceKey> seenSourceIds = new HashSet<>();
        List<String> duplicatedRows = new ArrayList<>();
        long invalid = 0;
        long duplicatedTrace = 0;
        long excess = 0;

        for (OrderLine row : input) {
            if (row == null) {
                invalid++;
                continue;
            }

            String sourceRowId = cleaned(row.sourceRowId());
            String tenant = cleaned(row.tenantId());
            String source = cleaned(row.sourceSystem());
            String order = cleaned(row.orderId());

            if (row.snapshotDate() == null
                    || sourceRowId == null
                    || tenant == null || source == null
                    || order == null || row.lineNo() == null
                    || row.lineNo() <= 0) {
                invalid++;
                continue;
            }

            // Check source trace key independently of the business key.
            // A single row can violate both rules.
            TraceKey traceKey = new TraceKey(
                row.snapshotDate(), tenant, source, sourceRowId
            );
            if (!seenSourceIds.add(traceKey)) duplicatedTrace++;

            SnapshotKey key = new SnapshotKey(
                row.snapshotDate(), tenant, source,
                order, row.lineNo()
            );
            if (!seen.add(key)) {
                excess++;
                duplicatedRows.add(sourceRowId);
            }
        }

        return new Profile(
            input.size(),
            invalid,
            duplicatedTrace,
            excess,
            List.copyOf(duplicatedRows)
        );
    }

    public static void main(String[] args) {
        LocalDate day = LocalDate.of(2026, 12, 10);
        List<OrderLine> rows = List.of(
            new OrderLine(day, "r1", "T1", "WEB", "O-100", 1),
            new OrderLine(day, "r2", "T1", "WEB", "O-100", 2),
            new OrderLine(day, "r3", "T1", "WEB", "O-100", 1),
            new OrderLine(day, "r4", "T2", "WEB", "O-100", 1)
        );
        System.out.println(profile(rows));
        // checkedRows=4, invalidKeyRows=0, duplicateTraceRows=0,
        // duplicateExcessRows=1, duplicateSourceRowIds=[r3]
    }
}
```

**Limitations and notes:**

- The trace key uses `TraceKey` consisting of **snapshot, tenant, source, and `sourceRowId`**; this is a separate rule from `SnapshotKey`. One row may be counted in both `duplicateTraceRows` and `duplicateExcessRows`, so **do not sum the two metrics as distinct erroneous rows**.
- `String.trim()` does not match `BTRIM()` in all Unicode cases; SQL and Java must use **the same tested normalization rule**, or normalize in a single layer. The illustrative code assumes IDs only have ASCII leading/trailing whitespace and are **case-sensitive**.
- The function flags the **second and subsequent rows** of the same key as duplicates, yet **does not confirm the first row is the correct record**; do not use arrival order as a "winner" selection policy when amounts, statuses, or versions conflict.
- With millions of rows, keeping the entire `HashSet` in memory consumes substantial resources. Use partitioned SQL, controlled state stores, or systems supporting unique indexes at scale.
- Production implementations must record `run_id`, `rule_version`, failure reasons, per-source metrics, gate decisions, and recovery steps rather than merely printing `Profile` to the console.

## 11. Designing Metrics and Quality Gates

Do not store just an unexplained `duplicate_pct` ratio. A minimal metric set should include:

| Metric | Definition | Meaning |
|---|---|---|
| `total_rows` | Total rows in the snapshot/partition | Initial denominator |
| `invalid_key_rows` | Rows missing key fields or having invalid key codes | Key completeness/validity |
| `eligible_rows` | Rows with complete valid keys | Uniqueness denominator |
| `distinct_business_keys` | Count of distinct valid key combinations | Entity count at grain |
| `duplicated_key_groups` | Key groups with `COUNT(*) > 1` | Count of affected groups |
| `duplicate_excess_rows` | `SUM(COUNT(*)-1)` across duplicate groups | Excess physical rows |
| `rows_in_duplicated_groups` | Total rows belonging to duplicate key groups | Scope of rows needing verification |
| `cross_partition_duplicate_keys` | Event keys repeated across multiple partitions | History-wide uniqueness error |
| `conflicting_duplicates` | Duplicate keys with differing payloads/values | Record conflict risk |
| `dedup_quarantined_rows` | Rows quarantined or blocked | Tracks impact on completeness |
| `source_to_target_key_mismatches` | Keys lost, extra, or multiplied after transformation | Pipeline correctness reconciliation |

Illustrative rates:

```text
duplicate_excess_pct
    = 100 × duplicate_excess_rows / eligible_rows

affected_rows_pct
    = 100 × rows_in_duplicated_groups / eligible_rows
```

These are two different rates; **do not sum them**. If `eligible_rows = 0`, the rate is `UNKNOWN/NOT_MEASURED`; if a batch expected data yet arrived empty, check the source/manifest. To aggregate across multiple days, sum only **numerators and denominators of disjoint sets** sharing the same key definition. Never take a simple average of daily rates of differing sizes.

### 11.1. Risk-Based PASS/WARN/BLOCK Policies

| Consumer | Check | Illustrative Action |
|---|---|---|
| Revenue reporting / payment reconciliation | Each valid line item must be counted **once** | **BLOCK** affected dataset when unresolved duplicates or amount conflicts exist |
| Exploratory operations dashboard | Few duplicates, verified as retries with safe deduplication rules | May **WARN** with scope, excluded row counts, and quality label |
| Event store used for replay | `event_id` must be history-wide unique per namespace | **BLOCK/quarantine** duplicate or conflicting-payload events per contract |
| Historical snapshot analytics | Same entity is permitted across multiple dates | **PASS** for cross-day repetition, still check duplicates **within each snapshot** |

Thresholds are **decisions for data consumers and business owners**, not technical defaults. For payments, a single duplicate row can outweigh thousands of valid rows; never use an averaged quality score to offset mandatory failures.

### 11.2. Monitoring Changes Over Time

Analyze `duplicate_excess_rows`, `invalid_key_rows`, and `conflicting_duplicates` by:

- `source_system`, `tenant_id`, API version, snapshot date;
- run type (`NORMAL`, `RETRY`, `BACKFILL`, `REPLAY`);
- rule version, pipeline version, JOIN type, and reference tables;
- sudden spikes following deployments, retry storms, or ingestion schedule changes.

When comparing against a baseline, choose the **same scope and grain**. If excess rows jump 10x after a deployment, that is a signal to investigate JOINs, retries, or source changes; it is not yet enough to conclude root cause. Retain concrete evidence from the duplicate key groups.

## 12. Handling Duplicate Records and Incident Lifecycle

A safe process typically includes:

1. **Detection:** profile keys, partitions, duplicate group counts, excess rows, and payload conflicts.
2. **Containment:** identify the source, tenant, date, run type, lookup table, or transformation step where the error first appeared.
3. **Classification:** `EXACT_RETRY`, `CONFLICTING_DUPLICATE`, `INVALID_KEY`, `EXPECTED_VERSION`, or `CROSS_PARTITION_DUPLICATE` based on evidence.
4. **Action selection:** quarantine, block, or merge records per **versioned policy** and authoritative source; do not pick arbitrarily by arrival order.
5. **Audit trail preservation:** preserve raw data, trace keys, payload hashes, both conflicting versions, `reason_code`, `run_id`, and approver.
6. **Remediation:** fix retry/idempotency, JOIN design, partition keys, upsert or CDC logic; rerun on the finalized snapshot.
7. **Post-fix reconciliation:** verify keys, row counts, monetary totals, quarantined counts, and SLA; do not check only `duplicate_excess_rows = 0` while ignoring lost rows.
8. **Prevent recurrence:** add source checks, appropriate constraints, event-key registries, per-source alerts, and regression tests.

**Never delete raw data just to make metrics look prettier.** If a row is quarantined, totals must reflect raw, accepted, quarantined, and valid entity counts. For systems requiring auditability, retain source records and resolution statuses rather than storing only the winning row.

## 13. Practice Exercise: Composite Keys, Snapshots, and Global Event IDs

A finalized snapshot batch has **12,000 rows**. Of those, **20 rows lack valid business keys**, leaving **11,980 rows with valid keys**.

In the valid set:

- **9 key groups** have **2 rows/group**.
- **1 key group** has **4 rows**.
- All other keys have exactly one row.

The same entity may appear across two different `snapshot_date` values; that is valid for the snapshot table. However, the `order_events` store requires `(tenant_id, source_system, event_id)` to be unique across all history. Two daily partitions received the same `event_id = E-900` for tenant T1, source WEB.

**Questions:**

1. How many duplicate key groups exist in the snapshot? How many rows belong to duplicate groups, and how many excess rows are there?
2. How many **distinct business keys** exist in the 11,980 valid rows?
3. Compute `duplicate_excess_pct` and `affected_rows_pct` over valid rows. Why do the two percentages differ?
4. Are two snapshots on two days sharing `order_id`, tenant, source, and `line_no` necessarily an error?
5. Two event partitions share `E-900` on different dates: can we declare a pass merely because neither partition has internal duplicates?
6. If two duplicate-key rows have different amounts, should we use `DISTINCT` or pick the last-arriving record?
7. Revenue reporting requires every valid line item to be counted exactly once. What must be verified after dedup/replay?

### Answers and Explanations

1. There are **10 duplicate key groups** (`9 + 1`). Those groups contain **`9×2 + 4 = 22` rows**. Excess rows = `9×(2-1) + (4-1) = 12`.
2. Distinct business keys = **`11,980 - 12 = 11,968`**. This counts valid keys in the snapshot, excluding the 20 invalid-key rows.
3. `duplicate_excess_pct = 12 / 11,980 × 100 ≈ 0.1002%`; `affected_rows_pct = 22 / 11,980 × 100 ≈ 0.1836%`. The first measures excess rows; the second measures all rows requiring investigation because they sit in duplicate groups.
4. **No.** For daily snapshots, `snapshot_date` is part of the key; the same line item can have one record per snapshot. Do not enforce history-wide uniqueness on this table.
5. **No.** `event_id` must be unique **across all history** within the source namespace. `E-900` appearing on two dates is a cross-partition error, even if a date-inclusive unique constraint does not trigger.
6. **Do not choose arbitrarily.** Verify the authoritative version, update/CDC events, payload hashes, and conflict-resolution policy. Quarantine/block until confirmed; `DISTINCT` cannot fix conflicting content.
7. Verify each source key is routed exactly once; accepted/quarantined row counts; every accepted key has exactly one fact row; zero orphan facts; monetary formulas and total revenue match; idempotent reloads and SLA status are tracked. `duplicate_excess_rows = 0` in the fact table is **insufficient** if the pipeline inadvertently dropped orders.

## 14. Key Takeaways

**Uniqueness by composite key and partition** does not start with `COUNT(DISTINCT ...)`—it starts with **grain, namespace, and scope**. Define key fields accurately, check required keys first, count **duplicate groups/excess rows/affected rows** separately, distinguish valid cross-day snapshot repetition from event IDs that must be unique across all history, and understand unique-constraint limits on partitioned tables. When encountering retries or CDC, apply **idempotency and evidence-based conflict resolution** instead of blind deduplication. Finally, reconcile **keys, row counts, monetary amounts, and timestamps** from source to target to guarantee data is truly trustworthy.
