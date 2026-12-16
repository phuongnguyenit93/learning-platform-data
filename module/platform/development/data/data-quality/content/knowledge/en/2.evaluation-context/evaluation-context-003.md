# Defining Data Scope, Grain, and Business Keys

**Chapter:** Evaluation Context  
**Module:** `DATA_QUALITY`

Before asking "Is the data complete, valid, accurate, consistent, unique, and timely?", three foundational questions must be answered: **which data is being evaluated, what does each row represent, and how is the same business entity identified?** If answered wrongly, quality metrics—even when computed accurately in SQL—can lead to wrong conclusions.

For example, an order with three product line items is not three duplicate orders. A line item updated twice is not necessarily two duplicate rows. Conversely, ingesting the same payment event twice can inflate revenue if there is no rule to identify duplicate events.

## Learning Objectives

After this lesson, learners will be able to:

1. Define **evaluation scope** by source, entity, time, status, version, and data cutoff time.
2. Specify **row granularity** (*grain*) and distinguish event data, update history, and current-state snapshots.
3. Determine **business keys**, composite keys, and event keys, and distinguish them from technical keys.
4. Write SQL/Java checks based on the right scope and keys; analyze impacts on completeness, uniqueness, consistency, and other quality dimensions.
5. Propose handling for missing keys, replayed events, or version conflicts, and monitor quality across the pipeline.

## 1. Why Define Context Before Checking?

Suppose a system stores purchasing data in three forms:

| Dataset | One Row Represents | Example Identifying Key | Meaning of Two Rows with the Same `order_id` |
| --- | --- | --- | --- |
| `orders` | One order | `(tenant_id, source_system, order_id)` | Likely a duplicate **if** the table stores only one state per order. |
| `order_lines` | One product line item in an order | `(tenant_id, source_system, order_id, line_id)` | Completely valid because one order has multiple items. |
| `order_line_events` | One create/update event on a line item | `(tenant_id, source_system, event_id)` | Valid because the same line item changes over time. |

Running `COUNT(*) - COUNT(DISTINCT order_id)` on `order_lines` will falsely report different items in the same order as duplicates. Running that check on the event table will flag valid updates as errors. Before writing `GROUP BY`, establish **the business meaning of a row** and **the rule governing how many rows may exist for the same entity**.

A quality measurement should be phrased as follows:

> Within **scope S**, at **grain G**, by **key K**, and at **cutoff time T**, how many objects satisfy **rule R**?

Without any one of these components, results may lack reproducibility or be wrongly compared against other reports.

## 2. Defining Evaluation Scope: What Is Included and Excluded?

**Evaluation scope** defines the population of objects eligible to participate in a measurement. Scope is not merely a `WHERE` clause: it is an agreement among the data custodian, data provider, and result consumer.

| Question to Lock Down | Example for Order System | Risk If Omitted |
| --- | --- | --- |
| **Purpose of data use?** | Revenue reconciliation, customer support, or fraud prevention? | Applying the wrong quality threshold to a different task. |
| **Which entity / process?** | Order, line item, payment capture, or update event? | Wrong denominator and wrong uniqueness rules. |
| **Source and ID namespace?** | Tenant `A`, source `WEB`; or all sources `WEB`, `POS`. | Identical IDs from two sources mistaken for duplicates. |
| **Time range on which clock?** | Orders placed on 2026-11-01 in Vietnam time. | Confusing `ordered_at` with `ingested_at`, shifting day boundaries. |
| **Which statuses count?** | Include cancelled orders in ingestion checks; count only paid orders for revenue. | Filtering out the very failing records we need to detect. |
| **Cutoff time (*as-of*)?** | Data observed up to 06:00 on 2026-11-02. | Results shift when late data arrives or corrections occur. |
| **Exceptions and exclusions?** | Test environments, synthetic orders, uncommitted source data. | Metrics get diluted or artificially inflated. |

### 2.1. Distinguishing Event Time and Ingestion Time

Two common columns are:

- `ordered_at`: when the order occurred in the business (*event/business time*).
- `ingested_at`: when the record was ingested into the evaluation system (*processing/ingestion time*).

An order created at **23:58 on Nov 01** and ingested at **00:03 on Nov 02** belongs to Nov 01 when grouped by `ordered_at`, but belongs to Nov 02 when measuring ingestion volume by `ingested_at`. Both groupings are valid if named, defined clearly, and used consistently. To measure **latency**, examine both columns and rules for records arriving before event time due to clock skew.

For time intervals, use **inclusive start, exclusive end**: `[2026-11-01 00:00, 2026-11-02 00:00)`. This avoids double-counting records falling right on the boundary between two days. Specify timezones explicitly; never assume timezone-less timestamps implicitly mean UTC.

### 2.2. Observed Set Does Not Equal Expected Set

Running `COUNT(*)` on a target table only counts **records that arrived**. A stream that drops all data for an entire hour can still score 100% "non-NULL" on the remaining rows. To evaluate **record-count completeness**, you need an external reference such as a source ID list, source-published event count, contiguous sequence numbers, a reconciliation table, or time-based volume expectations.

Therefore, distinguish:

- **Attribute completeness:** do the observed rows contain all required fields?
- **Record completeness:** did the objects/events that should have been received actually appear?

Never declare record completeness based solely on non-`NULL` field rates in the target table.

## 3. Defining Grain: What Does One Row Represent?

**Grain** is the exact statement of what one row in a dataset represents. The best practical test question is: "If another row appears with the same values in certain columns, is it a valid new record, a new version of an old record, or a duplicate error?"

| Dataset Type | Typical Grain | When Are Multiple Rows for the Same Entity Valid? |
| --- | --- | --- |
| **Current snapshot** | One row per business entity in its latest known state. | Usually never; exceptions must be modeled explicitly. |
| **Change history** | One row per change version of an entity. | Valid when version or effective time differs. |
| **Event log** | One row per logical event; raw staging tables may contain replayed events. | Valid when `event_id` differs, even for the same business entity. |
| **Transaction / line detail** | One row per item or transaction component. | Valid when the same order has multiple `line_id`s. |
| **Aggregated** | One row per dimension and time-period combination, e.g., `(store_id, report_date)`. | Possible in intermediate staging; forbidden in finalized aggregates if no extra dimension exists. |

### Running Example: Line-Item Change Events

Suppose the system receives the following records (timestamps all fall on the same day, simplified for readability):

| Tenant | Source | `event_id` | `order_id` | `line_id` | `change_seq` | Quantity | Interpretation |
| --- | --- | --- | --- | --- | ---: | --- | --- |
| A | WEB | E01 | O-17 | L1 | 1 | 2 | Line L1 created. |
| A | WEB | E02 | O-17 | L1 | 2 | 3 | L1 updated, **not** a new order. |
| A | WEB | E03 | O-17 | L2 | 1 | 1 | Different product line in the same order. |
| B | WEB | E04 | O-17 | L1 | 1 | 1 | Different tenant; order ID validly reused. |
| A | POS | E05 | O-17 | L1 | 1 | 4 | Different source system; do not auto-merge with WEB. |
| A | WEB | E02 | O-17 | L1 | 2 | 3 | Same event E02 resent (*replay*). |

In this sample there are **6 physical ingestions**, **5 logical events** if event IDs are unique per tenant/source, and **4 current business line items** across all tenants/sources. Looking only at `tenant=A, source=WEB`, there are **4 ingestions**, **3 logical events**, and **2 current line items**. These counts differ because **grain and scope differ**, not because the counting is wrong.

In update history, the two rows for `O-17/L1` with `change_seq=1` and `change_seq=2` are valid. In the snapshot table, after version resolution, only the `change_seq=2` row of `O-17/L1` is kept as the latest state. Event `E02` received twice must be checked for duplication by **event key**, not conflated with the line item being updated twice.

## 4. Business Keys: By What Rules Is the Same Entity Identified?

A **business key** is one or more attributes that the business uses to identify the same entity within a defined **namespace**. A good key must distinguish distinct entities and remain stable over the horizon users need to track.

In the example above, suppose `order_id` is only unique per `(tenant_id, source_system)` pair, and `line_id` is only unique within an order. Then:

```text
Order key:         (tenant_id, source_system, order_id)
Order line key:    (tenant_id, source_system, order_id, line_id)
Logical event key: (tenant_id, source_system, event_id)
Version key:       (tenant_id, source_system, order_id, line_id, change_seq)
```

These keys serve **different questions**:

- The order line key asks "are two records referring to the same product line in an order?"
- The version key asks "do two records represent the same modification?"
- The event key asks "did the system receive the same message again?"

### 4.1. Business Keys Differ from Technical Keys

| Key Type | Example | Key Considerations |
| --- | --- | --- |
| **Business (natural) key** | `(tenant_id, source_system, order_id, line_id)` | Based on business identity contracts; may be composite. |
| **Surrogate (technical) key** | `order_line_sk = 812934` | Usually generated by the data warehouse; two business-duplicate rows can still receive distinct surrogate keys. |
| **Event / idempotency key** | `(tenant_id, source_system, event_id)` | Used to detect replays of the same event; must know whether the provider reuses IDs. |
| **Version key** | Order line key plus `change_seq` | Distinguishes valid states across history. |

A `PRIMARY KEY (order_line_sk)` constraint only proves the surrogate key has no duplicates. It **does not prove** the table has only one current row per business key. You must add a rule or unique constraint on the business key matching the target table's grain.

### 4.2. Never Assume Columns Form a Key Just Because Sample Data Has No Duplicates

Key selection should follow these steps:

1. Ask **source systems and business owners** within what scope IDs are issued, and whether they can be reused, changed, or merged.
2. Identify the **entity** to recognize: order, line item, event, or version.
3. Check **NULLs, empty strings, distinctness, and stability** of key components across multiple time periods and sources.
4. Test edge cases: same `order_id` across tenants, multiple lines in one order, amended records, replayed records, orders transferred across sources.
5. Document **ID normalization rules** if any: whitespace, letter casing, leading zeros like `001` vs. `1`, aliases. Normalize only when the source contract permits; blind `TRIM` or case folding can merge two genuinely distinct IDs.
6. Agree on how to resolve **key collisions** and identity changes: mapping tables, alias history, authoritative source precedence, or quarantine for investigation.

A composite key containing a `NULL` or empty string component is usually **insufficient to identify an entity**. Never map all missing IDs to a single literal like `UNKNOWN`, as that causes false collisions and can collapse multiple failing rows into one.

### 4.3. Time Can Be Part of a Key, Only When Semantically Valid

In a **latest-state snapshot** table, `(tenant_id, source_system, order_id, line_id)` must be unique. In a **history** table, that same key can appear multiple times if each row corresponds to a different `change_seq` or effective interval. For SCD2-style history, you must also check that **effective intervals do not overlap** improperly for the same key, in addition to verifying each version has a distinct identifier.

Adding `updated_at` to a key just to "make duplicates disappear" is dangerous: two erroneous records might carry different timestamps. Include time in a key only when the business truly defines a new entity by time (such as `(store_id, report_date)` for daily reports).

## 5. From Scope, Grain, and Keys to Quality Rules

Once context is locked in, each quality dimension gets a clear denominator and check:

| Quality Dimension | Context-Aware Rule Example | Denominator or Target Object |
| --- | --- | --- |
| **Completeness** | No missing component of the order line key; reconcile full count of source-published events. | Ingestions within scope; or total **expected** events from source to measure dropped records. |
| **Validity** | `change_seq > 0`, `quantity >= 0` per contract, non-blank ID fields. | Records/events to inspect; refunds may require separate quantity rules. |
| **Accuracy** | Quantity and unit price in finalized version match order management system. | Line items reconciled against an authoritative source. |
| **Consistency** | Events sharing key and `change_seq` do not carry conflicting payloads; line status aligns with order status. | Version groups or cross-table relationships within scope. |
| **Uniqueness** | Snapshot has one row per line-item key; logical events are not double-counted on replay. | Line-item key in snapshot; or event key in ingestion stream. |
| **Timeliness** | Events arrive before business deadline; snapshot reflects known versions at cutoff time. | Logical events in period, per defined `ordered_at`/`updated_at` and `ingested_at`. |

For example, **order line key completeness rate** can be defined as:

\[
\text{Completeness}_{\text{key}} = \frac{\text{Rows in scope with all key components present}}{\text{Total rows in scope}} \times 100\%.
\]

**Duplicate ingestion rate** can be defined as excess rows after keeping one record per valid event key, divided by total ingestions in scope. This metric differs from **snapshot business-key duplication rate**. State explicitly which measure is being reported; never lump both under "duplicate rate."

## 6. SQL Practice: Profiling with Proper Scope and Keys

Assume PostgreSQL and an ingestion table `stg_order_line_events` with minimal schema:

```sql
-- Illustrative column structure; no need to run CREATE TABLE in production.
-- tenant_id, source_system, event_id: TEXT
-- order_id, line_id, sku, status: TEXT
-- change_seq: BIGINT
-- quantity: INTEGER
-- unit_price: NUMERIC(14,2)
-- ordered_at, updated_at, ingested_at: TIMESTAMPTZ
```

**Example check contract:** evaluate only orders placed on **2026-11-01, UTC+07**, for tenant `A` and source `WEB`; data arrived before **06:00 on 2026-11-02** forms the *as-of* snapshot. Do not filter out `CANCELLED` status upfront, as cancelled orders still need key completeness and update-history checks. Computing revenue from valid statuses is handled as a separate business rule.

### 6.1. Counting Rows, Missing Keys, and Replayed Ingestions

```sql
WITH scoped AS (
    SELECT *
    FROM stg_order_line_events
    WHERE tenant_id = 'A'
      AND source_system = 'WEB'
      AND ordered_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ordered_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
), profile AS (
    SELECT
        COUNT(*) AS received_rows,
        COUNT(*) FILTER (
            WHERE order_id IS NULL OR BTRIM(order_id) = ''
               OR line_id IS NULL OR BTRIM(line_id) = ''
        ) AS missing_business_key_rows,
        COUNT(*) FILTER (
            WHERE event_id IS NULL OR BTRIM(event_id) = ''
        ) AS missing_event_id_rows,
        COUNT(*) FILTER (
            WHERE change_seq IS NULL OR change_seq <= 0
        ) AS invalid_sequence_rows
    FROM scoped
), replays AS (
    SELECT COALESCE(SUM(copies - 1), 0) AS extra_event_copies
    FROM (
        SELECT COUNT(*) AS copies
        FROM scoped
        WHERE event_id IS NOT NULL AND BTRIM(event_id) <> ''
        GROUP BY tenant_id, source_system, event_id
        HAVING COUNT(*) > 1
    ) repeated_event_ids
)
SELECT
    p.received_rows,
    p.missing_business_key_rows,
    p.missing_event_id_rows,
    p.invalid_sequence_rows,
    r.extra_event_copies,
    ROUND(100.0 * (p.received_rows - p.missing_business_key_rows)
          / NULLIF(p.received_rows, 0), 2) AS business_key_completeness_pct
FROM profile p
CROSS JOIN replays r;
```

Based on the **6 illustrative rows above**, filtering to tenant `A`, source `WEB` and assuming all those events fall within cutoff, yields **4 ingestions**, **0 missing-key rows**, and **1 replayed ingestion**. However, this metric is reliable only when the source contract guarantees `event_id` identifies a single logical event; if one ID is reused for two different payloads, that is an **event conflict**, and one record cannot simply be deleted.

Note: `NULL` in `ordered_at` is excluded by the time filter. In production, maintain a **separate metric on the unfiltered ingestion zone** to capture rows missing `ordered_at`; otherwise, in-scope metrics appear artificially cleaner because bad rows were dropped from the denominator. Similarly, events that never reached the target table require source reconciliation and cannot be detected by querying `stg_order_line_events` alone.

### 6.2. Checking Version Conflicts Before Building the Snapshot

If two events share the same line-item key and `change_seq` yet carry different business payloads, one cannot arbitrarily pick the "last arriving row." The query below detects **payload discrepancies** for the same version within the closed scope:

```sql
WITH scoped AS (
    SELECT *
    FROM stg_order_line_events
    WHERE tenant_id = 'A' AND source_system = 'WEB'
      AND ordered_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ordered_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
)
SELECT order_id, line_id, change_seq,
       COUNT(*) AS received_copies,
       COUNT(DISTINCT (sku, quantity, unit_price, status)) AS payload_variants
FROM scoped
WHERE order_id IS NOT NULL AND BTRIM(order_id) <> ''
  AND line_id IS NOT NULL AND BTRIM(line_id) <> ''
  AND change_seq IS NOT NULL
GROUP BY order_id, line_id, change_seq
HAVING COUNT(DISTINCT (sku, quantity, unit_price, status)) > 1;
```

When this query returns rows, quarantine the conflicting versions, reconcile with the source, and clarify the `change_seq` increment rules. If `event_id` matches yet payloads differ, a reconciliation check grouped by `event_id` is also needed; never treat that as a harmless replay. Fields included in payload comparisons must fully cover the critical business attributes of the event in the real system.

### 6.3. Building the Snapshot Only After Verifying Input Preconditions

After **verifying** that keys are present, replayed `event_id`s have identical payloads, and matching versions do not conflict, you can keep one record per event and select the latest version per order line:

```sql
WITH scoped AS (
    SELECT *
    FROM stg_order_line_events
    WHERE tenant_id = 'A' AND source_system = 'WEB'
      AND ordered_at >= TIMESTAMPTZ '2026-11-01 00:00:00+07'
      AND ordered_at <  TIMESTAMPTZ '2026-11-02 00:00:00+07'
      AND ingested_at <= TIMESTAMPTZ '2026-11-02 06:00:00+07'
), event_copies AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY tenant_id, source_system, event_id
               ORDER BY ingested_at DESC
           ) AS copy_no
    FROM scoped
), latest_versions AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY tenant_id, source_system, order_id, line_id
               ORDER BY change_seq DESC, updated_at DESC, event_id DESC
           ) AS version_no
    FROM event_copies
    WHERE copy_no = 1
)
SELECT tenant_id, source_system, order_id, line_id,
       change_seq, quantity, unit_price, status
FROM latest_versions
WHERE version_no = 1;
```

This is a **version selection example**, not a self-healing pipeline: output must be logged with counts of quarantined events, missing-key rows, conflicting versions, and cutoff time. The query assumes `change_seq` increments monotonically per order line; if the source only provides update timestamps or events arrive out of order, ordering rules and tie-breakers must be agreed upon beforehand.

In real pipelines, use an explicit **validation/quarantine** step to filter or block ineligible rows before the snapshot query, rather than letting `ROW_NUMBER()` arbitrarily pick a "winning row."

## 7. Representing Keys and Checking Identity Conditions in Java

Java `record` types express composite keys explicitly and provide value-based equality when grouping or storing in a `Set`/`Map`. The example below uses Java 17+:

```java
record OrderLineEvent(
        String tenantId,
        String sourceSystem,
        String eventId,
        String orderId,
        String lineId,
        long changeSeq) {}

record BusinessKey(
        String tenantId,
        String sourceSystem,
        String orderId,
        String lineId) {

    static BusinessKey from(OrderLineEvent e) {
        return new BusinessKey(
                required(e.tenantId(), "tenantId"),
                required(e.sourceSystem(), "sourceSystem"),
                required(e.orderId(), "orderId"),
                required(e.lineId(), "lineId"));
    }

    private static String required(String value, String name) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("MISSING_KEY_COMPONENT: " + name);
        }
        return value;
    }
}

record EventKey(String tenantId, String sourceSystem, String eventId) {
    static EventKey from(OrderLineEvent e) {
        if (e.eventId() == null || e.eventId().isBlank()) {
            throw new IllegalArgumentException("MISSING_EVENT_ID");
        }
        return new EventKey(e.tenantId(), e.sourceSystem(), e.eventId());
    }
}

// Interpretation example:
// BusinessKey.from(e) identifies an order line across multiple updates.
// EventKey.from(e) identifies a logical event to detect replays.
// (BusinessKey, changeSeq) identifies an order line version.
```

Key validation only answers whether components are present; it does **not** prove the key was issued properly, is non-duplicated at the source, or corresponds to a real order. When `MISSING_KEY_COMPONENT` occurs, the pipeline should preserve the raw record in an error zone, attach a violation code, and support traceability back to the source.

For `Map<EventKey, ...>`, if the same `EventKey` appears again, **compare business payloads** before concluding it is a safe replay; if payloads differ, record a conflict. Avoid auto-folding case, stripping leading zeros, or trimming whitespace from IDs without an explicit normalization contract.

## 8. Designing the Evaluation Process and Pipeline Monitoring

A practical data quality process can follow this flow:

```mermaid
flowchart TD
    A[Define Purpose of Use] --> B[Lock Scope and Cutoff Time]
    B --> C[Identify Grain and Key Types]
    C --> D[Profiling: NULLs, Key Groups, Versions, Latency]
    D --> E{Record / Version Valid?}
    E -->|Yes| F[Verified Replay Deduplication]
    F --> G[Build Snapshot or History at Proper Grain]
    E -->|No| H[Quarantine, Log Error Code, Reconcile Source]
    G --> I[Compute Metrics with Proper Denominator]
    H --> I
    I --> J[Monitor, Alert, Investigate, and Backfill]
```

To make results auditable and comparable, each run should persist at least: `rule_id`, rule version, dataset name, **scope_id** or filters used, **grain**, **key_columns**, `window_start`, `window_end`, `as_of`, input row count, eligible row count, failing row count, calculation method, threshold, accountable owner, and path to failing records. In particular, an apparent quality rate increase while the **denominator shrinks** may simply indicate misfiltered data.

Valuable monitoring signals include: event count vs. source, missing-rate per key component, duplicate `event_id` rate, conflicting version count, snapshot business-key uniqueness violations, p95/p99 latency, quarantined record count, and backfill volume. Segment by tenant, source, and time window so aggregate numbers do not hide a failing source.

### Design Pitfalls to Avoid

| Pitfall | Consequence | Fix |
| --- | --- | --- |
| Using `order_id` as key for an order-line table. | Distinct product lines flagged as duplicates. | Add `line_id` and required ID namespace. |
| Counting all updates as duplicates. | Drops valid history. | Separate event, version, and snapshot grains. |
| Relying on surrogate keys to prove business uniqueness. | Business duplicates slip through. | Validate against the target table's business key. |
| Filtering to rows with valid timestamps, then reporting "100% complete." | Rows missing timestamps are hidden from the denominator. | Measure input errors before filtering; disclose exclusions. |
| Using `MAX(updated_at)` to auto-resolve all conflicts. | Picks wrong versions or hides upstream bugs. | Check version uniqueness, ordering, and payload first. |
| Comparing rates across periods with different scopes or cutoffs. | False alerts or illusory improvements. | Store scope, keys, and as-of definitions with metrics. |

## 9. Case Study Exercise

A system's staging table holds **1,200 ingestions** of order-line updates for tenant `A`, source `WEB`, for a closed business day. Profiling observes:

- **18 ingestions** miss at least one component of the order-line business key.
- **24 excess rows** caused by the same logical event key arriving multiple times with identical payloads; all of those events have complete line-item keys.
- After removing replays, among the valid line-item keys there are **5 pairs of conflicting versions** with differing quantities at the same `change_seq`.

**Questions:**

1. Compute the order-line key completeness rate at the **ingestion** level.
2. Compute the duplicate ingestion rate over total ingestions (do not call this snapshot duplication rate).
3. Why can you not add `18 + 24 + 5` and conclude there are exactly 47 distinct failing rows?
4. If order `O-17` has three `line_id`s and each line has two valid update versions, how many rows does the history table need? How many rows does the current snapshot table need?
5. When comparing received event counts with expected counts from the source, what additional information is needed?

**Reference Answers:**

1. Key completeness rate = `(1,200 - 18) / 1,200 × 100% = 98.5%`.
2. Duplicate ingestion rate = `24 / 1,200 × 100% = 2%`.
3. Because **5 conflicting pairs** counts version groups/pairs, not distinct failing rows. Some rows may also violate multiple rules simultaneously; you must count distinct records or key groups over the same defined population to draw a conclusion.
4. Assuming one row per version and no replays, the **history table has 3 × 2 = 6 rows**; the **snapshot table has 3 rows** (one latest row per `line_id`).
5. You need the total count or manifest of events **declared by the source to be sent**, time range, filter conditions, source version, cutoff time, and rules for late-arriving or backfilled events.

## Key Takeaways

- **Scope** answers *which dataset and at what time*; **grain** answers *what each row represents*; **business key** answers *what defines the same entity*.
- The same `order_id` can validly appear multiple times in order-line and event-log tables. Uniqueness keys must match the **exact grain** and **ID namespace**.
- One cannot infer "business uniqueness" from surrogate keys, nor infer "record-set completeness" solely from rows that arrived.
- When multiple versions exist, distinguish **replays**, **valid updates**, and **payload conflicts** before building snapshots.
- Every quality metric in `DATA_QUALITY` must be bound to **purpose, denominator, key, time window, cutoff time, and remediation action**. This is the foundation for using SQL/Java to check, detect anomalies, handle bad records, and reliably monitor pipelines.
