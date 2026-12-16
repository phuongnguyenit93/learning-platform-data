# Deterministic Selection of Representative Records

## 1. Why `DISTINCT` or "Keep the Latest Row" Is Insufficient

In an order pipeline, an ingestion table may receive three rows sharing `order_id`:

| Receipt Row | Order Revision | Total Amount | Received Time | Cause |
|---|---:|---:|---|---|
| `r01` | 1 | 100 | 09:01 | Initial state. |
| `r02` | 2 | 120 | 10:01 | Order updated. |
| `r03` | 2 | 120 | 10:02 | Retry of the same version-2 event. |

Using only `SELECT DISTINCT`, the two version-2 rows can still differ in technical ID, receipt time, and metadata. Using `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ingested_at DESC)` appears reasonable in this example yet fails when **an older version arrives late**. Dropping all rows sharing `order_id` also risks wiping out **valid change history**.

**Representative record selection** means determining **one row or one canonical state** per business key and evaluation point using a **repeatable rule**. In the **DATA_QUALITY** module, this contributes to the **uniqueness** dimension while also demanding checks for:

- **Completeness:** are keys, revisions, and metadata present?
- **Validity:** are data values and update operations within the contract?
- **Consistency:** do two records of the same version state two different statuses?
- **Accuracy:** is the selected value verified against external evidence?
- **Timeliness:** do late events and watermarks affect the snapshot?

**Crucial distinction:** *selecting a representative* does not prove source data lacked duplicates, does not prove the representative matches real-world truth, and does not grant permission to erase history.

### Learning Objectives

After completing this lesson, learners can:

1. Define keys, grain, snapshot scope, and the meaning of repeated rows.
2. Design **deterministic** selection rules independent of read order, worker count, or retry timing.
3. Distinguish retry copies, valid versions, late-arriving older versions, same-revision conflicts, and tombstones.
4. Use PostgreSQL with `DENSE_RANK`, tie checks, uniqueness checks, and select a stable technical ID only when eligible.
5. Use Java 17 to enforce the same logic and record selection/rejection reasons.
6. Measure true duplicate rates, conflicts, coverage, snapshot completeness, and handle quality gates.

## 2. Before Selecting: What Does One Row Represent?

Every representative-selection algorithm begins with **grain**:

| Dataset | Grain | Example Business Key | Do Not Confuse With |
|---|---|---|---|
| `raw_order_events` | One message/event receipt. | `(batch_id, ingest_row_id)` | One current order. |
| Order state at cutoff | One order from one source in a snapshot. | `(source_system, order_id)` | All historical events of the order. |
| Order line items | One line belonging to an order and snapshot. | `(source_system, order_id, line_id)` | Aggregated order. |
| Multi-source merged customer | One canonical entity at evaluation point. | `(canonical_customer_id, as_of)` | A single source's customer code. |
| Rule result | One final outcome for a row/rule/run. | `(run_id, ingest_row_id, rule_id, rule_version)` | Rule-execution retries. |

In this lesson, the **selection key** is `(source_system, order_id)`, after filtering to the right batch and historical point. Thus:

- `WEB/O100` and `PARTNER/O100` are treated as **two distinct orders**, despite sharing `order_id`.
- Two `WEB/O100` messages can be **two different versions**, not automatically duplicates to delete.
- Two receipts sharing `source_event_id` and logical payload yet differing in `ingest_row_id` are **physical retries**, which can be collapsed idempotently.
- Two differing values at the **same revision** must not be resolved by picking the smallest row ID before verifying semantics.

If the business requires merging orders across sources, an approved **identity mapping** and a separate rule are needed to confirm two records represent the same transaction. Auto-merging on matching `order_id` can lose real orders.

### 2.1. Selecting "One Row" Differs from Merging Multiple Rows

**Representative selection** picks one existing candidate as evidence for current state. **Survivorship / field-level merge** may combine email from CRM, address from WEB, and credit limit from ERP into a new record matching no single source payload.

These are two different operations:

| Technique | Output | Risk If Conflated |
|---|---|---|
| Keeping an authoritative event/version | Selects a specific ID/version with lineage. | Picks an old event or a conflicting record due to arbitrary sorting. |
| Merging multiple fields across sources | Creates a new canonical record from multiple candidates. | Produces invalid cross-field combinations, loses per-field provenance. |
| Retry deduplication | Eliminates extra receipts of the same **logical event**. | Accidentally deletes valid update versions. |
| Fuzzy deduplication | Proposes multiple keys that may belong to one entity. | Wrongly merges people or transactions without thresholds and review. |

This lesson focuses on **deterministic representative selection for a business key**, not treating fuzzy identity resolution as a simple `DISTINCT`.

## 3. Data Model and Trusted Event Ordering

Assume `raw_order_events` has these columns:

| Column | Type | Role |
|---|---|---|
| `batch_id` | `text` | Input set assigned for evaluation. |
| `ingest_row_id` | `text` | **Unique, stable** technical key of one receipt in the batch. |
| `source_system`, `order_id` | `text` | Order key per source. |
| `source_event_id` | `text` | Source-supplied logical event ID, used to distinguish retries. |
| `order_revision` | `bigint` | **Strictly increasing** order version per key under the assumed contract. |
| `event_at` | `timestamptz` | Business timestamp of the event. |
| `ingested_at` | `timestamptz` | System ingestion timestamp. |
| `operation` | `text` | `UPSERT` or `DELETE`. |
| `total_amount` | `numeric(18,2)` | Total amount on UPSERT; null on DELETE. |
| `currency_code` | `text` | Currency code on UPSERT; null on DELETE. |
| `order_status` | `text` | `NEW` or `PAID` in the example; null on DELETE. |

Critical assumption: **`order_revision` has source-guaranteed ordering** for each `(source_system, order_id)`. If a source lacks reliable revisions, you may use `event_at` paired with a stable `source_sequence` or CDC ordering (LSN/offset) **if the source contract itself guarantees those semantics**. Never assume event IDs are monotonically increasing strings or that clocks across all systems are perfectly synchronized.

### 3.1. Two Time Axes

To ensure reproducibility, lock down both:

- `as_of`: consider only events with `event_at <= as_of`, i.e., business state at the evaluation point.
- `knowledge_cutoff`: consider only events received on or before `ingested_at <= knowledge_cutoff`, i.e., information the job **knew**.

For example, order `O400` has revision 5 received at 12:31 and revision 4 arriving late at 13:45. With a 15:00 cutoff, **revision 5 must win**, even though revision 4 has a newer `ingested_at`.

If a higher revision is created with a future timestamp relative to `as_of`, it does **not yet belong to the snapshot** and must be excluded. If `event_at` is missing or malformed, route to input-data rules and alert; never silently drop it and declare the snapshot complete.

### 3.2. Delete Records and Incomplete Records

| Input State | Meaning | May Fall Back to Prior Version? |
|---|---|---|
| No events for the key in the expected scope. | No state evidence yet. | Do not assume the order never existed; reconcile manifest. |
| Latest revision is a valid `UPSERT`. | Current state has content. | No fallback needed. |
| Latest revision is a valid `DELETE` (*tombstone*). | Order was marked deleted per contract. | **Never** resurrect an older UPSERT revision. |
| Latest revision is an `UPSERT` missing `total_amount`. | New event is invalid/incomplete. | **Never** silently pick an old revision and mark data clean. |
| Two events at the same revision carry differing content. | Source violated revision uniqueness or sync bug occurred. | `UNRESOLVED`; requires investigation/trusted sequence. |
| Two receipts share event ID and logical payload. | Physical retry. | May keep one technical representative while logging retry count. |

A tombstone does not necessarily purge raw data: history may be needed for audits or retention policies. For sensitive data, deletion rights and retention obligations must be governed, never resurrecting data from old versions.

## 4. Layered Selection Rules

A deterministic algorithm should be specified as a **contract**, not merely an `ORDER BY`:

1. **Scope:** lock down dataset, `batch_id`/snapshot, source, `as_of`, and `knowledge_cutoff`.
2. **Keys:** check that business key `source_system + order_id` is present and valid. If missing, quarantine; never lump all `order_id = NULL` rows into one group.
3. **Event ID:** verify `(source_system, source_event_id)` maps to one logical payload. Same-payload retries are allowed; same event ID with differing payloads is a **source conflict**.
4. **Version ordering:** for each business key, select the highest revision among visible events. Never use `MAX(ingested_at)` to determine latest state.
5. **Tied revisions:** compare all logical attributes in the contract (operation, event time, amount, currency, status, event ID). Two differing states at the same revision → **UNRESOLVED**.
6. **Validating winning version values:** UPSERT must have all required fields and valid domains; DELETE must have a contract-valid tombstone payload. Failure → **NOT_EVALUATED** for selection, accompanied by an input-data failure.
7. **Selecting technical representative:** only when winning-revision records are identical, use `MIN(ingest_row_id)` as the stable representative ID across retries of the same event. Never use MIN to arbitrate conflicting amounts.
8. **Record outcome:** `SELECTED`, `DELETED`, `UNRESOLVED`, `NOT_EVALUATED`; persist `reason_code`, `selected_source_event_id`, revision, raw ID, and rejected candidates.
9. **Post-selection checks:** confirm each key has a single final state, expected completeness holds, check validity/accuracy/consistency of selected results, and run quality gates before publish.

```mermaid
flowchart TD
    A["Raw events + manifest"] --> B["Check keys, event ID, types, and revision"]
    B --> C["Fix as_of and knowledge_cutoff"]
    C --> D["Keep highest revision per business key"]
    D --> E{"Winning-revision events identical?"}
    E -->|No| F["UNRESOLVED + conflict evidence"]
    E -->|Yes| G{"Winning-version payload valid?"}
    G -->|No| H["NOT_EVALUATED + input error"]
    G -->|Yes| I{"Operation?"}
    I -->|DELETE| J["DELETED + tombstone lineage"]
    I -->|UPSERT| K["SELECTED + stable ingest_row_id"]
    F --> L["Metrics / quality gate / review"]
    H --> L
    J --> L
    K --> M["Post-selection checks / curated snapshot"]
    M --> L
```

**Determinism** means given the same raw snapshot, rule/policy version, and time bounds, the output is identical **regardless of read order, partitioning, or job retries**. It does not mean the selected value is guaranteed business-accurate; separate testing and reconciliation are required.

## 5. Example: 13 Receipts, 7 Business Keys

Suppose all events belong to batch `B-091`, with `event_at <= 2026-12-10 14:00 UTC` and `ingested_at <= 2026-12-10 15:00 UTC`. Amounts and statuses are illustrative only, all in VND.

| Row ID | Source/Order | Revision | Operation | Amount | Event time (UTC) | Ingest time (UTC) | Notes |
|---|---|---:|---|---:|---|---|---|
| `r01` | `WEB/O100` | 1 | UPSERT | 100 | 09:00 | 09:01 | History. |
| `r02` | `WEB/O100` | 2 | UPSERT | 120 | 10:00 | 10:01 | New version. |
| `r03` | `WEB/O100` | 2 | UPSERT | 120 | 10:00 | 10:02 | Retry with **same `source_event_id`** as r02. |
| `r04` | `WEB/O200` | 3 | UPSERT | 50 | 11:00 | 11:01 | Two different event IDs at same revision. |
| `r05` | `WEB/O200` | 3 | UPSERT | 55 | 11:00 | 11:02 | Conflicts with r04. |
| `r06` | `WEB/O300` | 1 | UPSERT | 70 | 08:00 | 08:01 | Before deletion. |
| `r07` | `WEB/O300` | 2 | DELETE | — | 12:00 | 12:01 | Valid tombstone. |
| `r08` | `PARTNER/O100` | 1 | UPSERT | 200 | 09:30 | 09:31 | Distinct key from WEB/O100. |
| `r09` | `WEB/O400` | 5 | UPSERT | 90 | 12:30 | 12:31 | Newer revision. |
| `r10` | `WEB/O400` | 4 | UPSERT | 85 | 12:00 | 13:45 | Older revision arriving late. |
| `r11` | `WEB/O500` | 4 | UPSERT | 40 | 10:00 | 10:01 | Earlier valid version. |
| `r12` | `WEB/O500` | 5 | UPSERT | `NULL` | 11:00 | 11:01 | Winning revision yet missing amount. |
| `r13` | `WEB/O600` | 1 | UPSERT | 0 | 10:00 | 10:01 | Zero is valid per contract. |

**Logical event IDs** are assigned respectively: `ev-w100-1`, `ev-w100-2`, `ev-w100-2` (r02/r03 match due to retry), `ev-w200-a`, `ev-w200-b`, `ev-w300-1`, `ev-w300-2`, `ev-p100-1`, `ev-w400-5`, `ev-w400-4`, `ev-w500-4`, `ev-w500-5`, `ev-w600-1`.

### Consolidation Results

| Business Key | Resolution Status | Evidence | Why |
|---|---|---|---|
| `WEB/O100` | **SELECTED** | `r02` / rev 2 / 120 | Rev 2 beats rev 1; r03 is an identical logical retry. Pick smallest stable row ID among retries. |
| `WEB/O200` | **UNRESOLVED** | `r04`, `r05` | Same rev 3 yet differing amounts and event IDs; cannot pick randomly. |
| `WEB/O300` | **DELETED** | `r07` / rev 2 | Tombstone beats rev 1. Do not resurrect r06. |
| `PARTNER/O100` | **SELECTED** | `r08` / rev 1 / 200 | Distinct source key from WEB/O100. |
| `WEB/O400` | **SELECTED** | `r09` / rev 5 / 90 | Rev 5 beats rev 4 even though r10 arrived later. |
| `WEB/O500` | **NOT_EVALUATED** | `r12` / rev 5 | Highest revision is invalid; do not silently fall back to rev 4. |
| `WEB/O600` | **SELECTED** | `r13` / rev 1 / 0 | Zero does not mean missing. |

In total: **4 SELECTED**, **1 DELETED**, **1 UNRESOLVED**, **1 NOT_EVALUATED** across seven keys.

### Distinguishing Three Easily Conflated Metrics

- **Raw row count:** 13.
- **Observed business keys:** 7.
- **Rows exceeding one row/key if building a snapshot:** `13 − 7 = 6`. This is purely *consolidation surplus* (excess rows when collapsing into a snapshot), **not six bad retries**. Most are valid historical revisions; only **r03** is a same-event-ID retry in this example.

Assuming the expected set contains exactly these seven keys:

\[
\mathrm{DecisionCoverage}
=\frac{4+1}{7}\times100\%\approx71.43\%
\]

\[
\mathrm{UsableCurrentValueCoverage}
=\frac{4}{7}\times100\%\approx57.14\%
\]

**DELETED** is a deterministic decision, yet produces no active order. **UNRESOLVED** and **NOT_EVALUATED** must not count as clean records. In production, if a manifest includes keys absent from raw altogether, add status `NO_CANDIDATE`; do not lazily use only the seven observed keys as the denominator.

## 6. PostgreSQL: Selecting a Representative Without Hiding Tied Conflicts

The example below is a **standalone query with `VALUES` data** for practice. It:

1. Locks down `as_of` and `knowledge_cutoff`.
2. Groups by `(source_system, order_id)`.
3. Uses `DENSE_RANK` to keep **all** events at the highest revision.
4. Counts distinct event IDs and distinct logical states at the winning revision.
5. Selects `MIN(ingest_row_id)` only when candidates are **identical**.
6. Never borrows values from an older revision when the winning revision is missing fields.

```sql
WITH input_rows (
    ingest_row_id, source_system, order_id, source_event_id,
    order_revision, event_at, ingested_at,
    operation, total_amount, currency_code, order_status
) AS (
    VALUES
      ('r01','WEB','O100','ev-w100-1',1,
       '2026-12-10 09:00+00'::timestamptz,
       '2026-12-10 09:01+00'::timestamptz,
       'UPSERT',100.00::numeric,'VND','PAID'),
      ('r02','WEB','O100','ev-w100-2',2,
       '2026-12-10 10:00+00'::timestamptz,
       '2026-12-10 10:01+00'::timestamptz,
       'UPSERT',120.00,'VND','PAID'),
      ('r03','WEB','O100','ev-w100-2',2,
       '2026-12-10 10:00+00'::timestamptz,
       '2026-12-10 10:02+00'::timestamptz,
       'UPSERT',120.00,'VND','PAID'),
      ('r04','WEB','O200','ev-w200-a',3,
       '2026-12-10 11:00+00'::timestamptz,
       '2026-12-10 11:01+00'::timestamptz,
       'UPSERT',50.00,'VND','NEW'),
      ('r05','WEB','O200','ev-w200-b',3,
       '2026-12-10 11:00+00'::timestamptz,
       '2026-12-10 11:02+00'::timestamptz,
       'UPSERT',55.00,'VND','NEW'),
      ('r06','WEB','O300','ev-w300-1',1,
       '2026-12-10 08:00+00'::timestamptz,
       '2026-12-10 08:01+00'::timestamptz,
       'UPSERT',70.00,'VND','PAID'),
      ('r07','WEB','O300','ev-w300-2',2,
       '2026-12-10 12:00+00'::timestamptz,
       '2026-12-10 12:01+00'::timestamptz,
       'DELETE',NULL::numeric,NULL::text,NULL::text),
      ('r08','PARTNER','O100','ev-p100-1',1,
       '2026-12-10 09:30+00'::timestamptz,
       '2026-12-10 09:31+00'::timestamptz,
       'UPSERT',200.00,'VND','PAID'),
      ('r09','WEB','O400','ev-w400-5',5,
       '2026-12-10 12:30+00'::timestamptz,
       '2026-12-10 12:31+00'::timestamptz,
       'UPSERT',90.00,'VND','NEW'),
      ('r10','WEB','O400','ev-w400-4',4,
       '2026-12-10 12:00+00'::timestamptz,
       '2026-12-10 13:45+00'::timestamptz,
       'UPSERT',85.00,'VND','NEW'),
      ('r11','WEB','O500','ev-w500-4',4,
       '2026-12-10 10:00+00'::timestamptz,
       '2026-12-10 10:01+00'::timestamptz,
       'UPSERT',40.00,'VND','NEW'),
      ('r12','WEB','O500','ev-w500-5',5,
       '2026-12-10 11:00+00'::timestamptz,
       '2026-12-10 11:01+00'::timestamptz,
       'UPSERT',NULL::numeric,'VND','NEW'),
      ('r13','WEB','O600','ev-w600-1',1,
       '2026-12-10 10:00+00'::timestamptz,
       '2026-12-10 10:01+00'::timestamptz,
       'UPSERT',0.00,'VND','PAID')
),
visible AS (
    SELECT i.*
    FROM input_rows AS i
    WHERE i.event_at <=
          '2026-12-10 14:00+00'::timestamptz
      AND i.ingested_at <=
          '2026-12-10 15:00+00'::timestamptz
),
ranked AS (
    SELECT v.*,
        DENSE_RANK() OVER (
            PARTITION BY source_system, order_id
            ORDER BY order_revision DESC
        ) AS revision_rank
    FROM visible AS v
),
latest AS (
    SELECT * FROM ranked WHERE revision_rank = 1
),
assessed AS (
    SELECT
        source_system, order_id,
        MAX(order_revision) AS chosen_revision,
        COUNT(*) AS copies_at_latest_revision,
        COUNT(DISTINCT source_event_id) AS distinct_event_ids,
        COUNT(DISTINCT (
            operation, event_at, total_amount,
            currency_code, order_status
        )) AS distinct_logical_payloads,
        BOOL_AND(
            source_event_id IS NOT NULL
            AND (
                (operation = 'UPSERT'
                 AND total_amount IS NOT NULL
                 AND total_amount >= 0
                 AND currency_code IN ('VND')
                 AND order_status IN ('NEW','PAID'))
                OR
                (operation = 'DELETE'
                 AND total_amount IS NULL
                 AND currency_code IS NULL
                 AND order_status IS NULL)
            )
        ) AS all_latest_valid,
        MIN(ingest_row_id) AS representative_row_id
    FROM latest
    GROUP BY source_system, order_id
)
SELECT
    a.source_system, a.order_id, a.chosen_revision,
    a.copies_at_latest_revision,
    a.distinct_event_ids,
    a.distinct_logical_payloads,
    CASE
        WHEN a.distinct_event_ids <> 1
          OR a.distinct_logical_payloads <> 1
            THEN 'UNRESOLVED'
        WHEN a.all_latest_valid IS DISTINCT FROM TRUE
            THEN 'NOT_EVALUATED'
        WHEN chosen.operation = 'DELETE'
            THEN 'DELETED'
        ELSE 'SELECTED'
    END AS selection_status,
    CASE
        WHEN a.distinct_event_ids = 1
         AND a.distinct_logical_payloads = 1
         AND a.all_latest_valid
        THEN a.representative_row_id
        ELSE NULL
    END AS selected_ingest_row_id,
    CASE
        WHEN a.distinct_event_ids = 1
         AND a.distinct_logical_payloads = 1
         AND a.all_latest_valid
         AND chosen.operation = 'UPSERT'
        THEN chosen.total_amount
        ELSE NULL
    END AS current_total_amount
FROM assessed AS a
JOIN latest AS chosen
  ON chosen.source_system = a.source_system
 AND chosen.order_id = a.order_id
 AND chosen.ingest_row_id = a.representative_row_id
ORDER BY a.source_system, a.order_id;
```

### Explaining the Query

- `DENSE_RANK` retains both `WEB/O200` candidates at revision 3; using `ROW_NUMBER` to pick one row immediately would make the **50 vs. 55** amount conflict vanish from reports.
- `COUNT(DISTINCT source_event_id)` and `COUNT(DISTINCT (...))` detect multiple event IDs or multiple logical states at the highest revision. Both checks must pass before using `MIN(ingest_row_id)` as the technical representative.
- `BOOL_AND` requires all copies of the winning revision to be valid. For `WEB/O500`, `total_amount = NULL` causes `all_latest_valid = false`, yielding `NOT_EVALUATED` rather than falling back to revision 4.
- `WEB/O300` has a valid `DELETE` at revision 2. Output is `DELETED` and `current_total_amount = NULL`; do not emit `r06` into active order tables.
- `PARTNER/O100` is a distinct group from `WEB/O100`. If overlapping source order IDs are undesirable, that is an identity-mapping issue rather than a duplicate under this lesson's key.
- `MIN(ingest_row_id)` only picks the **evidence row** among identical event/payload copies; it is never used to arbitrate business differences.

**Preconditions of the example:** `ingest_row_id` is unique within the batch, `order_revision` is positive and non-null, `source_system/order_id` are non-null/non-blank, and `source_event_id` is stable. The sample query uses clean `VALUES` metadata to demonstrate the algorithm; **never** run it as-is on a table containing bad metadata and assume rows filtered out by `WHERE` do not exist.

## 7. Real-Data Preflight Checks Before Ranking

In production, replace `input_rows` with the real `raw_order_events` table and bind `:batch_id`, `:as_of`, and `:knowledge_cutoff` via typed parameters from the scheduler. Several checks must run **before** selection:

### 7.1. Checking Missing Keys, Revisions, Event IDs, and Timestamps

```sql
SELECT
    batch_id,
    COUNT(*) AS raw_rows,
    COUNT(*) FILTER (
        WHERE source_system IS NULL OR BTRIM(source_system) = ''
           OR order_id IS NULL OR BTRIM(order_id) = ''
    ) AS missing_business_key,
    COUNT(*) FILTER (
        WHERE ingest_row_id IS NULL OR BTRIM(ingest_row_id) = ''
           OR source_event_id IS NULL OR BTRIM(source_event_id) = ''
    ) AS missing_technical_or_event_id,
    COUNT(*) FILTER (
        WHERE order_revision IS NULL OR order_revision <= 0
    ) AS invalid_revision,
    COUNT(*) FILTER (
        WHERE event_at IS NULL OR ingested_at IS NULL
    ) AS missing_timestamps
FROM raw_order_events
WHERE batch_id = :batch_id
GROUP BY batch_id;
```

If any error counter exceeds 0, the job must log evidence and block certifying **full-batch coverage** until impact is assessed; never filter out failing rows and declare the remainder a complete snapshot.

### 7.2. Are Technical IDs and Event IDs Truly Unique?

`(batch_id, ingest_row_id)` must be unique. For `(source_system, source_event_id)`, **multiple receipts with the same event ID are permitted if logical payloads match**, yet they must never carry differing values:

```sql
-- Duplicate technical ID: must be fixed before picking representative_row_id.
SELECT ingest_row_id, COUNT(*) AS physical_rows
FROM raw_order_events
WHERE batch_id = :batch_id
GROUP BY ingest_row_id
HAVING COUNT(*) > 1;

-- Same event ID carrying multiple distinct logical payloads.
SELECT
    source_system, source_event_id,
    COUNT(*) AS raw_receipts,
    COUNT(DISTINCT (
        order_id, order_revision, event_at,
        operation, total_amount, currency_code, order_status
    )) AS distinct_payloads
FROM raw_order_events
WHERE batch_id = :batch_id
GROUP BY source_system, source_event_id
HAVING COUNT(DISTINCT (
    order_id, order_revision, event_at,
    operation, total_amount, currency_code, order_status
)) > 1;
```

For retries, `ingested_at` may differ while the logical payload stays identical; keep `first_seen_at` from the **first receipt**, `receipt_count`, and all raw IDs for reconciliation. An event ID reused for a different payload is a source bug that **cannot be fixed with `DISTINCT`**.

For multi-batch streaming data, add **cross-batch** retry detection: if the same `source_event_id` appears in two batches, it may be a valid replay yet requires a stream-wide idempotency key and processed history. Checking only within a single batch fails to protect the target table from duplication.

### 7.3. Is Only One Candidate Truly Valid After Evaluation?

Using `rank = 1` and selecting is not always appropriate. At the winning revision:

- Unclear or conflicting `source_event_id` → `UNRESOLVED`.
- UPSERT missing `total_amount` → `NOT_EVALUATED` for selection, **FAIL** for amount completeness.
- UPSERT with negative amount when prohibited by contract → `NOT_EVALUATED` for selection, **FAIL** for amount validity.
- Valid DELETE → `DELETED`; if downstream requires active orders, omit from the current snapshot.
- Two identical candidates (retry) → `SELECTED` or `DELETED` with a **stable** representative ID and retry metrics.

If data requires **accuracy** checks against invoices, picking the highest revision does not prove the amount is right: reconcile with independent documents at the proper effective time.

## 8. Java 17: Controlled and Stable Selector

The Java code below demonstrates representative selection under the same assumptions:

- All events have parsed timestamps and amounts; input metadata is structured.
- Revisions increase by source order per key.
- At the latest revision, **one logical event** may be received multiple times, yet there must not be two conflicting events or payloads.
- `ingestRowId` serves solely as **technical evidence**, never to decide business versions.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public final class RepresentativeOrderSelector {
    enum Operation { UPSERT, DELETE }
    enum Status { SELECTED, DELETED, UNRESOLVED, NOT_EVALUATED }

    record Key(String source, String orderId) {}

    record Event(
        String ingestRowId,
        String source,
        String orderId,
        String sourceEventId,
        long revision,
        Instant eventAt,
        Instant ingestedAt,
        Operation operation,
        BigDecimal amount,
        String currency,
        String orderStatus
    ) {
        Key key() { return new Key(source, orderId); }
    }

    record LogicalState(
        Key key,
        long revision,
        Instant eventAt,
        Operation operation,
        BigDecimal amount,
        String currency,
        String orderStatus
    ) {}

    record Decision(
        Key key,
        Status status,
        long latestRevision,
        String selectedIngestRowId,
        String selectedSourceEventId,
        BigDecimal currentAmount,
        String reasonCode,
        int receiptsAtLatestRevision
    ) {}

    private static boolean present(String value) {
        return value != null && !value.isBlank();
    }

    private static LogicalState logicalState(Event e) {
        // Treat 120.0 and 120.00 as the same number per monetary contract.
        BigDecimal amount = e.amount() == null
            ? null : e.amount().stripTrailingZeros();
        return new LogicalState(
            e.key(), e.revision(), e.eventAt(), e.operation(),
            amount, e.currency(), e.orderStatus());
    }

    private static boolean payloadValid(Event e) {
        if (e.operation() == Operation.DELETE) {
            return e.amount() == null
                && e.currency() == null
                && e.orderStatus() == null;
        }
        return e.operation() == Operation.UPSERT
            && e.amount() != null && e.amount().signum() >= 0
            && "VND".equals(e.currency())
            && ("NEW".equals(e.orderStatus())
                || "PAID".equals(e.orderStatus()));
    }

    public static List<Decision> select(
        List<Event> input,
        Instant asOf,
        Instant knowledgeCutoff
    ) {
        Objects.requireNonNull(input);
        Objects.requireNonNull(asOf);
        Objects.requireNonNull(knowledgeCutoff);

        Set<String> receiptIds = new HashSet<>();
        Map<String, LogicalState> payloadByEventId = new HashMap<>();
        Map<Key, List<Event>> visible = new HashMap<>();

        for (Event e : input) {
            Objects.requireNonNull(e);
            if (!present(e.ingestRowId()) || !present(e.source())
                    || !present(e.orderId()) || !present(e.sourceEventId())
                    || e.revision() <= 0 || e.eventAt() == null
                    || e.ingestedAt() == null || e.operation() == null) {
                throw new IllegalArgumentException(
                    "Invalid event metadata; quarantine before selection");
            }
            if (!receiptIds.add(e.ingestRowId())) {
                throw new IllegalArgumentException(
                    "Duplicate ingest row ID: " + e.ingestRowId());
            }

            String eventKey = e.source() + "\u0000" + e.sourceEventId();
            LogicalState previous = payloadByEventId.putIfAbsent(
                eventKey, logicalState(e));
            if (previous != null && !previous.equals(logicalState(e))) {
                throw new IllegalArgumentException(
                    "Conflicting retries for event ID: " + eventKey);
            }

            if (!e.eventAt().isAfter(asOf)
                    && !e.ingestedAt().isAfter(knowledgeCutoff)) {
                visible.computeIfAbsent(
                    e.key(), k -> new ArrayList<>()).add(e);
            }
        }

        List<Decision> result = new ArrayList<>();
        for (var entry : visible.entrySet()) {
            Key key = entry.getKey();
            List<Event> history = entry.getValue();
            long latestRevision = history.stream()
                .mapToLong(Event::revision).max().orElseThrow();
            List<Event> latest = history.stream()
                .filter(e -> e.revision() == latestRevision).toList();

            long distinctEventIds = latest.stream()
                .map(Event::sourceEventId).distinct().count();
            Set<LogicalState> states = new HashSet<>();
            for (Event e : latest) states.add(logicalState(e));

            if (distinctEventIds != 1 || states.size() != 1) {
                result.add(new Decision(
                    key, Status.UNRESOLVED, latestRevision,
                    null, null, null, "SAME_REVISION_CONFLICT",
                    latest.size()));
                continue;
            }

            // Break technical ties ONLY AFTER logical contents match.
            Event representative = latest.stream()
                .min(Comparator.comparing(Event::ingestRowId))
                .orElseThrow();
            boolean valid = latest.stream().allMatch(
                RepresentativeOrderSelector::payloadValid);
            if (!valid) {
                result.add(new Decision(
                    key, Status.NOT_EVALUATED, latestRevision,
                    null, representative.sourceEventId(), null,
                    "INVALID_LATEST_PAYLOAD", latest.size()));
                continue;
            }
            if (representative.operation() == Operation.DELETE) {
                result.add(new Decision(
                    key, Status.DELETED, latestRevision,
                    representative.ingestRowId(),
                    representative.sourceEventId(), null,
                    "AUTHORITATIVE_TOMBSTONE", latest.size()));
            } else {
                result.add(new Decision(
                    key, Status.SELECTED, latestRevision,
                    representative.ingestRowId(),
                    representative.sourceEventId(),
                    representative.amount(), "LATEST_VALID_REVISION",
                    latest.size()));
            }
        }
        result.sort(
            Comparator.comparing((Decision d) -> d.key().source())
                .thenComparing(d -> d.key().orderId()));
        return List.copyOf(result);
    }
}
```

### Key Points to Understand in Java

- `LogicalState` uses `BigDecimal.stripTrailingZeros()` so `120.0` and `120.00` share the same value per the monetary contract. If **scale itself is business data needing validation**, do not normalize scale prior to comparison; add a separate rule.
- `payloadByEventId` detects **same event ID with differing payloads** across the entire input. It allows multiple logically identical receipts even when `ingestedAt` differs. A real preflight step can record retries and select `first_seen_at` to preserve an accurate knowledge cutoff.
- Both `Set<LogicalState>` and `distinctEventIds` must indicate a single unique logical state. If either fails, never call `min(ingestRowId)` to choose a winner.
- `NOT_EVALUATED` when the latest revision is invalid **must never turn into `SELECTED` of an older revision**. This status should pair with `FAIL` on input completeness/validity rules to explain why.
- `DELETE` is a valid resolution outcome, not an UPSERT missing an amount. Deletion decisions can affect serving tables; retain tombstone evidence and permitted history.
- `select` outputs results only for keys with events seen within the cutoff. To compute **coverage over the expected set**, compare against an independent expected-keys list and add `NO_CANDIDATE`.

**Example scope:** the Java code intentionally omits DB connection layers or missing source IDs; it takes typed inputs and returns explainable decisions. In production, persist `run_id`, `rule_version`, `as_of`, `knowledge_cutoff`, identity policy version, and job status in the results table.

## 9. Common Mistakes: "Deterministic" Does Not Mean "Valid"

| Practice | Looks Reasonable Because | Where It Fails |
|---|---|---|
| `ROW_NUMBER() ... ORDER BY ingested_at DESC` | Picks the most recently received row. | Late-arriving older revisions can overwrite newer state. |
| `ROW_NUMBER() ... ORDER BY event_at DESC` | Picks the latest event time. | Two events at the same timestamp can conflict; needs trusted sequence/revision. |
| `ROW_NUMBER() ... ORDER BY revision DESC, ingest_row_id ASC` | Always yields one repeatable row. | Hides same-revision conflicts if tied candidates were not checked first. |
| `GROUP BY key; MAX(total_amount)` | Eliminates multiple rows. | Largest amount does not mean newest or right. |
| `SELECT DISTINCT *` | Removes identical rows. | Differing receipt IDs or timestamps stop retries from vanishing; risks losing evidence. |
| `DISTINCT ON (key)` without a complete `ORDER BY` | Short SQL query. | Retained row can depend on execution plan/physical order. |
| Picking highest valid revision, skipping newer invalid revision | "At least we have data to run." | Masks violations on newer versions and serves stale state. |
| Dropping tombstones because amount is null | "Filtering missing data." | Resurrects a deleted order. |
| Counting all older revisions as bad duplicates | Huge duplicate rate. | Multi-version CDC history can be completely valid. |
| Selecting one row and doing no further checks | "Uniqueness passed." | Selected record may be inaccurate, invalid, or missing attributes. |

### 9.1. When Can `DISTINCT ON` Be Used?

PostgreSQL supports `DISTINCT ON (business_key)`, which is handy **after proving all tied candidates carry identical values** and with a deterministic sort:

```sql
-- Use ONLY after preflight and when ties at the highest revision are resolved.
SELECT DISTINCT ON (source_system, order_id)
       source_system, order_id, ingest_row_id,
       order_revision, total_amount
FROM dq_eligible_latest_rows
ORDER BY
    source_system, order_id,
    order_revision DESC,
    ingest_row_id ASC;
```

`dq_eligible_latest_rows` in this example is **a set that already passed conflict/validity checks**, not an arbitrary raw table. If the source's version relation does not guarantee a total order, a technical selection step cannot be turned into a business conclusion.

### 9.2. Missing-Key Data or Empty Batches

`PARTITION BY order_id` places all rows with `order_id IS NULL` into one group, even if they belong to unrelated orders. Add a key-completeness rule, quarantine missing-key rows, and **never pick a fake representative**.

If an entire batch fails to arrive, the selection query returns **0 rows**, not "0 duplicates, 100% unique." Compare against manifests: expected sources/batches/partitions, event counts or revision ranges, watermarks, and SLAs. This is dataset-level completeness/timeliness, affecting uniqueness certification conditions.

## 10. Measuring Uniqueness Accurately and Tracking Coverage

A good monitoring system separates **receipt counts**, **logical event counts**, **historical versions**, **business keys**, and **decided groups**:

| Metric | Numerator / Calculation | Denominator | What to Avoid |
|---|---|---|---|
| **Physical receipt count** | Raw `COUNT(*)` | Not a rate | Never equate with active order count. |
| **Distinct source-event count** | Non-null `(source_system, source_event_id)` pairs | All valid inputs | Do not count one retried event as multiple events. |
| **Exact retry receipts** | Sum of `MAX(receipts_per_event − 1, 0)` on same-payload event IDs | Eligible receipts | Separate identical retries from conflicting event IDs. |
| **Historical revision count** | Logical revisions of a key | Keys/versions in scope | Multiple revisions do not automatically mean bad data. |
| **Same-revision conflict rate** | Key groups with multiple conflicting events/payloads at winning revision | Key groups with identified winning revision | Never pick MIN/MAX to hide conflicts. |
| **Decision coverage** | `SELECTED + DELETED` groups | Expected keys requiring decision | Never count `NOT_EVALUATED` as PASS. |
| **Active-value coverage** | `SELECTED` keys with current state | Expected keys that should remain active | `DELETED` is decided yet has no current value. |
| **Uniqueness of curated snapshot** | Keys having exactly one active row in serving table | Expected active keys | Do not count only published keys if some keys were lost. |
| **Post-selection DQ** | Representative keys passing completeness/validity/accuracy/consistency | Keys with inspected representatives | Uniqueness does not substitute for other dimensions. |

For Section 5's 13 receipts:

- **Seven** observed business keys; **five** groups had more than one receipt, yet not all five are errors.
- **One** confirmed excess retry receipt (`r03`) from the same `source_event_id` and payload, not six excess receipts broadly.
- **One** group with winning-revision conflict (`WEB/O200`).
- **One** group with invalid latest payload (`WEB/O500`).
- **Five out of seven** groups have deterministic decisions, including one tombstone.

**Record error rate** also depends on definition: counting *keys with processing issues* gives `2/7 ≈ 28.57%` for `O200/O500`; counting **rule FAIL occurrences** requires explicit rule outcomes and check denominators. `UNRESOLVED` can trigger a `FAIL` on logical uniqueness; `NOT_EVALUATED` in selection can pair with a `FAIL` on value completeness. Do not sum two reason codes on a single key and call them two erroneous records.

### 10.1. SQL Reconciling Expected Key List Against Outcomes

Suppose `dq_expected_keys` holds each `(run_id, source_system, order_id)` **once**; `dq_selection_results` stores exactly one final result per key and `rule_version`:

```sql
WITH expected AS (
    SELECT source_system, order_id
    FROM dq_expected_keys
    WHERE run_id = :run_id
),
decisions AS (
    SELECT source_system, order_id, selection_status
    FROM dq_selection_results
    WHERE run_id = :run_id
      AND rule_version = :rule_version
),
joined AS (
    SELECT e.source_system, e.order_id, d.selection_status
    FROM expected AS e
    LEFT JOIN decisions AS d
      ON d.source_system = e.source_system
     AND d.order_id = e.order_id
)
SELECT
    COUNT(*) AS expected_keys,
    COUNT(*) FILTER (
        WHERE selection_status = 'SELECTED'
    ) AS selected_keys,
    COUNT(*) FILTER (
        WHERE selection_status = 'DELETED'
    ) AS deleted_keys,
    COUNT(*) FILTER (
        WHERE selection_status = 'UNRESOLVED'
    ) AS unresolved_keys,
    COUNT(*) FILTER (
        WHERE selection_status = 'NOT_EVALUATED'
           OR selection_status IS NULL
    ) AS not_evaluated_or_missing,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE selection_status IN ('SELECTED', 'DELETED')
        ) / NULLIF(COUNT(*), 0), 2
    ) AS decision_coverage_pct
FROM joined;
```

To detect **stray results outside the manifest**, add a reverse anti-join from `dq_selection_results` back to `dq_expected_keys`. If `expected_keys = 0`, the rate returns `NULL` thanks to `NULLIF`; reconcile the manifest/batch scheduler rather than auto-reporting 100%.

### 10.2. Post-Selection Check: The Active Table Must Truly Be Unique

After publishing only `SELECTED` groups and ensuring idempotent upserts, `curated_current_orders` can be checked:

```sql
SELECT
    source_system,
    order_id,
    COUNT(*) AS active_versions
FROM curated_current_orders
WHERE snapshot_id = :snapshot_id
GROUP BY source_system, order_id
HAVING COUNT(*) <> 1;
```

This query catches **keys appearing multiple times**, yet **does not catch keys completely missing from the curated table**. To check missing keys too, join against `expected_active_keys`. Also enforce a database constraint `UNIQUE(snapshot_id, source_system, order_id)` to prevent duplicate writes from the start. If a temporal table retains multiple historical records, apply uniqueness at the **active/as-of grain** without blocking valid history.

## 11. Quality Gates, Quarantine, Replay, and Monitoring

```mermaid
flowchart LR
    A["Raw receipts / CDC / manifest"] --> B["Profiling + validation + event-ID check"]
    B --> C["As-of + knowledge cutoff"]
    C --> D["DENSE_RANK latest revision"]
    D --> E["Tie / conflict / payload validation"]
    E -->|SELECTED| F["Upsert current snapshot"]
    E -->|DELETED| G["Tombstone current state"]
    E -->|UNRESOLVED| H["Quarantine conflicted group"]
    E -->|NOT_EVALUATED| I["Repair missing/invalid input"]
    F --> J["Post-selection uniqueness + other DQ rules"]
    G --> J
    H --> K["Metrics + incident ownership"]
    I --> K
    J --> K
    K --> L["Quality gate / publish / replay"]
```

### Scenarios Requiring Dedicated Alerts

| Scenario | Selection Outcome | Action |
|---|---|---|
| Two different event IDs at the same revision with different totals. | `UNRESOLVED` | Quarantine group, ask source owner to clarify sequence or revision. |
| Identical retries spike at one source. | Still `SELECTED` if purely retries. | Monitor retry rate; check transport, consumer ACK, idempotency. |
| Older revision arrives late. | Newer revision still wins if ordering policy is sound. | Log late-event metric, track SLA, do not overwrite current. |
| Latest UPSERT lacks amount. | `NOT_EVALUATED` for selection; completeness `FAIL`. | Do not fall back silently; quarantine input, notify source. |
| Latest DELETE is valid. | `DELETED`. | Apply tombstone properly, retain lineage per retention policy. |
| Missing key ID or event ID. | Ineligible for selection. | Route to preflight quarantine; never auto-merge `NULL`. |
| Batch has not arrived or missing partition. | Cannot certify selection coverage. | Check manifest, watermark, and timeliness; block certification per SLA. |
| Snapshot published two active rows for the same key. | Post-selection uniqueness `FAIL`. | Inspect race/upsert/transactions; repair and replay idempotently. |

**Separate two failure types:** when a source emits two conflicting records, **source record quality** failed; when the resolver lacks a policy or the DB is unavailable, that is an **execution/configuration failure**, not every record's fault. `NOT_EVALUATED` must never count as `PASS` or quietly vanish from dashboards.

### 11.1. Evidence to Persist

Each decision should carry at least:

```text
run_id
snapshot_id
batch_id
source_system
order_id
rule_id / rule_version
as_of / knowledge_cutoff
source_event_id / chosen_revision
selected_ingest_row_id (if any)
selection_status / reason_code
candidate_count / retry_receipts / conflict_details
raw_payload_reference / checked_at / owner
```

You do not need to store full sensitive payloads in public metrics tables. Use evidence IDs, checksums, or access-controlled paths. Retry, update, and delete histories must follow retention and privacy policies.

### 11.2. Idempotency and Race Conditions

A retried job may execute twice on the same batch. If each run `INSERT`s all results into `curated_current_orders` without keys, uniqueness still fails even though the resolver picked one row accurately.

Production pipelines need:

1. Deterministic computation for an immutable `run_id/snapshot_id` plus completeness checks on expected keys.
2. Transactions, staging, and `MERGE/INSERT ... ON CONFLICT` aligned with the true unique key.
3. Ensuring **no two jobs overwrite current state concurrently** in non-deterministic order; use version checks/optimistic concurrency or snapshot publish locks.
4. Separating **attempt history** from **final outcomes** by `(run_id, business_key, rule_version)`.
5. Attaching checksums/lineage to recognize identical reruns and distinguish **reproduce** from **re-evaluate**.

**Reproduce:** use the same raw event set, `as_of`, cutoff, revision policy, and rule version to regenerate prior outputs. **Re-evaluate:** intentionally incorporate late events or new policies, generating outputs under a new run/version; never erase old outcomes and pretend the data naturally became "duplicate-free."

## 12. Practice Exercises: Selecting Representatives and Explaining Evidence

Use the 13 receipts, seven keys, and `order_revision` contract from Section 5. All amounts below are illustrative examples, not production figures.

### Exercise 1 — Selecting Representatives

1. List `source_system, order_id, selected_ingest_row_id, selection_status` for all seven keys.
2. Why is `r03` considered a retry whereas `r01` is not? What do different revisions signify?
3. For `WEB/O200`, two rows at the same revision have differing amounts. Why is picking `MIN(ingest_row_id)` insufficient?
4. For `WEB/O300`, if you filtered out all rows with `total_amount IS NULL` before ranking revisions, how would the result break?
5. For `WEB/O400`, if you used `MAX(ingested_at)`, which row would be chosen? Why does that violate the contract?
6. Why must `PARTNER/O100` not be discarded as a duplicate of `WEB/O100`?

### Exercise 2 — Uniqueness and Coverage Metrics

1. Compute raw receipts, observed business keys, and excess receipts if each key retains one representative.
2. Among excess receipts, identify **exactly** how many are same-event-ID retries in the example.
3. Compute `decision coverage` and `usable current value coverage` over the seven expected keys.
4. If expected key `WEB/O700` is added to the manifest without any events, what are the new coverage figures?
5. If `WEB/O500` has a null amount at the latest revision, what should happen to revision 4? May it be counted as a valid SELECTED record?

### Exercise 3 — SQL and Java Verification

1. Replace `ROW_NUMBER` with `DENSE_RANK`, generate two versions tied at the same rank, and prove both conflicting candidates are preserved for classification.
2. Write `GROUP BY source_system, source_event_id` and count distinct logical payloads. Create two receipts with the same event ID yet differing totals.
3. Shuffle the order of `List<Event>` and split data into multiple internal processing batches in Java; compare outputs after grouping by key.
4. Create two receipts identical in business data yet differing in `ingested_at`; confirm selection remains stable on `ingest_row_id`.
5. Add revision 6 for `WEB/O100` as an `UPSERT` missing currency; what selection status is expected?

### Exercise 4 — Stream and Recovery Scenarios

Suppose the source sends event `WEB/O400` revision 6 with `event_at = 14:30`, ingested at 14:31, while the original run had `as_of = 14:00` and cutoff 15:00.

1. Why does revision 6 **not belong** to the `as_of 14:00` snapshot even though the system already knows about it?
2. When running a new `as_of 15:00` snapshot, how can revision 6 win?
3. If revision 6 is a DELETE, does the current output still contain an UPSERT row?
4. If the source loses all of batch `B-091`, how is that detected beyond counting duplicates?
5. Propose quality gates for same-revision conflicts, latest-payload errors, missing-key snapshots, and duplicate keys in the curated table.

### Reference Answers

| Key | Selection | Representative |
|---|---|---|
| `WEB/O100` | `SELECTED` | `r02`, revision 2, amount 120. |
| `WEB/O200` | `UNRESOLVED` | None; `r04/r05` conflict. |
| `WEB/O300` | `DELETED` | `r07` tombstone; do not resurrect `r06`. |
| `PARTNER/O100` | `SELECTED` | `r08`, independent source. |
| `WEB/O400` | `SELECTED` | `r09`, revision 5; do not pick late `r10`. |
| `WEB/O500` | `NOT_EVALUATED` | Revision 5 invalid; do not pick revision 4. |
| `WEB/O600` | `SELECTED` | `r13`, amount 0 is valid. |

**Exercise 2:** `13` receipts and `7` keys. `13 − 7 = 6` is the **excess rows needed to collapse into a single-state-per-key snapshot**, though most are history; in this example only `r03` is **one excess same-event-ID retry receipt**. Decision coverage = `5/7 ≈ 71.43%`; usable current value coverage = `4/7 ≈ 57.14%`. Adding expected key `WEB/O700` with zero events changes those rates to `5/8 = 62.5%` and `4/8 = 50%`; `O700` requires `NO_CANDIDATE`/missing-key coverage and must not be dropped from the denominator.

**Exercise 3:** Same revision does not guarantee identical payload. `DENSE_RANK` keeps both; `ROW_NUMBER` before tie inspection hides conflicts. Any receipts sharing `source_event_id` with differing payloads are input errors. Shuffling list order **must not** alter decisions. A new revision missing currency becomes `NOT_EVALUATED`, while separate completeness/validity rules record `FAIL`.

**Exercise 4:** Revision 6 has `event_at > as_of 14:00` and is excluded from the original run. With `as_of 15:00` and an appropriate cutoff, if revision 6 arrived and is valid, it beats revision 5. If it is a valid DELETE, the result is `DELETED`. Detecting an entirely lost batch requires expected batch/partition manifests, ingestion SLAs, and watermarks.

## 13. Checklist for Deploying Representative Selection into Pipelines

1. **Right keys and grain:** lock down source + business key, record type, partition, and snapshot point; never merge null keys.
2. **Separate events from state:** historical revisions are not automatically duplicates; retries sharing event ID must match in payload.
3. **Authoritative ordering:** revision/sequence per source contract; never default to ingestion time or physical order.
4. **Resolve ties before breaking ties:** use stable technical IDs only across candidates with **identical** business meaning.
5. **Do not hide latest errors:** invalid winning-revision payload → `NOT_EVALUATED` and input rule FAIL; never secretly fall back to old records.
6. **Do not resurrect deleted records:** tombstones are recorded as decisions with lineage, distinct from missing values.
7. **Lock timestamps and versions:** `as_of`, `knowledge_cutoff`, raw snapshot, source/identity policy, and `rule_version`.
8. **Keep evidence:** raw row ID, source event ID, chosen revision, candidate count, conflict/retry details, and reason code.
9. **Measure full denominators:** raw receipts, logical events, retries, conflicts, expected keys, decision coverage, and post-selection uniqueness.
10. **Operate safely:** unique constraints, idempotent upserts, concurrency control, quality gates, quarantine, watermark alerts, and reproducible replays.

**Key takeaway:** "Deterministic selection of representative records" does not mean deleting all key-duplicate rows or picking the last-arriving row. A trustworthy outcome relies on **proper grain and source versioning**, checking **whether tied revisions share the exact same meaning**, handling **retries, late older versions, and tombstones**, and **preserving full evidence whenever a decision cannot yet be made**. Combining SQL/Java, quality-gate controls, and explicitly denominated metrics enables DATA_QUALITY systems to guarantee snapshot uniqueness without losing business history.
