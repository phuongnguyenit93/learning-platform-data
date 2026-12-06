# Reconciling Data After Joins, Aggregations, and Deduplication

In the **Quality and Lineage** chapter of the **DATA_PROCESSING** module, a pipeline may normalize, filter, transform, group, join, and aggregate data using Java Collections, the Stream API, SQL, or batch/streaming engines. A step finishing without throwing exceptions **does not prove outputs are right**: joins can duplicate records, deduplication can pick the wrong version, and aggregations can drop groups or double-count values.

**Data reconciliation** compares inputs, outputs, and permitted transformations between stages. You define **invariants** on record counts, keys, monetary amounts, excluded record sets, and source–target relationships, then verify them on every batch or window. Reconciliation results should be stored alongside **lineage** to explain which source and rule produced a given record or total.

After this lesson, you will:

- Distinguish row counts, unique key counts, group counts, filtered records, and records superseded during deduplication.
- Detect **join fan-out**, unmatched join keys, and dropped records from `INNER JOIN`.
- Deduplicate deterministically by priority order and reconcile pre/post-dedup results.
- Reconcile counts and monetary totals across joins, `GROUP BY`, and the Java Stream API.
- Design verification reports keyed by `batchId`, processing rules, snapshots, and lineage.
- Handle edge cases involving `NULL`, decimals, late data, retries, restarts, and distributed partitions.

## 1. How Does Reconciliation Differ from Validation?

**Validation** answers: "Does an individual record match expected format and business rules?" For example, `orderId` is non-empty, `amountVnd` is non-negative, and `customerId` is well-formed.

**Reconciliation** answers: "After transformations, is the entire dataset still accurate and complete for its processing purpose?" For example:

- The source has 6 events across 5 orders; selecting the latest version must leave 5 orders, with 1 old event superseded.
- Of those 5 orders, 4 match a customer and 1 does not; the unmatched record must be accounted for.
- Total order value is 360,000 VND; matched orders total 290,000 VND, unmatched total 70,000 VND.
- The customer-segment report must total 290,000 VND; if it totals 450,000 VND, a join likely duplicated rows.

**Lineage** adds: "Which exact orders, data versions, and aggregation rules produced the 210,000 VND row for segment A?"

```mermaid
flowchart LR
    A["Raw events"] --> B["Normalize + validate"]
    B --> C["Dedup by orderId"]
    C --> D["Join customer"]
    D --> E["Aggregate by segment"]
    E --> F["Report"]
    B -. "Error count / quarantine" .-> Q["Audit + quarantine"]
    C -. "Dropped rows + key/version" .-> Q
    D -. "Matched / unmatched / fan-out" .-> Q
    E -. "Per-group count + sum" .-> Q
    Q --> R["Reconciliation report + lineage"]
```

Reconciliation does not always require **identical row counts at every stage**. Filtering, deduplication, one-to-many joins, and grouping legitimately change cardinality. What matters is knowing beforehand **which cardinality changes are permitted** and proving each one.

## 2. Running Sample Dataset

Suppose we ingest order-change events, enrich with customer info, and aggregate revenue by segment. Raw event set:

| ingest_seq | order_id | customer_id | amount_vnd | version_no |
| ---: | --- | --- | ---: | ---: |
| 1 | O-101 | C01 | 100000 | 1 |
| 2 | O-101 | C01 | 120000 | 2 |
| 3 | O-102 | C02 | 80000 | 1 |
| 4 | O-103 | C03 | 50000 | 1 |
| 5 | O-104 | C99 | 70000 | 1 |
| 6 | O-105 | C01 | 40000 | 1 |

`O-101` appears twice because it updated from 100,000 to 120,000 VND. By rule, the highest `version_no` wins; on ties, higher `ingest_seq` breaks the tie. `ingest_seq` must be unique and stable within the reconciled snapshot.

Customer lookup table:

| customer_id | segment |
| --- | --- |
| C01 | A |
| C02 | B |
| C03 | A |

`C99` does not exist in the customer catalog. This scenario is kept intentionally to inspect **unmatched** handling.

Clean post-deduplication result has 5 orders:

| order_id | customer_id | amount_vnd |
| --- | --- | ---: |
| O-101 | C01 | 120000 |
| O-102 | C02 | 80000 |
| O-103 | C03 | 50000 |
| O-104 | C99 | 70000 |
| O-105 | C01 | 40000 |

Expected reconciliation checkpoints:

| Stage | Row Count | Total amount_vnd | Explanation |
| --- | ---: | ---: | --- |
| Raw events | 6 | 460000 | Two versions of O-101 |
| After dedup | 5 | 360000 | Dropped old version worth 100000 |
| Matched join | 4 | 290000 | O-104 lacks a customer |
| Unmatched | 1 | 70000 | Must enter audit/quarantine |
| Segment A aggregate | 3 orders | 210000 | O-101, O-103, O-105 |
| Segment B aggregate | 1 order | 80000 | O-102 |

These figures are **verification expectations** for the sample dataset, not a universal error-acceptance policy. In strict business environments, even a single unmatched customer can block batch publication.

## 3. Defining Invariants for Each Transformation

### 3.1. Deduplication

Given valid inputs, one winning version per business key, and no other filters:

\[
\text{rawRows} = \text{selectedRows} + \text{supersededRows}
\]

In the example: **6 = 5 + 1**.

Also verify:

- `selectedRows = COUNT(DISTINCT order_id)`, provided `order_id` is non-`NULL` and keys are normalized consistently.
- No `order_id` appears more than once after dedup.
- Each retained record holds the highest version per published selection ordering.
- Every superseded record carries an `order_id`, `ingest_seq`, and exclusion reason trail.

**Never directly compare monetary totals before and after dedup** expecting them to match: old events represent superseded state values. Here `460000 - 360000 = 100000` is **explained** by O-101's old version, not lost revenue.

When an invalid-data rejection step also exists, separate disjoint sets:

\[
\text{rawRows} =
\text{rejectedRows} + \text{supersededRows} + \text{selectedRows}
\]

Use this equation only when every raw row receives **exactly one** classification. Never lump `filtered` (business exclusion), `skipped` (error bypass), and `superseded` (older version) together, as their causes and quality implications differ sharply.

### 3.2. Joins

With a `LEFT JOIN` from deduplicated orders to a customer table having **at most one row per `customer_id`**:

\[
\text{dedupRows} = \text{matchedRows} + \text{unmatchedRows}
\]

\[
\text{dedupAmount} = \text{matchedAmount} + \text{unmatchedAmount}
\]

With sample data: **5 = 4 + 1** and **360000 = 290000 + 70000**.

Both equalities hold in this additive form only when amounts are unaltered and each order produces **exactly one row** after `LEFT JOIN`. If the customer table has multiple rows per `customer_id`, the join multiplies rows. For intentional one-to-many joins, define value allocation rules or aggregate at the matching grain.

`INNER JOIN` outputs only matched rows; thus **4** rows and **290000** VND cannot serve as total post-dedup orders/revenue. Unmatched excluded rows must also be reconciled.

### 3.3. Aggregation

Assuming every matched order belongs to exactly one `segment`:

\[
\sum_{\text{segment}} \text{orderCount} = \text{matchedRows}
\]

\[
\sum_{\text{segment}} \text{revenueVnd} = \text{matchedAmount}
\]

In the example: **3 + 1 = 4** and **210000 + 80000 = 290000**.

Verify group counts, valid group keys, time/snapshot bounds, `NULL` rules, and numeric types as well. When grouping across multiple dimensions, clarify how many groups each record contributes to; in multi-level reports with subtotals, never sum subtotals together with detail rows.

## 4. Hands-On SQL Examples on PostgreSQL

This section creates **temporary tables** solely for hands-on practice and runs reconciliation queries. PostgreSQL supports `ROW_NUMBER()`, `FILTER`, and `EXCEPT ALL` used below.

### 4.1. Creating the Test Dataset

```sql
CREATE TEMP TABLE raw_orders (
    ingest_seq BIGINT PRIMARY KEY,
    order_id TEXT NOT NULL,
    customer_id TEXT NOT NULL,
    amount_vnd NUMERIC(18, 0) NOT NULL,
    version_no INTEGER NOT NULL
);

CREATE TEMP TABLE customers (
    customer_id TEXT PRIMARY KEY,
    segment TEXT NOT NULL
);

INSERT INTO raw_orders
    (ingest_seq, order_id, customer_id, amount_vnd, version_no)
VALUES
    (1, 'O-101', 'C01', 100000, 1),
    (2, 'O-101', 'C01', 120000, 2),
    (3, 'O-102', 'C02',  80000, 1),
    (4, 'O-103', 'C03',  50000, 1),
    (5, 'O-104', 'C99',  70000, 1),
    (6, 'O-105', 'C01',  40000, 1);

INSERT INTO customers(customer_id, segment)
VALUES
    ('C01', 'A'),
    ('C02', 'B'),
    ('C03', 'A');
```

The primary key on `customers` enforces the assumption that **one `customer_id` has one row** in this catalog snapshot. Historical SCD Type 2 dimensions can store multiple versions per customer; accurate joins require matching effective intervals (`valid_from`/`valid_to`) or picking a snapshot.

### 4.2. Picking Winners via `ROW_NUMBER()` Windowing

```sql
WITH ranked AS (
    SELECT
        r.*,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY version_no DESC, ingest_seq DESC
        ) AS rn
    FROM raw_orders r
)
SELECT ingest_seq, order_id, customer_id, amount_vnd, version_no
FROM ranked
WHERE rn = 1
ORDER BY order_id;
```

This yields 5 rows totaling 360,000 VND. `PARTITION BY order_id` defines the dedup key; `ORDER BY version_no DESC, ingest_seq DESC` determines the winner. Because `ingest_seq` is unique, selection order is unambiguous in the sample data.

Do not replace `ROW_NUMBER()` with an unconditional `DISTINCT`. `DISTINCT` only collapses rows matching across **all selected columns**, never picking the latest version of a business key.

### 4.3. Reconciling Counts and Amounts After Dedup and Join

```sql
WITH ranked AS (
    SELECT r.*,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY version_no DESC, ingest_seq DESC
           ) AS rn
    FROM raw_orders r
),
dedup AS (
    SELECT order_id, customer_id, amount_vnd
    FROM ranked
    WHERE rn = 1
),
joined AS (
    SELECT
        d.order_id, d.amount_vnd,
        c.customer_id AS matched_customer_id,
        c.segment
    FROM dedup d
    LEFT JOIN customers c
        ON d.customer_id = c.customer_id
)
SELECT
    (SELECT COUNT(*) FROM raw_orders) AS raw_rows,
    (SELECT COUNT(*) FROM dedup) AS dedup_rows,
    (SELECT COUNT(*) FROM raw_orders)
      - (SELECT COUNT(*) FROM dedup) AS superseded_rows,
    (SELECT COUNT(*) FROM joined) AS left_join_rows,
    (SELECT COUNT(*) FROM joined
        WHERE matched_customer_id IS NOT NULL) AS matched_rows,
    (SELECT COUNT(*) FROM joined
        WHERE matched_customer_id IS NULL) AS unmatched_rows,
    (SELECT COALESCE(SUM(amount_vnd), 0)
        FROM dedup) AS dedup_amount,
    (SELECT COALESCE(SUM(amount_vnd), 0)
        FROM joined
        WHERE matched_customer_id IS NOT NULL) AS matched_amount,
    (SELECT COALESCE(SUM(amount_vnd), 0)
        FROM joined
        WHERE matched_customer_id IS NULL) AS unmatched_amount;
```

Expected output:

```text
raw_rows         = 6
dedup_rows       = 5
superseded_rows  = 1
left_join_rows   = 5
matched_rows     = 4
unmatched_rows   = 1
dedup_amount     = 360000
matched_amount   = 290000
unmatched_amount = 70000
```

In a real job, do not compute `supersededRows = rawRows - dedupRows` if rejections, skips, or other source-event states exist. Tally from **actual dedup decisions** (e.g., `rn > 1`) with distinct counters per outcome.

### 4.4. Post-Join Aggregation and Sum Reconciliation

```sql
WITH ranked AS (
    SELECT r.*,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY version_no DESC, ingest_seq DESC
           ) AS rn
    FROM raw_orders r
),
dedup AS (
    SELECT order_id, customer_id, amount_vnd
    FROM ranked
    WHERE rn = 1
)
SELECT c.segment,
       COUNT(*) AS order_count,
       SUM(d.amount_vnd) AS revenue_vnd
FROM dedup d
JOIN customers c ON c.customer_id = d.customer_id
GROUP BY c.segment
ORDER BY c.segment;
```

Output:

```text
segment | order_count | revenue_vnd
--------+-------------+------------
A       | 3           | 210000
B       | 1           |  80000
```

**Reading grain:** one report row represents **one segment**, while one post-dedup source row represents **one order**. Thus `GROUP BY` shrinks 4 matched orders down to 2 groups while preserving `order_count = 4` and `revenue_vnd = 290000`.

## 5. Detecting Join Fan-Out and Lost Records

A classic bug is having **two rows for C01** in the customer table (due to duplicate imports or unpinned historical versions). Both O-101 and O-105 then match two C01 rows, inflating results from 4 to **6 matched rows**. Total revenue gains an extra `120000 + 40000 = 160000`, jumping to **450000 VND**.

### 5.1. Checking Dimension Cardinality Before Joining

```sql
WITH suspicious_customers(customer_id, segment) AS (
    VALUES
        ('C01', 'A'),
        ('C01', 'A'),
        ('C02', 'B'),
        ('C03', 'A')
)
SELECT customer_id, COUNT(*) AS copies
FROM suspicious_customers
GROUP BY customer_id
HAVING COUNT(*) > 1;
```

This query catches `C01` having two rows. In production tables, enforce unique constraints or uniqueness checks on the **exact keys used in the join**. For SCD Type 2 dimensions, uniqueness may be `(customer_id, effective_version)` joined by effective date; blindly forcing `UNIQUE(customer_id)` destroys valid history.

### 5.2. Checking Output Row Counts Per Source Key

For an expected one-to-one or many-to-one join:

```sql
-- Illustrative when deduplicated data lives in a dedup_orders table.
SELECT
    d.order_id,
    COUNT(*) AS output_rows
FROM dedup_orders d
LEFT JOIN customers c ON c.customer_id = d.customer_id
GROUP BY d.order_id
HAVING COUNT(*) <> 1;
```

This query **applies to a pipeline-created `dedup_orders` table**, not the temporary tables from Section 4. Under `LEFT JOIN`, an unmatched key still emits **one row** with `NULL` right-side columns. Hence `COUNT(*) <> 1` detects fan-out or duplicate left-side keys rather than unmatched rows; tally `c.customer_id IS NULL` separately.

### 5.3. When `INNER JOIN` Is Required

If business rules recognize only orders for valid customers, `INNER JOIN` may be appropriate, yet you must record unmatched order counts and associated revenue. Use `LEFT JOIN` to detect and isolate them:

```sql
WITH latest AS (
    SELECT *,
           ROW_NUMBER() OVER (
               PARTITION BY order_id
               ORDER BY version_no DESC, ingest_seq DESC
           ) AS rn
    FROM raw_orders
)
SELECT d.order_id, d.customer_id, d.amount_vnd
FROM latest d
LEFT JOIN customers c ON c.customer_id = d.customer_id
WHERE d.rn = 1
  AND c.customer_id IS NULL
ORDER BY d.order_id;
```

Output is solely `O-104 / C99 / 70000`. The pipeline can route this item to **quarantine** for later enrichment or fail the batch. Never silently fold unmatched revenue into another bucket unless explicitly permitted and documented by business rules.

## 6. Deduplication Needs Deterministic Policy

### 6.1. Choosing the Right Business Key and Meaning of "Duplicate"

Distinguish at least three types of duplication:

| Case | Key Typically Checked | Handling |
| --- | --- | --- |
| Same event redelivered on retry | `eventId` or idempotency key | Apply the same event once |
| Multiple versions of one entity | `orderId` + ordered version/timestamp | Pick winning version or retain history |
| Two distinct transactions with identical fields | Distinct transaction/source IDs | Keep both if genuinely separate transactions |

For instance, two orders sharing `customerId` and `amountVnd` are **not** duplicates if `orderId` differs. Conversely, a retried event sharing `eventId` is a delivery duplicate even if redelivered later.

### 6.2. Version Selection Rules

When extracting current state:

1. Define the identity key, e.g., normalized `orderId`.
2. Define priority ordering: ascending `version_no`; on ties, ascending `ingest_seq`.
3. Ensure the tie-breaker is stable and unique, or handle ties explicitly.
4. Keep the winner and log superseded records with reasons.
5. Verify no duplicate keys remain and winners obey the rule.

**Warning:** `ingest_seq` reflects arrival order, not necessarily source occurrence order. If sources deliver out of order, picking "whichever arrived last" can choose stale data. With CDC or versioned updates, prefer meaningful source versions/sequences. With tombstone/delete events, define deletion handling instead of treating a record with empty fields as the valid latest version.

### 6.3. Deduplication Differs from `distinct()`

In the Java Stream API, `distinct()` relies on `equals()/hashCode()`. It does not know "per `orderId`, keep only the record with maximum `version_no`". Given two records differing in amount or version, plain `distinct()` retains both. Group by key and apply explicit version comparison.

## 7. Java 17 Example: Reconciliation with Collections and the Stream API

This standalone **JDK 17** program simulates `dedup → join → aggregation → reconciliation`. To preserve exact monetary math, it uses `BigDecimal` and avoids updating shared counters inside `parallelStream()`.

```java
import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public class ReconciliationExample {
    record RawOrder(long ingestSeq, String orderId, String customerId,
                    BigDecimal amountVnd, int versionNo) {}

    record Customer(String id, String segment) {}

    record Stats(long count, BigDecimal amountVnd) {
        Stats plus(Stats other) {
            return new Stats(
                Math.addExact(count, other.count),
                amountVnd.add(other.amountVnd)
            );
        }
    }

    static BigDecimal money(long vnd) {
        return BigDecimal.valueOf(vnd);
    }

    static void require(boolean condition, String message) {
        if (!condition) {
            throw new IllegalStateException(message);
        }
    }

    public static void main(String[] args) {
        List<RawOrder> raw = List.of(
            new RawOrder(1, "O-101", "C01", money(100000), 1),
            new RawOrder(2, "O-101", "C01", money(120000), 2),
            new RawOrder(3, "O-102", "C02", money(80000), 1),
            new RawOrder(4, "O-103", "C03", money(50000), 1),
            new RawOrder(5, "O-104", "C99", money(70000), 1),
            new RawOrder(6, "O-105", "C01", money(40000), 1)
        );

        Map<String, Customer> customers = Map.of(
            "C01", new Customer("C01", "A"),
            "C02", new Customer("C02", "B"),
            "C03", new Customer("C03", "A")
        );

        Comparator<RawOrder> newestFirst =
            Comparator.comparingInt(RawOrder::versionNo)
                      .thenComparingLong(RawOrder::ingestSeq);

        // 1. Pick one winning version per orderId.
        Map<String, RawOrder> latestByOrderId = new HashMap<>();
        for (RawOrder order : raw) {
            latestByOrderId.merge(
                order.orderId(),
                order,
                (oldValue, newValue) ->
                    newestFirst.compare(oldValue, newValue) >= 0
                        ? oldValue : newValue
            );
        }

        int supersededRows = raw.size() - latestByOrderId.size();
        BigDecimal dedupAmount = latestByOrderId.values().stream()
            .map(RawOrder::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        // 2. Look up at most one customer per remaining order.
        Map<String, Stats> bySegment = new TreeMap<>();
        List<String> unmatchedOrderIds = new ArrayList<>();
        long matchedRows = 0L;
        BigDecimal matchedAmount = BigDecimal.ZERO;
        BigDecimal unmatchedAmount = BigDecimal.ZERO;

        for (RawOrder order : latestByOrderId.values()) {
            Customer customer = customers.get(order.customerId());
            if (customer == null) {
                unmatchedOrderIds.add(order.orderId());
                unmatchedAmount = unmatchedAmount.add(order.amountVnd());
                continue;
            }

            matchedRows++;
            matchedAmount = matchedAmount.add(order.amountVnd());
            bySegment.merge(
                customer.segment(),
                new Stats(1, order.amountVnd()),
                Stats::plus
            );
        }

        // 3. Reconcile both row counts and monetary sums.
        long groupCount = bySegment.values().stream()
            .mapToLong(Stats::count).sum();
        BigDecimal groupAmount = bySegment.values().stream()
            .map(Stats::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);

        require(raw.size() == latestByOrderId.size() + supersededRows,
                "Record count mismatch after dedup");
        require(latestByOrderId.size()
                    == matchedRows + unmatchedOrderIds.size(),
                "Record count mismatch after join");
        require(dedupAmount.compareTo(
                    matchedAmount.add(unmatchedAmount)) == 0,
                "Total amount mismatch after join");
        require(groupCount == matchedRows,
                "Order count mismatch after aggregate");
        require(groupAmount.compareTo(matchedAmount) == 0,
                "Total amount mismatch after aggregate");

        System.out.printf(
            "raw=%d, dedup=%d, superseded=%d%n",
            raw.size(), latestByOrderId.size(), supersededRows
        );
        System.out.printf(
            "matched=%d, unmatched=%d, dedupAmount=%s%n",
            matchedRows, unmatchedOrderIds.size(), dedupAmount
        );
        bySegment.forEach((segment, stats) ->
            System.out.printf(
                "%s: count=%d, amount=%s%n",
                segment, stats.count(), stats.amountVnd()
            )
        );
        System.out.println("unmatchedOrderIds=" + unmatchedOrderIds);
    }
}
```

Output (`unmatchedOrderIds` ordering is not guaranteed in general because `HashMap` has no deterministic iteration order):

```text
raw=6, dedup=5, superseded=1
matched=4, unmatched=1, dedupAmount=360000
A: count=3, amount=210000
B: count=1, amount=80000
unmatchedOrderIds=[O-104]
```

Explanation:

- `Map.merge` selects the largest `versionNo` and uses `ingestSeq` as tie-breaker.
- `Map.of` guarantees the sample catalog cannot hold duplicate keys; in production, check **the source data before building the map** so duplicate-catalog defects are not silently masked.
- `TreeMap` merely sorts printed groups by name; `HashMap` iteration order is never used to choose winning versions.
- `BigDecimal.compareTo(...) == 0` compares numerical value. `BigDecimal.equals` also compares scale, so `1.0` and `1.00` test unequal.
- `require` fails fast if invariants break. In production pipelines, replace it with structured audit results tagged by `runId` and severity, publishing only after mandatory quality gates pass.

**Note on join cardinality in the example:** `Map<String, Customer>` models many orders → one customer. If the catalog has multiple rows per `customerId` and the pipeline needs all of them, never use a plain map that silently overwrites records; classify the relationship and join at the appropriate grain.

## 8. Reconciling Aggregations: Watch Numeric Types and `NULL`

### Currency and Precision

For revenue, prefer SQL `NUMERIC/DECIMAL` and Java `BigDecimal`, or integer minor units when value bounds and conversions are well-defined. Avoid `double` in financial calculations due to binary representation error.

When aggregations involve currency conversions or rounding, reconcile against the **exact rounding rule**:

- Summing per-row converted-and-rounded amounts can differ from converting the total and rounding afterward.
- When business rules require rounding per transaction, the reconciliation reference must be **the sum of properly rounded values**, not a closely approximating calculation.
- When using `double` for non-exact physical measurements, business-approved tolerances may apply; never allow arbitrary discrepancies on monetary sums.

### `NULL` and Default Values

In SQL:

```sql
SELECT COUNT(*) AS row_count,
       COUNT(amount_vnd) AS non_null_amount_count,
       COALESCE(SUM(amount_vnd), 0) AS total_amount
FROM raw_orders;
```

`COUNT(*)` counts all rows; `COUNT(column)` skips `NULL`. `SUM(column)` skips `NULL` and returns `NULL` if no non-null values exist. In the sample schema, `amount_vnd` is `NOT NULL`; on other sources, track missing-value counts explicitly. Never use `COALESCE` to hide missing critical fields when policy demands flagging errors.

In joins, `NULL` in a right-hand key column commonly flags unmatched rows. If the right-hand key itself can be `NULL`, pick a guaranteed non-null column from the schema or design a dedicated check. Also define `NULL` matching rules on join keys alongside case, whitespace, and Unicode normalization.

### Segment-by-Segment Reconciliation

Checking only the global total misses offsetting bugs: if region A drops 100,000 VND while region B gains 100,000 VND, the grand total still matches. Reconcile across multiple grains:

| Reconciliation Grain | Question |
| --- | --- |
| Whole batch | Do total row counts and monetary sums match? |
| Day or hour | Are there time-boundary shifts or late arrivals? |
| Customer / region / segment | Is any group missing, extra, or relabeled? |
| Business key | Are items dropped, duplicated, wrong-versioned, or wrong-valued? |
| Partition / worker | Is there overlap or duplication across partitions? |

When source and target retain matching granularity, use a keyed `FULL OUTER JOIN` or bidirectional `EXCEPT ALL` to catch set differences rather than comparing totals alone:

```sql
-- Illustrative given two tables with identical schemas: expected_rows and actual_rows.
SELECT order_id, amount_vnd FROM expected_rows
EXCEPT ALL
SELECT order_id, amount_vnd FROM actual_rows;

SELECT order_id, amount_vnd FROM actual_rows
EXCEPT ALL
SELECT order_id, amount_vnd FROM expected_rows;
```

`EXCEPT ALL` preserves multiplicity in differences, making it effective for spotting duplicate or extra rows. Both tables must reflect the **exact same time bounds and consistent snapshots**, with identical data types and normalization rules.

## 9. Designing Audits and Lineage for Every Run

Each reconciliation run should carry a `runId` or `batchId` and enough metadata to reproduce the check:

| Metadata Field | Example | Purpose |
| --- | --- | --- |
| `run_id` | `orders-2026-11-28-v3` | Correlate all metrics from the same run |
| `source_snapshot` | Commit/LSN, file checksum, or version | Identify exact input scope |
| `rule_version` | `dedup-v2`, `join-v5` | Explain applied logic |
| `stage` | `raw`, `dedup`, `join`, `aggregate` | Pinpoint the diverging stage |
| `partition_id` | `2026-11-28/HCM` | Spot partitioning errors or overlaps |
| `input_count` / `output_count` | 6 / 5 | Row count reconciliation |
| `filtered_count` / `superseded_count` / `rejected_count` | 0 / 1 / 0 | Distinguish causes of count reduction |
| `matched_count` / `unmatched_count` | 4 / 1 | Join quality and lost links |
| `input_sum` / `output_sum` | At the stage's grain | Verify value preservation or transformation |
| `validation_status` | `PASS`, `WARN`, `FAIL` | Decide eligibility for publication |

Record-level lineage can capture:

```text
report(segment=A, revenue=210000)
  ├─ O-101 / winning ingest_seq=2 / amount=120000
  ├─ O-103 / winning ingest_seq=4 / amount=50000
  └─ O-105 / winning ingest_seq=6 / amount=40000

O-101 / ingest_seq=1 / amount=100000
  └─ superseded by ingest_seq=2

O-104 / ingest_seq=5 / amount=70000
  └─ unmatched customer C99 → quarantine
```

You do not need to embed millions of IDs inside one report row. Store a *manifest* listing sources/partitions/versions, mapping tables `output_key → source_keys`, exclusion decision logs, counters, and per-partition checksums. Balance lineage granularity against storage costs and access controls for sensitive data.

### Pre-Publication Quality Gates

Example policy:

1. **FAIL** if duplicate keys remain after dedup or a one-to-one join fans out.
2. **FAIL** if output totals differ from expected input totals after accounting for all excluded records.
3. **FAIL or QUARANTINE** on unmatched records per business contract; never ignore silently.
4. **WARN** if record counts swing abnormally relative to history, even when hard invariants pass.
5. **PUBLISH** once mandatory gates pass, recording audit metrics and versions.

In the sample data, **the single unmatched row is intentional**. If policy demands `unmatchedCount = 0`, the sample batch must end in `FAIL` or `WAITING_REPAIR` even though all additions are arithmetically sound.

## 10. Late Data, Retries, Batch, and Streaming

### Batch and Restarts

In batch jobs, a stage may re-run after a DB error or worker crash. Writing to a target table without unique keys/upserts can double data even with unchanged inputs. Pair reconciliation with:

- Pinned `runId`, snapshot, or input bounds.
- Output unique keys matching the grain (`orderId` or `segment + businessDate`).
- Explicit `INSERT`, `UPSERT`, partition replacement, or staging + atomic publish policies.
- Checkpoints bound to committed data; avoid marking completion before the writer commits.
- Rules preventing re-counting items already processed in earlier attempts.

**Do not equate "restart succeeded" with "end-to-end exactly-once"** when pipelines span files, HTTP APIs, or non-transactional sinks. Implement idempotency and independent reconciliation at receivers.

### Streaming and Late Data

For continuous event streams:

```text
Event source → normalize → dedup(eventId / orderId+version)
             → join dimension by effective time
             → window aggregate
             → sink upsert/retract → reconciliation
```

Key questions that must be answered:

- **Event time or processing time?** Does an order occurring at 23:59 and arriving at 00:02 belong to yesterday or today?
- **Watermark / allowed lateness?** When is a window deemed complete enough to report?
- **Correction / retraction?** When `O-101` updates from 100,000 to 120,000, add the **20,000 delta** or republish the revised total—never add the full 120,000 on top of the old number.
- **State TTL?** If dedup state expires too early, a late retry may be treated as a brand-new event.
- **Dimension version?** A customer's segment can shift from A to B; clarify whether joins use "current value" or "value at event time".

Streaming reconciliation must explicitly note **window completeness** and revision policies. You cannot expect an open window's total to match an incomplete end-of-day snapshot.

### Distributed Multi-Worker Execution

If each worker deduplicates only within its own partition while the same `orderId` appears in two partitions, the cluster can emit **two winning records**. Partition by the dedup key, or add a global merge/uniqueness check. For distributed aggregations, compare pre/post-shuffle partial sums against final sums to detect dropped partitions or double-counting.

Across retries and task restarts, output sinks must prevent duplicate writes. Backpressure and DB/API rate limiting reduce timeouts and overlapping retries, yet **do not replace** correctness verification.

## 11. Verification and Diagnosis Checklist

| Observed Symptom | Likely Causes | Check First |
| --- | --- | --- |
| `joinRows > dedupRows` when expecting 1:1 | Duplicate dimension keys, missing join predicate | `GROUP BY join_key HAVING COUNT(*) > 1` |
| `joinRows < dedupRows` after `INNER JOIN` | Dropped unmatched keys | `LEFT JOIN` + `WHERE right_key IS NULL` |
| Duplicate keys remain after dedup | Wrong key/grain, independent per-partition dedup | Count `COUNT(*)` per business key post-dedup |
| Newer data overwritten by stale data | Wrong timestamp/version precedence, late events | Compare winning record and source occurrence order |
| Post-join total exceeds pre-join total | Fan-out or double summation | Compare amounts and counts per `orderId` pre/post |
| Grand total matches yet groups diverge | Wrong grouping, relabeling, timezone mismatch | Reconcile by `segment`/day/key |
| `1.0` vs. `1.00` mismatch in Java | `BigDecimal.equals` checks scale | Use `compareTo` or normalize scale explicitly |
| Batch rerun increases row counts | Non-idempotent sink, faulty checkpoint | Unique keys, `runId`, write/commit logs |
| Streaming total inflates on corrections | Adding update events as new sales | Dedup by event ID and apply retract/delta logic |
| Random discrepancies across runs | Unpinned snapshots, mutating dimension tables | Pin source and dimension versions; check isolation |

An effective investigation workflow **locates the first stage whose invariant broke**, picks a few skewed keys, traces lineage, and inspects the root cause at that stage. Never patch final totals with a manual adjustment without finding the offending source records.

## 12. Practice Exercises

**Exercise 1 — Dedup reconciliation.** Starting from the sample data, add an `O-102` record with `version_no = 2` and `amount_vnd = 90000`. Recompute `rawRows`, `dedupRows`, `supersededRows`, `dedupAmount`, `matchedAmount`, and both segment totals. Identify the superseded record.

**Exercise 2 — Join fan-out.** Drop the unique constraint on the customer table in a sandbox and insert a duplicate C01 row. Observe `joinRows`, `matchedRows`, and post-join totals. Write a SQL query catching the cardinality defect before aggregating.

**Exercise 3 — Java Stream API.** Extend the Java program to retain `List<RawOrder> superseded`, sum amounts of superseded versions, and print per-`segment` reconciliation. Verify counts and sums match the SQL queries on the same snapshot.

**Exercise 4 — Key-level reconciliation.** Create two sets `expected_rows` and `actual_rows` with equal total revenue but swapped amounts between two orders. Use bidirectional `EXCEPT ALL` or `FULL OUTER JOIN` on `order_id` to pinpoint differing records, explaining why comparing totals alone fails.

**Exercise 5 — Restarts.** After committing part of a batch, simulate a crash and rerun. Design `runId`, unique keys, transactions, and audits so output totals never double-count; show how already-committed records are identified.

**Exercise 6 — Streaming corrections.** A window holds 100,000 VND from O-101 v1, then receives v2 for 120,000 VND. Write delta update rules, testing both redelivered events and an older version arriving after a newer one.

## Key Takeaways

Reconciliation after **deduplication** must prove one business key keeps one winner and every superseded version is accounted for. Reconciliation after **joins** must control fan-out, unmatched keys, and row/value shifts. Reconciliation after **aggregation** must verify counts and sums at the right grain while comparing per-key details so offsetting errors cannot hide in global totals.

In **DATA_PROCESSING**, these checks connect Java Collections, the Stream API, SQL, batch, and streaming into a trustworthy pipeline. Store metrics, snapshots, rule versions, and lineage per run, and publish results only when mandatory invariants and quality gates pass.
