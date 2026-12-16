# Checking Exact-Row Duplicates and Key Duplicates

In **DATA_QUALITY**, a table can contain multiple rows that are valid in format yet violate **uniqueness**. Two scenarios are particularly prone to being conflated: **two records carrying identical full business content**, and **two records sharing a key while having different attribute values**. The first scenario can arise when a batch is reloaded; the second can be a synchronization bug, an unmerged update, or genuinely conflicting data.

For instance, two rows with the same `order_id = O101`, customer, amount, and status are **business-content duplicates**. Meanwhile, two rows with `order_id = O102` where one states 200,000 VND and the other states 250,000 VND are **key duplicates with conflicting content**. Searching only for identical rows will miss the O102 case.

This lesson in the **Uniqueness** chapter walks through defining duplicate scope accurately, checking **full records** and **single/composite keys**, measuring affected group and row counts using **PostgreSQL/Java 17**, and connecting these checks to **completeness, validity, accuracy, consistency, and timeliness** in pipeline monitoring. The goal is not merely detecting duplicate records, but knowing **when records can be merged and when they must be preserved for investigation**.

## 1. Learning Objectives

After completing this lesson, learners can:

1. Distinguish **exact full-record duplicates across selected columns**, **key duplicates**, **key duplicates with conflicting content**, and **valid identical events**.
2. Define **grain**, natural keys, surrogate keys, composite keys, time scope, and comparison policies before checking uniqueness.
3. Accurately compute **duplicate group count**, **rows in duplicate groups**, and **excess rows beyond one record per group**, with clear denominators.
4. Use PostgreSQL with `GROUP BY`, `HAVING`, `COUNT(DISTINCT ...)`, `ROW_NUMBER()`, and `IS NOT DISTINCT FROM` when appropriate.
5. Use Java 17 to detect content duplicates and key duplicates without losing information when a key has multiple versions.
6. Select appropriate deduplication strategies for **snapshots, event logs, CDC, and multi-source data**, while logging errors for reconciliation, alerting, and controlled remediation.

## 2. "Duplicate" Always Depends on the Unit of Observation

Before writing `SELECT DISTINCT`, answer: **what does each row represent, and what set is expected to be unique?**

| Table Type | Correct Grain | Key That May Need Uniqueness | When Are Two Rows with the Same Code Not an Error? |
|---|---|---|---|
| **Current order snapshot** | One order in a finalized snapshot | `(snapshot_id, order_id)` or `order_id` within a single snapshot | Must not repeat within the same snapshot per contract |
| **Order version history** | One version of an order | `(order_id, entity_version)` | One order has multiple valid versions |
| **Event stream** | One occurrence of a business event | `event_id` or `(source_id, event_id)` | One order has multiple distinct events |
| **Order line items** | One item/line in an order | `(order_id, line_no)` | `order_id` repeating across line items is normal |
| **Payments** | One payment attempt or settlement | `payment_attempt_id`, `settlement_id` depending on business | One order may undergo multiple payment attempts |
| **Multi-source customer** | One customer profile within a specific namespace | `(source_system, customer_id)` or reconciled global ID | Identical string IDs in two sources may be two different people |

**Core rule:** never label a row a "key duplicate" before establishing the **key of the unit of observation**. For instance, `order_id` is **not** the unique key of `order_items` because an order can contain multiple products.

In this lesson, we use a **current order snapshot table**, where each `order_id` is expected to appear **exactly once**. In that setting, a repeating `order_id` is a candidate uniqueness violation, whether the two rows match or differ.

## 3. Two Duplicate Definitions to Keep Separate

### 3.1. Exact Business-Row Duplicate

Two rows are **exact business-row duplicates** when **every field in the agreed comparison column set is equivalent**:

\[
\text{same\_payload}(a,b)=
(a.order\_id=b.order\_id)\land
(a.customer\_id=b.customer\_id)\land
(a.amount\_vnd=b.amount\_vnd)\land
(a.status=b.status)
\]

In this example, the comparison column set is **`order_id, customer_id, amount_vnd, status`**. Fields like `row_id`, `file_name`, `load_batch_id`, and `ingested_at` are **data-loading metadata**; they can differ even when an event or business payload is loaded twice.

If you check "exact duplicate across all physical columns" and include a unique `row_id` in the comparison, almost **no rows will be reported as duplicates**. Hence the phrase **"full-record duplicate" must specify exactly which columns**. There are two distinct checks:

- **Physical exact duplicate:** identical across all selected storage columns, including metadata if required by the contract.
- **Business-payload exact duplicate:** identical across all business fields after approved normalization, ignoring technical metadata that does not alter meaning.

In quality pipelines, the second check is usually helpful for finding **re-ingested business content**; the first is useful for physical copy audits. Never report both rates under the same metric name.

### 3.2. Key Duplicate

Two rows are **key duplicates** if the expected-unique key matches within the **defined scope**, even if the remaining attributes differ.

Example:

| Row A | Row B | Payload Duplicate? | `order_id` Duplicate? |
|---|---|---|---|
| O101, C01, 100000, PAID | O101, C01, 100000, PAID | **Yes** | **Yes** |
| O102, C02, 200000, PAID | O102, C02, 250000, PAID | **No** | **Yes** |
| O103, C03, 100000, PAID | O108, C08, 100000, PAID | **No** | **No** |
| O104, C04, 0, PENDING | O104, C04, 0, PAID | **No** | **Yes** |

**Exact business-payload duplication is a subset of key duplication** when the comparison columns include that key, the key is non-NULL, and both are evaluated over the same scope. The converse is **not true**: key duplicates can contain conflicting values.

### 3.3. "Near Duplicate" Is a Different Problem

Two customer names `"Nguyen Van An"` and `"Nguyễn Văn An"` may refer to the same person, or they may be two different people. Fuzzy matching, entity resolution, or record linkage only produces **candidate entity duplicates**; evidence and confidence-threshold policies are required before merging. Never treat similar names as **key duplicates** without a reliable entity ID.

## 4. Uniqueness Validation Contract

A **rule contract** ensures SQL, Java, and dashboards produce explainable results:

| Attribute | Example |
|---|---|
| **Rule ID / version** | `dq.orders.current_uniqueness.v1` |
| **Entity / grain** | One order in the current snapshot |
| **Applicable set** | Finalized `orders_current` as of 2026-12-09 |
| **Business key** | `order_id`, required non-NULL |
| **Technical key** | `row_id`, used for row lineage only |
| **Exact-payload columns** | `order_id, customer_id, amount_vnd, status` |
| **Equivalence policy** | Compare after published normalization; do not strip diacritics or change case arbitrarily |
| **NULL policy** | Missing `order_id` → completeness FAIL and key uniqueness UNKNOWN |
| **Time / scope** | Snapshot ID, cutoff timestamp, source system, and tenant |
| **Outputs** | Duplicate groups, rows in duplicate groups, excess rows, conflicting key duplicates |
| **Owner / severity / action** | Data owner confirms; quarantine when key conflicts impact decisions |

For a **composite key**, such as `(tenant_id, order_id)`, compare **all components** after checking completeness and data types. Order `O100` in tenant A is not automatically the same order as `O100` in tenant B.

Never measure uniqueness on the output of `SELECT DISTINCT` that already stripped duplicates before calculating rates: doing so hides errors prior to evaluation.

## 5. Illustrative Dataset: Thirteen Rows, Seven Distinct Valid Keys

Consider an order snapshot table with business fields `order_id`, `customer_id`, `amount_vnd`, and `status`. `row_id` is the **loaded-row** identifier and is always distinct. The contract requires every `order_id` to be **non-NULL** and appear **only once** in the snapshot.

| row_id | order_id | customer_id | amount_vnd | status | Notes |
|---|---|---|---:|---|---|
| R01 | O101 | C01 | 100000 | PAID | First row of O101 |
| R02 | O101 | C01 | 100000 | PAID | **Full payload duplicate** of R01 |
| R03 | O102 | C02 | 200000 | PAID | First record of O102 |
| R04 | O102 | C02 | 250000 | PAID | **Key duplicate, amount differs from R03** |
| R05 | O103 | C03 | 100000 | PAID | Unique key; shares amount with R01, not a duplicate record |
| R06 | O104 | C04 | 0 | PENDING | Unique key |
| R07 | O105 | C05 | 90000 | PAID | First record of O105 |
| R08 | O105 | C05 | 90000 | PAID | Payload duplicate of R07 |
| R09 | O105 | C05 | 90000 | PAID | Payload duplicate of R07/R08 |
| R10 | O106 | C06 | 70000 | PAID | Unique key |
| R11 | O107 | C07 | 150000 | PAID | First record of O107 |
| R12 | O107 | C07 | 150000 | PENDING | **Key duplicate, status differs from R11** |
| R13 | *NULL* | C08 | 70000 | PAID | **Missing key**, key uniqueness not yet scored |

Three conclusions must be kept separate:

1. **Payload duplicates:** two groups O101 (2 rows) and O105 (3 rows), totaling **5 rows in duplicate groups**, **3 excess rows** assuming exactly one row is kept per group.
2. **Key duplicates:** four groups O101, O102, O105, O107; totaling **9 rows in repeated-key groups** out of 12 keyed rows; **5 excess rows** beyond one row/key.
3. **Missing key:** R13 lacks `order_id`. This is a **completeness/required-key FAIL**, while uniqueness evaluation for that key is **UNKNOWN**—do not default it to PASS.

In groups O102 and O107, contents differ; **there is no basis to pick a winning row immediately**. Effective status, source version, event logs, or source documents must be reconciled.

## 6. Measuring Duplicates: Groups, Affected Rows, and Excess Rows

Suppose a duplicate group has `n` rows, with `n > 1`:

- **Duplicate group count:** this group contributes **1**.
- **Rows in duplicate groups (affected rows):** contributes **n**; every row in the group must be inspected.
- **Excess rows:** contributes **n − 1**, assuming **one row suffices** per unit of observation.
- **Distinct keys:** each non-NULL key group contributes **1**, regardless of occurrence count.

For O105 with three rows, it is **not three duplicate groups**: it is **one duplicate group**, **three affected rows**, and **two excess rows**.

### 6.1. Metrics on the 13-Row Dataset

| Metric | Formula / Denominator | Result |
|---|---|---:|
| Total snapshot rows | `COUNT(*)` | **13** |
| Rows with non-NULL key | 13 − 1 | **12** |
| Key coverage | 12/13 | **92.31%** |
| Distinct non-NULL `order_id` count | `COUNT(DISTINCT order_id)` | **7** |
| Payload duplicate groups | O101, O105 | **2 groups** |
| Rows in payload duplicate groups | 2 + 3 | **5 rows** |
| Excess rows by payload | (2 − 1) + (3 − 1) | **3 rows** |
| Payload-duplicate affected row rate | 5/13 | **38.46%** |
| Payload-duplicate excess row rate | 3/13 | **23.08%** |
| Key duplicate groups | O101, O102, O105, O107 | **4 groups** |
| Rows in repeated-key groups | 2 + 2 + 3 + 2 | **9 rows** |
| Excess rows by key | 1 + 1 + 2 + 1 | **5 rows** |
| Key-duplicate affected row rate | 9/12 | **75.00%** |
| Key-duplicate excess row rate | 5/12 | **41.67%** |
| Unique-key row rate | 3/12 (O103, O104, O106) | **25.00%** |
| Key groups with conflicting payloads | O102, O107 | **2 groups** |

**38.46% differs from 23.08%; 75% differs from 41.67%.** The first percentage in each pair measures **affected rows**, whereas the second measures **excess rows**. Never use the same label "duplicate rate" without stating the methodology.

If the system accepts exactly one row per key, excess rows by key can also be computed as **12 − 7 = 5**. That formula is valid only when **each non-NULL key identifies a single entity**. Do not apply it to history/event log tables where a business key can validly appear multiple times.

## 7. PostgreSQL Practice: Creating the Sample Dataset

The code below runs in **one PostgreSQL session**. The temporary table serves the exercise only and does not modify production data.

~~~sql
CREATE TEMP TABLE dq_demo_orders (
    row_id TEXT PRIMARY KEY,
    order_id TEXT,
    customer_id TEXT,
    amount_vnd BIGINT,
    status TEXT
);

INSERT INTO dq_demo_orders
    (row_id, order_id, customer_id, amount_vnd, status)
VALUES
    ('R01','O101','C01',100000,'PAID'),
    ('R02','O101','C01',100000,'PAID'),
    ('R03','O102','C02',200000,'PAID'),
    ('R04','O102','C02',250000,'PAID'),
    ('R05','O103','C03',100000,'PAID'),
    ('R06','O104','C04',     0,'PENDING'),
    ('R07','O105','C05', 90000,'PAID'),
    ('R08','O105','C05', 90000,'PAID'),
    ('R09','O105','C05', 90000,'PAID'),
    ('R10','O106','C06', 70000,'PAID'),
    ('R11','O107','C07',150000,'PAID'),
    ('R12','O107','C07',150000,'PENDING'),
    ('R13', NULL,'C08', 70000,'PAID');
~~~

**Do not create `UNIQUE(order_id)` immediately on the temp table:** the intent here is to retain erroneous records to practice detection. For real application tables, unique constraints must be deployed after clarifying **grain**, resolving existing duplicates, and planning concurrent loading strategies.

### 7.1. Querying Full Business-Content Duplicates

~~~sql
SELECT
    order_id, customer_id, amount_vnd, status,
    COUNT(*) AS rows_in_group,
    COUNT(*) - 1 AS excess_rows,
    STRING_AGG(row_id, ', ' ORDER BY row_id) AS row_ids
FROM dq_demo_orders
GROUP BY order_id, customer_id, amount_vnd, status
HAVING COUNT(*) > 1
ORDER BY order_id;
~~~

Result:

| order_id | customer_id | amount_vnd | status | rows_in_group | excess_rows | row_ids |
|---|---|---:|---|---:|---:|---|
| O101 | C01 | 100000 | PAID | 2 | 1 | R01, R02 |
| O105 | C05 | 90000 | PAID | 3 | 2 | R07, R08, R09 |

SQL **`GROUP BY` places NULL values into the same group for grouping purposes**. If two rows match across all selected payload columns, including matching NULL positions, they can appear together in a payload duplicate group. However, **required-field completeness** must still be checked separately.

To compare two rows containing NULL in a JOIN query, use `IS NOT DISTINCT FROM` instead of `=`; this comparison treats two NULLs as **not distinct**. Example:

~~~sql
SELECT a.row_id AS left_row, b.row_id AS right_row
FROM dq_demo_orders AS a
JOIN dq_demo_orders AS b
  ON a.row_id < b.row_id
 AND a.order_id IS NOT DISTINCT FROM b.order_id
 AND a.customer_id IS NOT DISTINCT FROM b.customer_id
 AND a.amount_vnd IS NOT DISTINCT FROM b.amount_vnd
 AND a.status IS NOT DISTINCT FROM b.status
ORDER BY a.row_id, b.row_id;
~~~

The **row-pair** query returns (R01, R02) and **three pairs** among R07/R08/R09. **Three pairs do not mean three groups**; a self-join produces row growth at `n(n−1)/2`, so never substitute pair counts for duplicate group counts on large tables.

### 7.2. Querying Key Duplicates and Separating Conflicting Groups

~~~sql
SELECT
    order_id,
    COUNT(*) AS rows_for_key,
    COUNT(DISTINCT ROW(customer_id, amount_vnd, status))
        AS distinct_payload_variants,
    STRING_AGG(row_id, ', ' ORDER BY row_id) AS row_ids,
    CASE
        WHEN COUNT(DISTINCT ROW(customer_id, amount_vnd, status)) = 1
            THEN 'SAME_BUSINESS_PAYLOAD'
        ELSE 'CONFLICTING_BUSINESS_PAYLOAD'
    END AS key_group_type
FROM dq_demo_orders
WHERE order_id IS NOT NULL
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY order_id;
~~~

Expected result:

| order_id | rows_for_key | distinct_payload_variants | row_ids | key_group_type |
|---|---:|---:|---|---|
| O101 | 2 | 1 | R01, R02 | SAME_BUSINESS_PAYLOAD |
| O102 | 2 | 2 | R03, R04 | CONFLICTING_BUSINESS_PAYLOAD |
| O105 | 3 | 1 | R07, R08, R09 | SAME_BUSINESS_PAYLOAD |
| O107 | 2 | 2 | R11, R12 | CONFLICTING_BUSINESS_PAYLOAD |

**Note:** `COUNT(DISTINCT ROW(...))` counts **combinations of the remaining attributes**, not individual columns alone. This compares **content variants under the same key**, useful for identifying groups needing reconciliation. If the business allows certain attributes to change over time, verify **version and snapshot** before calling them conflicts.

Never write `HAVING COUNT(DISTINCT order_id)>1` inside a `GROUP BY order_id` group: that expression never detects key repetition because each group has only one key value.

## 8. PostgreSQL: Row-Level Tagging and Accurate Ratio Calculation

Window functions `COUNT(*) OVER` and `ROW_NUMBER() OVER` can run over **the same source dataset**:

~~~sql
WITH tagged AS (
    SELECT
        d.*,
        COUNT(*) OVER (
            PARTITION BY order_id, customer_id, amount_vnd, status
        ) AS payload_group_size,
        ROW_NUMBER() OVER (
            PARTITION BY order_id, customer_id, amount_vnd, status
            ORDER BY row_id
        ) AS payload_position,
        CASE WHEN order_id IS NOT NULL THEN
            COUNT(*) OVER (PARTITION BY order_id)
        END AS key_group_size,
        CASE WHEN order_id IS NOT NULL THEN
            ROW_NUMBER() OVER (
                PARTITION BY order_id ORDER BY row_id
            )
        END AS key_position
    FROM dq_demo_orders AS d
)
SELECT
    row_id, order_id, payload_group_size, key_group_size,
    CASE
        WHEN payload_group_size > 1 THEN 'FAIL'
        ELSE 'PASS'
    END AS payload_uniqueness,
    CASE
        WHEN order_id IS NULL THEN 'UNKNOWN'
        WHEN key_group_size > 1 THEN 'FAIL'
        ELSE 'PASS'
    END AS key_uniqueness
FROM tagged
ORDER BY row_id;
~~~

Representative rows:

| row_id | order_id | payload_group_size | key_group_size | payload_uniqueness | key_uniqueness |
|---|---|---:|---:|---|---|
| R01 | O101 | 2 | 2 | FAIL | FAIL |
| R03 | O102 | 1 | 2 | PASS | FAIL |
| R07 | O105 | 3 | 3 | FAIL | FAIL |
| R10 | O106 | 1 | 1 | PASS | PASS |
| R11 | O107 | 1 | 2 | PASS | FAIL |
| R13 | NULL | 1 | NULL | PASS | UNKNOWN |

**Key point:** R03 and R04 **PASS the payload-duplicate comparison**, because their contents differ, yet **FAIL the key-duplicate check**. R13 may PASS not duplicating any payload in the current set, yet **cannot be considered a record with a valid key**.

### 8.1. Aggregating Metrics Directly from Window Flags

~~~sql
WITH tagged AS (
    SELECT
        d.*,
        COUNT(*) OVER (
            PARTITION BY order_id, customer_id, amount_vnd, status
        ) AS payload_group_size,
        ROW_NUMBER() OVER (
            PARTITION BY order_id, customer_id, amount_vnd, status
            ORDER BY row_id
        ) AS payload_position,
        CASE WHEN order_id IS NOT NULL THEN
            COUNT(*) OVER (PARTITION BY order_id)
        END AS key_group_size,
        CASE WHEN order_id IS NOT NULL THEN
            ROW_NUMBER() OVER (
                PARTITION BY order_id ORDER BY row_id
            )
        END AS key_position
    FROM dq_demo_orders AS d
)
SELECT
    COUNT(*) AS total_rows,
    COUNT(*) FILTER (WHERE order_id IS NOT NULL) AS key_eligible_rows,
    COUNT(*) FILTER (WHERE order_id IS NULL) AS missing_key_rows,
    COUNT(DISTINCT order_id) AS distinct_nonnull_keys,
    COUNT(*) FILTER (
        WHERE payload_group_size > 1
    ) AS payload_affected_rows,
    COUNT(*) FILTER (
        WHERE payload_position > 1
    ) AS payload_excess_rows,
    COUNT(*) FILTER (
        WHERE key_group_size > 1
    ) AS key_affected_rows,
    COUNT(*) FILTER (
        WHERE key_position > 1
    ) AS key_excess_rows,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE payload_position > 1
        ) / NULLIF(COUNT(*), 0), 2
    ) AS payload_excess_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE key_position > 1
        ) / NULLIF(COUNT(*) FILTER (
            WHERE order_id IS NOT NULL
        ), 0), 2
    ) AS key_excess_pct
FROM tagged;
~~~

Result:

| total_rows | key_eligible_rows | missing_key_rows | distinct_nonnull_keys | payload_affected_rows | payload_excess_rows | key_affected_rows | key_excess_rows | payload_excess_pct | key_excess_pct |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 13 | 12 | 1 | 7 | 5 | 3 | 9 | 5 | 23.08 | 41.67 |

`ROW_NUMBER() > 1` is merely a way to **count excess elements if each group needs one element**, using `row_id` as a deterministic ordering in the example. **It does not prove the first row is the right row to keep.** Especially for groups O102 and O107, keeping R03 or R11 solely because they come first by `row_id` can corrupt data.

## 9. Java 17: Detecting Duplicate Groups While Keeping Every Row

Java should retain **lists of rows by payload** and **lists of rows by key**, rather than inserting straight into `Map<String, Row>`: a single-value map can **overwrite prior records** and conceal conflicts.

The following Java 17 example uses the same 13 rows; `long` represents integer VND amounts for consistent comparison, avoiding floating-point numbers for money. If the business uses decimal currency, use `BigDecimal` while aligning value comparison (e.g., `compareTo`) and scale normalization rules.

~~~java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

public final class DuplicateOrderCheck {
    record Row(
        String rowId, String orderId, String customerId,
        long amountVnd, String status
    ) {}

    record Payload(
        String orderId, String customerId,
        long amountVnd, String status
    ) {}

    record NonKey(
        String customerId, long amountVnd, String status
    ) {}

    static Payload payload(Row row) {
        return new Payload(
            row.orderId(), row.customerId(),
            row.amountVnd(), row.status());
    }

    static NonKey nonKey(Row row) {
        return new NonKey(
            row.customerId(), row.amountVnd(), row.status());
    }

    public static void main(String[] args) {
        List<Row> rows = List.of(
            new Row("R01", "O101", "C01", 100000, "PAID"),
            new Row("R02", "O101", "C01", 100000, "PAID"),
            new Row("R03", "O102", "C02", 200000, "PAID"),
            new Row("R04", "O102", "C02", 250000, "PAID"),
            new Row("R05", "O103", "C03", 100000, "PAID"),
            new Row("R06", "O104", "C04",      0, "PENDING"),
            new Row("R07", "O105", "C05",  90000, "PAID"),
            new Row("R08", "O105", "C05",  90000, "PAID"),
            new Row("R09", "O105", "C05",  90000, "PAID"),
            new Row("R10", "O106", "C06",  70000, "PAID"),
            new Row("R11", "O107", "C07", 150000, "PAID"),
            new Row("R12", "O107", "C07", 150000, "PENDING"),
            new Row("R13", null,   "C08",  70000, "PAID")
        );

        Map<Payload, List<Row>> byPayload = new HashMap<>();
        Map<String, List<Row>> byKey = new TreeMap<>();
        List<Row> missingKeys = new ArrayList<>();

        for (Row row : rows) {
            byPayload.computeIfAbsent(
                payload(row), ignored -> new ArrayList<>()
            ).add(row);

            // Do not insert null into the key map for uniqueness scoring.
            if (row.orderId() == null) {
                missingKeys.add(row);
            } else {
                byKey.computeIfAbsent(
                    row.orderId(), ignored -> new ArrayList<>()
                ).add(row);
            }
        }

        long payloadDuplicateGroups = byPayload.values().stream()
            .filter(group -> group.size() > 1).count();
        int payloadAffectedRows = byPayload.values().stream()
            .filter(group -> group.size() > 1)
            .mapToInt(List::size).sum();
        int payloadExcessRows = byPayload.values().stream()
            .mapToInt(group -> Math.max(0, group.size() - 1))
            .sum();

        long keyDuplicateGroups = byKey.values().stream()
            .filter(group -> group.size() > 1).count();
        int keyAffectedRows = byKey.values().stream()
            .filter(group -> group.size() > 1)
            .mapToInt(List::size).sum();
        int keyExcessRows = byKey.values().stream()
            .mapToInt(group -> Math.max(0, group.size() - 1))
            .sum();

        long conflictingKeyGroups = byKey.values().stream()
            .filter(group -> group.size() > 1)
            .filter(group -> group.stream()
                .map(DuplicateOrderCheck::nonKey)
                .distinct().count() > 1)
            .count();

        for (var entry : byKey.entrySet()) {
            List<Row> group = entry.getValue();
            if (group.size() > 1) {
                long variants = group.stream()
                    .map(DuplicateOrderCheck::nonKey)
                    .distinct().count();
                System.out.printf(
                    "key=%s rows=%d payload_variants=%d%n",
                    entry.getKey(), group.size(), variants);
            }
        }

        System.out.printf(
            "total=%d key_eligible=%d missing_key=%d "
            + "distinct_keys=%d%n",
            rows.size(), rows.size() - missingKeys.size(),
            missingKeys.size(), byKey.size());
        System.out.printf(
            "payload_groups=%d payload_affected=%d payload_excess=%d%n",
            payloadDuplicateGroups, payloadAffectedRows,
            payloadExcessRows);
        System.out.printf(
            "key_groups=%d key_affected=%d key_excess=%d "
            + "conflicting_key_groups=%d%n",
            keyDuplicateGroups, keyAffectedRows,
            keyExcessRows, conflictingKeyGroups);
    }
}
~~~

Expected output:

~~~text
key=O101 rows=2 payload_variants=1
key=O102 rows=2 payload_variants=2
key=O105 rows=3 payload_variants=1
key=O107 rows=2 payload_variants=2
total=13 key_eligible=12 missing_key=1 distinct_keys=7
payload_groups=2 payload_affected=5 payload_excess=3
key_groups=4 key_affected=9 key_excess=5 conflicting_key_groups=2
~~~

**Why use `Map<Key, List<Row>>`:** the list preserves complete evidence to investigate a key with multiple rows, including conflicting ones. If code merely used `Map<String, Row>` with `put(orderId, row)`, a later record would overwrite an earlier one without leaving a trace.

Java `Collectors.groupingBy` by key may reject `null` values depending on the API/implementation; separating missing keys prior to grouping is clearer. Also do not use `String.equalsIgnoreCase` to automatically treat two customer codes as equal unless the contract specifies case-insensitivity.

## 10. NULLs and Normalization: Two Sources of False Conclusions

### 10.1. Missing Key Fields Do Not Mean "Unique Key"

In PostgreSQL:

- `COUNT(DISTINCT order_id)` ignores `NULL`.
- `GROUP BY order_id` groups `NULL` values into one group.
- A default `UNIQUE` constraint typically **permits multiple rows with NULL** in the key column; starting in PostgreSQL 15, `UNIQUE NULLS NOT DISTINCT` can be used when the business wants NULLs treated as indistinct to guard against duplicates.
- `PRIMARY KEY` disallows NULL and requires uniqueness simultaneously.

For **required** keys, the proper solution is usually **NOT NULL + UNIQUE / PRIMARY KEY** at the right grain, not merely changing NULL comparison semantics. Empty or whitespace-only `order_id` values also require separate completeness rules.

A missing-key record can be scored as:

| Check | R13 with `order_id=NULL` |
|---|---|
| `order_id` required presence | **FAIL** |
| Uniqueness by `order_id` | **UNKNOWN / SKIPPED_DEPENDENCY** |
| Exact payload duplicate with other rows | Can be scored separately per NULL policy; **PASS** in the example |

Do not exclude missing-key rows from the **total row count** to report overall quality without publishing coverage. Key uniqueness rates must be accompanied by **key evaluation coverage**.

### 10.2. The Same Data Can Be Written in Multiple Ways

For example, the following keys may be the same or different depending on the contract:

- `"O-001"` and `"o-001"`: case-sensitive or case-insensitive?
- `"O-001"` and `" O-001 "`: is whitespace significant or merely an input error?
- `"00123"` and `"123"`: are leading zeros part of the identifier?
- Unicode **NFC** and **NFD** forms: normalize to one form before comparing?
- Identical string codes belonging to **two tenants or two source namespaces**: must be two distinct entities.

If policy allows normalization, store **`raw_key`**, **`normalized_key`**, `normalization_rule_version`, and the count of groups merged due to normalization. Never strip Vietnamese diacritics, delete leading zeros, or replace visually similar characters arbitrarily: doing so can **merge two distinct entities by mistake**.

**Hashes do not replace comparison:** hashing a canonicalized column set can act as a fast filter, but serialization, NULL handling, encoding, and schema version must be defined; matching hashes must be re-verified at the content level when conclusions carry significant impact. Although rare, hash collisions remain possible; a hash alone does not prove two entities are identical.

## 11. Real Data Duplicates or Valid Redeliveries?

Classify scenarios according to the contract:

| Scenario | Possible Duplicate? | Proper Interpretation |
|---|---|---|
| 12/09 batch loaded twice into a **snapshot** table | Yes | Use `batch_id`, `source_snapshot_id`, `row_id`, and business key to investigate |
| Same `event_id` redelivered by producer after retry | Redelivery of the **same event** | Idempotency/dedup by event identity and rules |
| Same `order_id` has CREATED, PAID, SHIPPED statuses in an **event log** | No, if events differ | Must use `event_id` or `(order_id,event_seq)` |
| CDC delivers successive `UPDATE`s for the same `order_id` | No, when valid distinct versions | Final snapshot must pick the right version per policy |
| Order line items with same `order_id`, different `line_no` | No | Key is `(order_id,line_no)` |
| Record arrives late after report close | May be new data or redelivery | Check event ID, version, source offset; may publish RESTATED |
| Two sources both have code `O101` | Cannot yet conclude | Requires namespace/tenant and entity resolution |

With streaming and CDC, **processing order does not by itself determine which record is right**. A later-arriving event can have an older `event_at`; a late update can be a lower data version. If an authoritative source version mechanism exists, use it after confirming monotonicity/semantics. Never use naive "last write wins" by `ingested_at` for financial data.

## 12. Do Not Auto-Delete Duplicates: Decide by Root Cause

A processing workflow can distinguish:

~~~mermaid
flowchart TD
    A["Raw rows + snapshot/lineage"] --> B["Check schema, grain, required keys"]
    B --> C{"Key eligible?"}
    C -- "No" --> U["UNKNOWN key uniqueness + completeness error"]
    C -- "Yes" --> D["Group by key and compare payloads"]
    D --> E{"Rows in group?"}
    E -- "1" --> P["PASS key uniqueness"]
    E -- ">1, identical payload" --> R["Replay/exact duplicate candidate: verify idempotency"]
    E -- ">1, different payload" --> F["KEY_CONFLICT: reconcile version and evidence"]
    R --> G["Select keep/merge method per approved policy"]
    F --> H["Quarantine/review, do not pick winner yet"]
    U --> I["Record rule outcome and reason_code"]
    P --> I
    G --> I
    H --> I
    I --> J["Monitor, backfill, controlled replay"]
~~~

Handling by group:

1. **Identical payload, confirmed same `event_id`:** redeliveries can be eliminated in a materialized view layer while still keeping **raw evidence**, per idempotency policy.
2. **Identical payload but different `event_id`:** verify whether this is a redelivery or **two valid events with the same content**; do not merge merely because payloads match.
3. **Duplicate key, differing payload:** reconcile `entity_version`, `effective_at`, record type (INSERT/UPDATE/DELETE), authoritative source, and business status. If undetermined, record **KEY_CONFLICT/UNKNOWN_CANONICAL** and do not choose arbitrarily.
4. **Missing key:** address key completeness/validity first; do not invent keys from row ordering.
5. **After resolution:** record the canonical-selection policy, evidence, approver, and result version. On replay, apply idempotency to avoid reintroducing duplicates.

A critical principle: **detection and remediation are two separate steps**. SQL indicating "R03/R04 share `order_id`" is insufficient to decide to delete R04. If a valid update record is deleted, accurate data can be replaced by a stale record.

### 12.1. Preventive Constraints at the Storage Layer

After fixing existing data and confirming grain, constraints can be applied as follows (**illustrative code; do not run on production tables without a migration plan**):

~~~sql
-- For a table holding only one current row per order_id.
-- The order_id column must be NOT NULL per contract.
ALTER TABLE orders_current
    ADD CONSTRAINT orders_current_order_id_uk
    UNIQUE (order_id);

-- If storing both history and current rows in the same table,
-- uniqueness can be enforced only on the is_current = TRUE subset.
CREATE UNIQUE INDEX orders_one_current_per_order
ON order_versions (order_id)
WHERE is_current = TRUE;
~~~

A `UNIQUE` constraint guards against **two records sharing a key within the index scope**, but it does not settle disputes over which existing record holds the right value. Erroneous data must be resolved before creating the index; concurrent writes should use appropriate transactions/upserts and idempotency keys to avoid race conditions. If snapshots span multiple tenants, include `tenant_id` in the index key per contract.

## 13. Data Quality Metrics and Monitoring

To prevent dashboards from reporting "all errors resolved" solely because an ETL step stripped duplicate rows, monitor both **before** and **after** deduplication:

| Metric | Numerator / Denominator | Meaning |
|---|---|---|
| **Exact duplicate affected rate** | Rows in payload-duplicate groups / all in-scope rows | Blast radius of content duplication |
| **Exact duplicate excess rate** | Sum of `max(n−1,0)` across payload groups / total rows | Excess volume assuming one row/group |
| **Key duplicate affected rate** | Non-NULL keyed rows in repeated-key groups / key-eligible rows | Scope of key-uniqueness violations |
| **Key duplicate excess rate** | Sum of `max(n−1,0)` across key groups / key-eligible rows | Excess row count at current grain |
| **Conflicting key group count** | Keys with more than one distinct payload | Groups requiring version/content verification |
| **Key evaluation coverage** | Key-eligible rows / all applicable rows | Coverage of key checking |
| **Duplicate retry count** | Verified redelivered `event_id` count | Measures idempotency/at-least-once behavior |
| **Time to resolution** | Duration of finding from OPEN to RESOLVED | Tracks remediation backlog |

Metrics must slice by **source, dataset, tenant, snapshot, business date, batch, rule version, and duplicate type**. A re-loaded batch can spike exact-payload duplicate rates without content conflicts; a CDC bug can create many **duplicate keys with differing payloads**, carrying higher risk for financial reporting.

Illustrative operational policies:

- **CRITICAL:** two differing settlement values appear under one current transaction key without an identified authoritative version.
- **HIGH:** key-duplicate rows exceed agreed limits in a post-close snapshot.
- **WARNING:** redeliveries of the same `event_id` spike abnormally, yet are handled idempotently.
- **UNKNOWN:** missing keys or insufficient snapshot/metadata to determine duplication.

These levels are **illustrative**, not default thresholds. Data owners must define actions on duplicate detection: alert, quarantine records, hold batch, or proceed with an explicit error list.

### 13.1. Evaluation Time and Backfills

A uniqueness evaluation must record **`window_start`, `window_end`, `timezone`, `evaluated_at`, `source_snapshot_id`, and `rule_version`**. The same order may appear across multiple valid batches; if uniqueness is required only **within a snapshot**, slice the set accurately. If a key must be unique **across all history**, do not scan just one day and declare no duplicates.

When late data or backfills arrive, a record may introduce a new duplicate group. Do not silently overwrite old FINAL reports: publish a new `result_version` (e.g., RESTATED) with the reason and source data used, maintaining reproducibility of prior results.

## 14. Relating Uniqueness to Other DATA_QUALITY Dimensions

| Dimension | Relationship to Duplication | Pitfall to Avoid |
|---|---|---|
| **Completeness** | NULL keys cannot be used to conclude entity uniqueness | Dropping NULLs and reporting all rows passed |
| **Validity** | Keys can match format yet repeat; amounts can be valid yet conflict | Matching a regex does not mean unique |
| **Accuracy** | Two differing values under one key require reconciliation with truth | Picking latest or MIN/MAX as ground truth |
| **Consistency** | One key having multiple conflicting current states | Valid multi-version history is not a conflict when properly time-aligned |
| **Uniqueness** | Direct metrics by accurate key and grain | Counting duplicate row pairs instead of groups/excess rows |
| **Timeliness** | Retries or late events can cause duplicates in new snapshots | Being late is not automatically duplicate; requires event identity and as-of |

Duplicate data can cause **double-counted revenue, duplicate notifications, returns, or double payments**, though not every repeated record triggers such effects. Risk severity should reflect data usage flows and transaction modes, not excess row percentages alone.

## 15. Common Validation Mistakes

| Wrong Conclusion or Approach | Why It Is Wrong | Right Approach |
|---|---|---|
| `SELECT DISTINCT *` then score uniqueness | Strips error evidence before measuring | Score on the original snapshot; dedup in a later step |
| Including `row_id` in business payload columns | Every row has a different ID, missing duplicates | Separate payload from load metadata |
| Same `order_id` in an event log is duplicate | Multiple lifecycle events per order are valid | Use `event_id` or `(order_id, seq)` |
| Same `order_id` with different amounts is not duplicate | Merely **not a full-content duplicate**, still a key duplicate | Track two separate metrics |
| Checking uniqueness only within each day | Global keys can repeat across days | Define global/snapshot scope properly |
| Using `COUNT(DISTINCT key)` as valid row count | Fails to show affected rows and NULL keys | Report groups, affected/excess rows, coverage |
| Assigning NULL keys as PASS | No key available to check | Completeness FAIL, key uniqueness UNKNOWN |
| Merging keys after arbitrary diacritic-stripping/trim/casefold | Can wrongly merge two entities | Normalize per versioned contract |
| Using `ROW_NUMBER()=1` to pick the right record | Row order does not prove authority | Verify version, effective time, and evidence |
| Using `Map<Key, Row>` and overwriting | Loses content conflicts | Retain `Map<Key, List<Row>>` |
| Physically deleting duplicates without keeping lineage | Loses source and replay traceability | Keep raw and resolution/audit records |
| Reporting a single "duplicate rate" | Consumers do not know if it is affected or excess | State formula, denominator, grain, and version |

## 16. Practice Exercise

An **`inventory_current`** table requires every non-NULL `sku` to appear exactly once in snapshot `S1`. The payload comparison set is **`(sku, warehouse_id, available_qty, status)`**; `row_id` is metadata only.

| row_id | sku | warehouse_id | available_qty | status |
|---|---|---|---:|---|
| A1 | K1 | W1 | 50 | ACTIVE |
| A2 | K1 | W1 | 50 | ACTIVE |
| A3 | K2 | W1 | 60 | ACTIVE |
| A4 | K2 | W1 | 65 | ACTIVE |
| A5 | K3 | W1 | 70 | ACTIVE |
| A6 | K4 | W2 | 80 | ACTIVE |
| A7 | K4 | W2 | 80 | ACTIVE |
| A8 | K4 | W2 | 80 | ACTIVE |
| A9 | NULL | W2 | 20 | ACTIVE |

**Requirements**

1. Classify **payload-duplicate** groups and **sku-key-duplicate** groups. Which group has conflicting content?
2. Compute **group count**, **affected row count**, and **excess row count** under both checks.
3. Compute the **payload excess row rate** across all 9 rows.
4. Compute the **key excess row rate** over rows with non-NULL `sku`.
5. Should A9 count as a PASS for `sku` uniqueness? Which quality dimension does it violate?
6. If this table were actually `inventory_by_warehouse` with grain **one SKU at one warehouse**, how should the key change?
7. If a system adds row A10 identical to A1 except for `row_id`, how do affected and excess metrics change?
8. Write a PostgreSQL query to find duplicate keys with more than one payload variant. Why shouldn't `MAX(available_qty)` be selected automatically to fix it?
9. List at least eight metadata fields to store for reproducibility after a batch is re-run.

### Suggested Answers

1. Payload duplicates are groups **K1** (A1/A2) and **K4** (A6/A7/A8). Key duplicates are **K1, K2, K4**; **K2** has conflicting content (60 vs. 65).
2. Payload: **2 groups**, **5 affected rows**, **3 excess rows**. Key: **3 groups**, **7 affected rows**, **4 excess rows**.
3. **3/9 = 33.33%**.
4. 8 rows have keys, so **4/8 = 50%**.
5. **No.** A9 lacks `sku`, so key completeness FAILS; `sku` uniqueness is **UNKNOWN**.
6. Use the composite key **`(sku, warehouse_id)`** within the snapshot. If a SKU has multiple lots in one warehouse, also add `lot_id` or an appropriate grain.
7. K1 grows from 2 to 3 rows, total becoming 10. Payload affected rises from 5 to **6**, excess from 3 to **4**. Key affected rises from 7 to **8**, excess from 4 to **5**. Duplicate group counts under both checks **remain unchanged**. Total/eligible denominators also increase by 1 if A10 has a valid key.
8. Example:

~~~sql
SELECT sku,
       COUNT(DISTINCT ROW(warehouse_id, available_qty, status))
           AS payload_variants
FROM inventory_current
WHERE sku IS NOT NULL
GROUP BY sku
HAVING COUNT(*) > 1
   AND COUNT(DISTINCT ROW(warehouse_id, available_qty, status)) > 1;
~~~

Do not pick `MAX(available_qty)` as the canonical record because 65 may be stale, unreconciled, or erroneous; check **timestamps, versions, authoritative inventory count sources**, and confirmation workflows.

9. Examples: `snapshot_id`, `run_id`, `source_system`, `batch_id`, `row_id`, `business_key`, `payload_hash_or_ref`, `normalization_rule_version`, `rule_id/version`, `window_start/end`, `evaluated_at`, `result_version`, `duplicate_group_id`, `reason_code`, `owner`, `resolution_status`.

## 17. Key Takeaways

- **Exact full-record duplicates** require explicitly defining the **comparison column set**; metadata like `row_id` can mask duplicate business content.
- **Key duplicates** are critical for snapshot tables: two rows sharing a key can be identical or hold **conflicting values**.
- Always separate **duplicate group count, rows in duplicate groups, and excess rows**; publish the **denominator, grain, scope, and rule version**.
- **NULL keys** are a completeness issue and render key-uniqueness checks **ineligible**, not an automatic PASS.
- SQL with `GROUP BY`/`HAVING` and `ROW_NUMBER`, and Java with `Map<Key, List<Row>>`, help **detect and preserve evidence**; they do not automatically know which row is right to keep.
- For event logs and CDC, separate **valid retries, new versions, and true duplicates** via event identity, source version, effective time, and snapshot.
- **Measure first, remediate later, preserve history**: resolving duplicates requires approval, provenance, idempotency, and safe replay capability.

In **DATA_QUALITY**, controlling uniqueness is essential to avoid double counting and key conflicts. When you establish the right grain, separate content duplicates from key duplicates, use SQL/Java to measure groups and rows, and reconcile with authoritative sources before merging, systems catch errors early while safeguarding data **accuracy, consistency, and traceability**.
