# Rule-Based Deduplication and Selecting One Representative Row in SQL

When working with real-world data, you often encounter the question: **“Each customer must appear on only one row in the report, but a customer has multiple historical records—which row should we keep?”** For example:

- Select the **latest status** of each customer.
- Keep the **verified address**, if one exists; otherwise use the latest unverified address.
- Select the **most recent transaction** for each account.
- Take only the **single most valid version** among duplicate imported records.
- Select the **preferred price** from multiple suppliers according to a clear policy.
- Process a table with multiple rows per key before joining it into a **one-row-per-customer** report.

There are two requirements that are easy to confuse:

1. **Deduplication:** identify rows considered to represent the same entity or the same event, and keep only the required values.
2. **Rule-based representative row selection:** within each group that has multiple rows, select **exactly one row** according to a predefined priority order.

`SELECT DISTINCT` can eliminate rows that are **identical across the selected columns**, but it does not know which row is **newest, most trustworthy, or highest priority**. For representative row selection, the standard technique is **`ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)`**; PostgreSQL also offers `DISTINCT ON`, and some DBMSs support other variants.

This lesson belongs to the **Query Patterns** chapter, **Database SQL** module. The primary examples use **PostgreSQL**, with explanations of what applies broadly and what is DBMS-specific.

## 1. Column-Level Duplicates, Entity Duplicates, and Valid History

Before deleting or filtering out rows, you must define **in what sense rows are “duplicates”**.

### 1.1. Rows Identical Across Selected Columns

Suppose the source table contains:

| source_row_id | email | city |
|---:|---|---|
| 1 | `a@example.org` | Hà Nội |
| 2 | `a@example.org` | Hà Nội |
| 3 | `b@example.org` | Huế |

If you select only `email` and `city`, rows 1 and 2 have identical values across both columns. `SELECT DISTINCT email, city` returns two combinations rather than three rows.

However, if you also select `source_row_id`, all three rows differ. **`DISTINCT` evaluates the entire combination of selected expressions** and does not automatically understand business keys.

### 1.2. Multiple Rows per Entity Do Not Necessarily Indicate Bad Data

A customer may have multiple historical records:

| history_id | customer_id | status_code | effective_at |
|---:|---:|---|---|
| 1001 | 1 | NEW | 01/10 |
| 1002 | 1 | ACTIVE | 09/11 |
| 1003 | 1 | PENDING | 09/11 |

These may be **three valid events** in the customer's history, not three duplicates to delete. If a report needs a **representative status**, you select one row **in the query output**; that does not mean you should delete the other two historical rows from the database.

### 1.3. Duplicates by Business Key

An import file may contain two rows with the same `external_order_id`, each with a different import timestamp or payload. Under a data contract, you might need the **single latest version per `external_order_id`**.

However, if that same code can be reused across multiple stores, the true key must be **`(store_id, external_order_id)`**. Choosing the wrong key can mistakenly merge distinct entities.

### 1.4. Three Questions to Answer Before Writing SQL

1. **What is the grouping key?** For example, `customer_id`, `order_id`, or `(store_id, external_id)`.
2. **What defines the “best” representative?** Latest, verified, preferred source, still active, lowest price, or a combined ordering?
3. **If two rows have the same priority, how do we choose?** A tie-breaker criterion is required to guarantee a single, deterministic row.

Without defining all three, writing `DISTINCT` or `LIMIT 1` may make the output look cleaner without actually solving the requirement correctly.

## 2. Practice Dataset: Multiple Status Records per Customer

Create two PostgreSQL tables in the **practice database**:

- `lesson247_customers`: one row per customer.
- `lesson247_status_history`: multiple status records per customer, with an effective timestamp and verification flag.

### 2.1. Creating the Tables

```sql
CREATE TABLE lesson247_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE lesson247_status_history (
    history_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL
        REFERENCES lesson247_customers(customer_id),
    status_code VARCHAR(20) NOT NULL,
    is_verified BOOLEAN NOT NULL,
    effective_at TIMESTAMPTZ NOT NULL,
    source_name VARCHAR(30) NOT NULL
);
```

`history_id` is the **unique key for each historical record**, while `customer_id` is the **grouping key** when selecting one representative status per customer. `effective_at` does not allow `NULL` in the sample table; a later section explains how to handle missing timestamps in real-world systems.

### 2.2. Inserting Data

```sql
INSERT INTO lesson247_customers (
    customer_id, customer_name
)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dũng'),
    (5, 'Hà'),
    (6, 'Lan');

INSERT INTO lesson247_status_history (
    history_id,
    customer_id,
    status_code,
    is_verified,
    effective_at,
    source_name
)
VALUES
    (1001, 1, 'NEW',       FALSE, TIMESTAMPTZ '2026-10-01 09:00:00+07', 'manual'),
    (1002, 1, 'ACTIVE',    TRUE,  TIMESTAMPTZ '2026-11-09 10:00:00+07', 'crm'),
    (1003, 1, 'PENDING',   FALSE, TIMESTAMPTZ '2026-11-09 10:00:00+07', 'import'),

    (1004, 2, 'NEW',       TRUE,  TIMESTAMPTZ '2026-11-01 10:00:00+07', 'manual'),
    (1005, 2, 'ACTIVE',    TRUE,  TIMESTAMPTZ '2026-11-10 08:00:00+07', 'crm'),

    (1006, 3, 'PENDING',   FALSE, TIMESTAMPTZ '2026-11-11 09:00:00+07', 'import'),
    (1007, 3, 'PENDING',   FALSE, TIMESTAMPTZ '2026-11-11 09:00:00+07', 'import'),

    -- Customer 4, Dũng, has no history.

    (1008, 5, 'ACTIVE',    TRUE,  TIMESTAMPTZ '2026-10-20 10:00:00+07', 'crm'),
    (1009, 5, 'SUSPENDED', FALSE, TIMESTAMPTZ '2026-11-12 09:00:00+07', 'import'),
    (1010, 5, 'ACTIVE',    TRUE,  TIMESTAMPTZ '2026-11-12 09:00:00+07', 'crm'),

    (1011, 6, 'ACTIVE',    TRUE,  TIMESTAMPTZ '2026-11-12 08:00:00+07', 'manual');
```

The dataset includes intentional scenarios:

- **An** has two records with the same `effective_at` (1002 and 1003), but different statuses and verification flags.
- **Chi** has two rows (1006 and 1007) with identical timestamps and business attributes, differing only in `history_id`.
- **Hà** has two rows at the same timestamp (1009 and 1010), one verified and one unverified.
- **Dũng** has no history rows at all.
- **Bình** and **Lan** illustrate cases without contention at the latest timestamp.

**Important:** do not automatically label 1002/1003 as “duplicate records to delete” solely because they share `customer_id` and timestamp. They may represent two events received from different sources.

### 2.3. Verification Baseline for the Rule “Latest, Then Largest history_id”

Define the first rule:

> For each customer with history, select the row with the **largest** `effective_at`; if timestamps are tied, select the **largest** `history_id`.

Expected result:

| customer_id | customer_name | Representative history_id | Explanation |
|---:|---|---:|---|
| 1 | An | **1003** | Two rows with the same date and time; 1003 is greater than 1002 |
| 2 | Bình | **1005** | Latest timestamp |
| 3 | Chi | **1007** | Tied timestamp; tie broken by key |
| 4 | Dũng | **No row** | No history yet |
| 5 | Hà | **1010** | Same timestamp as 1009; larger key |
| 6 | Lan | **1011** | Only one row |

The tie-breaking policy `history_id DESC` is only valid if the business agrees that **a larger key takes precedence when timestamps are equal**. An incrementing ID does not always reflect “event occurred later” in distributed systems or re-imported data. In this example, it serves as a **deterministic tie-breaking convention**, not proof that a larger ID always means semantically newer.

## 3. What Does SELECT DISTINCT Actually Do?

`DISTINCT` returns **distinct value combinations across all expressions in the `SELECT` list**.

### 3.1. Counting Customers with History

```sql
SELECT DISTINCT customer_id
FROM lesson247_status_history
ORDER BY customer_id;
```

Result: `1, 2, 3, 5, 6`. Each `customer_id` indeed appears once, but **no `history_id` or `status_code` column is selected**.

### 3.2. Adding Columns Can Prevent DISTINCT from Reducing Row Count

```sql
SELECT DISTINCT
    customer_id,
    history_id,
    status_code,
    effective_at
FROM lesson247_status_history
ORDER BY customer_id, history_id;
```

Because `history_id` is a unique key, the query still returns **all 11 rows**. No two rows are identical across all four columns.

Do not assume that:

```sql
SELECT DISTINCT customer_id, status_code, effective_at
FROM lesson247_status_history;
```

will return one row per customer. A customer can have multiple statuses/timestamps; furthermore, eliminating rows with identical expression values **does not select one intact record according to priority order**.

### 3.3. DISTINCT Makes Sense When You Only Want a Set of Values

If the question is “what status codes exist?”:

```sql
SELECT DISTINCT status_code
FROM lesson247_status_history
ORDER BY status_code;
```

This is an appropriate use of `DISTINCT`. If the question is “**which representative status for each customer?**”, you need a **row selection rule**.

## 4. How GROUP BY Differs from Selecting One Intact Row

`GROUP BY` groups rows by key to compute aggregate values such as `COUNT`, `MAX`, `MIN`, and `SUM`.

```sql
SELECT
    customer_id,
    COUNT(*) AS history_count,
    MAX(effective_at) AS latest_effective_at
FROM lesson247_status_history
GROUP BY customer_id
ORDER BY customer_id;
```

The result has one row per customer **who has history**, but it only tells you:

- How many events exist.
- What the latest timestamp is.

It **does not identify which `history_id` row was selected**, nor does it automatically determine the `status_code` associated with that timestamp.

### 4.1. You Cannot Arbitrarily Select Non-GROUP BY Columns

In PostgreSQL, the following query is invalid:

```sql
-- Invalid because status_code is neither in GROUP BY nor aggregated.
SELECT
    customer_id,
    MAX(effective_at),
    status_code
FROM lesson247_status_history
GROUP BY customer_id;
```

There is no logical way for PostgreSQL to know which `status_code` corresponds to `MAX(effective_at)` when a customer has multiple statuses.

In certain configuration modes or other DBMSs, selecting a non-grouped/non-aggregated column may be rejected or exhibit behavior governed by specific rules. Even if a DBMS lets it run, **never treat a non-grouped column value as a rule-based representative row**.

### 4.2. MAX(status_code) Does Not Mean the Latest Status

```sql
SELECT
    customer_id,
    MAX(status_code) AS lexicographically_largest_status,
    MAX(effective_at) AS latest_effective_at
FROM lesson247_status_history
GROUP BY customer_id;
```

The two `MAX` calls can pick values from **two different rows**. `MAX(status_code)` compares string values according to the DBMS's type/collation rules, not “the status of the latest record”.

**When you need an intact row, all output columns must come from the same row selected by rule.**

## 5. Primary Pattern: ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)

The `ROW_NUMBER()` window function assigns sequential numbers **1, 2, 3, ...** to rows within each group, in the order defined by the window's `ORDER BY`.

Structure:

```sql
ROW_NUMBER() OVER (
    PARTITION BY group_key
    ORDER BY priority_expression_1, priority_expression_2
) AS rn
```

Components:

| Component | Meaning |
|---|---|
| `PARTITION BY customer_id` | Splits the data into groups by customer |
| `ORDER BY effective_at DESC` | Places the newest row first within each group |
| `, history_id DESC` | Breaks ties when multiple rows share the same timestamp |
| `ROW_NUMBER()` | Assigns 1, 2, 3… within each group |
| `WHERE rn = 1` in outer query | Selects exactly one representative row per non-empty group |

### 5.1. Inspecting the Order Before Filtering

```sql
SELECT
    customer_id,
    history_id,
    status_code,
    is_verified,
    effective_at,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY effective_at DESC, history_id DESC
    ) AS rn
FROM lesson247_status_history
ORDER BY customer_id, rn;
```

Notable results:

| customer_id | history_id | status_code | rn |
|---:|---:|---|---:|
| 1 | 1003 | PENDING | 1 |
| 1 | 1002 | ACTIVE | 2 |
| 1 | 1001 | NEW | 3 |
| 2 | 1005 | ACTIVE | 1 |
| 2 | 1004 | NEW | 2 |
| 3 | 1007 | PENDING | 1 |
| 3 | 1006 | PENDING | 2 |
| 5 | 1010 | ACTIVE | 1 |
| 5 | 1009 | SUSPENDED | 2 |
| 5 | 1008 | ACTIVE | 3 |
| 6 | 1011 | ACTIVE | 1 |

`rn` restarts at 1 for each `customer_id`.

### 5.2. Selecting rn = 1 Using a CTE

A common, readable approach that works across many DBMSs supporting window functions:

```sql
WITH ranked_history AS (
    SELECT
        h.history_id,
        h.customer_id,
        h.status_code,
        h.is_verified,
        h.effective_at,
        h.source_name,
        ROW_NUMBER() OVER (
            PARTITION BY h.customer_id
            ORDER BY h.effective_at DESC, h.history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT
    customer_id,
    history_id,
    status_code,
    is_verified,
    effective_at,
    source_name
FROM ranked_history
WHERE rn = 1
ORDER BY customer_id;
```

The result includes the five customers **who have history** with `history_id` values: **1003, 1005, 1007, 1010, 1011**.

**Why filter in an outer query?** In PostgreSQL and many SQL dialects, you cannot use the window function alias `rn` directly in the `WHERE` clause of the same `SELECT` level that computes it. A CTE or subquery introduces a layer to compute `rn`, and then the outer layer filters `rn = 1`.

### 5.3. Using a Subquery Instead of a CTE

```sql
SELECT
    x.customer_id,
    x.history_id,
    x.status_code,
    x.effective_at
FROM (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY h.customer_id
            ORDER BY h.effective_at DESC, h.history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
) AS x
WHERE x.rn = 1
ORDER BY x.customer_id;
```

The result is equivalent. Choose a **CTE** when you want to name steps and coordinate multiple stages; use a subquery when the logic is short or fits your query structure.

## 6. Selecting Exactly One Row: ORDER BY Must Be Sufficient to Break Ties

`ROW_NUMBER` **always assigns distinct numbers** to rows within the same group, but if `ORDER BY` does not establish a **total order** (some rows tie across all criteria), which row receives `rn = 1` may be **non-deterministic**.

### 6.1. Missing Tie-Breaker

```sql
-- Risk of instability when effective_at ties.
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY effective_at DESC
)
```

For An, both rows 1002 and 1003 have the same `effective_at`. SQL is not required to choose one over the other in a deterministic order, so `rn = 1` can change depending on the execution plan, indexes, or how the engine processes rows.

### 6.2. Adding a Unique Key at the End

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY effective_at DESC, history_id DESC
)
```

`history_id` is the primary key, so when comparing both criteria, two distinct rows **cannot tie completely**. Selecting `rn = 1` therefore follows a consistent rule.

**Choose business tie-breakers first.** If the rule requires `crm` to be more trusted than `import` when timestamps match, sort by source before `history_id`. The unique key should be the **final criterion to guarantee determinism**, not a substitute for an undefined priority policy.

### 6.3. Does a Primary Key Mean “Newer”?

Not necessarily. An ID incremented upon **insertion into the system** can differ from the order in which **events actually occurred**. Late-arriving data gets a large ID despite an older `effective_at`.

For instance, a requirement for “**the event with the latest effective timestamp**” should sort by `effective_at DESC` first, using `history_id DESC` only to break ties. If the requirement is “**the most recently received record**”, you need a column like `ingested_at` or `received_at` and must use that column itself.

## 7. Preserving Entities Without Child Records

`ranked_history WHERE rn = 1` returns only customers **who have at least one history record**. However, a report may need **all customers**, including Dũng.

Rank the child data first, then `LEFT JOIN` to the customers table:

```sql
WITH ranked_history AS (
    SELECT
        h.history_id,
        h.customer_id,
        h.status_code,
        h.effective_at,
        ROW_NUMBER() OVER (
            PARTITION BY h.customer_id
            ORDER BY h.effective_at DESC, h.history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT
    c.customer_id,
    c.customer_name,
    r.history_id,
    r.status_code,
    r.effective_at
FROM lesson247_customers AS c
LEFT JOIN ranked_history AS r
    ON r.customer_id = c.customer_id
   AND r.rn = 1
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | history_id | status_code |
|---:|---|---:|---|
| 1 | An | 1003 | PENDING |
| 2 | Bình | 1005 | ACTIVE |
| 3 | Chi | 1007 | PENDING |
| 4 | Dũng | `NULL` | `NULL` |
| 5 | Hà | 1010 | ACTIVE |
| 6 | Lan | 1011 | ACTIVE |

`LEFT JOIN` preserves Dũng with `NULL` values in the right-side columns. The condition `r.rn = 1` is placed inside `ON` so that **only the representative row is matched** while still preserving customers who have no representative row.

### 7.1. Be Careful with WHERE After LEFT JOIN

If you write:

```sql
FROM lesson247_customers AS c
LEFT JOIN ranked_history AS r
    ON r.customer_id = c.customer_id
WHERE r.rn = 1
```

then **Dũng is excluded**: because there is no matching row on the right, `r.rn` is `NULL`; comparing `NULL = 1` does not evaluate to TRUE.

This is a common mistake when filtering the right-hand table after a `LEFT JOIN`. If the requirement is to keep all customers, filter `rn` in `ON` or in a `chosen_history` CTE before joining.

### 7.2. Alternative: Create a CTE Containing Only Selected Rows

```sql
WITH ranked_history AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
),
chosen_history AS (
    SELECT
        history_id,
        customer_id,
        status_code,
        effective_at
    FROM ranked_history
    WHERE rn = 1
)
SELECT
    c.customer_id,
    c.customer_name,
    h.history_id,
    h.status_code
FROM lesson247_customers AS c
LEFT JOIN chosen_history AS h
    ON h.customer_id = c.customer_id
ORDER BY c.customer_id;
```

This clearly separates two steps: **selecting one row per customer** and then **joining against the full customer list**.

## 8. Complex Selection Policy: Prioritizing Verified Records

Suppose the business does not want to blindly pick the latest row. The new rule is:

1. If a customer has at least one **verified** row, select the **latest verified row**.
2. If no row is verified, select the **latest among unverified rows**.
3. On a timestamp tie, select the largest `history_id`.

Express this using a multi-criteria `ORDER BY`:

```sql
WITH ranked_history AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY h.customer_id
            ORDER BY
                CASE
                    WHEN h.is_verified = TRUE THEN 0
                    ELSE 1
                END ASC,
                h.effective_at DESC,
                h.history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT
    customer_id,
    history_id,
    status_code,
    is_verified,
    effective_at
FROM ranked_history
WHERE rn = 1
ORDER BY customer_id;
```

Result:

| customer_id | history_id | status_code | is_verified |
|---:|---:|---|---|
| 1 | **1002** | ACTIVE | TRUE |
| 2 | **1005** | ACTIVE | TRUE |
| 3 | **1007** | PENDING | FALSE |
| 5 | **1010** | ACTIVE | TRUE |
| 6 | **1011** | ACTIVE | TRUE |

Notable difference: **An gets 1002**, not 1003. Row 1003 has the same timestamp and a larger ID, but it is **unverified** and is therefore ranked after all verified rows.

**Changing the order of expressions in `ORDER BY` changes the policy.**

- `ORDER BY is_verified DESC, effective_at DESC`: prioritizes verification **before** recency.
- `ORDER BY effective_at DESC, is_verified DESC`: prioritizes timestamp **first**; verification only breaks timestamp ties.
- `ORDER BY effective_at DESC, history_id DESC`: ignores verification status.

When the output affects entitlements, pricing, permissions, or customer handling, this ordering must be specified and tested as **business logic**, not merely a technical detail.

## 9. Multi-Criteria Priority: Source, Reliability, Time

One data source may be more trustworthy than another. Suppose the rule is:

1. Prioritize verified records.
2. Within the same verification status, prioritize the latest effective timestamp.
3. If still tied, prioritize source `crm`, then `manual`, and finally `import`.
4. If all criteria above tie, pick the largest `history_id`.

```sql
WITH ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY h.customer_id
            ORDER BY
                CASE WHEN h.is_verified THEN 0 ELSE 1 END,
                h.effective_at DESC,
                CASE h.source_name
                    WHEN 'crm' THEN 0
                    WHEN 'manual' THEN 1
                    WHEN 'import' THEN 2
                    ELSE 3
                END,
                h.history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT
    customer_id,
    history_id,
    status_code,
    source_name
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
```

In the sample dataset, the chosen rows remain **1002, 1005, 1007, 1010, 1011**. However, the query explicitly encodes the **rule for source ties** that real-world data can encounter.

### 9.1. Pre-Computing Priority Score Columns for Readability

If ranking expressions grow long, you can split them into two CTEs:

```sql
WITH prioritized AS (
    SELECT
        h.*,
        CASE WHEN h.is_verified THEN 0 ELSE 1 END
            AS verification_priority,
        CASE h.source_name
            WHEN 'crm' THEN 0
            WHEN 'manual' THEN 1
            WHEN 'import' THEN 2
            ELSE 3
        END AS source_priority
    FROM lesson247_status_history AS h
),
ranked AS (
    SELECT
        p.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY
                verification_priority,
                effective_at DESC,
                source_priority,
                history_id DESC
        ) AS rn
    FROM prioritized AS p
)
SELECT
    customer_id,
    history_id,
    status_code,
    verification_priority,
    source_priority
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
```

Splitting this way makes it easy to inspect and explain each priority level independently. CTEs do not guarantee automatic materialization or speedup; the main benefit here is **readability and maintainability**.

## 10. NULL in Sort Columns: Define Where “Missing” Goes

The practice table uses `effective_at NOT NULL`. In other systems, timestamps may be missing.

Suppose:

```text
customer_id | record_id | updated_at
------------+-----------+-----------
10          | 1         | 2026-11-01
10          | 2         | NULL
```

If you want “known timestamps take priority; missing timestamps go last”:

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY
        updated_at DESC NULLS LAST,
        record_id DESC
)
```

`NULLS LAST` is an explicit syntax in PostgreSQL and several other DBMSs.

**Specifically in PostgreSQL, the default behavior of `ORDER BY updated_at DESC` puts `NULL` values before non-`NULL` values.** Therefore, never overlook the `NULL` policy when selecting the “latest” record from a nullable column.

### 10.1. An Expression Less Dependent on NULLS LAST Syntax

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY
        CASE WHEN updated_at IS NULL THEN 1 ELSE 0 END,
        updated_at DESC,
        record_id DESC
)
```

The `CASE` expression establishes priority levels:

- `0` for known timestamp values.
- `1` for missing timestamp values.

Rows with timestamps come first, followed by descending timestamp sorting and tie-breaking by key.

### 10.2. NULL in Grouping Keys

`PARTITION BY customer_id` typically groups all rows with `customer_id NULL` into **the same partition**. If a staging source allows unidentified customers, ranking by `customer_id` can accidentally treat all records without an ID as **a single customer**.

The practice table has a `customer_id NOT NULL` foreign key to prevent this scenario. For data with missing keys, decide whether to **exclude them, separate them into groups, assign temporary identifiers, or route them to an exception queue** instead of picking a single representative row for all records lacking an ID.

**Do not replace `NULL` with the same dummy value in a grouping key without considering the risk of wrongly merging distinct entities.**

## 11. Keeping All Tied Rows: RANK and DENSE_RANK

`ROW_NUMBER()` assigns **distinct sequential numbers** to rows in a group. However, sometimes the business requires “if multiple records share the latest timestamp, **display all of them**”.

In such cases, `RANK()` or `DENSE_RANK()` may be more appropriate.

### 11.1. Comparing on Tied Timestamps

```sql
SELECT
    customer_id,
    history_id,
    effective_at,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY effective_at DESC
    ) AS row_no,
    RANK() OVER (
        PARTITION BY customer_id
        ORDER BY effective_at DESC
    ) AS rank_no,
    DENSE_RANK() OVER (
        PARTITION BY customer_id
        ORDER BY effective_at DESC
    ) AS dense_rank_no
FROM lesson247_status_history
WHERE customer_id = 1
ORDER BY effective_at DESC, history_id DESC;
```

An has two rows at the latest timestamp (1002, 1003) and one older row (1001):

| history_id | row_no | rank_no | dense_rank_no |
|---:|---:|---:|---:|
| 1002 or 1003, depending on non-deterministic tie-break | 1 or 2 | 1 | 1 |
| Remaining row at the same timestamp | 1 or 2 | 1 | 1 |
| 1001 | 3 | 3 | 2 |

Both tied rows receive `rank_no = 1`, `dense_rank_no = 1`. With `RANK`, the next rank jumps from 1 to 3; `DENSE_RANK` increments from 1 to 2.

If you add `history_id DESC` to the `ORDER BY` of `RANK`/`DENSE_RANK`, rows with different keys **no longer tie**. Only add a tie-breaker when you truly want **a single row**, not when you need to preserve simultaneous rows.

### 11.2. Keeping All Events at the Latest Timestamp

```sql
WITH ranked AS (
    SELECT
        h.*,
        RANK() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC
        ) AS latest_rank
    FROM lesson247_status_history AS h
)
SELECT
    customer_id,
    history_id,
    status_code,
    effective_at
FROM ranked
WHERE latest_rank = 1
ORDER BY customer_id, history_id;
```

For An, the result keeps **1002 and 1003**; for Chi it keeps **1006 and 1007**; for Hà it keeps **1009 and 1010**. This query **does not guarantee one row per customer**.

**Choose the right technique for the requirement:**

- “Exactly one representative row” → `ROW_NUMBER` with a unique tie-breaker.
- “All rows tied for the maximum value” → `RANK`, `DENSE_RANK`, or JOIN on `MAX`, accepting multiple rows.

## 12. PostgreSQL DISTINCT ON: Concise One-Row-per-Group Syntax

PostgreSQL provides an extended syntax:

```sql
SELECT DISTINCT ON (customer_id)
    customer_id,
    history_id,
    status_code,
    effective_at
FROM lesson247_status_history
ORDER BY
    customer_id,
    effective_at DESC,
    history_id DESC;
```

The result is one row per `customer_id`, with IDs **1003, 1005, 1007, 1010, 1011**.

### 12.1. How DISTINCT ON Selects Rows

In PostgreSQL:

- `DISTINCT ON (customer_id)` keeps the **first row** of each `customer_id` group according to the result ordering.
- `ORDER BY customer_id, effective_at DESC, history_id DESC` puts the desired row first in each group.
- The expressions in `DISTINCT ON` must match the leftmost expressions in `ORDER BY` according to PostgreSQL syntax rules.

Without an appropriate `ORDER BY`, there is no guarantee that the “first row” is the business-defined newest row.

### 12.2. Sorting the Final Output by Timestamp Using an Outer Query

`DISTINCT ON` requires sorting by `customer_id` first to determine the representative. If the final report wants to **put customers with the latest status first**, wrap it in a CTE:

```sql
WITH chosen AS (
    SELECT DISTINCT ON (customer_id)
        customer_id,
        history_id,
        status_code,
        effective_at
    FROM lesson247_status_history
    ORDER BY
        customer_id,
        effective_at DESC,
        history_id DESC
)
SELECT *
FROM chosen
ORDER BY effective_at DESC, customer_id;
```

The two `ORDER BY` clauses serve **two distinct roles**:

1. Inner: selects the representative row.
2. Outer: displays the selected list in order.

### 12.3. ROW_NUMBER or DISTINCT ON?

| Criterion | `ROW_NUMBER ... rn=1` | PostgreSQL `DISTINCT ON` |
|---|---|---|
| Goal | One row by order within each group | First row of each group |
| Cross-DBMS SQL | Broadly supported across DBMSs with window functions | **PostgreSQL only** |
| Multiple priority criteria | Yes | Yes |
| Top 2 / Top N per group | Easy with `rn <= N` | `DISTINCT ON` selects only one row |
| Explicit numbering step for inspection | Has `rn` column to aid analysis | More concise |
| Keep all tied rows | Switch to `RANK`/`DENSE_RANK` | Not directly suitable |

Both require a **sufficiently well-defined ordering** to avoid non-deterministic selection on ties.

## 13. LATERAL JOIN Option: Selecting One Row per Customer

PostgreSQL also supports `LATERAL`, allowing a subquery in `FROM`/`JOIN` to reference columns from preceding table sources.

```sql
SELECT
    c.customer_id,
    c.customer_name,
    h.history_id,
    h.status_code,
    h.effective_at
FROM lesson247_customers AS c
LEFT JOIN LATERAL (
    SELECT
        h.history_id,
        h.status_code,
        h.effective_at
    FROM lesson247_status_history AS h
    WHERE h.customer_id = c.customer_id
    ORDER BY
        h.effective_at DESC,
        h.history_id DESC
    LIMIT 1
) AS h
    ON TRUE
ORDER BY c.customer_id;
```

This is another pattern to fetch **at most one child record per parent row**.

- For each customer `c`, the subquery searches history rows for **that specific customer**.
- `ORDER BY ... LIMIT 1` picks the highest-priority row.
- `LEFT JOIN LATERAL ... ON TRUE` preserves customers **without history**, such as Dũng.

The result returns all six customers and the representative IDs under the latest rule: **1003, 1005, 1007, NULL, 1010, 1011**.

### 13.1. When Is LATERAL Worth Considering?

If there is a matching index on `(customer_id, effective_at DESC, history_id DESC)` and the list of customers to process is small or already filtered, the optimizer may be able to quickly seek the first row for each customer.

However, performance also depends on customer count, history row count, statistics, caching, and the actual plan. `LATERAL + LIMIT 1` is **not automatically faster** than `ROW_NUMBER` on every dataset.

### 13.2. SQL Server Uses APPLY

SQL Server typically expresses the same pattern with `OUTER APPLY`:

```sql
-- T-SQL illustration; assumes lesson247_* tables exist.
SELECT
    c.customer_id,
    c.customer_name,
    h.history_id,
    h.status_code
FROM lesson247_customers AS c
OUTER APPLY (
    SELECT TOP (1)
        sh.history_id,
        sh.status_code
    FROM lesson247_status_history AS sh
    WHERE sh.customer_id = c.customer_id
    ORDER BY
        sh.effective_at DESC,
        sh.history_id DESC
) AS h;
```

`OUTER APPLY` preserves customers without matching rows; `CROSS APPLY` keeps only customers where the subquery returns a row. The syntax differs from PostgreSQL's `LATERAL`, though the intent—**“top 1 child row per parent row”**—is the same.

## 14. The MAX + JOIN Trap: Multiple Rows Sharing the Maximum Value

An approach that seems reasonable is finding `MAX(effective_at)` and then joining back to retrieve the corresponding row's columns:

```sql
WITH latest_time AS (
    SELECT
        customer_id,
        MAX(effective_at) AS max_effective_at
    FROM lesson247_status_history
    GROUP BY customer_id
)
SELECT
    h.customer_id,
    h.history_id,
    h.status_code,
    h.effective_at
FROM lesson247_status_history AS h
JOIN latest_time AS t
    ON t.customer_id = h.customer_id
   AND t.max_effective_at = h.effective_at
ORDER BY h.customer_id, h.history_id;
```

This query has **no syntax error**. It returns **every row with the latest timestamp in each group**.

As a result:

- An gets **1002 and 1003**.
- Chi gets **1006 and 1007**.
- Hà gets **1009 and 1010**.

If the report requires **a single row**, this result **fails the requirement**.

### 14.1. Do Not Fix Arbitrarily with MAX(history_id)

Suppose you write:

```sql
SELECT
    customer_id,
    MAX(effective_at) AS latest_time,
    MAX(history_id) AS largest_id
FROM lesson247_status_history
GROUP BY customer_id;
```

The two `MAX` values are computed **independently** and can in principle come from **two different rows**. Nothing guarantees that `largest_id` belongs to the row with `latest_time`, especially with late-arriving data.

To rank by timestamp first and ID second, **rank the entire row by both criteria simultaneously**:

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY effective_at DESC, history_id DESC
)
```

If the requirement is to **keep all rows sharing the latest timestamp**, the `MAX + JOIN` pattern may actually fit. The issue is not whether a technique is inherently good or bad, but **the expected row count and tie-handling rules**.

## 15. Deduplicating by Composite Keys or Multiple Grouping Levels

Not every requirement groups by a single column.

### 15.1. One Row per (Customer, Status)

If you want the latest record **for each status of each customer**, replace `PARTITION BY customer_id` with:

```sql
PARTITION BY customer_id, status_code
```

Example:

```sql
WITH ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id, status_code
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT
    customer_id,
    status_code,
    history_id,
    effective_at
FROM ranked
WHERE rn = 1
ORDER BY customer_id, status_code;
```

The output has **one row per `(customer_id, status_code)` pair**, not one row per customer. An has three different statuses and can therefore appear on three rows.

### 15.2. One Row per Composite Business Key

Suppose an invoice number `invoice_no` can repeat across different stores. The business key is:

```text
(store_id, invoice_no)
```

Correct pattern:

```sql
-- Design example; assumes an invoice_imports table exists.
WITH ranked AS (
    SELECT
        i.*,
        ROW_NUMBER() OVER (
            PARTITION BY i.store_id, i.invoice_no
            ORDER BY i.received_at DESC, i.import_id DESC
        ) AS rn
    FROM invoice_imports AS i
)
SELECT *
FROM ranked
WHERE rn = 1;
```

If you only use `PARTITION BY invoice_no`, you may collapse two invoices with the same number from two different stores into one.

**The grouping key must reflect the true business identifier**, not just the shortest column to type.

## 16. Normalizing Keys Before Identifying Duplicate Rows

In data imported from multiple systems, keys may vary in **casing, whitespace**, or formatting:

```text
Lan@Example.org
lan@example.org
 lan@example.org 
```

If system policy treats all three values as the same identifier, normalize before grouping. Example using a standalone CTE:

```sql
WITH raw_contacts (contact_id, raw_email, updated_at) AS (
    VALUES
        (1, 'Lan@Example.org',
            TIMESTAMPTZ '2026-11-01 09:00:00+07'),
        (2, ' lan@example.org ',
            TIMESTAMPTZ '2026-11-10 09:00:00+07'),
        (3, 'minh@example.org',
            TIMESTAMPTZ '2026-11-09 09:00:00+07'),
        (4, 'MINH@EXAMPLE.ORG',
            TIMESTAMPTZ '2026-11-11 09:00:00+07')
),
normalized AS (
    SELECT
        contact_id,
        raw_email,
        LOWER(BTRIM(raw_email)) AS email_key,
        updated_at
    FROM raw_contacts
),
ranked AS (
    SELECT
        n.*,
        ROW_NUMBER() OVER (
            PARTITION BY email_key
            ORDER BY updated_at DESC, contact_id DESC
        ) AS rn
    FROM normalized AS n
)
SELECT
    email_key,
    contact_id,
    raw_email,
    updated_at
FROM ranked
WHERE rn = 1
ORDER BY email_key;
```

The result has two rows:

| email_key | Representative contact_id |
|---|---:|
| `lan@example.org` | 2 |
| `minh@example.org` | 4 |

`LOWER(BTRIM(raw_email))` is only **one illustrative normalization policy**. For real-world emails, case sensitivity, Unicode, domains, `+` signs, aliases, and identity resolution can be complex. Do not automatically strip dots or `+tag` suffixes to merge accounts without explicit business and security rules.

### 16.1. Empty Strings and NULL

If `raw_email` allows `NULL` or whitespace-only strings, you can normalize them to `NULL`:

```sql
NULLIF(LOWER(BTRIM(raw_email)), '') AS email_key
```

However, `PARTITION BY email_key` will group all rows with a `NULL` key into **one single partition**. If records missing an email **cannot be treated as the same person**, you should not pick one representative for all of them. You can separate them for manual review or use another higher-confidence identifier.

### 16.2. Normalizing While Preserving Original Data

In reports, you can output both:

- `raw_email`: the original value.
- `email_key`: the normalized key used for matching.

Do not overwrite original fields without a processing plan and recovery capability. For legal or audit data, retaining the full history of original values may be mandatory.

## 17. Selecting a Row “As of a Point in Time” Requires Filtering Before Ranking

Much data is **temporal**: a record only takes effect from a certain timestamp. The requirement “customer status **as of the start of 2026-11-12 Vietnam time**” differs from “latest status across the entire table”.

To select the record with `effective_at` **before the evaluation cutoff**, filter before `ROW_NUMBER`:

```sql
WITH eligible_history AS (
    SELECT *
    FROM lesson247_status_history
    WHERE effective_at
          < TIMESTAMPTZ '2026-11-12 00:00:00+07'
),
ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM eligible_history AS h
)
SELECT
    customer_id,
    history_id,
    status_code,
    effective_at
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
```

Key takeaway: **filter the eligible candidate set first**, then choose the representative within that set.

If you rank the entire history first, take `rn = 1`, and then filter `effective_at < cutoff`, a customer with a newer record after the cutoff could be completely excluded even though they have a valid older record. In other words:

```text
FILTER BY TIME → SELECT REPRESENTATIVE
```

is not equivalent to:

```text
SELECT GLOBAL REPRESENTATIVE → FILTER BY TIME
```

### 17.1. Effective Time and Ingestion Time Are Not the Same

A record may carry:

- `effective_at`: when the change **took effect**.
- `ingested_at`: when the system **received** it.
- `updated_at`: when the data row **was modified**.
- `valid_from` and `valid_to`: validity interval.

“Current status by event” and “most recently ingested record” can use different columns. You must choose the **sort column that reflects the business question**.

If data has both effective time and assertion/recording time (*bitemporal*), selecting the record **as of day X according to what was known at time Y** requires filtering on both appropriate conditions before ranking; it cannot be replaced with a simple `MAX(updated_at)`.

## 18. Top N per Group: Extending from One Representative

When you need the **two latest events per customer**, change `rn = 1` to `rn <= 2`:

```sql
WITH ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT
    customer_id,
    history_id,
    status_code,
    rn
FROM ranked
WHERE rn <= 2
ORDER BY customer_id, rn;
```

For each customer with sufficient history, the output contains **at most two rows**.

When you want “**the two latest timestamps and all records at each timestamp**”, `ROW_NUMBER() <= 2` is not equivalent. Using `DENSE_RANK() OVER (PARTITION BY customer_id ORDER BY effective_at DESC) <= 2` selects the **top two distinct timestamp values**, which may return more than two rows if multiple records share a timestamp.

This is a choice between:

- **Maximum number of rows** per group.
- **Maximum number of rank tiers** per group.

## 19. Counting Duplicates Before Selecting a Representative

Before filtering out rows, inspect which groups have multiple records:

```sql
SELECT
    customer_id,
    COUNT(*) AS history_count
FROM lesson247_status_history
GROUP BY customer_id
HAVING COUNT(*) > 1
ORDER BY history_count DESC, customer_id;
```

The result lists customers with more than one history record: **An (3), Bình (2), Chi (2), Hà (3)**. Lan has one row, and Dũng has no history.

Another query finds only groups with **duplicate timestamps**:

```sql
SELECT
    customer_id,
    effective_at,
    COUNT(*) AS same_time_rows
FROM lesson247_status_history
GROUP BY customer_id, effective_at
HAVING COUNT(*) > 1
ORDER BY customer_id, effective_at;
```

The result highlights the simultaneous pairs for **An, Chi, and Hà**.

This only diagnoses **same key and timestamp**; it does not prove the data is erroneous. If rows have different sources and statuses, they may still be valid records that must be retained for auditing.

### 19.1. Verifying the Expected Number of Representatives

When selecting one representative for each customer **with history**, the output row count should equal:

```sql
SELECT COUNT(DISTINCT customer_id) AS expected_groups
FROM lesson247_status_history;
```

For the sample table, the result is **5**. The `ROW_NUMBER ... rn=1` query should also return 5 rows.

If the report preserves **all customers**, the expected row count is:

```sql
SELECT COUNT(*) AS expected_customers
FROM lesson247_customers;
```

The result is **6**, provided subsequent JOINs do not multiply rows.

Comparing counts alone is not enough to prove the selection rule is correct, but it is a useful technical check to detect **selecting more than one row per group** or **unintentionally dropping groups**.

## 20. Select Representative Before or After JOIN?

A common mistake is performing a `JOIN` across one-to-many tables and then selecting or summing without defining the **grain**.

Suppose you want a report with **one row per customer**, containing the representative status and total order value. The sources are:

- `customers`: one row per customer.
- `status_history`: multiple rows per customer.
- `orders`: multiple rows per customer.

Directly joining both child tables can multiply rows for each customer:

```text
1 customer
   ├── 3 status records
   └── 4 orders
→ JOIN can produce 3 × 4 = 12 rows for that customer.
```

At that point, `SUM(order_total)` can **add each order multiple times**.

### 20.1. Correct Pattern: Select Status Representative and Aggregate Orders Separately

```sql
-- Design example: assumes orders(order_id, customer_id, order_total) exists.
WITH ranked_status AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY h.customer_id
            ORDER BY h.effective_at DESC, h.history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
),
chosen_status AS (
    SELECT
        customer_id,
        status_code,
        history_id
    FROM ranked_status
    WHERE rn = 1
),
orders_by_customer AS (
    SELECT
        customer_id,
        COUNT(*) AS order_count,
        SUM(order_total) AS order_amount
    FROM orders
    GROUP BY customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    s.status_code,
    COALESCE(o.order_count, 0) AS order_count,
    COALESCE(o.order_amount, 0) AS order_amount
FROM lesson247_customers AS c
LEFT JOIN chosen_status AS s
    ON s.customer_id = c.customer_id
LEFT JOIN orders_by_customer AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id;
```

**This is a design example** and will not run directly with only the two `lesson247_*` tables because the `orders` table has not been created.

Each source entering the final JOIN has **at most one row per customer**:

- `chosen_status`: already selected one representative row.
- `orders_by_customer`: already aggregated to one row.
- `customers`: primary key ensures one row.

As a result, the final report maintains **one row per customer** without inflating revenue.

**Deduplicating in the right place does not replace aggregating at the right grain.** If a source contains multiple valid events, picking one row would discard data needed for totals; that source must be aggregated according to business metrics rather than arbitrarily ranked and trimmed.

## 21. Deduplicating in Staging Differs from Deleting History

A query that selects a representative with `ROW_NUMBER` is **non-destructive to the underlying data**. In contrast, `DELETE` mutates the table. Never run a pattern like “delete every row with `rn > 1`” on the `lesson247_status_history` status history table when those rows are **valid events**.

To safely demonstrate a staging cleanup workflow, create a **temporary table solely for practice** in PostgreSQL:

```sql
CREATE TEMP TABLE lesson247_import_staging (
    src_row_id INTEGER PRIMARY KEY,
    external_key VARCHAR(30) NOT NULL,
    payload VARCHAR(100) NOT NULL,
    received_at TIMESTAMPTZ NOT NULL
);

INSERT INTO lesson247_import_staging (
    src_row_id, external_key, payload, received_at
)
VALUES
    (1, 'A', 'old-A', TIMESTAMPTZ '2026-11-01 09:00:00+07'),
    (2, 'A', 'new-A', TIMESTAMPTZ '2026-11-10 09:00:00+07'),
    (3, 'B', 'old-B', TIMESTAMPTZ '2026-11-09 10:00:00+07'),
    (4, 'B', 'new-B', TIMESTAMPTZ '2026-11-09 10:00:00+07'),
    (5, 'C', 'only-C', TIMESTAMPTZ '2026-11-11 08:00:00+07');
```

Suppose the staging **data contract** specifies:

> For each `external_key`, keep only **one latest snapshot**. If `received_at` ties, keep the largest `src_row_id`.

This policy is appropriate **for this simulated staging table**, not automatically right for transactions, financial events, or system change history.

### 21.1. First Inspect Only the Rows to Keep

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY external_key
            ORDER BY received_at DESC, src_row_id DESC
        ) AS rn
    FROM lesson247_import_staging AS s
)
SELECT
    src_row_id,
    external_key,
    payload,
    received_at
FROM ranked
WHERE rn = 1
ORDER BY external_key;
```

The output keeps rows **2 (A)**, **4 (B)**, and **5 (C)**.

### 21.2. Preview Rows to Be Dropped with SELECT

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY external_key
            ORDER BY received_at DESC, src_row_id DESC
        ) AS rn
    FROM lesson247_import_staging AS s
)
SELECT
    src_row_id,
    external_key,
    payload,
    rn
FROM ranked
WHERE rn > 1
ORDER BY external_key, rn;
```

The rows expected to be dropped are **1 and 3**. Previewing helps confirm the rule with the data owner.

### 21.3. Test DELETE Inside a Transaction and ROLLBACK

```sql
BEGIN;

WITH ranked AS (
    SELECT
        src_row_id,
        ROW_NUMBER() OVER (
            PARTITION BY external_key
            ORDER BY received_at DESC, src_row_id DESC
        ) AS rn
    FROM lesson247_import_staging
)
DELETE FROM lesson247_import_staging AS s
USING ranked AS r
WHERE s.src_row_id = r.src_row_id
  AND r.rn > 1
RETURNING
    s.src_row_id,
    s.external_key,
    s.payload;

-- Temporarily inspect the remaining rows inside the transaction.
SELECT *
FROM lesson247_import_staging
ORDER BY external_key;

ROLLBACK;
```

`DELETE ... USING ... RETURNING` here is PostgreSQL syntax. Because of `ROLLBACK`, the deletion in this practice transaction is not persisted.

In production, additional safeguards are needed:

- Clearly define what constitutes a **duplicate imported record**.
- Preview the full set of retained and discarded rows.
- Preserve source history or take a backup before deleting if policy requires it.
- Consider **concurrent data ingestion** and apply appropriate transaction locking/isolation levels.
- Enforce access control, transaction management, monitoring, and recovery capability.

If you only need to clean up **report output**, prefer a **`SELECT` representative query** without mutating the source data.

## 22. Preventing Duplicates Upfront: UNIQUE Keys and UPSERT

If business rules dictate that a key has at most one **current** record, enforce that constraint in the schema.

For example, a current-status table separate from the history table:

```sql
CREATE TABLE lesson247_customer_current (
    customer_id INTEGER PRIMARY KEY
        REFERENCES lesson247_customers(customer_id),
    history_id INTEGER NOT NULL
        REFERENCES lesson247_status_history(history_id),
    status_code VARCHAR(20) NOT NULL,
    effective_at TIMESTAMPTZ NOT NULL
);
```

The `customer_id` primary key guarantees **at most one current row per customer** in this table. It can be updated by an event-selection process with a clear policy.

However, this current table **does not automatically verify that `history_id` actually belongs to the corresponding `customer_id`** using only the two independent foreign keys above. A production design may require a composite foreign key, additional constraints, or consistent transactional logic to guarantee the relationship.

### 22.1. UPSERT Does Not Automatically Resolve Out-of-Order Timestamps

PostgreSQL allows:

```sql
INSERT INTO lesson247_customer_current (
    customer_id,
    history_id,
    status_code,
    effective_at
)
VALUES (
    1,
    1003,
    'PENDING',
    TIMESTAMPTZ '2026-11-09 10:00:00+07'
)
ON CONFLICT (customer_id)
DO UPDATE SET
    history_id = EXCLUDED.history_id,
    status_code = EXCLUDED.status_code,
    effective_at = EXCLUDED.effective_at;
```

This illustrates `ON CONFLICT`, but it is **unsafe if events are processed out of chronological order**: an older late-arriving event could overwrite a newer current status.

If the policy is “only update when the new event has a greater `effective_at`, or the same timestamp with a larger `history_id`”, add an appropriate update condition, for example:

```sql
-- Illustrative design pattern: run within an appropriate transaction.
INSERT INTO lesson247_customer_current AS cur (
    customer_id,
    history_id,
    status_code,
    effective_at
)
VALUES (
    1,
    1003,
    'PENDING',
    TIMESTAMPTZ '2026-11-09 10:00:00+07'
)
ON CONFLICT (customer_id)
DO UPDATE SET
    history_id = EXCLUDED.history_id,
    status_code = EXCLUDED.status_code,
    effective_at = EXCLUDED.effective_at
WHERE
    EXCLUDED.effective_at > cur.effective_at
    OR (
        EXCLUDED.effective_at = cur.effective_at
        AND EXCLUDED.history_id > cur.history_id
    );
```

The implementation depends on the selection policy; if **verification** takes priority over time, the example above does not reflect that rule. Current status should generally be updated using the **same priority policy** as reporting, with consistent multi-table operations.

## 23. Performance: Avoid Sorting Too Many Rows When Only One Representative Is Needed

### 23.1. Indexes That Are Often Helpful

For a query selecting the latest row per customer:

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY effective_at DESC, history_id DESC
)
```

A PostgreSQL index worth considering:

```sql
CREATE INDEX lesson247_history_latest_idx
    ON lesson247_status_history (
        customer_id,
        effective_at DESC,
        history_id DESC
    );
```

This index orders by the **grouping key** first and then the **selection criteria**. It can assist grouping queries, `DISTINCT ON`, or finding a customer's latest row via `LATERAL`.

The DBMS will not always choose this exact index: the plan depends on table size, group count, memory, physical layout, and statistics. For the 11-row table in this lesson, a **table scan** may outperform an index scan.

### 23.2. Filter Early When Requirements Are Specific

If you only need customer `customer_id = 1`, place the filter on the source before ranking:

```sql
WITH ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
    WHERE h.customer_id = 1
)
SELECT *
FROM ranked
WHERE rn = 1;
```

For certain datasets and indexes, the DBMS may only need to process that customer's history rather than all customers.

### 23.3. ROW_NUMBER, DISTINCT ON, and LATERAL Have No Universal Winner

| Scenario | Option Worth Considering |
|---|---|
| Need portable SQL with window functions | `ROW_NUMBER` + CTE |
| PostgreSQL, one row per group, concise syntax | `DISTINCT ON` |
| Small parent set, need first child row via index | `LEFT JOIN LATERAL ... LIMIT 1` |
| Need to keep all tied rows | `RANK` or `MAX` + JOIN |
| Need top N rows per group | `ROW_NUMBER <= N` |
| Only need maximum value, not intact row | `GROUP BY ... MAX(...)` |

When comparing performance, use `EXPLAIN` on the real query:

```sql
EXPLAIN
WITH ranked AS (
    SELECT
        h.history_id,
        h.customer_id,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT
    customer_id,
    history_id
FROM ranked
WHERE rn = 1;
```

PostgreSQL may use window processing, sort, or index scan nodes. `EXPLAIN ANALYZE` also **executes the query** to measure timing; use it only in an appropriate environment.

## 24. Differences Across SQL DBMSs

### 24.1. ROW_NUMBER Is Relatively Portable

`ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` is supported in many modern DBMSs, including PostgreSQL, SQL Server, Oracle Database, MySQL 8.0+, and SQLite with window functions.

Differences typically lie in:

- Timestamp literals and `TIMESTAMP` data types.
- `NULL` sorting order.
- `LIMIT`, `TOP`, `FETCH FIRST` syntax.
- Direct filtering with `QUALIFY`.
- Indexes, execution methods, and optimizer rules.

### 24.2. PostgreSQL Has DISTINCT ON

`DISTINCT ON (group_key)` is a **PostgreSQL extension**, not standard syntax you can copy verbatim to MySQL, SQL Server, or SQLite.

When you need portable SQL, use `ROW_NUMBER` in a CTE or subquery.

### 24.3. SQL Server Has TOP and APPLY

T-SQL often uses `TOP (1)` with `ORDER BY` to fetch one row in a subquery, or `OUTER APPLY` to fetch one child row per parent row. For selecting across an entire table by group, `ROW_NUMBER()` remains very common.

### 24.4. Some DBMSs Support QUALIFY

In systems such as BigQuery, Snowflake, and DuckDB, `QUALIFY` allows filtering window function results directly:

```sql
-- Example for DBMSs supporting QUALIFY;
-- not standard PostgreSQL syntax.
SELECT
    customer_id,
    history_id,
    status_code
FROM status_history
QUALIFY ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY effective_at DESC, history_id DESC
) = 1;
```

`QUALIFY` avoids wrapping a CTE solely to filter `rn`, but support varies by DBMS and version. Do not treat it as universal SQL syntax.

### 24.5. MySQL 8.0+, Oracle, and SQLite

On versions with window functions, the following form is a commonly compatible approach:

```sql
WITH ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM status_history AS h
)
SELECT *
FROM ranked
WHERE rn = 1;
```

When switching to another engine, adjust table names, column names, and actual data types. For Oracle, MySQL, or SQL Server, PostgreSQL's `TIMESTAMPTZ` syntax and boolean literals in the sample dataset **cannot be copied verbatim**.

## 25. Common Mistakes

### Mistake 1. Writing DISTINCT and Hoping It Picks the Latest Row

```sql
SELECT DISTINCT customer_id, status_code
FROM lesson247_status_history;
```

A customer can still have multiple statuses. `DISTINCT` has no notion of recency. Use `ROW_NUMBER` or `DISTINCT ON` with a proper `ORDER BY` rule.

### Mistake 2. Missing PARTITION BY

```sql
ROW_NUMBER() OVER (
    ORDER BY effective_at DESC, history_id DESC
)
```

Without `PARTITION BY customer_id`, row numbers run across **the entire table**, so `rn = 1` selects only **one row from the whole table**, not one row per customer.

### Mistake 3. Missing ORDER BY to Determine the Representative

Some DBMSs reject `ROW_NUMBER()` without an ordering clause; where similar constructs are accepted without one, “latest” has no meaning unless sorted by a timestamp column. The selection rule must be expressed via `ORDER BY` inside the window.

### Mistake 4. No Tie-Breaker When Timestamps Match

`ORDER BY effective_at DESC` is insufficient for deterministic selection if multiple rows share the same timestamp. Add business priority criteria, then a **unique key** as the final criterion.

### Mistake 5. Using RANK() and Assuming Only One Row per Group

`RANK() = 1` keeps **all rows tied for rank 1**. If a single representative is required, use `ROW_NUMBER() = 1` with a total ordering.

### Mistake 6. Ranking Correctly Then Filtering WHERE rn = 1 After LEFT JOIN

`WHERE r.rn = 1` can drop customers without history after a `LEFT JOIN`. Place `r.rn = 1` inside `ON` or filter a `chosen` CTE before joining.

### Mistake 7. Using MAX(timestamp) and Joining Back Without Handling Ties

Joining on the maximum timestamp can return **multiple rows** per customer. That is only appropriate if you intend to keep **all simultaneous events**.

### Mistake 8. Using MAX(status) Instead of the Latest Row's Status

`MAX(status_code)` selects the largest string value by collation comparison, not the column from the row with the latest timestamp. Independent aggregations can also come from different rows.

### Mistake 9. Grouping by Unnormalized Keys or Keys Too Broad/Narrow

The same email may differ in whitespace or casing, while the same order number may belong to two different stores. Define normalization and composite keys from the data contract rather than guessing.

### Mistake 10. Using DISTINCT to Hide Row Multiplication from a JOIN

If a one-to-many JOIN multiplies monetary amounts, adding `DISTINCT` to the final result does not fix `SUM` calculations that already double-counted values. Select a representative or pre-aggregate each source to the right grain **before joining**.

### Mistake 11. Deleting Valid History Because rn > 1

If multiple rows are valid historical events, only **select the representative row in reporting**. Physical deletion is only justified with a data cleanup policy, backups, transaction controls, and proof that the other rows genuinely need removal.

### Mistake 12. Assuming the Largest ID Means the Latest Timestamp

With re-imports or out-of-order synchronization, a larger ID may hold an older event. Sort by the **business timestamp** column first, then break ties by key.

### Mistake 13. Filtering After Ranking Instead of Before Ranking

“Latest status **before date X**” requires filtering `effective_at < X` at the source before computing `ROW_NUMBER`. Selecting the global latest first and filtering afterward can drop customers who have a valid earlier status.

### Mistake 14. Not Knowing Whether NULL Sorts First or Last

When a timestamp column is nullable, `ORDER BY ... DESC` can place `NULL` differently across DBMSs. Specify `NULLS LAST` where supported or use `CASE WHEN ... IS NULL THEN 1 ELSE 0 END`.

## 26. Practice Exercises with Solutions

Exercises 1–12 use `lesson247_customers` and `lesson247_status_history` from Section 2. Other examples use self-contained CTEs supplying their own data.

### Exercise 1. Why Doesn't DISTINCT Select One Status per Customer?

```sql
SELECT DISTINCT
    customer_id,
    status_code
FROM lesson247_status_history
ORDER BY customer_id, status_code;
```

**Answer:** because a single customer can have multiple `status_code` values—for instance, An has `NEW`, `ACTIVE`, `PENDING`. `DISTINCT` only removes **duplicate `(customer_id, status_code)` pairs**, rather than choosing one “best” row.

### Exercise 2. Select One Latest Row per Customer with History

```sql
WITH ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT
    customer_id,
    history_id,
    status_code
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
```

**Answer:** five IDs **1003, 1005, 1007, 1010, 1011** for customers 1, 2, 3, 5, 6. Customer 4 has no history and does not appear.

### Exercise 3. Preserve All Six Customers

**Requirement:** show `NULL` in history columns for customer Dũng.

```sql
WITH ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT
    c.customer_id,
    c.customer_name,
    r.history_id
FROM lesson247_customers AS c
LEFT JOIN ranked AS r
    ON r.customer_id = c.customer_id
   AND r.rn = 1
ORDER BY c.customer_id;
```

**Answer:** **6 rows**. Customer Dũng has `history_id NULL`.

### Exercise 4. Which Record Is Selected for An If Verified Records Have Priority?

```sql
WITH ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY
                CASE WHEN is_verified THEN 0 ELSE 1 END,
                effective_at DESC,
                history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT
    history_id,
    status_code,
    is_verified
FROM ranked
WHERE customer_id = 1
  AND rn = 1;
```

**Answer:** **1002, ACTIVE, TRUE**. Row 1003 has the same timestamp but is unverified, so it does not take priority.

### Exercise 5. How Do RANK and ROW_NUMBER Differ on Simultaneous Timestamps?

```sql
WITH ranked AS (
    SELECT
        history_id,
        customer_id,
        effective_at,
        RANK() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC
        ) AS rnk
    FROM lesson247_status_history
)
SELECT history_id
FROM ranked
WHERE customer_id = 1
  AND rnk = 1
ORDER BY history_id;
```

**Answer:** **1002 and 1003**. Both rows share the highest `effective_at`, so `RANK = 1` for both. Use `ROW_NUMBER` with a tie-breaking key if you only want one row.

### Exercise 6. Select Two Latest Rows per Customer

```sql
WITH ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT customer_id, history_id, rn
FROM ranked
WHERE rn <= 2
ORDER BY customer_id, rn;
```

**Answer:** An `1003, 1002`; Bình `1005, 1004`; Chi `1007, 1006`; Hà `1010, 1009`; Lan `1011`. Total of **9 rows**.

### Exercise 7. Rewrite One Row per Customer Using DISTINCT ON

```sql
SELECT DISTINCT ON (customer_id)
    customer_id,
    history_id,
    status_code
FROM lesson247_status_history
ORDER BY
    customer_id,
    effective_at DESC,
    history_id DESC;
```

**Answer:** the same five IDs as Exercise 2: **1003, 1005, 1007, 1010, 1011**. Note that `DISTINCT ON` is PostgreSQL syntax.

### Exercise 8. Find Customers with Duplicate History Timestamps

```sql
SELECT
    customer_id,
    effective_at,
    COUNT(*) AS row_count
FROM lesson247_status_history
GROUP BY customer_id, effective_at
HAVING COUNT(*) > 1
ORDER BY customer_id, effective_at;
```

**Answer:** customers **An, Chi, Hà**, each having one duplicate-timestamp group of two rows. This is a **simultaneous-timestamp diagnostic result**, not yet a conclusion of bad data.

### Exercise 9. Latest Status Before an Evaluation Cutoff

**Requirement:** for each customer, consider only events with `effective_at` **before 2026-11-12 00:00 +07**, then select the representative.

```sql
WITH eligible AS (
    SELECT *
    FROM lesson247_status_history
    WHERE effective_at <
          TIMESTAMPTZ '2026-11-12 00:00:00+07'
),
ranked AS (
    SELECT
        e.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM eligible AS e
)
SELECT customer_id, history_id
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
```

**Answer:** customer 1 → **1003**, customer 2 → **1005**, customer 3 → **1007**, customer 5 → **1008**. Customer 6's record is on 2026-11-12, so there is no row before the cutoff; Dũng has no history.

### Exercise 10. Spotting the MAX + JOIN Trap

```sql
WITH mx AS (
    SELECT
        customer_id,
        MAX(effective_at) AS latest_at
    FROM lesson247_status_history
    GROUP BY customer_id
)
SELECT
    h.customer_id,
    h.history_id
FROM lesson247_status_history AS h
JOIN mx
    ON mx.customer_id = h.customer_id
   AND mx.latest_at = h.effective_at
ORDER BY h.customer_id, h.history_id;
```

**Answer:** this query returns **8 rows**, not 5: An has 2, Bình 1, Chi 2, Hà 2, Lan 1. It keeps **all rows sharing the latest timestamp** and does not pick one row on ties. To get one row, add a tie-breaking rule via `ROW_NUMBER` or `DISTINCT ON`.

### Exercise 11. Composite Key (store_id, invoice_no)

Suppose the data is:

```sql
WITH invoices (import_id, store_id, invoice_no, received_at) AS (
    VALUES
        (1, 10, 'A', TIMESTAMPTZ '2026-11-01 10:00:00+07'),
        (2, 10, 'A', TIMESTAMPTZ '2026-11-02 10:00:00+07'),
        (3, 20, 'A', TIMESTAMPTZ '2026-11-03 10:00:00+07'),
        (4, 20, 'B', TIMESTAMPTZ '2026-11-01 10:00:00+07')
),
ranked AS (
    SELECT
        i.*,
        ROW_NUMBER() OVER (
            PARTITION BY store_id, invoice_no
            ORDER BY received_at DESC, import_id DESC
        ) AS rn
    FROM invoices AS i
)
SELECT import_id, store_id, invoice_no
FROM ranked
WHERE rn = 1
ORDER BY store_id, invoice_no;
```

**Answer:** keeps `import_id = 2, 3, 4`. The two invoices with number `A` in stores 10 and 20 are **two distinct groups**. You must not partition solely by `invoice_no`.

### Exercise 12. Why Does WHERE rn = 1 After LEFT JOIN Drop a Customer?

```sql
WITH ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY effective_at DESC, history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT c.customer_id, r.history_id
FROM lesson247_customers AS c
LEFT JOIN ranked AS r
    ON r.customer_id = c.customer_id
WHERE r.rn = 1;
```

**Answer:** customer **Dũng** is excluded because `r.rn` is `NULL` on the row without history, so `r.rn = 1` does not evaluate to TRUE. Move the condition into `ON` or filter the CTE before `LEFT JOIN`.

### Exercise 13. Which Imported Rows Are Dropped Under the Latest Rule?

The `lesson247_import_staging` table in Section 21 has 5 rows and the rule “one latest row per `external_key`, breaking ties by `src_row_id DESC`”.

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY external_key
            ORDER BY received_at DESC, src_row_id DESC
        ) AS rn
    FROM lesson247_import_staging AS s
)
SELECT src_row_id, external_key
FROM ranked
WHERE rn > 1
ORDER BY external_key;
```

**Answer:** rows `src_row_id = 1` and `3` are redundant under the **defined staging contract**. Do not apply this rule to delete historical records in `lesson247_status_history`.

### Exercise 14. Select One Representative by Preferred Source

**Requirement:** for each customer, select the **`crm` source if available**, preferring the latest `crm` record; if no `crm` record exists, select from other sources by latest timestamp. On ties, use descending `history_id`.

```sql
WITH ranked AS (
    SELECT
        h.*,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY
                CASE
                    WHEN source_name = 'crm' THEN 0
                    ELSE 1
                END,
                effective_at DESC,
                history_id DESC
        ) AS rn
    FROM lesson247_status_history AS h
)
SELECT customer_id, history_id, source_name
FROM ranked
WHERE rn = 1
ORDER BY customer_id;
```

**Answer:** An → **1002 crm**; Bình → **1005 crm**; Chi → **1007 import**; Hà → **1010 crm**; Lan → **1011 manual**. Differs from Exercise 2 for An because **preferred source comes before time and ID**.

### Exercise 15. Choose the Right Tool for the Requirement

Consider five tasks:

1. Get the list of distinct status codes.
2. Get exactly one latest status per customer, supporting multiple DBMSs.
3. Get exactly one latest status per customer in PostgreSQL using concise SQL.
4. Keep all events sharing the latest timestamp per customer.
5. Get the two latest records per customer, at most two rows per customer.

**Suggested Answers:**

1. `SELECT DISTINCT status_code`.
2. `ROW_NUMBER() OVER (PARTITION BY customer_id ORDER BY effective_at DESC, history_id DESC)`, filtering `rn=1`.
3. PostgreSQL `DISTINCT ON (customer_id) ... ORDER BY customer_id, effective_at DESC, history_id DESC`.
4. `RANK()`/`DENSE_RANK()` by `effective_at DESC`, filtering rank 1, or JOIN with `MAX(effective_at)` accepting ties.
5. `ROW_NUMBER` filtering `rn <= 2`.

## 27. Cheat Sheet

| What Do You Want to Do? | Appropriate Technique | Key Point to Remember |
|---|---|---|
| Get unique value combinations | `SELECT DISTINCT col1, col2` | Compares all selected columns; does not pick the “best” row |
| Count distinct entities | `COUNT(DISTINCT entity_id)` | Choose the correct entity key |
| Compute row counts/sums/min/max per group | `GROUP BY` | Does not automatically pick an intact row |
| Select exactly one representative row per group | `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` and `rn=1` | Needs a complete priority order |
| Concisely select one representative row in PostgreSQL | `DISTINCT ON` | `ORDER BY` determines the first row |
| Keep all highest-tied rows | `RANK() = 1` or `DENSE_RANK() = 1` | Can return multiple rows per group |
| Get N rows per group | `ROW_NUMBER <= N` | At most N rows, even with ties |
| Select one child row per parent row | `LEFT JOIN LATERAL ... ORDER BY ... LIMIT 1` | Preserves parents without children |
| Filter history as of time X | Filter `effective_at < cutoff` **before** ranking | Order of filtering and representative selection matters |
| Select by multiple priority tiers | `ORDER BY CASE ..., timestamp DESC, id DESC` | Expression order is business policy |
| Keep entities with no child data | `LEFT JOIN` with ranked CTE and `rn=1` in `ON` | Avoid filtering out `NULL` rows in `WHERE` |
| Composite keys | `PARTITION BY key1, key2` | Do not merge distinct entities |
| Normalized keys | Build `normalized_key` then rank | Have a rule for `NULL` and missing values |
| Joining multiple child tables | Pick representative / aggregate each source to right grain first | Prevents row multiplication and double-counting |
| Clean true duplicates in staging | Preview `rn > 1`, use transactions/backups before considering deletion | Do not delete valid history |
| Enforce one current row in schema | `PRIMARY KEY`/`UNIQUE` on business key | Pair with consistent update rules |

## 28. Conclusion

**Rule-based deduplication is not synonymous with adding `DISTINCT`.** First you must know **which rows belong to the same group**, then define **the selection order** and **how ties are broken**. Only then does “one representative row” have a stable, explainable meaning.

Pattern to remember:

```sql
WITH ranked AS (
    SELECT
        t.*,
        ROW_NUMBER() OVER (
            PARTITION BY business_key
            ORDER BY
                preferred_condition DESC,
                event_time DESC,
                unique_row_id DESC
        ) AS rn
    FROM source_table AS t
)
SELECT *
FROM ranked
WHERE rn = 1;
```

This is an **illustrative template** with placeholder column names: replace `business_key`, `preferred_condition`, `event_time`, and `unique_row_id` with the actual columns from your data model. If `preferred_condition` is not a numeric/boolean column with a clear sort order, use `CASE` to map it to explicit priority levels.

When applying this to reporting or data cleansing, always distinguish between **selecting one row in query output** and **deleting the other rows from the base table**. A historical row not chosen as the representative may still be a valid event that must be preserved for auditing or future calculations.

## References

- [PostgreSQL — Window Functions](https://www.postgresql.org/docs/current/functions-window.html): `ROW_NUMBER`, `RANK`, `DENSE_RANK`, and numbering/ranking behavior.
- [PostgreSQL — SELECT](https://www.postgresql.org/docs/current/sql-select.html): `DISTINCT`, `DISTINCT ON`, `ORDER BY`, and CTEs.
- [PostgreSQL — LATERAL Subqueries](https://www.postgresql.org/docs/current/queries-table-expressions.html): subqueries referencing preceding table sources.
- [Microsoft Learn — ROW_NUMBER (Transact-SQL)](https://learn.microsoft.com/en-us/sql/t-sql/functions/row-number-transact-sql): partitioning row numbering and determinism on ties.
- [MySQL Reference Manual — Window Function Descriptions](https://dev.mysql.com/doc/refman/8.4/en/window-function-descriptions.html): `ROW_NUMBER` and related window functions.
- [SQLite — Window Functions](https://www.sqlite.org/windowfunctions.html): ranking functions and window syntax.
