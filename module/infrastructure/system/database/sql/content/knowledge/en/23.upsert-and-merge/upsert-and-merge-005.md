# MERGE and Dialect-Specific Processing Branches

When synchronizing data from one system to another, we often need to decide **what each source row should do to the target table**:

- If the key already exists in the target table, **update** changed columns.
- If the key does not exist yet, **insert** a new row.
- If the source reports that an entity is retired, **delete** it or **mark it inactive**.
- If data is unchanged or out of scope, **skip** it.

In SQL, the **`MERGE`** statement expresses multiple such decisions in a single statement by matching source data against the target table and selecting the appropriate **`WHEN` branches**. However, `MERGE` **does not share the exact same syntax and feature set across all DBMSs**. PostgreSQL introduced `MERGE` in version 15; SQL Server and Oracle also support `MERGE`, though deletion branches, result reporting, and restrictions differ. MySQL and SQLite typically implement *upsert* using `INSERT ... ON DUPLICATE KEY UPDATE` or `INSERT ... ON CONFLICT`, **not the same standard `MERGE` command**.

This lesson focuses on **MERGE branches and cross-dialect differences**, progressing from simple scenarios to critical pitfalls like multiple source rows matching one target row, `NULL` keys, rows absent from source, and cascading deletes. Primary hands-on examples use **PostgreSQL**, paired with equivalent patterns for **SQL Server, Oracle, MySQL, and SQLite**.

> **Scope:** Data-modifying SQL snippets should only run on practice databases or authorized environments. Every modifying example can alter or delete rows; preview data and use appropriate transactions before executing.

## 1. What Problem Does MERGE Solve?

Imagine the current inventory table holds product `A` with quantity 5. A new file sends quantity 8 for product `A` alongside a non-existent product `F`. The application needs to:

```text
New source                    Current inventory table
---------                     -----------------------
A: 8                          A: 5
F: 6                          B: 12
                              C: 4

Match on SKU:
A already exists  -> UPDATE A to 8
F does not exist  -> INSERT F with quantity 6
```

If there is also a `REMOVE` event for product `C`, the workflow may need to delete `C` or mark it inactive. Putting those rules inside a single `MERGE` command lets readers clearly see both the **matching condition** and the **action for each row category**.

### 1.1. Three Matching Situations to Distinguish

Conceptually, DBMSs classify rows as follows:

| Situation | Interpretation | Common Actions |
|---|---|---|
| `MATCHED` | A source row matched a target row via the `ON` condition | `UPDATE`, `DELETE`, ignore |
| `NOT MATCHED` or `NOT MATCHED BY TARGET` | A **source** row found no matching target row | `INSERT`, ignore |
| `NOT MATCHED BY SOURCE` | A **target** row does not appear in the source set | `UPDATE` to inactive or `DELETE`, when DBMS/version supports it |

The two "not matched" situations are **opposite directions**:

```text
In source, not in target  -> NOT MATCHED BY TARGET -> can INSERT
In target, not in source  -> NOT MATCHED BY SOURCE -> can deactivate/DELETE
```

In particular, **absent from source** does not automatically mean "deleted". If source data is merely **daily incremental changes**, an absent product may simply be **unchanged**. Only use a `NOT MATCHED BY SOURCE` branch to delete/deactivate when the source is truly a **complete snapshot of the synced scope**.

### 1.2. Conceptual Structure of MERGE

Generally:

```sql
MERGE INTO target_table AS t
USING source_data AS s
ON (t.business_key = s.business_key)

WHEN MATCHED AND some_condition THEN
    UPDATE SET ...

WHEN NOT MATCHED AND another_condition THEN
    INSERT (...) VALUES (...);
```

Where:

- `MERGE INTO` names the **target table** allowed to be modified.
- `USING` provides the **source data**: a table, query, temporary table, or suitable rowset.
- `ON` determines **how source and target match**, usually the business key.
- `WHEN` clauses branch by match status and extra predicates.
- `UPDATE`, `INSERT`, `DELETE`, `DO NOTHING`, or omission syntax vary by **dialect and version**.

Do not treat the skeleton above as verbatim SQL runnable on every DBMS. For example, SQL Server commonly writes `WHEN NOT MATCHED BY TARGET`, Oracle attaches `DELETE WHERE` to the `UPDATE` branch, and PostgreSQL provides `DO NOTHING` in supported branches.

## 2. Sample Data: Inventory Table and Update Feed

To predict every branch's outcome, we build a small dataset deliberately containing products to update, insert, delete, skip, and products **absent from the source**.

### 2.1. Creating the PostgreSQL Tables

```sql
CREATE TABLE inventory_demo (
    sku TEXT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    status TEXT NOT NULL CHECK (status IN ('ACTIVE', 'INACTIVE'))
);

CREATE TABLE stock_feed_demo (
    feed_id INTEGER PRIMARY KEY,
    sku TEXT NOT NULL,
    operation TEXT NOT NULL
        CHECK (operation IN ('UPSERT', 'REMOVE', 'SKIP')),
    quantity INTEGER NOT NULL CHECK (quantity >= 0),
    received_at TIMESTAMP NOT NULL
);
```

**Two keys to understand:**

- `inventory_demo.sku` is the **primary key** of the target table. Two target rows cannot share a `sku`.
- `stock_feed_demo.feed_id` identifies only the **ingested feed row**. `sku` in the feed table **is intentionally not constrained unique**, so we can examine scenarios where the source contains multiple events for the same product. In the initial dataset below, each `sku` appears once.

### 2.2. Loading the Initial Target Table

```sql
INSERT INTO inventory_demo (sku, quantity, status)
VALUES
    ('A',  5, 'ACTIVE'),
    ('B', 12, 'ACTIVE'),
    ('C',  4, 'ACTIVE'),
    ('D',  9, 'ACTIVE'),
    ('E',  0, 'INACTIVE'),
    ('H',  3, 'ACTIVE');
```

| sku | quantity | status | Meaning |
|---|---:|---|---|
| A | 5 | ACTIVE | Incoming source will change it to 8 |
| B | 12 | ACTIVE | Incoming source matches current data |
| C | 4 | ACTIVE | Source requests REMOVE |
| D | 9 | ACTIVE | Source requests SKIP |
| E | 0 | INACTIVE | Absent from source |
| H | 3 | ACTIVE | Absent from source |

Before syncing, the target table has **6 rows**.

### 2.3. Loading the Source Data

```sql
INSERT INTO stock_feed_demo
    (feed_id, sku, operation, quantity, received_at)
VALUES
    (1, 'A', 'UPSERT',  8, TIMESTAMP '2025-09-01 08:00:00'),
    (2, 'B', 'UPSERT', 12, TIMESTAMP '2025-09-01 08:01:00'),
    (3, 'C', 'REMOVE',  0, TIMESTAMP '2025-09-01 08:02:00'),
    (4, 'D', 'SKIP',    9, TIMESTAMP '2025-09-01 08:03:00'),
    (5, 'F', 'UPSERT',  6, TIMESTAMP '2025-09-01 08:04:00'),
    (6, 'G', 'UPSERT',  2, TIMESTAMP '2025-09-01 08:05:00');
```

| feed_id | sku | operation | quantity | Scenario |
|---:|---|---|---:|---|
| 1 | A | UPSERT | 8 | A exists, needs update |
| 2 | B | UPSERT | 12 | B exists, unchanged |
| 3 | C | REMOVE | 0 | C exists, needs deletion |
| 4 | D | SKIP | 9 | D exists, skip |
| 5 | F | UPSERT | 6 | F absent, needs insert |
| 6 | G | UPSERT | 2 | G absent, needs insert |

The `operation` values carry the **lesson's business meaning**:

- `UPSERT`: update if present; insert if absent.
- `REMOVE`: delete product if present; create nothing if absent.
- `SKIP`: do nothing.

**This is an event-based delta feed, not a full inventory snapshot.** Thus, the absence of `E` and `H` in the source **is not grounds to delete or deactivate** those two products.

## 3. Before MERGE: Previewing the Source–Target Relationship

A `MERGE` mutates data; start with a read-only `SELECT` to preview the expected branch for each source row.

```sql
SELECT
    s.feed_id,
    s.sku,
    s.operation,
    s.quantity AS source_qty,
    t.quantity AS target_qty,
    t.status AS target_status,
    CASE
        WHEN t.sku IS NULL AND s.operation = 'UPSERT'
            THEN 'INSERT'
        WHEN t.sku IS NULL
            THEN 'NO ACTION - SOURCE ONLY'
        WHEN s.operation = 'REMOVE'
            THEN 'DELETE'
        WHEN s.operation = 'UPSERT'
             AND (
                 t.quantity IS DISTINCT FROM s.quantity
                 OR t.status IS DISTINCT FROM 'ACTIVE'
             )
            THEN 'UPDATE'
        ELSE 'NO ACTION - MATCHED'
    END AS expected_action
FROM stock_feed_demo AS s
LEFT JOIN inventory_demo AS t
    ON t.sku = s.sku
ORDER BY s.feed_id;
```

Result:

| sku | source_qty | target_qty | expected_action |
|---|---:|---:|---|
| A | 8 | 5 | UPDATE |
| B | 12 | 12 | NO ACTION - MATCHED |
| C | 0 | 4 | DELETE |
| D | 9 | 9 | NO ACTION - MATCHED |
| F | 6 | `NULL` | INSERT |
| G | 2 | `NULL` | INSERT |

The `LEFT JOIN` starts from the **source**, exposing `F` and `G` not yet in the target. Using `t.sku IS NULL` to detect non-matches is valid on this sample table because `sku` is a **non-NULL primary key**. Avoid testing a nullable target column like `status` to infer "row not found".

This preview query only describes **expected actions based on data at read time**. Data can change before `MERGE` runs in concurrent environments; always verify post-DML results.

### 3.1. Inspecting Target-Only Rows

```sql
SELECT t.sku, t.quantity, t.status
FROM inventory_demo AS t
WHERE NOT EXISTS (
    SELECT 1
    FROM stock_feed_demo AS s
    WHERE s.sku = t.sku
)
ORDER BY t.sku;
```

Result: **E and H**.

These are **NOT MATCHED BY SOURCE** rows, yet in a delta feed scenario we **have no basis to infer they were dropped from the source catalog**. Only when the source is verified as a full snapshot with a confirmed scope do absent rows become candidates for soft/hard deletion.

## 4. PostgreSQL 15+: Multi-Branch MERGE

PostgreSQL supports `MERGE` starting in **version 15**. On PostgreSQL 15 and versions supporting these branches, we can write:

```sql
BEGIN;

MERGE INTO inventory_demo AS t
USING stock_feed_demo AS s
ON t.sku = s.sku

WHEN MATCHED AND s.operation = 'REMOVE' THEN
    DELETE

WHEN MATCHED
     AND s.operation = 'UPSERT'
     AND (
         t.quantity IS DISTINCT FROM s.quantity
         OR t.status IS DISTINCT FROM 'ACTIVE'
     ) THEN
    UPDATE
    SET quantity = s.quantity,
        status = 'ACTIVE'

WHEN MATCHED THEN
    DO NOTHING

WHEN NOT MATCHED AND s.operation = 'UPSERT' THEN
    INSERT (sku, quantity, status)
    VALUES (s.sku, s.quantity, 'ACTIVE')

WHEN NOT MATCHED THEN
    DO NOTHING;

SELECT sku, quantity, status
FROM inventory_demo
ORDER BY sku;

ROLLBACK;
```

This is **a single MERGE statement**, even with multiple `WHEN` branches. `BEGIN`/`ROLLBACK` wraps it in a test transaction. Running the middle part on the initial dataset produces the following post-`MERGE`, pre-`ROLLBACK` state:

| sku | quantity | status | Interpretation |
|---|---:|---|---|
| A | 8 | ACTIVE | Updated from 5 to 8 |
| B | 12 | ACTIVE | Unchanged since data matches |
| D | 9 | ACTIVE | Unchanged due to SKIP |
| E | 0 | INACTIVE | Unchanged because absent from feed |
| F | 6 | ACTIVE | Newly inserted |
| G | 2 | ACTIVE | Newly inserted |
| H | 3 | ACTIVE | Unchanged because absent from feed |

From **6 target rows** to **7 rows**: A updated, C deleted, F and G inserted, while B, D, E, and H remain unchanged.

In the initial scenario, operations **directly modifying target rows** consist of:

- **1 UPDATE**: A.
- **1 DELETE**: C.
- **2 INSERTs**: F and G.
- Total **4 rows directly modified**.
- **No-op**: B and D via `DO NOTHING`; E and H because they had no source row and no `NOT MATCHED BY SOURCE` branch was used.

These counts reflect the sample dataset. Across engines and versions, reported affected row counts may differ; never extrapolate one example's number as a universal rule for all `MERGE` statements.

### 4.1. MATCHED + DELETE Branch

```sql
WHEN MATCHED AND s.operation = 'REMOVE' THEN
    DELETE
```

If the source requests `REMOVE` and `sku` already exists in the target, PostgreSQL deletes the **matching target row**. For source `C`, this deletes `inventory_demo('C', 4, 'ACTIVE')`.

If a `REMOVE` request finds no matching target row, it does not enter `MATCHED`. With these branches, it hits `WHEN NOT MATCHED THEN DO NOTHING`, creating no extra work.

**Watch out:** some dialects, especially traditional Oracle versions, **do not write a standalone `WHEN MATCHED THEN DELETE` branch like PostgreSQL**. You must use that engine's specific deletion syntax.

### 4.2. MATCHED + UPDATE Branch

```sql
WHEN MATCHED
     AND s.operation = 'UPSERT'
     AND (
         t.quantity IS DISTINCT FROM s.quantity
         OR t.status IS DISTINCT FROM 'ACTIVE'
     ) THEN
    UPDATE
    SET quantity = s.quantity,
        status = 'ACTIVE'
```

This branch updates only products that:

1. **Already exist in the target table**.
2. Arrive with `operation = 'UPSERT'`.
3. Have a quantity or status **genuinely different** from the desired state.

Product `A` has `quantity = 5` in target and `8` in source, so it updates. Product `B` already has `quantity = 12` and `status = 'ACTIVE'`, matching source, so **no UPDATE is needed**.

Skipping unchanged updates matters because even an identical-value update can fire triggers, generate logs, create new row versions, or increase write load depending on DBMS. In PostgreSQL, `IS DISTINCT FROM` is a **null-safe** comparison, valuable for nullable columns; here `quantity` and `status` are `NOT NULL`, yet the idiom still clarifies intent.

### 4.3. MATCHED + DO NOTHING Branch

```sql
WHEN MATCHED THEN
    DO NOTHING
```

This is the **catch-all branch for matched rows that did not satisfy the two earlier branches**:

- `B`: `UPSERT` with unchanged quantity and status.
- `D`: `SKIP` per feed instruction.

In PostgreSQL, `DO NOTHING` explicitly states the row stays unchanged. In SQL Server and some other DBMSs, you simply **omit** the no-op branch, as there is no equivalent `DO NOTHING` syntax in `MERGE`.

### 4.4. NOT MATCHED + INSERT Branch

```sql
WHEN NOT MATCHED AND s.operation = 'UPSERT' THEN
    INSERT (sku, quantity, status)
    VALUES (s.sku, s.quantity, 'ACTIVE')
```

Products `F` and `G` exist in source but **not yet in target**, becoming new rows. Unmatched source rows with `operation = 'REMOVE'` or `'SKIP'` are **not** inserted thanks to `s.operation = 'UPSERT'`.

### 4.5. Ordering of WHEN Branches Matters

For a candidate row, the engine chooses an action based on match status and the **first qualifying branch** per statement rules. Thus, **specific** branches must precede **general** branches.

For instance, this ordering breaks business intent:

```sql
-- DO NOT use in the stated problem:
WHEN MATCHED THEN
    UPDATE SET quantity = s.quantity

WHEN MATCHED AND s.operation = 'REMOVE' THEN
    DELETE
```

The unconditional `WHEN MATCHED` branch grabs **every matched row** before `REMOVE` ever gets a chance; some DBMSs even reject unreachable conditions as invalid. Always put conditional `REMOVE` and `UPSERT` branches **before** catch-all branches.

**A candidate row does not step sequentially through DELETE then UPDATE then INSERT.** MERGE is **branch selection**, not imperative sequential execution of every `WHEN` clause.

## 5. ON Must Define Identity, Not Mix in Action Rules

The `ON` condition should express the question: **"Which target row corresponds to this source row?"**

In the inventory table:

```sql
ON t.sku = s.sku
```

`sku` is the target's primary key and the feed's business key. We do **not** put `status` or `quantity` into the criteria defining the same product.

### 5.1. A Bad ON Predicate Turns an UPDATE Into an INSERT

Flawed idea:

```sql
-- Do not use as product identity predicate:
ON t.sku = s.sku
   AND t.status = 'ACTIVE'
```

If product `E` is currently `INACTIVE` and the source sends `UPSERT` for `E`, that condition treats the two rows as **unmatched** merely because target status is not `ACTIVE`. The `INSERT` branch then tries to insert another `E`, hitting a `PRIMARY KEY` error.

To **reactivate inactive rows**, keep pure identity in `ON`:

```sql
ON t.sku = s.sku
```

and place status logic inside `WHEN MATCHED AND ... THEN UPDATE`.

### 5.2. Multi-Column Key Cases

Not every table has a single globally unique `sku`. A per-warehouse inventory table may use a **composite key**:

```sql
PRIMARY KEY (warehouse_id, sku)
```

Then the match predicate must use **both columns**:

```sql
ON t.warehouse_id = s.warehouse_id
AND t.sku = s.sku
```

Matching on `sku` alone mixes data across warehouses, lets one source row match multiple target rows, and produces wrong results or errors.

### 5.3. NULL Keys Are Different from Unmatched Rows

In SQL, `NULL = NULL` returns `UNKNOWN`, not `TRUE`. If a business key allows `NULL`, two rows missing keys fail to match with `=`; this can cause duplicate insertion errors or unexpected outcomes.

In the sample tables, `inventory_demo.sku` is `PRIMARY KEY` and `stock_feed_demo.sku` is `NOT NULL`, so this case cannot arise.

In production systems, prefer:

- Business keys that are **populated, normalized, and unique**.
- Proper `UNIQUE`/`PRIMARY KEY` constraints on the target table.
- Validating or quarantining **keyless** source rows before MERGE.
- If matching `NULL` as a value is genuinely required, design DBMS-appropriate **null-safe comparisons** and verify uniqueness impact rather than blindly swapping `=`.

## 6. Duplicate Keys in Source: MERGE's Most Critical Trap

In `stock_feed_demo`, `feed_id` is unique, yet `sku` has no `UNIQUE` constraint. A large feed can contain multiple records for the same SKU due to retries, multiple updates, or ingest bugs.

Suppose two source rows arrive:

```text
feed_id  sku  operation  quantity
1        A    UPSERT        8
7        A    UPSERT        9
```

Both match **one target row `A`**. On DBMSs like PostgreSQL and SQL Server, having a single `MERGE` attempt to update/delete the same target row multiple times raises a **cardinality error or equivalent**, instead of arbitrarily picking one source row.

If two source rows both carry `F` when `F` is absent from target, both can attempt to `INSERT` the same key and hit a **unique constraint violation**.

### 6.1. Checking Source Keys Before MERGE

```sql
SELECT
    sku,
    COUNT(*) AS source_rows
FROM stock_feed_demo
GROUP BY sku
HAVING COUNT(*) > 1
ORDER BY source_rows DESC, sku;
```

On the initial dataset, the output is **empty** since each SKU appears once.

If rows are returned, clarify the **true business rule**:

- Is one record a **retransmission** of identical data whose duplicate should be dropped?
- Does a SKU have **multiple updates over time** where the latest event wins?
- Are rows **incremental deltas** to sum rather than absolute snapshots?
- Is there both a `REMOVE` and an `UPSERT` for the same SKU; which event order wins?

**Not every duplicate key case is solved by `DISTINCT`.** `DISTINCT` only collapses rows identical across all selected columns; it cannot resolve a conflict between quantities 8 and 9.

### 6.2. Selecting One Source Version Deterministically

Suppose the data contract says: **keep the most recently received record per SKU; on timestamp ties, pick the larger `feed_id`**. PostgreSQL can normalize the source:

```sql
WITH ranked_feed AS (
    SELECT
        f.*,
        ROW_NUMBER() OVER (
            PARTITION BY f.sku
            ORDER BY f.received_at DESC, f.feed_id DESC
        ) AS rn
    FROM stock_feed_demo AS f
)
SELECT
    feed_id,
    sku,
    operation,
    quantity,
    received_at
FROM ranked_feed
WHERE rn = 1
ORDER BY sku;
```

`feed_id` is a unique surrogate key, providing a **deterministic tie-breaker** when timestamps match. This CTE emits at most **one source row per SKU**.

Using it as the source for MERGE:

```sql
MERGE INTO inventory_demo AS t
USING (
    SELECT sku, operation, quantity
    FROM (
        SELECT
            f.*,
            ROW_NUMBER() OVER (
                PARTITION BY sku
                ORDER BY received_at DESC, feed_id DESC
            ) AS rn
        FROM stock_feed_demo AS f
    ) AS ranked
    WHERE rn = 1
) AS s
ON t.sku = s.sku
WHEN MATCHED AND s.operation = 'REMOVE' THEN
    DELETE
WHEN MATCHED
     AND s.operation = 'UPSERT'
     AND (
         t.quantity IS DISTINCT FROM s.quantity
         OR t.status IS DISTINCT FROM 'ACTIVE'
     ) THEN
    UPDATE SET quantity = s.quantity,
               status = 'ACTIVE'
WHEN NOT MATCHED AND s.operation = 'UPSERT' THEN
    INSERT (sku, quantity, status)
    VALUES (s.sku, s.quantity, 'ACTIVE');
```

This command **mutates data** if executed directly. When practicing, wrap in `BEGIN ... ROLLBACK`. With non-duplicate sources like the sample data, the business outcome matches section 4.

**Prerequisite:** picking the latest `received_at` is only valid if the source guarantees receipt time reflects reliable event order. If the feed carries an **event_version**, per-SKU sequence, or effective timestamp, use that business criterion. A late-arriving old event can make "latest by receipt time" the **wrong version**.

### 6.3. Quantity Deltas vs. Quantity State

If `quantity = 8` means "current stock is 8", the update branch must **assign**:

```sql
SET quantity = s.quantity
```

If `quantity = 8` means "increase by 8 units", you may need:

```sql
SET quantity = t.quantity + s.quantity
```

These are two different meanings. For **accumulative events**, picking only the latest record **drops earlier valid changes**. You must design replay protection, event ordering, and concurrency correctness.

## 7. Incremental Sync vs. Full Snapshot Sync

Two common ingestion models:

| Property | **Incremental feed** | **Full snapshot** |
|---|---|---|
| Source content | Only changed records/events | All active records within a scope |
| Target row absent from source | Usually **kept as is** | Potentially removed from source |
| `NOT MATCHED BY SOURCE` branch | Usually **not used** to delete | Can mark inactive or delete after verification |
| Prerequisites | Event deduplication, ordering, idempotency | Verified complete snapshot and exact scope |
| Risk | Missed events, replayed events | Accidental deletion on incomplete snapshot |

The practice dataset in section 2 is an **incremental feed**. Hence the PostgreSQL `MERGE` in section 4 **does not** touch E or H, even though they are absent from the source.

### 7.1. Why Deleting on "Absent from Source" Is Dangerous

Suppose the source sends only SKUs for warehouse 1, while the target table holds both warehouse 1 and warehouse 2. Writing "delete target rows absent from source" across the **entire target** wipes out every product in warehouse 2.

Similarly, if an ingestion pipeline fails mid-load and stages only half the records, an absence-based delete **wipes out half of valid live data**.

Before enabling that branch, you must:

1. Confirm it is a **full snapshot** and finished loading completely.
2. Define the **snapshot scope** (business unit, warehouse, region, effective date).
3. Audit source row counts, distinct keys, and expected affected target rows.
4. Choose **soft delete** vs. **hard delete** per policy.
5. Enforce transactions, auditing, blast-radius guards, and recovery plans.

### 7.2. Soft Delete Is Usually Safer Than Hard Delete

When a product drops out of a fresh snapshot, an action like:

```sql
SET status = 'INACTIVE'
```

is often preferable to `DELETE` because it preserves records for historical orders, analytics, or recovery after sync errors. When hard deletion is required, account for foreign keys, retention rules, and downstream systems.

## 8. SQL Server: MATCHED, NOT MATCHED BY TARGET, NOT MATCHED BY SOURCE

SQL Server supports `MERGE` with branches distinguishing **source-only** and **target-only** rows. The example below includes a **full-snapshot branch** for illustration; it does **not** match our lesson's incremental intent if run directly on a delta feed.

Assuming equivalent tables exist in schema `dbo`:

```sql
-- SQL Server: use WHEN NOT MATCHED BY SOURCE only when
-- source data is a full snapshot of the synced scope.
MERGE INTO dbo.inventory_demo AS t
USING dbo.stock_feed_demo AS s
    ON t.sku = s.sku

WHEN MATCHED AND s.operation = 'REMOVE' THEN
    DELETE

WHEN MATCHED
     AND s.operation = 'UPSERT'
     AND (
         t.quantity <> s.quantity
         OR t.status <> 'ACTIVE'
     ) THEN
    UPDATE
    SET quantity = s.quantity,
        status = 'ACTIVE'

WHEN NOT MATCHED BY TARGET
     AND s.operation = 'UPSERT' THEN
    INSERT (sku, quantity, status)
    VALUES (s.sku, s.quantity, 'ACTIVE')

WHEN NOT MATCHED BY SOURCE
     AND t.status = 'ACTIVE' THEN
    UPDATE
    SET status = 'INACTIVE'

OUTPUT
    $action AS merge_action,
    deleted.sku AS old_sku,
    inserted.sku AS new_sku,
    deleted.quantity AS old_qty,
    inserted.quantity AS new_qty;
```

**Mandatory SQL Server requirement:** a `MERGE` statement must end with a **semicolon** as shown above.

### 8.1. Comparison with the PostgreSQL Example

In SQL Server:

- `WHEN MATCHED ... DELETE`: deletes C.
- `WHEN MATCHED ... UPDATE`: updates A.
- No `DO NOTHING` branch written: B and D match no mutating branch and remain untouched.
- `WHEN NOT MATCHED BY TARGET ... INSERT`: inserts F and G.
- `WHEN NOT MATCHED BY SOURCE AND t.status = 'ACTIVE' THEN UPDATE`: marks **H** as `INACTIVE` because H is absent from source; E was already inactive so it stays unchanged.

Result: **5 rows directly modified** if applying this target-only branch to the initial state: 1 UPDATE A, 1 DELETE C, 2 INSERTs F/G, and 1 UPDATE H. Final target row count is still **7**, yet `H.status` has become `INACTIVE`.

This difference occurs **not because SQL Server unilaterally deletes H**, but because **the author added `NOT MATCHED BY SOURCE`**. On this lesson's incremental feed, **omit that branch** to leave H intact.

### 8.2. OUTPUT $action Helps Inspect Executed Branches

`OUTPUT` returns details for every modified row:

| `$action` Value | Meaning |
|---|---|
| `INSERT` | Inserted a new row |
| `UPDATE` | Updated a target row |
| `DELETE` | Deleted a target row |

The virtual tables `inserted` and `deleted` expose post-change and pre-change images via `OUTPUT`. Not every action populates both sides:

- `INSERT` populates `inserted`; `deleted` has no prior row.
- `DELETE` populates `deleted`; `inserted` has no new row.
- `UPDATE` populates both before and after images.

To report "how many inserted, updated, deleted", the application can collect and group `OUTPUT` rows by `$action`. Unmodified rows **produce no DML action to report**.

SQL Server also provides `@@ROWCOUNT` for the affected row count of the just-executed command. Capture it immediately afterward before any subsequent SQL statement resets it.

### 8.3. MATCHED Branch Limits in SQL Server

SQL Server imposes syntactic limits on the number of `WHEN MATCHED` clauses and combinable action types. A common pattern is:

```sql
WHEN MATCHED AND s.operation = 'REMOVE' THEN DELETE
WHEN MATCHED AND s.operation = 'UPSERT' THEN UPDATE SET ...
```

Never stack multiple `WHEN MATCHED` clauses of the same action type expecting sequential execution. Consult docs for your **exact SQL Server version** and craft mutually exclusive conditions so each row qualifies for **one intended action**.

### 8.4. SQL Server-Specific Operational Caveats

SQL Server's `MERGE` comes with documented caveats regarding **concurrency, locking, triggers, execution plans, and version-specific behavior**. For straightforward workflows, many teams prefer **separate `UPDATE` and `INSERT` statements** over a complex `MERGE` for simpler observability, tuning, and testing.

Never assume `MERGE` alone prevents race conditions when two sessions insert the same key simultaneously. You still need unique constraints, transactions, and proper locking/isolation strategies. In SQL Server you may encounter `HOLDLOCK` or similar locking patterns, which must be evaluated for concurrency impact rather than sprinkled blindly onto every query.

## 9. Oracle Database: MERGE with UPDATE, INSERT, and DELETE WHERE

Oracle Database has supported `MERGE` for a long time, yet **deletion in traditional Oracle MERGE works differently from PostgreSQL and SQL Server**.

In traditional Oracle versions, deleting a target row inside `MERGE` uses a **`DELETE WHERE` clause attached inside `WHEN MATCHED THEN UPDATE`**, rather than an independent `WHEN MATCHED THEN DELETE` branch like PostgreSQL.

### 9.1. Intent-Equivalent Oracle Example

Assuming equivalent `inventory_demo` and `stock_feed_demo` tables in Oracle:

```sql
-- Oracle Database: illustrating traditional MERGE syntax.
MERGE INTO inventory_demo t
USING stock_feed_demo s
ON (t.sku = s.sku)

WHEN MATCHED THEN
    UPDATE SET
        t.quantity = CASE
            WHEN s.operation = 'UPSERT' THEN s.quantity
            ELSE t.quantity
        END,
        t.status = CASE
            WHEN s.operation = 'UPSERT' THEN 'ACTIVE'
            ELSE t.status
        END
    WHERE
        s.operation = 'REMOVE'
        OR (
            s.operation = 'UPSERT'
            AND (
                t.quantity <> s.quantity
                OR t.status <> 'ACTIVE'
            )
        )
    DELETE WHERE s.operation = 'REMOVE'

WHEN NOT MATCHED THEN
    INSERT (sku, quantity, status)
    VALUES (s.sku, s.quantity, 'ACTIVE')
    WHERE s.operation = 'UPSERT';
```

Walkthrough:

- Row **A** satisfies `UPSERT` with differing quantity → updated.
- Row **B** has identical quantity/status → skipped by `UPDATE WHERE`.
- Row **C** has `operation = 'REMOVE'` → enters update branch and matches **`DELETE WHERE`**, so it is deleted.
- Row **D** has `SKIP` → fails update predicate.
- F/G do not match target and are `UPSERT` → inserted.
- E/H are absent from source and traditional Oracle has no standalone target-only branch → preserved.

### 9.2. Two Special Behaviors of Oracle's DELETE WHERE

**First:** `DELETE WHERE` applies only to target rows that were **updated by MERGE's `UPDATE` clause**. It is not a standalone table-wide `DELETE`.

**Second:** `DELETE WHERE` evaluates against the **post-update values** of target columns when referencing target columns. In our example, `DELETE WHERE s.operation = 'REMOVE'` inspects the source event type, keeping the intent easy to follow.

This explains why Oracle attaches `UPDATE SET ... WHERE ... DELETE WHERE ...` rather than offering `DELETE` as a peer branch beside `UPDATE`.

### 9.3. Cannot Update Columns Referenced in ON in Oracle

Oracle enforces an important restriction: **you cannot update a target column referenced in the `ON` condition of `MERGE`** in traditional syntax. For example:

```sql
ON (t.sku = s.sku)
```

uses `t.sku` for matching; you cannot do `UPDATE SET t.sku = ...` inside that same MERGE. When a business key must change, design a dedicated key-migration process checking foreign keys and uniqueness rules.

### 9.4. Oracle and Unmatched Conditions

In Oracle, the insert branch is typically written:

```sql
WHEN NOT MATCHED THEN
    INSERT (sku, quantity, status)
    VALUES (s.sku, s.quantity, 'ACTIVE')
    WHERE s.operation = 'UPSERT'
```

Unlike PostgreSQL's style:

```sql
WHEN NOT MATCHED AND s.operation = 'UPSERT' THEN
    INSERT (...)
    VALUES (...)
```

Both achieve the same goal with **different predicate placement**. Never copy `WHEN NOT MATCHED AND ...` verbatim between Oracle and PostgreSQL without checking version syntax.

When implementing "mark target-only rows inactive", traditional Oracle setups typically run a **separate `UPDATE ... WHERE NOT EXISTS (...)` statement** inside the transaction. Do not assume every Oracle version offers SQL Server's `WHEN NOT MATCHED BY SOURCE`.

## 10. PostgreSQL: MERGE vs. INSERT ... ON CONFLICT

In PostgreSQL, a very common pattern for **insert if absent, update if present** is:

```sql
INSERT INTO inventory_demo (sku, quantity, status)
VALUES ('A', 8, 'ACTIVE')
ON CONFLICT (sku) DO UPDATE
SET quantity = EXCLUDED.quantity,
    status = EXCLUDED.status;
```

`EXCLUDED` is the special name for the **proposed row** that encountered a key conflict. `ON CONFLICT (sku)` relies on a matching unique constraint/primary key on the target table.

### 10.1. When Is ON CONFLICT Simpler Than MERGE?

If business logic has only two actions:

```text
Key absent  -> INSERT
Key present -> UPDATE
```

then `INSERT ... ON CONFLICT DO UPDATE` is usually the cleanest fit. It provides upsert semantics bound directly to a unique constraint. PostgreSQL documents `ON CONFLICT DO UPDATE` with specific guarantees for **insert-or-update** outcomes under concurrency that should not be conflated with `MERGE`.

Conversely, when you need multiple branches like `REMOVE`, `SKIP`, conditional updates, and source/target classification, `MERGE` keeps all rules centralized and readable.

### 10.2. ON CONFLICT for the Feed's UPSERT Subset

```sql
BEGIN;

INSERT INTO inventory_demo (sku, quantity, status)
SELECT
    s.sku,
    s.quantity,
    'ACTIVE'
FROM stock_feed_demo AS s
WHERE s.operation = 'UPSERT'
ON CONFLICT (sku) DO UPDATE
SET quantity = EXCLUDED.quantity,
    status = EXCLUDED.status
WHERE inventory_demo.quantity IS DISTINCT FROM EXCLUDED.quantity
   OR inventory_demo.status IS DISTINCT FROM EXCLUDED.status;

SELECT sku, quantity, status
FROM inventory_demo
ORDER BY sku;

ROLLBACK;
```

This statement handles:

- A: updated.
- B: identical data, so update skipped by `WHERE`.
- F/G: inserted.
- **C: not deleted**, because `REMOVE` rows were filtered out of `SELECT`.

This highlights a crucial distinction: `ON CONFLICT` resolves **key collisions during insertion**, and does not natively provide `MERGE`'s `DELETE` or **NOT MATCHED BY SOURCE** branches.

To delete C, either run a separate statement or use `MERGE`.

### 10.3. MERGE Is Not Always Equivalent to Atomic Key Upsert

When two concurrent sessions both see a key as "absent", `MERGE` can hit a **unique constraint violation** while attempting to insert, depending on DBMS, predicates, and locking strategy. Never assume that merely because `MERGE` is a single statement, every race condition is automatically solved.

In PostgreSQL, `INSERT ... ON CONFLICT DO UPDATE` is the dedicated unique-key upsert primitive; `MERGE` is a **multi-branch matching and action statement**. Pick the right tool for the job while keeping database uniqueness constraints in place.

## 11. MySQL: No Standard MERGE, Use ON DUPLICATE KEY UPDATE

In MySQL, the standard insert-or-update pattern is:

```sql
-- MySQL: if sku already exists per PRIMARY KEY/UNIQUE,
-- update quantity and status.
INSERT INTO inventory_demo (sku, quantity, status)
VALUES ('A', 8, 'ACTIVE')
ON DUPLICATE KEY UPDATE
    quantity = 8,
    status = 'ACTIVE';
```

If `A` does not exist, MySQL inserts it. If `A` collides on a key, MySQL runs the update branch.

### 11.1. Differences from MERGE

| Feature | Multi-Branch `MERGE` | MySQL `ON DUPLICATE KEY UPDATE` |
|---|---|---|
| Match detection | Author-specified `ON` condition | `PRIMARY KEY`/`UNIQUE` collision |
| INSERT when absent | Yes | Yes |
| UPDATE when present | Yes, with branch predicates | Yes on key collision |
| DELETE on REMOVE event | Yes in supporting MERGEs | Not part of this upsert pattern |
| NOT MATCHED BY SOURCE | Available on some DBMSs | No direct equivalent branch |
| Per-branch output | DBMS-dependent, e.g., `OUTPUT $action` | Affected row counts follow specific rules |

**Watch out for multiple unique keys:** if a table has multiple `UNIQUE` constraints/indexes, `ON DUPLICATE KEY UPDATE` can trigger on **any qualifying unique collision**, not strictly a single `ON t.sku = s.sku` match as in MERGE. Inspect all constraints before using it.

### 11.2. Referencing Inserted Values

Many older examples write:

```sql
-- Historical MySQL syntax; check version documentation:
INSERT INTO inventory_demo (sku, quantity, status)
VALUES ('A', 8, 'ACTIVE')
ON DUPLICATE KEY UPDATE
    quantity = VALUES(quantity),
    status = VALUES(status);
```

In modern MySQL releases, `VALUES(col)` in this position has updated recommendations/deprecation warnings. For new applications, verify the **row alias** syntax for your exact version instead of blindly copying legacy snippets. For simple single-row statements, passing parameters in both `INSERT` and `UPDATE` also keeps intent clear.

### 11.3. Affected Row Counts Do Not Always Equal Processed Key Counts

MySQL counts affected rows differently during `INSERT ... ON DUPLICATE KEY UPDATE`:

- Newly inserted row.
- Existing row updated to a different value.
- Existing row assigned **the exact same value**.

These cases are tallied/reported differently depending on action and connection flags like `CLIENT_FOUND_ROWS`. Never deduce "`ROW_COUNT() = 2` means two products were processed" without knowing your exact MySQL and driver conventions.

**An UPSERT source with multiple rows sharing a SKU still requires normalization.** Never assume every engine automatically picks the business-wise "latest event" if conflicting rows enter one insert batch.

## 12. SQLite: INSERT ... ON CONFLICT DO UPDATE

SQLite likewise does not use `MERGE INTO ... USING ... WHEN ...` for standard upserts. Since version **3.24.0**, SQLite supports:

```sql
-- SQLite
INSERT INTO inventory_demo (sku, quantity, status)
VALUES ('A', 8, 'ACTIVE')
ON CONFLICT(sku) DO UPDATE SET
    quantity = excluded.quantity,
    status = excluded.status;
```

`excluded.quantity` is the value proposed for insertion; `inventory_demo.quantity` is the existing target value in update expressions.

### 12.1. Updating Only When Actually Different

```sql
-- SQLite
INSERT INTO inventory_demo (sku, quantity, status)
VALUES ('A', 8, 'ACTIVE')
ON CONFLICT(sku) DO UPDATE SET
    quantity = excluded.quantity,
    status = excluded.status
WHERE inventory_demo.quantity IS NOT excluded.quantity
   OR inventory_demo.status IS NOT excluded.status;
```

With the non-NULL columns in the sample dataset, this skips redundant updates. SQLite provides null-safe operators `IS`/`IS NOT`; exact syntax and behavior need not match PostgreSQL's `IS DISTINCT FROM` word-for-word.

To simply ignore conflicts:

```sql
INSERT INTO inventory_demo (sku, quantity, status)
VALUES ('A', 8, 'ACTIVE')
ON CONFLICT(sku) DO NOTHING;
```

`DO NOTHING` here belongs to **`INSERT`'s upsert clause**, **not** the `DO NOTHING` branch inside PostgreSQL's `MERGE`.

### 12.2. Do Not Confuse REPLACE with UPDATE

SQLite also offers `INSERT OR REPLACE` and the `REPLACE` conflict resolution mode. In many cases, it **deletes the existing row and inserts a new row** instead of updating in place. That impacts foreign keys, triggers, and row IDs; never treat `REPLACE` as an alternate spelling of `DO UPDATE`.

### 12.3. SQLite and RETURNING

Starting in version **3.35.0**, SQLite supports `RETURNING` on compatible DML statements. Still, that does not turn `INSERT ... ON CONFLICT` into a full `MERGE` with `MATCHED DELETE` and `NOT MATCHED BY SOURCE`. When synchronization requires deletions, use **multiple statements inside a transaction** or application-level orchestration.

## 13. Cross-Dialect Branch Comparison Table

| Scenario | PostgreSQL 15+ | SQL Server | Traditional Oracle Database | MySQL | SQLite |
|---|---|---|---|---|---|
| Source matches target → UPDATE | `WHEN MATCHED ... UPDATE` | `WHEN MATCHED ... UPDATE` | `WHEN MATCHED THEN UPDATE SET ... WHERE ...` | `ON DUPLICATE KEY UPDATE` via unique key | `ON CONFLICT(...) DO UPDATE` |
| Source absent from target → INSERT | `WHEN NOT MATCHED ... INSERT` | `WHEN NOT MATCHED BY TARGET ... INSERT` | `WHEN NOT MATCHED THEN INSERT ... WHERE ...` | Standard `INSERT` when no conflict | Standard `INSERT` when no conflict |
| Source matches, REMOVE requested | Has `WHEN MATCHED ... DELETE` | Has `WHEN MATCHED ... DELETE` | `DELETE WHERE` attached to `UPDATE` | Separate `DELETE` | Separate `DELETE` |
| No-op branch | `DO NOTHING` | Omit action branch | `UPDATE WHERE`/`INSERT WHERE` filters rows | No `DO NOTHING` equivalent; skip update via assignment logic | `DO NOTHING` inside `ON CONFLICT` |
| Target absent from source | Depends on version and supported clauses; do not assume on PG15 | `WHEN NOT MATCHED BY SOURCE` | Typically separate `UPDATE/DELETE ... NOT EXISTS` in traditional versions | Separate statement | Separate statement |
| Returning actions/changed rows | Depends on `MERGE` version and `RETURNING` support | `OUTPUT $action, inserted..., deleted...` | `RETURNING`/API mechanisms depend on statement and version | Read row counts and run verification queries | `RETURNING` on supported DML by version |
| Specifying match key | `ON` condition | `ON` condition | `ON` condition | `UNIQUE`/`PRIMARY KEY` collision | `ON CONFLICT(...)` target |

**This table summarizes common patterns and does not claim every version shares identical capabilities.** Specifically for PostgreSQL, `MERGE` arrived in 15, and features like `WHEN NOT MATCHED BY SOURCE` or `RETURNING` vary in newer releases. Always verify syntax against your **exact deployed version**.

### 13.1. Analytical Data Warehouses

Platforms like BigQuery and Snowflake also support `MERGE` for warehouse table synchronization, offering `MATCHED`, `NOT MATCHED`, and `NOT MATCHED BY SOURCE` branches with platform-specific syntax and limits.

However, warehouse workloads typically ingest batches, snapshots, partitions, and huge files. When using `MERGE` there, check:

- Whether the **source scope** is an incremental batch or a complete snapshot.
- Whether the **match key** is normalized and unique in the source.
- **Scan cost**, partition pruning, and target table size.
- Whether **multiple source matches** raise errors or yield non-deterministic outcomes under that engine's rules.
- **Rollback support, time-travel/versioning, and affected row telemetry**.

Never port a PostgreSQL `MERGE` directly to a data warehouse merely by changing schema names; evaluate ingestion semantics and operational limits too.

## 14. WHEN NOT MATCHED BY SOURCE: Only When Source Is a Complete Snapshot

Consider a **hypothetical** snapshot table holding every active SKU. If `H` disappears from the snapshot, the goal may be `H.status = 'INACTIVE'`.

A SQL Server pattern:

```sql
-- SQL Server; illustrate only when s is a COMPLETE snapshot.
MERGE INTO dbo.inventory_demo AS t
USING dbo.full_stock_snapshot AS s
    ON t.sku = s.sku

WHEN MATCHED AND (
    t.quantity <> s.quantity
    OR t.status <> 'ACTIVE'
) THEN
    UPDATE SET quantity = s.quantity,
               status = 'ACTIVE'

WHEN NOT MATCHED BY TARGET THEN
    INSERT (sku, quantity, status)
    VALUES (s.sku, s.quantity, 'ACTIVE')

WHEN NOT MATCHED BY SOURCE
     AND t.status = 'ACTIVE' THEN
    UPDATE SET status = 'INACTIVE';
```

This snippet **cannot run verbatim** on our lesson tables because `full_stock_snapshot` was not created. It illustrates a **structural pattern** requiring a complete source, not an extra practice table.

### 14.1. Scoping Soft Deletes

If the snapshot is only complete for `warehouse_id = 10`, the target table must carry `warehouse_id` and the target-only branch must restrict to **warehouse 10**:

```sql
WHEN NOT MATCHED BY SOURCE
     AND t.warehouse_id = 10
     AND t.status = 'ACTIVE' THEN
    UPDATE SET status = 'INACTIVE'
```

Simultaneously, `ON` must match both `warehouse_id` and `sku`. Never feed a warehouse-10-only source and mark SKUs across other warehouses inactive.

### 14.2. Do Not Equate NOT MATCHED BY SOURCE with "Immediate Deletion"

Even with a complete snapshot, consider:

- Was a product **temporarily hidden** due to an upstream feed glitch?
- Has the source **closed the period** or is it still loading?
- Is there a **grace period** before deactivation/deletion?
- Does the target row still have historical orders or foreign key references?
- Is there a **reactivation** rule if the product reappears later?

A `MERGE` statement expresses a technical operation; it **does not decide the right retention policy on its own**.

## 15. MERGE and Hard Deletion: Foreign Keys, Triggers, Auditing

The branch:

```sql
WHEN MATCHED AND s.operation = 'REMOVE' THEN DELETE
```

deletes a target row. If other tables hold foreign keys referencing it:

- `ON DELETE RESTRICT` or `NO ACTION` can **block the delete**.
- `ON DELETE CASCADE` can delete **child rows as well**.
- `ON DELETE SET NULL` can clear child foreign keys if nullable.
- Triggers can log audits or produce side effects.

**Row counts reported by MERGE do not necessarily equal the total rows modified across all related tables.** In SQL Server, `OUTPUT $action` reports actions on MERGE's target rows, not indirect changes caused by foreign keys or triggers.

### 15.1. Recording Event Provenance

For traceability, a production feed should also carry:

- `batch_id` or `source_file_id`.
- Unique `event_id` to handle **redelivered events**.
- `event_version` or business sequence of the update.
- `received_at` and `effective_at` if those timestamps have distinct meanings.
- Source system and processing status.

Never rely solely on MERGE's affected row count to conclude the pipeline "processed every event". Some source rows may **take no action** due to `SKIP` or matching existing values, while others may be quarantined for invalid keys.

### 15.2. Storing History Instead of Always Overwriting

`MERGE` in this lesson operates on a **current-state** model, where the target table stores only current values. In data warehouses requiring attribute change history, a **Slowly Changing Dimension Type 2 (SCD2)** model typically requires:

1. Expiring the old version's effective period.
2. Inserting a new version row.
3. Maintaining effective dates, current flags, and surrogate history keys.

A simple `UPDATE t.quantity = s.quantity` is insufficient for historical tracking. Some engines combine MERGE with auxiliary steps, requiring explicit design of **version granularity and action ordering**.

## 16. Transactions, Atomicity, and Concurrency

### 16.1. One MERGE Statement Does Not Make an Entire Pipeline Atomic

A `MERGE` statement executes as an atomic DML command per database rules. Yet a pipeline may consist of:

```text
1. Fetch feed from API
2. Write to staging table
3. Check duplicate keys
4. MERGE into live table
5. Write audit log
6. Publish notification to external system
```

Never assume all six steps roll back together merely because step 4 uses `MERGE`. Design transactions, retries, idempotency, and external side-effect handling explicitly.

### 16.2. Unique Constraints Are a Mandatory Safety Layer

Two processes can read simultaneously and attempt to insert SKU `F`. If the target table **lacks a unique key**, both can create duplicate `F` rows, corrupting inventory. With `PRIMARY KEY (sku)`, the database rejects duplicates, though the application must still **handle conflict errors and retries** per DBMS behavior.

Never rely on `MERGE ... ON t.sku = s.sku` as a substitute for `UNIQUE`/`PRIMARY KEY`. `ON` is a query predicate, not a persistent data integrity constraint.

### 16.3. Snapshot Changes Between Preview and MERGE

A workflow like:

```text
Preview SELECT -> wait -> MERGE
```

can see data change in between. Another process might update `A.quantity` from 5 to 7 before `MERGE` sets it to 8. If business rules state "latest feed overwrites prior state", that may be fine; if rules state "overwrite only when versions match", you need a version column and guard predicate.

One pattern checks whether source version exceeds target version inside `WHEN MATCHED AND ...`:

```sql
-- Illustrating business guard; requires corresponding version columns.
WHEN MATCHED AND s.source_version > t.source_version THEN
    UPDATE SET
        quantity = s.quantity,
        source_version = s.source_version
```

The sample table lacks `source_version`; this is a **design pattern**, not immediately runnable. It shows `MERGE` often needs **rules preventing stale feeds from overwriting newer data**, not just a SKU match.

### 16.4. Verifying Results Before COMMIT

In PostgreSQL, we can test:

```sql
BEGIN;

SELECT COUNT(*) AS before_rows FROM inventory_demo;
-- 6

-- Run MERGE from section 4.

SELECT COUNT(*) AS after_rows FROM inventory_demo;
-- 7, on the sample dataset

SELECT sku, quantity, status
FROM inventory_demo
ORDER BY sku;

ROLLBACK;
```

Never check only `COUNT(*) = 7`, as 7 rows could still hold wrong SKUs or wrong quantities. Verify actual **keys and states**; SQL Server offers `OUTPUT $action`, while PostgreSQL offers version-dependent return features or in-transaction verification queries.

PostgreSQL 15 does not have the exact same `MERGE ... RETURNING` support as newer versions; never copy `DELETE ... RETURNING` patterns onto `MERGE` without checking your version. If detailed per-action logging is needed on older versions, design audit tables, triggers, or separate queries.

## 17. Performance and Structuring Sources for Stable MERGE

MERGE performs matching and writes; performance depends on source row count, target indexes, `ON` predicates, actual write volume, locks, and DBMS optimizer behavior.

### 17.1. Favor Target Keys Backed by Unique Indexes

In our example:

```sql
CREATE TABLE inventory_demo (
    sku TEXT PRIMARY KEY,
    ...
);
```

`PRIMARY KEY (sku)` uniquely identifies a SKU in the target and provides an index for lookups. For large tables and composite match keys, ensure appropriate composite key/unique indexes exist.

### 17.2. Skip Updating Unchanged Rows

The predicate:

```sql
t.quantity IS DISTINCT FROM s.quantity
OR t.status IS DISTINCT FROM 'ACTIVE'
```

skips `UPDATE` for B. On tables with audit triggers, rewriting identical values still counts as an update and incurs overhead. That said, evaluating diff checks also has CPU cost; benchmark realistic datasets.

### 17.3. Normalize Source Before MERGE

Typical source preparation steps:

```text
Raw feed
   |
   v
Validate keys/types/statuses
   |
   v
Resolve duplicates and event ordering
   |
   v
One source row per MERGE key
   |
   v
MERGE into target table
```

Avoid cramming every normalization step into one unreadable `MERGE`. Use CTEs or validated staging tables to keep sources clear and reproducible.

### 17.4. Counting Source Rows vs. Counting Actions Are Different Tasks

The feed has **6 rows**, yet the baseline MERGE performs only **4 actions**:

- A updated.
- B unchanged.
- C deleted.
- D skipped.
- F/G inserted.

Feed row counts **cannot** replace action counts; conversely, action counts **do not** prove every source event was inspected. Pipelines should track metrics separately:

| Metric | Sample Value |
|---|---:|
| Feed rows | 6 |
| Distinct source SKUs | 6 |
| Expected UPDATEs | 1 |
| Expected DELETEs | 1 |
| Expected INSERTs | 2 |
| Expected skips (unchanged/SKIP) | 2 |
| Total target rows after MERGE | 7 |

When adding SQL Server's `NOT MATCHED BY SOURCE` branch, total actions can rise because **actions on target-only rows do not correspond to source rows**.

## 18. Common Mistakes

### Mistake 1 — Assuming MERGE Equals Simple UPSERT

`MERGE` can execute `UPDATE`, `INSERT`, `DELETE`, or no-op branches; `UPSERT` is typically **insert-or-update by key**. Do not assume MySQL `ON DUPLICATE KEY UPDATE` or SQLite `ON CONFLICT` matches all of `MERGE`.

### Mistake 2 — Putting Status Conditions in ON

`ON t.sku = s.sku AND t.status = 'ACTIVE'` treats an `INACTIVE` row with the same SKU as unmatched, causing INSERT to collide with the primary key. Keep pure identity in `ON`; put action rules in `WHEN`.

### Mistake 3 — Multiple Source Rows Sharing the Same Key

Two source rows with the same SKU can attempt to modify one target row twice or insert the same key twice. Validate and normalize to **one record per match key** before MERGE, or use an approach suited for accumulative events.

### Mistake 4 — Ignoring WHEN Clause Ordering

An unconditional `WHEN MATCHED` placed first captures all matched rows, starving a specific `REMOVE` branch below it. Place specific predicates before catch-all branches.

### Mistake 5 — Using NOT MATCHED BY SOURCE on an Incremental Feed

A SKU missing from **today's delta feed** does not mean it was discontinued. Use target-only branches only when the source is a verified, properly scoped full snapshot.

### Mistake 6 — Forgetting Snapshot Scope Filters

A snapshot covering only warehouse 10 paired with an unscoped target-only branch will delete/deactivate rows from other warehouses. Use composite keys and explicit scope filters.

### Mistake 7 — Believing MERGE ON Guarantees Target Uniqueness

`ON` does not replace `UNIQUE`/`PRIMARY KEY`. Concurrent writes still require uniqueness constraints and conflict handling.

### Mistake 8 — Treating Every Source Row as a Mutating Action

`B` is unchanged and `D` is SKIP. A 6-row feed does not mean MERGE must report 6 modified rows. Track **actual actions** separately from source size.

### Mistake 9 — Assigning Identical Values While Assuming No UPDATE Occurred

An unconditional `UPDATE SET quantity = s.quantity` still executes an UPDATE even when values match. To skip identical updates, add diff predicates and account for `NULL` semantics.

### Mistake 10 — Copying PostgreSQL's WHEN MATCHED THEN DELETE to Oracle

Traditional Oracle uses `DELETE WHERE` attached to `WHEN MATCHED THEN UPDATE`. The two syntaxes cannot be swapped verbatim.

### Mistake 11 — Forgetting the Trailing Semicolon in SQL Server MERGE

SQL Server requires `MERGE` to terminate with `;`. Do not rely on client tools auto-splitting batches.

### Mistake 12 — Adding PostgreSQL's DO NOTHING to SQL Server MERGE

`DO NOTHING` is PostgreSQL `MERGE` syntax; SQL Server expresses skipping by **having no matching action branch**. They do not share syntax.

### Mistake 13 — Hard-Deleting Rows Referenced by Foreign Keys

Foreign keys may reject deletions or cascade unexpectedly. Inspect relationships and retention rules before using `DELETE`; soft-marking `INACTIVE` is often safer.

### Mistake 14 — Assuming MERGE Solves All Concurrency Conflicts

Concurrent processes can still hit unique violations, lock waits, or lost version updates. Use transactions, unique constraints, locking/versioning strategies, and proper retries.

### Mistake 15 — Using ROW_NUMBER Without a Tie-Breaker for Latest Feed

If two events share the same `received_at`, `ROW_NUMBER ORDER BY received_at DESC` is non-deterministic. Add a secondary tie-breaker key, or better yet, a reliable source **event_version**.

### Mistake 16 — Confusing State Snapshots with Increment/Decrement Events

`quantity = 8` can mean "set to 8" or "add 8". `SET quantity = s.quantity` and `SET quantity = t.quantity + s.quantity` behave completely differently; picking the wrong one corrupts inventory.

### Mistake 17 — Checking Only Total Row Count After MERGE

Target count rising from 6 to 7 does not prove A updated properly, C deleted properly, or H stayed intact. Verify actual SKUs, quantities, and event audit logs.

### Mistake 18 — Ignoring DBMS Versions

PostgreSQL added `MERGE` in 15; extensions and return clauses vary across releases. Oracle, SQL Server, MySQL, SQLite, and data warehouses differ in semantics. Match examples to the **exact running DBMS**, not generic keyword names.

## 19. Practice Exercises

Use `inventory_demo` and `stock_feed_demo` from section 2. Questions are independent and assume baseline state. When running DML in PostgreSQL, wrap in `BEGIN ... ROLLBACK` to test multiple exercises without reloading data.

### Exercise 1 — Identifying Branches per SKU

Predict the PostgreSQL MERGE action from section 4 for each row `A, B, C, D, F, G`.

**Answer:**

| SKU | Branch |
|---|---|
| A | MATCHED + UPDATE |
| B | MATCHED + DO NOTHING (unchanged) |
| C | MATCHED + DELETE |
| D | MATCHED + DO NOTHING (SKIP) |
| F | NOT MATCHED + INSERT |
| G | NOT MATCHED + INSERT |

### Exercise 2 — Target Table State After MERGE

Give the target row count and contents of all SKUs after running MERGE **before rollback**.

**Answer:** 7 SKUs: **A=8 ACTIVE, B=12 ACTIVE, D=9 ACTIVE, E=0 INACTIVE, F=6 ACTIVE, G=2 ACTIVE, H=3 ACTIVE**. SKU C is gone.

### Exercise 3 — Counting Actions

In section 4's MERGE, how many UPDATEs, DELETEs, INSERTs, and skipped rows occur?

**Answer:** **1 UPDATE, 1 DELETE, 2 INSERTs**; B/D are two skipped source rows. Total **4 target row modifications**. E/H are absent from the source so they see no action.

### Exercise 4 — Why Shouldn't ON Contain status?

Suppose a new source sends `('E', 'UPSERT', 4)` for inactive row `E`. If you write:

```sql
ON t.sku = s.sku AND t.status = 'ACTIVE'
```

what happens?

**Answer:** E is treated as unmatched despite already existing in target. The INSERT branch tries to insert E and hits a `PRIMARY KEY` violation. Use `ON t.sku = s.sku`, and let the UPDATE branch flip E to ACTIVE and update quantity.

### Exercise 5 — Detecting Duplicate SKUs in Feed

Write a query counting rows per SKU, showing only SKUs with two or more source rows.

```sql
SELECT sku, COUNT(*) AS copies
FROM stock_feed_demo
GROUP BY sku
HAVING COUNT(*) > 1;
```

**Answer:** initial data returns **0 rows**. Adding another event for A returns A with `copies = 2`.

### Exercise 6 — Resolving Duplicate Events Deterministically

Suppose the source has two events for A:

```text
feed_id 1, received_at 08:00, quantity 8
feed_id 7, received_at 08:06, quantity 9
```

Write `ROW_NUMBER() OVER (PARTITION BY sku ORDER BY received_at DESC, feed_id DESC)` and keep `rn = 1`.

**Answer:** selects `feed_id = 7`, quantity = 9 for A **provided** business rules treat latest receipt time as authoritative. Do not use this directly for accumulative stock-increment events.

### Exercise 7 — Deleting on REMOVE

In PostgreSQL 15+, write the MERGE branch to delete C:

```sql
WHEN MATCHED AND s.operation = 'REMOVE' THEN
    DELETE
```

**Answer:** C is deleted from `inventory_demo`; if a REMOVE SKU is absent from target and has no INSERT branch for REMOVE, no new row is created.

### Exercise 8 — Replacing DELETE with Soft Delete

A new policy forbids hard-deleting SKUs and requires marking them inactive instead. Rewrite the REMOVE branch:

```sql
WHEN MATCHED AND s.operation = 'REMOVE' THEN
    UPDATE SET status = 'INACTIVE'
```

**Answer:** C remains with `quantity = 4` and `status = 'INACTIVE'` if only status changes. Final row count becomes **8** instead of 7: C is kept, F/G inserted. If policy also requires zeroing quantity, add `SET quantity = 0`.

### Exercise 9 — Comparing Incremental vs. Full Snapshot

Why can't you add `WHEN NOT MATCHED BY SOURCE THEN DELETE` for the lesson's `stock_feed_demo` table?

**Answer:** because it is an **event delta feed**, not the full catalog of existing SKUs. E/H being absent does not mean they were deleted upstream; such a branch would wrongly delete E/H.

### Exercise 10 — NOT MATCHED BY SOURCE in SQL Server

Suppose a complete snapshot allows deactivating SKUs absent from source:

```sql
WHEN NOT MATCHED BY SOURCE
     AND t.status = 'ACTIVE' THEN
    UPDATE SET status = 'INACTIVE'
```

On the baseline data, which SKU gets an extra action and what is the total change count keeping all other branches?

**Answer:** **H** changes ACTIVE → INACTIVE; **E** is already INACTIVE so it stays unchanged. Total target actions = **5**: UPDATE A/H, DELETE C, INSERT F/G.

### Exercise 11 — How Does Oracle DELETE WHERE Differ from PostgreSQL?

Why can't PostgreSQL's `WHEN MATCHED AND s.operation = 'REMOVE' THEN DELETE` be written verbatim in traditional Oracle MERGE?

**Answer:** traditional Oracle attaches `DELETE WHERE` to the **`WHEN MATCHED THEN UPDATE` branch**. Rows must be processed by UPDATE before being evaluated for deletion. It lacks PostgreSQL/SQL Server's standalone DELETE branch structure.

### Exercise 12 — What Can PostgreSQL ON CONFLICT Do?

Trace:

```sql
INSERT INTO inventory_demo (sku, quantity, status)
VALUES ('A', 8, 'ACTIVE')
ON CONFLICT (sku) DO UPDATE
SET quantity = EXCLUDED.quantity,
    status = EXCLUDED.status;
```

**Answer:** updates A if present, or inserts A if absent. It **does not handle C's REMOVE request**, nor does it provide a target-only branch like some MERGEs.

### Exercise 13 — MySQL ON DUPLICATE KEY UPDATE

Write:

```sql
INSERT INTO inventory_demo (sku, quantity, status)
VALUES ('F', 6, 'ACTIVE')
ON DUPLICATE KEY UPDATE
    quantity = 6,
    status = 'ACTIVE';
```

**Answer:** inserts F if absent; updates on unique key collision. It does not match via an arbitrary `ON` predicate and is not a MERGE with DELETE.

### Exercise 14 — SQLite ON CONFLICT

Write a SQLite command to insert/update G:

```sql
INSERT INTO inventory_demo (sku, quantity, status)
VALUES ('G', 2, 'ACTIVE')
ON CONFLICT(sku) DO UPDATE SET
    quantity = excluded.quantity,
    status = excluded.status;
```

**Answer:** SQLite uses `excluded` to reference proposed values rather than MERGE's `USING ... WHEN MATCHED` syntax.

### Exercise 15 — Composite Key Design for Multi-Warehouse Inventory

Table `warehouse_stock` has `(warehouse_id, sku, quantity)`, where the same SKU can exist in multiple warehouses. What should the MERGE condition be?

**Answer:**

```sql
ON t.warehouse_id = s.warehouse_id
AND t.sku = s.sku
```

and the target table should have `PRIMARY KEY (warehouse_id, sku)` or an equivalent unique constraint. Never match solely on `sku`, or you risk corrupting multiple warehouses.

### Exercise 16 — Skipping Unchanged Updates

Product B already has quantity 12, status ACTIVE; source sends 12, UPSERT. Should B be updated?

**Answer:** under this lesson's rules, **no**. The `WHEN MATCHED` branch updates only when quantity differs or status is not ACTIVE. This avoids redundant writes and trigger/audit overhead.

### Exercise 17 — Race Condition Inserting a New Key

Two sessions concurrently ingest `F` when `F` is absent from target. Is `MERGE ON t.sku = s.sku` alone enough to prevent duplicate `F` rows?

**Answer:** do not rely on MERGE alone. You need `PRIMARY KEY`/`UNIQUE` on SKU plus concurrency control via transactions, locking/versioning, or appropriate retries. PostgreSQL `ON CONFLICT` is purpose-built for unique-key insert-or-update in many cases.

### Exercise 18 — Source Has 6 Rows, MERGE Changes Only 4

A monitor reports "MERGE affected only 4 rows out of 6 source events". Is this necessarily a bug?

**Answer:** no. In our example, A UPDATE, C DELETE, and F/G INSERT produce **4 actions**, while B is unchanged and D is SKIP. Track **events inspected**, **DML actions**, and **errors/quarantined rows** as distinct metrics.

### Exercise 19 — Incomplete Snapshot vs. Rows to Deactivate

Warehouse 10's snapshot suffered a transfer failure, arriving with only 70% of SKUs. Should you run `NOT MATCHED BY SOURCE THEN UPDATE status='INACTIVE'` right away?

**Answer:** no. Verify snapshot completeness and finalization, scope strictly to warehouse 10, check projected impact counts, and ensure recoverability. Running immediately would wrongly deactivate active SKUs.

### Exercise 20 — Choosing MERGE vs. Simple UPSERT

Two requirements:

1. Update selling price if product exists, insert if absent; no deletions.
2. Sync a feed containing `UPSERT`, `REMOVE`, and `SKIP` with strict per-action classification.

**Guiding answer:** requirement 1 fits PostgreSQL `INSERT ... ON CONFLICT`, MySQL `ON DUPLICATE KEY UPDATE`, or SQLite `ON CONFLICT DO UPDATE` when keys and versions align. Requirement 2 fits `MERGE` on DBMSs supporting the needed branches, or multiple well-structured DML statements inside a transaction.

## 20. Quick Reference Table

| Question | Key Takeaway |
|---|---|
| What does `MERGE` do? | Matches source and target on `ON`, then picks one qualifying action branch |
| What is `MATCHED`? | Source row has a matching target row |
| What is `NOT MATCHED`/`BY TARGET`? | Source row has no target row; typically `INSERT` |
| What is `NOT MATCHED BY SOURCE`? | Target row is absent from source; **safe only on verified, properly scoped full snapshots** |
| What belongs in `ON`? | Business key identifying the same entity, without status filters that alter identity |
| Why must the source be unique per key? | Multiple source rows matching one target can raise errors or cause undefined behavior |
| Where do specific branches go? | Before catch-all branches |
| Skipping in PostgreSQL MERGE? | `DO NOTHING` |
| Skipping in SQL Server MERGE? | Typically omit matching action branches |
| Deleting in traditional Oracle MERGE? | `DELETE WHERE` attached to `UPDATE` |
| How does SQL Server return actions? | `OUTPUT $action` with `inserted`/`deleted` |
| When did PostgreSQL add MERGE? | PostgreSQL 15 |
| Does MySQL have standard MERGE? | Not the standard pattern; use `ON DUPLICATE KEY UPDATE` for upserts |
| What does SQLite use for upserts? | `INSERT ... ON CONFLICT(...) DO UPDATE` |
| How does PostgreSQL `ON CONFLICT` differ from MERGE? | Unique-key-based upsert, not a full replacement for multi-branch MERGE |
| Can a 6-row feed modify only 4 rows? | Yes: unchanged rows and SKIPs take no write action |
| Is MERGE automatically concurrency-safe? | No; still requires unique constraints, transactions, and race handling |
| Should absent rows be DELETEd? | No, unless absence in a verified snapshot explicitly means deletion |

## Conclusion

`MERGE` is a tool for organizing **multi-branch data processing driven by source-to-target relationships**. To write it reliably, first determine:

1. **Which key identifies the same entity?** `ON` must match at the exact grain and should be backed by a unique constraint on the target table.
2. **What kind of source data is it?** Incremental feed or full snapshot; does `quantity` represent current state or an increment/decrement event?
3. **Which branch does each row take?** `MATCHED` to UPDATE/DELETE/skip; `NOT MATCHED` to INSERT; `NOT MATCHED BY SOURCE` only when target-only rows truly require processing.
4. **Is the source clean?** Check missing keys, key duplicates, version ordering, redelivered events, and snapshot scope before MERGE.
5. **What syntax does the DBMS permit?** PostgreSQL 15+ supports `MERGE`; SQL Server supports `OUTPUT $action` and BY SOURCE branches; traditional Oracle attaches `DELETE WHERE` to UPDATE; MySQL and SQLite use dedicated UPSERT syntax for insert/update.
6. **How do you verify correctness?** Reconcile keys and states, inserted/updated/deleted/skipped counts, foreign key impacts, transactions, audits, and concurrency behavior.

What matters most is not knowing the `MERGE` keyword, but **picking the right action per scenario and never inferring extra mutations from incomplete source data**. Once you cleanly separate MATCHED, NOT MATCHED BY TARGET, NOT MATCHED BY SOURCE, and dialect boundaries, you can build SQL sync pipelines that are clear, verifiable, and far less prone to data loss.
